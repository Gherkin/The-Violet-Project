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

const offers = z.array(z.strictObject({ npc: z.string(), town: z.string(), price: z.number(), quest: z.string().optional() }));

// Written by generate/items.py. Do not edit the files by hand.
// The folder is the kind, such as helmets or swords.
const items = defineCollection({
	loader: glob({ pattern: '*/*.json', base: './src/data/items' }),
	schema: z.strictObject({
		id: z.number(),
		name: z.string(),
		description: z.string().optional(),
		armor: z.number().optional(),
		// Weapons only.
		attack: z.number().optional(),
		defense: z.number().optional(),
		twoHanded: z.boolean().optional(),
		range: z.number().optional(), // tiles
		shoots: z.string().optional(),
		ammoFor: z.string().optional(),
		breaks: z.number().optional(), // percent, each time you throw it
		charges: z.number().optional(), // hits before it breaks, also for rings and amulets
		lasts: z.strictObject({ seconds: z.number(), into: z.string() }).optional(),
		poison: z.number().optional(), // total damage
		magic: z
			.strictObject({ element: z.string(), min: z.number(), max: z.number(), mana: z.number(), level: z.number(), vocation: z.string() })
			.optional(),
		// Rings and amulets only.
		effects: z.array(z.string()).optional(),
		wearMinutes: z.number().optional(), // it is gone after this time, only counted while you wear it
		weight: z.number(), // oz
		boost: z.strictObject({ item: z.string(), armor: z.number(), minutes: z.number() }).optional(), // use this item on it
		absorbs: z.record(z.string(), z.number()), // percent
		drops: z.array(z.strictObject({ monster: z.string(), chance: z.number(), max: z.number().optional(), raid: z.string().optional() })),
		sellers: offers, // NPCs that sell it, cheapest first
		buyers: offers, // NPCs that buy it, highest price first
		quests: z.array(z.strictObject({ name: z.string().optional(), text: z.string() })),
		spells: z.array(
			z.strictObject({
				name: z.string(),
				words: z.string(),
				mana: z.number(),
				vocations: z.array(z.string()),
				amount: z.number(),
				from: z.string().optional(), // made from this item
			}),
		),
		other: z.string().optional(), // another way to get it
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
	items,
	notes,
};
