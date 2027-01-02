# Ship kit

Every ship is a Python script that builds the model, its paint, its rooms and the numbers the game needs.
Start by copying `sample/`, the smallest complete ship. `tern/` is the full-size example.

```
pip install -r art/ships/requirements.txt
python art/ships/build.py sample --quick --out /tmp/sample/sample     # a few seconds
python art/ships/render.py sample quarter rear room:cabin --folder /tmp/sample/sample --pose gear=1,door_entry=1
python art/ships/build.py tern                                       # writes client/assets/ships/tern, then checks it
python -m unittest discover -s art/ships/tests
```

One ship per folder, `art/ships/<name>/ship.py`, with `build()` returning a `Ship`. Only edit your own folder.
If the kit lacks something, add it in a small pull request of its own so all builders get it.

## Axes and origin
Build with +X starboard, +Y to the nose, +Z up, in metres. The exporter turns that into the game's -Z forward.
The origin is the centre of mass of the empty ship. `ground` is the height of the ground when the gear is down.

## What is in the kit
| Module | Use |
|---|---|
| `Hull` (`loft.py`) | A smooth hull from a table of sections. `skin` with real holes, `patch` for the door that fits a hole, `jamb` for its edges, `half_width` to fit things inside. `n` in the table sets the corners: 2 round, 6 boxy, 12 slab-sided |
| `prims.py` | Boxes, pipes, rails, stairs, ladders, windows, doors, lamps, seats, crates, wheels, legs, thruster blocks, rocket bells |
| `parts.py` | Fittings made for arm's length: wheels, legs with torque links and hoses, bay doors with frames and arms, thruster clusters, air probe, big hinges, engine bells, and lettering as real shapes. Prefer these to the plain ones in `prims.py` |
| `rooms.py` | Rooms, floors and partitions cut to the hull, with sliding doors and the boxes people bump into |
| `Atlas` (`paint.py`) | One painted picture per ship: panels, seams, rivets, bands, lettering, heat tiles, dirt, chips |
| `mats.py` | Shared surfaces. Use `pal("#colour", rough, metal)` for small plain parts: all of them cost one draw call together. `bone`, `grown`, `resin`, `copperskin` and `lightcool` suit grown ceramic interiors |
| `Ship` | Parts, motions, engines, seats, doors and export |

Makers that are not smooth (Ostrell, Harrow, Patchwork) can use few sections with high `n`, `prims.slab`, `prims.box`,
or `Mesh.add` with their own points. Nothing forces a ship to be a tube.

## What each build writes
`<name>_out_lod0.glb`, `_lod1`, `_lod2` (outside, less detail each time, same part names), `<name>_in.glb` (inside) and `<name>.json`.
Wrap small parts in `if fine():` so they vanish at distance. The JSON is in game axes:

- `motions`: which part turns or slides, about what, by how much, for which group. Angle or distance is `amount * (t - rest)`, where `t` is how far the group has gone between `start` and `end`.
- `solids`: boxes for walking. `door` and `when` say whether the box is there with the door shut or open. `shape`: convex lumps for the outside.
- `engines` (`main`, `lift`, `small`), `gear` feet, `rooms`, `doors`, `seats` with eye points, `terms`, `ladders`, `crates`, `lamps`, `screens`, `entries`, `marks`.

Motion groups: `gear`, `panels`, `lift` (covers over the lift engines), `dock`, `crane`, `arm`, `wingtips`, `flap_*`, `rudder_*`, `door_*`, `hatch_*`, `bay_*`, `drawer_*`, `lever_*`, `turret_*`, `stick`.

`flap_left` and `flap_right`: a positive value is trailing edge **up**, as the flight model sends it. With `axis="x"` that means a negative `turn`. The checker refuses the other way round.

