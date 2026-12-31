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

// What a spell or a rune does.
const effect = z.strictObject({
	// Percent of 2 × level + 3 × magic level.
	power: z
		.strictObject({
			kind: z.enum(['damage', 'heal', 'over time']),
			min: z.number(),
			max: z.number(),
			element: z.string().optional(),
			atLeast: z.number().optional(), // the sum counts as at least this
			atMost: z.number().optional(),
			timesLevel: z.number().optional(), // also times level / this
		})
		.optional(),
	cures: z.string().optional(),
	area: z.array(z.array(z.number())).optional(), // seen when you look north: 1 is hit, 3 is hit and the middle
	// The stages of what it leaves on the ground. "after" is damage over time.
	field: z.array(z.strictObject({ seconds: z.number(), element: z.string().optional(), damage: z.number().optional(), after: z.number().optional() })).optional(),
	haste: z.strictObject({ percent: z.number(), seconds: z.number() }).optional(),
	light: z.strictObject({ level: z.number(), seconds: z.number() }).optional(),
});

// Written by generate/spells.py. Do not edit the files by hand.
const spells = defineCollection({
	loader: glob({ pattern: '*.json', base: './src/data/spells' }),
	schema: z.strictObject({
		name: z.string(),
		words: z.string(),
		group: z.enum(['attack', 'healing', 'support', 'conjuring', 'runes', 'houses']),
		level: z.number(),
		magicLevel: z.number(),
		mana: z.number(),
		manaPercent: z.number().optional(), // of your maximum mana
		soul: z.number(),
		premium: z.boolean(),
		learn: z.boolean(),
		exhaust: z.number(), // seconds
		vocations: z.array(z.string()), // empty: all
		parameter: z.string().optional(), // said after the words
		text: z.string().optional(),
		aim: z.enum(['front', 'self', 'player', 'around']).optional(),
		effect: effect.optional(),
		makes: z.strictObject({ id: z.number(), name: z.string(), amount: z.number(), from: z.string().optional() }).optional(),
		// Shown on /runes/ with the same page name.
		rune: z
			.strictObject({
				id: z.number(),
				name: z.string(),
				charges: z.number(),
				magicLevel: z.number(),
				mana: z.number(), // to use the rune
				exhaust: z.number(),
				onCreature: z.boolean(),
				range: z.number().optional(),
				vocations: z.array(z.string()),
				effect,
				weight: z.number(),
				blankPrice: z.number(),
				drops: z.array(z.strictObject({ monster: z.string(), chance: z.number() })),
				sellers: offers,
				buyers: offers,
				quests: z.array(z.strictObject({ name: z.string().optional(), text: z.string() })),
			})
			.optional(),
		teachers: z.array(z.strictObject({ npc: z.string(), town: z.string(), price: z.number(), vocations: z.array(z.string()), promoted: z.boolean().optional() })),
	}),
});

const position = { x: z.number(), y: z.number(), z: z.number() };

// Written by generate/worldmap.py. Do not edit the files by hand. The page name is the one of the monster.
const spawns = defineCollection({
	loader: glob({ pattern: '*.json', base: './src/data/spawns' }),
	schema: z.strictObject({
		places: z.array(
			z.strictObject({
				town: z.string(), // the nearest one
				kind: z.enum(['above', 'below']), // the ground
				cave: z.string().optional(), // the monster that the cave is named after
				...position,
				size: z.number(), // tiles
				amount: z.number(), // the most that can be alive at once
			}),
		),
		raids: z.array(z.strictObject({ town: z.string(), ...position })),
		spawns: z.array(z.tuple([z.number(), z.number(), z.number(), z.number(), z.number()])), // x, y, floor, amount, seconds
	}),
});

const reward = z.strictObject({ id: z.number(), name: z.string(), amount: z.number(), key: z.number().optional() });

const tile = z.tuple([z.number(), z.number(), z.number()]); // x, y, floor

