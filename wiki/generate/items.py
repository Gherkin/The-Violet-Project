#!/usr/bin/env python3
"""Write one JSON file per armor, weapon, shield, ring and amulet to src/data/items, from the server data.

  items.py          write the files
  items.py --check  only report whether the files are up to date

Run monsters.py first, the drops come from its files.
"""
import json, re, struct, sys

from monsters import DATA, ELEMENT, OUT as MONSTERS, WIKI, load_items, load_shops, main, over_time, slug, xml
from loot_value import NPC_GROUPS, TOWNS, load_npcs

OUT = WIKI / 'src/data/items'
# Slot or weapon type -> folder and address. Rods have the type wand.
KINDS = {'body': 'body-armors', 'head': 'helmets', 'legs': 'legs', 'sword': 'swords', 'axe': 'axes', 'club': 'clubs',
         'wand': 'wands', 'distance': 'distance-weapons', 'ammunition': 'distance-weapons',
         'shield': 'shields', 'ring': 'rings', 'necklace': 'amulets'}
# Only names that the server files use: quests.lua, and explorer.ndb for the spectral dress.
QUEST_NAMES = {1203: 'Annihilator', 1319: 'Explorer Society'}
# What to do for an item that an NPC gives, by item number. The generator stops if one is missing here.
FREE_SAMPLE = 'Every {} gets one for free, only once. Ask one of these: {{npc}}.'
NPC_REWARDS = {
    2190: FREE_SAMPLE.format('sorcerer'),
    2182: FREE_SAMPLE.format('druid'),
    2266: 'Bring a pan to {npc}.',
    2168: 'Tell {npc}, about the plans of Gamel the rebel, and give up the magic crystal.',
    2406: 'Bring the lost notebook to {npc}.',
    2468: 'Give a honey flower to {npc}.',
    2480: 'Give a present to {npc}.',
    2526: 'Give a banana to {npc}.',
    2665: 'Do the first missions for the post guild and advance to postman. You get the hat from {npc}.',
}
# From firstlogin.lua and snowheap.lua.
OTHER_SOURCES = {
    2111: 'Use a snow heap.',
    2382: 'New characters start with one.',
    2485: 'New female characters start with one.',
    2650: 'New male characters start with one.',
}
# helmet_of_the_ancients.lua: with a small ruby, item 2342 turns into 2343 for a while.
HELMET, GLOWING_HELMET = 2342, 2343
# droploot.lua
SCRIPT_EFFECTS = {2173: 'If you die, you lose only the amulet and keep your other items. It does not work with a red skull'}
SHOP_QUESTS = {'blue': 'Blue Djinn quest', 'green': 'Green Djinn quest'}


def kind_of(item):
    """The folder of an item, or None if it has no page."""
    if item.get('weapontype') == 'wand' and item['name'].endswith(' rod'): return 'rods'
    return KINDS.get(item.get('weapontype') or item.get('slottype'))


def place(x, y, z):
    """Like "5 tiles east and 12 tiles south of Thais, 2 floors underground"."""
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
        for i in dict.fromkeys(i for i, _ in content):
            if i not in wanted: continue
            amount = sum(c for j, c in content if j == i)
            text = f"Use the {items[container]['name']} {place(*position)} {position}."
            also = [label(*c) for c in content[1:] if c[0] != i]
            others = [label(*(c[1] if len(c) > 1 else c[0])) for s, c in rewards if s == storage and c is not content]
            if amount > 1: text += f' You get {amount}.'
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
    """item number -> what to do for it, for items that an NPC gives without a price."""
    givers = {}
    for name, _, position, town, lines in load_npcs():
        for _, line in lines:
            line = re.sub(r'"[^"]*"', '', line)
            given = re.findall(r'\bCreate\((\d+)', line)
            if re.search(r'\bCreate\(Type\)', line): given += re.findall(r'\bType=(\d+)', line)
            for i in map(int, given):
                if i in wanted: givers.setdefault(i, {})[name.title()] = position, town
    if missing := givers.keys() - NPC_REWARDS.keys(): sys.exit(f'an NPC gives these items, add them to NPC_REWARDS: {missing}')
    out = {}
    for i, npcs in givers.items():
        who = ', '.join(f'{n} ({town})' for n, (_, town) in sorted(npcs.items()))
        if len(npcs) == 1: who = ''.join(f'{n}, {place(*position)}' for n, (position, _) in npcs.items())
        out[i] = dict(text=NPC_REWARDS[i].format(npc=who))
    return out


def weapon_scripts():
    """item number -> values that are only in the weapon scripts."""
    out = {}
    for f in sorted((DATA / 'scripts/weapons').glob('*.lua')):
        for text in f.read_text('latin-1').split('local weapon = ')[1:]:
            get = lambda name: (re.search(rf'weapon:{name}\((.*?)\)', text) or [None, None])[1]
            row = {}
            if get('damage'):
                lo, hi = map(int, get('damage').split(','))
                row['magic'] = dict(element=ELEMENT[get('element').strip('"')], min=lo, max=hi, mana=int(get('mana')),
                                    level=int(get('level')), vocation=re.search(r'"(.*?)", true', text)[1])
            if get('breakChance'): row['breaks'] = int(get('breakChance'))
            out[int(get('id'))] = row
    return out


