# NPC and spell tests

`tfs --npc-test=<file or folder>` loads the server data (items, vocations,
spells, scripts, NPC files), runs the tests and exits. It needs no database,
no map and no game client. Run it from the `gameserver` folder, so the server
finds `data/`, `config.lua.dist` and `key.pem`.

To run everything (what CI and the Docker test stage run), from `gameserver`:

    tests/run-tests.sh build/tfs

or with Docker:

    docker build --target test .

`tests/run-tests.sh` first runs `python3 tests/tools/spelltests.py check`
(see below), then runs the tests with `spellRequirementSystem` unset, `level`,
`magiclevel`, `MagicLevel`, `LEVEL` and the invalid value `foo`. For `foo` it
also checks the warning and that the server behaves like `level`. Last, it
checks that the level tests fail in magiclevel mode, so the modes really
differ.

One mode by hand:

    ./build/tfs --npc-test=tests/npc/common --npc-test=tests/npc/generated/common \
        --npc-test=tests/npc/level --npc-test=tests/npc/generated/level
    TVP_SPELL_REQUIREMENT_SYSTEM=magiclevel ./build/tfs \
        --npc-test=tests/npc/common --npc-test=tests/npc/generated/common \
        --npc-test=tests/npc/magiclevel --npc-test=tests/npc/generated/magiclevel

Exit code: 0 all tests passed, 1 a test failed, 2 the tests could not run
(a missing path, a syntax error in a .test file, or a load error).

## Folders

- `common/` runs in both spell modes.
- `level/` runs with `spellRequirementSystem = "level"` (the default).
- `magiclevel/` runs with `spellRequirementSystem = "magiclevel"`.
- `generated/common`, `generated/level`, `generated/magiclevel`: the same, but
  written by `tests/tools/spelltests.py generate`. Do not edit them.
- `lua/`: Lua helpers for `luafile`.

A folder argument runs every `*.test` file in it, not in subfolders.

## Generated tests and reference data

`tests/spells/classic_magic_levels.csv` holds the magic level each spell
needed before Tibia 7.6, from the official tibia.com spell list (the source
URL is in the file).

`python3 tests/tools/spelltests.py generate` reads the spell scripts, the
spell-teacher NPC files and that list, and writes:

- `generated/common/classic_values.test`: the old magic level the server
  loaded for every instant spell (-1 for none).
- `generated/<mode>/cast.test`: for every instant spell, the casting check one
  step below each requirement (refused, with the cancel message) and at the
  requirement (allowed).
- `generated/<mode>/teacher_<npc>.test`: for every spell every spell-teacher
  NPC sells: refused one level and one magic level too low, refused one gold
  short, and taught at the requirement. Also the "for which level" menu, for
  NPCs that have one: every number in it, and one that is not.

`python3 tests/tools/spelltests.py check` fails if a spell script's
`classicMagicLevel` differs from the list, if a listed spell has no script
or no value, if an NPC's magic level menu lists a spell at the wrong magic
level, or if the generated files are not what `generate` writes. After
changing a spell script or a spell-teacher NPC, run `generate` and commit the
result.

## File format

One command per line. `#` starts a comment line.

    test <name>           start a new test; the NPC and player are made again
    npc <Name>            load data/npc/<name>.xml (must have a behavior file)
    player key=value ...  set up the test player (see below)
    config <name> <value> change a config value for this test only:
                          needLearnSpells, noSpellRequirements,
                          changeCoinsOnUse or monstersSpawnWithLoot
                          (true/false), pzLocked (milliseconds) or rateLoot
    say <text>            the player says <text> to the NPC
    expect <text>         the next NPC reply must contain <text>
    silent                the NPC must not have said anything (else) to the last line
    cast <spell>          run the real requirement check of an instant spell
                          (by name or words) without casting it
    expectcast <text>     the last cast was allowed ("ok"), or was refused with
                          a cancel message that contains <text>
    lua <code>            run Lua code in the server's Lua state; it must return
                          true. The test player is in the global "player". A
                          second return value is printed when the check fails.
    luafile <path>        the same, for a Lua file
    otherplayer <name>    make another player
    party <leader> <member> ...
                          put players in a party with shared experience turned
                          on; players that do not exist yet are made
    monster <name> <type> [master=<name>]
                          make a monster, e.g. monster target demon. With a
                          master (a player or a monster) it is a summon.
    damage <attacker> <target> <points>
                          take health from the target. Armor and immunities are
                          skipped. The target must survive.
    wait <milliseconds>   wait, at most 5000
    expectactive <player> <yes|no>
                          the player counts as active for shared experience
    expectshared <player> <yes|no>
                          the player's party can share experience now
    loot <item id> <max count> <chance> [raid]
                          add loot to the test's own monster; "raid" adds it as
                          the extra loot of a raid. A chance of 100000 is 100%.
    corpse <item id>      the corpse of the test's own monster (default: 2881,
                          with 15 slots)
    kill <times> [monster type]
                          make that many monsters and drop their loot into
                          corpses: the test's own monster, or a type from
                          data/monster. The result is in the Lua global "drops":
                          drops[item id].amount (average per kill), .share (part
                          of the kills that had the item) and .maxStack.

Names in these last commands are case-sensitive. The test player is `Tester`,
unless `player name=` changed it. Quote a name with spaces:
`monster summon "fire elemental" master=Tester`.

`npc`, `player` and `config` lines before the first `test` apply to every
test in the file. Inside a test, `player` changes only the keys it names.

Player keys: `name` (default Tester), `vocation` (name such as paladin, or
id), `level`, `maglevel`, `gold` (coins in the hand and ammo slots, at most
1009999), `premium` (yes/no), `promoted` (yes/no, the storage value NPCs
read), `sex` (male/female), `knows` (a spell name the player has already
learned; repeat the key for more). Quote a value with spaces:
`knows="Ultimate Healing"`. Text after `say`, `expect`, `cast` and
`expectcast` may be in quotes too.

The test player has 100000 mana and 200 soul, so a `cast` test only meets
the requirements it sets up itself.

## How it works

The player and NPC are not placed on a map. They get fixed positions next to
each other, so the NPC's 3x3 talk range check passes; the player stands on a
plain tile of its own, so spell checks can read its zone. After each `say`,
the NPC's queued replies run at once instead of after their normal delays.
Replies that a test does not `expect` are dropped at the next `say`.

Because there is no map, walk steps are skipped, and NPC actions that need a
map (teleports, summons, items that do not fit and drop to the floor) are
untested and may not work. `cast` only runs the requirement check: what a
spell does when cast (damage, healing, conjured items) is not tested.
`damage` calls the server's damage function directly, so monster behavior,
targeting and deaths are not tested either.
