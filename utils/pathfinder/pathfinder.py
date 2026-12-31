#!/usr/bin/env python3
"""Fastest walking route between two places, from the server's own map.

  pathfinder.py 33308,32284,7                    from the closest town
  pathfinder.py 33308,32284,7 --from Darashia    from a town (or from x,y,z)
  pathfinder.py 33308,32284,7 --image route.png  also draw the route
  pathfinder.py --towns                          list the towns
"""
import argparse, math, pickle, re, struct, sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / 'gameserver/data'
CACHE = HERE / 'cache/map.pickle'
SOURCES = [DATA / 'world/map.otbm', DATA / 'items/items.otb', DATA / 'items/items.xml',
           DATA / 'scripts/movements', Path(__file__).resolve()]

# Item ids, from the tables in data/lib/core and data/scripts
CLOSED = {1210, 1213, 1232, 1235, 1250, 1253, 3536, 3545, 4914, 4917, 1539, 1541}
LOCKED = {1209, 1212, 1231, 1234, 1249, 1252, 3535, 3544, 4913, 4916}
QUEST = {1223, 1225, 1241, 1243, 1255, 1257, 3542, 3551}
LEVEL = {1227, 1229, 1245, 1247, 1259, 1261, 3540, 3549}
LEVEL_OPEN = {i + 1 for i in LEVEL}
LADDERS, GRATE = {1386, 3678}, 430
ROPE, SHOVEL, FALL = {384, 418}, {468, 481, 483}, {293, 461, 3310}
MACHETE, FALSE_WALL = {2782, 3985, 1499}, {464, 466}
AID_SANDHOLE, AID_PICKHOLE, AID_STONE, AID_BLOCK = 4002, 4003, 4004, 4005
# Extra cost in seconds of a lever, a tile that only works sometimes, or a trip with an NPC: only if there is no other way.
LAST_RESORT = 1200
# Extra cost in seconds of stairs, holes, ladders and teleports, so that a route goes around a hill and not over it.
FLOOR_CHANGE = 5
DOWN, NORTH, SOUTH, EAST, WEST = 1, 2, 4, 8, 16
FLOOR = {'down': DOWN, 'north': NORTH, 'south': SOUTH, 'east': EAST, 'west': WEST}

# Obstacles on a tile: extra cost in seconds, and what to tell the user.
# Doors that may not open for you cost a lot, so they are only used if there is no other way.
CLEAR, DOOR, KEY, QDOOR, LDOOR, CUT, STONE, FIELD, BOX, SCRIPT = range(10)
OBSTACLE = {DOOR: (.5, 'door'), KEY: (3600, 'LOCKED DOOR, needs a key'), QDOOR: (3600, 'QUEST DOOR'),
            LDOOR: (0, 'level door'), CUT: (2, 'cut a way through with a machete'), STONE: (10, 'break a stone with a pick'),
            FIELD: (5, 'magic field'), BOX: (5, 'push an object away'), SCRIPT: (0, 'tile with a script')}
SHOWN = {KEY, QDOOR, LDOOR, CUT, STONE, FIELD, BOX, SCRIPT}
ATTR_SIZE = {4: 2, 5: 2, 8: 5, 10: 2, 12: 1, 14: 1, 15: 1, 16: 4, 17: 1, 18: 4, 20: 4, 21: 4, 22: 2,
             23: 2, 24: 2, 25: 2, 26: 2, 27: 2, 28: 2}
NODE = re.compile(rb'\xfe(.)((?:[^\xfd-\xff]++|\xfd.)*+)(\xff*)', re.S)
ESCAPE = re.compile(rb'\xfd(.)', re.S)


def key(x, y, z): return z << 32 | y << 16 | x
def pos(k): return int(k) & 0xffff, int(k) >> 16 & 0xffff, int(k) >> 32


def attributes(props):
    """Attributes of a map item, up to the first unknown one."""
    out, p = {}, 2
    while p < len(props):
        a = props[p]; p += 1
        if a in (6, 7, 19): n = 2 + struct.unpack_from('<H', props, p)[0]
        elif a in ATTR_SIZE: n = ATTR_SIZE[a]
        else: break
        out[a] = props[p:p+n] if n > 4 else int.from_bytes(props[p:p+n], 'little')
        p += n
    return out


