# Ship combat on screen

On in every game. `--preview combat` is still accepted and changes nothing.

| File | Does |
|---|---|
| `combat_root.gd` | Rounds, hits, missiles, turrets, wrecks, sounds, the turret's camera, and the fighting buttons. `boot.gd` adds one |
| `combat_hud.gd` | Marks over ships, the lead ring, off-screen pointers, guns, shields and hull |
| `systems_screen.gd` | The engineer's screen: the cutaway with each part's heat, what to fix first, power blocks, the shield's sides, the fuel pumps, bays and loose parts, dock repair and the tow |
| `block_keys.gd` | The six keys in the engineer's seat: a press gives one thing a block of power, holding takes one away |
| `scars.gd` | Scorch marks and bare metal where plates are gone, on a ship's outside. The server says where, so everybody sees the same ones |
| `wounds.gd` | Inside the ship you are in: torn holes, the patches over them, patched parts, and burnt ones that spark |
| `clamps.gd` | Two ships held together: the arms, the work light between the doors, and the sparks, glare and sound of a cut |
| `fires.gd` | Flames on the decks of the ship you are in, and the light they give. Smoke and embers start at them, in `combat_root.gd` |
| `sparks.gd`, `shaders/` | Everything small and brief, and smoke, in three draw calls. `edge.gdshader` is the faint outline the glass puts on ships the scanner has found |

The rules are in `crates/tl-combat`. `crates/tl-client/src/combat.rs` turns the server's messages into the `combat` part of `Game.local_state()` and the signal `Game.combat`; what each key holds is written there, and `client/ui/tests/test_combat.gd` has a whole example.

Any working seat but the pilot's can take a free turret (`C`), change to the next and let go. A gunner without a turret of their own gets one on sitting down. The scanner marks ships (`3`) and throws decoys (`2`). A loader fires torpedoes (`1`) and loads the next (`G`); in a ship with no loader's seat the pilot's missile button fires them and somebody walks over to load.

A pilot aims with the nose and the gun leans to the lead ring when it is close. A gunner aims with the mouse. Marks must be the same at every graphics level.

## Mending

Every job is done beside the thing that needs it, and walking away stops it. `repairs` in the combat state lists them, `boot/hands.gd` offers those in reach, and the HUD marks each one. An engineer can also order rooms vented from the systems screen, which shuts that room's doors first. Jammed flaps and lost tiles are mended from outside in a suit, with `outside_work`; the server's half is `crates/tl-server/src/hull_work.rs`.

`cargo test -p tl-bots --test fleet sys_001` walks to every part and room of every ship and mends it; `FLEET="tern stoat"` does only those.

## Boarding

A raider who is dead in space can be marked and clamped on to with the missile button, from 70 m, if they pass each other at less than 25 m/s. Her mark says how fast that is now. Her crew lie low for three minutes before they try to get her going. She is drawn in until her door faces yours, across from your airlock if you have one, and rides along as a weight on your ship. Somebody goes out in a suit, floats over (3 to 13 m), and stays by her door for 15 seconds to cut it. It never shuts again. Whoever sits at her controls takes her. At a port the harbour buys her, and everybody aboard either ship gets an equal share; or she can be mended and flown, though she is not yours to keep: she is not saved. The rules are in `crates/tl-server/src/boarding.rs`.

With `--preview fight` on as well, her crew stand in her rooms with guns, and she cannot be taken until the last of them is dead, out cold or has given up. Those who sail alone are no soldiers (`raider_hand` in `data/fight/fight.ron`). Without it they give up to the first who gets in.

## Trying a fight

```
cargo run -p tl-server --example skirmish            # or: -- 28400 wren scrap
cargo run -p tl-server --example skirmish -- 28400 magpie --beaten   # dead in space beside you, to board
cargo run -p tl-server --example skirmish -- 28400 magpie --beaten --preview fight   # with her crew armed
godot --path client -- --join=127.0.0.1:28400
```

`tests/live.gd` does the same by itself, as pilot or with `--gunner`, and can save pictures. `tests/board.gd` boards a beaten raider with real keys, from the pilot's seat to inside her. `tests/net.gd` spreads a pirate net and cuts it loose again. `tests/pictures.gd` takes pictures of battle damage and fire on any ship without a server, and `tests/run.gd` checks fire and marks. A `Decal` paints smoke too unless its `cull_mask` is within `VfxKit.SOLID`.

## Known gaps

- Your own shots appear after a round trip to the server. They are judged by what you saw, so aim is fair, but at 150 ms it can be felt.
- A whole freighter cannot be taken, only what is in her hold.
- Computer-run pirates lay no nets.
- Harm to people aboard and police answers are passed on by `tl-combat` and wait for the injury and law work.
