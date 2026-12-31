#!/usr/bin/env python3
"""Write the files of the map page: a picture of each floor, and where each monster lives.

  worldmap.py          write the files
  worldmap.py --check  only report whether the files are up to date

public/img/map/<floor>.png has one pixel per tile, in the colours of the minimap.
src/data/map.json tells which part of the world that is.
src/data/spawns/<monster>.json has the spawns, grouped by the cave they are in.
"""
import argparse, json, re, struct, sys, zlib
from collections import Counter, defaultdict
from pathlib import Path

from monsters import DATA, WIKI, slug, xml
from sprites import COLOURS, client_ids
from loot_value import TOWNS

PICTURES, SPAWNS, INFO = WIKI / 'public/img/map', WIKI / 'src/data/spawns', WIKI / 'src/data/map.json'
FLOORS, GROUND = 16, 7

# A place belongs to the nearest town, except inside these boxes: (west, north, east, south).
REGIONS = {'Ankrahmun': (33000, 32545, 33420, 33030)}
# Spawns above ground that are at most this many tiles apart are one place.
NEAR = 30
# A cave is named after its most common monster on the pages of monsters that are at least this part of it.
SHARE = 0.25

# The map file is a tree: FE starts a node, FF ends it, and FD is before a data byte with one of these values.
# This matches a node with its data, and also its end if nothing is inside it.
NODE = re.compile(rb'\xfe((?:[^\xfd-\xff]|\xfd.)*)(\xff?)|\xff', re.S)
AREA, TILE, ITEM, HOUSE_TILE = 4, 5, 6, 14


def plain(data):
    return re.sub(rb'\xfd(.)', rb'\1', data, flags=re.S) if b'\xfd' in data else data


def tile_items(attributes):
    out, pos = [], 0
    while pos < len(attributes):
        if attributes[pos] == 3: pos += 5  # flags, such as protection zone
        elif attributes[pos] == 9:
            out.append(struct.unpack_from('<H', attributes, pos + 1)[0])
            pos += 3
        else: raise ValueError(f'map file: unknown tile attribute {attributes[pos]}')
    return out


def read_map(raw):
    """Yields (x, y, floor, [item, ...]) for each tile, lowest item first. Leaves out what is inside containers."""
    depth, tile, tile_depth, area, known = 0, None, 0, None, {}
    for m in NODE.finditer(raw, 4):
        if m[1] is not None:
            depth += 1
            data = plain(m[1])
            kind = data[0]
            if kind == TILE or kind == HOUSE_TILE:
                rest = data[7 if kind == HOUSE_TILE else 3:]
                if rest not in known: known[rest] = tile_items(rest)
                tile, tile_depth = (area[0] + data[1], area[1] + data[2], area[2], known[rest][:]), depth
            elif kind == ITEM and tile and depth == tile_depth + 1:
                tile[3].append(data[1] | data[2] << 8)
            elif kind == AREA:
                area = struct.unpack_from('<HHB', data, 1)
        if m[1] is None or m[2]:
            if tile and depth == tile_depth:
                yield tile
                tile = None
            depth -= 1


def solid_items():
    """The items in items.otb that block the way."""
    out = set()
    for m in NODE.finditer((DATA / 'items/items.otb').read_bytes(), 4):
        data, pos = plain(m[1] or b''), 5
        while pos + 3 <= len(data):
            size = struct.unpack_from('<H', data, pos + 1)[0]
            if data[pos] == 0x10 and data[1] & 1: out.add(struct.unpack_from('<H', data, pos + 3)[0])
            pos += 3 + size
    return out


def doors_and_stairs():
    """(doors, stairs): item numbers, and item number -> 1 if it leads down, -1 if it leads up."""
    doors, stairs = set(), {}
    for e in xml(DATA / 'items/items.xml'):
        name = e.get('name') or ''
        first = int(e.get('id') or e.get('fromid') or 0)
        change = [a.get('value') for a in e if a.get('key').lower() == 'floorchange']
        for i in range(first, int(e.get('toid') or first) + 1):
            if 'door' in name: doors.add(i)
            if change: stairs[i] = 1 if change[0] == 'down' else -1
            elif name == 'ladder': stairs[i] = -1
    return doors, stairs


