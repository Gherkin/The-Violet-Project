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
# The names that players use, by the action number of the chest. The server has no names for most quests, so these are
# from TibiaWiki, for quests with the same rewards at the same place. Leave a chest out if no known quest fits.
QUEST_NAMES = {number: name for name, numbers in {
    'Adorned UH Rune Quest': [1181],
    "Alawar's Vault Quest": [1052, 1053, 1054, 1113, 1114],
    'Annihilator Quest': [1203],
    'Ape City Quest': [1294, 1295, 1298, 1324, 1331],
    'Banshee Quest': [1193, 1194, 1195, 1196, 1197, 1198],
    'Barbarian Axe Quest': [1080, 1081],
    'Battle Axe Quest': [1128],
    'Bear Room Quest': [1019, 1021, 1022, 1023],
    'Behemoth Quest': [1166, 1167, 1168, 1169],
    'Berserker Treasure Quest': [1082],
    'Black Knight Quest': [1049, 1050, 1154, 1208],
    'Blood Herb Quest': [1153, 1226],
    'Bright Sword Quest': [1129, 1130, 1131, 1132, 1133],
    'Captain Iglues Treasure Quest': [1058],
    'Circle Room Quest': [1135, 1136],
    'Combat Knife Quest': [1035],
    'Crusader Helmet Quest': [1137],
    'Crystal Wand Quest': [1162, 1163],
    'Dark Armor Quest': [1108],
    'Dead Archer Quest': [1037],
    'Deeper Fibula Quest': [1170, 1171, 1172, 1173, 1174, 1175],
    'Demon Helmet Quest': [1187, 1188, 1189],
    'Demona Ring Quest': [1164, 1165],
    'Desert Dungeon Quest': [1190, 1191, 1210],
    'Devil Helmet Quest': [1039, 1145, 1146, 1147],
    'Double Hero Quest': [1179, 1180],
    'Doublet Quest': [1224],
    'Draconia Quest': [1065, 1076, 1077, 1078],
    'Dragon Corpse Quest': [1024],
    'Dragon Tower Quest': [1091, 1092],
    'Edron Goblin Quest': [1084, 1085],
    'Elephant Tusk Quest': [1292],
    'Elvenbane Quest': [1072, 1073, 1074, 1075],
    "Emperor's Cookies Quest": [1014, 1015, 1016],
    'Explorer Brooch Quest': [1332],
    'Explorer Society Quest': [1312, 1314, 1319, 1326, 1328, 1329, 1330],
    'Fanfare Quest': [1060, 1061],
    'Fire Axe Quest': [1122, 1123],
    'Geomancer Quest': [1134],
    'Ghoul Room Quest': [1055, 1140, 1141],
    'Giant Smithhammer Quest': [1116, 1117, 1118, 1119],
    'Goblin Temple Quest': [1025, 1026],
    'Griffin Shield Quest': [1156, 1157, 1158],
    'Helmet of the Ancients Quest': [1261, 1262, 1263, 1264, 1265, 1266, 1267],
    'Iron Hammer Quest': [1069],
    'Iron Helmet Quest': [1121],
    'Isle of the Mists Quest': [1120],
    'Katana Quest': [1028, 1029, 1030],
    'Life Ring Quest': [1109],
    'Longsword Quest': [1093, 1094, 1095],
    'Mad Mage Room Quest': [1056, 1148, 1149, 1150, 1209],
    'Medusa Shield Quest': [1127],
    'Minotaur Hell Quest': [1032, 1033, 1034],
    'Mintwallin Cyclops Quest': [1057, 1143],
    'Naginata Quest': [1155],
    'Noble Armor Quest': [1151, 1152],
    'Orc Fortress Quest': [1200, 1201, 1202],
    'Orc Shaman Quest': [1099],
    'Ornamented Shield Quest': [1124, 1216],
    'Panpipe Quest': [1192, 1206],
    'Paradox Tower Quest': [1036, 1041, 1042, 1043, 1044],
    'Parchment Room Quest': [1051],
    'Pick Quest': [1031],
    'Plate Armor Quest': [1110],
    'Poison Daggers Quest': [1079],
    'Postman Quest': [1232, 1243, 1247],
    'Power Bolts Quest': [1213, 1214, 1215],
    'Power Ring Quest': [1125, 1126],
    'Present Quest': [1020],
    'Purple Tome Quest': [1159, 1160, 1161],
    'Rapier Quest': [1059],
    'Ring Quest': [1183, 1184],
    "Sam's Old Backpack Quest": [1290],
    'Scale Armor Quest': [1100],
    'Serpentine Tower Quest': [1257],
    'Shaman Treasure Quest': [1083],
    'Short Sword Quest': [1018],
    'Silver Brooch Quest': [1115],
    'Skull of Ratha Quest': [1096, 1097, 1098],
    'Spike Sword Quest': [1254],
    'Stealth Ring Quest': [1111, 1112],
    'Steel Helmet Quest': [1067, 1068, 1070, 1071],
    'Studded Legs Quest': [1027],
    'Studded Shield Quest': [1017],
    'Thais Lighthouse Quest': [1106, 1107],
    'Throwing Star Quest': [1144],
    'Time Ring Quest': [1088, 1089, 1090],
    'Torch Quest': [1223],
    'Triangle Tower Quest': [1253],
    'Troll Cave Quest': [1086, 1087],
    'Vampire Shield Quest': [1176, 1177, 1178],
    'Voodoo Doll Quest': [1138, 1139],
    'Wedding Ring Quest': [1185, 1186],
    'White Raven Monastery Quest': [1207, 1221, 1225],
}.items() for number in numbers}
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
SHOP_QUESTS = {'blue': 'Blue Djinn Quest', 'green': 'Green Djinn Quest'}


