#!/usr/bin/env python3
"""Make the pictures in public/img from the files of a Tibia 8.00 client.

  sprites.py CLIENT_FOLDER     the folder with Tibia.dat and Tibia.spr

Writes a walking animation for each monster, a picture of each NPC, and an icon for each dropped
or traded item, rune, and item with a page. Also writes minimap-colours.json for worldmap.py. Run "npm run generate" first. Needs Pillow. The client must be 8.00, because the item
numbers in items.otb are for that version.
"""
import argparse, colorsys, json, struct, sys
from pathlib import Path

WIKI = Path(__file__).resolve().parents[1]
OUT = WIKI / 'public/img'
COLOURS = WIKI / 'generate/minimap-colours.json'  # client item number -> colour
sys.path.insert(0, str(WIKI.parent / 'utils/loot-value'))
from loot_value import DATA, xml  # noqa: E402

SIGNATURES = (0x467FD7E6, 0x467F9E74)  # Tibia.dat and Tibia.spr of client 8.00
# Bytes after each flag in Tibia.dat, see itemeditor-rs/otformats/src/dat.rs. Other flags have none.
FLAG_BYTES = {0x00: 2, 0x09: 2, 0x0A: 2, 0x16: 4, 0x19: 4, 0x1A: 2, 0x1D: 2, 0x1E: 2}
ANIMATE_ALWAYS = 0x1C
MINIMAP_COLOUR = 0x1D
SOUTH = 2


class Things:
    """The items and outfits in Tibia.dat."""
    def __init__(self, data):
        self.data, self.pos = data, 12
        items, outfits, effects, missiles = struct.unpack_from('<4H', data, 4)
        self.items = {i: self.read() for i in range(100, items + 1)}
        self.outfits = {i: self.read() for i in range(1, outfits + 1)}
        for _ in range(effects + missiles): self.read()
        if self.pos != len(data):
            sys.exit('Tibia.dat has an unknown format')

    def read(self):
        flags, colour = set(), 0
        while (flag := self.data[self.pos]) != 0xFF:
            if flag > 0x20:
                sys.exit(f'Tibia.dat: unknown flag {flag:#x}')
            flags.add(flag)
            if flag == MINIMAP_COLOUR: colour = struct.unpack_from('<H', self.data, self.pos + 1)[0]
            self.pos += 1 + FLAG_BYTES.get(flag, 0)
        w, h = self.data[self.pos + 1:self.pos + 3]
        self.pos += 4 if w > 1 or h > 1 else 3
        layers, px, py, pz, frames = self.data[self.pos:self.pos + 5]
        n = w*h*layers*px*py*pz*frames
        ids = struct.unpack_from(f'<{n}H', self.data, self.pos + 5)
        self.pos += 5 + 2*n
        return dict(flags=flags, colour=colour, w=w, h=h, layers=layers, px=px, per_frame=layers*px*py*pz*w*h, frames=frames, ids=ids)


def decode(packed):
    """The RGBA pixels of a 32x32 sprite: turns of <skip n pixels> <n colours>."""
    out, pixel, pos = bytearray(32*32*4), 0, 0
    while pos + 4 <= len(packed):
        skip, count = struct.unpack_from('<2H', packed, pos)
        pixel, pos = pixel + skip, pos + 4
        for _ in range(count):
            out[pixel*4:pixel*4 + 4] = packed[pos:pos + 3] + b'\xff'
            pixel, pos = pixel + 1, pos + 3
    return bytes(out)


def sprite(spr, number):
    offset = struct.unpack_from('<I', spr, 6 + 4*(number - 1))[0] if number else 0
    if not offset:
        return bytes(32*32*4)
    size = struct.unpack_from('<H', spr, offset + 3)[0]
    return decode(spr[offset + 5:offset + 5 + size])


