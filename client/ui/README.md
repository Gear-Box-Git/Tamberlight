# Interface

Boot adds one node, `res://ui/ui_root.tscn`. It finds the `Game` autoload, opens the title screen, and shows the HUD once `connected` is true. It never pauses the game. With no `Game` node it still runs, so the interface can be worked on alone.

| Folder | Holds |
|---|---|
| `theme` | Colours, type and shaders, from section 4 of the style guide |
| `settings` | Player settings. A new row in `UiSettings.SPEC` appears on the settings screen by itself |
| `input` | Every action, its default bindings, remapping, and `UiControls` |
| `model` | `UiState` (everything shown), `UiGameLink` (the only file that knows `Game`), wording, demo data |
| `hud`, `screens`, `wrist`, `cockpit` | What you see |
| `tests` | Tests, and scenes for pictures |

## What Game provides

All optional. Methods: `request(action)`, `local_state()`, `connect_to(address, name)`, `play_solo(name)`, `host_local(name)`, `leave()`, `set_course(place_id)`, `set_crossing(place_id)`, `set_damper(on)`. Signal: `event(dictionary)`. When a join fails, call `join_failed("A plain sentence.")` on the `UiRoot`.

`UiGameLink` also listens to `spawned`, `state_changed`, `replied`, `connected`, `connection_lost` and `disconnected`, and works out heading, pitch, roll and the flight path from poses measured from a body.

`local_state()` returns a dictionary, read every frame. The keys are the fields of `UiState`, described in `model/ui_state.gd`. Two more are understood: `ship_visible` and `own_ship`, holding `ShipVisible` and `ShipOwn` from tl-core. Leave out what is not known: screens hide a missing fact and never invent one.

Besides the tl-core events, `{"type": "Speech", "who", "text"}` shows a character line that has already been looked up in `data/dialogue`. Opening the job board sends `{"type": "ListJobs"}`.

An offer: `id`, `title`, `line`, `group`, `pay`, `danger` (Low, Medium, High), `can_take`, `why_not`, `by_player`, `off_record`, `about`, `route` (list of `name`, `note`, `tone`), `terms` (list of `[label, value]`).
A job you hold: `id`, `offer`, `title`, `line`, `pay`, `progress` 0 to 1, `stage`, `steps` (list of `text`, `done`), `to`.

## Shops, contracts and trade

On in every world. `UiState.deals` holds `open`, and `shop`, `stalls`, `contracts`, `works` (the furnace) and `swap` as each is asked for, in the shape that `crates/tl-client/src/deals.rs` makes and `UiDemo.deals()` shows. The four screens share `UiDealScreen`, which sends one `{"type": "Deal", "value": ...}` at a time and shows a refusal beside the buttons. The server names every total before you press, and refuses if it has changed since. `UiAmount` is a line with a number for any screen.

Workshops and bases work the same way, off unless the server runs with `--preview craft` or `--preview bases`. `UiState.making` holds the last news of each kind as the server sent it. The screens are in `client/bases`: `making.gd` turns the news into words and into what the screens show, and `make_desk.gd` sends one request at a time and looks again every ten seconds.
## The Wick and dampers

Off unless the server runs with `--preview wick`. `UiState.wick` and `UiState.damper` are described in `model/ui_state.gd`, and `UiDemo.flame()` and `UiDemo.damper()` show the shape. While the flame burns, the trip panel shows `UiFlameGauge` (`hud/flame_gauge.gd`) beside its words, and the cockpit's course screen draws the same. It shows the ring, where the draught will push next, which way a damper pulls and the grip left. The `damper` action (key 5) turns the damper on or off from the pilot's seat. The trip panel also shows a ship that is lighting a Wick and how to get it in reach. The thread of light between two ships is `client/vfx/damper_threads.gd`. Rules are in `docs/WICK_DRIVE.md`.

## Friends, party and company

