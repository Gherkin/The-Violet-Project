#!/usr/bin/env python3
"""Write one JSON file per NPC to src/data/npcs, from the server data.

  npcs.py          write the files
  npcs.py --check  only report whether the files are up to date

npc_script.py reads the conversations, and npc_quests.py has the texts about quests. Run quests.py first.
The conversations are for worldType = "pvp" and spellRequirementSystem = "level" in config.lua.
"""
import json, re, sys

from items import place
from monsters import DATA, WIKI, load_items, main, slug, xml
from npc_quests import DONE, QUESTS, RANKS, STEPS, VALUES
from npc_script import read_script
from loot_value import load_npcs

OUT = WIKI / 'src/data/npcs'
QUEST_PAGES = WIKI / 'src/data/quests'  # from quests.py
VOCATIONS = ('sorcerer', 'druid', 'paladin', 'knight')
# FluidTypes_t in const.h
FLUIDS = ('', 'water', 'wine', 'beer', 'mud', 'blood', 'slime', 'oil', 'urine', 'milk', 'mana fluid', 'life fluid', 'lemonade')
FLUID_CONTAINERS = (2005, 2006, 2007, 2012, 2031)
KEYS = range(2086, 2093)
GOLD, PLATINUM = 2148, 2152
FLAGS = {**{v: f'you are a {v}' for v in VOCATIONS}, 'premium': 'you have a premium account', 'female': 'you are female',
         'male': 'you are male', 'pzblock': 'you have recently attacked a player', 'promoted': 'you are promoted'}
DISCOUNT = 250  # the number of the rank in the post guild
# The names of places where a player says something else to go there, or only a part of the name.
PLACES = {
    'hill': 'Femor Hills', 'tibia': 'Tibia, the continent', 'east': 'East end of Port Hope', 'west': 'West end of Port Hope',
    'cent': 'Centre of Port Hope', (32190, 31957, 6): 'Isle of the Kings', (32205, 31756, 6): 'Tibia, the continent',
}


def number(value):
    return f'{value:,}'


def ask(value, names):
    """All calls such as ('questvalue', 5) in a value or a condition."""
    if isinstance(value, tuple):
        if value[0] in names: yield value
        for part in value: yield from ask(part, names)


def quest_numbers(line, change=False):
    """The quest numbers that a line changes, or that it looks at or changes."""
    out = {a[0] for a in line.does('setquestvalue')}
    if not change: out |= {c[1] for part in line.needs + line.actions for c in ask(part, ('questvalue',))}
    return out


def evaluate(value, known):
    """The number or text of a value, or None if it depends on something."""
    if not isinstance(value, tuple): return value
    if value[0] in ('*', '+', '-'):
        a, b = evaluate(value[1], known), evaluate(value[2], known)
        if a is None or b is None: return None
        return a*b if value[0] == '*' else a + b if value[0] == '+' else a - b
    return known.get(value[0])


