#!/usr/bin/env python3
"""Write one JSON file per quest to src/data/quests, from the server data.

  quests.py          write the files
  quests.py --check  only report whether the files are up to date

A quest is the chests with the same name in QUEST_NAMES, or without a name the chests that are close together,
and what the NPC with the same quest name wants.
Run monsters.py and spells.py first. It needs numpy and scipy, for the routes.
"""
import json, re, sys
from collections import namedtuple
from functools import cached_property

import numpy as np
from scipy.sparse.csgraph import dijkstra

from monsters import DATA, OUT as MONSTERS, WIKI, load_items, main, slug, xml
from items import QUEST_NAMES, find_all_on_map, nearest_town, parse_quests, place
from spells import OUT as SPELLS
from loot_value import load_npcs
from missions import DJINNS, DOORS, MISSIONS, SIDES

sys.path.insert(0, str(WIKI.parent / 'utils/pathfinder'))
import pathfinder  # noqa: E402

OUT = WIKI / 'src/data/quests'
ANNIHILATOR = 1203
# Chests on the same floor at most this many tiles apart are one quest.
NEAR = 12
Npc = namedtuple('Npc', 'position lines name')
# A high level, so that level doors do not change the route. They are listed on the page.
LEVEL = 200
# The part of the map that a player sees: Map::maxClientViewportX and Y.
SCREEN = 8, 6
# Monsters that can come to the route in this many seconds of walking count.
REACH = 8
# You can talk to an NPC from this many tiles away.
TALK = 3
# Monsters with at least this experience are listed as dangerous. On Rookgaard players are at a low level.
DANGEROUS, DANGEROUS_ROOKGAARD = 150, 20
# paradox_tower_reward_*.lua: each of the six ways to the chests closes two of them.
NOTES = {'Paradox Tower Quest': 'You can take only two of the four rewards in the tower.'}

# Quests that start at an NPC: (name or None, NPC, rewards as item numbers with amounts, other reward, what to do).
# The texts are from the NPC files. The generator stops if the NPC does not give the items.
NPC_QUESTS = [
    ('Postman Quest', 'kevin', {2665: 1, 2078: 1}, 'Cheaper letters, parcels and boat trips, and the use of special mailboxes.',
     'Kevin has ten missions. Report to him after each one, and ask for advancement after every second one, to get a higher rank.'),
    ('Explorer Society Quest', 'angus', {5022: 6}, 'You can travel between the bases in Port Hope and Northport, if you have an orichalcum pearl and premium.',
     'Report after each mission, to Angus in Port Hope or to Mortimer in Northport.'),
    ('Blue Djinn Quest', 'gabel', {}, "You can trade with Nah'bob and Haroun.",
     'You help the Marid against the Efreet. After you have chosen a side you cannot do the Green Djinn Quest.'),
    ('Green Djinn Quest', 'malor', {}, 'You can trade with Alesar and Yaman.',
     'You help the Efreet against the Marid. After you have chosen a side you cannot do the Blue Djinn Quest.'),
    ('Ape City Quest', 'hairycles', {}, 'He heals you, and sells bananas and ape statues.',
     'Hairycles has nine missions. Come back to him after each one.'),
    ("Sam's Old Backpack Quest", 'sam', {}, 'Kroox in Kazordoon lets you take a dwarven armor from the mines.',
     'Bring the old and used backpack to Sam, and then tell Kroox that Sam sent you.'),
    ('White Raven Monastery Quest', 'costello', {2327: 1}, '', 'Bring the monks diary to Costello.'),
    ('Blood Herb Quest', 'wyda', {2324: 1}, '', 'Bring a blood herb to Wyda.'),
    ('Draconia Quest', 'an old dragonlord', {2319: 1}, '', 'Greet the old dragonlord with a white mushroom in your inventory.'),
    ('Pick Quest', 'al dee', {2553: 1}, '', 'Bring a small axe to Al Dee and ask for a pick.'),
    ('Short Sword Quest', 'amber', {2406: 1}, '', 'Bring the lost notebook to Amber.'),
    ('Goblin Temple Quest', 'billy', {2266: 1}, '', 'Bring a pan to Billy.'),
    ('Studded Legs Quest', "lee'delle", {2468: 1}, '', "Bring a honey flower to Lee'Delle."),
    ('Present Quest', 'seymour', {2480: 1}, '', 'Bring a present to Seymour.'),
    ('Studded Shield Quest', 'willie', {2526: 1}, '', 'Bring a banana to Willie.'),
    (None, 'chester kahs', {2168: 1}, '', 'Tell Chester Kahs about the plans of Gamel the rebel, and give up the magic crystal.'),
]


