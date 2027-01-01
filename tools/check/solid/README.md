# Seen and solid

Compares what the game draws (`.glb` models and the kit pieces a place puts out) with what stops people and ships (the boxes in `<place>.json` and `<ship>.json`), for every place and ship in `client/assets`. Needs Python and numpy.

    python3 tools/check/solid/solid.py                 # everything, about 80 minutes, less in parts
    python3 tools/check/solid/solid.py tern vantry     # two of them
    python3 tools/check/solid/solid.py tern --json finds.json --top 20
    python3 -m unittest discover tools/check/solid     # its own tests

It walks a person over the solid floors from every spawn and door, with the doors open, lifts down and a ship's legs out, and then reports:

- `ghost`: something drawn that the middle of someone's body goes through, 0.45 to 1.75 m above their feet.
- `hole`: drawn floor, level with where someone stands beside it, with nothing solid there.
- `unseen`: an upright solid face people run into with nothing drawn within about 0.3 m.
- `air`: a floor people stand on with nothing drawn. Undrawn slabs over 300 m² are taken for the land and only listed as `land` in the `--json` file.
- `door`: a door that is drawn but has no solid box.
- For ships, `outside`: `pokes_m` is how far the drawn hull sticks out of the balls the server stops at walls (`crates/tl-sim/src/hull.rs`), and `bare_share` how much of the hull has no box for people within 0.35 m.

Plants, cloth, cables, lamps and the like may be walked through. They are marked `soft` and not counted. `cabin()` in `tl-sim` decides which ships are in the game; the rest are checked before they get there.

`baseline.json` holds the square metres of each kind known today. The tool fails when there is more. After a fix, or a change that was looked at and is fine, run it with `--accept` for that place or ship.

Sand, snow and dust (`blown_...`) that lie under the open ground (`under` in `data/world/sites.ron`, or 0.2 m) count as buried in it.

It does not see the land, moving residents, lifts on their way, what is above a climb of 0.42 m, or doors half open.
