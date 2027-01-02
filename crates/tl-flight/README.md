# tl-flight

How ships fly in space and in air. `step(state, input, env, spec, dt)` moves one ship; there is no clock, network or global state. The server decides with it and the client predicts with it.

## Using it each tick

1. Ask the world for `Env` at the ship. Within a few kilometres of anything solid, set `env.ground`: the height of the ship's origin above it and the surface normal.
2. Copy ship systems into `state.condition`, if there are any.
3. Call `step`. Legs and hull against the ground plane are handled here. Walls and other ships are not.
   For a ship that flies itself, also fill `env.around`: see *Keeping clear* below.
4. When the ship crosses into or out of a body's frame, call `enter_frame` or `leave_frame`. Both clear the pad and any burn, because those belong to the old frame.

- **Pad:** set `state.landing` when the tower gives one. Fill `clearance` once per pad with `auto::clearance` and the world's `height()`, so the autopilot stays above cliffs until it is over the pad. Farther out it looks at the land ahead in `env.around.land`, and slows down for what it cannot climb over in time. Without that it only reads the ground below and its slope, which clears hills but not a sudden cliff. When the ship is over a built deck, `env.ground` must be the deck, not the land under it. `auto::guide_line` and `auto::descent` give the HUD its line and its "too steep / too shallow".
- **Long burn:** in `FrameId::System`, call `burn::duration`, look up where the target will be then, then `Burn::plot`, and put the result in `state.burn`. The pilot picks travel mode and pushes the throttle. The ship turns itself onto the route when the stick is centred. The drive will not light in air, and a ship that drifts 30 km before lighting loses its plot, so give each moon's obstacle that much margin.
- **Dead engines:** `auto::smoothest` finds a place to put down. It looks up about 40,000 heights for a 4 km reach, so call it once, not every tick. Salt flats are safe; about half the glides that ended on dunes or broken ground in tests lost their legs or worse.
- **Bots:** `auto::land` returns plain stick positions, or set `assists.autoland`.

## What the controls do

| Situation | Behaviour with the easy settings on |
|---|---|
| Space, work mode | Throttle pushes, thrusters turn and slide. Sideways drift is damped; forward speed stays |
| Lift engines on, slow | Centred stick levels and holds still. Up/down asks for a climb speed. The landing assist slows the drop near the ground |
| Air mode with speed | Stick pulls and banks. Centred, it holds the path. Pulling back on `translate.z` opens the air brakes |
| Lift engines on, fast | The wings carry what they can and the engines fill in the rest |

Changing mode takes `limits.mode_time`: 2.5 to 4 s in small and medium ships, 8 s in large ones. Travel mode also waits for the heat panels (`limits.panel_time`: 5 s, or 10 s in large ships), and air mode until they are shut. In air they stay shut and travel mode is refused.

Easy settings also protect the ship: `limit_g` eases the throttle when air at speed has heated the hull near its limit, because the main engine alone can melt it on the way up.

With `hold_velocity`, `limit_g` and `prevent_stall` all off, the pilot can stall, over-pull and drift freely.

## How it should feel

A ship answers within half a second and still has weight. For a Tern with full tanks and half a hold: nine tenths of full turn rate in 0.4 s, a 65 degree turn, stopped, in about 2 s, 100 m/s in under 5 s, and a stop from there in under 9 s on thrusters. Bigger ships take longer. `tests/feel.rs` holds these figures; change them there when a person who has flown it asks for something else. With legs down and the landing assist on, turning is gentler, but only within 60 m of the ground.

Each maker answers in its own way. `limits.answer` is how fast the flight computer chases the stick, and the wings' `control`, the hull's `weathercock` and its `damping` go with it: Halloran Volt 11, Ostrell 10, Dray & Sons 8, Calloway & Finch 7, Reefwright and Patchwork 6, Harrow 5. These were chosen from measurements; nobody has flown them yet.

The computer is not told how the load is stowed. A heavy tail lifts the nose and a heavy nose drops it until the stick holds it or the crates are moved; with the drift assist on, a heavy side does not roll her. "Land for me" makes up for all of it.

On the emergency tank the landing assist lets a ship fall and burns only when it must. `telemetry.reserve_in` counts down to the moment at which the lift engines must be on.

`tests/handling.rs` measures all of this on the real air of Oru, Sill and Hale. `cargo run -p tl-flight --example handling` prints a table of every ship.

## The fleet

`data/ships` has one file per ship: the 21 on the roster and the crewed Stoat. File names match `data/systems`.

`tests/fleet.rs` flies every one: turning and coasting in space, standing and hovering with a full hold, cruising on wings, a fast re-entry in gusty wind, a dive that burns up, autoland from 100 km, and landing with dead engines. `SHIP=conger cargo test -p tl-flight --test fleet -- --nocapture` runs one ship.

The origin is the centre of mass of the empty ship. Ground is how far the ground lies below it when the legs are out and unloaded. If a model needs other sizes, feet or engine places, change them in the RON file and run the test.