def rewards(items, lua):
    """action number, or "local" name -> [{id, name, amount, key number}], without the bag that holds the others."""
    lua = re.sub(r'--\[\[.*?\]\]', '', lua, flags=re.S)
    out = {}
    for m in re.finditer(r'^\t\[(\d+)\] = \{\n(.*?)^\t\},|^local (\w+) = \{\n(\tstorageValue.*?)^\}', lua, re.S | re.M):
        text = re.sub(r'"(?:\\.|[^"\\])*"', '""', m[2] or m[4])
        found = re.findall(r'\{id = (\d+)(?:, count = (\d+))?(?:, keynumber = (\d+))?', text)
        rows = {}
        for i, count, key in found[1:] or found:
            row = rows.setdefault((i, key), dict(id=int(i), name=items[int(i)]['name'], amount=0, **({'key': int(key)} if key else {})))
            row['amount'] += int(count or 1)
        out[int(m[1]) if m[1] else m[3]] = list(rows.values())
    return out


def groups(chests):
    """Chests on the same floor and close to another one of the group, with the same name."""
    def together(a, b):
        near = 2*NEAR if a['name'] else NEAR  # a quest with a name can be more spread out
        return a['name'] == b['name'] and a['position'][2] == b['position'][2] and all(
            abs(p - q) <= near for p, q in zip(a['position'][:2], b['position'][:2]))

    out = []
    for chest in chests:
        joined = [g for g in out if any(together(chest, c) for c in g)]
        out = [g for g in out if g not in joined] + [sum(joined, []) + [chest]]
    return sorted((sorted(g, key=lambda c: (c['action'], c['position'])) for g in out), key=lambda g: (g[0]['action'], g[0]['position']))


def on_rookgaard(position):
    x, y, _ = position
    return x < 32200 and 32040 <= y <= 32320


def ways(leg):
    """A walk in words, like "40 tiles north, then 25 tiles west"."""
    def corners(points):  # Douglas-Peucker: leave out the small bends
        (x0, y0), (x1, y1) = points[0], points[-1]
        length = max(1, np.hypot(x1 - x0, y1 - y0))
        off = [abs((x1 - x0)*(y - y0) - (y1 - y0)*(x - x0))/length if (x0, y0) != (x1, y1) else np.hypot(x - x0, y - y0) for x, y in points]
        far = int(np.argmax(off))
        if len(points) < 3 or off[far] <= max(8, len(leg)/12): return [points[0], points[-1]]
        return corners(points[:far + 1])[:-1] + corners(points[far:])

    points, out = corners([p[:2] for p in leg]), []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        dx, dy = x1 - x0, y1 - y0
        far = max(abs(dx), abs(dy))
        if not far: continue
        way = ('south' if dy > 0 else 'north') if abs(dy)*5 >= far*2 else ''
        way += ('east' if dx > 0 else 'west') if abs(dx)*5 >= far*2 else ''
        if out and out[-1][1] == way: out[-1][0] += far
        else: out.append([far, way])
    return ', then '.join(f"{n} tile{'s' if n > 1 else ''} {way}" for n, way in out)


def line(leg):
    """The corners of a walk: "32369,32241 32375,32241"."""
    turn = lambda a, b: (b[0] - a[0], b[1] - a[1])
    corners = [p for i, p in enumerate(leg) if i in (0, len(leg) - 1) or turn(leg[i - 1], p) != turn(p, leg[i + 1])]
    return ' '.join(f'{x},{y}' for x, y, _ in corners)


def at_once(route, spawns):
    """monster -> (the most that spawn within one screen of a tile of the route, that tile)."""
    if not route or not spawns: return {}
    names = sorted({name for name, _, _ in spawns})
    where, amount = np.array([p for _, p, _ in spawns]), np.array([a for *_, a in spawns])
    kind = np.array([names.index(name) for name, _, _ in spawns])
    best = {}
    for x, y, z in route:
        seen = (abs(where[:, 0] - x) <= SCREEN[0]) & (abs(where[:, 1] - y) <= SCREEN[1]) & (where[:, 2] == z)
        for i in np.unique(kind[seen]):
            count = int(amount[seen & (kind == i)].sum())
            if count > best.get(names[i], (0,))[0]: best[names[i]] = count, (x, y, z)
    return best


