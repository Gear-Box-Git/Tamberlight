# The client, for people adding to it

Run `python3 tools/build/build.py --run`. Add `--smoke` instead to fly the demo without a screen and run every `client/<folder>/tests/run.gd` (a SceneTree script that quits with 1 on failure), or `--capture picture.png` to save one frame (Linux, needs `xvfb` and `mesa-vulkan-drivers`). The script fetches Godot 4.8 if you don't have it. Run it again after changing Rust code or adding assets.

Until the server is joined up, `host_local` plays a built-in demonstration: one box flying between two points with you in it.

## Game

`Game` is an autoload, so any script can use it by name.

| Call | What it does |
|---|---|
| `host_local(player_name)`, `connect_to(address, player_name)`, `leave()` | Start and stop. `connect_to` always fails for now |
| `request(action) -> int` | Asks the server for something. The number comes back in `replied` |
| `set_pilot(fields)`, `set_foot(fields)` | What the player is holding down. Send only what changed. The client picks which one to use |
| `local_state() -> Dictionary` | Your own state now: `id`, `time`, `own_ship`, `pilot`, and everything in `state_changed` |
| `follow(id, node)` | Moves your `Node3D` with that thing every frame |
| `transform_of(id)`, `ship_of(id)` | Where it is drawn; which ship it is inside, or -1 |

| Signal | Carries |
|---|---|
| `connected(you)`, `disconnected(reason)` | Your body's id; the reason is empty if you left |
| `spawned(id, info)`, `despawned(id)` | `info.kind` is `{"type": "Ship", "model": "tern"}` and so on |
| `state_changed(id, state)` | About 15 times a second: `pose`, `vel`, `speed`, `ship`, `person`, `air_density`, `height`. The last two are 0 until the world is joined up |
| `event(event)` | A `GameEvent` |
| `replied(seq, refusal)` | `refusal` is empty when the server agreed, otherwise a `Refusal` name |
| `origin_moved()` | All drawn positions shifted together. Restart trails and world-space particles |

## Shape of the dictionaries

They mirror the Rust types in `crates/tl-core`, so that is where to look up fields.

- An enum with data: `{"type": "Interact", "target": 12, "point": "door_ramp"}`
- An enum with one unnamed value: `{"type": "Radio", "value": 4}`
- An enum without data, inside something else: `"Seated"`. As a whole request: `{"type": "LeaveSeat"}`
- Vectors are `[x, y, z]`, rotations `[x, y, z, w]`. You may send `Vector3` and `Quaternion`.

## Positions

Godot stores positions as 32-bit numbers, too coarse for a star system. `Game` keeps the real 64-bit positions and draws everything relative to an origin near the player, using the axes of whatever the player is measured from. So use `follow` and `transform_of`, and never store a drawn position for later.

## Adding a Godot class written in Rust

Put it in your own crate behind a feature called `godot`, using the workspace's `godot` version. Track A then adds the crate and `use your_crate as _;` to `tl-client`.
