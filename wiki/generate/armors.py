#!/usr/bin/env python3
"""Write one JSON file per body armor, helmet and legs to src/data/armors, from the server data.

  armors.py          write the files
  armors.py --check  only report whether the files are up to date

Run monsters.py first, the drops come from its files.
"""
import json, re, struct, sys

from monsters import DATA, OUT as MONSTERS, WIKI, load_items, load_shops, main, slug, xml
from loot_value import NPC_GROUPS, TOWNS

OUT = WIKI / 'src/data/armors'
KINDS = {'body': 'body-armors', 'head': 'helmets', 'legs': 'legs'}  # slot -> folder and address
# Only names that the server files use: quests.lua, and explorer.ndb for the spectral dress.
QUEST_NAMES = {1203: 'Annihilator', 1319: 'Explorer Society'}
# What to do for an item that an NPC gives, by behavior file and item number. The build stops if one is missing here.
NPC_REWARDS = {
    ('seymour.npc', 2480): ('Seymour', 'Give a present to {npc}, {place}.'),
    ("lee'delle.npc", 2468): ("Lee'Delle", 'Give a honey flower to {npc}, {place}.'),
    ('kevin.npc', 2665): ('Kevin', 'Do the first missions for the post guild and advance to postman. {npc} gives you the hat, {place}.'),
}
# helmet_of_the_ancients.lua: with a small ruby, item 2342 turns into 2343 for a while.
HELMET, GLOWING_HELMET = 2342, 2343
SHOP_QUESTS = {'blue': 'Blue Djinn quest', 'green': 'Green Djinn quest'}


def place(x, y, z):
    """Like "in or near Thais, 5 tiles east and 12 tiles south of its centre, 2 floors underground"."""
    town = min(TOWNS, key=lambda t: max(abs(TOWNS[t][0] - x), abs(TOWNS[t][1] - y)))
    dx, dy = x - TOWNS[town][0], y - TOWNS[town][1]
    tiles = lambda d, plus, minus: f"{abs(d)} tile{'s' if abs(d) != 1 else ''} {plus if d > 0 else minus}"
    way = ' and '.join(t for d, t in ((dx, tiles(dx, 'east', 'west')), (dy, tiles(dy, 'south', 'north'))) if d)
    floors = abs(z - 7)
    level = f"{floors} floor{'s' if floors != 1 else ''} {'underground' if z > 7 else 'up'}" if floors else 'on the ground floor'
    return f'{way} of {town}, {level}' if way else f'{town}, {level}'


def parse_quests(lua):
    """(chests, fixed): rewards by action number, and by position for chests that share a number.

    A reward is (storage number, [(item, amount), ...]). The first item holds the others."""
    lua = re.sub(r'--\[\[.*?\]\]', '', lua, flags=re.S)

    def reward(text):
        text = re.sub(r'"(?:\\.|[^"\\])*"', '""', text)
        found = re.findall(r'\{id = (\d+)(?:, count = (\d+))?', text)
        return int(re.search(r'storageValue = (\d+)', text)[1]), [(int(i), int(c or 1)) for i, c in found]

    chests = {int(m[1]): reward(m[2]) for m in re.finditer(r'^\t\[(\d+)\] = \{\n(.*?)^\t\},', lua, re.S | re.M)}
    named = {m[1]: reward(m[2]) for m in re.finditer(r'^local (\w+) = \{\n(\tstorageValue.*?)^\}', lua, re.S | re.M)}
    fixed = {tuple(map(int, m.groups()[:3])): named[m[4]] for m in re.finditer(
        r'\.x == (\d+) and fromPosition\.y == (\d+) and fromPosition\.z == (\d+) then\s+return onUseQuest\(player, item, (\w+)\)', lua)}
    return chests, fixed