def near_parts(leg, spawns):
    """The parts of a walk with one of these spawns on the screen, as in line()."""
    parts = [[]]
    for x, y, z in leg:
        if any(abs(a - x) <= SCREEN[0] and abs(b - y) <= SCREEN[1] and c == z for _, (a, b, c), _ in spawns): parts[-1].append((x, y, z))
        elif parts[-1]: parts.append([])
    return [line(part) for part in parts if part]


class Guide:
    """Routes and dangers."""
    def __init__(self, keys, side=None):
        """side: only use quest doors for this side of the djinn war, the value of storage number DJINNS."""
        self.keys = keys  # key number -> where it comes from
        world = pathfinder.load_map()
        costs = {}
        for tile, note in world['notes'].items():
            if re.match(r'LOCKED DOOR, needs key (\?|0)$', str(note)): costs[tile] = 7200  # rather a door that you know how to open
            if side and (m := re.match(rf'QUEST DOOR \(quest number {DJINNS}, value (\d+)\)', str(note))) and int(m[1]) != side: costs[tile] = None
        self.router = pathfinder.Router(world, LEVEL, pathfinder.load_extras(world), costs)
        towns = {n: p for n, p in world['towns'].items() if n != 'Isle of Solitude'}
        self.towns = {True: {'Rookgaard': towns.pop('Rookgaard')}, False: towns}
        self.found, self.checked = {}, {}
        self.spawns = [(s.get('monstername').lower(), tuple(int(s.get('center' + k)) for k in 'xyz'), int(s.get('amount')))
                       for s in xml(DATA / 'world/spawns.xml') if s.get('monstername')]
        self.summoned = []  # by a script. They can stand behind a wall and still attack.
        for f in sorted((DATA / 'scripts').rglob('*.lua')):
            for m in re.findall(rf'Game\.createMonster\("([^"]+)", {pathfinder.POSITION}', f.read_text('latin-1')):
                self.summoned.append((m[0].lower(), tuple(map(int, m[1:])), 1))

    @cached_property
    def experience(self):
        return {m['name'].lower(): (f.stem, m['experience']) for f in MONSTERS.glob('*.json') for m in [json.loads(f.read_text('utf-8'))]}

    def distances(self, rookgaard):
        if rookgaard not in self.found:
            r = self.router
            starts = {r.closest(p, r.walk, 5): n for n, p in self.towns[rookgaard].items()}
            self.found[rookgaard] = starts, *r.distances(list(starts))[:2]
        return self.found[rookgaard]

    def obstacle(self, text):
        if m := re.match(r'LOCKED DOOR, needs key (\d+)', text):
            source = self.keys.get(int(m[1]))
            return f'Locked door: you need key {m[1]}' + (f', from {source}' if source else '') if int(m[1]) else 'Locked door'
        if text.startswith('LOCKED'): return 'Locked door'
        if m := re.match(r'QUEST DOOR \(quest number (\d+), value (-?\d+)\)', text):
            door = int(m[1]), int(m[2])
            if door not in DOORS: sys.exit(f'a route goes through quest door {door}, add it to DOORS in missions.py')
            return DOORS[door] and f'Quest door: {DOORS[door]}'
        if m := re.match(r'level door, level (\d+)', text): return f'Level door: you need level {m[1]}' if int(m[1]) else None
        return {'tile with a script': None}.get(text.split(' (')[0], text[0].upper() + text[1:])

    def route(self, position, reach):
        """(town, dangers, {steps, tools}) or None."""
        r = self.router
        starts, distance, before = self.distances(on_rookgaard(position))
        goal = r.closest(position, np.isfinite(distance) & r.walk, reach)
        if reach == TALK:  # you can talk over a counter: do not open a locked door only to stand next to the NPC
            x, y, z = position
            near = [(distance[i] + 60*max(abs(dx), abs(dy)), i) for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1)
                    if (i := r.find(pathfinder.key(x + dx, y + dy, z))) >= 0 and r.walk[i] and np.isfinite(distance[i])]
            goal = min(near)[1] if near else -1
        if goal < 0: return None
        path = r.path(before, goal)
        legs, warnings = r.legs(path)
        steps, tools, dangers = [], [], []
        for number, (leg, how) in enumerate(legs, 1):
            walk = ways(leg)
            x, y, _ = leg[-1]
            needs = {}  # only the first of each
            for n, p, w in warnings:
                if n == number and (o := self.obstacle(w)): needs.setdefault(o, p)
            for tool in ('ROPE', 'SHOVEL', 'PICK', 'machete', 'pick'):
                if tool in how or any(tool in o for o in needs): tools.append(tool.lower())
            how = re.sub(r'\b(ROPE|SHOVEL|PICK)\b', lambda m: m[0].lower(), how)
            step = dict(floor=leg[0][2], line=line(leg))
            if walk: step['walk'] = walk
            if how != 'arrive':
                step['how'] = how[0].upper() + how[1:]
                there = legs[number][0][0]
                if max(abs(there[0] - x), abs(there[1] - y)) > 3: step['far'] = True
            if needs: step['needs'] = [dict(text=t, position=list(p)) for t, p in needs.items()]
            here, parts = self.dangers(leg)
            dangers += here
            if parts:
                step['dangers'] = [{k: v for k, v in d.items() if k != 'dangerous'} for d in here if d['dangerous']]
                step['dangerous'] = parts
            steps.append(step)
        return starts[path[0]], dangers, dict(steps=steps, tools=list(dict.fromkeys(tools)))

    def dangers(self, leg):
        """([{monster, amount, position, dangerous}], the parts of this walk that are near a dangerous one)."""
        leg = tuple(leg)
        if leg not in self.checked: self.checked[leg] = self.check(leg)
        return self.checked[leg]

    def check(self, leg):
        r, floor = self.router, leg[0][2]
        low, high = np.min(leg, 0) - SCREEN[0], np.max(leg, 0) + SCREEN[0]
        close = lambda spawns: [s for s in spawns if s[1][2] == floor and all(low[i] <= s[1][i] <= high[i] for i in (0, 1))]
        spawns = close(self.spawns)
        if spawns:
            near = dijkstra(r.graph, indices=[r.find(pathfinder.key(*p)) for p in set(leg)], min_only=True, limit=REACH)
            def comes(position):
                k = pathfinder.key(*position)
                return any((i := r.find(k + dx + (dy << 16))) >= 0 and near[i] <= REACH for dx in (-1, 0, 1) for dy in (-1, 0, 1))
            spawns = [s for s in spawns if comes(s[1])]
        spawns += close(self.summoned)
        limit = DANGEROUS_ROOKGAARD if on_rookgaard(leg[0]) else DANGEROUS
        rows = []
        for name, (amount, position) in at_once(leg, spawns).items():
            page, experience = self.experience[name]
            rows.append(dict(monster=page, amount=amount, position=list(position), dangerous=experience >= limit))
        return self.strongest(rows), near_parts(leg, [s for s in spawns if self.experience[s[0]][1] >= limit])

    def called(self, monsters, position):
        """The monsters that an NPC calls, without harmless ones."""
        rows = [dict(monster=self.experience[m][0], amount=n, position=list(position)) for m, n in (monsters or {}).items() if self.experience[m][1]]
        return self.strongest(rows)

    def strongest(self, rows):
        """Each monster once, with its highest amount. The strongest first."""
        experience = dict(self.experience.values())
        best = {}
        for row in rows:
            if row['monster'] not in best or row['amount'] > best[row['monster']]['amount']: best[row['monster']] = row
        return sorted(best.values(), key=lambda row: (-experience[row['monster']], row['monster']))


