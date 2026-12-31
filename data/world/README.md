# World data

`system.ron` is the Tamber system. It is built into the program, and its types are in `crates/tl-world/src/data.rs`.

## Choices worth knowing

- **Bodies do not travel.** They stay put in the system frame and only turn. Trips always take the same time, and a ship left drifting in open space keeps its speed exactly.
- **Pull ends.** Gravity is inverse square near a body, then fades to nothing (100 to 300 km up at Oru). Orbits work inside the full-strength part.
- **Ondra never sets over the northern half of a moon.** Each moon's north pole points at Ondra, so Ondra hangs due north at a height equal to your latitude, while the sun crosses from east to west. North is always "towards Ondra".
- **Oru's day is 2 h 30 min.** A new server opens mid-morning at Vantry.
- **Corrin Ring is two frames.** Body 5 is the hub and docking arms, which do not turn. Body 6 is the rim, which turns twice a minute and gives 9.8 m/s² at 224 m.
- **Vantry is its own frame** (body 7), level at the main pad: +Y up, +Z north, -X out over the canyon.

## Asking questions

```rust
let world = tl_world::World::tamber();
let env = world.sample(&pose, tick);              // gravity, air, wind, in the pose's own frame
let h = world.height(body::ORU, direction);       // metres above the 200 km datum
let (pose, vel) = world.change_frame(&pose, &vel, FrameId::Body(body::ORU), tick).unwrap();
```

Air is thickest on Oru, thin on Hale. All three moons have ground: Oru has canyons, dunes and salt flats; Sill has crevasses, a frozen sea and geyser cones; Hale has craters, stepped mine pits and spoil heaps. `weather()` gives dust and storm strength for drawing, scanners and the map.
