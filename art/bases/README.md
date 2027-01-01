# Base models

`python -m art.bases.build` writes `client/assets/bases/bases.glb` and `bases.json`. It uses the places kit, so install `art/places/requirements.txt` first.

- `shell.py`: round drums one cell wide and vaults two cells wide, built one side of one cell at a time. A doorway always sits in the middle of a cell's outside edge and reaches right to it, so any two sealed modules that touch make a finished passage.
- `rooms.py`: what stands in the rooms, such as the galley, lockers, racks, bench and machines. Small loose things go in a part of their own, see below.
- `machines.py`: parts shared by the machines outside: cabinets, tanks with their cradles, straps, fans and labels.
- `build.py`: everything else, and `MODULES`, which lists the pieces of each module by level, its doorways and its legs. Sizes and levels are read from `data/bases/modules.ron`.

A piece called `<name>_near` is fine detail drawn only from close by, and `<name>_far` is a plain stand-in for the distance. `client/bases/base_model.gd` adds both to `<name>` by itself. `far` and `near` in `bases.json` say from where to where each is drawn.

Bases borrow pieces from the kits of places (crops, the bunk, the stove). Rebuild the bases after changing those, or `art/places/test_bases.py` fails.

One cell is 5 m. y=0 is the floor. The front of a module faces -Z. Legs, stairs and ramps are single pieces that `client/bases/base_model.gd` repeats or stretches down to the real ground.

| To do this | Run |
|---|---|
| Rebuild the models | `python -m art.bases.build` |
| Update names, costs and effects on the screens | `cargo run -p tl-bases --example catalogue` |
| Test the models | `python -m unittest art.places.test_bases` |
| Test the base in the game | `godot --headless --path client -s res://bases/tests/run.gd` |
| Pictures of a base | `xvfb-run -a godot --path client -s res://bases/tools/capture.gd -- out=/tmp/shots` |
| Pictures of the screens | `xvfb-run -a godot --path client --rendering-driver opengl3 --resolution 1440x810 -s res://bases/tests/run.gd -- picture=/tmp/shots` |

