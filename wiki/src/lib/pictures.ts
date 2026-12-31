import { existsSync, readFileSync } from 'node:fs';

const base = import.meta.env.BASE_URL.replace(/\/$/, '');

/** A picture in public/img with its size. Stops the build if it is missing. */
function picture(path: string, width: (file: Buffer) => number, height: (file: Buffer) => number) {
	const file = `public/img/${path}`;
	if (!existsSync(file)) throw new Error(`${file} is missing, run generate/sprites.py (see README.md)`);
	const data = readFileSync(file);
	return { src: `${base}/img/${path}`, width: width(data), height: height(data) };
}

export const monsterPicture = (slug: string) => picture(`monsters/${slug}.gif`, (f) => f.readUInt16LE(6), (f) => f.readUInt16LE(8));
const png = (path: string) => picture(path, (f) => f.readUInt32BE(16), (f) => f.readUInt32BE(20));
export const itemPicture = (id: number) => png(`items/${id}.png`);
export const npcPicture = (slug: string) => png(`npcs/${slug}.png`);
