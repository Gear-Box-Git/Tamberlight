# The client, for people adding to it

Run `python3 tools/build/build.py --run`. Add `--smoke` instead to fly on a real server without a screen and run every `client/<folder>/tests/run.gd` (a SceneTree script that quits with 1 on failure), or `--capture picture.png` to save one frame (Linux, needs `xvfb` and `mesa-vulkan-drivers`). The script fetches Godot 4.8 if you don't have it. Run it again after changing Rust code or adding assets.

`play_solo` and `host_local` start `tamberlight-server` as a child of the game, and join it. Only this computer can reach a `play_solo` world. A `host_local` world is open to other computers on the usual port, which `local_state()` gives as `open_port`. New players start in Corrin's arrivals hall without a ship, and choose their first job there (`ui/screens/begin_screen.gd`, `data/jobs/starts.ron`). Set `Game.start_at_home` first to start them in a flat with a Tern instead, as test worlds do. Set `Game.start_seated` first to start them in the pilot's seat, as `--smoke` and `--capture` do. It stops when you leave. So playing alone and playing together run the same code, and there is no offline version of anything. They use different worlds and different players: see [Single player](SINGLE_PLAYER.md).

## What is in the starting scene

`client/boot/boot.tscn` holds the interface, the world, the sound director, the effects and two scripts of its own. `entities.gd` makes a node for each thing the server shows you. `scenery.gd` holds the places, each fixed to the body it stands on. Vantry's trams are drawn by `client/places/tram.gd` at `tram_time` in `Game.local_state()`, the moment that the player's own steps have reached, and not at `time` like everything else, or the floor of a car would slide under its riders. `hands.gd` works out what the player can do right here, shows it as a prompt, and sends the request when the button is pressed. `tool_choice.gd` does the same for the hand tool: which head is out, and what it can do to the seam of ore in front of you. `seam_rock.gd` draws a seam as hot as the server says it is. Tools and seams show only where trade is switched on. `job_marks.gd` draws the next gates to fly through and points to scan, from `marks` in `Game.local_state()`. `client/story` draws the people and things of the written stories, which are the player's own and not solid. What people do while they stand (talk in turn, read a slate, drink, lean, work) is chosen by `client/places/manners.gd` from the `busy` of their spot in `data/characters/setting/spots.ron`, and moved by `crates/tl-foot/src/anim/manner.rs`. Those who walk about are in each place's own `residents`, or in `client/places/rounds.json`.

## Game

`Game` is an autoload, so any script can use it by name.

