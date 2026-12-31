#!/usr/bin/env python3
"""Write one JSON file per spell to src/data/spells, from the server data. A spell that makes a rune has the rune in it.

  spells.py          write the files
  spells.py --check  only report whether the files are up to date

Run monsters.py first, the drops come from its files.
The levels are for spellRequirementSystem = "level" in config.lua.
"""
import json, re, sys

from items import npc_rewards, quests, shop_rows
from monsters import DATA, ELEMENT, OUT as MONSTERS, WIKI, load_items, load_shops, main, over_time, slug, xml
from loot_value import load_npcs

OUT = WIKI / 'src/data/spells'
SPELLS = DATA / 'scripts/spells'
VOCATIONS = ('Sorcerer', 'Druid', 'Paladin', 'Knight')
PROMOTED = dict(zip(VOCATIONS, ('Master Sorcerer', 'Elder Druid', 'Royal Paladin', 'Elite Knight')))
BLANK_RUNE = 2260
FIELDS = {'ITEM_FIREFIELD_PVP_FULL': 1487, 'ITEM_POISONFIELD_PVP': 1490, 'ITEM_ENERGYFIELD_PVP': 1491,
          'ITEM_MAGICWALL': 1497, '1499': 1499}
# What the word after the spell is, for spells that need one.
PARAMETERS = {'heal-friend': 'name', 'find-person': 'name', 'kick-guest': 'name', 'creature-illusion': 'creature',
              'summon-creature': 'creature', 'levitate': 'up or down'}
# Written by hand, from the scripts. The generator stops if a spell has no text here and no effect that it can read.
TEXTS = {
    'animate-dead': 'Turns a dead body on the ground into a skeleton that fights for you.',
    'cancel-invisibility': 'Makes invisible creatures and players around you visible. It does not change you.',
    'challenge': 'Monsters next to you attack you instead of somebody else. It does not work on every monster.',
    'chameleon': 'Makes you look like the item that you use the rune on, for 200 seconds. The item must be one that can be moved.',
    'convince-creature': 'Makes a monster fight for you. It also costs you mana, how much depends on the monster. You cannot have 2 or more summons already, and it does not work on every monster.',
    'creature-illusion': 'Makes you look like a monster for 200 seconds. It does not work with every monster.',
    'desintegrate': 'Removes the items on a tile next to you that can be moved, but not the bodies of dead players.',
    'destroy-field': 'Removes a fire, poison or energy field.',
    'edit-door': 'Opens the list of players who can use the house door in front of you.',
    'find-person': 'Tells you in which direction a player is and about how far away. Up to 100 tiles away, it also tells if they are higher or lower than you. The player must be online.',
    'food': 'Makes 1 or 2 random foods: meat, ham, grapes, an apple, bread, a roll or cheese.',
    'heal-friend': 'Heals a player that you name. They must be on your floor, at most 7 tiles to the left or right and 5 tiles up or down on the screen.',
    'invite-guests': 'Opens the guest list of the house that you are in.',
    'invite-subowners': 'Opens the subowner list of the house that you are in.',
    'invisibility': 'Makes you invisible for 200 seconds. Some monsters can still see you.',
    'kick-guest': 'Sends a player out of the house that you are in. With your own name, you leave the house yourself.',
    'levitate': 'Moves you one floor up or down, to the tile in front of you. It does not work between the ground floor and the floor below it.',
    'magic-rope': 'Moves you one floor up when you stand on a rope spot.',
    'magic-shield': 'Damage takes your mana first, and then your health. It lasts 200 seconds.',
    'magic-wall': 'Makes a wall that nobody can walk through.',
    'paralyze': 'Stops a creature for 10 seconds. Using the rune costs mana too, and only druids can use it.',
    'summon-creature': 'Makes a monster that fights for you. How much mana it costs depends on the monster. You can do it if you have less than 2 summons, and it does not work with every monster.',
    'undead-legion': 'Turns the dead bodies around you into skeletons that fight for you.',
    'wild-growth': 'Makes a rush wood in front of you that nobody can walk through.',
}


def calls(var, text):
    """Method name -> arguments of the calls like spell:mana(20)."""
    return dict(re.findall(rf'^{var}:(\w+)\((.*?)\)(?:;|\s*--.*)?\s*$', text, re.M))


def vocations(names):
    """Without the promoted ones if both can cast it."""
    names = {n.title() for n in names}
    if unknown := names - set(VOCATIONS) - set(PROMOTED.values()): sys.exit(f'unknown vocations: {unknown}')
    for v, promoted in PROMOTED.items():
        if v in names and promoted not in names: sys.exit(f'a {v} can cast a spell but a {promoted} cannot')
    return [v if v in names else PROMOTED[v] for v in VOCATIONS if v in names or PROMOTED[v] in names]


