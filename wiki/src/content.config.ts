import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';
import { docsLoader } from '@astrojs/starlight/loaders';
import { docsSchema } from '@astrojs/starlight/schema';

const ability = z.strictObject({
	kind: z.enum(['melee', 'damage', 'condition', 'field', 'heal', 'haste', 'paralyze', 'outfit', 'invisible', 'drunk']),
	// Cast about once every this many seconds. Melee has no value.
	every: z.number().positive().optional(),
	shape: z.strictObject({ type: z.enum(['single', 'ball', 'around', 'wave', 'beam']), size: z.number().optional() }).optional(),
	range: z.number().optional(),
	element: z.string().optional(),
	min: z.number().optional(),
	max: z.number().optional(),
	seconds: z.number().optional(),
	into: z.string().optional(),
	skill: z.number().optional(),
	attack: z.number().optional(),
	// Melee only: the maximum after this many melee attacks.
	training: z.strictObject({ hits: z.number(), max: z.number() }).optional(),
	poison: z.tuple([z.number(), z.number()]).optional(),
});

// Written by generate/monsters.py. Do not edit the files by hand.
const monsters = defineCollection({
	loader: glob({ pattern: '*.json', base: './src/data/monsters' }),
	schema: z.strictObject({
		name: z.string(),
		shownAs: z.string(),
		article: z.string(),
		look: z.number(),
		health: z.number().positive(),
		experience: z.number(),
		speed: z.number(),
		armor: z.number(),
		defense: z.number(),
		race: z.string(),
		summonMana: z.number().nullable(),
		convinceMana: z.number().nullable(),
		hostile: z.boolean(),
		keepsLook: z.boolean(),
		illusionable: z.boolean(),
		pushable: z.boolean(),
		pushesItems: z.boolean(),
		pushesCreatures: z.boolean(),
		keepsDistance: z.number().nullable(),
		fleesAt: z.number().nullable(),
		seesInvisible: z.boolean(),
		immunities: z.array(z.string()),
		attacks: z.array(ability),
		abilities: z.array(ability),
		maxSummons: z.number(),
		summons: z.array(z.strictObject({ name: z.string(), max: z.number(), every: z.number(), slug: z.string() })),
		summonedBy: z.array(z.string()),
		voices: z.array(z.strictObject({ text: z.string(), yell: z.boolean() })),
		loot: z.array(
			z.strictObject({
				id: z.number(),
				name: z.string(),
				max: z.number(),
				chance: z.number().min(0).max(100), // percent
				price: z.number().optional(),
				buyers: z.array(z.string()).optional(),
			}),
		),
		lootValue: z.number(),
	}),
});

// Written by hand. notes/monsters/dragon.mdx is shown on /monsters/dragon/.
const notes = defineCollection({
	loader: glob({ pattern: '**/*.{md,mdx}', base: './src/content/notes' }),
	schema: z.strictObject({
		summary: z.string().optional(), // shown at the top of the page
	}),
});

export const collections = {
	docs: defineCollection({ loader: docsLoader(), schema: docsSchema() }),
	monsters,
	notes,
};
