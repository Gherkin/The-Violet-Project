#!/usr/bin/env python3
"""Expected shop value of monster loot, and of hunting areas, from the server data.

  loot_value.py                          all shops except Rookgaard
  loot_value.py --exclude weird          ordinary town shops only
  loot_value.py --exclude green          you are allied with the Blue Djinns
  loot_value.py --exclude-npc "h.l.,sam" drop shops by name
  loot_value.py --monster "dragon lord"  loot breakdown for one monster
  loot_value.py --areas [--only minotaur] rank hunting areas
  loot_value.py --csv FILE               also write the table as CSV
"""
import argparse, csv, random, re, struct, sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / 'gameserver/data'
NPC_GROUPS = {
    'blue': {"nah'bob", 'haroun'},          # Blue Djinn quest
    'green': {'alesar', 'yaman'},           # Green Djinn quest
    'eremo': {'eremo'},                     # island, needs premium + promotion
    'prisoner': {'a prisoner'},             # locked up in Mintwallin
}
GROUPS = {'blue', 'green', 'eremo', 'prisoner', 'explorer', 'rook'}
ALIAS = {'djinn': {'blue', 'green'}, 'djinns': {'blue', 'green'}, 'weird': GROUPS}
TOWNS = {'Thais': (32369, 32241), 'Carlin': (32360, 31782), 'Kazordoon': (32649, 31925),
         "Ab'Dendriel": (32732, 31634), 'Edron': (33217, 31814), 'Darashia': (33213, 32454),
         'Venore': (32957, 32076), 'Ankrahmun': (33195, 32853), 'Port Hope': (32595, 32745),
         'Rookgaard': (32097, 32219)}
GOLD = 2148


def xml(path):
    return ET.fromstring(re.sub(r'<\?xml.*?\?>', '', path.read_text('latin-1'), count=1))


def in_rook(x, y):
    return 31900 <= x <= 32260 and 32040 <= y <= 32320


def load_stackable():
    raw = (DATA / 'items/items.otb').read_bytes()[4:]
    out, i, node, esc = set(), 0, None, False
    def done(n):
        if not n or len(n) < 5: return
        flags, p, sid = struct.unpack_from('<I', n, 1)[0], 5, None
        while p + 3 <= len(n):
            attr, size = n[p], struct.unpack_from('<H', n, p + 1)[0]
            if attr == 0x10: sid = struct.unpack_from('<H', n, p + 3)[0]
            p += 3 + size
        if sid and flags & 0x80: out.add(sid)
    for b in raw:
        if esc: node.append(b); esc = False
        elif b == 0xFD: esc = True
        elif b == 0xFE: done(node); node = bytearray()
        elif b == 0xFF: done(node); node = None
        elif node is not None: node.append(b)
    return out


def load_items():
    items = {}
    for e in xml(DATA / 'items/items.xml'):
        at = {a.get('key', '').lower(): (a.get('value') or '').lower() for a in e}
        lo = int(e.get('id') or e.get('fromid') or 0)
        for i in range(lo, int(e.get('id') or e.get('toid') or lo) + 1):
            items[i] = dict(at, name=e.get('name', str(i)))
    return items


def load_npcs():
    """(name, file, position, town, [(source file, line)]) of each NPC that is spawned, with the files it includes."""
    where = {}
    for s in xml(DATA / 'world/spawns.xml'):
        if s.get('npcname'):
            where.setdefault(s.get('npcname').lower(), tuple(int(s.get('center' + k)) for k in 'xyz'))
    bdir = DATA / 'npc/behavior'
    files = {f.name.lower(): f for f in bdir.iterdir() if f.is_file()}

    def lines(name, seen):
        f = files.get(name.lower())
        if not f or f in seen: return
        seen.add(f)
        for l in f.read_text('latin-1').splitlines():
            l = l.strip()
            m = re.match(r'@"([^"]+)"', l)
            if m: yield from lines(m.group(1), seen)
            elif l and not l.startswith('#'): yield f.name.lower(), l

    for f in (DATA / 'npc').glob('*.xml'):
        root = xml(f)
        name = (root.get('name') or f.stem).lower()
        pos = where.get(name) or where.get(f.stem.lower())
        if not pos or not root.get('behavior'): continue
        town = min(TOWNS, key=lambda t: max(abs(TOWNS[t][0]-pos[0]), abs(TOWNS[t][1]-pos[1])))
        yield name, f, pos, town, list(lines(root.get('behavior'), set()))

