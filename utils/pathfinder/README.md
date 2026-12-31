# Pathfinder

Finds a fast walking route to a place, with a small detour if that saves stairs (`FLOOR_CHANGE`), and draws it on minimaps. It reads
the map, item and script files in `gameserver/data`. It needs Python 3.11 or
newer, with NumPy and SciPy, and Pillow for the images.

`gameserver/data/world` must exist. If it does not, extract
`gameserver/data/world.7z` into `gameserver/data` first.

```sh
./pathfinder.py 33308,32284,7                      # from the closest town
./pathfinder.py 33308,32284,7 --from Darashia      # from a town, or from x,y,z
./pathfinder.py 33308,32284,7 --image route.png    # also draw the route
./pathfinder.py 33308,32284,7 --level 60           # default is level 30
./pathfinder.py 33308,32284,7 --last-resort        # also use levers, scripted tiles and NPC travel
./pathfinder.py --towns                            # list the towns
```

Coordinates from `loot_value.py --areas` can be used as the destination. If the
exact tile cannot be reached, the route ends at the closest tile that can.

The first run reads the whole map and saves a copy in `cache/`. Later runs use
the copy, until the map, the items or the scripts change.

## What it knows

- stairs, ramps, holes, ladders, sewer grates and teleports
- places that need a rope, shovel, pick or machete
- doors. Locked doors, quest doors and level doors above your level are only
  used if there is no other way, and are listed under "Obstacles"
- walking time, from your level and the ground. Diagonal steps take three times
  as long, as in the server

## Limits

- Boats, carpets and other travel with NPCs, levers, wells, and most scripted
  tiles are only used with `--last-resort`, and only if there is no other way.
  Their conditions are not checked: a lever may need several players, an item or
  a finished mission. Without the option, a place behind them gives "No route
  found" or a detour.
- House tiles count as blocked.
- The time does not include fighting or monsters in the way.
- The route is one way. The way back can be different.
- It does not know which quests you have done or which keys you have.
