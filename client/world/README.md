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

## How it works

`TamberWorld` (`crates/tl-world/src/gd.rs`) works out where everything is and builds ground on worker threads. `ground.gdshader` paints it, `atmosphere.gdshader` lays haze over everything solid, and `sky.gdshader` ray-traces far bodies. `atmosphere_math.gd` repeats the haze sums for the sun's colour, so change both together. Colours were tuned with AgX at exposure 0.6.

## Captures without the rest of the game

`lab/world_lab.tscn` saves a set of stills:

```sh
xvfb-run -a -s "-screen 0 1280x720x24" $GODOT --path client res://world/lab/world_lab.tscn -- /tmp/shots canyon orbit
```

Needs Vulkan. In the cloud container, `apt install mesa-vulkan-drivers` first, or Godot quietly uses OpenGL and the haze is wrong.