| Call | What it does |
|---|---|
| `play_solo(player_name)`, `host_local(player_name)`, `connect_to(address, player_name)`, `leave()` | Start and stop. An address is `host` or `host:port`. A failure arrives as `disconnected` with the reason |
| `request(action) -> int` | Asks the server for something. The number comes back in `replied` |
| `set_course(place) -> int` | Plots a long burn to a place on the map, such as `oru`. Empty clears it. Answers like `request` |
| `set_crossing(place) -> int` | The same with the Wick drive (`docs/WICK_DRIVE.md`). A ship has one course at a time: a burn replaces a crossing and the other way round |
| `set_damper(on) -> int` | Turns the damper of the ship you fly on or off (`docs/WICK_DRIVE.md`). Answers like `request`. Refused with `NotAllowed` (not the pilot), `Busy` (docked, held or in a burn) or `Invalid` (no damper, or no Wick in this world) |
| `trips() -> Dictionary` | Minutes, fuel, weather, law and who is there for each place on the map, from the ship you fly or else from where your own one stands. The keys are in `UiState.places`. Slow, so ask every second or two |
| `mark_here(label) -> int` | Marks where you stand for your party. Answers like `request` |
| `set_pilot(fields)`, `set_foot(fields)` | What the player is holding down. Send only what changed. The client picks which one to use |
| `set_wheel(fields)` | The same for the rover you drive: `DriveInput` fields, and `look`, where the driver looks. `took_wheel(lamps)` says when you begin |
| `rover_look(id)`, `rover_over(id)` | How a rover is to be drawn now (wheels, steering, speed, lamps, charge), and whether it lies on its side. `client/vehicles/rover_model.gd` asks |
| `local_state() -> Dictionary` | Your own state now: `id`, `time`, `own_ship`, `pilot`, what the interface reads (listed in `client/ui/README.md`), and everything in `state_changed`. With a burn plotted, `burn` also has `fuel_after` (share of a tank left at the end), `enough_to_land` and `round`: the name of the moon or planet that this burn only goes round, when the place asked for lies behind one. The server plots the second burn by itself when the first ends, so the lever stays open. `ship.burn_ended` says how the last one went until the next is plotted: `arrived`, `no_fuel`, `broken`, `air`, `dropped`, `strayed`, or empty |
| `seek_story(id)` | Leads the way to whoever begins a story. Empty stops it. Works without asking the server |
| `story_scene(keep) -> Array` | The people and things that the player's story puts near them, for `client/story/story_scene.gd`. Those whose keys are in `keep` stay a while when the story is done with them |
| `story_poses() -> Array` | Where each of the last `story_scene` is drawn now, in the same order. Call it every frame: it is what makes people walk |
| `story_strolls() -> Array` | In the same order again: null, or for someone who walks about, their building, where in it they are, which way they face, how fast they go and whether they are where they belong. `crates/tl-client/src/strolls.rs` walks them there |
| `follow(id, node)` | Moves your `Node3D` with that thing every frame |
| `ship_order(ask) -> int` | Something about the guns or systems of the ship you are in: an `Ask` from `crates/tl-combat`, such as `{"type": "Repair"}`. Answers like `request` |
| `turrets_of(ship) -> Dictionary` | Gun name to where it points in the ship's axes, for turrets that somebody works |
| `follow_body(body, node)` | The same for a moon or a station, so what you put in the node stands on it |
| `talk_over(near, channel, number)` | What speech goes out on from now on: to people near, and by radio on `Party`, `Company`, `Radio` with its number, or empty for none |
| `talk(sound, rate)`, `stop_talking()` | Sends what the microphone hears. `client/audio/voice_chat.gd` calls these while the `talk` or `radio` key is held |
| `heard_on(id) -> String` | How somebody who talks reaches us: `Nearby`, `Party`, `Company`, or the number of an open channel |
| `can_write_speech()`, `write_speech(on)` | Whether the model for it is there, and writing down what the player says |
| `guide_lamps() -> Dictionary` | The lights that a tower told you to follow: `body`, `leaving`, `rows` and `edge`, in that body's axes. Ask when `lamps` in `local_state()` changes; 0 is none. `crates/tl-sim/src/lamps.rs` says where they hang and `client/places/guide_lamps.gd` draws them. `client/boot/tests/follow_lights.gd` calls each tower and looks for them |
| `talkers()`, `voice_of(id, frames)`, `voice_level(metres)`, `mute_person(id, muted)` | Who is talking, their sound at 48,000 a second, how loud it is from that far, and silencing someone |
| `true_place(position) -> Array` | A drawn position as `[frame, x, y, z, seconds]`, with 64-bit numbers |
| `gun(id, parts)`, `sway(degrees)`, `thrown()`, `way_from(id, direction)` | For `client/fight`: a gun's numbers with those parts on it, how far the sights have wandered now, where thrown things are drawn, and a direction as it is drawn |
| `transform_of(id)`, `ship_of(id)` | Where it is drawn; which ship it is inside, or -1 |

| Signal | Carries |
|---|---|
| `connected(you)`, `disconnected(reason)` | Your body's id; the reason is empty if you left |
| `connection_lost()` | The connection dropped and is being retried. If it comes back you get `despawned` for everything, then `connected` |
| `spawned(id, info)`, `despawned(id)` | `info.kind` is `{"type": "Ship", "model": "tern"}` and so on |
| `state_changed(id, state)` | About 15 times a second: `pose`, `vel`, `speed`, `ship`, `person`, `air_density`, and `height` when there is ground below. |
| `event(event)` | A `GameEvent`. A `Guide` line arrives as `Speech` with `who`, `text` and `line`, the id of its sound. `Wick` has `ship` and `news`: `Snuffed`, `Damped`, `Crossed` or `Short`. `Damper` has `by` and `on`, the ship it has hold of, or nothing when it lets go. `Damping` goes to the pilot of a damper twice a second: `on`, `far` in metres and `grip` 0 to 1 |
| `replied(seq, refusal)` | `refusal` is empty when the server agreed, otherwise a `Refusal` name |
| `combat(news)` | `Fired`, `Hit`, `Happened`, `Decoy` or `MissileGone`, to draw and hear. `client/combat` does both |
| `origin_moved()` | All drawn positions shifted together. Restart trails and world-space particles |

