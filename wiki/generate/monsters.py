#!/usr/bin/env python3
"""Write one JSON file per monster to src/data/monsters, from the server data.

  monsters.py          write the files
  monsters.py --check  only report whether the files are up to date

The numbers follow the server source, not only the XML. Each formula names the
function it comes from.
"""
import argparse, json, re, sys
from pathlib import Path

WIKI = Path(__file__).resolve().parents[1]
OUT = WIKI / 'src/data/monsters'
sys.path.insert(0, str(WIKI.parent / 'utils/loot-value'))
from loot_value import DATA, GOLD, load_items, load_monsters, load_shops, load_stackable, xml  # noqa: E402

ELEMENT = {'physical': 'physical', 'bleed': 'physical', 'poison': 'poison', 'earth': 'poison', 'fire': 'fire',
           'energy': 'energy', 'lifedrain': 'life drain', 'manadrain': 'mana drain'}
IMMUNITY = {'fire': 'fire', 'energy': 'energy', 'poison': 'poison', 'earth': 'poison', 'physical': 'physical',
            'lifedrain': 'life drain', 'manadrain': 'mana drain', 'paralyze': 'paralysis', 'drunk': 'drunkenness',
            'bleed': 'bleeding'}


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower().replace("'", '')).strip('-')


def num(node, key, default=0):
    return int(node.get(key, default))


def flag(value):
    return (value or '0').lower() in ('1', 'true', 'yes')


def max_melee(skill, attack):
    """Weapons::getMaxMeleeDamage with useClassicCombatFormulas, at the highest roll."""
    return (5*skill + 50)*attack*99//10000


def over_time(kind, cycle, mincycle):
    """[min, max] total damage of a condition, see ConditionDamage::executeCondition."""
    if kind == 'poison':  # each hit takes 5% of what is left, at least 1
        lo, hi, per_hit = mincycle, cycle, 1
    else:  # fire: 10 a hit, energy: 25 a hit
        size, per_hit = {'fire': (10, 10), 'energy': (20, 25)}[kind]
        lo, hi = mincycle//size, cycle//size
    return [(lo if lo > 0 else hi)*per_hit, hi*per_hit]  # without a minimum the server always uses the maximum


def shape(node):
    """Who or what the attack hits, see Monsters::deserializeSpell."""
    length, radius, spread = num(node, 'length'), num(node, 'radius'), num(node, 'spread', 3)
    if radius > 0:
        return dict(type='ball' if flag(node.get('target')) else 'around', size=radius)
    if length > 0:
        return dict(type='wave' if spread else 'beam', size=length)
    return dict(type='single')


