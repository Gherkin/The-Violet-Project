import { getCollection } from 'astro:content';

/** The kinds of armor with their titles. The key is the folder in src/data/armors and the address. */
export const kinds = { 'body-armors': 'Body armors', helmets: 'Helmets', legs: 'Legs' };
export type Kind = keyof typeof kinds;

/** The best defence first, and the lightest first if that is equal. An id is like "helmets/steel-helmet". */
export const allArmors = (await getCollection('armors')).sort(
	(a, b) => b.data.armor - a.data.armor || a.data.weight - b.data.weight || a.data.name.localeCompare(b.data.name),
);
export const armorsOf = (kind: Kind) => allArmors.filter((a) => a.id.startsWith(`${kind}/`));

/** Item number -> id of its page. */
export const armorOfItem = new Map(allArmors.map((a) => [a.data.id, a.id]));

/** The address of an armor page, also when the site is in a subfolder. */
export const armorUrl = (id: string) => `${import.meta.env.BASE_URL.replace(/\/$/, '')}/${id}/`;

export const oz = (weight: number) => `${weight.toFixed(2)} oz`;
