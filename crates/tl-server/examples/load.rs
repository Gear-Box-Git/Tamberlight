//! How long a tick takes, and how much each player is sent, with many players.
//!
//! `cargo run --release -p tl-server --example load -- game battle 500 [seconds]`
//!
//! `game` runs the world alone in this process. `net` starts the real server program and connects
//! that many real clients to it on this computer, so both share its processors.
//! `TL_LINE=150,3` puts a bad line before each of them: milliseconds each way and per cent lost.
//! `TL_SHARDS=2` runs that many copies of the system, each for its part of the players.
//! `TL_SERVER` names another build of the server to compare with.
//! `save` times saves to disk, which happen every ten seconds.
//! `long` plays that many seconds of game time as fast as it can, saving to disk as the server does,
//! and says how much memory it holds as it goes. Every five minutes one player leaves and returns.
//! Scenes: `battle` is everyone's ship within 5 km, `fight` the same with every gun firing, `close`
//! a fight within 500 m, `raiders` (`game` only) the fight with a computer-run ship for every five players, `hall` everyone on foot on one pad at Vantry,
//! `stand` the same with three in four of them standing still, `gunfight` the same with
//! guns in hand and every trigger held, one in four of them level and the rest over people's heads,
//! `squads` the same in groups of twenty kilometres apart on Oru,
//! `indoors` the gunfight in a hangar at Corrin, where everybody has a gun that keeps firing,
//! `spread` groups of ten far apart, `join` just as they arrive.

use glam::{DQuat, DVec3};
use rand::{rngs::StdRng, Rng, SeedableRng};
use std::{
    collections::HashMap,
    io::{BufRead, BufReader},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    time::{Duration, Instant},
};
use tl_core::{fight::*, msg::*, ship::PilotInput, AccountId, EntityId, FrameId, Pose, Tick, TxId, SNAPSHOT_HZ, TICK_HZ};
use tl_jobs::Content;
use tl_ledger::{MemoryStorage, Storage};
use tl_net::{badlink::{BadLink, Quality}, Client, ClientEvent, ConnectOptions, Identity, InputClock};
use tl_combat::Tell;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_world::body;

fn data() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}

