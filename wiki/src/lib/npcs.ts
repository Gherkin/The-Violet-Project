import { getCollection, type CollectionEntry } from 'astro:content';
import { n } from './monsters';
import { itemPicture, npcPicture } from './pictures';

export type Npc = CollectionEntry<'npcs'>['data'];
export type Goods = Npc['sells'][number];
export type Block = NonNullable<Npc['talk']['talk']>[number];

export const allNpcs = (await getCollection('npcs')).sort((a, b) => a.data.name.localeCompare(b.data.name));
const byName = new Map(allNpcs.map((npc) => [npc.data.name.toLowerCase(), npc]));

/** Finds an NPC by name. Stops the build if there is none, so typos are noticed. */
export function findNpc(name: string) {
	const found = byName.get(name.toLowerCase());
	if (!found) throw new Error(`There is no NPC called "${name}"`);
	return found;
}

export const npcUrl = (id: string) => `${import.meta.env.BASE_URL.replace(/\/$/, '')}/npcs/${id}/`;

/** Some NPCs look like an item. */
export const pictureOf = (npc: (typeof allNpcs)[number]) => (npc.data.look.item ? itemPicture(npc.data.look.item) : npcPicture(npc.id));

/** What an NPC does, in a few words. */
export function summary({ sells, buys, spells, travels, services, quests }: Npc) {
	const count = (list: unknown[], one: string) => `${n(list.length)} ${one}${list.length > 1 ? 's' : ''}`;
	const ids = (list: Goods[]) => [...new Set(list.map((g) => g.name))];
	return [
		sells.length > 0 && `Sells ${count(ids(sells), 'item')}`,
		buys.length > 0 && `Buys ${count(ids(buys), 'item')}`,
		spells.length > 0 && `Teaches ${count([...new Set(spells.map((s) => s.name))], 'spell')}`,
		travels.length > 0 && 'Takes you to other places',
		...services,
		quests.length > 0 && 'Takes part in quests',
	].filter((text) => typeof text === 'string');
}
