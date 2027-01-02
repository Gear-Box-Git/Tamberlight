# Jobs as data

- `board/<key>.ron`: one job in each file. These three are open.
- `work/<kind>.ron`: every variant of one kind of work, as a map from key to job. All closed (`open` left out) until the server can report the facts they need. Those with `trial: true`, in `two_ports.ron`, are offered in every world, and the fighting ones among them where ship combat is on. A job whose `from` and `to` are at the same port is not offered again to whoever led it until half an hour after they took it (`RESTS` in `crates/tl-jobs/src/jobs.rs`). One thing done, such as a seam cracked, counts for one job only. Nobody leads more than three jobs off the boards at once (`MOST_IN_HAND`).
- `contracts.ron`: what players can ask each other for.
- `clients.ron`: who gives out work, who speaks for them, and who their rival is.
- `marks.ron`: where the gates, scan points and other places of a step are, by the job's key. A step that has them is counted by the server, in order. `crates/tl-jobs/src/marks.rs` explains the fields.
- `twists/<kind>.ron`: what makes a job play unlike the next one: its points, choices, care and eyes, by the job's key. See "Twists" below.
- `cases.ron`: the suspects and clues of an investigation, by the job's key. `crates/tl-jobs/src/cases.rs` explains the fields. The server picks who did it for each job taken.
- `fights.ron`: the raiders and freighters of a job, by its key. `crates/tl-jobs/src/fights.rs` explains the fields. These jobs need ship combat too, which every game has.
- `sites.ron`: extra spots. Every place and spot in `data/characters/setting/places.ron` is a site already, as `sill_camp.clinic` or `ondra_rings`.

Types, with a comment on every field, are in `crates/tl-jobs/src/content.rs` (`JobDef`, `Step`, `Goal`, `Verb`, `Prop`, `Mishap`, `Score`).
Check with `cargo test -p tl-jobs --test variants --test every_job`: each variant is played to the end and must pay what it says.

## Rules the loader and tests enforce

- A job with crates has a `good`, a number of `crates`, different `from` and `to`, and exactly one `Load` step followed later by one `Deliver` step. A job without crates has none of these.
- In a place with a shop the dock crew loads and unloads a job's crates while the ship stands there, except for work that is `illegal`. Hints there do not tell people to carry.
- `crates_at_step: n` makes the crates appear at `from` when step n (counting from 0) begins, for things found or made on the way. It may be at most the index of `Load`.
- The last step is `Deliver`, or a `Do` that is not optional.
- `Do(Verb, "target", count)`: the target is a tag from `setup`, a site, a good or a person (a file name in `data/characters`). Mishap targets follow the same rule.
- `Do` steps count in any order, but the job ends only when all that are not optional are done. `Enter`, `Sit`, `Clearance`, `Leave`, `Burn`, `Air`, `Land` only guide: doing a later step skips them.
- `Clearance`, `Leave` and `Land` take a port: `corrin`, `vantry` or a place id such as `sill_camp`. `Air` takes `oru`, `sill`, `hale` or `ondra`.
- `optional: true, worth: 15` means skipping the step costs 15 percent. All optional steps together: at most 90.
- `score` tiers run from best to worst and the best is 100. `otherwise` applies when no tier is met.
- `mishaps`: `loses` percent of the pay each time, or `ends: true` when the job is lost. The `warning` is shown before the player accepts.
- `late_loses` needs `due_minutes`; `expires_minutes` must be longer than `due_minutes`.
- A hint says what to do and where, not which key. Under every step that needs a head of the hand tool the game adds that the player carries it and which button it is on (`client/ui/model/ui_how.gd`). Where a button must be named in a hint, write its action in brackets, such as `{panels}` or `{tower}` (`client/ui/input/ui_actions.gd`): it becomes the player's own.
- In a town +Z is north and +X is west, as on the compass.
- Titles: at most 40 characters and used once in the whole game. Step titles 48, hints 110, warnings 110, summary 200.
- Text is plain and friendly, in full sentences, with no dashes as punctuation, no arrows, semicolons or exclamation marks. No invented jargon.

- When a `Lose` or `Shatter` mishap takes something from the setup, later steps ask only for what is left. Use `ends: true` if the job makes no sense without it.
- `starts.ron` lists what a new player can begin as: a job in `first_jobs.ron`, or the first delivery, and the ship that comes with it. Each must be possible in that ship, alone, with 1,500 credits.
- `deposit` is at most 1,500, which is what a new player has, and one ship load is at most 24 crates.
- `Do` steps count in any order, so do not ask for the same verb and target twice.

## Twists

`twists/<kind>.ron` maps a job's key to `(marks: [], choices: [], care: (..), watch: (..))`, each of them optional. A job's points are here or in `marks.ron`, never in both. Every field has a comment in `crates/tl-jobs/src/marks.rs` and `twists.rs`, and `crates/tl-server/tests/peaceful_example*.ron` is a job with one of everything.

**Points** (`marks`). Each belongs to a `Do` step, and the `counts` of a step's points add up to what it asks for.

| `near` | Where |
| --- | --- |
| `Corrin`, `CorrinRing`, `Vantry` | the two ports. Only they, and Picket 9, have a tower, so only there do `Clearance`, `Leave` and `Land` work |
| `At("harrow_depot")` | an outpost, in its own axes. `python3 tools/check/jobs/places.py depot` lists its people, desks and pads. To ask for a landing there, use a point with `by: Landed` |
| `Sky((over: Ondra, lat: 10.0, lon: 20.0))` | high over a world: `at` is metres east, up from the datum, and south |
| `Aboard(Galley)` | in the ship they fly: `Hold`, `Reactor`, `Cooler`, `Engines`, `Shield`, `Air`, `Scanner`, `Galley`, `Bed` or `Seat(0)` |