`local_state().wick` is there only when your ship carries a Wick drive: `glass` and `glass_max` in kg, `rest_s`, `dark_s`, `warm_s` (its whole warm-up) and `trouble`, one word for why it would not light now, or empty: `fight`, `net`, `tether`, `harbour`, `broken`, `too_deep`, `too_fast`, `strayed`, `too_heavy`, `no_glass`, `resting`, `damped`. It also has `short` (just out and pulled short: more than 8 seconds of dark left) and `damped`: empty, or `way` (right and up, toward the damper) and `force`. `damped_by` lists the ships that have hold of yours, each `id` and `far` in metres. With a crossing plotted it also has `to`, `distance`, `cost` in kg, `warmed` 0 to 1, `off_line` in degrees and `state`: `align`, `ready` or `warming`, and `temper` (`Steady`, `Breathes`, `Kicks`, `Races`, `Turns`, `Heavy` or `TwoMinds`). Once the flame is lit it has `flame`: `at`, `push` and `next` (right and up in the glass, `next` being the push 0.7 seconds on), `ring` (its size, the glass being 1), `grip` 0 to 1, `inside`, `in_hand` and `skill` 0 to 1. For the map, each place in `trips()` then also has `wick`: `cost` and `trouble` (empty, `no_glass`, or `blocked` when a body is in the way, with no cost). A place that cannot be crossed to has none.

`local_state().damper` is there only when your ship carries a damper and the Wick is on: `on`, `range` in metres, `holds` (a ship, or empty), `far`, `grip`, and `prey` when a ship is lighting a Wick within twice the range, the one nearest your nose: `id`, `far`, `off` in degrees, `warmed` 0 to 1 and `reaches`.

To try an unfinished feature, use test mode (below), or start the game with `-- --preview=NAME`. It is passed on to the server the game runs. `tamberlight-server --help` lists the option.

## Test mode

"Test mode" on the title screen opens a world of its own, on this computer only, with every unfinished feature on. F2 opens its menu: "Try this" puts the player at the start of each way to play, and the other pages go to any place on foot or with the ship, change the ship, repair, refuel, give money and crates, turn damage off and skip to a time of day. F8 works in every world: it saves a picture and a text file with the place, the ship and the version in the folder Pictures, under "Tamberlight faults".

**Every feature that can be played adds its row.** That is all it takes for someone to try it:

- A way to play: a row in `client/test/try_list.gd`. With `needs`, it says "Not in this version yet" until that preview is on.
- A place: a line in `crates/tl-sim/src/spots.rs`, or in `data/world/places.json` for one out in the country. New outposts are listed by themselves.
- Something new to ask of the server: a variant of `TestAsk` in `crates/tl-core/src/test.rs`, answered in `crates/tl-server/src/testmode.rs`.
- A state kept beside each ship, as ship systems and drives have: make it good again under `TestAsk::Mend`, and pass it on in `swap_ship`.
- Models that only a preview shows must not be on the list of what the download leaves out, in `tools/build/build.py`.

`crates/tl-server/tests/testmode.rs` goes to every place there is. `client/test/tests/live.gd` starts every row in the running game, and saves pictures of them with `-- --pictures=FOLDER`.

`client/test/tests/loops.gd` plays a row to its end with real keys and screens, until the crate is paid for or the tent is built: `XDG_DATA_HOME=$(mktemp -d) godot --headless --path client --max-fps 60 -s res://test/tests/loops.gd -- delivery`. The names are its `play_` functions. They take from one to fifteen minutes, so nothing runs them by itself; play the one you changed.

`client/boot/tests/interdiction.gd` plays both sides of a damper with real keys, from the two "Interdiction" rows, and prints `INTERDICTION OK`: `XDG_DATA_HOME=$(mktemp -d) godot --headless --path client -s res://boot/tests/interdiction.gd`. It takes about four minutes. `-- hold` or `-- stop` runs one half, `--model=conger` flies another ship in the first, and with a screen `--pictures=FOLDER` saves what the player sees.

| Call | What it does |
|---|---|
| `play_test(player_name, fresh)` | Opens the test world, or begins a new one |
| `is_testing() -> bool`, `has_preview(name) -> bool` | About the world being played |
| `test_places() -> Array`, `test_ships() -> Array` | What the menu lists |

## Voice and radio

`client/audio/voice_chat.gd` opens the microphone and plays what others say: people near at their heads, fading with distance and thinner when a helmet is between, and the radio from nowhere, on the bus `Radio`, with a soft click at each end. Two keys are held to talk: `talk` for people near, and `radio` for the channel that is set. With both held, both hear it. "Always on" in the settings is for people near only.

`radio_pick` opens `client/ui/hud/radio_box.gd`: whom the radio key talks to, the number of the open channel, and silence. The same and the volume are in the settings under Sound. `client/ui/model/ui_radio.gd` knows which channels reach anybody now and what each is called. The list above the status block shows who talks and on what (`UiState.talking`, `talking_on`). In the chat box, up and down go through the same channels, so nothing needs a voice.

"Write down what I say" is off until the player wants it. `crates/tl-speech` then listens along on a thread of its own, writes each sentence down and sends it to the same channel, where it shows as subtitles. It is English only and costs about 150 MB of memory and, on a cloud machine, a thirtieth of the time spoken. The model (28 MB) is not in the repository: `python3 tools/build/speech_model.py` fetches it to `build/speech`, `--run` and `--export` do so by themselves, and the exported game has it in the folder `speech`.