def kind_of(item):
    """The folder of an item, or None if it has no page."""
    if item.get('weapontype') == 'wand' and item['name'].endswith(' rod'): return 'rods'
    return KINDS.get(item.get('weapontype') or item.get('slottype'))


def nearest_town(x, y):
    """Rookgaard is an island: east of it, at the lighthouse of Thais, it can be the nearest but is not the right one."""
    return min((t for t in TOWNS if t != 'Rookgaard' or x < 32200), key=lambda t: max(abs(TOWNS[t][0] - x), abs(TOWNS[t][1] - y)))


def place(x, y, z):
    """Like "5 tiles east and 12 tiles south of Thais, 2 floors underground"."""
    town = nearest_town(x, y)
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
    return find_all_on_map(raw, {action}).get(action, [])


def find_all_on_map(raw, actions):
    """action number -> [((x, y, z), item)] of the items on the map, for these action numbers."""
    plain = lambda b: re.sub(rb'\xfd(.)', rb'\1', b, flags=re.S)

    def node_before(end, kinds):
        while (end := max(raw.rfind(b'\xfe' + k, 0, end) for k in kinds)) >= 0:
            before = raw[max(0, end - 64):end]
            if (len(before) - len(before.rstrip(b'\xfd'))) % 2 == 0:  # else it is an escaped byte
                return plain(raw[end + 1:end + 20])
        raise ValueError('broken map file')

    out = {}
    # A map item node: 6, item number, then attribute 4 with the action number.
    for m in re.finditer(rb'\xfe\x06((?:\xfd.|[^\xfd-\xff]){2})\x04((?:\xfd.|[^\xfd-\xff]){2})', raw, re.S):
        action = struct.unpack('<H', plain(m[2]))[0]
        if action not in actions: continue
        tile = node_before(m.start(), (b'\x05', b'\x0e'))
        x, y, z = struct.unpack_from('<HHB', node_before(m.start(), (b'\x04',)), 1)
        out.setdefault(action, []).append(((x + tile[1], y + tile[2], z), struct.unpack('<H', plain(m[1]))[0]))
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

    on_map = find_all_on_map(raw, chests.keys() | {1203})
    for action, reward in chests.items():
        if any(i in wanted for i, _ in reward[1]):
            found = on_map.get(action)
            if not found: sys.exit(f'the quest chest with action {action} is not on the map')
            for position, container in found: add(action, position, container, reward)
    shared = {p: i for p, i in on_map[1203]}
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