class Npc:
    def __init__(self, lines, items):
        self.items = items
        self.lines = [l for l in lines if not {'pvpenforced', 'magiclevelrules'} & {n for n in l.needs if isinstance(n, str)}]
        for l in self.lines: l.needs = [n for n in l.needs if n != 'levelrules']
        self.known = {}  # topic -> values that are the same in all lines that lead to it
        self.kinds = {}  # topic -> what you agree to with "yes"
        for l in self.lines:
            names = {a[0] for a in l.actions}
            goods = lambda action: (('type',),) in l.does(action)
            kind = ('spell' if 'teachspell' in names else 'travel' if {'teleport', 'deletemoney'} <= names else
                    'buy' if 'deletemoney' in names and goods('create') else
                    'sell' if 'createmoney' in names and goods('delete') else None)
            if kind and l.topic: self.kinds[l.topic] = kind

    # What the NPC knows during the conversation

    def before(self, topic, seen=()):
        """The values of price, type and so on when a topic starts."""
        if not topic or topic in seen: return {}
        if topic not in self.known:
            all_known = [self.after(l, (*seen, topic)) for l in self.lines if l.get('topic') == topic]
            same = {k: v for k, v in all_known[0].items() if all(o.get(k) == v for o in all_known)} if all_known else {}
            if seen: return same  # may be incomplete because of a circle
            self.known[topic] = same
        return self.known[topic]

    def after(self, line, seen=()):
        known = dict(self.before(line.topic, seen))
        for a in line.actions: self.assign(a, known)
        return known

    @staticmethod
    def assign(action, known):
        if action[0] in ('price', 'amount', 'type', 'data', 'string'): known[action[0]] = evaluate(action[1], known)

    # Texts

    def item(self, i, known=None, amount=None):
        if i is None: return 'it'
        name = self.items[i]['name']
        data = (known or {}).get('data')
        if data and i in FLUID_CONTAINERS: name += f' of {FLUIDS[data]}'
        if data and i in KEYS: name += f' (number {data})'
        if amount and amount > 1: return f'{number(amount)}× {name}'
        if name.startswith('the ') or name.endswith(('legs', 'grapes')) or name == 'flour': return name
        return f"{'an' if name[0] in 'aeiou' else 'a'} {name}"

    def condition(self, need, known):
        """Like "you have a banana", or None for something that a player does not need to know."""
        if isinstance(need, str): return FLAGS[need]
        sign, left, right = need
        if isinstance(left, int): sign, left, right = {'<': '>', '>': '<'}.get(sign, sign), right, left
        what = left[0]
        value = evaluate(right, known)
        if what == 'topic': return None
        if what == 'countmoney':
            money = 'the money' if value is None or right == ('price',) else f'{number(value)} gold'
            return f"you have {money}" if sign in ('>=', '>') else f'you do not have {money}'
        if what == 'count':
            i, have = evaluate(left[1], known), (sign, value) in (('>', 0), ('=', 1)) or sign == '>='
            if sign == '>' and right != 0: return f'you still have {self.item(i, known)}'
            many = value if have and isinstance(value, int) else evaluate(('amount',), known) if right == ('amount',) else 1
            return f"you {'' if have else 'do not '}have {self.item(i, known, many)}"
        if what == 'questvalue': return self.quest_condition(sign, left[1], right)
        if isinstance(right, tuple) and right[0].startswith('spell'): return f"your {what.replace('magic', 'magic ')} is too low"
        words = {'<': 'less than', '>': 'more than', '>=': 'at least', '<=': 'at most', '=': '', '<>': 'not'}[sign]
        amount = f'{words} {number(value) if isinstance(value, int) else value}'.strip()
        if what == 'said': return None if (sign, value) == ('>', 1) else f'the number is {amount}'  # above 1 is for more than one item
        if what == 'level': return f"you are {dict([('<', 'below '), ('>', 'above ')]).get(sign, '')}level {value}{' or higher' if sign == '>=' else ''}"
        if what == 'spellknown': return 'you know the spell'
        if what == 'hp': return f'you have {amount} health'
        if what in ('burning', 'poison') and value == 0: return {'burning': 'you are burning', 'poison': 'you are poisoned'}[what]
        if what == 'poison': return f'your poison is at {amount}'
        if what == 'random': return f'you are lucky (1 in {left[2] - left[1] + 1})'
        if what == 'amount': return 'it is more than one' if sign == '>' and value == 1 else f'the secret number is {amount}'
        if what == 'data': return f'you chose place {amount}'
        raise ValueError(f'no text for the condition {need}')

    def quest_condition(self, sign, quest, right):
        name = STEPS[quest]
        if isinstance(right, tuple): return f"{name} is {'lower than' if sign == '<' else 'not lower than'} {STEPS[right[1]]}"
        if quest in VALUES:
            names = VALUES[quest]
            if sign == '=' and right in names: return names[right]
            if (sign, right) == ('>', 0): return names[1]
            return f"it is not so that {names[right]}" if sign == '<>' else f'not yet: {names[min(names, key=lambda v: abs(v - right))]}'
        no, yes = (sign, right) in (('=', 0), ('<', 1)), (sign, right) in (('>', 0), ('>=', 1), ('=', 1))
        if quest in DONE and (no or yes): return DONE[quest].replace('you have', 'you have not', 1) if no else DONE[quest]
        if quest == DISCOUNT:
            if yes: return 'you are a member of the post guild'
            if sign == '>': return f'you are {RANKS[right]} or higher in the post guild'
            if sign == '<': return f'you are below {RANKS[right - 1]} in the post guild'
        if no: return f'you have not started “{name}”'
        if yes and sign != '=': return f'you have started “{name}”'
        words = {'=': 'at', '<': 'before', '>': 'past', '>=': 'at or past', '<>': 'not at'}[sign]
        return f'you are {words} step {right} of “{name}”'

    def effect(self, action, known):
        """What an action does, as a dict with a text, or None."""
        kind, *values = action
        got = [evaluate(v, known) for v in values]
        amount = known.get('amount')
        out = lambda text, **more: dict(text=text, **more)
        if kind in ('deletemoney', 'createmoney'):
            price = f"{number(known['price'])} gold" if isinstance(known.get('price'), int) else 'the money'
            return out(f'You {"pay" if kind == "deletemoney" else "get"} {price}')
        if kind == 'create':
            stackable = got[0] not in KEYS
            return out(f'You get {self.item(got[0], known, amount if stackable else 1)}')
        if kind == 'delete' and 'amount' in known and amount is None and got[0]: return out(f"Takes every {self.items[got[0]]['name']} that you have")
        if kind == 'delete': return out(f'Takes {self.item(got[0], known, amount)}')
        if kind == 'teachspell': return out('You learn the spell')
        if kind == 'bless': return out('You get the blessing')
        if kind == 'promote': return out('You are promoted')
        if kind == 'profession': return out('You get the vocation')
        if kind == 'town': return out('You get a new home town')
        if kind == 'experience': return out(f'You get {number(got[0])} experience')
        if kind == 'hp': return out(f'Heals you to {number(got[0])} health')
        if kind == 'summon': return out(f'Summons a {values[0].lower()}')
        if kind == 'teleport': return out('Takes you to another place', x=got[0], y=got[1], z=got[2])
        if kind == 'burning': return out('Burns you' if got[1] else 'You stop burning')
        if kind == 'poison': return out('Poisons you' if got[0] else 'Cures your poison')
        if kind == 'setquestvalue':
            name = STEPS[values[0]]
            if values[0] in VALUES: return out(f'Now {VALUES[values[0]][got[1]]}')
            if values[0] in DONE:
                text = DONE[values[0]]
                return out('Now ' + (text if got[1] else text.replace('you have', 'you no longer have')))
            if values[0] == DISCOUNT: return out(f'Now you are {RANKS[got[1] - 1]} in the post guild')
            if isinstance(values[1], tuple): return out(f'“{name}” goes to the next step' if values[1][0] == '+' else f'Decides “{name}”')
            return out(f'You are now at step {got[1]} of “{name}”' if got[1] else f'“{name}” starts again')
        return None  # idle, queue, nop, and the light effects

    def answer(self, line):
        """What the NPC says and does."""
        known, texts, does = dict(self.before(line.topic)), [], []
        for a in line.actions:
            if a[0] == 'say':
                text = a[1]
                for sign, name in (('%P', 'price'), ('%A', 'amount'), ('%D', 'data')):
                    value = known.get(name)
                    text = text.replace(sign, str(value) if isinstance(value, int) else f"[{'number' if name != 'price' else 'price'}]")
                texts.append(re.sub(r'\s+', ' ', text.replace('%N', '[your name]').replace('%T', '[time]')).strip())
            else:
                self.assign(a, known)
                if (e := self.effect(a, known)): does.append(e)
        # Several summons of one kind are one line.
        for e in [e for i, e in enumerate(does) if e not in does[:i]]:
            if (n := does.count(e)) > 1:
                first = does.index(e)
                does = [d for d in does if d != e]
                does.insert(first, dict(e, text=f"{e['text']} ({n}×)"))
        return texts, does

    # Tables

    def offers(self):
        """The lines where the NPC asks if you want to trade: [(line, kind)]."""
        return [(l, self.kinds[l.get('topic')]) for l in self.lines if not l.situation and l.get('topic') in self.kinds
                and l.get('price') is not None and (self.kinds[l.get('topic')] in ('travel', 'spell') or isinstance(l.get('type'), int))]

    def conditions(self, line, known):
        return [c for c in (self.condition(n, known) for n in line.needs) if c]

    def goods(self, kind):
        """The rows of a shop table. "buy" is what the player buys."""
        out, words = [], {}  # item number -> what you call it
        for l, k in self.offers():
            if k != kind: continue
            known = {'said': 1}
            for a in l.actions: self.assign(a, known)
            i, amount = known['type'], known.get('amount') or 1
            data = known.get('data')
            name = self.items[i]['name']
            if data and i in FLUID_CONTAINERS: name += f' of {FLUIDS[data]}'
            if data and i in KEYS: name += f' (number {data})'
            # The number of a player only changes how many you get.
            many = any(w[0] == 'said' for w in l.says if isinstance(w, tuple))
            row = dict(id=i, name=name, price=known['price'], **({'amount': amount} if amount > 1 else {}),
                       **({'charges': data} if data and self.items[i].get('type') == 'rune' else {}))
            if (needs := self.conditions(l, known)): row['if'] = needs
            words[i] = words.get(i) or ' '.join(w.replace('$', '') for w in l.says if isinstance(w, str) and w != 'sell')
            if many and any(o['id'] == i and o['name'] == name and o.get('if') == row.get('if') for o in out): continue
            if row not in out: out.append(row)
        for row in out:
            if any(o['name'] == row['name'] and o['id'] != row['id'] for o in out): row['say'] = words[row['id']]
        if kind == 'sell':
            # Some NPCs buy all that you have, and the price is only in the answer to "yes".
            for l in self.lines:
                price, sold = l.get('price'), [a[0] for a in l.does('delete') if isinstance(a[0], int)]
                if sold and l.does('createmoney') and isinstance(price, tuple) and price[0] == '*':
                    out.append(dict(id=sold[0], name=self.items[sold[0]]['name'], price=next(v for v in price[1:] if isinstance(v, int))))
        return out

    def spells(self):
        out = {}
        for l, k in self.offers():
            if k != 'spell': continue
            row = out.setdefault((l.get('string'), l.get('price'), 'promoted' in l.needs), set())
            row |= {v for v in VOCATIONS if v in l.needs} or set(VOCATIONS)
        return [dict(name=name, price=price, vocations=[v.title() for v in VOCATIONS if v in vs], **({'promoted': True} if promoted else {}))
                for (name, price, promoted), vs in out.items()]

    def travels(self):
        out = []
        for l, k in self.offers():
            if k != 'travel': continue
            word = ' '.join(w for w in l.says if isinstance(w, str)).replace('$', '')
            seen = set()
            for yes in self.lines:
                if yes.topic != l.get('topic') or not yes.does('teleport'): continue
                position = yes.does('teleport')[0]
                if position in seen: continue
                seen.add(position)
                luck = [self.condition(n, {}) for n in yes.needs if isinstance(n, tuple) and isinstance(n[1], tuple) and n[1][0] == 'random']
                to = PLACES.get(position) or (place(*position) if luck else PLACES.get(word) or re.sub(r"(^|[ '])([a-z])", lambda m: m[1] + m[2].upper(), word))
                row = dict(to=to,
                           price=l.get('price'), premium='premium' in yes.needs, **dict(zip('xyz', position)))
                if (needs := self.conditions(l, {}) + luck): row['if'] = needs
                if not any(all(o.get(key) == row.get(key) for key in ('x', 'y', 'z', 'price', 'if')) for o in out): out.append(row)
        return out

    # The conversation

    def talk(self):
        """Section -> blocks. A block has the words to say, and the answers from the first to the last one that the server tries."""
        order = sorted(range(len(self.lines)), key=lambda i: -self.lines[i].priority)
        rank = {id(self.lines[i]): r for r, i in enumerate(order)}
        offers = {id(l) for l, k in self.offers() if k != 'travel' and not quest_numbers(l) - {DISCOUNT}
                  and not any(quest_numbers(o, True) for o in self.lines if o.topic == l.get('topic'))}
        top = lambda situation: [l for l in self.lines if l.situation == situation and l.topic is None and not self.any_topic(l) and id(l) not in offers]
        sections = {'greeting': top('address'), 'talk': top(''), 'busy': top('busy'), 'leaving': top('vanish'),
                    'any': [l for l in self.lines if self.any_topic(l)]}
        owner, todo, out = {}, [], {}

        def blocks(lines):
            groups = {}
            for l in lines:
                # A line without words that comes before all others is for each answer, not only for other answers.
                first = not l.says and all(rank[id(l)] <= rank[id(o)] for o in lines if o.says)
                groups.setdefault((tuple(l.says), first), []).append(l)
            made = []
            for (says, first), group in groups.items():
                answers = []
                for l in sorted(group, key=lambda l: rank[id(l)]):
                    known = self.before(l.topic)
                    texts, does = self.answer(l)
                    needs = self.conditions(l, known)
                    topic = l.get('topic')
                    if not isinstance(topic, int) or not any(o.topic == topic for o in self.lines): topic = None
                    if topic and all(o.topic != topic or id(o) in offers for o in self.lines): topic = None
                    answer = {**({'if': needs} if needs else {}), 'text': texts, **({'does': does} if does else {}),
                              **({'ends': True} if l.does('idle') and texts else {}), **({'topic': topic} if topic else {})}
                    if not texts and not does and not topic: continue
                    if any(o.get('if') == answer.get('if') for o in answers): continue  # the server never gets here
                    answers.append(answer)
                if not answers: continue
                say = ' '.join('[number]' if isinstance(w, tuple) else w.replace('$', '') for w in says) or ('anything' if first else 'anything else')
                same = next((b for b in made if says and b['words'] and b['answers'] == answers), None)
                if same:
                    if say not in same['say']: same['say'].append(say)
                else: made.append(dict(say=[say], words=bool(says), first=first, answers=answers))
            made.sort(key=lambda b: 0 if b['words'] else -1 if b['first'] else 1)
            for b in made:
                del b['words'], b['first']
                for a in b['answers']:
                    if 'topic' in a: todo.append((a, b['say'][0]))
            return made

        def follow():
            """Put the answers for each topic below the first line that leads to it."""
            while todo:
                answer, say = todo.pop(0)
                topic = answer.pop('topic')
                if topic in owner:
                    if owner[topic] != say: answer['like'] = owner[topic]
                    continue
                owner[topic] = say
                if (made := blocks([l for l in self.lines if l.topic == topic])): answer['replies'] = made

        for name, lines in sections.items(): out[name] = blocks(lines)
        follow()
        out['trade'] = []
        for kind in ('buy', 'sell', 'spell'):
            for topic, k in self.kinds.items():
                asked = [l for l, _ in self.offers() if id(l) in offers and l.get('topic') == topic]
                if k != kind or not asked or topic in owner: continue
                owner[topic] = kind
                replies = blocks([l for l in self.lines if l.topic == topic])
                if not any(t['kind'] == kind and t['replies'] == replies for t in out['trade']):
                    out['trade'].append(dict(kind=kind, question=' '.join(self.answer(asked[0])[0]), replies=replies))
        follow()
        return {k: v for k, v in out.items() if v}

    @staticmethod
    def any_topic(line):
        return any(isinstance(n, tuple) and n[0] == '>' and n[1] == ('topic',) for n in line.needs)

    def services(self):
        names = {a[0] for l in self.lines for a in l.actions}
        out = []
        if any(('hp' in {a[0] for a in l.actions}) for l in self.lines): out.append('Heals you if you are badly hurt')
        if 'bless' in names: out.append('Gives you a blessing')
        if 'promote' in names: out.append('Promotes you')
        if any((GOLD,) in l.does('delete') and (PLATINUM,) in l.does('create') for l in self.lines): out.append('Changes money')
        if 'profession' in names: out.append('Gives you a vocation and a home town')
        return out