def spells(items):
    """item number -> spells that make it."""
    out = {}
    for f in sorted((DATA / 'scripts/spells/conjuring').glob('*.lua')):
        text = f.read_text('latin-1')
        get = lambda name: re.search(rf'spell:{name}\((.*?)\)', text)[1]
        for source, made, amount in re.findall(r'conjureItem\(spell, (\d+), (\d+), (\d+)\)', text):
            row = dict(name=get('name').strip('"'), words=get('words').strip('"').replace(',', ''), mana=int(get('mana')),
                       vocations=re.findall(r'"(.*?)"', get('vocation')), amount=int(amount))
            if int(source): row['from'] = items[int(source)]['name']
            out.setdefault(int(made), []).append(row)
    return out


def weapon(i, item, items, scripts):
    """The values that only weapons have."""
    kind = item.get('weapontype')
    if not kind: return {}
    if kind == 'shield': return {'defense': int(item['defense'])}
    out = {k: int(item[k]) for k in ('attack', 'defense') if k in item}
    out['twoHanded'] = item.get('slottype') == 'two-handed'
    if 'range' in item: out['range'] = int(item['range'])
    if kind == 'ammunition': out['ammoFor'] = {'arrow': 'bow', 'bolt': 'crossbow'}[item['ammotype']]
    elif 'ammotype' in item: out['shoots'] = item['ammotype']
    if 'charges' in item: out['charges'] = int(item['charges'])
    if 'duration' in item: out['lasts'] = dict(seconds=int(item['duration']), into=items[int(item['decayto'])]['name'])
    if 'poisondamagecycles' in item: out['poison'] = over_time('poison', int(item['poisondamagecycles']), 0)[1]
    return {**out, **scripts.get(i, {})}


def absorbs(item):
    """Element -> percent. Items::parseItemNode: "magic" is energy, fire and poison."""
    out = {}
    for key, value in item.items():
        if key.startswith('absorbpercent'):
            kind = key.removeprefix('absorbpercent')
            for element in ('energy', 'fire', 'poison') if kind == 'magic' else (ELEMENT[kind],):
                out[element] = out.get(element, 0) + int(value)
    return out


def jewelry(i, item, items):
    """The values that only rings and amulets have. A ring turns into another item while you wear it."""
    if item.get('slottype') not in ('ring', 'necklace'): return {}
    worn = items[int(item['transformequipto'])] if 'transformequipto' in item else item
    effects = [f'+{worn[k]} {name}' for k, name in (
        ('skillfist', 'fist fighting'), ('skillsword', 'sword fighting'), ('skillaxe', 'axe fighting'),
        ('skillclub', 'club fighting')) if k in worn]
    # Creature::getSpeed counts it twice, and each level gives 1 (Player::updateBaseSpeed).
    if 'speed' in worn: effects.append(f"+{2*int(worn['speed'])} speed, as much as {worn['speed']} levels")
    for kind in ('health', 'mana'):
        if kind + 'gain' in worn:
            seconds = int(worn[kind + 'ticks'])//1000
            effects.append(f"+{worn[kind + 'gain']} {kind} every {f'{seconds} seconds' if seconds > 1 else 'second'}")
    if 'manashield' in worn: effects.append('Damage takes your mana first, and then your health')
    if 'invisible' in worn: effects.append('You are invisible')
    if 'suppressdrunk' in worn: effects.append('You do not get drunk')
    if i in SCRIPT_EFFECTS: effects.append(SCRIPT_EFFECTS[i])
    return dict(effects=effects, **({'armor': int(item['armor'])} if 'armor' in item else {}),
                **({'charges': int(item['charges'])} if 'charges' in item else {}),
                **({'wearMinutes': int(worn['duration'])/60} if 'duration' in worn else {}))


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
    wanted = {i for i, item in items.items() if kind_of(item) and 'transformdeequipto' not in item} - {GLOWING_HELMET}
    sellers, buyers = load_shops(set(), set(), npc_sells=True), load_shops(set(), set())
    from_quests, from_raids = quests(items, wanted), raid_drops()
    for i, row in npc_rewards(wanted).items(): from_quests.setdefault(i, []).append(row)
    scripts, made = weapon_scripts(), spells(items)
    from_quests.setdefault(HELMET, []).append(ancient_helmet(items))
    monsters = {f.stem: json.loads(f.read_text('utf-8')) for f in MONSTERS.glob('*.json')}
    out = {}
    for i in sorted(wanted):
        item = items[i]
        key = f"{kind_of(item)}/{slug(item['name'])}"
        if key in out: sys.exit(f'two items have the page name {key}')
        drops = [dict(monster=k, chance=l['chance'], **({'max': l['max']} if l['max'] > 1 else {})) for k, m in monsters.items() for l in m['loot'] if l['id'] == i]
        out[key] = dict(
            id=i, name=item['name'], **({'description': texts[i]} if i in texts else {}),
            **(weapon(i, item, items, scripts) or jewelry(i, item, items) or {'armor': int(item.get('armor', 0))}), weight=int(item['weight'])/100,
            **({'boost': dict(item='small ruby', armor=int(items[GLOWING_HELMET]['armor']),
                              minutes=int(items[GLOWING_HELMET]['duration'])//60)} if i == HELMET else {}),
            absorbs=absorbs(item),
            drops=sorted(drops + from_raids.get(i, []), key=lambda d: (-d['chance'], d['monster'])),
            sellers=shop_rows(sellers.get(i, []), True), buyers=shop_rows(buyers.get(i, []), False),
            quests=from_quests.get(i, []), spells=made.get(i, []),
            **({'other': OTHER_SOURCES[i]} if i in OTHER_SOURCES else {}))
    return {k + '.json': json.dumps(a, indent=1, ensure_ascii=False) + '\n' for k, a in out.items()}


if __name__ == '__main__':
    main(__doc__, OUT, build, 'items')
