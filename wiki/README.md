# Wiki

A static site built with Astro and Starlight. Part of it is generated from
`gameserver/data`, and part of it is written by hand.

```sh
npm install
npm run dev        # preview while you write
npm run build      # writes the site to dist/
npm run check      # type check
npm run links      # find broken links in dist/, run it after a build
npm test           # tests for the generator
```

## Writing

| What | Where |
|---|---|
| Text on a monster page | `src/content/notes/monsters/<page name>.mdx` |
| Your own pages | `src/content/docs/`, for example `guides/` |

The page name is the last part of the address: `dragon-lord` for
`/monsters/dragon-lord/`. A note can have a `summary`, which is shown at the top
of the page. The rest is shown under "Notes" at the bottom:

```mdx
---
summary: One or two sentences.
---

### A heading

Text, and a link to <Monster name="dragon lord" />.

<LootTable monster="dragon" />
```

Notes can use `Monster`, `LootTable`, `MapLink` and all Starlight components (`Tabs`,
`Steps`, `Card` and so on) without importing them. Pages in `docs/` must import
them first. New components go in `src/components/`. To use one in notes without
an import, add it to the list in `src/pages/monsters/[slug].astro`.

The build stops if a note or a link names a monster that does not exist.

The site is in a subfolder on GitHub Pages, so do not start links with `/`. Use
`<Monster name="..." />`, or a relative link such as `../reading-monster-pages/`.
The build on GitHub stops if a link is broken.

## Generated data

`src/data/monsters/*.json` is written by `generate/monsters.py`, and
`src/data/items` (armors, weapons, shields, rings and amulets) by `generate/items.py`, and
`src/data/spells` (spells, and the runes that they make) by `generate/spells.py`. Do not edit them.
After a change to monsters, items, spells, NPC shops, raids or quest chests, run:

```sh
npm run generate
```

and commit the result. It needs Python 3, and `spawns.xml` and `map.otbm` in
`gameserver/data/world`, from `gameserver/data/world.7z`. The scripts take `--check`,
which tells whether the files are up to date.

The server has no names for most quests. A name in `QUEST_NAMES` in
`generate/items.py` must come from the server files, not from another wiki.

## Map

`/map/` shows the world in the colours of the minimap. To link to a place from a note:

```mdx
The dragons are <MapLink x={32820} y={32150} z={8}>in this cave</MapLink>.
```

To get the numbers, click on the map: they are shown below it, and in the address. Floor 7 is the ground and
8 is the first floor underground. `monster="dragon"` also marks the spawns of a monster, and `zoom={4}` sets the
size of a tile in pixels.

`generate/worldmap.py` (part of `npm run generate`) makes the floors in `public/img/map` from `map.otbm`, and
`src/data/spawns` from `spawns.xml`. A tile gets the colour of its topmost item, as in the map editor.
"Where to find it" on a monster page groups the spawns like this:

- Underground, a place is all that you can walk to without going above ground. It is named after its most common
  monster, on the pages of monsters that are at least a quarter of it.
- Above ground, spawns with at most 30 tiles between them are one place.
- A place belongs to the nearest town. `REGIONS` in `worldmap.py` has the exceptions.

## Pictures

`public/img` holds a walking animation for each monster and an icon for each
dropped item, each rune and each item with a page. They are made from the files of a Tibia 8.00 client, which are not
in this repository. After adding a monster, a drop or a new look, run
`npm run generate` first, and then (needs Pillow):

```sh
python3 generate/sprites.py /path/to/tibia-8.00
```

The script also writes `generate/minimap-colours.json`, the map colour of each item, so that the map can be
made without the client.

The build stops if a picture is missing. The artwork is copyright CipSoft GmbH and
is not covered by the license of this repository.

## Spells

The texts about what a spell does are in `TEXTS` in `generate/spells.py`, for spells where the numbers in the
script do not say enough. The levels are for `spellRequirementSystem = "level"`. The damage formula is in
`src/lib/spells.ts`, and must be the same as `Player:computeDamage` in `functions.lua`.

## Rates

Drop chances and loot values are for `rateLoot = 1`, and experience for
`rateExp = 1`.

## Publishing

Each push to `main` that changes the wiki or its game data publishes it to
<https://gherkin.github.io/The-Violet-Project/>.

## Docker

The same push builds
`ghcr.io/gherkin/the-violet-project-wiki:latest`. It serves plain HTTP on port 8080:

```sh
docker run -d --name violet-wiki --restart unless-stopped -p 8090:8080 \
    ghcr.io/gherkin/the-violet-project-wiki:latest
```