def find_on_map(raw, action):
    """[((x, y, z), item)] of the items on the map with this action number."""
    esc = lambda b: b''.join(b'\xfd' + bytes([c]) if c >= 0xFD else bytes([c]) for c in b)
    plain = lambda b: re.sub(rb'\xfd(.)', rb'\1', b, flags=re.S)

    def node_before(end, kinds):
        while (end := max(raw.rfind(b'\xfe' + k, 0, end) for k in kinds)) >= 0:
            before = raw[max(0, end - 64):end]
            if (len(before) - len(before.rstrip(b'\xfd'))) % 2 == 0:  # else it is an escaped byte
                return plain(raw[end + 1:end + 20])
        raise ValueError('broken map file')

    out = []
    # A map item node: 6, item number, then attribute 4 with the action number.
    for m in re.finditer(rb'\xfe\x06((?:\xfd.|[^\xfd-\xff]){2})\x04' + re.escape(esc(struct.pack('<H', action))), raw, re.S):
        tile = node_before(m.start(), (b'\x05', b'\x0e'))
        x, y, z = struct.unpack_from('<HHB', node_before(m.start(), (b'\x04',)), 1)
        out.append(((x + tile[1], y + tile[2], z), struct.unpack('<H', plain(m[1]))[0]))
    return out


def quests(items, wanted):
    """item number -> list of quests that give it."""
    chests, fixed = parse_quests((DATA / 'scripts/actions/map/quests.lua').read_text('latin-1'))
    raw = (DATA / 'world/map.otbm').read_bytes()
    label = lambda i, count: (f'{count}× ' if count > 1 else '') + items[i]['name']
    # Chests with the same storage number: after one of them the others are empty.
    rewards = [*chests.values(), *fixed.values()]
    out = {}

    def add(action, position, container, reward):
        storage, content = reward
        for i, _ in content:
            if i not in wanted: continue
            text = f"Use the {items[container]['name']} {place(*position)} {position}."
            also = [label(*c) for c in content[1:] if c[0] != i]
            others = [label(*(c[1] if len(c) > 1 else c[0])) for s, c in rewards if s == storage and c is not content]
            if also: text += f" You also get: {', '.join(also)}."
            if others: text += f" You can take only one reward. The others are: {', '.join(others)}."
            out.setdefault(i, []).append(dict(**({'name': QUEST_NAMES[action]} if action in QUEST_NAMES else {}), text=text))

    for action, reward in chests.items():
        if any(i in wanted for i, _ in reward[1]):
            found = find_on_map(raw, action)
            if not found: sys.exit(f'the quest chest with action {action} is not on the map')
            for position, container in found: add(action, position, container, reward)
    shared = {p: i for p, i in find_on_map(raw, 1203)}
    for position, reward in fixed.items():
        if any(i in wanted for i, _ in reward[1]): add(1203, position, shared[position], reward)
    return out


def npc_rewards(wanted):
    """item number -> list of rewards that an NPC gives without a price."""
    where = {s.get('npcname').lower(): tuple(int(s.get('center' + k)) for k in 'xyz')
             for s in xml(DATA / 'world/spawns.xml') if s.get('npcname')}
    out = {}
    for f in sorted((DATA / 'npc/behavior').iterdir()):
        if not f.is_file(): continue
        for line in f.read_text('latin-1').splitlines():
            if line.strip().startswith('#'): continue
            for i in map(int, re.findall(r'\bCreate\((\d+)', re.sub(r'"[^"]*"', '', line))):
                if i not in wanted: continue
                if (f.name, i) not in NPC_REWARDS: sys.exit(f'{f.name} gives item {i}: add it to NPC_REWARDS')
                npc, text = NPC_REWARDS[f.name, i]
                out.setdefault(i, []).append(dict(text=text.format(npc=npc, place=place(*where[npc.lower()]))))
    return out


