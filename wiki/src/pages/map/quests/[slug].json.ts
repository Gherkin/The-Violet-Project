// The routes of one quest, for scripts/map.ts.
import type { APIRoute } from 'astro';
import { getCollection, type CollectionEntry } from 'astro:content';
import { findMonster } from '../../../lib/monsters';

const points = (line: string) => line.split(' ').map((p) => p.split(',').map(Number));

export const getStaticPaths = async () => (await getCollection('quests')).map((entry) => ({ params: { slug: entry.id }, props: { entry } }));

export const GET: APIRoute<{ entry: CollectionEntry<'quests'> }> = ({ props }) =>
	Response.json(
		props.entry.data.places.map(({ title, position, steps = [] }) => ({
			title,
			position,
			steps: steps.map(({ floor, line, how, dangers, dangerous }) => ({
				z: floor,
				how,
				points: points(line),
				dangers: dangers?.map((d) => `${d.amount} ${findMonster(d.monster).data.name}`).join(', '),
				dangerous: dangerous?.map(points),
			})),
		})),
	);
