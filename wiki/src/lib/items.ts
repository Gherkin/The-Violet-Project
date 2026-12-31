import { getCollection, type CollectionEntry } from 'astro:content';
import { cap, n } from './monsters';

export type Item = CollectionEntry<'items'>['data'];

/** The kinds of items with their titles. The key is the folder in src/data/items and the address. */
export const kinds = {
	'body-armors': 'Body armors',
	helmets: 'Helmets',
	legs: 'Legs',
	swords: 'Swords',
	axes: 'Axes',
	clubs: 'Clubs',
	wands: 'Wands',
	rods: 'Rods',
	'distance-weapons': 'Distance weapons',
	shields: 'Shields',
	rings: 'Rings',
	amulets: 'Amulets and necklaces',
};
export type Kind = keyof typeof kinds;

/** The kinds that are listed on /weapons/. */
export const weaponKinds: { kind: Kind; about: string }[] = [
	{ kind: 'swords', about: 'Melee weapons that use the sword skill.' },
	{ kind: 'axes', about: 'Melee weapons that use the axe skill. Some lances and spears belong here too.' },
	{ kind: 'clubs', about: 'Melee weapons that use the club skill, such as maces, hammers and staffs.' },
	{ kind: 'wands', about: 'For sorcerers. They cost mana, and the damage does not depend on a skill.' },
	{ kind: 'rods', about: 'For druids. They cost mana, and the damage does not depend on a skill.' },
	{ kind: 'distance-weapons', about: 'Bows, crossbows, their ammunition, and weapons that you throw.' },
];

/** What decides the order: the damage of a wand, the attack of a weapon, or the defence of an armor or shield. Rings and amulets have none. */
const strength = (d: Item) => (d.magic ? (d.magic.min + d.magic.max) / 2 : (d.attack ?? (d.effects ? undefined : (d.armor ?? (d.twoHanded === undefined ? d.defense : undefined))) ?? -1));

/** The strongest first, and the lightest first if that is equal. Rings and amulets by name. An id is like "helmets/steel-helmet". */
export const allItems = (await getCollection('items')).sort(
	(a, b) => strength(b.data) - strength(a.data) || (a.data.effects ? 0 : a.data.weight - b.data.weight) || a.data.name.localeCompare(b.data.name),
);
export const itemsOf = (kind: Kind) => allItems.filter((i) => i.id.startsWith(`${kind}/`));

/** Item number -> id of its page. */
export const pageOfItem = new Map(allItems.map((i) => [i.data.id, i.id]));

const base = import.meta.env.BASE_URL.replace(/\/$/, '');
/** The address of an item page or a kind, also when the site is in a subfolder. */
export const itemUrl = (id: string) => `${base}/${id}/`;

export const oz = (weight: number) => `${weight.toFixed(2)} oz`;
export const range = (tiles: number) => `${tiles} tile${tiles > 1 ? 's' : ''}`;

export function distanceType(d: Item) {
	if (d.ammoFor) return `Ammunition for a ${d.ammoFor}`;
	return d.shoots ? `Shoots ${d.shoots}s` : 'Thrown';
}

/** Like "20% less physical and fire damage". */
export function protection(d: Item) {
	const types = new Map<number, string[]>();
	for (const [type, value] of Object.entries(d.absorbs)) types.set(value, [...(types.get(value) ?? []), type]);
	return [...types].map(([value, t]) => `${value}% less ${t.length > 1 ? `${t.slice(0, -1).join(', ')} and ` : ''}${t.at(-1)} damage`).join(', ');
}

/** What a ring or amulet does when you wear it. */
export const effect = (d: Item) => [...(d.effects ?? []), protection(d), d.effects && d.armor && `+${d.armor} defence`].filter(Boolean).join('. ');

/** How long a ring or amulet lasts. */
export function lasts(d: Item) {
	if (d.wearMinutes) return `${d.wearMinutes} minutes`;
	return d.charges ? `${d.charges} hits` : undefined;
}

/** A column of a list page. Without a text, the value itself is shown. No value: an empty cell, always sorted last.
 * Only the text of a long column can wrap. */
export type Column = { label: string; value: (d: Item) => number | string | undefined; text?: (d: Item) => string; long?: boolean };

const weight: Column = { label: 'Weight', value: (d) => d.weight, text: (d) => oz(d.weight) };
const hands: Column = { label: 'Hands', value: (d) => (d.ammoFor ? undefined : d.twoHanded ? 2 : 1) };
const rangeColumn: Column = { label: 'Range', value: (d) => d.range };
const melee: Column[] = [{ label: 'Attack', value: (d) => d.attack }, { label: 'Defence', value: (d) => d.defense }, hands, weight];
const magic: Column[] = [
	{ label: 'Damage', value: strength, text: (d) => `${d.magic!.min}–${d.magic!.max}` },
	{ label: 'Element', value: (d) => cap(d.magic!.element) },
	{ label: 'Level', value: (d) => d.magic!.level },
	{ label: 'Mana', value: (d) => d.magic!.mana },
	rangeColumn,
	weight,
];
const armor: Column[] = [{ label: 'Defence', value: (d) => d.armor }, weight];
const distance: Column[] = [{ label: 'Attack', value: (d) => d.attack }, { label: 'Type', value: distanceType, long: true }, rangeColumn, hands, weight];

const shield: Column[] = [{ label: 'Defence', value: (d) => d.defense }, weight];
const jewelry: Column[] = [{ label: 'Effect', value: (d) => effect(d) || undefined, long: true }, { label: 'Lasts', value: (d) => d.wearMinutes ?? d.charges, text: (d) => lasts(d)! }, weight];

const gold = (price?: number) => (price === undefined ? '' : `${n(price)} gp`);
const monsters = (d: Item) => new Set(d.drops.map((drop) => drop.monster)).size;
const sources: Column[] = [
	{ label: 'Buy for', value: (d) => d.sellers[0]?.price, text: (d) => gold(d.sellers[0]?.price) },
	{ label: 'Sell for', value: (d) => d.buyers[0]?.price, text: (d) => gold(d.buyers[0]?.price) },
	{ label: 'Dropped by', value: (d) => monsters(d) || undefined, text: (d) => `${monsters(d)} monster${monsters(d) > 1 ? 's' : ''}` },
	{ label: 'Quests', value: (d) => d.quests.length || undefined },
];

/** Lists of these kinds are sorted on the name. */
export const sortedByName = (kind: Kind) => kind === 'rings' || kind === 'amulets';

/** The columns after the name. The table is sorted on the first one, or on the name. */
export function columnsOf(kind: Kind): Column[] {
	const own = { swords: melee, axes: melee, clubs: melee, wands: magic, rods: magic, 'distance-weapons': distance, 'body-armors': armor, helmets: armor, legs: armor, shields: shield, rings: jewelry, amulets: jewelry };
	return [...own[kind], ...sources];
}

export const explanation = (kind: Kind) => {
	const own = columnsOf(kind);
	if (own.includes(magic[0]!)) return 'Damage is per hit, before the protection of the target. Mana is what each hit costs you.';
	if (own.includes(jewelry[0]!)) return 'Time only counts while you wear the item. Each hit that the item weakens uses one of its hits.';
	if (own.includes(shield[0]!)) return 'Defence is the "Def" value in the game.';
	return own.includes(armor[0]!) ? 'Defence is the "Arm" value in the game.' : 'Attack and defence are the "Atk" and "Def" values in the game.';
};