On in every shared world, and not in single player. `UiState.social` holds `open`, the fields of `Circle` in `crates/tl-core/src/social.rs`, and `roster`, the company's card, once asked for. `UiDemo.social()` shows the shape. `UiPeopleScreen` extends `UiDealScreen` and sends `{"type": "Social", "value": ...}`. The server tells a player that the company's card has changed once for each card it sent, so a screen that shows it asks again. `UiState.crew` is the party for the HUD, and `UiGameLink.mark_here()` marks where the player stands.

## The map

`UiState.places` comes from `Game.trips()`: `pilot.rs` plots the same course as the server would, and `map.rs` in tl-client adds the weather, the law and who is there. The party is named, as are friends in sight. Of everyone else the server says only how many there are, in fives, and nothing where there is no law.

## People near you, money and voices

`UiNearbyScreen` (screen `nearby`, from the menu and the wrist device's crew page) needs no preview. It mutes a voice by name through `UiGameLink.mute`, which holds until the game ends, and sends money with `UiGameLink.send_money`. The link keeps `paying` until the server answers that very request, so nothing can be paid twice. Only crates carried can be paid by a share of the profit: `contract_screen.gd` has the words, and the rules are in `crates/tl-jobs/src/contracts.rs`.

## A new player's first job

While `UiState.begin` holds entries, `UiBeginScreen` comes up by itself, the job board leads to it and the HUD says to choose. It sends `{"type": "Begin", "start": key}` and closes when `begin` comes back empty. `UiDemo.begin()` shows the shape.

## Controls

`UiControls` (at `ui_root.controls`) registers every id in `UiActions.ALL` as a Godot action, and turns input into the fields of `FootInput` and `PilotInput`. Call `foot_input(dt)` or `pilot_input(dt)` once per tick. Set `yaw`, `gear_down`, `flight_mode` and the other switches on it when the server says they differ, for example on taking a seat. `gunner_input(dt)` does the same for somebody at a turret, whose context is `gunner`. Set `floating` while the player has no weight, so that they can turn all the way over.

## Typing with a controller or stick

`UiKeyboard` (`widgets/ui_keyboard.gd`) is keys on the screen. `UiRoot` adds one, so every `LineEdit` under it has it with nothing to do: accept on a field with a controller or flight stick brings it up, and the chat button opens chat with it up. It types into the field as a keyboard would (`max_length`, `text_changed`), Done emits `text_submitted`, cancel closes only the keys, and a real keyboard puts it away. Four directions and accept reach every key; a controller also has X delete, Y space, LB Shift and Menu done. Give a field that is built anew the same `key` meta, so the keys carry on into the new one.

A stick, a throttle and pedals are often three devices. `UiSticks` numbers them by what they are, so bindings survive a restart: `stick:a0` is the first, `stick:s2a0` the second. It also takes flight gear off Godot's list of controllers. Godot reports a hat as buttons 12 to 15 of the stick, so nothing is bound to those. `UiControls.HELD` lists what one press can keep on, for the setting "Hold to aim, grip and boost". A button that is also half of a pair (RB) acts when it is let go alone.

`cruise` keeps the present speed and `speed_limit` holds the main engines to it. Both end when the pilot leaves the seat, and cruise when the lever is touched.

## Models

- Your ships: `UiShipsScreen` asks `{"type": "Ships", "value": "List"}` and shows the answer from `UiState.fleet`, whose shape is `ShipNews::Yours` in `crates/tl-core/src/calls.rs`. A ship desk also hands it `pump`, the request that fills the tank.
- Cockpit screens: name each mesh `screen_course`, `screen_load`, `screen_systems`, `screen_flight` or `screen_radar`. UVs run 0 to 1 over the glass, 4:3, with 0,0 at top left. Then call `UiCockpitScreens.fit(ship, ui_root.state)`. A `ShipModel` such as the Tern works as it is; free the returned node to blank its screens. `screen_ship` shows the same as `screen_systems`. `screen_crew` lists the crew, and `UiCockpitScreens.OTHER_NAMES` lists other names we understand, with numbers when a post has several (`screen_helm_2`). A name we do not know shows the ship's systems, so no screen stays dark. The glass is small from the seat: nothing is written under `UiCockpitPanel.NEAR` or `REST`, and `tests/test_cockpit_reading.gd` measures every ship's screens at 1080p. It also looks for hoods, rims and sticks in front of the words; where the model hides part of a screen, `UiCockpitScreens.OPEN` keeps the panel inside what is left. `screen_main` is the flight screen; while the gear or lift engines are out it shows the ground below, on ships with `marks.cam_belly` in their JSON.
- Graphics quality: `Quality.level("sky")` gives 0 Low to 3 Ultra for `shadows`, `lighting`, `detail`, `effects`, `sky` and `textures`. `Quality.follow(self, _apply_quality)` calls you now and after every change. A level must never change what a player can make out: fog and dust hide the same amount, and ships, people, crates, cover and landing lights show from the same distance at every level. Start the game with `-- --quality=ultra` to take a picture at one level.
- Your gear (`client/gear/kit`): `KitThings` turns what the server says of a player's kit, locker and the ground into one list of things and the ways each may go; `KitScreen` shows them and asks for the moves. `GearPictures` takes the small pictures from the models themselves, once each. Something new to carry needs a line in `GearBook.about`, a model, and nothing here. Look at it with `res://gear/dev/kit_shot.gd`.
- Wrist device: `UiWristSlate.make(ui_root.state, ui_root.link)`, attach it to the forearm, then `ui_root.use_slate(slate)`. Other players get `UiWristSlate.new().screen_only()`; `PersonHands.read(on)` raises the arm and opens it, when `reading` in what the server says of them asks for it. `UiRoot.is_reading()` is what we tell the server of ourselves.

## Sound buses

Volume settings control buses named `Master`, `Effects`, `Speech`, `Music` and `Voice`.

## Checking

```
godot --headless --path client --import
godot --headless --path client -s res://ui/tests/run.gd
xvfb-run -a godot --path client --rendering-driver opengl3 --resolution 1440x810 -s res://ui/tests/capture.gd -- root_foot out.png
```

`tests/live.gd` plays the interface against the real `Game` node, from the title to flying and back. It needs the client library built with `tools/build/build.py`.

A third argument to the capture sets text size, such as `2.0`.

## How you look

`UiLookScreen` (screen `look`) is the character creator, and `LookStage` the lit person in it. `UiState.look` holds your own `Look`, `{}` while you have none, once `look_known`. The screen opens by itself for a player who has none, outside the test world, and `UiRoot.look_done` says when that first choice is made. `UiRoot.ask_for_look` is off under a script and in Boot's captures and automatic runs. Done sends the `Look` action and waits for `UiGameLink.replied`.

## Ship combat

`client/combat` has the marks and sights (`combat_hud.gd`) and the ship systems screen (`systems_screen.gd`), fed by `UiState.combat`, which the server fills in every game. See `client/combat/README.md`.

## Known gaps

- Voice shows who is talking; carrying the sound itself is not built.
- News on the wrist device lists the events that are on (`UiState.news`, from `crates/tl-client/src/events.rs`). Their announcements are only written, not spoken.
- Friends, Law and Gear are left out of the wrist device's tabs while the server has them switched off.
- The map has no zoom to a landing pad, and the job board cannot post or share jobs.
- No real controller, flight stick, or graphics card has been used. Input tests feed made-up events.

`tests/live_people.gd` starts two players who become friends, party up, talk and lend a ship on a real server, in about 15 seconds. Linux only.

`tests/live_money.gd` mutes, sends money, and has a crate carried for a share that is then paid, in about a minute. Linux only.

`tests/live_trade.gd` buys and sells on a real server, in about ten seconds.
`tests/live_guard.gd` hires a bodyguard, with a second player who signs and is paid, in about five minutes.

`tests/live.gd` plays through joining, refusal, a lost connection and playing here against real servers. Run it after changing `UiGameLink` or the connection code.
