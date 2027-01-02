# Ships on screen

Shows any ship in `res://assets/ships/<name>/`, driven only by its files. No ship or part is named in the code.

```gdscript
var ship := ShipModel.create("tern")      # null, with an error listing the ships there are, if it is missing
add_child(ship)                           # origin is the centre of mass, nose towards -Z
ship.apply_visible(v)                     # each server update: Dictionary or object with the fields of ShipVisible
ship.set_door("door_entry", true)
ship.set_aboard(true)                     # when the camera goes in, false when it leaves
```

A new ship has everything shut and stowed, room lamps on and outside lamps off.

| For | Use |
|---|---|
| Moving parts | `set_group(group, value)` jumps, `move_group(group, target, seconds)` glides, `group_value`, `has_group`. Groups a ship lacks are ignored |
| Server updates | `apply_visible(v, seconds = 0.1)`. `seconds` is how long to glide: a little more than the gap between updates, so pass more for distant ships. The first call jumps, and so does `seconds = 0` |
| Lift covers | Open by themselves while `lift` is above 0 or `lift_armed` is true, and shut 2 s after |
| Flames, dust, sound | `engine_points("main" / "lift" / "small")`: `EnginePoint` markers, -Z along the flame, with `radius` and `thrust`. `engine_level(kind)` and the signal `engine_level_changed(kind, level)`. The server sends nothing for `small`: call `set_engine_level` |
| Lamps | `set_lights(group, on)`, `light_groups()`. `nav` blinks. `alarm` starts off; a part named `lamps_<group>` shows only while its group is on. `set_lamp_shadows(inside, outside)` caps shadows (0 and 1) |
| Screens | `set_screen_texture(name, texture)`, `screen_material(name)`, `screen_names()`. Null goes back to blank |
| Numbers | `ship.data` or `ShipData.load_ship(name)`: `seat("pilot")`, `eye("pilot")`, `room_at(point)`, `door`, `lamps`, `engines_of`, `motions_of`, and `raw` for the rest. Lists of 2, 3 or 4 numbers are already Vector2, Vector3, Quaternion |

## Rules to know
- **People aboard:** call `ShipModel.light_inside(person, true)` when they board and `false` when they leave. Room lamps light only their own layer (`INSIDE_LAYER`), or they would shine through the hull. Without this, people look dark indoors.
- **Lamps:** aboard, only rooms in sight of the camera are lit: its own, and those through doors that are not shut, stairs and openings (`ship_rooms.gd`). Their lamps are turned up to make up for light that used to come through the walls. A test fails a ship where more than 8 lamps reach the usual spot.
- **Wick:** `dimmed` (0 to 1) in `apply_visible` puts lamps out in order from tail to nose, inside and out. `set_wick(level)` lights the rod in ships that have a part called `wick_rod`; its -Z faces out of the window.
- **Turrets:** `aim_turret("turret 1", way)` with a direction in ship coordinates, for each update from the server; the gun comes out of the hull, turns and follows. `aim_turret("turret 1", null)` folds it away, for an empty seat or a hot entry. `turret_muzzle("turret 1")` is where shots and flashes start, -Z the way they go. Names are those in `data/systems`. Two guns on one turret answer to two names and point the same way.
- **Crates:** `CargoCrate.create(good)` is a crate at the server's size, standing on its origin with its front towards -Z. `set_strapped(true)` shows its straps, `hand("left")` and `hand("right")` say where it is held, and `set_label(text)` changes the words. A good with its own folder in `assets/cargo` (models and a JSON like `crate.json`) uses that instead. Call `ShipModel.light_inside(crate, true)` while it is aboard. When goods change size, change `EDGES`; a test compares it with `data/goods`.
- **Belly camera:** `set_aboard(true)` moves that ship's outside to `OWN_HULL_LAYER`. A camera that should leave out the ship it is on needs `cull_mask` without `OWN_HULL_LAYER` and `INSIDE_LAYER`; other ships still show. A light with a mask of its own must include `OWN_HULL_LAYER`, or it will not reach the hull while you are aboard.
- **Values:** groups run 0 (shut) to 1 (open). `flap_*`, `rudder_*` and `stick*` run -1 to 1 when their motion has start 0 and rest 0. `apply_visible` turns flap radians into that by dividing by the flap's own travel. It drives only `flap_left` and `flap_right`; use `set_group` for `flap_body`, rudders, sticks and levers.
- **Several motions on one part** add up in file order: slides along the ship's axes, turns about the part's own pivot.
- **Distance:** detail changes at 120 m and 600 m for a 40 m ship, in proportion for others. Rooms show within 60 m plus half the ship's length, and window glass turns solid by 60 m.
- **Somebody's paint:** `wear_paint({rgb, wear, number})` recolours what is in the maker's three colours (`ShipPaint.MAKERS`) and leaves everything else. `{}` takes it off. Numbers go where `client/assets/ships/numbers.json` says; after changing a hull run `python3 art/ships/number_places.py SHIP`. The colours themselves are in `data/market/paints.ron`. See it with `preview.tscn -- ship=tern paint=9e462e,,5c6874 number=42 wear=50`.
- **Glow:** nozzles (`throat`) follow the nearest engine. Lamp faces (`light*`) follow the nearest lamp within 1.5 m, or stay lit. `tile` and `tilegrey` surfaces glow above 700 K; tiles painted into the hull picture do too, where the painter gave them `heat`.
- **Rooms out of sight:** aboard, only the rooms the camera can see are drawn, worked out just before each picture by looking through doorways, door windows, stair holes and the edges of the view (`ShipRooms.drawn_from`). Hidden rooms still cast shadows. From outside, everything is drawn. If your camera is not the viewport's own and looks at the rooms, set `draw_every_room = true` while it does. Ships built before the kit cut rooms apart have no `room_<name>` parts and are always drawn whole; rebuild them to gain this. `tests/run.gd` proves nothing visible goes missing and prints the most triangles drawn in one view; `run.gd -- tern` checks one ship.
- **Graphics settings:** `ShipModel` follows `Quality` by itself, or call `set_quality(shadows, lighting, detail)`, each 0 to 3. Two is today's look. Below it, small fittings (parts named `small_<room>`, split off by the kit) appear only from close by, and the full outside model gives way sooner. The nearest cabin lamp casts shadows at two, which also adds a reflection probe in each room, and the nearest three at three, which turns their lamps into long panels (`AreaLight3D`) with soft shadows. One probe round all the rooms is there at every level, or the sky's light would shine through the walls. The hull's outline, lamps and open doors show from the same distance at every level.
- Part names must not end in `_col`, `_wheel`, `_rigid` or the like: Godot's importer changes such parts into something else.

## Look and test
```sh
godot --headless --path client --import       # once, and after adding files
godot --path client res://ships/preview.tscn -- ship=tern
xvfb-run -a timeout -k 2 90 godot --path client res://ships/preview.tscn -- ship=tern pose=gear:1 "cam=30,8,-40>0,0,0@40" shot=/tmp/x.png
godot --headless --path client -s res://ships/tests/run.gd
```
More options are at the top of `preview.gd`. Keep the `timeout`: with the software renderer Godot sometimes hangs while quitting, after the picture is saved.

The tests run over every ship present and exit with 1 on any failure. `tests/rig/ship.py` builds a test ship with parts the sample lacks; build it into a throwaway project, not the repository.