def nodes(raw):
    """(depth, type, properties) of each node in an OTB/OTBM file."""
    depth = 0
    for m in NODE.finditer(raw, 4):
        props = m[2]
        yield depth, m[1][0], ESCAPE.sub(rb'\1', props) if b'\xfd' in props else props
        depth += 1 - len(m[3])


def load_items():
    items = {}  # id -> [is ground, blocks, movable, ground speed, minimap color, floor change, is field, is teleport]
    for depth, group, p in nodes((DATA / 'items/items.otb').read_bytes()):
        if depth == 0: continue
        flags, at, i = struct.unpack_from('<I', p)[0], {}, 4
        while i + 3 <= len(p):
            n = struct.unpack_from('<H', p, i + 1)[0]
            at[p[i]] = int.from_bytes(p[i+3:i+3+n], 'little') if n <= 4 else 0
            i += 3 + n
        if 0x10 in at:
            items[at[0x10]] = [group == 1, bool(flags & 1), bool(flags & 64), at.get(0x14, 0), at.get(0x21, 0), 0, group == 8, group == 7]
    text = (DATA / 'items/items.xml').read_text('latin-1')
    for e in ET.fromstring(re.sub(r'<\?xml.*?\?>', '', text, count=1)):
        first = int(e.get('id') or e.get('fromid') or 0)
        for i in range(first, int(e.get('id') or e.get('toid') or first) + 1):
            it = items.get(i)
            if not it: continue
            for a in e:
                k, v = (a.get('key') or '').lower(), (a.get('value') or '').lower()
                if k == 'floorchange': it[5] |= FLOOR.get(v, 0)
                elif k == 'moveable': it[2] = v in ('1', 'true')
                elif k in ('blocking', 'blocksolid'): it[1] = v in ('1', 'true')
                elif k == 'field': it[6] = True
                elif k == 'type' and v == 'teleport': it[7] = True
    return items


def load_scripts():
    """Action ids of tiles that move you when you step on them -> (destination or None, script name)."""
    out = {}
    for f in (DATA / 'scripts/movements/map').rglob('*.lua'):
        for part in f.read_text('latin-1').split('MoveEvent()')[1:]:
            m = re.search(r'onStepIn\(.*?\)\s*(.*)', part, re.S)
            go = m and re.search(r'doRelocate\(item:getPosition\(\),\s*\{x = (\d+), y = (\d+), z = (\d+)\}\)', m[1])
            if not go: continue
            always = re.match(r'(if creature:isPlayer\(\) then\s*)?doRelocate', m[1])
            for ids in re.findall(r':aid\(([\d, ]+)\)', part):
                for a in ids.split(','):
                    out[int(a)] = (key(*map(int, go.groups())) if always else None, f.stem)
    return out


POSITION = r'\{x ?= ?(\d+), y ?= ?(\d+), z ?= ?(\d+)\}'