class World:
    def __init__(self, tiles, colours, solid, stairs):
        """colours: server item number -> minimap colour."""
        tiles = list(tiles)
        self.x, self.y = min(t[0] for t in tiles), min(t[1] for t in tiles)
        self.width, self.height = max(t[0] for t in tiles) - self.x + 1, max(t[1] for t in tiles) - self.y + 1
        self.pictures = [bytearray(self.width*self.height) for _ in range(FLOORS)]
        self.free = [bytearray(self.width*self.height) for _ in range(FLOORS)]
        self.stairs = []
        for x, y, z, items in tiles:
            at = self.at(x, y)
            for i in items:
                # The topmost item with a colour decides, as in Tile::update of the map editor.
                if colours.get(i): self.pictures[z][at] = colours[i]
                if i in stairs: self.stairs.append((x, y, z, z + stairs[i]))
            self.free[z][at] = bool(items) and solid.isdisjoint(items)
        self.find_caves()

    def at(self, x, y):
        return (y - self.y)*self.width + x - self.x

    def find_caves(self):
        """Underground tiles get the number of their cave: all that you can walk to without going above ground."""
        w = self.width
        self.caves, self.joined = [[0]*len(f) for f in self.free], [0]
        for z in range(GROUND + 1, FLOORS):
            free, caves = self.free[z], self.caves[z]
            for start in range(len(free)):
                if not free[start] or caves[start]: continue
                number = caves[start] = len(self.joined)
                self.joined.append(number)
                todo = [start]
                while todo:
                    here = todo.pop()
                    column = here % w
                    for dx in (-1, 0, 1):
                        if not 0 <= column + dx < w: continue
                        for there in (here + dx - w, here + dx, here + dx + w):
                            if 0 <= there < len(free) and free[there] and not caves[there]:
                                caves[there] = number
                                todo.append(there)
        for x, y, z, other in self.stairs:
            if min(z, other) > GROUND and other < FLOORS:
                # You arrive next to the stairs, and floors are shifted by one tile.
                a, b = self.cave(x, y, z, 1), self.cave(x, y, other, 2)
                if a and b: self.joined[a] = b

    def cave(self, x, y, z, reach=3):
        """The cave at this position or close to it, or 0."""
        for r in range(reach + 1):
            for ty in range(max(self.y, y - r), min(self.y + self.height, y + r + 1)):
                for tx in range(max(self.x, x - r), min(self.x + self.width, x + r + 1)):
                    if number := self.caves[z][self.at(tx, ty)]:
                        while self.joined[number] != number: number = self.joined[number]
                        return number
        return 0


def town(x, y):
    for name, (west, north, east, south) in REGIONS.items():
        if west <= x <= east and north <= y <= south: return name
    return min(TOWNS, key=lambda t: max(abs(TOWNS[t][0] - x), abs(TOWNS[t][1] - y)))


def close_groups(spawns):
    """Splits spawns into groups where each one is near another one of its group."""
    left, out = list(spawns), []
    while left:
        group = [left.pop(0)]
        for a in group:  # grows during the loop
            near = [b for b in left if max(abs(a[0] - b[0]), abs(a[1] - b[1])) <= NEAR]
            left = [b for b in left if b not in near]
            group += near
        out.append(group)
    return out


def place(spawns, kind, cave=None):
    """One link on a monster page: a spawn in the middle, on the floor with most of them."""
    total = Counter()
    for s in spawns: total[s[2]] += s[3]
    floor = max(total, key=lambda z: (total[z], -z))
    on_floor = [s for s in spawns if s[2] == floor]
    mx, my = (sum(s[i] for s in on_floor)/len(on_floor) for i in (0, 1))
    x, y = min(((s[0], s[1]) for s in on_floor), key=lambda p: ((p[0] - mx)**2 + (p[1] - my)**2, p))
    size = max(max(s[i] for s in on_floor) - min(s[i] for s in on_floor) for i in (0, 1))
    return dict(town=town(mx, my), kind=kind, **({'cave': cave} if cave else {}), x=x, y=y, z=floor, size=size, amount=sum(total.values()))


def monster_places(world, spawns):
    """monster -> places, for {monster: [(x, y, floor, amount, seconds), ...]}."""
    caves, above, lost = defaultdict(lambda: defaultdict(list)), {}, []
    for name, rows in spawns.items():
        above[name] = [s for s in rows if s[2] <= GROUND]
        for s in rows:
            if s[2] > GROUND:
                number = world.cave(*s[:3])
                if number: caves[number][name].append(s)
                else: lost.append((name, s))
    if lost: raise ValueError(f'spawns inside rock: {lost}')
    out = {name: [place(g, 'above') for g in close_groups(rows)] for name, rows in above.items()}
    for lives in caves.values():
        amount = {name: sum(s[3] for s in rows) for name, rows in lives.items()}
        main = max(amount, key=lambda name: (amount[name], name))
        for name, rows in lives.items():
            named = amount[name] >= SHARE*sum(amount.values())
            out[name].append(place(rows, 'below', main if named else None))
    for places in out.values(): places.sort(key=lambda p: (-p['amount'], p['z'], p['x'], p['y']))
    return out


