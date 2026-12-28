# Loot value

Calculates the average shop value of the loot from each monster, and ranks
hunting areas by it. It reads the monster, item, NPC and spawn files in
`gameserver/data`. It needs Python 3 and no extra packages.

`gameserver/data/world/spawns.xml` must exist. If it does not, extract
`gameserver/data/world.7z` into `gameserver/data` first.

```sh
./loot_value.py                                  # all monsters
./loot_value.py --monster "dragon lord"          # each drop of one monster
./loot_value.py --areas --only minotaur          # hunting areas with minotaurs
./loot_value.py --rate 1                         # for rateLoot = 1 (default is 2)
./loot_value.py --max-hp 700 --sort per_khp      # best gold per health point
./loot_value.py --top 0 --csv monsters.csv       # write the whole table to a file
```

## Leaving out shops

`--exclude` takes a comma-separated list:

| Group | Shops |
|---|---|
| `blue` | Blue Djinns: Nah'bob and Haroun |
| `green` | Green Djinns: Alesar and Yaman |
| `djinns` | both of the above |
| `eremo` | Eremo, who needs premium and a promotion |
| `prisoner` | the prisoner in Mintwallin |
| `explorer` | Explorer Society |
| `weird` | all of the above |
| `rook` | Rookgaard. Always left out, unless you use `--exclude none` |

A player can only join one djinn side, so use `--exclude green` or
`--exclude blue` for realistic numbers. `--exclude-npc "h.l.,sam"` leaves out
shops by name.

## Columns

| Column | Meaning |
|---|---|
| `total` | average gold per kill, sold to the best-paying shop |
| `steady` | the same, only counting drops with a chance of 1% or more |
| `gold` | the part of `total` that is gold coins |
| `per_khp` | gold per 1000 health |
| `oz` | average weight of the sellable loot |
| `clear` | value of killing everything in the area once |
| `hourly` | upper limit per hour, set by the respawn time |

## Limits

The numbers are calculated, not measured in game. Items that no shop buys count
as 0. Stacks above 100 are assumed to fit in the corpse. Prices between players,
armor, danger and travel are not included.
