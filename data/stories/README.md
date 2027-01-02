# Stories, characters and residents

Track O. On in every world, through `Preview::OPEN`. A test that turns on `stories` needs the outposts first. The simulated residents come with them.

| File | Holds |
|---|---|
| [HISTORY.md](HISTORY.md) | The setting's past, who runs what, and what really happened (spoilers) |
| `data/stories/*.ron` | Six stories |
| `data/characters/*.ron` | 43 named characters |
| `data/characters/setting/places.ron` | Places, spots, jobs and how many residents live where |
| `data/characters/setting/residents.ron` | Needs, moods, names and small talk |
| `data/characters/setting/spots.ron` | Where residents stand in the built world. `cargo run --release -p tl-residents --example spots` finds new ones |

## The six stories

| Story | Person | Job | Starts at |
|---|---|---|---|
| Find the Marrow | Sefa Marrow | Investigation | Oda's Noodles, Vantry |
| Walk the Slow Lorry Home | Abel Quarrie | Hauling | Corrin Yards |
| Lights Still On | Bek Sorley | Salvage | Patchwork Wheel |
| Second Place | Vex Tolliver | Racing | Race office, Vantry |
| Cold Hands | Noor Eskildsen | Medical rescue | Sill Camp |
| Dace Orrin, Alive | Dace Orrin | Bounty hunting | Marshals' office, Corrin Ring |

They can be played in any order. Each has three endings. The minutes on each beat are the writer's estimates, 105 to 135 on every route. They assume rocket burns. A player who pays for a Wick crossing on every trip could save roughly 20 minutes at most. **No person has played them yet**, only an automated player that skips the long flights, so SOC-007 stays unticked.

## Rules

- A line is `(id, who, text)`, the same as `data/dialogue`: at most 200 characters. An id names a voice recording. Edit the text freely until it is recorded, but do not reuse or rename an id.
- Ids start with the character's id, `res_`, or the story's two letters: `mw`, `sl`, `lo`, `sp`, `ch`, `do`.
- `truth` and `knows` are for writers. Nothing in the game shows them, but the files travel with the game, so a player who opens them can read them.
- A story belongs to one player. Two players may leave the Patience in different states, so an ending changes that player's facts, News and how people treat them. It does not change the shared world.
- In a group, everyone who is on the same task of the same beat and present gets the progress. Each player makes their own choices.
- Failing never takes anything away. The beat is tried again.
- Every goal is something the server can check: a verb, a target and a count.
- Named characters cannot be killed for good.
- Money is a request to the ledger, from a named account. A named account that has too little is topped up, as for jobs, so each story brings its pay into the world once for each player.

`cargo test -p tl-residents` plays every route of every story, and checks names, places, ids, lengths and timings.

## How a story is played

`crates/tl-server/src/tales.rs` runs the stories and `crates/tl-client/src/tales.rs` shows them. A story starts by talking to the person of its first beat. A player follows one story at a time and the others wait. Every beat, choice and payment is saved as it happens, in one commit. The test mode starts any story at any chapter with `Game::play_story`.

The 5,000 simulated residents (`crates/tl-server/src/residents.rs`) go about by the clock, and a few of those who are near a player are seen. `data/characters/setting/spots.ron` says where they can stand. A test holds each spot 1.5 m from every spot of a story and 2 m from crates to be fetched, so if you put something on one, move or delete the resident's spot.

## Where it happens: `stage/<story>.ron`

One entry for each beat of the story. `crates/tl-residents/src/stage.rs` explains every field.

| Field | What it is |
|---|---|
| `way` | One or two sentences that tell the player where to go, in plain words. At most 160 characters |
| `spot` | Somewhere to stand at the start. The test mode puts players here, and the opening lines (`say`) are heard within `heard` metres of it, 25 if left out |
| `radio: true` | The opening lines are heard at once, wherever the player is. For voices over the radio |
| `people` | Who is there, `how: Sit` or `how: Lie`. `from` and `until` say during which tasks, counting from 0. The talk at the end counts as one more task |
| `props` | Things to look at. Not solid, so put them against a wall or on a bench. `tilt` turns a wreck over, `size` makes it larger or smaller |
| `tasks` | What to do, in order. Without tasks, the beat is only its talk |
| `clock` | Seconds from the end of the first task to the end of the last, for races. Not for a beat whose goal is `Talk` |

A `Spot` is `(near: Place("vantry"), at: (x, y, z), yaw: 90.0)`: metres in the axes of `client/assets/places/vantry.ron`, or `near: Body("Corrin Ring")` in the axes of a moon or station from `data/world`. Yaw 0 faces -Z, 90 faces -X.

| Task `act` | Done when |
|---|---|
| `Fly` | the ship the player flies is within `radius`, for `seconds` if given |
| `Go` | the player is within `radius`, on foot or flying |
| `Tool(Scan)`, `Patch`, `Cutter`, `Drill` or `Med` | that head of the hand tool is held on the spot for `seconds`, from within `radius` (3 m is good) |
| `Look` | the player stands within `radius` (2 m is good) and presses the button. Measured from any height between their feet and eyes |
| `Aboard` | the player is inside a ship |
| `Bring(good: "story_...", crates: 4, from: (..))` | that many real crates, which wait at `from`, have been set down within `radius` of the spot. Goods are in `data/goods/story.ron` |

`found` is what the player learns from a task. It is shown and kept in the journal. Write it as something seen, not as a voice.

When all tasks are done the beat's goal counts as reached, so a goal of four clues has four tasks. When the goal is `Talk`, the talk comes after the tasks.

Props: `ship:<folder in client/assets/ships>`, `bench`, `nozzle`, `smoke`, `buoy`, `stretcher`, `panel`, `reel`, `tank`, `papers`, `lamp`, `cable`, `ice`, `prints`, `locker`, `kettle`, `door`. They are drawn by `client/story/props.gd`.

Check a story with `STAGE=marrow cargo test -p tl-residents --test stages` (everyone stands on a floor and can be walked to) and `STORY=marrow cargo test -p tl-server --test stories` (every ending can be reached in the running game). `STORY_DATA=/some/data` makes both read another folder.

Play one in the running game with `loops.gd -- marrow` (`client/test/tests/loops.gd`): it goes to each step as "Next step" in the test menu does, and does it with the player's keys.

Until the inside of Corrin Ring, the Corrin Yards, Sill Camp, the Patchwork Wheel and the *Marrow* are built, other places stand in for them. Each stage file says which.

## Names other tracks can rely on

Rosa Okell guides the first delivery, Hollis Adeyi is Corrin tower, Yusuf Kerr is Vantry tower, and Pilar Stennett signs for the medicine. From the artifact, and so fixed: Rosa, Vex, Bek, Oda, Dace Orrin and the ship *Marrow*. The surnames of the first four are ours.