def read_spawns():
    out = defaultdict(list)
    for s in xml(DATA / 'world/spawns.xml'):
        if s.get('monstername'):
            out[slug(s.get('monstername'))].append(tuple(int(s.get(k)) for k in ('centerx', 'centery', 'centerz', 'amount', 'spawntime')))
    return {name: sorted(rows, key=lambda s: (s[2], s)) for name, rows in out.items()}


def raids():
    """monster -> the first position of each town where it comes during a raid."""
    out = defaultdict(dict)
    for ref in xml(DATA / 'raids/raids.xml'):
        for spawn in xml(DATA / 'raids' / ref.get('file')):
            for m in ([spawn] if spawn.tag == 'singlespawn' else spawn.findall('monster')):
                x, y, z = (int(spawn.get(k) or spawn.get('center' + k)) for k in 'xyz')
                out[slug(m.get('name'))].setdefault(town(x, y), dict(town=town(x, y), x=x, y=y, z=z))
    return {name: [places[t] for t in sorted(places)] for name, places in out.items()}


def png(width, height, pixels):
    """A PNG with the minimap colours. Colour 0 is transparent."""
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    # As in MapDrawer::DrawTile of the map editor: six steps each of red, green and blue.
    palette = bytes(v*51 for c in range(216) for v in (c//36, c//6 % 6, c % 6))
    rows = b''.join(b'\0' + pixels[i:i + width] for i in range(0, len(pixels), width))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', width, height, 8, 3, 0, 0, 0)) + chunk(b'PLTE', palette)
            + chunk(b'tRNS', b'\0') + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))


def unpacked(data):
    """The content of a file of png(). Other versions of zlib can pack the same picture in another way."""
    if not data or not data.startswith(b'\x89PNG'): return data
    at = data.index(b'IDAT')
    return data[:at - 4], zlib.decompress(data[at + 4:])


def build():
    for name in ('spawns.xml', 'map.otbm'):
        if not (DATA / 'world' / name).is_file():
            sys.exit(f"{DATA / 'world' / name} is missing: extract gameserver/data/world.7z first")
    by_client = json.loads(COLOURS.read_text())
    colours = {i: by_client.get(str(c), 0) for i, c in client_ids().items()}
    doors, stairs = doors_and_stairs()
    world = World(read_map((DATA / 'world/map.otbm').read_bytes()), colours, solid_items() - doors, stairs)
    spawns = read_spawns()
    places, from_raids = monster_places(world, spawns), raids()
    text = lambda value: (json.dumps(value, ensure_ascii=False) + '\n').encode()
    out = {PICTURES / f'{z}.png': png(world.width, world.height, p) for z, p in enumerate(world.pictures)}
    out[INFO] = text(dict(x=world.x, y=world.y, width=world.width, height=world.height,
                          towns=[dict(name=n, x=x, y=y) for n, (x, y) in TOWNS.items()]))
    for f in sorted((WIKI / 'src/data/monsters').glob('*.json')):
        lines = lambda rows: '[' + ','.join('\n  ' + json.dumps(r, ensure_ascii=False) for r in rows) + ']'
        out[SPAWNS / f.name] = ('{"places": ' + lines(places.pop(f.stem, [])) + ',\n "raids": ' + lines(from_raids.pop(f.stem, []))
                                + ',\n "spawns": ' + lines(spawns.get(f.stem, [])) + '}\n').encode()
    if places or from_raids: sys.exit(f'spawns of unknown monsters: {[*places, *from_raids]}')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='write nothing, exit with 1 if a file is out of date')
    check = ap.parse_args().check
    new = build()
    old = {f: f.read_bytes() for f in [*PICTURES.glob('*.png'), *SPAWNS.glob('*.json'), INFO] if f.is_file()}
    changed = sorted(f for f in new.keys() | old.keys() if unpacked(new.get(f)) != unpacked(old.get(f)))
    if check and changed:
        sys.exit('out of date, run "npm run generate": ' + ', '.join(f.relative_to(WIKI).as_posix() for f in changed))
    for f in changed:
        f.parent.mkdir(parents=True, exist_ok=True)
        if f in new: f.write_bytes(new[f])
        else: f.unlink()
    print(f"{len(new)} map files, {'up to date' if check else f'{len(changed)} files changed'}")


if __name__ == '__main__':
    main()