def load_extras(world):
    """Ways that need more than walking: {'opens': {tile: text}, 'ways': [(from, to or None, floor change, text)]}.

    The scripts have conditions that are not checked here, such as a lever, an item on an altar or a finished mission."""
    items, opens, ways = load_items(), {}, []
    at = lambda m: key(*map(int, m))
    tiles = {}  # action id -> tiles
    for k, a in world['aids'].items(): tiles.setdefault(a, []).append(k)
    for folder in ('actions/map', 'movements/map'):
        for f in sorted((DATA / 'scripts' / folder).rglob('*.lua')):
            text, name = f.read_text('latin-1'), f.stem.replace('_', ' ')
            how = 'use a lever or switch' if folder == 'actions/map' else 'a script opens the way'
            if 'quests' == f.stem or 'home' in f.stem: continue
            for a, b in ((at(m[:3]), at(m[3:])) for m in re.findall(rf'doRelocate\({POSITION}, ?{POSITION}\)', text)):
                (ax, ay, az), (bx, by, bz) = pos(a), pos(b)
                if max(abs(ax - bx), abs(ay - by)) > 2 or abs(az - bz) > 1:  # else it only pushes you off the tile
                    ways.append((a, b, 0, f'{how}: it moves you ({name})'))
            for m in re.findall(rf'Game\.removeItemInPosition ?\({POSITION}', text): opens.setdefault(at(m), f'{how} ({name})')
            made = [(at(m[:3]), int(m[3])) for m in re.findall(rf'Game\.transformItemInPosition ?\({POSITION}, ?\d+, ?(\d+)', text)]
            made += [(at(m[1:]), int(m[0])) for m in re.findall(rf'Game\.createItem\((\d+), ?\d+, ?{POSITION}', text)]
            for k, i in made:
                it = items.get(i)
                if it and it[5]: ways.append((k, None, it[5], f'{how}, then take the stairs, ramp or hole ({name})'))
                elif it and not it[1]: opens.setdefault(k, f'{how} ({name})')
            for go in re.findall(rf'player:teleportTo\({POSITION}\)', text):
                for a in re.findall(r'action:aid\((\d+)\)', text):
                    for k in tiles.get(int(a), []): ways.append((k, at(go), 0, f'go down with "use" ({name})'))
            for part in text.split('MoveEvent()')[1:]:
                go = re.findall(rf'doRelocate\(item:getPosition\(\), ?{POSITION}\)', part)
                for a in {int(a) for ids in re.findall(r':aid\(([\d, ]+)\)', part) for a in ids.split(',')}:
                    for k in tiles.get(a, []):
                        for m in go: ways.append((k, at(m), 0, f'step on the magic tile ({name})'))
    sys.path.insert(0, str(HERE.parent / 'loot-value'))
    from loot_value import load_npcs
    for name, _, (x, y, z), _, lines in sorted(load_npcs(), key=lambda npc: npc[0]):
        for m in {m for _, line in lines for m in re.findall(r'\bTeleport\((\d+),(\d+),(\d+)\)', line) if 'WRONG' not in line and 'HEHE' not in line}:
            ways.append((key(x, y, z), at(m), 0, f'travel with the NPC {name.title()}'))
    return dict(opens=opens, ways=ways)