def areas():
    """Name -> rows of an area, as if you look north. 1 and 3 are hit, and 3 is the middle."""
    text = (SPELLS / 'areas.lua').read_text('latin-1')
    return {name: [[int(n) for n in re.findall(r'\d', row)] for row in re.findall(r'\{([\d, ]+)\}', body)]
            for name, body in re.findall(r'^(AREA_\w+) = \{\n(.*?)^\}', text, re.S | re.M)}


def field(number, items):
    """The stages of a magic field or wall on the ground, from first to last."""
    out = []
    nodes = {int(e.get('id')): e for e in items if e.get('id')}
    while number:
        at = {a.get('key').lower(): a for a in nodes[number]}
        stage = dict(seconds=int(at['duration'].get('value')))
        if 'field' in at:
            values = {a.get('key').lower(): int(a.get('value')) for a in at['field']}
            stage.update(element=at['field'].get('value'), damage=values.get('initdamage', 0),
                         after=over_time(at['field'].get('value'), values['cycles'], 0)[1])
        out.append(stage)
        number = int(at['decayto'].get('value'))
    return out


def effect(text, shapes, items):
    """What a combat does, as far as the script says it."""
    out = {}
    params = dict(re.findall(r'combat:setParameter\(COMBAT_PARAM_(\w+), (\w+)\)', text))
    # Player:computeDamage in functions.lua: percent of 2*level + 3*magic level.
    if m := re.search(r'(-creature|player):compute(Damage|Healing|SkillDamage)\((\d+), (\d+)([^)]*)\)', text):
        who, kind, middle, spread, rest = m[1], m[2], int(m[3]), int(m[4]), m[5].replace(', skill', '')
        limits = [x.strip() == 'true' for x in rest.split(',')[1:]] + [False, False]
        power = dict(kind='heal' if kind == 'Healing' else 'damage', min=middle - spread, max=middle + spread)
        if who == '-creature':  # only the first result is used, as the total of a condition
            power.update(kind='over time', max=middle - spread)
            power['element'] = {'POISON': 'poison', 'FIRE': 'fire'}[re.search(r'Condition\(CONDITION_(\w+)\)', text)[1]]
        elif kind != 'Healing':
            power['element'] = ELEMENT[params['TYPE'].removeprefix('COMBAT_').removesuffix('DAMAGE').lower()]
        if limits[0]: power['atLeast'] = 100
        if limits[1]: power['atMost'] = 100
        if kind == 'SkillDamage': power['timesLevel'] = 25
        out['power'] = power
    if 'DISPEL' in params: out['cures'] = {'CONDITION_PARALYZE': 'paralysis', 'CONDITION_POISON': 'poison'}[params['DISPEL']]
    if m := re.search(r'createCombatArea\((\w+)', text): out['area'] = shapes[m[1]]
    if 'CREATEITEM' in params: out['field'] = field(FIELDS[params['CREATEITEM']], items)
    condition = dict(re.findall(r'condition:setParameter\(CONDITION_PARAM_(\w+), (.+)\)$', text, re.M))
    ticks = condition.get('TICKS', '0')
    if not re.fullmatch(r'[\d ()*+]+', ticks): sys.exit(f'cannot read the time {ticks}')
    seconds = eval(ticks)//1000  # only digits, + and *, see above
    if 'CONDITION_HASTE' in text: out['haste'] = dict(percent=int(condition['SPEED']), seconds=seconds)
    if 'CONDITION_LIGHT' in text: out['light'] = dict(level=int(condition['LIGHT_LEVEL']), seconds=seconds)
    return out


def exhaust(values):
    """Seconds before the next spell, see Spell::postCastSpell."""
    if values.get('cooldownSpellTime') == 'false': return 0
    return int(values.get('cooldown', 2000))/1000 if values.get('isAggressive', 'true') == 'true' else 1


def parse_offers(lines):
    """Spell name -> (price, vocations, promoted) for each line that offers it. A * repeats the answer of the line before it."""
    out, last = {}, ''
    for line in lines:
        condition, arrow, answer = line.partition('->')
        if not arrow: continue
        if answer.strip() != '*': last = answer
        if m := re.search(r'String="([^"]+)", *Price=(\d+)', last):
            words = [w.strip().lower() for w in re.sub(r'"[^"]*"', '', condition).split(',')]
            out.setdefault(m[1], []).append((int(m[2]), [v for v in VOCATIONS if v.lower() in words], 'promoted' in words))
    return out


def teachers():
    """Spell name -> NPCs that teach it, cheapest first."""
    out = {}
    for name, _, _, town, lines in load_npcs():
        for spell, offers in parse_offers([l for _, l in lines]).items():
            if len({(p, promoted) for p, _, promoted in offers}) > 1: sys.exit(f'{name} has two prices for {spell}')
            taught = {v for _, vs, _ in offers for v in vs or VOCATIONS}
            out.setdefault(spell, []).append(dict(
                npc=name.title(), town=town, price=offers[0][0], vocations=[v for v in VOCATIONS if v in taught],
                **({'promoted': True} if offers[0][2] else {})))
    return {k: sorted(v, key=lambda r: (r['price'], r['npc'])) for k, v in out.items()}


