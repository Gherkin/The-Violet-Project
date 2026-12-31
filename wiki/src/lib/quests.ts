import type { CollectionEntry } from 'astro:content';

export type Quest = CollectionEntry<'quests'>['data'];
export const questUrl = (id: string) => `${import.meta.env.BASE_URL.replace(/\/$/, '')}/quests/${id}/`;

export type Danger = { monster: string; amount: number; position: [number, number, number] };

export const questKinds: Record<Quest['kind'], { name: string; text: string }> = {
	chest: { name: 'Chest', text: 'you only have to reach it. The route on the page is the whole quest.' },
	puzzle: { name: 'Chest with obstacles', text: 'there are levers, magic tiles or quest doors on the way, or no route is known. The route on the page is not the whole quest.' },
	missions: { name: 'Missions', text: 'an NPC asks you to do something. The page lists what to do, in the right order.' },
};

/** The dangerous monsters on the way to some places, each with its highest amount. */
export function dangersOf(places: Quest['places']) {
	const most = new Map<string, Danger>();
	for (const d of places.flatMap((p) => [...(p.steps ?? []).flatMap((s) => s.dangers ?? []), ...(p.calls ?? [])]))
		if (d.amount > (most.get(d.monster)?.amount ?? 0)) most.set(d.monster, d);
	return [...most.values()];
}
