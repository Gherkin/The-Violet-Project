# NPC dialogue tests

`tfs --npc-test=<file or folder>` loads the server data (items, vocations,
spells, scripts, NPC files), runs the tests and exits. It needs no database,
no map and no game client. Run it from the `gameserver` folder, so the server
finds `data/`, `config.lua.dist` and `key.pem`.

    ./build/tfs --npc-test=tests/npc/common --npc-test=tests/npc/level
    TVP_SPELL_REQUIREMENT_SYSTEM=magiclevel \
        ./build/tfs --npc-test=tests/npc/common --npc-test=tests/npc/magiclevel

Or with Docker, from the `gameserver` folder (runs both commands above):

    docker build --target test .

Exit code: 0 all tests passed, 1 a test failed, 2 the tests could not run
(a missing path, a syntax error in a .test file, or a load error).

## Folders

- `common/` runs in both spell modes.
- `level/` runs with `spellRequirementSystem = "level"` (the default).
- `magiclevel/` runs with `spellRequirementSystem = "magiclevel"`.

A folder argument runs every `*.test` file in it, not in subfolders.

## File format

One command per line. `#` starts a comment line.

    test <name>          start a new test; the NPC and player are made again
    npc <Name>           load data/npc/<name>.xml (must have a behavior file)
    player key=value ... set up the test player (see below)
    say <text>           the player says <text> to the NPC
    expect <text>        the next NPC reply must contain <text>
    silent               the NPC must not have said anything (else) to the last line

`npc` and `player` lines before the first `test` apply to every test in the
file. Inside a test, `player` changes only the keys it names.

Player keys: `name` (default Tester), `vocation` (name such as paladin, or
id), `level`, `maglevel`, `gold` (coins in the hand and ammo slots, at most
1009999), `premium` (yes/no), `sex` (male/female), `knows` (a spell name the
player has already learned; repeat the key for more). Quote a value with
spaces: `knows="Ultimate Healing"`. Text after `say` and `expect` may be in
quotes too.

## How it works

The player and NPC are not placed on a map. They get fixed positions next to
each other, so the NPC's 3x3 talk range check passes. After each `say`, the
NPC's queued replies run at once instead of after their normal delays.
Replies that a test does not `expect` are dropped at the next `say`.

Because there is no map, walk steps are skipped, and NPC actions that need a
map (teleports, summons, items that do not fit and drop to the floor) are
untested and may not work. The current tests cover dialogue, topics, money
and learning spells.
