import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

export default defineConfig({
	integrations: [
		starlight({
			title: 'The Violet Project',
			// Gives notes the same Markdown features as normal pages, such as :::tip boxes.
			markdown: { processedDirs: ['./src/content/notes/'] },
			customCss: ['./src/styles/wiki.css'],
			sidebar: [
				{ label: 'Monsters', link: '/monsters/' },
				{ label: 'Guides', items: [{ autogenerate: { directory: 'guides' } }] },
			],
		}),
	],
});
