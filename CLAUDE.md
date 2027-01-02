# Guide for whoever works on Tamberlight

An original PC space game. Godot 4.8 draws it (`client/`), Rust holds the rules and the server (`crates/`), Python with Blender makes the models and Python the sound (`art/`), and RON files hold the numbers (`data/`). The game exists: improve it, don't restart or redesign it.

Read before you change anything: `docs/WORKSTREAMS.md` (who owns what), `docs/ARCHITECTURE.md` (choices, setting up a machine), and the guide of your part: `docs/CLIENT.md`, `crates/tl-server/FEATURES.md`, `docs/STYLE_GUIDE.md` or `docs/PERFORMANCE.md`.

## Commands

```sh
python3 tools/build/build.py --run      # build and play; fetches Godot
python3 tools/build/build.py --smoke    # fly without a screen and run every client/*/tests/run.gd
cargo test -p tl-jobs                   # one crate; -p tl-bots plays the game with bots
cargo clippy --workspace --all-targets -- -D warnings
python3 tools/check/budget/budget.py    # weigh every model
python3 tools/check/words/words.py      # everything the game can say has words
python3 tools/check/print/bars.py --since origin/main   # no stand-in print on models you changed
python3 tools/check/coverage/ticks.py   # every ticked requirement names a test
```

Run the tests of what you changed. The long ones run when it lands. Do not run `cargo fmt`: it rewrites the whole repository.

## Getting work on to `main`

1. Run the tests of what you changed on your own machine. Then, just before the label and not hours earlier, merge the newest `main` into your branch, build, run `cargo metadata > /dev/null`, and commit `Cargo.lock` if it changed. Most that fail to land clash with something that landed in between, or no longer build with it.
2. Open a pull request to `main`, then give it the label `land`:
   `gh api repos/gear-box-git/tamberlight/issues/NUMBER/labels -f "labels[]=land"`
3. `.github/workflows/train.yml` merges everything with that label together, checks it once and moves `main`. If yours fails or clashes, it takes the label off and says why. One whose own quick check `budget` is red does not get on. The label `suspect N` only means that one of N failed and it is finding out which. Mend it and add the label again.

- Go straight to `land`. The label `check` runs the long checks on one pull request alone, on machines that the groups need: GitHub gives us 20 at once. Keep it for what you can't test on your own machine.
- A change to `.github/workflows` is merged by hand once its checks are green, never by label. If it also changes the game, do it between two groups: a group that is being checked can't land once the game on `main` has changed. One that only touches `.md` files may be merged by hand too, after the quick checks: it does not disturb a group that is being checked.
- Never push unfinished work to a branch whose pull request has the label `land`: it would go into the game. Keep it on another branch.
- If yours builds on another pull request, wait until that one is on `main`.
- When `crates/tl-core/src/msg.rs` changes, raise `PROTOCOL` by one. If two do, the train gives the second the next number.

## Releases

When every check on `main` is green, Windows included, start `nightly.yml` on `main` with the input `tag` set to `test-N`. About 40 minutes later the release page has games and servers for Windows and Linux. Some minutes after that it also has what the installer fetches; if the jobs `update` or `update-windows` fail, the release stands, but launchers do not see it (`crates/tl-update/README.md`). Then write what is new, what to try first and the known faults into the release, and keep the README and `tools/build/how_to_play.txt` true.

## Which model does what

Stephen asked on 1 January 2027 for a mix of models by how much thinking a job needs: fewer tokens, and no slower. Set the model on every subagent you start.

| Model | Jobs |
|---|---|
| Haiku | Walking areas, taking and sorting pictures, checklists, replays, running tests, reading logs, searches |
| Sonnet | Routine fixes, writing tests, cleaning up models, merges without hard conflicts, a second look at what Haiku found |
| Opus | Design, tricky code, netcode, saves and money, and the final check before landing |

- If a job fails once, give it to the next model up instead of trying again.
- Keep as much running side by side as before.
- Do a job of a few steps yourself: starting a subagent costs more than it saves.

## Rules

- **A fault somebody reports is a pattern.** Look for the same thing everywhere, not only in that spot. Every fixed bug gains a test.
- **Look at what you make** from many sides and in every state, with `tools/inspect`. Anything that opens or is used needs room for a person to use it.
- **Never claim what was not tested.** A cloud machine has no graphics card: it can take still pictures, never frame rates. It cannot hear, or judge how flying feels.
- **Unfinished features stay behind a preview name** (`crates/tl-server/src/preview.rs`) and are on in test mode. Each thing that can be played has a row in `client/test/try_list.gd`.
- **Old saves must keep opening.** Use `#[serde(default)]` on new fields.
- **Money and items move only through the ledger**, and nothing ever carries over between single player and multiplayer.
- **The server decides.** Clean every number a client sends, and never send a player what they could not see.
- Tick a box in `docs/REQUIREMENTS.md` only with a test named beside it that meets the line's own "Accept".
- Log every outside asset in `docs/LICENCES.md`. Copy nothing from other games.
- The repository is public: no secrets, private notes or personal details.

## Things that bite

- This repository uses Git's SHA-256 format, with 64-character commit ids. Some tools fail on it. GitHub workflows need `actions/checkout` v6.0.3 or later.
- `download.blender.org` may be blocked. `pip install bpy==5.3.1` has the same Blender, and needs Python 3.13.
- Godot's `.import` files are committed; `client/.godot` is not.
- Two people in one folder cost more time than anything else. Keep to your own.