fn open<S: Storage>(store: S) -> Game<S> {
    // Raiders fly the others.
    let ships = ["tern", "stray", "pick", "wren", "stoat", "magpie", "drudge"].map(|m| (m.to_string(), tl_sim::cabin::ship_spec(m).unwrap().clone())).into();
    tl_world::set_outposts(true);
    let mut game = Game::open(store, Content::load(&data()).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    game.market = Some(tl_market::MarketSpec::standard());
    game.data = Some(data());
    game.social = Some(tl_social::Rules::load(&data()).unwrap());
    // What every world has.
    Preview::OPEN.iter().for_each(|p| game.turn_on(*p).unwrap());
    game
}

fn in_ball(rng: &mut StdRng, radius: f64) -> DVec3 {
    loop {
        let v = DVec3::new(rng.random_range(-1.0..1.0), rng.random_range(-1.0..1.0), rng.random_range(-1.0..1.0));
        if v.length_squared() < 1.0 {
            return v * radius;
        }
    }
}

fn arrange<S: Storage>(game: &mut Game<S>, scene: &str, who: &[AccountId]) {
    let mut rng = StdRng::seed_from_u64(7);
    let corrin = FrameId::Body(body::CORRIN);
    let mut group = DVec3::ZERO;
    for (i, a) in who.iter().enumerate() {
        let item = game.jobs().player(*a).unwrap().first_ship;
        let pos = match scene {
            "battle" | "fight" | "raiders" => DVec3::new(0.0, 0.0, -20_000.0) + in_ball(&mut rng, 5_000.0),
            "close" => DVec3::new(0.0, 0.0, -20_000.0) + in_ball(&mut rng, 500.0),
            "spread" => {
                if i % 10 == 0 {
                    group = in_ball(&mut rng, 5.0e6);
                }
                group + in_ball(&mut rng, 1_000.0)
            }
            "hall" | "stand" | "gunfight" => {
                // Standing in rows on pad 1 at Vantry, until there is a hall this big.
                let hub = tl_sim::scene().iter().find(|b| b.name == "vantry").unwrap();
                let (x, z) = (i % 10, i / 10);
                let pos = DVec3::new(x as f64 * 1.5 - 7.0, 0.05, z as f64 * 1.5 - 7.0);
                game.move_person(*a, hub.out(pos, DQuat::IDENTITY));
                continue;
            }
            "indoors" => {
                let hangar = tl_sim::scene().iter().find(|b| b.name == "corrin_hangar").unwrap();
                let pos = DVec3::new(-16.0 + (i % 20) as f64 * 1.6, 0.05, 14.0 + (i / 20) as f64 * 2.2);
                game.move_person(*a, hangar.out(pos, DQuat::IDENTITY));
                continue;
            }
            "squads" => {
                let world = tl_world::World::tamber();
                let up = tl_world::ground::direction((i / 20) as f64 * 2.0 - 25.0, 0.3);
                let (east, north) = tl_world::ground::compass(up);
                let r = world.body(body::ORU).unwrap().radius;
                let up = (up * r + east * (i % 5) as f64 * 6.0 + north * (i % 20 / 5) as f64 * 6.0).normalize();
                let ground = world.surface(body::ORU, up * r).unwrap().0;
                game.move_person(*a, Pose { frame: FrameId::Body(body::ORU), pos: up * (r + ground + 0.05), rot: DQuat::from_rotation_arc(DVec3::Y, up) });
                continue;
            }
            "join" => continue,
            _ => panic!("no scene is called {scene}"),
        };
        game.put_at_controls(*a).unwrap();
        let turn = DQuat::from_euler(glam::EulerRot::YXZ, rng.random_range(-3.0..3.0), rng.random_range(-1.0..1.0), 0.0);
        game.ship_mut(item).unwrap().pose = Pose { frame: corrin, pos, rot: turn };
    }
}

/// Whether everybody holds the trigger.
fn fights(scene: &str) -> bool {
    matches!(scene, "fight" | "close" | "raiders")
}

/// Whether everybody fires a gun in their hands.
fn guns(scene: &str) -> bool {
    matches!(scene, "gunfight" | "indoors" | "squads")
}

fn control(scene: &str, i: usize, tick: Tick) -> Control {
    let t = tick.0 as f64 / 30.0 + i as f64;
    if guns(scene) {
        // Let go now and then, as guns that fire once a pull need.
        let pitch = if i.is_multiple_of(4) { 0.0 } else { 0.6 };
        return Control::Foot(FootInput { yaw: (t * 0.3).sin() * 3.0, pitch, gun: GunHold::Aiming, trigger: (tick.0 + i as u64) % 8 < 4, ..Default::default() });
    }
    if scene == "hall" {
        let yaw = (t * 0.3).sin() * 3.0;
        return Control::Foot(FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() });
    }
    if scene == "stand" {
        return Control::Foot(FootInput { move_dir: if i.is_multiple_of(4) { DVec3::NEG_Z } else { DVec3::ZERO }, ..Default::default() });
    }
    let rotate = DVec3::new((t * 0.7).sin(), (t * 0.4).cos(), 0.0) * 0.5;
    let throttle = if (t * 0.2).sin() > 0.0 { 0.4 } else { 0.0 };
    Control::Pilot(PilotInput { throttle, rotate, aim: DVec3::NEG_Z, trigger: u8::from(fights(scene)), seen: 4, ..Default::default() })
}

/// Full power to the guns.
fn ready() -> Action {
    Action::Combat(tl_combat::encode(&tl_combat::Ask::Order(tl_systems::Order::Preset(tl_systems::Preset::Fight))))
}

fn show(what: &str, mut ms: Vec<f64>) {
    if ms.is_empty() {
        return;
    }
    ms.sort_by(f64::total_cmp);
    let at = |q: f64| ms[((ms.len() - 1) as f64 * q) as usize];
    println!("  {what:<10} mean {:8.2} ms   middle {:8.2}   99% {:8.2}   worst {:8.2}", ms.iter().sum::<f64>() / ms.len() as f64, at(0.5), at(0.99), at(1.0));
}

/// What a player asks for in a gunfight: a gun, and a full one every few seconds.
fn arm(i: usize, tick: u64, fast: bool) -> Option<Action> {
    match (tick + i as u64) % 150 {
        0 => Some(Action::Fight(FightAction::Reload { round: RoundKind::default() })),
        75 if !fast => Some(Action::Fight(FightAction::Draw { gun: Some(0) })),
        _ => None,
    }
}

