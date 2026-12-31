# Sound

Add one `AudioDirector` node to the main scene, and one `VfxRoot` (`client/vfx`). Both find the `Game` autoload by themselves and follow its signals, so ships, doors, seats, the tower, payments, warnings and music need no other code.

| File | Does |
|---|---|
| `audio_mix.gd` | The rules of what can be heard, as plain arithmetic |
| `audio_director.gd` | Listens to `Game`, plays everything, makes the buses |
| `ship_sound.gd` | One ship: engines, air, legs, panels, warnings |
| `music_cues.gd` | The whole list of moments that have music |
| `placed_sound.gd` | A sound at a spot in a place |
| `sound_bank.gd`, `loop_layer.gd` | Finding sounds, and fading loops |
| `lab/demo_trip.tscn` | A trip in 100 seconds, for listening |

Sounds are made by the scripts in `art/audio`; `art/audio/SPEC.md` lists every id.

## Calls for other tracks

Use `AudioDirector.current`, which is null if there is no sound.

- **People:** `footstep(surface, gait, position)` when a foot lands. Surfaces: `deck`, `grate`, `concrete`, `tile`, `dust`, `stone`, `wood`. Gaits: `walk`, `run`, `land`. On dust, also `VfxRoot.current.steps.step(position)`. `set_effort(0..1)` drives breathing in a helmet.
- **Places:** `set_place("hangar")` on entering, `set_place("")` on leaving. Choices: `hangar`, `ring_hall`, `flat`, `vantry_street`, `vantry_pad`, `clinic`, `canyon`, `oru_wind`. Put `PlacedSound` nodes in scenes for details such as `vantry/steam`. `PlaceVfx` has steam, dust and welding sparks.
- **Ships:** when a model is loaded, `VfxRoot.current.fit(id, model)`.
- **Interface:** `play("ui/ok")` and the other `ui/*` sounds. Connect `captioned(text)` to show warnings as text. Tower speech follows `data/dialogue/tower.ron` word for word, so subtitles should too.

## Rules of the mix

- Another ship is heard only if there is air at both ends. In space you hear your own ship, through its structure.
- Outside level follows air density. Coming down it is a whistle, then a roar.
- Standing in vacuum you hear your breath and your own steps, dulled.
- Music plays at the moments in `music_cues.gd` and nowhere else, and never loops.

## Checking

`godot --headless --path client -s res://audio/tests/run.gd` and the same for `res://vfx/tests/run.gd`.

No person has judged the mix yet, and the effects have only been drawn on a processor, with a grey-box ship.

## Effects quality

`VfxRoot.set_quality(0..3)` follows the player's "effects" setting. Landing dust and entry glow must hide the same amount at every level, so that Low never helps anyone see. After changing dust, run `xvfb-run -a godot --path client --fixed-fps 12 --resolution 160x90 res://vfx/lab/cover.tscn`, which draws each level and fails if one shows more. It needs a renderer, so the automatic checks only cover the arithmetic.
