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

Each moon has one storm, in `storms` of `system.ron`. `kind` is `Dust` (the default, with lightning), `Ice` or `Metal`. A storm goes round its moon at one latitude, so keep that away from towns and outposts: `crates/tl-world/tests/storms.rs` checks it for the ice and the metal storm.

Oru's sandiest parts are dune seas (`Cover::dune`), rows of dunes up to 19 m high about 200 m apart, with no rock, stones or scrub. Out in the open each moon also has patches of broken country: sandstone benches, buttes and dry washes on Oru, tilted slabs, ridges and cracks on Sill, scarps, slumped crater walls and ejecta on Hale. None of it comes within 2 km of a site, cave or Vantry, nor into Vantry's canyon, and it is all there from 3.5 km. A new site in `sites.ron` clears its own surroundings, so look at the place again after adding one, and write `places.json` anew.

## The Grindstone (off by default)

`belt.ron` is the asteroid belt round Ondra, for a later step. `World::tamber()` knows nothing about it. To use it, ask for it:

```rust
let belt = tl_world::belt::Belt::grindstone(&world);          // positions are in the system frame
let rocks = belt.rocks_near(pos, 3_000.0, 0.0);               // reach, smallest radius
let rock = belt.rock(rocks[0].id).unwrap();                   // ids stay the same for good
let (gap, normal) = rock.distance(rock_frame_pos);            // also surface, ray, piece, solid_near
let hit = belt.ray(from, direction, 5_000.0, seconds);        // first rock in the way
let zone = belt.zone(pos);                                    // depth, richness, danger: 0 to 1
let (station, clear) = belt.station();                        // where Grindstone Station goes
```

- **Rocks turn but never travel**, and only those under 150 m in radius turn. Larger ones hold still so that ships can land. `rock.pose(seconds)` gives the rock's frame.
- **Each size has its own grid of cubes**, with one rock or none in each. Rocks never touch.
- **Ore, danger and crowding rise towards the middle** of the ring, and most of all in the stretch round the station. `law_area()` gives `"grindstone"` in the middle and nothing in the outer belt.
- **Changing `belt.ron` moves rocks**, so saved rock ids stop matching. A test fails when that happens.
- Searches cost more with the cube of the reach. Ask for a larger smallest radius when looking far.
## Caves

`caves.ron` holds the prison mine and four caves: Threadneedle (sandstone, Oru), The Long Crack (ice, Sill), Stillwater (flooded, Oru) and Cinder Way (lava tube, Hale). Each has two mouths. Cinder Way takes a rover from one to the other. The Hale Mine has no mouth: it is shut off, holds air, and nobody walks in or out. What stands in it is the place `hale_prison` (`art/places/sites/hale_prison.py`), which has the same axes and reads its nodes from here, so build that place again after changing them. `crates/tl-sim/tests/mine.rs` walks all of it. `World::current()` opens them, on the server and the client. Any other `World` behaves as if the file were not there until someone asks.

```rust
let world = World::tamber();
let caves = world.open_caves();                   // opt in, once, before asking for ground; takes a second or two
for cave in caves.near(body::HALE, pos, 100.0) {
    let p = cave.local(pos);                      // everything on a cave is in its own level frame
    cave.field(p);                                // below 0 in the open, above 0 in rock, about metres to the wall
    let floor = cave.floor(p);                    // point and normal straight below, if `p` is in the open
    cave.air(p);                                  // darkness, share of the wind, under water
    for id in cave.chunks_near(p, 20.0, 0) { caves.chunk(id); } // collide with the first `solid` entries
}
caves.inside(&world, body::HALE, pos);            // which cave, if any
```

`mouths`, `lampstones`, `line` (safety line anchors, some with green markers) and `water` are plain fields.

Once open, `World::piece` cuts a hole at each mouth and fills round it to share every point of the cave's edge, `World::surface` gives `None` over the hole, and `World::sample` has no wind inside. `World::height` is still the uncut land. Someone in a cave has ground above them, so ask `caves.inside` before putting feet on `World::surface`.

A mouth has to open in a slope, make one clean hole, and fit inside one finest ground piece. If land or cave data changes so that it does not, `open_caves` panics with the reason, and `tests/cave.rs` fails.

## Sites

`sites.ron` places 42 outposts on the moons, 16 stations in space and 20 small wrecks (ids 66 to 85, with their logs and cargo in `wrecks.ron`), one per scene in `client/assets/places`. They are on in every world the server program opens, because `outposts` is in `Preview::OPEN`. A test has them only if it asks: `World::tamber()` never reads the file.

- `World::with_sites()` (server, bots) and `$World/Ground.open_sites()` (client) switch them on. Each site is then a frame like Vantry: `world.site("ostrell_high_watch")` gives its id for `FrameId::Body`, `body_pose`, `change_frame` and `place_of`.
- The frame's origin is the scene's origin, +Y up. At heading 0, -Z faces north; 90 turns it to face east.
- Ground inside `level` is flat, 0.2 m below the origin, and eases out into the land over 60 m. Loose stones and scrub are cleared. The origin's height follows from the land, so a site has no elevation of its own.
- `cuts` are pits with upright walls. Leave 4 m of solid floor round each, because the wall stands up to that far outside the rectangle.
- Stations inside the belt keep rocks 3 km away.
- Corrin Yards is meant for Hale 36.7, 16.7 and is not built. Sill Camp stands at Sill 23.5, 13.9.
- Leave out groups named `standin_*` when loading a scene here.

When a scene's floor plan grows, widen its `level` to match. `tests/sites.rs` checks that ground stays under every floor and out of every pit.
