# World scene

`world.tscn` draws the Tamber system round one camera: ground, sky, star, Ondra and her rings, moons, haze, and day and night.

## Using it

Every frame, move the scene's root to the camera (never turn it), then:

```gdscript
$World.set_view(frame_id, x, y, z, seconds)
```

`frame_id` is a body id from `data/world/system.ron`, or -1 for the system frame. `x, y, z` is the camera's true place in that frame, passed as plain numbers because `Vector3` is too coarse. `seconds` is server time. Godot's axes are that frame's axes.

- Set the camera's `far` to 1,000,000 and `near` to 0.1. At 6,000,000 Godot's shadow culling fails.
- The scene owns the `WorldEnvironment` and the sun. Do not add another of either.
- `$World.surroundings` holds altitude, air density, wind, dust and sun direction for sound, effects and the HUD.
- `$World/Ground.place_of(id, frame, x, y, z, seconds)` gives a `Transform3D` from the camera to any body or station.
- See-through things (plumes, glass) are drawn after the haze and are not hazed.

## Graphics settings

`$World.set_quality(sky, detail)` takes 0 (Low) to 3 (Ultra); 2 is the look everything was tuned at. The scene follows `client/ui/settings/quality.gd` by itself when that file exists. `sky` sets haze steps, cloud detail on far bodies and the sharpness of sky light. `detail` sets how far fine ground reaches and how far stones are drawn. Haze thickness and ground within 200 m never change, so nobody sees further or loses cover on Low.

## How it works

`TamberWorld` (`crates/tl-world/src/gd.rs`) works out where everything is and builds ground on worker threads. `ground.gdshader` paints it, `atmosphere.gdshader` lays haze over everything solid, and `sky.gdshader` ray-traces far bodies. `atmosphere_math.gd` repeats the haze sums for the sun's colour, so change both together. `make_ground.py` makes the four close-up pictures of sand, snow, dust and rock, and `make_noise.py` the broad noise; run them again after changing them. Colours were tuned with AgX at exposure 0.6.

## Captures without the rest of the game

`lab/world_lab.tscn` saves a set of stills:

```sh
xvfb-run -a -s "-screen 0 1280x720x24" $GODOT --path client res://world/lab/world_lab.tscn -- /tmp/shots canyon orbit
```

Needs Vulkan. In the cloud container, `apt install mesa-vulkan-drivers` first, or Godot quietly uses OpenGL and the haze is wrong.

## The asteroid belt

`belt.tscn` draws the Grindstone. `client/boot/boot.gd` puts it next to the world and calls both with the same numbers:

```gdscript
$Belt.position = $World.position
$Belt.set_view(frame_id, x, y, z, seconds)
```

- The rocks are solid on both sides: `crates/tl-sim` asks the same `World::belt()`, which `World::current()` opens.
- It uses the light and sky of `world.tscn`, and starts its worker threads only when the camera nears the belt.
- `$Belt.surroundings` holds `richness`, `danger` and `area`. `$Belt/Rocks.station()` is where Grindstone Station goes.
- `TamberBelt` (`crates/tl-world/src/gd_belt.rs`) draws tiny rocks as points, larger ones as copies of 12 shared forms, and big rocks close by in pieces, like ground. `belt_band.gdshader` is the glow of the whole ring from afar, and fades out in air.
- Captures: `lab/belt_lab.tscn`, used like `lab/world_lab.tscn`.

## Caves

`cave.tscn` draws the caves in `data/world/caves.ron`. `client/boot/boot.gd` puts it beside the world scene, moves its root to the camera too, and calls:

```gdscript
$Caves.open($World)                                # once, before the first set_view; cuts the holes in the ground
$World.set_view(frame_id, x, y, z, seconds)
$Caves.set_view(frame_id, x, y, z, seconds)        # after the world's
```

- `World::current()` opens the caves on server and client, so people and ships in `crates/tl-sim` meet the walls that are drawn. A world made any other way must call `World::open_caves` itself.
- `$Caves.surroundings` has `near`, `unfinished`, and when inside a cave `cave`, `darkness`, `wind` and `under_water`.
- Walls take daylight only near a mouth. `$Caves.light_way(camera.global_basis, on_foot)` shines a suit lamp that comes on by itself in the dark.
- `TamberCaves` (`crates/tl-world/src/gd_cave.rs`) builds chunks at three levels of detail on two threads. `cave.gdshader` paints all four kinds and darkens what is seen through water; `cave_water.gdshader` mirrors what is on screen.

`lab/cave_lab.tscn` saves stills the same way as `world_lab.tscn`, with a suit lamp.