`ship.turret(name, turn, gun, muzzle)` adds a gun the game aims: one part that swings round, one inside it that tilts. Model it folded away. If it also has motions in a group of the same name, the game plays those to bring it out. The Tern's `turret()` in `tern/outside.py` is an example. Use the name in `data/systems`, with `_` for spaces.

The painted picture is about 1 cm a dot, so edges and letters in it blur when a player stands beside the ship. Cut colour areas into the mesh instead: `Hull.colour_area("paint:#RRGGBB", ...)` for a hull, `parts.cut` for any other mesh. Lay lettering and thin lines on with `parts.on_skin` and `Hull.skin(..., out=.003)`. Keep the picture for panel shades and dirt. `tern/paint.py` and `markings()` in `tern/outside.py` show how. `art/ships/grain.py` paints the fine scuffs the game lays over all ships' paint at High and Ultra.

Heat tiles glow on a hot entry. `tile` and `tilegrey` surfaces do it by themselves; for tiles painted on the hull picture, `Region.tiles` marks them, or pass `heat=` (0 to 1) to `poly` or `rect`.

Whatever belongs to one room alone is split into `room_<room>` when you export, and holes between rooms are found and written to `openings` in the JSON, so the game can skip rooms out of sight. Walls between rooms stay in `rooms`, which is always drawn. You need do nothing, but close the cracks: if one room shows through a gap in another, `client/ships/tests/run.gd` says from where.

Loose pieces under 0.3 m inside the rooms are split into one `small_<room>` part per room when you export, so low graphics settings can leave them out at a distance. You need do nothing. Anything a person must see to find a switch or a way out should be larger than that, or a part of its own.

## Rules the checker enforces
Right length within 2%, nose forward, rockets only, main engines fire aft, lift engines balance round the origin,
feet level and either side of the origin, doors at least 0.8 x 1.95 m, ceilings at least 2.05 m, triangle and draw budgets,
and a person can walk from the ground to every room, seat and switch.
The pilot must see at least 11 degrees below the horizon straight ahead. If the design can't give that, add `ship.mark("cam_belly", pos)` for a belly camera.

It cannot judge looks. Compare your own pictures with the concept art, and with the maker's outline cue in `docs/STYLE_GUIDE.md`.
All designs must be original.

## Belly ramps
A person cannot walk under a hull with 1.2 m of clearance, so a belly ramp only works on ships that stand at least 2.1 m off the ground.
Lower ships need a side or tail ramp.

## Tern notes
- **Cargo way in.** The plan said a belly ramp. The hull stands 1.4 m off the ground, so nobody could walk under it. The hold instead has a port side door: it folds down level over the wing root and unfolds two ramp leaves to the ground at 30 degrees.
- **Hold.** The crate bays are sunk 0.2 m so that two 1.15 m crates stack under the ceiling: 24 crates and a clear aisle.
- **Lift.** Four clusters of three bells sit in the wing roots behind covers (group `lift`), 7 m ahead of and behind the centre of mass.
- **Sticks** (`stick_pitch`, `stick_roll`) are centred at 0.5.
- **Fits.** `tern_cargo`, `tern_medical` and `tern_escort` are the same ship with parts bolted on. `tern/fits.py` holds those parts and the holes they need; the rest asks it through `fits.NOW`. Change the Tern and you must build all four. Their numbers are in `data/ships`, their prices in `data/market/fits.ron`, their systems in `FITS` in `crates/tl-systems/layouts/build.py`.

## Wren and Gannet notes
- `wren/dray.py` holds the Dray & Sons parts both share: cab, wings, paint, furniture, cockpit.
- **Wren.** The cockpit floor is one step up, so the pilot sees over the nose. The boarding stair slides out from under the floor, then tips down.
- **Gannet.** Built from decks and walls in `gannet/build.py`, not `rooms.py`. The belly stands 4 m off the ground, so the way in is a belly ramp. The bed lift serves decks 1 to 4.
- `tests/test_dray.py` compares both finished ships with `data/ships`. Run it after changing either side.
