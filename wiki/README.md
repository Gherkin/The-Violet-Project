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

Notes can use `Monster`, `Npc`, `LootTable`, `MapLink` and all Starlight components (`Tabs`,
`Steps`, `Card` and so on) without importing them. Pages in `docs/` must import
them first. New components go in `src/components/`. To use one in notes without
an import, add it to the list in `src/pages/monsters/[slug].astro`.

The build stops if a note or a link names a monster or an NPC that does not exist.

The site is in a subfolder on GitHub Pages, so do not start links with `/`. Use
`<Monster name="..." />`, or a relative link such as `../reading-monster-pages/`.
The build on GitHub stops if a link is broken.

## Generated data

`src/data/monsters/*.json` is written by `generate/monsters.py`, and
`src/data/items` (armors, weapons, shields, rings and amulets) by `generate/items.py`, and
`src/data/spells` (spells, and the runes that they make) by `generate/spells.py`,
`src/data/quests` by `generate/quests.py`, and `src/data/npcs` by `generate/npcs.py`. Do not edit them.
After a change to monsters, items, spells, NPCs, raids, quests, spawns or the map, run:

```sh
npm run generate
```

and commit the result. It needs Python 3 with `generate/requirements.txt`, and `spawns.xml` and `map.otbm` in
`gameserver/data/world`, from `gameserver/data/world.7z`. The scripts take `--check`,
which tells whether the files are up to date.

The server has no names for most quests. `QUEST_NAMES` in `generate/items.py` has the names
that players use, from TibiaWiki. Only names come from there: the rewards and places are
from the server files, because other versions of the game differ. Quests that
start at an NPC are in `NPC_QUESTS` in `generate/quests.py`, with texts written by hand.
If such a quest has the same name as a quest with chests, they share one page.
`generate/missions.py` has the missions of those quests, and what each quest door asks for, also written by
hand from the NPC files. The generator stops if a route goes through a quest door that is not in `DOORS`.

Each quest has a page with dangers, location and reward. To add your own text to
`/quests/annihilator-quest/`, write `src/content/notes/quests/annihilator-quest.mdx`.
The routes come from `utils/pathfinder` and start at the closest town. The dangers are the monsters
that spawn near those routes. A monster is listed as dangerous from 150 experience, or 20 on
Rookgaard (`DANGEROUS` in `generate/quests.py`). The amount is how many spawn within one screen.

## Map

`/map/` shows the world in the colours of the minimap. To link to a place from a note:

```mdx
The dragons are <MapLink x={32820} y={32150} z={8}>in this cave</MapLink>.
```

To get the numbers, click on the map: they are shown below it, and in the address. Floor 7 is the ground and
8 is the first floor underground. `monster="dragon"` also marks the spawns of a monster, and `zoom={4}` sets the
size of a tile in pixels. `quest="annihilator-quest"` shows the routes of a quest, and `place={0}` only the first of them.

`generate/worldmap.py` (part of `npm run generate`) makes the floors in `public/img/map` from `map.otbm`, and
`src/data/spawns` from `spawns.xml`. A tile gets the colour of its topmost item, as in the map editor.
"Where to find it" on a monster page groups the spawns like this:

- Underground, a place is all that you can walk to without going above ground. It is named after its most common
  monster, on the pages of monsters that are at least a quarter of it.
- Above ground, spawns with at most 30 tiles between them are one place.
- A place belongs to the nearest town. `REGIONS` in `worldmap.py` has the exceptions.

## Pictures

`public/img` holds a walking animation for each monster, a picture of each NPC, and an icon for each
dropped or traded item, each rune and each item with a page. They are made from the files of a Tibia 8.00 client, which are not
in this repository. After adding a monster, an NPC, a drop, a shop item or a new look, run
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

The damage of distance weapons is in `src/lib/power.ts`, and must be the same as `Weapons::getMaxWeaponDamage` in
`weapons.cpp` with `useClassicCombatFormulas = true`. The damage of the burst arrow is in `src/pages/[kind]/[slug].astro`,
from `burst_arrow.lua`.

## NPCs

`generate/npc_script.py` reads the scripts in `gameserver/data/npc/behavior`, and `generate/npcs.py` finds the
shops, spells, trips and conversations in them. The conversations are for `worldType = "pvp"` and
`spellRequirementSystem = "level"`. Lines that the server can never reach are left out.

The texts about quests are written by hand in `generate/npc_quests.py`. After a change to a quest, check them. A quest
with the name of a quest page links to that page. The generator stops if a script uses a quest number that has no text
there, or if an NPC on a quest page is missing in the list of that quest.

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