| Ship | Length x width x height, m | Empty / full, t | Air | Ground, m |
|---|---|---|---|---|
| Pick | 12 x 7 x 3.6 | 11 / 26.5 | lift only | -2.60 |
| Drudge | 37 x 18 x 11 | 155 / 300 | lift only | -7.70 |
| Slow Lorry | 205 x 56 x 42 | 9000 / 25500 | lift only | -25.00 |
| Stoat | 17 x 9 x 3.6 | 14 / 21 | wings and lift | -2.30 |
| Crew Stoat | 24 x 12 x 5.2 | 26 / 38.5 | wings and lift | -2.97 |
| Mastiff | 34 x 20 x 7.2 | 110 / 173 | lift only | -5.70 |
| Patience | 300 x 90 x 60 | 32000 / 62000 | lift only | -35.00 |
| Fry | 17 x 16 x 3.2 | 11 / 17.5 | wings and lift | -2.05 |
| Conger | 30 x 27 x 6 | 42 / 71 | wings and lift | -3.36 |
| Shoal | 140 x 125 x 18 | 2600 / 4500 | wings and lift | -8.98 |
| Wren | 14 x 10 x 3.9 | 8 / 13.6 | wings and lift | -2.30 |
| Gannet | 120 x 34 x 26 | 2800 / 5400 | lift only | -16.00 |
| Linnet | 15 x 15 x 3.3 | 7.5 / 11.7 | wings and lift | -2.09 |
| Evensong | 43 x 31 x 8 | 62 / 98 | wings and lift | -4.28 |
| Nocturne | 180 x 44 x 32 | 6500 / 12300 | lift only | -20.00 |
| Arc 44 | 19 x 11 x 3.0 | 8.5 / 13.2 | wings and lift | -1.98 |
| Relay | 30 x 17 x 5 | 26 / 46 | wings and lift | -3.00 |
| Meridian | 90 x 52 x 13 | 700 / 1260 | wings and lift | -6.68 |
| Stray | 10 x 6 x 4 | 12 / 19 | lift only | -2.70 |
| Magpie | 35 x 25 x 9 | 72 / 129 | wings and lift | -4.64 |
| Commons | 160 x 48 x 34 | 7000 / 15000 | lift only | -21.00 |
| Tern | 40 x 23.3 x 8.2 | 62 / 110 | wings and lift | -4.00 |

- Lift-only ships carry a separate landing reserve of 18 to 60 seconds. `auto::land` starts that burn as late as it can.
- Wide ships bank less near the ground, so a wingtip does not touch.
- `ShipVisible.flaps` is `[left, right]` in radians, positive with the trailing edge **up**.

## The Wick

`wick.rs` is the faster-than-light drive, switched off. `docs/WICK_DRIVE.md` says how it plays and what each track must join up.

## Seeing a flight

`TRACE=1 cargo test -p tl-flight --test descent -- --nocapture` prints height, speed, heat, fuel and attitude through each landing.

All numbers in `data/ships` are chosen for play and tested only by computer so far. No person has flown this yet.

## Keeping clear

`tl_sim` looks round for every ship with the autopilot on (`crates/tl-sim/src/avoid.rs`), and `clear.rs` here decides what to do about it:

- **Other ships and rocks.** The ship never closes on one faster than it can still stop, and goes round it if its pad is beyond. Two that meet head on both go right. On the wings, where it cannot stop, it passes over, under or to the right.
- **A pad with a ship on it,** or a hangar with its door shut: it waits, 30 m clear or in front of the door.
- **A hangar on the ground,** whose roof slides open: it waits and lines up 12 m above the highest part of it, and only comes down once the roof is fully open and no ship is inside.
- **Land and roofs,** up to 20 seconds ahead: it climbs in time, and slows down if it has to.
- **Stations.** On the way to a hangar it goes round the whole station, the turning rim of Corrin too, which has no boxes of its own.
- **Long burns** bend round moons, stations and the belt: `Burn::bend`, worked out when the burn is plotted and again when the drive lights. A burn that starts right over the far side of a moon is still refused. When a drive lights, the server swings the route out a little if it would meet another ship under way (`tl_sim::part_burns`), and a burn ends just short of a ship that stands at its end.
- **Jumps** come out at the nearest place with no ship, rock or station near it (`clear_spot` in `crates/tl-sim/src/wick.rs`).

Raiders, escorts and freighters use the same rules through `tl_sim::round_about`. The list of ships is `AllDoors.2`; whoever runs the ticks fills it before any ship moves. `crates/tl-sim/tests/avoid.rs` and `crates/tl-combat/tests/clear.rs` fly all of it.

## Docking

Put a `Dock` in `ShipState::docking` (`tl_sim::dock_target` makes one). With `autoland` on, `dock::fly`
goes round the station to a point in front of the port, turns, and comes in at under 1 m/s on the thrusters
alone. Autopilot or not, a ship whose door is within 0.3 m and 3 degrees of the port at under 0.5 m/s is
`held`: nothing moves it, and gear, panels and mode stay as they are. Pushing the throttle, or the sticks that
slide the ship, lets go. A throttle that was already open when she docked must be shut first.
Ports are listed in `crates/tl-sim/src/docks.rs`; ship doors come from `docks` in the ship model's file.
