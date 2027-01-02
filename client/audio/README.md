# Sound

Add one `AudioDirector` node to the main scene, and one `VfxRoot` (`client/vfx`). Both find the `Game` autoload by themselves and follow its signals, so ships, doors, seats, the tower, payments, warnings and music need no other code.

| File | Does |
|---|---|
| `audio_mix.gd` | The rules of what can be heard, as plain arithmetic |
| `audio_director.gd` | Listens to `Game`, plays everything, makes the buses |
| `ship_sound.gd` | One ship: engines, air, legs, panels, warnings |
| `music_cues.gd` | The whole list of moments that have music, see "Music" below |
| `person_sound.gd` | Steps, breath, helmets, seats and tools of the player and everyone near |
| `place_sound.gd`, `place_spots.gd` | Rooms, background, machines, trams and crowds. When a place is rebuilt, look at the spots |
| `door_sound.gd` | Doors, ramps and lifts, heard at the door for as long as it moves |
| `ship_knocks.gd` | Touchdown, knocks, scrapes, levers, and tones for the warnings on the HUD |
| `cargo_sound.gd`, `weather_sound.gd`, `wick_sound.gd` | Crates, being out of doors, and the Wick drive |
| `animal_sound.gd` | What wild animals say and do |
| `rover_sound.gd` | One ground rover: motor, tyres and knocks. Your own is felt through the seat (Foot bus); others need air |
| `placed_sound.gd` | A sound at a spot in a place |
| `sound_bank.gd`, `loop_layer.gd` | Finding sounds, and fading loops |
| `captions.gd` | Which sounds are put into words for "Describe important sounds", and from which side they come |
| `lab/demo_trip.tscn` | A trip in 100 seconds, for listening |

Sounds are made by the scripts in `art/audio`; `art/audio/SPEC.md` lists every id.

## Calls for other tracks

Use `AudioDirector.current`, which is null if there is no sound.

- **People and places** need no calls. Steps come from `PersonRig.footfall`, rooms and doors from `Place`. New floors go in `PersonSound.FLOORS` and `DECKS`, new machines in `PlaceSpots`.
- **Rovers:** add a `RoverSound` to the rover's node; call `run(dt, speed, on_ground, own)` every frame and `knock(hard)` on a blow.
- **Ships:** when a model is loaded, `VfxRoot.current.fit(id, model)`.
- **Interface:** `play("ui/ok")` and the other `ui/*` sounds. Connect `captioned(text)` to show sounds as text. Tower speech follows `data/dialogue/tower.ron` word for word, so subtitles should too.

- **A new sound somebody would act on** needs a line in `captions.gd`. Only what is really played, and loud enough at the ear, is described. Steps and other sounds that mostly mean nothing are `ASKED`: the part that knows calls `describe` or `steps_behind`.

## Rules of the mix

- Another ship is heard only if there is air at both ends. In space you hear your own ship, through its structure.
- Outside level follows air density. Coming down it is a whistle, then a roar.
- Standing in vacuum you hear your breath and your own steps, dulled.
- Music plays at the moments in `music_cues.gd` and nowhere else, and never loops.
- An alarm is never cut off by another sound. After alarms come the player's own noises, then the rest by how loud they are at the ear.

## Music

Sparse on purpose: most of a trip has none. This is the whole list.

| Moment | Plays |
|---|---|
| Your ship gets clear of Corrin Ring | `music/corrin` |
| Vantry comes near on the way down, or its tower clears you | `music/oru` |
| Corrin Ring clears you to land after you have been away | the short ending of Corrin's theme |
| Your ship comes to the top of Sill's air, or of Hale's | `music/sill`, `music/hale` |
| She sinks to 250 km over Ondra | `music/ondra` |
| False Bottom, the port of the belt, comes within 12 km | `music/grindstone` |
| The wreck of the Patience comes within 1.5 km | `music/patience` |
| For the first time in a session you take a ship of a maker off the ground or out of a port, from her own seat | `music/maker_*`, one for each of the seven |
| A job or a story is finished | the short ending of the theme for where you are; Corrin's where the place has none; nothing on the Patience |

- A place has its theme once for each time you get there from another place.
- The same music waits 25 minutes, any music 100 seconds. What comes too soon is dropped and not kept for later.
- Leaving Corrin Ring, the place wins over the maker. The maker is then heard the next time you take such a ship out.
- Nothing starts with a raider who can fight within 15 km, with a missile on its way, or while a Wick drive has lights out. A theme that plays already fades as the drive warms.
- Only flying counts. Where a test world puts you down, nothing plays.

## How loud things are

Measured from the whole mix with `lab/ears.gd`, music off, in LUFS: home -34, clinic -30, hangar -26, street -23, ship at rest -31, long burn -21, flight in air -18, battle -12. Speech and alarms stay at least 6 dB over the rest between 500 and 4000 Hz. Measure again after changing a gain.

## Checking

`tests/live.gd` plays the Wick drive, crates, ore, base doors and weather in the real game in two minutes. It is run by hand.


`godot --headless --path client -s res://audio/tests/run.gd` and the same for `res://vfx/tests/run.gd`. The first also runs every `*_test.gd` beside it. `art/audio/check_bank.py` measures the sound files.

No person has judged the mix yet, and the effects have only been drawn on a processor.

## Effects quality

`VfxRoot.set_quality(0..3)` follows the player's "effects" setting. Landing dust and entry glow must hide the same amount at every level, so that Low never helps anyone see. After changing dust, run `xvfb-run -a godot --path client --fixed-fps 12 --resolution 160x90 res://vfx/lab/cover.tscn`, which draws each level and fails if one shows more. It needs a renderer, so the automatic checks only cover the arithmetic.
