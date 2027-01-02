# Workstreams

Eighteen tracks. A to K build milestone 1. L to R run ahead of it, and nothing they add is switched on until its step. Each owns its folders outright: nobody else edits them. Inside a track, use as many helpers as you like.

## Repository layout and owners

| Track | Owns | Milestone 1 delivers |
|---|---|---|
| **A. Foundation** | `crates/tl-core`, `crates/tl-client` (Godot binding), `client/project.godot`, `client/boot`, `art/logo`, root files, `.github`, `docs`, `tools/build` | Client starts, connects and shows a flying box in the first hours; then nightly Windows and Linux builds, releases, integration |
| **B. Flight** | `crates/tl-flight`, `data/ships` | Space and air model for winged and VTOL ships, heat, stall, wind, glide, hover fuel cost, long burn, assists, autoland |
| **C. World** | `crates/tl-world`, `client/world`, `data/world` | Tamber system, Oru terrain and sky, Ondra, day and night, wind field, Ring and Vantry positions |
| **D. Server** | `crates/tl-server`, `crates/tl-net`, `crates/tl-store`, except `crates/tl-server/src/work.rs` (crates and job progress in the running server), which track I writes | 4-player server, prediction and correction, areas, saving, reconnect, self-host package |
| **E. People** | `crates/tl-foot`, `client/character`, `art/character`, `client/assets/character` | Body, first and third person, walk, run, climb, swim, zero-g, doors, seats, ladders, carrying, two suit layers |
| **F. Ships** | `art/ships`, `client/assets/ships`, `client/ships` | Tern inside and out with moving parts and detail levels; ship kit for the other 20 |
| **G. Places** | `art/places`, `client/assets/places`, `client/places` | Corrin hangar and flat, Vantry pad, street and clinic |
| **H. Interface** | `client/ui`, `client/assets/fonts` | HUD, cockpit screens, wrist device, menus, settings, remapping, subtitles |
| **I. Jobs and money** | `crates/tl-jobs`, `crates/tl-ledger`, `crates/tl-social`, `crates/tl-server/src/circle.rs` (friends, parties and companies in the running server), `data/social`, `data/jobs`, `data/goods`, `data/dialogue` | First delivery with guide, escrow ledger, crates, tower lines, contract framework |
| **J. Sound and effects** | `art/audio`, `client/assets/audio`, `client/audio`, `client/vfx` | Tern engine, silence to roar, re-entry glow, dust, footsteps, two music themes |
| **K. Testing** | `crates/tl-bots`, `tests`, `tools/check` | Bot plays the whole delivery, bad networks, soak, animation checks, captures beside artifact pictures |

| Track running ahead | Owns |
|---|---|
| **L. Gear** | `crates/tl-gear`, `data/gear`, `art/gear`, `client/assets/gear`, `client/gear` |
| **M. Ship systems** | `crates/tl-systems`, `data/systems` |
| **N. Markets and law** | `crates/tl-market`, `crates/tl-law`, `data/market`, `data/law` |
| **O. Stories** | `crates/tl-residents`, `data/stories`, `data/characters` |
| **P. Animals** | `crates/tl-animals`, `data/animals`, `art/animals`, `client/assets/animals`, `client/animals` |
| **R. Foot combat and law** | `crates/tl-body`, `crates/tl-server/src/fight`, `crates/tl-sim/src/shot.rs`, `crates/tl-core/src/fight.rs`, `client/fight`, `data/body`, `data/fight` |
| **U. Ground vehicles** | `crates/tl-sim/src/rover.rs`, `crates/tl-server/src/rovers.rs`, `crates/tl-client/src/rovers.rs`, `data/vehicles`, `art/vehicles`, `client/vehicles` |
| **Q. Look** | `client/look`, `tools/look` |
| **R. Bases and crafting** | `crates/tl-bases`, `crates/tl-craft`, `data/bases`, `data/craft`, `art/bases`, `client/bases`, `client/assets/bases` |
| **U. Speech written down** | `crates/tl-speech` (stands alone), `tools/build/speech_model.py` |
| **T. Installing and updating** | `crates/tl-update`, `.cargo` |
| **S. Crews and ship combat** | `crates/tl-combat`, `crates/tl-server/src/combat.rs`, `crates/tl-client/src/combat.rs`, `client/combat`, `data/combat`, `art/audio/gen_combat.py` |

A starts first, by a few hours at most. Everyone else can begin at once against `tl-core`, because each crate and model can be built and tested alone.

Finished models, sound and fonts live inside the Godot project, in `client/assets`, so `res://assets/ships/tern.glb` is the same file on every system. No copying or links. Commit the small `.import` file Godot writes next to each one.

## What crosses a boundary

All shared types are in `crates/tl-core`, which compiles today. Each track exposes only this:

| From | To | Interface |
|---|---|---|
| B | D, A | `fn step(state: &mut ShipState, input: &PilotInput, env: &Env, spec: &ShipSpec, dt: f64)`. No global state, no clock, no network. B defines all four types except `PilotInput` |
| C | B, D, E | `trait Environment { fn sample(&self, pose: &Pose, tick: Tick) -> Env; fn height(&self, body: u16, dir: DVec3) -> f64; fn body_pose(&self, body: u16, tick: Tick) -> Pose; }`. `Env` (in `tl-flight`) holds gravity, air density, pressure, temperature, wind |
| E | D, A | `fn step(state: &mut FootState, input: &FootInput, space: &dyn Collision, dt: f64)`. E defines `Collision`; D implements it with rapier |
| I | D | `Ledger::apply(TxId, &[Entry]) -> Result<(), LedgerError>`. Entries must sum to zero for each currency and item |
| D | I | `trait Storage`, defined in `tl-ledger`, implemented in `tl-store` |
| D | A | Client half of `tl-net`: `connect`, `send_input`, `request`, `poll -> Snapshot / ToClient` |
| A | E-J | Godot autoload `/root/Game`, described in `docs/CLIENT.md` |
| F, G, E | all | `.glb` files using the names in `ARCHITECTURE.md` |

Allowed crate dependencies. A crate may use any layer above its own, never its own layer or below:

1. `tl-core`
2. `tl-flight`, `tl-foot`, `tl-ledger`, `tl-gear`, `tl-systems`, `tl-animals`, `tl-law`, `tl-body`, `tl-match`
3. `tl-world`, `tl-jobs`, `tl-social`, `tl-market`, `tl-residents`, `tl-store`, `tl-net`
4. `tl-craft`, then `tl-bases`, which may use it: what players make and build
5. `tl-sim`: one tick of a ship or person with everything around it, shared by server and client. Owned by D
6. `tl-combat`: crews, shots, missiles, raiders and dock repair, on top of `tl-systems`. Owned by S
7. `tl-server`, `tl-client`, `tl-bots`

`tl-update` stands alone: it uses none of ours, and none of ours uses it.
`tl-speech` uses none of ours either. Only `tl-client` uses it.

## Rules

1. Branch `track/short-name`, small pull requests. When one is finished, give it the label `land`: `.github/workflows/train.yml` merges everything with that label together, checks it once and moves `main` there. If the checks fail, those that can't affect the failed check go round again at once. If only one can, its label comes off and a comment says why; if several can, they get the label `suspect N` and are tried by halves. Leave that label alone. What each check depends on is in `tools/build/touches.py`: add to it when a check starts to read something new. One that changes `.github/workflows` is merged by hand. By itself a pull request gets only the quick checks, so run your own tests and merge the newest `main` just before you add the label. The label `check` has GitHub run the long ones on it alone, but it takes machines from the groups (there are 20 for everything), so keep it for what you can't test on your own machine. `main` always starts and plays.
2. A change to `tl-core` is its own pull request, by A or approved by A. Raise `PROTOCOL` by one when `msg.rs` changes; if another pull request did the same, the train gives the next number.
3. New dependencies go in the root `Cargo.toml`, alphabetical, one per line, so merges stay easy. Never reorder lines you didn't add.
   - After merging `main` into your branch, run `cargo metadata > /dev/null` and commit `Cargo.lock` if it changed. If `Cargo.lock` conflicts, take `main`'s copy first, then do the same.
   - Two pull requests can each be right and still leave the lock file on `main` missing an entry. Checks therefore let cargo add what is missing; versions already listed stay fixed. The next pull request carries the repaired file.
   - If `main` turns red for any other reason, whoever merged last fixes it before anything else.
4. No placeholder waits: if you need something from another track, use a grey box or a fake and carry on.
5. Tick a requirement in `docs/REQUIREMENTS.md` only with a test or capture linked beside it.
6. Never write "60 fps" or "feels good" as done without a run on a real PC.
7. Log every outside asset in `docs/LICENCES.md` when you add it.

## Milestone 1: what "done" means

Two to four players join one server. Each walks from their flat into the hangar, boards the Tern, straps in a crate, calls the tower, leaves Corrin Ring, burns to Oru, comes down through the air, lands at Vantry, carries the crate to the clinic and is paid. No loading screens. The 58 step 1 items are listed at the top of `REQUIREMENTS.md`.

It passes when:
- a bot finishes the delivery 100 times in a row, including with 150 ms delay and 3% loss;
- killing the server at any moment loses or copies nothing;
- the backwards, foot-sliding and pose-order checks pass for every animation;
- dead-engine glides from 10 km reach the ground intact when flown correctly;
- captures of hangar, cockpit, descent, pad and street sit beside the artifact pictures and hold up;
- a person plays it on a real gaming PC and the benchmark log is saved.

Order of joining up: (1) box flies between two points on a real server; (2) grey-box Tern, hangar and pad, walk in and fly out; (3) whole delivery in grey box; (4) real models, sound and interface replace boxes; (5) polish and tests.

## Running ahead without breaking the order

These do not touch milestone 1 code, so they can start as soon as F and G publish their kits, and stay switched off until their step:

- the other 20 ships, one builder per maker;
- the eight station kits;
- eight gun makers and five armour makers;
- Sill, Hale and the Grindstone;
- the other 16 jobs as data and bot scripts;
- server load work with bots at 50, then 500.

## Open points

- **Hangar on a spinning ring.** The Ring turns about twice a minute. Decision: ships leave from the hub, which players reach by lift from the rim. Whether the hub hangar has normal weight is a story decision for track G to settle in grey box.
- **Tern ramp.** Pictures disagree. Decision: belly ramp at the front of the hold.
- **Bodies.** Realistic people are the hardest art here. Track E must check licences for a base body and motion data before using any.
- **Title.** One web search found no game called Tamberlight. That is not a trademark check.