def load_shops(excluded, excluded_npcs, npc_sells=False):
    """item id -> list of (price, npc, town), for shops of NPCs that are spawned.

    The prices are what the NPC pays, or with npc_sells what the NPC asks."""
    money, goods = (r'\bDeleteMoney\b', r'\bCreate\(Type\)') if npc_sells else (r'\bCreateMoney\b', r'\bDelete\(Type\)')
    offers = defaultdict(list)
    for name, f, pos, town, ls in load_npcs():
        if name in excluded_npcs or f.stem.lower() in excluded_npcs: continue
        groups = {g for g, ns in NPC_GROUPS.items() if name in ns or f.stem.lower() in ns}
        if in_rook(*pos[:2]): groups.add('rook')
        if groups & excluded: continue
        pay = set()
        for src, l in ls:
            if 'explorer' in excluded and src == 'explorer.ndb': continue
            if not re.search(money, l, re.I): continue
            cond, _, act = l.partition('->')
            t = re.search(r'topic\s*=\s*(\d+)', cond, re.I)
            if t and re.search(goods, act, re.I): pay.add(t.group(1))
            m = re.search(r'Count\((\d+)\)>0', cond, re.I)
            p = re.search(r'Price=Amount\*(\d+)', act, re.I)
            if m and p and not npc_sells: offers[int(m.group(1))].append((int(p.group(1)), name, town))
        for src, l in ls:
            if 'explorer' in excluded and src == 'explorer.ndb': continue
            act = l.partition('->')[2]
            bare = re.sub(r'"[^"]*"', '', act)
            g = lambda k: re.search(r'\b%s\s*=\s*(\d+)(?![\d*%%])' % k, bare, re.I)
            ty, am, pr, to = g('Type'), g('Amount'), g('Price'), g('Topic')
            # Some NPCs only sell a fixed amount, such as 10 arrows for 30 gold.
            if ty and am and pr and to and to.group(1) in pay and (am.group(1) == '1' or npc_sells and int(am.group(1))):
                price = int(pr.group(1))/int(am.group(1))
                offers[int(ty.group(1))].append((int(price) if price == int(price) else price, name, town))
    return {k: sorted(set(v), key=lambda o: (-o[0], o[1])) for k, v in offers.items()}


def slot_of(it):
    if it.get('weapontype') in ('axe', 'club', 'sword', 'shield', 'wand', 'distance') \
            or it.get('charges', '0') != '0' or it.get('duration') or it.get('stopduration') or it.get('decayto'):
        return 'bag'
    return {'head': 'head', 'necklace': 'neck', 'body': 'armor', 'legs': 'legs', 'feet': 'feet',
            'ring': 'ring', 'ammo': 'ammo', 'backpack': 'bag', 'two-handed': 'hand'}.get(it.get('slottype'), 'hand')


ORDER = ['head', 'neck', 'bag', 'armor', 'right', 'left', 'legs', 'feet', 'ring', 'ammo']


def kept_fraction(loot, items, corpse_cap, rate, n=6000):
    """Share of each drop that survives the bag and corpse slot limits (monster.cpp)."""
    if len(loot) <= min(8, corpse_cap):
        return [1]*len(loot)  # everything always fits
    rng = random.Random(1)
    hit, kept = [0]*len(loot), [0]*len(loot)
    plan = [(k, min(1, (l['chance']*rate+1)/100001), slot_of(items.get(l['id'], {}))) for k, l in enumerate(loot)][::-1]
    for _ in range(n):
        inv, bag = {}, []
        for k, p, s in plan:
            if rng.random() >= p: continue
            hit[k] += 1
            opts = ('left', 'right') if s == 'hand' else (s,)
            free = next((o for o in opts if o != 'bag' and o not in inv), None)
            if free: inv[free] = [k]
            elif len(bag) < 8: bag.append(k)
        if bag: inv['bag'] = bag
        for s in [o for o in ORDER if o in inv][:corpse_cap]:
            for k in inv[s]: kept[k] += 1
    return [a/b if b else 1 for a, b in zip(kept, hit)]


