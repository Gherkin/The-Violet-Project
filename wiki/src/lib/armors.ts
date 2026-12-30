import { getCollection } from 'astro:content';

/** The best defence first, and the lightest first if that is equal. */
export const allArmors = (await getCollection('bodyArmors')).sort(
	(a, b) => b.data.armor - a.data.armor || a.data.weight - b.data.weight || a.data.name.localeCompare(b.data.name),
);

/** The address of a body armor page, also when the site is in a subfolder. */
export const armorUrl = (id: string) => `${import.meta.env.BASE_URL.replace(/\/$/, '')}/body-armors/${id}/`;

export const oz = (weight: number) => `${weight.toFixed(2)} oz`;
