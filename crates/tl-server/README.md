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
| `--data FOLDER` | The game's data folder | beside the program |
| `--with-parent` | Stop when standard input closes | off |

For friends outside your home network, forward the **UDP** port on your router to this computer.

## The save folder

- `world.tlsave` holds everything. Copy it only while the server is stopped.
- `server.key` is how players' games recognise this server. Keep it secret and keep it with the save. If it is lost, players are warned that the server has changed.

Only one server can use a folder at a time. If the server is killed, money, items and jobs are exactly as they were; a ship in flight can go back by up to ten seconds.

## From the source

```
cargo run --release -p tl-server -- --data data --save my-world
```

`src/game.rs` is the world with no network in it, `src/host.rs` puts it online, and `crates/tl-sim` is the part of a tick that the client runs too.

## What works so far

Players join in their own Tern off Corrin Ring, fly, see each other, talk, call a tower, land at Vantry's pads and take jobs. Walking, doors, crates and solid walls are not in yet, so a delivery cannot be finished.