def script(path, shapes, item_nodes):
    """(page name, spell) of one spell file."""
    text = path.read_text('latin-1')
    for name, value in re.findall(r'^local (\w+) = (\d+)\b', text, re.M): text = re.sub(rf'\b{name}\b', value, text)
    spell = calls('spell', text)
    strings = lambda key: re.findall(r'"([^"]*)"', spell.get(key, ''))
    number = lambda key: int(spell.get(key, 0))
    # The house spells have no name.
    name = (strings('name') or [path.stem.replace('_', ' ').title()])[0]
    key = slug(name)
    out = dict(
        name=name, words=strings('words')[0].replace(',', ''), group=path.parent.name,
        level=number('level'), magicLevel=number('magicLevel'),
        mana=number('mana'), **({'manaPercent': number('manaPercent')} if number('manaPercent') else {}),
        soul=number('soul'), premium=spell.get('isPremium') == 'true', learn=spell.get('needLearn') != 'false',
        exhaust=exhaust(spell), vocations=vocations(strings('vocation')))
    if spell.get('hasParams') == 'true': out['parameter'] = PARAMETERS[key]
    if key in TEXTS: out['text'] = TEXTS[key]
    made = re.search(r'conjureItem\((?:spell|\d+), (\d+), (\d+), (\d+)\)', text)
    rune = calls('rune', text)
    does = effect(text, shapes, item_nodes)
    if rune:
        source, item, charges = map(int, made.groups())
        if source != BLANK_RUNE or item != int(rune['runeId']) or charges != int(rune['charges']): sys.exit(f'{path}: the spell and the rune differ')
        out['rune'] = dict(
            id=item, name=name if name.endswith(' Rune') else name + ' Rune', charges=charges, magicLevel=int(rune['runeMagicLevel']),
            mana=int(rune.get('mana', 0)), exhaust=exhaust(rune), onCreature=rune.get('needTarget') == 'true',
            **({'range': int(rune['range'])} if 'range' in rune else {}),
            vocations=vocations(re.findall(r'"([^"]*)"', rune.get('vocation', ''))), effect=does)
    else:
        if made: out['makes'] = dict(id=int(made[2]), amount=int(made[3]), **({'from': int(made[1])} if int(made[1]) else {}))
        out.update(aim='front' if spell.get('needDirection') == 'true' else 'self' if spell.get('isSelfTarget') == 'true' else
                   'player' if spell.get('needTarget') == 'true' else 'around', effect=does)
    if key not in TEXTS and not made and not does or rune and key not in TEXTS and not does:
        sys.exit(f'{path}: add a text for {key} to TEXTS')
    return key, out


def build():
    for name in ('spawns.xml', 'map.otbm'):
        if not (DATA / 'world' / name).is_file():
            sys.exit(f"{DATA / 'world' / name} is missing: extract gameserver/data/world.7z first")
    items, nodes, shapes = load_items(), xml(DATA / 'items/items.xml'), areas()
    out = {}
    for path in sorted(SPELLS.glob('*/*.lua')):
        key, spell = script(path, shapes, nodes)
        if key in out: sys.exit(f'two spells have the page name {key}')
        out[key] = spell
    taught = teachers()
    if unknown := taught.keys() - {s['name'] for s in out.values()}: sys.exit(f'NPCs teach unknown spells: {unknown}')
    runes = {s['rune']['id']: s['rune'] for s in out.values() if 'rune' in s}
    sellers, buyers = load_shops(set(), set(), npc_sells=True), load_shops(set(), set())
    from_quests, given = quests(items, set(runes)), npc_rewards(set(runes))
    monsters = {f.stem: json.loads(f.read_text('utf-8')) for f in MONSTERS.glob('*.json')}
    for s in out.values():
        s['teachers'] = taught.get(s['name'], [])
        if 'makes' in s:
            s['makes']['name'] = items[s['makes']['id']]['name']
            if 'from' in s['makes']: s['makes']['from'] = items[s['makes']['from']]['name']
    for i, rune in runes.items():
        drops = [dict(monster=k, chance=l['chance']) for k, m in monsters.items() for l in m['loot'] if l['id'] == i]
        rune.update(weight=int(items[i]['weight'])/100, blankPrice=min(p for p, _, _ in sellers[BLANK_RUNE]),
                    drops=sorted(drops, key=lambda d: (-d['chance'], d['monster'])),
                    sellers=shop_rows(sellers.get(i, []), True), buyers=shop_rows(buyers.get(i, []), False),
                    quests=from_quests.get(i, []) + ([given[i]] if i in given else []))
    return {k + '.json': json.dumps(s, indent=1, ensure_ascii=False) + '\n' for k, s in out.items()}


if __name__ == '__main__':
    main(__doc__, OUT, build, 'spells')