`by` is `Ship` (fly through it), `Tool(Scan)` (or `Patch`, `Cutter`, `Drill`, `Med`, `Beam`: hold that head on it for `seconds`), `Foot`, `Boarding` (on foot, with the ship standing at that place) or `Landed`. For a ship there are also:

- `tall: 300.0` makes it a flat layer of that half height, `radius` wide. With `flows: true` and `seconds`, what it `counts` comes bit by bit and leaving loses nothing.
- `least` and `most` are metres a second. `quiet: true` wants the engines at rest. `hot: 900.0` takes nothing into a hotter hull, in kelvin, and is the job's `Overheat` mishap. `under` is a height above which the ship is `Seen` on the way to this point.
- A job with a `Miss` mishap loses it for each gate flown past on the outside.

For all of them `hides: 40.0` shows no marker until somebody is that near, so the hint has to say where to look, and `tells: "..."` is a line the crew reads once the point is done.

**Choices.** A step that asks for one thing and is done at any of 2 to 6 places. With `clues`, the server picks which is right for each job taken: the points of `clue_step` each tell one sign of it, and a wrong pick is the mishap in `wrong`. Without clues every option is right and they differ in `score`, in who `thanks` the crew, and in what they `tell`. Keep options more than two radii apart.

**Care.** Somebody or something that does not travel well, out of 100, as the job's score (more is better). Each second loses `jolt` for every g over `most_g`; a dented hull loses `knock` for each percent; time loses `per_minute`. `gains` gives some back when a step is done, `zero` is the mishap at 0, and `riders` is how many people sit aboard. Standing on a moon is up to 1 g. The autopilot of a Tern peaks at about 3.3 g on its way down from space, so `most_g: 2.0, jolt: 1.0` asks for some flying by hand, and `most_g: 3.5` for nothing but care. Long burns count as 1 g.

**Watch.** `eyes` to stay out of during some steps: patrols that see `Ships` or guards that see `People`, each going along a `path` at a `speed`. Three seconds within `reach` is the job's `Seen` mishap. Somebody quiet (engines at rest, or crouching) is noticed only within `quiet`.

**Try it.** Copy `data` somewhere, write there, and run these without building anything again. The bot plays each job to its end in the running game, alone and as a crew of two who pick what is wrong first.

```sh
export TL_DATA=/tmp/mine/data JOBS=racing
cargo test -p tl-server --test peaceful
cargo test -p tl-jobs --test variants --test pay
```

The times in `pay.rs` are estimates. Two minutes of flying through empty space are not worth a step: put something to decide or to do well in it.

## What makes a good set of variants

At least ten for each kind of work, from `Beginner` to `Expert`, at least one with `trust: 0`, `crew: 1` that suits the `tern`. Each must ask for a different list of deeds, so that it plays differently: another place, another danger, another choice, not a bigger number.

| Grade | Pay for each person | Trust | Crew |
| --- | --- | --- | --- |
| Beginner | 600 to 2,500 | 0 | 1 |
| Skilled | 2,500 to 6,000 | 0 or 1 | 1 or 2 |
| Veteran | 6,000 to 14,000 | 2 or 3 | 1 to 4 |
| Expert | 14,000 to 35,000 | 3 to 5 | 1 to 12 |

`pay` is for the whole crew. Any job can be flown alone, so `crew` is a suggestion. Pay a little more for danger and for distance. A whole trip between far places takes about 20 to 40 minutes from door to door, so give generous `due_minutes`.

## Verbs, and what the server watches for

| Verb | It counts when |
| --- | --- |
| Talk, Report | the player finishes a conversation with that person, or reports at that desk |
| Reach | someone from the crew gets within sight and reach of it |
| Scan, Find, Sample, Compare | a scan completes, a hidden thing is discovered, a sample is taken, two pieces of evidence are put side by side |
| Accuse | someone is named to the client. Only in investigations |
| Place | a beacon, probe, charge or similar is set down there |
| Pass, Finish, Miss | a gate is passed, a course is completed, a gate is missed |
| Hold | seconds held steady inside the marked zone |
| Scoop, Pump | kilograms of gas or fuel taken in, or pumped across |
| Hide, SlipPast, Seen, Alarm | goods put behind a panel, a patrol passed unscanned, the crew is scanned or spotted, an alarm goes off |
| Buy, Sell, Refine | kilograms of a good |
| Secure, Isolate, Heat, Crack, Cut | made safe, power shut off, brought to the right heat, broken cleanly, cut free |
| Fit, Fix, Test | a part put in, a fault mended, a test passed |
| Stow | a loose thing strapped down aboard. For a job's own crates the target is the good, and each counts once |
| Disable, Clamp, Breach, Clear, Take | engines stopped, docked by force, cut through, a room emptied of fighters, a thing or place taken |
| Arrest, Repel | someone taken alive, an attacker driven off |
| Arrive | the ship or person being looked after gets there |
| Guard | minutes at a post, a door or a turret |
| Board, Seat, Feed, Drop | a passenger comes aboard, straps in, is fed, or is brought to the target place or bed |
| Treat, Warm | a wound treated, a cold person warmed |
| Lose, Hurt, Kill | the thing or person looked after is lost, a person is hurt, a person is killed |
| Shatter, Overheat, Spill, Break, Stray | ore ruined by heat, the hull too hot, fuel or cargo spilled, a thing broken, the crew left what it was guarding |

`setup.what` is free text for the world builders: a short snake_case name for what to build, such as `raider_stoat`, `ice_rock_rich`, `wreck_magpie` or `person_hidden`.