## Stuck players

"Bring me back" in the menu, or `/back` or `/stuck` in chat, is the way out for someone on foot who fell off or got shut in: `Action::BringBack`, answered with `GameEvent::Back`. The rules and their limits are in `crates/tl-server/src/bring_back.rs`. It puts people on the marks (`spawns`) that a building's file has for people, so a new building needs at least one with room to walk; `crates/tl-server/tests/bring_back.rs` tries every one of them, and every place of the test menu.

## The engineer's screen and the fitting screen

`client/combat/systems_screen.gd` ("systems") shows what `state.combat` holds and sends one order for each button. Its text says why anything is grey. `fine` in that state says whether you may move single blocks, feed a side of the shield and pump fuel: the engineer may, and so may the pilot of a ship without an engineer's seat. The six `seat_block_*` keys do the same as its plus and minus buttons, also with no screen open.

`client/engineering/fitting_screen.gd` ("fitting") opens from it while the ship is docked, so also from her fuse panel. It lists `Game.refit_offers()`, compares with `Game.refit_flies(what)` and buys with `UiGameLink.ship_order()`. It works out no price and no number of its own. `fitting_stage.gd` draws the ship only when something has changed. To see both without a server, take the pictures `combat_systems` and `fitting_reactor` in `client/ui/tests/scenes_combat.gd`, whose dock is `UiDemo.Dock`.

## Players' own looks

`Look` in `crates/tl-core/src/look.rs` is all that a player can choose in the character creator. The server cleans it, saves it with the person and sends it to whoever sees them (`kind.look`, and `GameEvent::Look` after a change). `PersonLook.wear(rig, look)` puts it on a person after `PersonRig.set_look()`, and can be called again for every change. Everybody without one, townspeople included, has a face from `PersonFace`.

Scars from injuries are kept apart from the look. A head wound of 45 or more leaves one, which is saved with the kit (`Kit.scars`), told in `FightEvent::Wearing` and laid over the chosen look by `Entities.face_of`. A clinic's "Scar treatment" removes only these. Somebody without a look of their own shows none.

`Look.figure` says how heavily somebody is built. `PersonFigure` widens what hangs on each bone, by changing the skins' bind poses and the plates' transforms, so everything on a skeleton changes together and no model or movement is needed for it. What is added to the skeleton later is fitted by itself; call `PersonFigure.fit` for something that is measured in the same frame.

`art/character/looks.py` makes what it mixes, in `client/assets/character/looks`. A new head, slider, hairstyle or beard goes there, at the end of its enum in `look.rs`, in the lists of `person_look.gd`, and with words in `look_screen.gd`. To see them side by side: `godot --path client -s res://character/demo/looks.gd -- sheet=hair out=/tmp/hair.jpg`.

## Everyday clothes

`data/clothes/clothes.ron` lists what the outfitters sell, `crates/tl-core/src/clothes.rs` has the rules, and the server sends everybody's `Outfit` (`kind.outfit`, and `GameEvent::Clothes` after a change). `in_clothes(id)` of `client/boot/entities.gd` says when they show: helmet off, and no armour heavier than light. `PersonClothes.wear(rig, body, outfit)` puts them on over the hidden suit. `client/ui/screens/clothes_screen.gd` is the shop (`outfitter`) and the wardrobe at home (`clothes`).

`art/character/wear.py` lets each garment hang as cloth on each body and writes `client/assets/character/wear`; `patches.py` stitches the patches. Weave, seams and pockets are drawn by `client/character/cloth.gdshader`, so a new colour needs only a line in `clothes.ron`. A new garment needs a function in `wear.py`, a row in `LOOKS` of `person_clothes.gd` and its entry in `clothes.ron`. To see some side by side: `godot --path client -s res://character/demo/clothes.gd -- wear=tee:2+trousers,jumper+bomber pose=sit out=/tmp/c.png`.

## Hatches and the units behind them

`client/engineering/engineering_root.gd` draws the eight service hatches of the ship the player is in, the units in them and those that lie about or are carried, from `bays` and `loose` in `combat` (`crates/tl-client/src/engineering.rs`). `unit_look.gd` dresses the models. `hands.gd` offers what can be done at the hatch that is looked at, on `use` and `bay_other`. Where a hatch stands proud of its fitting, `deep` and `foot` in `data/systems` give its housing; `python crates/tl-systems/layouts/build.py --housing` measures them again in seconds.

`godot --path client -s res://engineering/dev/rooms.gd -- OUT_FOLDER tern` photographs every hatch of a ship, shut and open, and `engineering/tests/live.gd` takes a part out and puts it back in the running game.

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