def outfit_colour(number):
    """A colour of the outfit window, as in Outfit::getColor of otclient."""
    if number >= 133: number = 0
    if number % 19 == 0:
        return (int((1 - number/133)*255),)*3
    s, v = [(.25, 1), (.25, .75), (.5, .75), (.667, .75), (1, 1), (1, .75), (1, .5)][number//19]
    return tuple(int(c*255) for c in colorsys.hsv_to_rgb(number % 19/18, s, v))


def draw(spr, thing, frame=0, x=0, layer=0):
    from PIL import Image
    w, h = thing['w'], thing['h']
    im = Image.new('RGBA', (32*w, 32*h))
    first = frame*thing['per_frame'] + (x*thing['layers'] + layer)*w*h
    for i in range(w*h):  # counted from the bottom right
        part = Image.frombytes('RGBA', (32, 32), sprite(spr, thing['ids'][first + i]))
        im.alpha_composite(part, (32*(w - 1 - i % w), 32*(h - 1 - i//w)))
    return im


def draw_outfit(spr, thing, frame, look):
    x = SOUTH if thing['px'] > SOUTH else 0
    im = draw(spr, thing, frame, x)
    if thing['layers'] > 1:  # the second layer marks which part gets which colour
        parts = {(255, 255, 0): 'head', (255, 0, 0): 'body', (0, 255, 0): 'legs', (0, 0, 255): 'feet'}
        colours = {k: outfit_colour(int(look.get(v, 0))) for k, v in parts.items()}
        pixels, mask = im.load(), draw(spr, thing, frame, x, 1).load()
        for px in range(im.width):
            for py in range(im.height):
                c = colours.get(mask[px, py][:3]) if mask[px, py][3] else None
                if c: pixels[px, py] = tuple(a*b//255 for a, b in zip(pixels[px, py], c)) + (pixels[px, py][3],)
    return im


def save_gif(frames, path):
    from PIL import Image, ImageChops
    box = frames[0].getchannel('A')
    for f in frames[1:]: box = ImageChops.lighter(box, f.getchannel('A'))
    out = []
    for f in (f.crop(box.getbbox()) for f in frames):
        p = f.convert('RGB').quantize(255, dither=Image.Dither.NONE)
        p.paste(255, mask=f.getchannel('A').point(lambda a: 255 if a == 0 else 0))
        out.append(p)
    out[0].save(path, save_all=True, append_images=out[1:], duration=200, loop=0, disposal=2, transparency=255, optimize=False)


def client_ids():
    """Server item number -> client item number, from items.otb."""
    out, node, escaped = {}, None, False
    def done(n):
        pos, found = 5, {}
        while n and pos + 3 <= len(n):
            size = struct.unpack_from('<H', n, pos + 1)[0]
            if n[pos] in (0x10, 0x11): found[n[pos]] = struct.unpack_from('<H', n, pos + 3)[0]
            pos += 3 + size
        if len(found) == 2: out[found[0x10]] = found[0x11]
    for b in (DATA / 'items/items.otb').read_bytes()[4:]:
        if escaped: node.append(b); escaped = False
        elif b == 0xFD: escaped = True
        elif b in (0xFE, 0xFF): done(node); node = bytearray() if b == 0xFE else None
        elif node is not None: node.append(b)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('client', type=Path)
    folder = ap.parse_args().client
    dat, spr = (folder / 'Tibia.dat').read_bytes(), (folder / 'Tibia.spr').read_bytes()
    if tuple(struct.unpack_from('<I', f)[0] for f in (dat, spr)) != SIGNATURES:
        sys.exit('these are not the files of client 8.00')
    things, ids = Things(dat), client_ids()
    colours = {i: t['colour'] for i, t in things.items.items() if t['colour']}
    COLOURS.write_text(json.dumps(colours, separators=(',\n', ':')) + '\n')
    monsters = {f.stem: json.loads(f.read_text('utf-8')) for f in (WIKI / 'src/data/monsters').glob('*.json')}
    looks = {r.get('name'): xml(DATA / 'monster' / r.get('file')).find('look') for r in xml(DATA / 'monster/monsters.xml')}

    keep = set()
    for kind in ('monsters', 'npcs', 'items'): (OUT / kind).mkdir(parents=True, exist_ok=True)
    for name, m in monsters.items():
        if not m['look']: continue
        thing, path = things.outfits[m['look']], OUT / f'monsters/{name}.gif'
        # Frame 0 is standing still, the others are steps, unless it always moves.
        first = 1 if thing['frames'] > 2 and ANIMATE_ALWAYS not in thing['flags'] else 0
        save_gif([draw_outfit(spr, thing, f, looks[m['name']]) for f in range(first, thing['frames'])], path)
        keep.add(path)
    npcs = {f.stem: json.loads(f.read_text('utf-8')) for f in (WIKI / 'src/data/npcs').glob('*.json')}
    for name, npc in npcs.items():
        if 'item' in npc['look']: continue
        im, path = draw_outfit(spr, things.outfits[npc['look']['type']], 0, npc['look']), OUT / f'npcs/{name}.png'
        im.crop(im.getbbox()).save(path, optimize=True)
        keep.add(path)
    traded = {g['id'] for n in npcs.values() for g in n['sells'] + n['buys']} | {n['look']['item'] for n in npcs.values() if 'item' in n['look']}
    armors = {json.loads(f.read_text('utf-8'))['id'] for f in (WIKI / 'src/data/items').rglob('*.json')}
    spells = [json.loads(f.read_text('utf-8')) for f in (WIKI / 'src/data/spells').glob('*.json')]
    made = {s[k]['id'] for s in spells for k in ('rune', 'makes') if k in s}
    for i in sorted(armors | made | traded | {l['id'] for m in monsters.values() for l in m['loot']}):
        path = OUT / f'items/{i}.png'
        draw(spr, things.items[ids[i]]).save(path, optimize=True)
        keep.add(path)
    for old in {*OUT.glob('monsters/*.gif'), *OUT.glob('npcs/*.png'), *OUT.glob('items/*.png')} - keep: old.unlink()
    print(f'{len(keep)} pictures, {sum(p.stat().st_size for p in keep)//1024} KB')


if __name__ == '__main__':
    main()
