# Tests by playing

Bots (`crates/tl-bots`) do jobs the way a player's client would.

    cargo test -p tl-bots --test delivery
    cargo run -p tl-bots -- --players 4 --jobs 20 --delay 200 --jitter 60 --loss 5 --cut-every 40 --seed 7

Delay and loss are each way. The same seed replays the same run.

**`server.rs`: the real server's game.** Four bots at a time play the whole first delivery: walk to the crate, strap it in, fly to Vantry on the autopilot, carry it to the clinic and get paid. Doors, floors, flight, crates, jobs and money are the game's own. Players start in the flat. Not covered: a real network or save file, people flying by hand, and what it looks like.

    cargo test --release -p tl-bots --test server

Use `--release`: 100 players at 150 ms and 3% loss, and 24 rhythms of killing the server while lines drop, take about three minutes on four cores. A debug build, as in CI, runs one case of each.

**`online.rs`: the real program.** The same delivery with the server program, its save file and the network code, over a bad line at 150 ms each way and 3% loss, and again with the program killed every 97 seconds. It runs in real time, 30 to 50 minutes, so it is ignored unless asked for:

    cargo build --release -p tl-server
    cargo test --release -p tl-bots --test online -- --ignored --nocapture

`.github/workflows/long-tests.yml` runs both of these every night, and from its page on GitHub at any time.

**`delivery.rs`: the stand-in.** Jobs, money and crates are the game's own (`tl-jobs`, `tl-ledger`, `data/jobs`), kept in the ledger's in-memory storage. The server around them is a grey box, so that storage can fail at any save. A pass says nothing about the real server, flight or places.

`tests/makers.rs` has bots refine at Corrin Ring, and claim and build bases on Oru, while lines drop and the server is killed every 47 s. They start where they work: nobody flies there.

`tests/trip.rs` flies the Tern from Corrin Ring to Vantry with the real flight model and world. One of its tests is a known fault, ignored with its issue number: run it with `-- --include-ignored`.

`tests/walk.rs` animates a bot's real walk for three bodies and looks for sliding or sinking feet, joints that jump and backwards steps. Stairs are a known fault, ignored with its issue number.

Planted bugs (`stand_in::Bug`) prove that double pay, silent pay, copied crates, lost crates and a stuck door are noticed.

Other checks: [`tools/check/anim`](../tools/check/anim/README.md) for animations, [`tools/check/captures`](../tools/check/captures/README.md) for pictures beside the artifact, [`tools/check/coverage`](../tools/check/coverage/README.md) for what has no test.

## Every ship, on the real server

    cargo test -p tl-bots --test fleet

One player borrows each of the 22 ships from the real server (`--preview ships`, then `/ship NAME`), opens the way in, walks to every seat, takes off, flies, lands and walks back to the ground, using only what a client can send. `FLEET="wren tern" cargo test -p tl-bots --test fleet -- --nocapture` tries only those and says where a walk got stuck.

For the same ships in the game itself, start it with `--preview=ships --fleet=FOLDER`: it looks at each one from its door, from the pilot's seat, in the air and inside, and saves pictures. With `--headless` it saves none and takes five minutes.
