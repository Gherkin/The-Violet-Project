import { getEntry, type CollectionEntry } from 'astro:content';
import { findMonster } from './monsters';

export type Place = CollectionEntry<'spawns'>['data']['places'][number];

const base = import.meta.env.BASE_URL.replace(/\/$/, '');

/** The address of the map with a mark on a tile. The page reads these values in scripts/map.ts. */
export function mapUrl(to: { x: number; y: number; z: number; zoom?: number; monster?: string; quest?: string; place?: number }) {
	const values = Object.entries(to).filter(([, value]) => value !== undefined);
	return `${base}/map/?${new URLSearchParams(values.map(([key, value]) => [key, String(value)]))}`;
}

/** A zoom that shows a whole place. */
export const zoomFor = (size: number) => Math.max(1, Math.min(6, Math.floor(600 / (size + 20))));

export async function spawnsOf(monster: string) {
	const entry = await getEntry('spawns', monster);
	if (!entry) throw new Error(`src/data/spawns/${monster}.json is missing, run "npm run generate"`);
	return entry.data;
}

/** The places of a monster under one name, such as "Ankrahmun larva caves", most monsters first. */
export function groupPlaces(places: Place[]) {
	const groups = new Map<string, Place[]>();
	for (const place of places) {
		const key = [place.town, place.kind, place.cave].join('|');
		groups.set(key, [...(groups.get(key) ?? []), place]);
	}
	return [...groups.values()]
		.map((list) => {
			const { town, kind, cave } = list[0]!;
			const other = places.some((p) => p.town === town && p.cave) ? 'other places ' : '';
			const name = cave
				? `${town} ${findMonster(cave).data.name.toLowerCase()} ${list.length > 1 ? 'caves' : 'cave'}`
				: `${town}, ${kind === 'above' ? 'above ground' : `${other}underground`}`;
			return { name, places: list, amount: list.reduce((sum, p) => sum + p.amount, 0) };
		})
		.sort((a, b) => b.amount - a.amount);
}

/** 7 -> "ground floor" */
export function floorName(z: number) {
	const floors = Math.abs(z - 7);
	return floors ? `${floors} ${floors > 1 ? 'floors' : 'floor'} ${z > 7 ? 'underground' : 'up'}` : 'ground floor';
}
