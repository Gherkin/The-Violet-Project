import { getCollection, type CollectionEntry } from 'astro:content';
import { cap, n } from './monsters';
import type { Power } from './power';

export type Spell = CollectionEntry<'spells'>['data'];
export type Rune = NonNullable<Spell['rune']>;
export type Effect = Rune['effect'];

export const allSpells = (await getCollection('spells')).sort((a, b) => a.data.name.localeCompare(b.data.name));
/** The spells that make a rune. The page of the rune has the same name as the page of the spell. */
export const allRunes = allSpells.filter((s) => s.data.rune);
/** Each vocation with its name after the promotion. */
export const promotions = { Sorcerer: 'Master Sorcerer', Druid: 'Elder Druid', Paladin: 'Royal Paladin', Knight: 'Elite Knight' };
export type Vocation = keyof typeof promotions;

/** The spells that a vocation can cast, also after the promotion. The lowest level first, and spells without a level last. */
export const spellsOf = (vocation: Vocation) =>
	allSpells
		.filter(({ data: s }) => !s.vocations.length || s.vocations.includes(vocation) || s.vocations.includes(promotions[vocation]))
		.sort((a, b) => (a.data.level || 9999) - (b.data.level || 9999));
/** Item number -> the spell that makes this rune. */
export const runeOfItem = new Map(allRunes.map((s) => [s.data.rune!.id, s]));

/** Stops the build if there is no spell with this name. */
export function findSpell(name: string) {
	const found = allSpells.find((s) => s.data.name === name);
	if (!found) throw new Error(`There is no spell called "${name}"`);
	return found;
}

const base = import.meta.env.BASE_URL.replace(/\/$/, '');
export const spellUrl = (id: string) => `${base}/spells/${id}/`;
export const runeUrl = (id: string) => `${base}/runes/${id}/`;

export const groups = { attack: 'Attack', healing: 'Healing', support: 'Support', conjuring: 'Items', runes: 'Rune', houses: 'House' };

export const vocations = (list: string[]) => list.join(', ') || 'Everyone';
/** Like: exura sio "name" */
export const sentence = (s: Spell) => (s.parameter ? `${s.words} "${s.parameter}"` : s.words);
export const mana = (s: Spell) => (s.manaPercent ? `${s.manaPercent}% of your maximum mana` : n(s.mana));

const time = (seconds: number) => {
	const parts = [Math.floor(seconds / 60), seconds % 60];
	return seconds < 120 ? `${seconds} seconds` : `${parts[0]} minutes${parts[1] ? ` and ${parts[1]} seconds` : ''}`;
};

/** Like "130–170% of (2 × level + 3 × magic level)". */
export function formula(p: Power) {
	const sum = '2 × level + 3 × magic level';
	const limited = p.atLeast ? `(${sum}, but at least ${p.atLeast})` : p.atMost ? `(${sum}, but at most ${p.atMost})` : `(${sum})`;
	return `${p.min === p.max ? p.max : `${p.min}–${p.max}`}% of ${limited}${p.timesLevel ? ` × level / ${p.timesLevel}` : ''}`;
}

export const powerName = (p: Power) => ({ damage: `${cap(p.element ?? '')} damage`, heal: 'Healing', 'over time': `${cap(p.element ?? '')} damage over time` })[p.kind]!;

function fieldText(field: NonNullable<Effect['field']>) {
	return field
		.map((f, i) => {
			const harm = [f.damage && `${f.damage} ${f.element} damage when you step on it`, f.after && `${f.after} ${f.element} damage over time`].filter(Boolean).join(', and ');
			const kind = harm || (field.length > 1 ? 'no damage' : '');
			return `${i ? 'Then ' : ''}${kind ? `${kind}, for ` : i ? 'for ' : 'For '}${time(f.seconds)}.`;
		})
		.join(' ');
}

/** The rows about what a spell or rune does, for the stats table. */
export function effectRows(e: Effect): [string, string][] {
	return (
		[
			e.power && [powerName(e.power), formula(e.power)],
			e.cures && ['Cures', cap(e.cures)],
			e.haste && ['Speed', `+${e.haste.percent}% for ${time(e.haste.seconds)}`],
			e.light && ['Light', `Radius ${e.light.level} at first. It gets smaller, and is gone after ${time(e.light.seconds)}`],
			e.field && ['On the ground', fieldText(e.field)],
		] as (false | undefined | '' | [string, string])[]
	).filter((row) => !!row);
}

/** Tiles that are hit. */
export const tiles = (area: number[][]) => area.flat().filter(Boolean).length;