/// A new world with everybody in place and in view of each other.
fn begin_scene(scene: &str, who: &[AccountId]) -> Game<MemoryStorage> {
    let mut game = open(MemoryStorage::new());
    if guns(scene) {
        // Whoever joins gets their first gun.
        game.turn_on(Preview::Fight).unwrap();
    }
    for a in who {
        game.join(*a, "Someone").unwrap();
    }
    arrange(&mut game, scene, who);
    if fights(scene) {
        game.turn_on(Preview::Combat).unwrap();
        game.step(|_, _| Control::None);
        for (i, a) in who.iter().enumerate() {
            game.request(*a, TxId(i as u128), ready()).unwrap();
        }
    }
    if scene == "raiders" {
        let world = tl_world::World::tamber();
        let mut rng = StdRng::seed_from_u64(11);
        for i in 0..who.len() / 5 {
            let at = Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 0.0, -20_000.0) + in_ball(&mut rng, 5_000.0), rot: DQuat::IDENTITY };
            let mut next = 1_000_000 + i as u64 * 10;
            let kind = ["scrap", "digger", "wren", "stoat", "magpie", "drudge"][i % 6];
            let mut id = || { next += 1; EntityId(next) };
            game.combat_mut().unwrap().raider(&world, kind, &at, Default::default(), &mut id).unwrap();
        }
    }
    if guns(scene) {
        game.step(|_, _| Control::None);
        for (i, a) in who.iter().enumerate() {
            game.request(*a, TxId(i as u128), arm(0, 75, false).unwrap()).unwrap();
        }
        if scene == "indoors" {
            game.with_fight(|f, _| who.iter().for_each(|a| f.arm_for_test(*a, "dray_steward")));
        }
    }
    let index: HashMap<_, _> = who.iter().enumerate().map(|(i, a)| (*a, i)).collect();
    // Coming into view is a one-off.
    for _ in 0..6 {
        game.step(|a, t| control(scene, index[&a], t));
    }
    game.take_out();
    game
}

fn alone(scene: &str, players: usize, seconds: f64) {
    let who: Vec<_> = (0..players).map(|i| AccountId(1000 + i as u128)).collect();
    let index: HashMap<_, _> = who.iter().enumerate().map(|(i, a)| (*a, i)).collect();
    let start = Instant::now();
    let mut game = begin_scene(scene, &who);
    println!("  setting up {:.2} ms each", start.elapsed().as_secs_f64() * 1000.0 / players as f64);
    let (mut steps, mut snaps, mut whole, mut voices) = (vec![], vec![], vec![], vec![]);
    let (mut bytes, mut packets, mut seen, mut events) = (0, 0, 0, 0);
    let mut told = 0;
    let (mut bursts, mut deaths, mut refused) = (0, 0, 0);
    let begin = Instant::now();
    while begin.elapsed().as_secs_f64() < seconds || steps.len() < 30 {
        if steps.len() % 450 == 449 {
            // Played this fast, a scene soon drifts apart. Every 15 seconds it starts afresh.
            game = begin_scene(scene, &who);
        }
        let t0 = Instant::now();
        if guns(scene) {
            for (i, a) in who.iter().enumerate() {
                if let Some(ask) = arm(i, game.tick().0, scene == "indoors") {
                    refused += u32::from(game.request(*a, TxId(rand::random()), ask).is_err());
                }
            }
        }
        game.step(|a, t| control(scene, index[&a], t));
        let out = game.take_out();
        let step = t0.elapsed();
        for (_, m) in out {
            events += 1;
            match &m {
                ToClient::Combat(b) => told += b.len(),
                ToClient::Event(GameEvent::Fight(e)) => {
                    told += postcard::to_stdvec(&m).unwrap().len();
                    bursts += u32::from(matches!(e, FightEvent::Shots { .. }));
                    deaths += u32::from(matches!(e, FightEvent::Died { .. }));
                }
                _ => {}
            }
        }
        steps.push(step.as_secs_f64() * 1000.0);
        let mut snap_time = Duration::ZERO;
        if game.tick().0.is_multiple_of(u64::from(TICK_HZ / SNAPSHOT_HZ)) {
            let t = Instant::now();
            let packed = game.sight().encode();
            for (a, picked) in who.iter().zip(game.picked(&who)) {
                let (head, own) = game.own_view(*a).unwrap();
                let things: Vec<_> = picked.into_iter().filter_map(|i| packed[i].as_ref()).collect();
                let own = own.map(|o| o.to_bytes());
                let (n, size) = tl_net::packed_size(&head, &things, own.as_deref(), 1_150);
                seen += things.len();
                packets += n;
                bytes += size;
            }
            snap_time = t.elapsed();
            snaps.push(snap_time.as_secs_f64() * 1000.0);
        }
        if game.tick().0.is_multiple_of(tl_server::host::HEARING_EVERY) {
            let t = Instant::now();
            std::hint::black_box(game.hearing(&who[..players.min(30)]));
            voices.push(t.elapsed().as_secs_f64() * 1000.0);
        }
        whole.push((step + snap_time).as_secs_f64() * 1000.0);
    }
    let ticks = steps.len() as f64;
    let sent = snaps.len() as f64 * players as f64;
    show("step", steps);
    show("snapshots", snaps);
    show("whole tick", whole);
    show("30 speak", voices);
    println!("  each player: {:.0} things and {:.1} packets a snapshot, {:.0} kbit/s, {:.1} messages/s, {:.0} kbit/s of combat", seen as f64 / sent, packets as f64 / sent, bytes as f64 / sent * f64::from(SNAPSHOT_HZ) * 8.0 / 1000.0, events as f64 / ticks / players as f64 * 30.0, told as f64 / ticks / players as f64 * 30.0 * 8.0 / 1000.0);
    if guns(scene) {
        println!("  {:.1} bundles of shots each a second, {deaths} deaths, {refused} asks refused, in {:.0} s of play", f64::from(bursts) / ticks / players as f64 * 30.0, ticks / 30.0);
    }
}