def load_map():
    stamp = [max([p.stat().st_mtime] + [f.stat().st_mtime for f in p.rglob('*')]) for p in SOURCES]
    if CACHE.is_file():
        with CACHE.open('rb') as f:
            if pickle.load(f) == stamp: return pickle.load(f)
    print('Reading the map. This is only slow the first time...', file=sys.stderr)
    items, scripts = load_items(), load_scripts()
    unknown = [False, False, True, 0, 0, 0, False, False]
    keys, speeds, colors, walk, kinds = [], [], [], [], []
    special, notes, towns, aids = [], {}, {}, {}

    def finish(k, house, stack):
        ground = speed = color = change = 0
        blocked, kind = house, CLEAR
        for i, props in stack:
            is_ground, solid, movable, sp, col, fc, field, tele = items.get(i, unknown)
            if is_ground: ground, speed = i, sp
            if col: color = col
            if fc and not change: change = fc
            at = attributes(props) if len(props) > 2 else {}
            aid = at.get(4, 0)
            if 2000 <= aid < 4000: aids[k] = aid  # levers, wells and magic tiles
            if aid == AID_BLOCK: blocked = True
            elif aid in scripts:
                dest, name = scripts[aid]
                if dest: special.append((k, 'step', dest, f'teleport ({name})'))
                else: kind, notes[k] = SCRIPT, f'tile with a script ({name})'
            if i in CLOSED: kind = max(kind, DOOR)
            elif i in LOCKED: kind, notes[k] = KEY, f"LOCKED DOOR, needs key {at.get(24, '?')}"
            elif i in QUEST: kind, notes[k] = QDOOR, f"QUEST DOOR (quest number {at.get(25, 0)}, value {at.get(26, 0) or -1})"
            elif i in LEVEL or i in LEVEL_OPEN: kind, notes[k] = LDOOR, at.get(27, 0)
            elif i in MACHETE: kind = CUT
            elif i in FALSE_WALL and aid == 4001: pass
            elif solid and aid == AID_STONE: kind = STONE
            elif field: kind = max(kind, FIELD)
            elif solid and not movable: blocked = True
            elif solid: kind = max(kind, BOX)
            if tele and 8 in at: special.append((k, 'step', key(*struct.unpack('<HHB', at[8])), 'teleport'))
            elif i in LADDERS and not aid: special.append((k, 'up', 0, 'use the ladder'))
            elif i == GRATE and not aid: special.append((k, 'below', 0, 'use the sewer grate'))
            elif i in FALL: special.append((k, 'step', k + (1 << 32), 'hidden hole: step on it to fall down'))
            elif is_ground and i in ROPE: special.append((k, 'up', 0, 'use a ROPE'))
            elif is_ground and i in SHOVEL: special.append((k, 'dig', 0, 'open the hole with a SHOVEL'))
            elif aid == AID_SANDHOLE and i == 231: special.append((k, 'dig', 0, 'dig in the sand with a SHOVEL (may take several tries)'))
            elif aid == AID_PICKHOLE and i in (354, 355): special.append((k, 'dig', 0, 'open the ground with a PICK'))
        if change and ground: special.append((k, 'stairs', change, 'take the stairs, ramp or hole'))
        keys.append(k); speeds.append(speed); colors.append(color); kinds.append(kind)
        walk.append(bool(ground) and not blocked)

    tile, base = None, (0, 0, 0)
    for depth, typ, p in nodes((DATA / 'world/map.otbm').read_bytes()):
        if typ == 6 and tile:
            if depth == tile_depth + 1: tile[2].append((p[0] | p[1] << 8, p))
            continue
        if tile: finish(*tile); tile = None
        if typ == 4: base = struct.unpack_from('<HHB', p)
        elif typ in (5, 14):
            stack, i, tile_depth = [], 6 if typ == 14 else 2, depth
            while i < len(p):
                if p[i] == 3: i += 5
                elif p[i] == 9: stack.append((p[i+1] | p[i+2] << 8, b'')); i += 3
                else: break
            tile = (key(base[0] + p[0], base[1] + p[1], base[2]), typ == 14, stack)
        elif typ == 13:
            n = struct.unpack_from('<H', p, 4)[0]
            towns[p[6:6+n].decode('latin-1')] = struct.unpack_from('<HHB', p, 6 + n)
    if tile: finish(*tile)

    order = np.argsort(np.array(keys, np.int64), kind='stable')
    pick = lambda v, t: np.array(v, t)[order]
    world = dict(keys=pick(keys, np.int64), speed=pick(speeds, np.int32), color=pick(colors, np.uint8),
                 walk=pick(walk, bool), kind=pick(kinds, np.int8), special=special, notes=notes, towns=towns, aids=aids)
    CACHE.parent.mkdir(exist_ok=True)
    with CACHE.open('wb') as f:
        pickle.dump(stamp, f); pickle.dump(world, f, protocol=5)
    return world


