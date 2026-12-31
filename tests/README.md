# Tests by playing

Bots (`crates/tl-bots`) play the whole delivery the way a player's client would.

    cargo test -p tl-bots --test delivery
    cargo run -p tl-bots -- --players 4 --deliveries 100 --delay 200 --jitter 60 --loss 5 --cut-every 40 --seed 7

Delay and loss are each way. The same seed replays the same run.

**What a pass means today.** The bots play against a stand-in server in `tl-bots`, because `tl-server` cannot host a delivery yet. A pass shows that the bot, the bad line and the property checks work. It says nothing about the real server, flight model or models, so it ticks no box in `docs/REQUIREMENTS.md`.

Planted bugs (`stand_in::Bug`) prove that lost, copied and doubly paid property is noticed.

Other checks: [`tools/check/anim`](../tools/check/anim/README.md) for animations, [`tools/check/captures`](../tools/check/captures/README.md) for pictures beside the artifact, [`tools/check/coverage`](../tools/check/coverage/README.md) for what has no test.