/// How long a save holds up the world, on this computer's disk.
fn saving(scene: &str, players: usize) {
    let folder = std::env::temp_dir().join(format!("tl-load-{:016x}", rand::random::<u64>()));
    std::fs::create_dir_all(&folder).unwrap();
    let mut game = open(tl_store::SqliteStore::open(folder.join("world.tlsave")).unwrap());
    let who: Vec<_> = (0..players).map(|i| AccountId(1000 + i as u128)).collect();
    for a in &who {
        game.join(*a, "Someone").unwrap();
    }
    arrange(&mut game, scene, &who);
    let saves = (0..30).map(|_| {
        game.step(|_, t| control(scene, 0, t));
        let t = Instant::now();
        game.save();
        t.elapsed().as_secs_f64() * 1000.0
    });
    show("save", saves.collect());
    let _ = std::fs::remove_dir_all(folder);
}

fn memory_mb(pid: &str) -> f64 {
    let statm = std::fs::read_to_string(format!("/proc/{pid}/statm")).unwrap_or_default();
    statm.split(' ').nth(1).and_then(|v| v.parse::<f64>().ok()).unwrap_or(0.0) * 4096.0 / 1.0e6
}

fn long(scene: &str, players: usize, seconds: f64) {
    let folder = std::env::temp_dir().join(format!("tl-load-{:016x}", rand::random::<u64>()));
    std::fs::create_dir_all(&folder).unwrap();
    let mut game = open(tl_store::SqliteStore::open(folder.join("world.tlsave")).unwrap());
    let who: Vec<_> = (0..players).map(|i| AccountId(1000 + i as u128)).collect();
    for a in &who {
        game.join(*a, "Someone").unwrap();
    }
    arrange(&mut game, scene, &who);
    if fights(scene) {
        game.turn_on(Preview::Combat).unwrap();
    }
    let ticks = (seconds * f64::from(TICK_HZ)) as usize;
    // Room for everything now, so that measuring does not grow.
    let (mut plain, mut saves) = (Vec::with_capacity(ticks), Vec::with_capacity(ticks / 100));
    plain.resize(ticks, 0.0);
    plain.clear();
    for n in 0..ticks {
        if n % (ticks / 10).max(1) == 0 {
            println!("  after {:6.2} hours of play {:7.1} MB", n as f64 / 108_000.0, memory_mb("self"));
        }
        let one = who[(n / 9_000) % players];
        match n % 9_000 {
            4_000 => game.quit(one),
            4_300 => drop(game.join(one, "Someone").unwrap()),
            _ => {}
        }
        let t = Instant::now();
        game.step(|_, t| control(scene, 0, t));
        drop(game.take_out());
        let ms = t.elapsed().as_secs_f64() * 1000.0;
        if game.tick().0.is_multiple_of(300) { saves.push(ms) } else { plain.push(ms) }
    }
    println!("  at the end               {:7.1} MB", memory_mb("self"));
    show("step", plain);
    show("with save", saves);
    let _ = std::fs::remove_dir_all(folder);
}