def ability(node, items):
    """One <attack> or <defense>."""
    name = node.get('name').lower()
    out = dict(kind=name)
    if name == 'melee':
        skill, attack = num(node, 'skill'), num(node, 'attack')
        out.update(max=max_melee(skill, attack), skill=skill, attack=attack)
        # Monster::addSkillPoint: every melee attack counts, and after skillnextlevel of them the skill goes up.
        hits, add = num(node, 'skillnextlevel'), num(node, 'skilladdcount')
        if hits and add and max_melee(skill + add, attack) > out['max']:
            out['training'] = dict(hits=hits, max=max_melee(skill + add, attack))
        if num(node, 'poisoncycles'):
            c = num(node, 'poisoncycles')
            out['poison'] = over_time('poison', c, c//2)
        return out
    # doAttackSpells runs once a second and casts with a chance of 1 in <delay>.
    out.update(every=num(node, 'delay'), shape=shape(node))
    if num(node, 'range'):
        out['range'] = num(node, 'range')
    if name in ELEMENT or name == 'healing':
        lo, hi = sorted(abs(num(node, k)) for k in ('min', 'max'))
        out.update(kind='heal' if name == 'healing' else 'damage', min=lo, max=hi)
        if name in ELEMENT:
            out['element'] = ELEMENT[name]
    elif name.endswith('condition'):
        element = ELEMENT[name.removesuffix('condition')]
        lo, hi = over_time(element, num(node, 'cycle'), num(node, 'mincycle'))
        out.update(kind='condition', element=element, min=lo, max=hi)
    elif name.endswith('field'):
        out.update(kind='field', element=ELEMENT[name.removesuffix('field')])
    elif name == 'speed':
        d, v = num(node, 'speed'), num(node, 'speedvariation')
        # Below -100 the server stops the creature completely (ConditionSpeed::startCondition).
        out.update(kind='haste' if d >= 0 else 'paralyze', min=max(-100, d - v), max=max(-100, d + v))
    elif name == 'outfit':
        out['into'] = node.get('monster') or items.get(num(node, 'item'), {}).get('name', '?')
    elif name not in ('invisible', 'drunk'):
        raise ValueError(f'unknown attack or defense "{name}"')
    if name in ('speed', 'outfit', 'invisible', 'drunk'):
        out['seconds'] = num(node, 'duration', 10000)/1000
    return out


def loot_rows(node, items, stack, shops):
    rows = []
    for e in node.findall('loot/item'):
        i, chance = num(e, 'id'), min(100000, num(e, 'chance', 100000))
        row = dict(id=i, name=items.get(i, {}).get('name', f'item {i}'), max=max(1, num(e, 'countmax', 1)) if i in stack else 1,
                   chance=round(chance/1000, 3))
        offers = shops.get(i, [])
        if offers and i != GOLD:
            row['price'] = offers[0][0]
            row['buyers'] = [f'{n.title()} ({t})' for p, n, t in offers if p == offers[0][0]]
        rows.append(row)
    return sorted(rows, key=lambda r: (-r['chance'], r['name']))


def monster(ref, node, items, stack, shops, value):
    flags = {k.lower(): v for f in node.findall('flags/flag') for k, v in list(f.items())[:1]}
    push_creatures = flag(flags.get('canpushcreatures'))
    immune = {k.lower() for i in node.findall('immunities/immunity') for k, v in i.items() if flag(v)}
    defenses = node.find('defenses')
    mana = num(node, 'manacost')
    summons = node.find('summons')
    return dict(
        name=ref.get('name'),
        shownAs=node.get('name'),
        article=node.get('nameDescription') or 'a ' + node.get('name').lower(),
        look=num(node.find('look'), 'type'),  # 0: no picture
        health=num(node.find('health'), 'max'),
        experience=num(node, 'experience'),
        # Creature::getSpeed
        speed=2*num(node, 'speed') + 80 if num(node, 'speed') else 0,
        armor=num(defenses, 'armor'),
        defense=num(defenses, 'defense'),
        race=node.get('race'),
        summonMana=mana if flag(flags.get('summonable')) else None,
        convinceMana=mana if flag(flags.get('convinceable')) else None,
        hostile=flag(flags.get('hostile', '1')),
        keepsLook='outfit' in immune,
        illusionable=flag(flags.get('illusionable')),
        # The server makes monsters that push others unpushable.
        pushable=flag(flags.get('pushable')) and not push_creatures and num(node, 'speed') != 0,
        pushesItems=flag(flags.get('canpushitems')),
        pushesCreatures=push_creatures,
        keepsDistance=num(flags, 'targetdistance', 1) if num(flags, 'targetdistance', 1) > 1 else None,
        fleesAt=num(flags, 'runonhealth') or None,
        seesInvisible=bool(immune & {'invisible', 'invisibility'}),
        immunities=[v for v in dict.fromkeys(IMMUNITY.values()) if any(IMMUNITY.get(k) == v for k in immune)],
        # Monster::doAttacking does nothing when the melee skill is 0.
        attacks=[a for a in (ability(e, items) for e in node.findall('attacks/attack'))
                 if a['kind'] != 'melee' or a['skill'] and (a['max'] or a.get('poison'))],
        abilities=[ability(e, items) for e in node.findall('defenses/defense')],
        maxSummons=min(100, num(summons, 'maxSummons')) if summons is not None else 0,
        # Monster::onThink rolls uniform_random(0, delay), so 1 in delay + 1.
        summons=[dict(name=s.get('name'), max=num(s, 'max'), every=num(s, 'delay', 1) + 1) for s in node.findall('summons/summon')],
        voices=[dict(text=v.get('sentence'), yell=flag(v.get('yell'))) for v in node.findall('voices/voice')],
        loot=loot_rows(node, items, stack, shops),
        lootValue=round(value, 1),
    )


def build():
    if not (DATA / 'world/spawns.xml').is_file():
        sys.exit(f"{DATA / 'world/spawns.xml'} is missing: extract gameserver/data/world.7z first (it tells which shops exist)")
    items, stack = load_items(), load_stackable()
    shops = load_shops({'rook'}, set())
    values = load_monsters(items, stack, shops, 1)
    out = {}
    for ref in xml(DATA / 'monster/monsters.xml'):
        key = slug(ref.get('name'))
        if key in out:
            sys.exit(f"two monsters have the page name {key}")
        try:
            m = monster(ref, xml(DATA / 'monster' / ref.get('file')), items, stack, shops, values[ref.get('name').lower()]['total'])
        except (ValueError, KeyError) as e:
            sys.exit(f"{ref.get('file')}: {e}")
        out[key] = m
    by_name = {m['name'].lower(): k for k, m in out.items()}
    for m in out.values():
        for s in m['summons']:
            s['slug'] = by_name[s['name'].lower()]
    for k, m in out.items():
        m['summonedBy'] = sorted({o['name'] for o in out.values() if any(s['slug'] == k for s in o['summons'])})
    return {k + '.json': json.dumps(m, indent=1, ensure_ascii=False) + '\n' for k, m in out.items()}


def main(doc, out, build, what):
    """Write the files of build() to the folder out, or only compare them."""
    ap = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='write nothing, exit with 1 if a file is out of date')
    a = ap.parse_args()
    new = build()
    old = {f.relative_to(out).as_posix(): f.read_text('utf-8') for f in out.rglob('*.json')}
    changed = sorted(k for k in new.keys() | old.keys() if new.get(k) != old.get(k))
    if a.check:
        if changed:
            sys.exit('out of date, run "npm run generate": ' + ', '.join(changed))
        print(f'{len(new)} {what}, up to date')
        return
    for k in changed:
        (out / k).parent.mkdir(parents=True, exist_ok=True)
        if k in new: (out / k).write_text(new[k], 'utf-8')
        else: (out / k).unlink()
    print(f'{len(new)} {what}, {len(changed)} files changed')


if __name__ == '__main__':
    main(__doc__, OUT, build, 'monsters')
