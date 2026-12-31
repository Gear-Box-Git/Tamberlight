# Tests by playing

Bots (`crates/tl-bots`) do jobs the way a player's client would.

    cargo test -p tl-bots --test delivery
    cargo run -p tl-bots -- --players 4 --jobs 20 --delay 200 --jitter 60 --loss 5 --cut-every 40 --seed 7

Delay and loss are each way. The same seed replays the same run.

**What a pass means today.** Jobs, money and crates are the game's own (`tl-jobs`, `tl-ledger`, `data/jobs`), kept in the ledger's in-memory storage. The server around them is a stand-in with grey-box walking and flying, because `tl-server` cannot host a whole delivery yet. So a pass says something about the job and money rules, and nothing about the real server, saving to disk, flight or places.

`tests/server.rs` runs four bots on the real server's game: job, tower, leaving Corrin, descent and landing, with cut lines and a killed server. It has no real network or save file, and the ship is moved to Oru by hand because the server cannot plot a burn yet.

`tests/makers.rs` has bots refine at Corrin Ring, and claim and build bases on Oru, while lines drop and the server is killed every 47 s. They start where they work: nobody flies there.

`tests/trip.rs` flies the Tern from Corrin Ring to Vantry with the real flight model and world. One of its tests is a known fault, ignored with its issue number: run it with `-- --include-ignored`.

`tests/trip.rs` flies the Tern from Corrin Ring to Vantry with the real flight model and world. One of its tests is a known fault, ignored with its issue number: run it with `-- --include-ignored`.

Planted bugs (`stand_in::Bug`) prove that double pay, silent pay, copied crates, lost crates and a stuck door are noticed.

Other checks: [`tools/check/anim`](../tools/check/anim/README.md) for animations, [`tools/check/captures`](../tools/check/captures/README.md) for pictures beside the artifact, [`tools/check/coverage`](../tools/check/coverage/README.md) for what has no test.