fn cpu_seconds(pid: u32) -> f64 {
    let stat = std::fs::read_to_string(format!("/proc/{pid}/stat")).unwrap_or_default();
    let f: Vec<&str> = stat.rsplit(") ").next().unwrap_or("").split(' ').collect();
    let n = |i: usize| f.get(i).and_then(|v| v.parse::<f64>().ok()).unwrap_or(0.0);
    (n(11) + n(12)) / 100.0
}

fn online(scene: &str, players: usize, seconds: f64) {
    let folder = std::env::temp_dir().join(format!("tl-load-{:016x}", rand::random::<u64>()));
    std::fs::create_dir_all(&folder).unwrap();
    let ids: Vec<_> = (0..players).map(|_| Identity::generate().unwrap()).collect();
    {
        let mut game = open(tl_store::SqliteStore::open(folder.join("world.tlsave")).unwrap());
        let who: Vec<_> = ids.iter().map(|i| i.account()).collect();
        for a in &who {
            game.join(*a, "Someone").unwrap();
        }
        arrange(&mut game, scene, &who);
        game.save();
    }
    let beside = || std::env::current_exe().unwrap().parent().unwrap().parent().unwrap().join("tamberlight-server");
    let program = std::env::var_os("TL_SERVER").map_or_else(beside, PathBuf::from);
    let shards: usize = std::env::var("TL_SHARDS").map_or(1, |n| n.parse().expect("TL_SHARDS is a number"));
    let bad = std::env::var("TL_LINE").ok().map(|l| {
        let (ms, lost) = l.split_once(',').expect("TL_LINE is milliseconds,per cent");
        Quality::new(ms.parse::<u64>().unwrap() * 2, 30, lost.parse().unwrap())
    });
    let mut server = Command::new(program)
        .args(if fights(scene) { &["--preview", "combat"][..] } else if guns(scene) { &["--preview", "fight"][..] } else { &[] })
        .args(["--port", "0", "--bind", "127.0.0.1", "--with-parent", "--shards", &shards.to_string(), "--players", &players.div_ceil(shards).to_string(), "--save"])
        .arg(&folder)
        .arg("--data")
        .arg(data())
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .expect("build tamberlight-server with the same profile first");
    let mut line = String::new();
    let mut said = BufReader::new(server.stdout.take().unwrap());
    said.read_line(&mut line).unwrap();
    let port = line.strip_prefix("LISTENING port=").and_then(|l| l.split(' ').next()).unwrap().to_string();
    let address = format!("127.0.0.1:{port}");
    // One of these carries 50 players well.
    let lines: Vec<_> = bad.iter().flat_map(|q| (0..players.div_ceil(50)).map(|_| BadLink::start(address.parse().unwrap(), *q).unwrap())).collect();
    let mut clients = Vec::new();
    for (i, id) in ids.into_iter().enumerate() {
        let to = lines.get(i / 50).map_or(address.clone(), |l| l.addr().to_string());
        clients.push((Client::connect(ConnectOptions::new(to, "Someone", id)).unwrap(), None::<InputClock>));
        std::thread::sleep(Duration::from_millis(5));
    }
    let settle = Duration::from_secs_f64(5.0 + players as f64 / 50.0);
    let (start, mut last) = (Instant::now(), Instant::now());
    let mut counting: Option<(Instant, f64)> = None;
    let (mut lost, mut ended, mut things, mut first, mut newest) = (0, 0, 0u64, u64::MAX, 0);
    let mut heard = vec![0u64; players];
    let mut late = 0u64;
    let (mut told, mut shots, mut memory) = (0, 0, 0.0);
    loop {
        let dt = last.elapsed().as_secs_f64();
        last = Instant::now();
        for (i, (client, clock)) in clients.iter_mut().enumerate() {
            while let Some(e) = client.poll() {
                match e {
                    ClientEvent::Connected { tick, rtt, .. } => {
                        *clock = Some(InputClock::new(tick, rtt.as_secs_f64()));
                        if fights(scene) {
                            client.request(ready());
                        }
                    }
                    ClientEvent::Lost => {
                        lost += 1;
                        *clock = None;
                    }
                    ClientEvent::Ended(r) => {
                        ended += 1;
                        eprintln!("ended: {r:?}");
                    }
                    ClientEvent::Snapshot { snap, margin, own } => {
                        if let Some(c) = clock {
                            c.feedback(snap.tick, margin);
                        }
                        if counting.is_some() {
                            things += snap.entities.len() as u64;
                            first = first.min(snap.tick.0);
                            newest = newest.max(snap.tick.0);
                            heard[i] += u64::from(own.is_some());
                            late += u64::from(margin < 0);
                        }
                    }
                    ClientEvent::Message(ToClient::Combat(b)) if counting.is_some() => {
                        told += b.len();
                        shots += tl_combat::decode_all::<Tell>(&b).unwrap().iter().filter(|t| matches!(t, Tell::Fired(_))).count();
                    }
                    ClientEvent::Message(m) => {
                        if let (true, ToClient::Event(GameEvent::Fight(e))) = (counting.is_some(), &m) {
                            told += postcard::to_stdvec(&m).unwrap().len();
                            shots += usize::from(matches!(e, FightEvent::Shots { .. }));
                        }
                    }
                }
            }
            if let Some(c) = clock {
                for t in c.advance(dt) {
                    if let Some(ask) = arm(i, t.0, scene == "indoors").filter(|_| guns(scene)) {
                        client.request(ask);
                    }
                    client.send_input(InputFrame { tick: t, control: control(scene, i, t) });
                }
            }
        }
        match counting {
            None if start.elapsed() > settle => {
                memory = memory_mb(&server.id().to_string());
                counting = Some((Instant::now(), cpu_seconds(server.id())));
            }
            Some((since, cpu)) if since.elapsed().as_secs_f64() > seconds => {
                let secs = since.elapsed().as_secs_f64();
                let inside = clients.iter().filter(|c| c.1.is_some()).count();
                heard.sort_unstable();
                println!("  {inside} of {players} connected, {lost} dropped, {ended} ended");
                println!("  server ran {:.1} ticks a second (30 wanted) using {:.2} processors", (newest - first) as f64 / secs, (cpu_seconds(server.id()) - cpu) / secs);
                println!("  server holds {memory:.1} MB at the start and {:.1} MB at the end", memory_mb(&server.id().to_string()));
                println!("  own-state snapshots a second: middle {:.1}, worst player {:.1}; {late} came with late input", heard[players / 2] as f64 / secs, heard[0] as f64 / secs);
                if told > 0 {
                    println!("  each player: {:.0} kbit/s of combat, {:.0} shots a second", told as f64 * 0.008 / secs / players as f64, shots as f64 / secs / players as f64);
                }
                println!("  {:.0} things a second each", things as f64 / secs / players as f64);
                let ping = |c: &Client| c.stats().map_or(0.0, |s| s.rtt.as_secs_f64() * 1000.0);
                println!("  slowest connection answers in {:.0} ms", clients.iter().map(|c| ping(&c.0)).fold(0.0, f64::max));
                break;
            }
            _ => {}
        }
        std::thread::sleep(Duration::from_millis(5));
    }
    let _ = server.kill();
    let _ = server.wait();
    let _ = std::fs::remove_dir_all(folder);
    // Hundreds of clients saying goodbye one by one to nobody would take minutes.
    std::process::exit(0)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let word = |i: usize, or: &str| args.get(i).cloned().unwrap_or(or.into());
    let (mode, scene) = (word(0, "game"), word(1, "battle"));
    let players = word(2, "50").parse().expect("how many players");
    let seconds = word(3, "5").parse().expect("seconds");
    println!("{mode} {scene} {players}");
    if mode == "net" {
        assert!(scene != "raiders", "raiders are only put into the world alone");
        online(&scene, players, seconds);
    } else if mode == "long" {
        long(&scene, players, seconds);
    } else if mode == "save" {
        saving(&scene, players);
    } else {
        alone(&scene, players, seconds);
    }
}