def load_monsters(items, stack, shops, rate):
    out = {}
    for ref in xml(DATA / 'monster/monsters.xml'):
        r = xml(DATA / 'monster' / ref.get('file'))
        loot = [dict(id=int(e.get('id')), chance=min(100000, int(e.get('chance', 100000))),
                     cmax=max(1, int(e.get('countmax', 1)))) for e in r.findall('loot/item')]
        cap = int(items.get(int(r.find('look').get('corpse') or 0), {}).get('containersize', 0) or 0)
        keep = kept_fraction(loot, items, cap, rate)
        rows = []
        for l, k in zip(loot, keep):
            offer = shops.get(l['id'], [])
            price = 1 if l['id'] == GOLD else offer[0][0] if offer else 0
            # for stackable items, the chance above 100% gives a larger amount (Monster::addLoot)
            cnt = (1+l['cmax'])/2 * max(1, l['chance']*rate/100000) if l['id'] in stack else 1
            p = min(1, (l['chance']*rate+1)/100001) * k
            rows.append(dict(id=l['id'], name=items.get(l['id'], {}).get('name', '?'), p=p, cnt=cnt, price=price,
                             ev=p*cnt*price, buyers='' if l['id'] == GOLD else ', '.join(
                                 f'{n} ({t})' for pr, n, t in offer if pr == price),
                             oz=float(items.get(l['id'], {}).get('weight', 0) or 0)/100*p*cnt))
        rows.sort(key=lambda x: -x['ev'])
        total = sum(x['ev'] for x in rows)
        out[ref.get('name').lower()] = dict(
            name=ref.get('name'), hp=int(r.find('health').get('max')), xp=int(r.get('experience', 0)), rows=rows,
            total=total, gold=sum(x['ev'] for x in rows if x['id'] == GOLD), corpse=cap,
            # value from drops seen at least once per 100 kills
            steady=sum(x['ev'] for x in rows if x['p'] >= .01),
            oz=sum(x['oz'] for x in rows if x['price']))
    return out


