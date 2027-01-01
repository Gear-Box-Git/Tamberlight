# Tamberlight server

One program that runs a world for you and your friends. It needs no graphics card and no account.

## Run it

```
tamberlight-server --save my-world
```

Keep the `data` folder beside the program. It prints `LISTENING port=28250 identity=...` when it is ready. Stop it with Ctrl+C: it saves first, and players' games wait for it to come back.

| Option | Meaning | Default |
|---|---|---|
| `--save FOLDER` | Where the world is kept | `tamberlight-world` |
| `--port N` | UDP port; 0 picks a free one | 28250 |
| `--bind ADDRESS` | Network address to listen on | 0.0.0.0 |
| `--players N` | Most players at once | 4 |
| `--shards N` | Copies of the star system to run, each for `--players` players, see [SCALE.md](SCALE.md) | 1 |
| `--history-days N` | Days that every trade is kept in detail. Older ones become daily totals for each player, so that the save stays small. 0 keeps everything | 30 |
| `--start WHERE` | Where new players begin: `hall`, Corrin's arrivals hall, where they choose a first job and its ship. All others give them a Tern at once: `flat`, beside the hangar, `seat`, the pilot's, or `vantry:EAST,SOUTH`, metres from the middle of that town, for trying things there | `hall` |
| `--preview NAME` | Switch on an unfinished feature, see [FEATURES.md](FEATURES.md) | none |
| `--data FOLDER` | The game's data folder | beside the program |
| `--with-parent` | Stop when standard input closes | off |

For friends outside your home network, forward the **UDP** port on your router to this computer.

## The save folder

- `world.tlsave` holds everything. Copy it only while the server is stopped.
- It says how much money and how many things came to and went from each owner on each day (table `day_total`), and for the last 30 days every single change (`tx` and `entry`). Balances and items never depend on either. A save opened by a newer server can't be opened by an older one again.
- `world-2.tlsave` and so on are the other copies made with `--shards`. Every player is in exactly one of these files, so copy or restore them all together.
- `server.key` is how players' games recognise this server. Keep it secret and keep it with the save. If it is lost, players are warned that the server has changed.

Only one server can use a folder at a time. If the server is killed, money, items and jobs are exactly as they were; a ship in flight can go back by up to ten seconds.

## From the source

```
cargo run --release -p tl-server -- --data data --save my-world
```

`src/game.rs` is the world with no network in it, `src/host.rs` puts it online, and `crates/tl-sim` is the part of a tick that the client runs too.

Who sees what is decided in one place, `src/sight.rs`. [SCALE.md](SCALE.md) has the load test and its numbers.

## Package

```
python crates/tl-server/package.py
```

This builds `build/tamberlight-server-<system>.zip` with the program, its data, a start file and [the guide for players](SELF-HOSTING.md). It then unzips it into an empty folder, starts it, stops it and starts it again.

## What works so far

Players start in Corrin's arrivals hall and choose a first job, which comes with a small ship. They see each other, talk, take jobs, call towers, burn to Oru and land at Vantry. They can walk through the ship, the hangar and the town, use doors, lifts and seats, and carry crates. Whoever leaves comes back where they were, also after a restart.

They can also climb ladders, and go outside in space through the airlock and back.

Not in yet: crates and other people as things you bump into, and ships hitting each other.