def quest_pages(names):
    """(quest name -> page name, NPC -> [(quest name, key number)] for the keys that you need on the way)."""
    pages = {f.stem: json.loads(f.read_text('utf-8')) for f in sorted(QUEST_PAGES.glob('*.json'))}
    if not pages: sys.exit('run quests.py first')
    found = {q['name']: key for key, q in pages.items()} | {title: q['page'] for title, q in QUESTS.items() if 'page' in q}
    if unknown := set(found.values()) - pages.keys(): sys.exit(f'QUESTS has unknown pages: {unknown}')
    known = {page: QUESTS[title]['npcs'].keys() for title, page in found.items() if title in QUESTS}
    keys = {}
    for page, q in pages.items():
        missing = ({q.get('npc')} | {p['title'] for p in q['places']} & names) - {None} - set(known.get(page, ()))
        if missing: sys.exit(f"{q['name']}: add these NPCs to QUESTS: {sorted(missing)}")
        for need in (n['text'] for p in q['places'] for s in p.get('steps', []) for n in s.get('needs', [])):
            if m := re.search(r'you need key (\d+), from the NPC (.+)', need):
                for npc in m[2].split(' or '):
                    if (row := (q['name'], int(m[1]))) not in keys.setdefault(npc, []): keys[npc].append(row)
    if unknown := keys.keys() - names: sys.exit(f'keys from unknown NPCs: {unknown}')
    return found, keys


