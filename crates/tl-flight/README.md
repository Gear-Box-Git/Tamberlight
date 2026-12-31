# tl-flight

How ships fly in space and in air. `step(state, input, env, spec, dt)` moves one ship; there is no clock, network or global state. The server decides with it and the client predicts with it.

## Using it each tick

1. Ask the world for `Env` at the ship. Within a few kilometres of anything solid, set `env.ground`: the height of the ship's origin above it and the surface normal.
2. Copy ship systems into `state.condition`, if there are any.
3. Call `step`. Legs and hull against the ground plane are handled here. Walls and other ships are not.
4. When the ship crosses into or out of a body's frame, call `enter_frame` or `leave_frame`. Both clear the pad and any burn, because those belong to the old frame.

- **Pad:** set `state.landing` when the tower gives one. Fill `clearance` once per pad with `auto::clearance` and the world's `height()`, so the autopilot stays above cliffs until it is over the pad. When the ship is over a built deck, `env.ground` must be the deck, not the land under it. `auto::guide_line` and `auto::descent` give the HUD its line and its "too steep / too shallow".
- **Long burn:** in `FrameId::System`, call `burn::duration`, look up where the target will be then, then `Burn::plot`, and put the result in `state.burn`. The pilot picks travel mode and pushes the throttle. The ship turns itself onto the route when the stick is centred. The drive will not light in air, and a ship that drifts 30 km before lighting loses its plot, so give each moon's obstacle that much margin.
- **Dead engines:** `auto::smoothest` finds a place to put down. Salt flats are safe; about half the glides that ended on dunes or broken ground in tests lost their legs or worse.
- **Bots:** `auto::land` returns plain stick positions, or set `assists.autoland`.

## What the controls do

| Situation | Behaviour with the easy settings on |
|---|---|
| Space, work mode | Throttle pushes, thrusters turn and slide. Sideways drift is damped; forward speed stays |
| Lift engines on, slow | Centred stick levels and holds still. Up/down asks for a climb speed. The landing assist slows the drop near the ground |
| Air mode with speed | Stick pulls and banks. Centred, it holds the path. Pulling back on `translate.z` opens the air brakes |
| Lift engines on, fast | The wings carry what they can and the engines fill in the rest |

With `hold_velocity`, `limit_g` and `prevent_stall` all off, the pilot can stall, over-pull and drift freely.

## Seeing a flight

`TRACE=1 cargo test -p tl-flight --test descent -- --nocapture` prints height, speed, heat, fuel and attitude through each landing.

All numbers in `data/ships` are chosen for play and tested only by computer so far. No person has flown this yet.
