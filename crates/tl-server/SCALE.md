# How many players

The goal is 500 on one server and in one space battle, and about 100 in one hall. A tick has 33 ms.

## Measure

```
cargo build --release -p tl-server --bins --example load
target/release/examples/load game battle 500     # the world alone, no network
target/release/examples/load net battle 500 10   # the real program and 500 real clients
```

Scenes are `battle` (everyone's ship within 5 km), `fight` (the same with every gun firing), `close` (a fight within 500 m), `hall` (everyone on foot on one pad), `stand` (the same with three in four standing still), `spread` (groups of ten far apart), `join`, and two fights on foot with everybody firing: `gunfight` on one pad, `indoors` in one Corrin hangar with automatic guns, and `squads` in groups of twenty kilometres apart. `raiders` is `fight` with one computer-run raider for every five players, and only with `game`.

With `net`, `TL_SERVER=path` runs another build of the server, to compare. `TL_LINE=150,3` puts everybody on a bad line, here 150 ms each way with 3% lost, and `TL_SHARDS=2` runs that many copies.

`tests/crowds.rs` fails if 50 in one battle, or with `--release` 500, no longer keep time.

## Numbers so far

31 December 2026, in one shared 4-core cloud container. Everyone flies or walks all the time. There are no computer-run ships, and no saving in the first table. Trade, outposts and the rest were not on yet.

| The world alone, mean ms a tick | Before | After |
|---|---|---|
| 500 in one battle | 40.6 | 8.6 |
| 500 in groups of ten | 15.0 | 3.8 |
| 100 on foot in one place at Vantry, with walls hiding people | 14.0 | 6.7 |

| 500 real connections in one battle | Before | After |
|---|---|---|
| Ticks a second (30 wanted) | 17.2 | 29.7 to 30.0 |
| Processors used by the server | 1.4 | 1.1 |
| Sent to each player, from the world-alone test | 1,014 kbit/s | 497 kbit/s |

The clients ran on the same four cores as the server, over a connection inside the computer. So these say the program can keep up. They do not say that a real network card, a home line or 500 people behaving like people can.

With ship combat on and everybody holding the trigger, 500 connections still get 30 ticks a second, for 1.4 processors. Combat news comes to about 54 kbit/s and 74 shots a second for each player. That battle makes about 1,100 shots a second; `hear.rs` tells each player only of those near them, at them or by them, and a few of the rest.

Saving 500 ships and players takes 4.4 ms, 6.4 at worst, on this container's disk. It happens every ten seconds. The disk's part of it is done by a second thread (`tl_ledger::Behind`), so a disk that takes seconds holds nobody up: see `tests/cluster.rs` and, with the real program, `tests/online.rs`.

`load long close 22 36000` plays ten hours as fast as it can. On the combat branch, before it was merged, 22 fighting ships held 21.5 MB at the start, 22.1 after an hour and 22.4 at the end. That run has no network, jobs or trading.

## With everything that is on today

2 January 2027, the same kind of container. Trade, outposts, bases, friends, residents and ship combat are on, as in every online world, and everybody fires.

| The world alone, ms a tick | Mean | Slowest in a hundred |
|---|---|---|
| 50 in one battle | 1.8 | 2.8 |
| 500 in one battle | 14.4 | 25.6 |
| 500 in one battle with 100 raiders | 25.5 | 40 |
| The same raiders, before | 48.9 | 211 |
| 500 joined and sitting in their ships | 19.7 | 25.4 |

| Real connections | Ticks a second (30 wanted) | Processors | Server's memory |
|---|---|---|---|
| 500 in one battle | 30.0 | 1.5 | 194 MB |
| 500 who all join within seconds | 30.0 | 2.0 | 168 MB |
| 100 in one battle, 150 ms each way and 3% lost | 30.0 | 0.4 | 127 MB |

Nobody was dropped. The battle with 100 raiders has a late tick now and then, and was not run over real connections.

What was slow, and is not now:

- Somebody new took 135 ms to let in, because every spot of the floor was tried for them. Which spots are clear is remembered for each hall (`begin.rs`), so 500 at once no longer stop the world. The program lets people in for at most 10 ms of a tick, and the others wait their turn (`Queue` in `host.rs`).
- Every raider asked about every ship and every other raider, all in the same tick. What does not depend on who asks is worked out once, and looking out for each other is shared between processors.
- Whoever holds a post on land thought and walked with no player near. They rest until one is within 700 m (`rest_or_rouse` in `fight/npc.rs`). One player alone costs 0.4 ms a tick, and cost 1.3 before.

## Fights on foot

The world alone with `--preview fight`, everybody firing, on 31 December 2026 in the same container. These made the difference: wind over land is remembered for a few metres round, a crime needs only one witness so the search stops at the first, from 32 people on, walking and looking are shared between all processors, ships and walls too far away to matter are ruled out by distance, bullets only look at people near their path, all their walls are asked about on all processors, and in a crowd whatever stands still goes in one snapshot of three.

In a crowd each player hears every tick of the nearest 8 shots, any that pass within 3 m, and about 2 of the rest in turn. Reloads and hits go the same way.

| Mean ms a tick | Before | After |
|---|---|---|
| 100 on one pad | 24 | 5 |
| 100 in one hangar, automatic guns | not measured | 5.4 |
| 500 in groups of twenty | 62 | 12 |
| 300 on one pad | not measured | 15 |
| 400 on one pad | not measured | 23 |
| 500 on one pad | over 250 | 28, and 38 for the slowest in a hundred |
| 500 on one pad, walking and not fighting | not measured | 23 |

So 100 in one hall and 500 in groups have plenty of room. 500 all shooting on one pad fit on average, with some late ticks.

Measured again on 2 January 2027 with everything on, the world alone: 500 on one pad take 25 ms (36 for the slowest in a hundred) and 100 take 5.3. For a while it was 41 and 7.8, because every look asked about the walls of all outposts on the moon. They are kept in groups within groups now (`walls.rs`). Over real connections the same 500 get 18 ticks a second, and got 13 before, with the pretend players on the same four cores. So 500 in one firefight on one pad are still too many for a machine like this.

Over real connections, with the pretend players on the same four cores:

| | Ticks a second (30 wanted) | Processors | Server's memory |
|---|---|---|---|
| 100 shooting on one pad | 29.8 | 0.7 | 44 MB |
| 100 shooting in one hangar | 30 | 0.4 | 43 MB |
| 500 shooting in groups of twenty | 30 | 1.5 | 83 MB |
| 300 shooting on one pad | 30 | 1.7 | 86 MB |
| 400 shooting on one pad | 21 | 1.9 | not noted |
| 500 walking on one pad | 25 | 2.1 | 89 MB |
| 500 shooting on one pad | 15 | 1.9 | 197 MB |

Nobody was dropped in any of them. From 400 on one pad the pretend players need more than the other two cores, so a real server would do better. Each player on a packed pad is sent about 300 kbit/s of who is where, and about 240 if three in four stand still.

## Everything on, for a long time

`cargo run --release -p tl-server --example soak -- 500 40` plays 40 minutes with every unfinished feature on. A fifth trade, craft, take jobs and form parties, a fifth fight in ships, a fifth fight on foot in groups of twenty, a fifth walk about Vantry asking after stories, and the rest fly. It prints memory, the save's size, tick times and traffic as it goes.

| 500 players, two minutes | Middle of all ticks | Slowest in a hundred | Slowest |
|---|---|---|---|
| Before crowds on foot were made cheap | 28 ms | 40 to 48 ms | not noted |
| Now, with ships flown side by side | 18 ms | 27 to 32 ms | 61 ms |

Twenty minutes of it on 2 January 2027, 500 players:

| Minute | Middle of all ticks | Slowest in a hundred | Memory of game and players | Save |
|---|---|---|---|---|
| 1 | 16.5 ms | 26 ms | 175 MB | 11.0 MB |
| 10 | 19.8 ms | 31 ms | 175 MB | 15.1 MB |
| 20 | 21.8 ms | 33 ms | 186 MB | 19.8 MB |

The slowest single tick took 139 ms. Ticks get slower as time goes by. In 90 looks at what the server was doing early and 90 late, the time had gone to walking and to looking out over more people in the open, rather than to lists that grow: the pretend players leave their ships and spread over the land. Hours at this load are not shown to work yet.

A tick may take 33 ms. Each player is sent about 245 kbit/s of who is where and 18 kbit/s of news. The first tick after all 500 join at the same moment takes about half a second.

The 5,000 simulated residents (`residents.rs`) are part of this. Working out where all of them are takes 0.4 ms, once a minute. Players near a town are told who stands there when it changes, and nothing in the snapshots.

- Traffic and the server's own memory hold steady. Memory shown by the program does grow, because the pretend players remember the lists of orders and contracts they are sent.
- The save grew by about 0.35 MB a minute, some 350 bytes for each transaction, with 500 players who each do something every three seconds. After 30 days (`--history-days`) a transaction gives up its entries for daily totals of each owner, and about 70 bytes of it stay for good: its id, so that nothing is ever paid twice, and a digest of what it moved. Two rows for each item that ever was stay for good too.
- `-- 500 4 16` runs the clock through 16 days in four minutes and keeps one of them. Of 14,680 transactions it kept 1,146 entries, where the same run without it had 13,308 entries for 5,727 transactions.

## Still to be shown on a real server machine

- 500 clients on other computers, over the internet. At 497 kbit/s each that is about 250 Mbit/s leaving the server.
- Hours at full load, for memory and the slowest ticks.

## How it stays cheap

- Everything in sight is listed once a tick, and its place and its bytes on the wire are worked out once for everybody.
- The nearest 50 things are always sent at full rate. Everything further shares about 30 places in each snapshot, so in a crowd of 500 the far ones come about once a second.
- Turning and speed are rounded to what can be seen, which saves about a quarter of the bytes. Each player still gets the exact state of what they control.
- `World` remembers where bodies are within a tick.

## What is never sent

People and crates inside a shut ship, except the pilot from within 200 m. Ships behind a moon. People in another copy of a full hall (`copies.rs`). Things added with `Sight::add_hidden`, except to those who found them. People and crates behind the walls and shut doors of a building, by the `opaque` lists in the place files (`walls.rs`).

Walls err towards showing: someone is hidden only if no step, jump or lean by either of them in the next moment could bring them into view. At Vantry, of random pairs with a wall between them, about 6 in 10 are hidden, and none of 2,900 pairs in plain view.

## Several servers

`crates/tl-match` decides which shard each player goes to, reunites groups, opens copies of crowded halls, and refuses to let anyone change shard, or log out and back in, to escape a fight, stolen cargo or a bounty.

Each server has its own save. `Game::pack` and `Game::unpack` (`travel.rs`) take a group out of one and put it into another, with their credits, ships, cargo, jobs and places. `tl_ledger::parcel` makes sure that a crash on either side at any point loses and doubles nothing. Players can only go while their ships stand on the ground, and those who are on a job together or have a deal between them go together.

`Cluster` (`cluster.rs`) runs several shards in one program, each on its own thread and all on the same tick. It asks `tl-match` where to put whoever joins, moves them and theirs there, brings a group together for its leader, and finishes any move that a stop cut short.

`--shards 2` runs two copies behind one address (`host.rs`), each with its own save. Copies made earlier are opened even without the option, because people's ships are in them. Tested with two real players who are moved, with their ships, when they connect. With two copies for 250 each and 500 real connections joining at once, both kept 29.7 ticks a second. 450 got in and 50 were told it is full, because a tenth of the places are kept for friends of those inside.

Friends, parties and companies are one for all copies. The first copy keeps them, with the companies' banks (`HUB`), and the others follow it in memory (`together.rs`, `tl_social::Copied`). Somebody in another copy is online, hears the party's chat and is shown as being in another copy, without a place. Money for a company goes between the saves as a parcel; what a stop leaves in the wrong one is sent on within ten seconds of the next start.

Whoever comes back is put with their group, then friends, company and past contacts, and not with people they blocked. In the menu, a party's leader has "Bring everyone together". Whoever is fetched connects again by themselves. Somebody who was in a fight in the last five minutes, has a record with the law or is in prison stays where they are, and so does anyone who flies, is a guest in a ship, carries a crate, or has a base, a trade or work there to finish. The leader is told who and why.

`tests/together.rs` has all this with no network, with disks that fail at every step of a payment. `online.rs` has a party fetched over a real connection. Neither was measured with full copies.

Still missing:

- One program can only fill one machine. Copies on several machines would need the client to be sent from one address to another.
- The game does not mark goods as stolen yet, so `held` can only keep a thief who was fighting or was reported. `tl-match` is ready for it (`Why::StolenCargo`).
- A player who has a base cannot move at all, so their friends have to come to them.

Single player has one copy and uses none of this.

What two copies do is in two files, so a copy must wait with `Game::flush` for what it builds on to be on the other's disk (`Cluster::hand_over`, paying into a company). On a slow disk that wait is felt by everyone. It only happens when somebody moves or money does.

A feature that saves its own records about a player must add their kind to one of the lists at the top of `travel.rs`, or refuse to leave in `Game::may_leave`. `tests/moving.rs` moves a player with every preview on.