def quests(name, lines, pages, keys):
    """The quests of an NPC. Stops if it takes part in one without a text."""
    seen, changed = set().union(*(quest_numbers(l) for l in lines)), set().union(*(quest_numbers(l, True) for l in lines))
    if unknown := seen - STEPS.keys(): sys.exit(f'{name} uses quest numbers without a text in STEPS: {sorted(unknown)}')
    out, explained = [], set()
    for title, q in QUESTS.items():
        text = q['npcs'].get(name) or (q.get('others') if seen & set(q['numbers']) else None)
        if text: out.append(dict(name=title, about=q['about'], text=text, others=[n for n in q['npcs'] if n != name],
                             **({'page': pages[title]} if title in pages else {})))
        if text: explained |= set(q['numbers'])
    for title, key in keys.get(name, []):
        if all(o['name'] != title for o in out):
            out.append(dict(name=title, about=f'You need key {key} on the way.', text=f'Has key {key}.', page=pages[title],
                            others=[n for n, rows in keys.items() if n != name and (title, key) in rows]))
    in_quests = {i for q in QUESTS.values() for i in q['numbers']}
    if missing := (changed & in_quests) - explained: sys.exit(f'{name} changes quest numbers, add a text to QUESTS: {sorted(missing)}')
    return out


def look(node):
    """The outfit, or the item that the NPC looks like."""
    if node.get('typeex'): return dict(item=int(node.get('typeex')))
    return {k: int(node.get(k)) for k in ('type', 'head', 'body', 'legs', 'feet')}