def chest_quests(items):
    """page name -> {name, chests, note, places: [(title, position)]}"""
    lua = (DATA / 'scripts/actions/map/quests.lua').read_text('latin-1')
    chests, fixed = parse_quests(lua)
    found = rewards(items, lua)
    names = {tuple(map(int, m.groups()[:3])): m[4] for m in re.finditer(
        r'\.x == (\d+) and fromPosition\.y == (\d+) and fromPosition\.z == (\d+) then\s+return onUseQuest\(player, item, (\w+)\)', lua)}
    on_map = find_all_on_map((DATA / 'world/map.otbm').read_bytes(), chests.keys() | {ANNIHILATOR})
    if unknown := QUEST_NAMES.keys() - on_map.keys(): sys.exit(f'QUEST_NAMES has chests that do not exist: {sorted(unknown)}')
    if missing := (chests.keys() | {ANNIHILATOR}) - on_map.keys(): sys.exit(f'these quest chests are not on the map: {sorted(missing)}')
    rows = []
    for action, places in on_map.items():
        for position, _ in places:
            storage, reward = (fixed[position][0], found[names[position]]) if action == ANNIHILATOR else (chests[action][0], found[action])
            rows.append(dict(action=action, name=QUEST_NAMES.get(action), position=position, storage=storage, rewards=reward))
    quests = {}
    for group in groups(rows):
        key = slug(group[0]['name']) if group[0]['name'] else f"chest-{group[0]['action']}"
        quests.setdefault(key, []).append(group)
    out = {}
    for key, spots in quests.items():
        # The place with the most rewards first. Keys are only the way to it.
        spots.sort(key=lambda g: -sum('key' not in r for c in g for r in c['rewards']))
        here = [c for g in spots for c in g]
        note = NOTES.get(here[0]['name'])
        # The same chest can be at more than one place. The Annihilator chests share a number, but are different.
        different = {}
        for c in here: different.setdefault(c['position'] if c['action'] == ANNIHILATOR else c['action'], c)
        # Chests with the same storage number: after one of them the others are empty.
        if len(different) > 1 and len({c['storage'] for c in different.values()}) == 1: note = 'You can take only one of the rewards.'
        title = lambda g: ', '.join(dict.fromkeys(r['name'] + (f" {r['key']}" if 'key' in r else '') for c in g for r in c['rewards']))
        out[key] = dict(name=here[0]['name'], note=note, actions={c['action']: [d['position'] for d in here if d['action'] == c['action']] for c in here},
                        titles={c['action']: title([c]) for c in here}, chests=[r for c in different.values() for r in c['rewards']],
                        places=[(title(g)[:1].upper() + title(g)[1:], g[0]['position']) for g in spots])
    return out