class Router:
    def __init__(self, world, level, extras=None, costs=None):
        """costs: position as a key -> extra seconds for that tile, instead of the usual ones. None: it is closed."""
        self.w, self.level, self.extras = world, level, extras or dict(opens={}, ways=[])
        self.keys, self.walk = world['keys'], world['walk'].copy()
        self.costs = {self.find(k): cost for k, cost in (costs or {}).items()}
        for i, cost in self.costs.items():
            if cost is None: self.walk[i] = False
        self.opened = {}  # tile number -> what opens it
        for k, text in self.extras['opens'].items():
            i = self.find(k)
            if i >= 0 and not self.walk[i]: self.walk[i], self.opened[i] = True, text
        self.build()

    def find(self, k):
        i = int(np.searchsorted(self.keys, k))
        return i if i < len(self.keys) and self.keys[i] == k else -1

    def walkable(self, k):
        i = self.find(k)
        return i >= 0 and bool(self.walk[i])

    def upstairs(self, k):
        """Position:moveUpstairs in data/lib/core/position.lua"""
        k -= 1 << 32
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (-1, 1), (1, 1), (-1, -1), (1, -1)):
            if self.walkable(k + dx + (dy << 16)): return k + dx + (dy << 16)
        return k + (1 << 16)

    def stairs(self, k, change, changes):
        """Tile::queryDestination in src/tile.cpp"""
        x, y, z = pos(k)
        if change & DOWN:
            f = changes.get(key(x, y, z + 1), 0)
            return key(x + bool(f & WEST) - bool(f & EAST), y + bool(f & NORTH) - bool(f & SOUTH), z + 1)
        return key(x + bool(change & EAST) - bool(change & WEST), y + bool(change & SOUTH) - bool(change & NORTH), z - 1)

    def build(self):
        w, keys, n = self.w, self.keys, len(self.keys)
        speed = 2 * (70 + self.level) + 80                                  # Player::updateBaseSpeed, Creature::getSpeed
        extra = np.zeros(n)
        for kind, (cost, _) in OBSTACLE.items(): extra[w['kind'] == kind] = cost
        for k, note in w['notes'].items():
            i = self.find(k)
            if w['kind'][i] == LDOOR and note > self.level: extra[i] = 3600
        for i, cost in self.costs.items(): extra[i] = cost or 0
        for i in self.opened: extra[i] = LAST_RESORT
        steptime = lambda f: .05 * ((50 + 1000 * w['speed'] * f // speed - 1) // 50)  # Creature::onCreatureMove
        straight, diagonal = steptime(1) + extra, steptime(3) + extra

        self.special = {}
        changes = {k: d for k, how, d, _ in w['special'] if how == 'stairs'}
        exits = np.ones(n, bool)  # False: you are moved on as soon as you enter
        for k, how, data, text in w['special']:
            i = self.find(k)
            if how in ('step', 'stairs'):
                j = self.find(data if how == 'step' else self.stairs(k, data, changes))
                if j >= 0 and j != i and self.walk[i]:
                    exits[i] = False
                    self.special[i, j] = (.1, text)
                continue
            dest = self.upstairs(k) if how == 'up' else k + (1 << 32) if how == 'below' else self.stairs(k, DOWN, changes)
            j = self.find(dest)
            if j < 0: continue
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    f = self.find(k + dx + (dy << 16))
                    if f >= 0 and self.walk[f]: self.special[f, j] = (1 if how in ('up', 'below') else 2, text)

        for k, to, change, text in self.extras['ways']:
            i, j = self.find(k), self.find(to or self.stairs(k, change, changes))
            if i < 0 or j < 0 or i == j: continue
            # an NPC stands on a tile that you cannot use yourself, and is often behind a counter
            reach = 3 if text.startswith('travel') else 1 if not self.walk[i] else 0
            for dy in range(-reach, reach + 1):
                for dx in range(-reach, reach + 1):
                    f = self.find(k + dx + (dy << 16))
                    if f >= 0 and self.walk[f] and f != j: self.special.setdefault((f, j), (LAST_RESORT, text))

        # A blocked tile can still be left, if stairs put you there
        src = np.flatnonzero(exits & (self.walk | np.isin(np.arange(n), [j for _, j in self.special])))
        self.special = {e: v for e, v in self.special.items() if exits[e[0]] or not v[1].startswith('use the')}
        rows, cols, cost = [], [], []
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if not dx and not dy: continue
                want = keys[src] + dx + (dy << 16)
                j = np.minimum(np.searchsorted(keys, want), n - 1)
                ok = (keys[j] == want) & self.walk[j]
                rows.append(src[ok]); cols.append(j[ok]); cost.append((diagonal if dx and dy else straight)[j[ok]])
        e = np.array(list(self.special), np.int64).reshape(-1, 2)
        rows.append(e[:, 0]); cols.append(e[:, 1]); cost.append(np.array([c + FLOOR_CHANGE for c, _ in self.special.values()]))
        cost = np.maximum(np.concatenate(cost), .01)
        self.graph = csr_matrix((cost, (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))

    def distances(self, starts):
        return dijkstra(self.graph, indices=starts, min_only=True, return_predecessors=True)

    def closest(self, p, ok, reach):
        """The tile nearest to p on its floor where ok is true."""
        x, y, z = p
        lo, hi = np.searchsorted(self.keys, [key(0, max(0, y - reach), z), key(0, y + reach + 1, z)])
        k = self.keys[lo:hi]
        d = np.maximum(abs((k & 0xffff) - x), abs((k >> 16 & 0xffff) - y))
        d = np.where(ok[lo:hi], d, 9999)
        return lo + int(d.argmin()) if len(d) and d.min() <= reach else -1


    def path(self, before, goal):
        path = [goal]
        while before[path[-1]] >= 0: path.append(int(before[path[-1]]))
        return path[::-1]

    def legs(self, path):
        """([(positions, how to go on)], [(part number, position, obstacle)])"""
        world, legs, warnings, leg = self.w, [], [], [pos(self.keys[path[0]])]
        for i, j in zip(path, path[1:]):
            p, k = pos(self.keys[j]), int(world['kind'][j])
            if (i, j) in self.special:
                text = self.special[i, j][1].replace('take the stairs', f"go {'down' if p[2] > leg[-1][2] else 'up'} the stairs")
                legs.append((leg, text)); leg = [p]
            else: leg.append(p)
            if j in self.opened: warnings.append((len(legs) + 1, p, self.opened[j]))
            elif k in SHOWN:
                note = world['notes'].get(int(self.keys[j]), OBSTACLE[k][1])
                warnings.append((len(legs) + 1, p, f'level door, level {note}' if k == LDOOR else note))
        legs.append((leg, 'arrive'))
        return legs, warnings


def heading(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    out = ([f"{abs(dy)} {'south' if dy > 0 else 'north'}"] if dy else []) + ([f"{abs(dx)} {'east' if dx > 0 else 'west'}"] if dx else [])
    return ', '.join(out) or 'same spot'


def monsters_near(path, reach=7):
    near = {(x + dx, y + dy, z) for x, y, z in path[::reach] for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1)}
    out = Counter()
    text = (DATA / 'world/spawns.xml').read_text('latin-1')
    for s in ET.fromstring(re.sub(r'<\?xml.*?\?>', '', text, count=1)):
        if s.get('monstername') and (int(s.get('centerx')), int(s.get('centery')), int(s.get('centerz'))) in near:
            out[s.get('monstername')] += int(s.get('amount', 1))
    return out


def draw(router, legs, title, file):
    from PIL import Image, ImageDraw
    c = np.arange(256)
    palette = np.stack([c // 36 % 6 * 51, c // 6 % 6 * 51, c % 6 * 51], 1).astype(np.uint8)
    panels = []
    for number, (path, text) in enumerate(legs, 1):
        a = np.array(path)
        (x0, y0, z), (x1, y1, _) = a.min(0) - [18, 18, 0], a.max(0) + [18, 18, 0]
        lo, hi = np.searchsorted(router.keys, [key(0, int(y0), int(z)), key(0, int(y1) + 1, int(z))])
        k = router.keys[lo:hi]; x, y = k & 0xffff, k >> 16 & 0xffff
        m = (x >= x0) & (x <= x1)
        grid = np.zeros((y1 - y0 + 1, x1 - x0 + 1), np.uint8)
        grid[y[m] - y0, x[m] - x0] = router.w['color'][lo:hi][m]
        s = int(np.clip(900 // max(grid.shape), 1, 6))
        im = Image.fromarray(palette[grid]).resize((grid.shape[1] * s, grid.shape[0] * s), Image.NEAREST)
        d = ImageDraw.Draw(im)
        at = lambda p: ((p[0] - x0) * s + s // 2, (p[1] - y0) * s + s // 2)
        if len(path) > 1:
            d.line([at(p) for p in path], fill='black', width=max(5, s + 2))
            d.line([at(p) for p in path], fill=(255, 0, 255), width=max(2, s - 1))
        for p, fill in ((path[0], (0, 255, 0)), (path[-1], (255, 255, 0))):
            px, py = at(p); d.ellipse([px - 6, py - 6, px + 6, py + 6], fill=fill, outline='black', width=2)
        panels.append((im, f'{number}. floor {z}: {text}'))
    # rows of panels, at most 1400 wide
    probe = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    rows, width = [[]], 0
    for im, text in panels:
        w = max(im.width, math.ceil(probe.textlength(text, font_size=14))) + 16
        if rows[-1] and width + w > 1400: rows.append([]); width = 0
        rows[-1].append((im, text, w)); width += w
    size = (max(sum(w for *_, w in r) for r in rows) + 16, sum(max(im.height for im, *_ in r) + 36 for r in rows) + 44)
    sheet = Image.new('RGB', (max(size[0], 760), size[1]), (32, 32, 36))
    d = ImageDraw.Draw(sheet)
    d.text((16, 12), title + '   (green: start, yellow: end)', fill='white', font_size=18)
    y = 44
    for r in rows:
        x = 16
        for im, text, w in r:
            d.text((x, y), text, fill='white', font_size=14); sheet.paste(im, (x, y + 20)); x += w
        y += max(im.height for im, *_ in r) + 36
    sheet.save(file)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('to', nargs='?', help='x,y,z')
    ap.add_argument('--from', dest='start', help='town name or x,y,z (default: the closest town)')
    ap.add_argument('--level', type=int, default=30, help='for walking speed and level doors (default: 30)')
    ap.add_argument('--image', help='write the route to this PNG file')
    ap.add_argument('--last-resort', action='store_true', help='also use levers, scripted tiles and NPC travel, if there is no other way')
    ap.add_argument('--towns', action='store_true')
    a = ap.parse_args()
    world = load_map()
    if a.towns:
        for name, p in world['towns'].items(): print(f"{name:14} {','.join(map(str, p))}")
        return
    if not a.to: ap.error('give a destination as x,y,z')
    point = lambda s: tuple(int(v) for v in s.split(','))
    towns = {n: p for n, p in world['towns'].items() if n.lower() not in ('rookgaard', 'isle of solitude')}
    if a.start and ',' in a.start: starts = {a.start: point(a.start)}
    elif a.start:
        starts = {n: p for n, p in world['towns'].items() if n.lower() == a.start.lower()}
        if not starts: ap.error('unknown town, see --towns')
    else: starts = towns

    r = Router(world, a.level, load_extras(world) if a.last_resort else None)
    index = {r.closest(p, r.walk, 5): n for n, p in starts.items()}
    index.pop(-1, None)
    if not index: sys.exit('no walkable tile near the start')
    dist, before, _ = r.distances(list(index))
    goal, target = r.closest(point(a.to), np.isfinite(dist) & r.walk, 12), point(a.to)
    if goal < 0: sys.exit(f'No route found from {a.start or "any town"}. It may need a boat, a lever or a quest.')
    path = r.path(before, goal)

    legs, warnings = r.legs(path)
    # stairs that lead straight to other stairs give legs with one tile: keep them, they are floors you pass
    penalty = sum(3600 for i in path[1:] if world['kind'][i] in (KEY, QDOOR) or
                  world['kind'][i] == LDOOR and world['notes'].get(int(r.keys[i]), 0) > a.level)
    penalty += LAST_RESORT * (sum(i in r.opened for i in path[1:]) + sum(r.special.get(e, (0,))[0] == LAST_RESORT for e in zip(path, path[1:])))
    penalty += FLOOR_CHANGE * sum(e in r.special for e in zip(path, path[1:]))
    seconds = dist[goal] - penalty
    title = f"{index[path[0]]} to {a.to}: {len(path) - 1} steps, about {int(seconds // 60)}:{int(seconds % 60):02} min at level {a.level}"
    print(title)
    end = pos(r.keys[goal])
    if end != target: print(f"The exact tile cannot be reached. The route ends at {','.join(map(str, end))}.")
    for n, (l, text) in enumerate(legs, 1):
        print(f"{n:3}. floor {l[0][2]:2}: {len(l) - 1:4} steps ({heading(l[0], l[-1])}) to {l[-1][0]},{l[-1][1]} - {text}")
    if warnings:
        print('Obstacles:')
        for n, p, text in warnings: print(f"  part {n}, at {p[0]},{p[1]},{p[2]}: {text}")
    tools = [t for t in ('ROPE', 'SHOVEL', 'PICK') if any(t in text for _, text in legs)]
    if any('machete' in t for *_, t in warnings): tools.append('MACHETE')
    if any('pick' in t for *_, t in warnings) and 'PICK' not in tools: tools.append('PICK')
    print('Tools: ' + (', '.join(tools).lower() or 'none'))
    near = monsters_near([p for l, _ in legs for p in l])
    print('Monsters near the route: ' + (', '.join(f'{c} {n}' for n, c in near.most_common()) or 'none'))
    if a.image:
        draw(r, legs, title, a.image)
        print(f'Image: {a.image}')


if __name__ == '__main__':
    main()