def build():
    for name in ('spawns.xml', 'map.otbm'):
        if not (DATA / 'world' / name).is_file():
            sys.exit(f"{DATA / 'world' / name} is missing: extract gameserver/data/world.7z first")
    items, out, npcs = load_items(), {}, list(load_npcs())
    names = {xml(file).get('name') for _, file, *_ in npcs}
    pages, keys = quest_pages(names)
    for _, file, position, town, _ in npcs:
        root = xml(file)
        name = root.get('name')
        try:
            npc = Npc(read_script(root.get('behavior')), items)
            talk = npc.talk()
        except (ValueError, KeyError) as e: sys.exit(f'{file.name}: {e!r}')
        key = slug(name)
        if key in out: sys.exit(f'two NPCs have the page name {key}')
        job = next((b['answers'][-1]['text'] for b in talk.get('talk', []) if 'job' in b['say']), [])
        out[key] = dict(
            name=name, look=look(root.find('look')), town=town, place=place(*position), **dict(zip('xyz', position)),
            job=' '.join(re.sub(r' ?\.\.\.$', '', t) if t is not job[-1] else t for t in job), services=npc.services(),
            sells=npc.goods('buy'), buys=npc.goods('sell'), spells=npc.spells(), travels=npc.travels(),
            quests=quests(name, npc.lines, pages, keys), talk=talk)
    if unknown := {n for q in QUESTS.values() for n in q['npcs']} - names: sys.exit(f'QUESTS names unknown NPCs: {unknown}')
    return {k + '.json': json.dumps(n, indent=1, ensure_ascii=False) + '\n' for k, n in out.items()}


if __name__ == '__main__':
    main(__doc__, OUT, build, 'NPCs')