def npc_quests(items, npcs):
    """page name -> {name, npc, position, text, rewards, other}"""
    out = {}
    for name, npc, given, other, text in NPC_QUESTS:
        if npc not in npcs: sys.exit(f'the NPC {npc} is not on the map')
        position, lines, title = npcs[npc]
        for i in given:
            if not re.search(rf'Create\({i}\)|\bType={i}\b', lines): sys.exit(f'{npc} does not give item {i}')
        out[slug(name) if name else f'npc-{slug(npc)}'] = dict(
            name=name, npc=title, position=position, text=text, other=other,
            rewards=[dict(id=i, name=items[i]['name'], amount=n) for i, n in given.items()])
    return out


def summons(lines):
    """monster -> how many of them an NPC calls at the same time."""
    out = {}
    for text in lines:
        for name in set(found := re.findall(r'\bSummon\("([^"]+)"\)', text)): out[name.lower()] = max(out.get(name.lower(), 0), found.count(name))
    return out


def mission_places(name, chest, npcs):
    """([(title, position, reach, npc or None)], [{title, text, places: [index]}]) of a quest in MISSIONS."""
    spots, rows, used = [], [], set()
    for title, text, targets in MISSIONS[name]:
        found = []
        for t in targets:
            if isinstance(t, str):
                if t not in npcs: sys.exit(f'{name}: the NPC {t} is not on the map')
                found.append((npcs[t].name, npcs[t].position, TALK, t))
            elif isinstance(t, int):
                if not chest or t not in chest['actions']: sys.exit(f'{name}: there is no chest {t}')
                used.add(t)
                label = chest['titles'][t]
                found += [(label[:1].upper() + label[1:], p, 2, None) for p in chest['actions'][t]]
            else: found.append((*t, 2, None))
        spots += [s for s in found if s not in spots]
        rows.append(dict(title=title, **({'text': text} if text else {}), places=[spots.index(s) for s in found]))
    if chest and (missing := chest['actions'].keys() - used): sys.exit(f'{name}: these chests are in no mission: {sorted(missing)}')
    return spots, rows


