# Places kit

Python scripts here write the models and layouts of every station, city and outpost. The scripts are the source; the files in `client/assets/places` are built from them and committed.

```
pip install -r art/places/requirements.txt
python -m art.places.build            # everything except textures, a few seconds
python -m art.places.build textures   # textures, about ten seconds
python -m art.places.check vantry     # walks the place and lists problems
```

## How it fits together

| File | What it does |
|---|---|
| `kit/mesh.py` | `Mesh`: boxes with soft edges, cylinders, lathes, pipes, cloth, extrusions, lettering, plus `collide()` for solid boxes |
| `kit/materials.py` | Every material by name. Use one of these; add to the list if you need another |
| `kit/textures.py` | Seamless textures made from noise, so nothing needs a licence |
| `kit/drift.py` | Sand, snow and dust blown against the edges of yards, in the colour of the land there (`kit/land.json`, written by `cargo run -p tl-world --example site_ground`) |
| `kit/overlays.py` | Wear over walls and floors, and the grass of lawns: pictures that the game lays on by itself |
| `kit/place.py` | `Kit` (named pieces) and `Place` (pieces put somewhere, doors, lights, spawns, volumes) |
| `kits/*.py` | Piece sets. `station.py` is the shared station kit. **Start here for a new builder** |
| `sites/*.py` | Places. Each has `build()` returning a `Place` |

Outputs: `<kit>.glb` holds pieces; `<place>.glb` holds one-off models; `<place>.json` is what the client draws; `<place>.ron` is what the server reads (solid boxes, doors, spawns, gravity, and `opaque`: the parts of walls that hide people, found by `kit/opaque.py`).

Axes are the game's own: metres, +Y up, -Z forward. No Blender axis swap is needed, because we write `.glb` directly.

## Start a new station builder

1. Make `kits/<builder>.py` with `KIT = Kit("<builder>")`. Reuse `wall()`, `module()`, `truss()`, `stairs()` and `crate()` from `kits/station.py` with your own materials, then add the shapes that give the builder its outline (style guide section 3).
2. Make `sites/<builder>_<name>.py`: `Place("<name>", [STATION_KIT, YOUR_KIT])`, then `put(piece, at, yaw, tint)`.
3. Pivots: walls stand on y=0 with the visible face at z=0 looking to +Z; floors have their surface at y=0; long outside modules run along Z, centred; props face +Z. The grid is 4 m and wall height 4 m.
4. Doors and lifts: `place.moving(name, "door", mesh, at, travel, seconds)`. Names follow `ARCHITECTURE.md` (`door_`, `lift_`, `seat_`, `ladder_`, `term_`, `bay_`).
   A lift also needs its buttons (`kit/lifts.py`): `lifts.stops` names its two floors, `lifts.panel` puts a panel in the car and `lifts.call` a button at each landing. Call them after `place.moving`. Landing gates are called `door_lift_*`, or they open on an empty shaft; `lifts.gate` makes one, and `lifts.screen` the wire mesh above it. `test_lifts.py` checks each lift and `crates/tl-server/tests/lift_buttons.rs` rides it both ways.
5. Lights: at most 8 with shadows in a view. Give small props a `far` distance so they stop drawing.
6. See it: `godot --path client -s res://places/tools/capture.gd -- place=<name> out=/tmp/shots`. The pieces are all laid out in the place called `kit_yard`.

In Godot: add a `Place` node, set `place = "<name>"`. `set_point("door_main", 1.0)` opens a door. `show_group("name", false)` hides a group.

## Gravity on Corrin Ring

The rim turns twice a minute and gives real weight. The hub mast does not turn, so ships can dock. The home hangar sits on the hub mast and has normal weight from powered floor plates, which stop at the door line. Plates need a lot of power, which is why the rest of the station spins instead. Cut the power and the weight goes, as aboard a disabled ship.

The arrivals hall and the Long Table (`sites/corrin_hall.py`, filled by `corrin_hall_fill.py`) are on the wheel, so the floor curves up at both ends and everybody stands towards the axle. A lift in each hangar's back wall goes there: stand in the car, press Use, and the same car opens in the hall. The station has no loading screen; both places are always there. The hall's file has its floor at the origin and `round`, how far the axle is above it. Its shops and boards are the `term_` points, and `freight_floor` is where crates are handed over.

Air: a curtain of moving air at each hangar's door line holds the pressure in while the door is open, so the `interior` volume ends exactly there. Hub hangars are numbered 1 to 4 (`hangar_origin_1`..`_4` in `corrin_hub.ron`), one per player home.
