import { getCollection, type CollectionEntry } from 'astro:content';

export type Monster = CollectionEntry<'monsters'>['data'];
export type Ability = Monster['attacks'][number];

export const allMonsters = (await getCollection('monsters')).sort((a, b) => a.data.name.localeCompare(b.data.name));

/** Finds a monster by name or page name. Stops the build if there is none, so typos are noticed. */
export function findMonster(name: string) {
	const key = name.toLowerCase();
	const found = allMonsters.find((m) => m.id === key || m.data.name.toLowerCase() === key);
	if (!found) throw new Error(`There is no monster called "${name}"`);
	return found;
}

/** The address of a monster page, also when the site is in a subfolder. */
export const monsterUrl = (id: string) => `${import.meta.env.BASE_URL.replace(/\/$/, '')}/monsters/${id}/`;

export const n = (value: number) => value.toLocaleString('en-US');
export const cap = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
const span = (lo = 0, hi = 0) => (lo === hi ? n(hi) : `${n(lo)}–${n(hi)}`);

/** 0.1 -> "0.1%" */
export const percent = (value: number) => `${Number(value.toPrecision(3))}%`;

export function abilityName(a: Ability) {
	switch (a.kind) {
		case 'melee': return 'Melee';
		case 'damage': return cap(a.element!);
		case 'condition': return { poison: 'Poisoning', fire: 'Burning', energy: 'Electrifying' }[a.element!] ?? cap(a.element!);
		case 'field': return `${cap(a.element!)} field`;
		case 'heal': return 'Heals itself';
		case 'haste': return 'Haste';
		case 'paralyze': return 'Paralyze';
		case 'outfit': return 'Changes outfit';
		case 'invisible': return 'Turns invisible';
		case 'drunk': return 'Makes drunk';
	}
}

export function abilityEffect(a: Ability) {
	const time = a.seconds ? ` for ${n(a.seconds)} s` : '';
	switch (a.kind) {
		case 'melee':
			return [a.max ? `up to ${n(a.max)}` : '', a.poison ? `poison, ${span(...a.poison)} in total` : ''].filter(Boolean).join(' + ');
		case 'damage': return `${span(a.min, a.max)}${a.element === 'mana drain' ? ' mana' : ''}`;
		case 'condition': return `${span(a.min, a.max)} in total, over time`;
		case 'field': return 'leaves a field on the ground';
		case 'heal': return `${span(a.min, a.max)} health`;
		case 'haste': return `+${span(a.min, a.max)}% speed${time}`;
		case 'paralyze': return `${span(Math.abs(a.max!), Math.abs(a.min!))}% slower${time}`;
		case 'outfit': return `into ${a.into}${time}`;
		case 'invisible':
		case 'drunk': return time.replace(' for ', '');
	}
}

export function abilityTarget(a: Ability) {
	if (a.kind === 'melee') return 'Next to it';
	const range = a.range ? `, up to ${a.range} tiles away` : '';
	switch (a.shape?.type) {
		case 'ball': return a.shape.size === 1 ? `Target${range}` : `Area around the target (radius ${a.shape.size})${range}`;
		case 'around': return `Area around itself (radius ${a.shape.size})`;
		case 'wave': return `Wave in front, ${a.shape.size} tiles long`;
		case 'beam': return `Beam in front, ${a.shape.size} tiles long`;
		default: return `Target${range}`;
	}
}

export const abilityEvery = (a: Ability) => (a.kind === 'melee' ? '2 s' : a.every === 1 ? '1 s' : `about ${a.every} s`);
