import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

export default defineConfig({
	// GitHub Pages serves the site from a subfolder. The workflow sets both values.
	site: process.env.WIKI_SITE,
	base: process.env.WIKI_BASE,
	integrations: [
		starlight({
			title: 'The Violet Project',
			// Gives notes the same Markdown features as normal pages, such as :::tip boxes.
			markdown: { processedDirs: ['./src/content/notes/'] },
			components: { Footer: './src/components/Footer.astro' },
			customCss: ['./src/styles/wiki.css'],
			sidebar: [
				{ label: 'Monsters', link: '/monsters/' },
				{ label: 'NPCs', link: '/npcs/' },
				{ label: 'Map', link: '/map/' },
                { label: 'Armor',
                    items: [
                        { label: 'Body armors', link: '/body-armors/' },
                        { label: 'Helmets', link: '/helmets/' },
                        { label: 'Legs', link: '/legs/' },
                        { label: 'Shields', link: '/shields/' },
                    ],
                },
				{ label: 'Weapons',
					items: [
						{ label: 'All weapons', link: '/weapons/' },
						{ label: 'Swords', link: '/swords/' },
						{ label: 'Axes', link: '/axes/' },
						{ label: 'Clubs', link: '/clubs/' },
						{ label: 'Wands', link: '/wands/' },
						{ label: 'Rods', link: '/rods/' },
						{ label: 'Distance weapons', link: '/distance-weapons/' },
					],
				},
				{ label: 'Spells',
					items: [
						{ label: 'All spells', link: '/spells/' },
						{ label: 'Sorcerer', link: '/sorcerer-spells/' },
						{ label: 'Druid', link: '/druid-spells/' },
						{ label: 'Paladin', link: '/paladin-spells/' },
						{ label: 'Knight', link: '/knight-spells/' },
					],
				},
				{ label: 'Runes', link: '/runes/' },
				{ label: 'Rings', link: '/rings/' },
				{ label: 'Amulets and necklaces', link: '/amulets/' },
				{ label: 'Quests', link: '/quests/' },
				{ label: 'Guides', items: [{ autogenerate: { directory: 'guides' } }] },
			],
		}),
	],
});