def load_areas(mon, size):
    sp = defaultdict(list)
    for s in xml(DATA / 'world/spawns.xml'):
        m = mon.get((s.get('monstername') or '').lower())
        if m: sp[int(s.get('centerz'))].append((int(s.get('centerx')), int(s.get('centery')), m,
                                                int(s.get('amount')), int(s.get('spawntime'))))
    areas = []
    for z, pts in sp.items():
        while pts:
            best = max(([q for q in pts if abs(q[0]-p[0]) <= size//2 and abs(q[1]-p[1]) <= size//2] for p in pts),
                       key=lambda g: sum(q[2]['total']*q[3] for q in g))
            ids = {id(q) for q in best}
            pts = [q for q in pts if id(q) not in ids]
            n = defaultdict(int)
            for q in best: n[q[2]['name']] += q[3]
            x, y = (sum(q[i] for q in best)//len(best) for i in (0, 1))
            t = min(TOWNS, key=lambda t: max(abs(TOWNS[t][0]-x), abs(TOWNS[t][1]-y)))
            hp = sum(q[2]['hp']*q[3] for q in best)
            clear = sum(q[2]['total']*q[3] for q in best)
            dx, dy = x-TOWNS[t][0], y-TOWNS[t][1]
            areas.append(dict(x=x, y=y, z=z, near=f"{t} {abs(dx)}{'E' if dx > 0 else 'W'} {abs(dy)}{'S' if dy > 0 else 'N'}",
                              rook=in_rook(x, y), n=sum(n.values()), clear=clear, hp=hp, per_khp=clear/hp*1000 if hp else 0,
                              # one monster per spawn entry per timer; timer is random in [t/2, t]
                              hourly=sum(q[2]['total']*3600/(q[4]*.75) for q in best),
                              mobs=', '.join(f'{c} {k}' for k, c in sorted(n.items(), key=lambda a: -a[1]))))
    return areas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--rate', type=int, default=2, help='rateLoot of the server (default: 2)')
    ap.add_argument('--exclude', default='rook', help='comma list: ' + ', '.join(sorted(GROUPS | set(ALIAS))) + ', none')
    ap.add_argument('--exclude-npc', default='')
    ap.add_argument('--monster'); ap.add_argument('--areas', action='store_true')
    ap.add_argument('--only', help='areas holding this monster'); ap.add_argument('--size', type=int, default=50)
    ap.add_argument('--max-hp', type=int, help='hide monsters (or areas with monsters) above this health')
    ap.add_argument('--sort', help='column to sort by'); ap.add_argument('--top', type=int, default=40); ap.add_argument('--csv')
    a = ap.parse_args()
    ex = set()
    for g in filter(None, (s.strip().lower() for s in a.exclude.split(','))):
        if g == 'none': continue
        if g not in GROUPS and g not in ALIAS: ap.error(f'unknown group {g}')
        ex |= ALIAS.get(g, {g})
    if a.exclude != 'none': ex.add('rook')
    if not (DATA / 'world/spawns.xml').is_file():
        sys.exit(f"{DATA / 'world/spawns.xml'} is missing: extract gameserver/data/world.7z first")
    items = load_items()
    shops = load_shops(ex, {s.strip().lower() for s in a.exclude_npc.split(',') if s.strip()})
    mon = load_monsters(items, load_stackable(), shops, a.rate)
    if a.monster:
        m = mon.get(a.monster.lower()) or sys.exit('no such monster')
        print(f"{m['name']}: {m['total']:.1f} gp/kill, {m['hp']} hp, {m['xp']} xp, corpse slots {m['corpse']}")
        for r in m['rows']:
            print(f"{r['ev']:8.2f}  {r['p']*100:6.2f}% x{r['cnt']:<5g} {r['price']:>6} gp  {r['name']:22} {r['buyers'][:90]}")
        return
    if a.areas:
        rows = [r for r in load_areas(mon, a.size) if not r['rook'] and (not a.only or a.only.lower() in r['mobs'].lower())]
        if a.max_hp:
            big = [m['name'] for m in mon.values() if m['hp'] > a.max_hp]
            rows = [r for r in rows if not any(re.search(r'\d %s(,|$)' % re.escape(b), r['mobs']) for b in big)]
        cols, key = ['clear', 'hourly', 'per_khp', 'n', 'hp', 'x', 'y', 'z', 'near', 'mobs'], a.sort or 'clear'
    else:
        rows = [dict(name=m['name'], total=m['total'], gold=m['gold'], steady=m['steady'], hp=m['hp'], xp=m['xp'],
                     per_khp=m['total']/m['hp']*1000 if m['hp'] else 0, oz=m['oz'],
                     top=', '.join(f"{r['name']} {r['ev']:.0f}" for r in m['rows'][:4] if r['ev'] >= .5)) for m in mon.values()]
        if a.max_hp: rows = [r for r in rows if r['hp'] <= a.max_hp]
        cols, key = ['name', 'total', 'steady', 'gold', 'hp', 'xp', 'per_khp', 'oz', 'top'], a.sort or 'total'
    rows.sort(key=lambda r: r[key], reverse=True)
    if a.csv:
        with open(a.csv, 'w', newline='') as f:
            w = csv.DictWriter(f, cols, extrasaction='ignore'); w.writeheader()
            w.writerows({k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()} for r in rows)
    fmt = lambda v: f'{v:.1f}' if isinstance(v, float) else str(v)
    tab = [cols] + [[fmt(r[c]) for c in cols] for r in rows[:a.top]]
    wid = [max(len(t[i]) for t in tab) for i in range(len(cols))]
    for t in tab: print('  '.join(c.ljust(w) if i == len(cols)-1 or cols[i] in ('name', 'near') else c.rjust(w) for i, (c, w) in enumerate(zip(t, wid))).rstrip())


if __name__ == '__main__':
    main()
