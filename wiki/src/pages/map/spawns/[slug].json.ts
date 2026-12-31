// The spawns of one monster, for scripts/map.ts.
import type { APIRoute } from 'astro';
import { getCollection, type CollectionEntry } from 'astro:content';

export const getStaticPaths = async () =>
	(await getCollection('spawns')).filter((e) => e.data.spawns.length > 0).map((entry) => ({ params: { slug: entry.id }, props: { entry } }));

export const GET: APIRoute<{ entry: CollectionEntry<'spawns'> }> = ({ props }) => {
	const { places, spawns } = props.entry.data;
	return Response.json({ start: places[0], spawns });
};
