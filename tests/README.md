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

`.github/workflows/long-tests.yml` runs both of these every night, and a count of what 13 fixed views draw, and from its page on GitHub at any time. The crowd test also runs after a landing that changes how ships or people move, and the count after one that changes `client/`, each at most every four hours. Such a run has the name of the one test it was for, and says nothing about the others. When one of these, the nightly build or the checks on `main` fails, an issue with the label `failing` opens for that job, and closes when the job passes again.

**`crowds.rs`: many players at once.** 50 ships fight in one spot and the server has to keep time, and 500 with `--release`. Thirty players with a crate each lose their lines, meet a full server and taken pads, get stuck, give up and have the server killed under them, and every credit and crate is counted after each.

**`delivery.rs`: the stand-in.** Jobs, money and crates are the game's own (`tl-jobs`, `tl-ledger`, `data/jobs`), kept in the ledger's in-memory storage. The server around them is a grey box, so that storage can fail at any save. A pass says nothing about the real server, flight or places.

`tests/makers.rs` has bots refine at Corrin Ring, and claim and build bases on Oru, while lines drop and the server is killed every 47 s. They start where they work: nobody flies there.

`tests/trip.rs` flies the Tern from Corrin Ring to Vantry with the real flight model and world, and lands it with dead engines around the town.

`tests/walk.rs` animates a bot's real walk for three bodies and looks for sliding or sinking feet, joints that jump and backwards steps.

`tests/previews.rs` plays the real game with each preview on alone, then all of them, then a test world. Seeded players send every kind of request, sensible and not, over bad lines, while the server is killed and reopened with previews off and on. The books must balance and nothing may crash. `SEEDS` and `TURNS` make it longer.

`tests/explore.rs` walks, jumps, climbs and crouches a careless beginner to every spot they can reach at Corrin, at Vantry and in the Tern, and fails on any they cannot get back from. It also uses every door and lift while someone stands in it. Reported faults are listed at `HANGAR` and `VANTRY`; take them out as they are mended. Its surveys do the same for places and ships that are not in the game yet.

`tests/scramble.rs` lets six players at once sprint, jump, leap, crouch and climb at random through every ship, parked and in flight, and every building, while doors, ramps and lifts move round them. Nobody may pass through a wall or a shut hull, be caught in something solid, fall for long or get stuck, and every lift must carry its riders there and back. `SCRAMBLE=tern SECS=300 SEED=2 cargo test --release -p tl-bots --test scramble survey -- --ignored --nocapture` looks longer at one place; with `SHIFT=0.5` the walls are moved, to see that the checks notice.

`tests/fortune.rs` plays a new account from nothing to its first ship: jobs, pay, the ship seller, and the new ship home again. It also flies every ship for sale from Corrin to Vantry and back, by hand and with "Land for me", and counts a ship that slides on to its pad as landed.

`tests/abuse.rs` lets two to four players loose at random on the same doors, lifts, ramps, seats, crates and tows, with requests sent twice, lines that drop, a server that is killed and a disk that fails. After each act the books must balance, every crate must be in one place, and in the end everyone must be able to walk off. `SEEDS=100..900 cargo test --release -p tl-bots --test abuse riot` runs others.

`tests/nonsense.rs` starts the real server program, on this computer only, and talks to it as a broken or rude client would: numbers that are no numbers, half messages, floods, silent crowds, odd names. An honest player must not notice, and the save must be right afterwards. It also checks that a server that cannot start says why. The longer half is ignored, for the nightly run.

Planted bugs (`stand_in::Bug`) prove that double pay, silent pay, copied crates, lost crates and a stuck door are noticed.

Other checks: [`tools/check/solid`](../tools/check/solid/README.md) for things seen but not solid and the other way round, [`tools/check/anim`](../tools/check/anim/README.md) for animations, [`tools/check/captures`](../tools/check/captures/README.md) for pictures beside the artifact, [`tools/check/coverage`](../tools/check/coverage/README.md) for what has no test.

## Every ship, on the real server

    cargo test -p tl-bots --test fleet

One player borrows each of the 22 ships from the real server (`--preview ships`, then `/ship NAME`), opens the way in, walks to every seat, takes off, flies, lands and walks back to the ground, using only what a client can send. `FLEET="wren tern" cargo test -p tl-bots --test fleet -- --nocapture` tries only those and says where a walk got stuck.

For the same ships in the game itself, start it with `--preview=ships --fleet=FOLDER`: it looks at each one from its door, from the pilot's seat, in the air and inside, and saves pictures. With `--headless` it saves none and takes five minutes.