def kind(places):
    """'chest' if the route is the whole quest, 'puzzle' if there is something on the way that a route cannot explain."""
    steps = [s for p in places for s in p.get('steps', [])]
    texts = [s.get('how', '') for s in steps] + [n['text'] for s in steps for n in s.get('needs', [])]
    known = all('steps' in p for p in places)
    return 'chest' if known and not any(re.match('Use a lever|A script|Step on the magic|Quest door', t) for t in texts) else 'puzzle'


def key_sources(chests, npcs):
    """key number -> a text"""
    sellers = {}
    for _, npc in sorted(npcs.items()):
        for number in set(re.findall(r'\bData=(\d{4})\b', npc.lines)): sellers.setdefault(int(number), []).append(npc.name)
    out = {number: f"the NPC {' or '.join(names)}" for number, names in sellers.items()}
    for q in chests.values():
        for r in q['chests']:
            if 'key' in r: out[r['key']] = f"a chest of the {q['name']}" if q['name'] else 'a chest'
    return out


def build():
    if not (DATA / 'world/map.otbm').is_file():
        sys.exit(f"{DATA / 'world/map.otbm'} is missing: extract gameserver/data/world.7z first")
    items = load_items()
    # The server calls all runes "spell rune".
    for f in SPELLS.glob('*.json'):
        if rune := json.loads(f.read_text('utf-8')).get('rune'): items[rune['id']]['name'] = rune['name']
    loaded = list(load_npcs())
    npcs = {name: Npc(position, ' '.join(line for _, line in lines), xml(f).get('name')) for name, f, position, _, lines in loaded}
    calls = {name: summons([line for _, line in lines]) for name, *_, lines in loaded}
    if unknown := MISSIONS.keys() - {q[0] or npcs[q[1]].name for q in NPC_QUESTS}: sys.exit(f'MISSIONS has quests that are not in NPC_QUESTS: {unknown}')
    from_chests, from_npcs = chest_quests(items), npc_quests(items, npcs)
    sources = key_sources(from_chests, npcs)
    usual, sides = Guide(sources), {name: Guide(sources, side) for name, side in SIDES.items()}
    out, titles = {}, set()
    for key in sorted(from_chests.keys() | from_npcs.keys()):
        c, n = from_chests.get(key), from_npcs.get(key)
        missions, guide = None, sides.get(n and n['name'], usual)
        if n and (known := n['name'] or n['npc']) in MISSIONS: spots, missions = mission_places(known, c, npcs)
        else: spots = ([(n['npc'], n['position'], TALK, None)] if n else []) + ([(title, position, 2, None) for title, position in c['places']] if c else [])
        places, dangers, town = [], [], None
        for title, position, reach, npc in spots:
            found = guide.route(position, reach)
            row = dict(title=title, position=list(position), text=place(*position))
            if found:
                start, here, route = found
                dangers += here
                town = town or start
                row.update({'from': start}, **route)
            elif (i := guide.router.closest(position, guide.router.walk, 2)) >= 0: dangers += guide.dangers([pathfinder.pos(guide.router.keys[i])])[0]
            if called := guide.called(calls.get(npc), position):
                row['calls'] = called
                dangers += [dict(d, dangerous=True) for d in called]
            places.append(row)
        first = n['position'] if n else spots[0][1]
        if n and (found := guide.route(n['position'], TALK)): town = found[0]
        town = town or nearest_town(*first[:2])
        name = (c or n)['name']
        if not name:
            got = (c['chests'] if c else n['rewards'])[0]
            name = f"{got['name'][:1].upper()}{got['name'][1:]}" + (f" {got['key']}" if 'key' in got else f' near {town}')
            if name in titles: name += f' ({first[0]}, {first[1]})'
        titles.add(name)
        out[key] = dict(
            name=name, kind='missions' if n else kind(places), town=town, **({'npc': n['npc'], 'text': n['text'], 'rewards': n['rewards']} if n else {}),
            **({'other': n['other']} if n and n['other'] else {}), **({'chests': c['chests']} if c else {}),
            **({'note': c['note']} if c and c['note'] else {}),
            dangers=guide.strongest(dangers), **({'missions': missions} if missions else {}), places=places)
    return {k + '.json': json.dumps(q, indent=1, ensure_ascii=False) + '\n' for k, q in out.items()}


if __name__ == '__main__':
    main(__doc__, OUT, build, 'quests')
