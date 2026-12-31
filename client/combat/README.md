# Ship combat on screen

Switched off. To try it, start the server with `--preview combat`, or the game with `-- --preview=combat` for worlds it hosts itself.

| File | Does |
|---|---|
| `combat_root.gd` | Rounds, hits, missiles, turrets, wrecks, sounds, the turret's camera, and the fighting buttons. `boot.gd` adds one |
| `combat_hud.gd` | Marks over ships, the lead ring, off-screen pointers, guns, shields and hull |
| `systems_screen.gd` | The cutaway, power blocks, damaged parts, dock repair and the tow |
| `sparks.gd`, `shaders/` | Everything small and bright, in two draw calls. `edge.gdshader` is the faint outline the glass puts on ships the scanner has found |

The rules are in `crates/tl-combat`. `crates/tl-client/src/combat.rs` turns the server's messages into the `combat` part of `Game.local_state()` and the signal `Game.combat`; what each key holds is written there, and `client/ui/tests/test_combat.gd` has a whole example.

A pilot aims with the nose and the gun leans to the lead ring when it is close. A gunner aims with the mouse. Marks must be the same at every graphics level.

## Trying a fight

```
cargo run -p tl-server --example skirmish            # or: -- 28400 wren scrap
godot --path client -- --join=127.0.0.1:28400
```

`tests/live.gd` does the same by itself, as pilot or with `--gunner`, and can save pictures.

## Known gaps

- Your own shots appear after a round trip to the server. They are judged by what you saw, so aim is fair, but at 150 ms it can be felt.
- Patches, holes and lost plates do not show on the ship's model. Fires aboard show on the systems screen and in the warnings, not in the room.
- A badly hurt raider runs, and one that gets away pays no bounty. The game does not say so yet.
- Beaten raiders drift off and vanish. There is nothing to board or salvage.
- Harm to people aboard and police answers are passed on by `tl-combat` and wait for the injury and law work.