def ancient_helmet(items):
    """The quest entry of the helmet that is made from pieces."""
    lua = (DATA / 'scripts/movements/map/ankrahmun/helmet_of_the_ancients_final.lua').read_text('latin-1')
    m = re.search(rf'createItem\({HELMET}, 1, \{{x = (\d+), y = (\d+), z = (\d+)\}}', lua)
    position = tuple(map(int, m.groups()))
    pieces = [items[int(i)]['name'] for i in re.findall(r'removeItemInPosition\(\{.*?\}, (\d+)\)', lua)]
    return dict(text=f"Put these {len(pieces)} pieces on one tile {place(*position)} {position}: {', '.join(pieces)}.")


def raid_drops():
    """item number -> drops that a monster only has during a raid."""
    out = {}
    for ref in xml(DATA / 'raids/raids.xml'):
        for spawn in xml(DATA / 'raids' / ref.get('file')):
            for m in ([spawn] if spawn.tag == 'singlespawn' else spawn.findall('monster')):
                for l in m.findall('loot'):
                    x, y, z = (int(spawn.get(k) or spawn.get('center' + k)) for k in 'xyz')
                    out.setdefault(int(l.get('item')), []).append(
                        dict(monster=slug(m.get('name')), chance=int(l.get('chance'))/1000, raid=place(x, y, z)))
    return out


def shop_rows(offers, cheapest_first):
    need = {n: text for g, text in SHOP_QUESTS.items() for n in NPC_GROUPS[g]}
    rows = [dict(npc=n.title(), town=t, price=p, **({'quest': need[n]} if n in need else {})) for p, n, t in offers]
    return sorted(rows, key=lambda r: (r['price'] if cheapest_first else -r['price'], r['npc']))


def build():
    for name in ('spawns.xml', 'map.otbm'):
        if not (DATA / 'world' / name).is_file():
            sys.exit(f"{DATA / 'world' / name} is missing: extract gameserver/data/world.7z first")
    items = load_items()
    texts = {int(e.get('id')): a.get('value') for e in xml(DATA / 'items/items.xml') if e.get('id')
             for a in e if a.get('key') == 'description'}
    wanted = {i for i, item in items.items() if item.get('slottype') in KINDS} - {GLOWING_HELMET}
    sellers, buyers = load_shops(set(), set(), npc_sells=True), load_shops(set(), set())
    from_quests, from_raids = quests(items, wanted), raid_drops()
    for i, rows in npc_rewards(wanted).items(): from_quests.setdefault(i, []).extend(rows)
    from_quests.setdefault(HELMET, []).append(ancient_helmet(items))
    monsters = {f.stem: json.loads(f.read_text('utf-8')) for f in MONSTERS.glob('*.json')}
    out = {}
    for i in sorted(wanted):
        item = items[i]
        key = f"{KINDS[item['slottype']]}/{slug(item['name'])}"
        if key in out: sys.exit(f'two items have the page name {key}')
        drops = [dict(monster=k, chance=l['chance']) for k, m in monsters.items() for l in m['loot'] if l['id'] == i]
        out[key] = dict(
            id=i, name=item['name'], **({'description': texts[i]} if i in texts else {}),
            armor=int(item.get('armor', 0)), weight=int(item['weight'])/100,
            **({'boost': dict(item='small ruby', armor=int(items[GLOWING_HELMET]['armor']),
                              minutes=int(items[GLOWING_HELMET]['duration'])//60)} if i == HELMET else {}),
            absorbs={k.removeprefix('absorbpercent'): int(v) for k, v in item.items() if k.startswith('absorbpercent')},
            drops=sorted(drops + from_raids.get(i, []), key=lambda d: (-d['chance'], d['monster'])),
            sellers=shop_rows(sellers.get(i, []), True), buyers=shop_rows(buyers.get(i, []), False),
            quests=from_quests.get(i, []))
    return {k + '.json': json.dumps(a, indent=1, ensure_ascii=False) + '\n' for k, a in out.items()}


if __name__ == '__main__':
    main(__doc__, OUT, build, 'armors')