// Written by generate/quests.py. Do not edit the files by hand.
const quests = defineCollection({
	loader: glob({ pattern: '*.json', base: './src/data/quests' }),
	schema: z.strictObject({
		name: z.string(), // the name that players use, or made from the reward if there is none
		// chest: the route is the whole quest. puzzle: there are levers, magic tiles or quest doors on the way. missions: for an NPC.
		kind: z.enum(['chest', 'puzzle', 'missions']),
		town: z.string(), // the closest
		npc: z.string().optional(), // where the quest starts
		text: z.string().optional(), // what the NPC wants
		rewards: z.array(reward).optional(), // from the NPC
		other: z.string().optional(), // from the NPC, not an item
		chests: z.array(reward).optional(), // from chests
		note: z.string().optional(), // about the chests
		// Monsters near the routes, the strongest first. The amount is how many can be on one screen, most of them near the position.
		dangers: z.array(z.strictObject({ monster: z.string(), amount: z.number(), position: tile, dangerous: z.boolean() })),
		// What to do, in this order, with numbers of the places.
		missions: z.array(z.strictObject({ title: z.string(), text: z.string().optional(), places: z.array(z.number()) })).optional(),
		// Chests that are close together are one place. Without a route there are no steps.
		places: z.array(
			z.strictObject({
				title: z.string(), // the NPC or what is in the chests
				position: tile,
				text: z.string(),
				from: z.string().optional(), // the town where the route starts
				calls: z.array(z.strictObject({ monster: z.string(), amount: z.number(), position: tile })).optional(), // monsters that the NPC calls
				steps: z
					.array(
						z.strictObject({
							floor: z.number(),
							line: z.string(), // the corners of the walk, for the map: "32369,32241 32375,32241"
							walk: z.string().optional(), // the same in words
							how: z.string().optional(), // how to go on at the end, not for the last step
							// Only the dangerous monsters near this step, and the parts of the line near them.
							dangers: z.array(z.strictObject({ monster: z.string(), amount: z.number(), position: tile })).optional(),
							dangerous: z.array(z.string()).optional(),
							far: z.boolean().optional(), // the next step starts somewhere else
							needs: z.array(z.strictObject({ text: z.string(), position: tile })).optional(), // doors and other obstacles
						}),
					)
					.optional(),
				tools: z.array(z.string()).optional(),
			}),
		),
	}),
});

// What you can say to an NPC, and the answers from the first to the last one that the server tries.
type Block = {
	say: string[]; // each of these works
	answers: {
		if?: string[];
		text: string[];
		does?: { text: string; x?: number; y?: number; z?: number }[];
		ends?: boolean; // the conversation
		like?: string; // you can answer the same as after this word
		replies?: Block[];
	}[];
};
const block: z.ZodType<Block> = z.lazy(() =>
	z.strictObject({
		say: z.array(z.string()),
		answers: z.array(
			z.strictObject({
				if: z.array(z.string()).optional(),
				text: z.array(z.string()),
				does: z.array(z.strictObject({ text: z.string(), x: z.number().optional(), y: z.number().optional(), z: z.number().optional() })).optional(),
				ends: z.boolean().optional(),
				like: z.string().optional(),
				replies: z.array(block).optional(),
			}),
		),
	}),
);
const goods = z.array(
	z.strictObject({
		id: z.number(),
		name: z.string(),
		price: z.number(),
		amount: z.number().optional(), // you get this many for the price
		charges: z.number().optional(), // runes only
		say: z.string().optional(), // what you call it, if other items have the same name
		if: z.array(z.string()).optional(),
	}),
);

// Written by generate/npcs.py. Do not edit the files by hand.
const npcs = defineCollection({
	loader: glob({ pattern: '*.json', base: './src/data/npcs' }),
	schema: z.strictObject({
		name: z.string(),
		// An outfit with its colours, or an item.
		look: z.strictObject({
			item: z.number().optional(),
			type: z.number().optional(),
			head: z.number().optional(),
			body: z.number().optional(),
			legs: z.number().optional(),
			feet: z.number().optional(),
		}),
		town: z.string(), // the nearest one
		place: z.string(),
		...position,
		job: z.string(), // the answer to "job"
		services: z.array(z.string()),
		sells: goods,
		buys: goods,
		spells: z.array(z.strictObject({ name: z.string(), price: z.number(), vocations: z.array(z.string()), promoted: z.boolean().optional() })),
		travels: z.array(z.strictObject({ to: z.string(), price: z.number(), premium: z.boolean(), ...position, if: z.array(z.string()).optional() })),
		quests: z.array(z.strictObject({ name: z.string(), about: z.string(), text: z.string(), page: z.string().optional(), others: z.array(z.string()) })), // page: in src/data/quests
		talk: z.strictObject({
			greeting: z.array(block).optional(),
			talk: z.array(block).optional(),
			any: z.array(block).optional(), // after each question that has no answer of its own
			busy: z.array(block).optional(),
			leaving: z.array(block).optional(),
			trade: z.array(z.strictObject({ kind: z.enum(['buy', 'sell', 'spell']), question: z.string(), replies: z.array(block) })).optional(),
		}),
	}),
});

// Written by hand. notes/monsters/dragon.mdx is shown on /monsters/dragon/, notes/quests/annihilator-quest.mdx on /quests/annihilator-quest/.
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
	spells,
	spawns,
	quests,
	npcs,
	notes,
};
