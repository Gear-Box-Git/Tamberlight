//! The real program with real clients.

use std::{
    io::{BufRead, BufReader},
    net::SocketAddr,
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    time::{Duration, Instant},
};
use tl_core::{msg::*, ship::PilotInput, AccountId, EntityId, Tick};
use tl_flight::{ShipSpec, ShipState};
use tl_net::{
    badlink::{BadLink, Quality},
    *,
};
use tl_sim::{ships_agree, step_ship, AllDoors, Own};
use tl_server::{preview::Preview, save::Kind};
use tl_world::World;

struct Folder(PathBuf);
impl Folder {
    fn new() -> Self {
        Self(std::env::temp_dir().join(format!("tl-server-{:016x}", rand::random::<u64>())))
    }
}
impl Drop for Folder {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

struct Program {
    child: Child,
    addr: SocketAddr,
    out: BufReader<std::process::ChildStdout>,
}

impl Program {
    fn start(folder: &Path, port: u16) -> Self {
        Self::start_with(folder, port, &[])
    }
    fn start_with(folder: &Path, port: u16, more: &[&str]) -> Self {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let mut child = Command::new(env!("CARGO_BIN_EXE_tamberlight-server"))
            .args(["--port", &port.to_string(), "--bind", "127.0.0.1", "--with-parent", "--start", "seat", "--save"])
            .arg(folder)
            .arg("--data")
            .arg(data)
            .args(more)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap();
        let mut out = BufReader::new(child.stdout.take().unwrap());
        let mut line = String::new();
        out.read_line(&mut line).unwrap();
        let port = line.strip_prefix("LISTENING port=").and_then(|l| l.split(' ').next()).unwrap_or_else(|| panic!("said {line:?}"));
        Self { addr: ([127, 0, 0, 1], port.parse().unwrap()).into(), child, out }
    }
    fn kill(mut self) {
        self.child.kill().unwrap();
        self.child.wait().unwrap();
    }
    /// Closes its standard input and waits for it to finish by itself.
    fn close(mut self) {
        drop(self.child.stdin.take());
        let mut rest = String::new();
        std::io::Read::read_to_string(&mut self.out, &mut rest).unwrap();
        assert!(self.child.wait().unwrap().success());
        assert_eq!(rest.trim(), "STOPPED");
    }
}

impl Drop for Program {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

/// A player who predicts their own ship just as the game does.
struct Player {
    client: Client,
    world: World,
    doors: AllDoors,
    spec: ShipSpec,
    clock: Option<InputClock>,
    ship: Option<(EntityId, Predictor<ShipState, PilotInput>)>,
    /// And whether each is a person.
    known: std::collections::HashMap<EntityId, bool>,
    /// Ships nobody owns, which come and go.
    civil: std::collections::HashSet<EntityId>,
    joins: u32,
    lost: u32,
    checked: u32,
    corrected: u32,
    worst: f64,
    flown: f64,
    /// Seconds spent at the controls.
    flying: f64,
    /// Guess with the wrong engine power, to show that corrections happen when they should.
    wrong: bool,
    /// When the last picture came, the longest wait for one, and how early the inputs then were.
    heard: Option<Instant>,
    silence: Duration,
    margin: i32,
    /// Number of each answer that came, and whether it was yes.
    answers: Vec<(u32, bool)>,
    balance: Option<i64>,
    offers: Vec<u64>,
    active: Vec<u64>,
    done: u32,
}

/// Saves a world in which these players' ships are already out in the open, well apart.
fn launch(folder: &Path, players: &[&Identity]) {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    std::fs::create_dir_all(folder).unwrap();
    let store = tl_store::SqliteStore::open(folder.join("world.tlsave")).unwrap();
    let ships = [("tern".to_string(), ShipSpec::tern())].into();
    let mut game = tl_server::game::Game::open(store, tl_jobs::Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = tl_server::game::Start::Seat;
    for (i, id) in players.iter().enumerate() {
        game.join(id.account(), "Someone").unwrap();
        let item = game.jobs().player(id.account()).unwrap().first_ship;
        let ship = game.ship_mut(item).unwrap();
        (ship.pose.pos, ship.pose.rot) = (glam::DVec3::new(60.0 * i as f64, 0.0, -1_500.0), glam::DQuat::IDENTITY);
    }
    game.save();
}

impl Player {
    /// Other pilots show only through their windscreens from near by, and the ships drift apart.
    fn sees_what_it_must(&self) {
        let people = self.known.values().filter(|person| **person).count();
        let theirs = self.known.keys().filter(|id| !self.civil.contains(id)).count();
        assert_eq!(theirs - people, 33, "four ships, 26 hangars, the hub, the wheel and the arrivals hall: {:?}", self.known);
        assert!((1..=4).contains(&people), "themselves and perhaps the others: {:?}", self.known);
    }

    fn new(addr: SocketAddr, name: &str, id: Identity) -> (Self, AccountId) {
        let account = id.account();
        let client = Client::connect(ConnectOptions::new(addr.to_string(), name, id)).unwrap();
        let p = Self {
            client,
            world: World::tamber(),
            doors: AllDoors::default(),
            spec: ShipSpec::tern(),
            clock: None,
            ship: None,
            known: Default::default(),
            civil: Default::default(),
            joins: 0,
            lost: 0,
            checked: 0,
            corrected: 0,
            worst: 0.0,
            flown: 0.0,
            flying: 0.0,
            wrong: false,
            heard: None,
            silence: Duration::ZERO,
            margin: 0,
            answers: vec![],
            balance: None,
            offers: vec![],
            active: vec![],
            done: 0,
        };
        (p, account)
    }

    fn frame(&mut self, dt: f64, fly: impl Fn(Tick) -> PilotInput) {
        while let Some(e) = self.client.poll() {
            match e {
                ClientEvent::Connected { tick, rtt, .. } => {
                    self.joins += 1;
                    self.clock = Some(InputClock::new(tick, rtt.as_secs_f64()));
                    self.ship = None;
                    self.known.clear();
                    self.civil.clear();
                }
                ClientEvent::Lost => {
                    self.lost += 1;
                    self.clock = None;
                }
                ClientEvent::Ended(r) => panic!("ended: {r:?}"),
                ClientEvent::Message(ToClient::Spawn { id, item, kind, .. }) => {
                    if item.is_none() && matches!(kind, EntityKind::Ship { .. }) {
                        self.civil.insert(id);
                    }
                    let person = matches!(kind, EntityKind::Person { .. });
                    assert!(self.known.insert(id, person).is_none(), "{id:?} appeared twice");
                }
                ClientEvent::Message(ToClient::Despawn { id }) => assert!(self.known.remove(&id).is_some(), "{id:?} was never here"),
                ClientEvent::Message(ToClient::Event(GameEvent::Jobs { balance, offers, active })) => {
                    self.balance = Some(balance);
                    self.offers = offers.iter().map(|o| o.id).collect();
                    self.active = active.iter().map(|o| o.id).collect();
                }
                ClientEvent::Message(ToClient::Reply { seq, result }) => {
                    self.done += u32::from(result.is_ok());
                    self.answers.push((seq, result.is_ok()));
                }
                ClientEvent::Message(_) => {}
                ClientEvent::Snapshot { snap, own, margin } => {
                    if let Some(last) = self.heard.replace(Instant::now()) {
                        self.silence = self.silence.max(last.elapsed());
                    }
                    self.margin = margin;
                    if let Some(c) = &mut self.clock {
                        c.feedback(snap.tick, margin);
                    }
                    let Some(Own::Ship { id, state, wick: None }) = own.and_then(|o| Own::from_bytes(&o)) else { continue };
                    let Some((_, me)) = self.ship.as_mut().filter(|(old, _)| *old == id) else {
                        self.ship = Some((id, Predictor::new(*state)));
                        continue;
                    };
                    let (world, spec, doors) = (&self.world, &self.spec, &self.doors);
                    let before = me.state().pose;
                    // Replayed ticks carry on from the snapshot's own.
                    let mut t = snap.tick;
                    let fix = me.correct(snap.tick, *state, ships_agree, |s, i| {
                        t.0 += 1;
                        step_ship(s, i, spec, world, doors, t);
                    });
                    self.checked += 1;
                    if fix != Correction::None {
                        self.corrected += 1;
                        if before.frame == me.state().pose.frame {
                            self.worst = self.worst.max(before.pos.distance(me.state().pose.pos));
                        }
                    }
                }
            }
        }
        let Some(clock) = &mut self.clock else { return };
        for t in clock.advance(dt) {
            let input = fly(t);
            self.client.send_input(InputFrame { tick: t, control: Control::Pilot(input) });
            if let Some((_, me)) = &mut self.ship {
                let guess = PilotInput { throttle: if self.wrong { 0.0 } else { input.throttle }, ..input };
                me.predict(t, guess, |s, i| step_ship(s, i, &self.spec, &self.world, &self.doors, t));
                self.flown += me.state().vel.linear.length() * tl_core::TICK_DT;
                self.flying += tl_core::TICK_DT;
            }
        }
    }
}

fn weave(t: Tick) -> PilotInput {
    let x = t.0 as f64 / 40.0;
    PilotInput { throttle: 0.5 + 0.5 * x.sin(), rotate: glam::DVec3::new(0.3 * x.cos(), 0.5 * (x * 0.7).sin(), 0.0), ..Default::default() }
}

/// One unbroken run: the players' clocks lose time between runs.
fn run_until(players: &mut [Player], mut done: impl FnMut(f64, &mut [Player]) -> bool) {
    let start = Instant::now();
    let mut last = start;
    loop {
        let dt = last.elapsed().as_secs_f64();
        last = Instant::now();
        for p in players.iter_mut() {
            p.frame(dt, weave);
        }
        if done(start.elapsed().as_secs_f64(), players) {
            break;
        }
        std::thread::sleep(Duration::from_millis(8));
    }
}

#[test]
fn four_players_fly_together_on_a_bad_connection() {
    let folder = Folder::new();
    let ids: Vec<Identity> = (0..4).map(|_| Identity::generate().unwrap()).collect();
    launch(&folder.0, &ids.iter().collect::<Vec<_>>());
    let server = Program::start(&folder.0, 0);
    let link = BadLink::start(server.addr, Quality::new(150, 15, 3.0)).unwrap();
    let mut players: Vec<Player> = ["Ann", "Bob", "Cy", "Di"].iter().zip(ids).map(|(n, id)| Player::new(link.addr(), n, id).0).collect();
    players[3].wrong = true;
    // Timed from when each has the controls: a lost packet can make joining take seconds.
    let mut settled = false;
    run_until(&mut players, |t, players| {
        assert!(t < 40.0, "someone never got to fly");
        let least = players.iter().map(|p| p.flying).fold(f64::MAX, f64::min);
        if least > 4.0 && !settled {
            settled = true;
            for p in players {
                p.sees_what_it_must();
                (p.checked, p.corrected, p.worst) = (0, 0, 0.0);
            }
        }
        least > 13.0
    });
    for p in &players {
        println!("{} snapshots, {} corrections, worst {:.3} m, flew {:.0} m in {:.1} s", p.checked, p.corrected, p.worst, p.flown, p.flying);
        assert_eq!((p.joins, p.lost), (1, 0));
        p.sees_what_it_must();
        assert!(p.checked > 90, "{}", p.checked);
        assert!(p.flown > 500.0);
        if p.wrong {
            assert!(p.corrected * 2 > p.checked, "a wrong guess went unnoticed");
            continue;
        }
        assert!(p.corrected * 10 <= p.checked, "{} of {}", p.corrected, p.checked);
        assert!(p.worst < 3.0, "{}", p.worst);
    }
    // A fifth is turned away, and says why.
    let mut fifth = Client::connect(ConnectOptions::new(server.addr.to_string(), "Eve", Identity::generate().unwrap())).unwrap();
    let start = Instant::now();
    let end = loop {
        match fifth.poll() {
            Some(ClientEvent::Ended(r)) => break r,
            _ => assert!(start.elapsed() < Duration::from_secs(10)),
        }
        std::thread::sleep(Duration::from_millis(5));
    };
    assert_eq!(end, EndReason::Refused(RefuseReason::Full));
    drop(players);
    server.close();
}

/// Kills the program again and again while someone is flying and taking and dropping jobs. They
/// must always get back in, and afterwards every credit must be accounted for.
#[test]
fn killing_the_server_loses_nothing() {
    let folder = Folder::new();
    let id = Identity::generate().unwrap();
    launch(&folder.0, &[&id]);
    let mut server = Some(Program::start(&folder.0, 0));
    let addr = server.as_ref().unwrap().addr;
    let (player, account) = Player::new(addr, "Ann", id);
    let mut players = [player];
    let mut kills = 0;
    let mut asked = 0.0;
    // When the last server was up, and when the player was back in it.
    let (mut up, mut back) = (0.0, None);
    run_until(&mut players, |t, players| {
        let p = &mut players[0];
        if p.joins > kills && back.is_none() {
            back = Some(t);
            println!("in after {:.1} s", t - up);
        }
        // Six seconds of silence would do it too, so the new server must have said that it is new.
        assert!(back.is_some() || t - up < 6.0, "not back in 6 s after kill {kills}");
        let Some(since) = back.map(|b| t - b) else { return false };
        if kills < 5 && since > 2.0 {
            kills += 1;
            let killed = Instant::now();
            server.take().unwrap().kill();
            server = Some(Program::start(&folder.0, addr.port()));
            // Starting it held this loop up, longer on a busy machine, so the next step counts from there.
            (up, back) = (t + killed.elapsed().as_secs_f64(), None);
            return false;
        }
        // Quiet at the end, so that the last balance told is the last there is.
        if t > asked + 0.25 && (kills < 5 || since < 2.0) {
            asked = t;
            let job = p.active.pop().map(|job| Action::AbandonJob { job });
            if let Some(action) = job.or_else(|| p.offers.pop().map(|offer| Action::AcceptJob { offer })) {
                p.client.request(action);
            }
            p.client.request(Action::ListJobs);
        }
        kills == 5 && since > 6.0
    });
    assert_eq!(players[0].joins, 6);
    assert!(players[0].clock.is_some(), "back in at the end");
    assert!(players[0].done > 20, "only {} requests worked", players[0].done);
    let (balance, done) = (players[0].balance.expect("told the balance"), players[0].done);
    drop(players);
    server.take().unwrap().close();

    let store = tl_store::SqliteStore::open(folder.0.join("world.tlsave")).unwrap();
    let mut ledger = tl_ledger::Ledger::open(store).unwrap();
    assert_eq!(ledger.credits(account), balance);
    let owned = ledger.items().filter(|(_, h)| h.owner == account).count();
    let ships = ledger.holder(tl_core::ItemId(tl_ledger::derive_id("first_ship", &[account.0])));
    assert_eq!(ships.map(|h| h.owner), Some(account), "still owns the ship");
    // Every credit and item sums to zero against the mint, and nothing exists twice.
    let audit = ledger.audit().unwrap();
    println!("{} requests worked, {owned} things owned, {audit:?}", done);
}

/// A disk that takes a second and a half for everything once held the whole world up at every save. Now the world goes
/// on, and a player hears that something is done only when it is on the disk.
#[test]
fn the_world_goes_on_while_a_slow_disk_saves() {
    let folder = Folder::new();
    let id = Identity::generate().unwrap();
    launch(&folder.0, &[&id]);
    let server = Program::start_with(&folder.0, 0, &["--slow-disk", "1500"]);
    let (player, account) = Player::new(server.addr, "Ann", id);
    let mut players = [player];
    let (mut ready, mut asked, mut done) = (None, None, None);
    run_until(&mut players, |t, players| {
        let p = &mut players[0];
        assert!(t < 60.0, "nothing came of it: asked {asked:?}, done {done:?}");
        // Long enough to settle in, and then to have the world saved at least once.
        if ready.is_none() && p.flying > 2.0 {
            ready = Some(t);
            p.silence = Duration::ZERO;
            p.client.request(Action::ListJobs);
        }
        if asked.is_none() {
            if let Some(offer) = p.offers.pop() {
                asked = p.client.request(Action::AcceptJob { offer }).map(|seq| (seq, t));
            }
        }
        if let (Some((seq, at)), None) = (asked, done) {
            done = p.answers.iter().find(|a| a.0 == seq).map(|a| (a.1, t - at));
        }
        done.is_some() && ready.is_some_and(|r| t - r > 12.0)
    });
    let (taken, after) = done.unwrap();
    println!("answered after {after:.2} s, longest silence {:?}", players[0].silence);
    assert!(taken);
    assert!(after > 1.4, "said to be done before it was on the disk: {after} s");
    assert!(players[0].silence < Duration::from_millis(900), "the world stood still for {:?}", players[0].silence);
    // A late change is still saved when it is told to stop.
    let job = players[0].active[0];
    players[0].client.request(Action::AbandonJob { job });
    let asked = Instant::now();
    run_until(&mut players, |_, p| !p[0].active.contains(&job) || asked.elapsed().as_secs() > 10);
    let balance = players[0].balance.unwrap();
    drop(players);
    server.close();
    let mut ledger = tl_ledger::Ledger::open(tl_store::SqliteStore::open(folder.0.join("world.tlsave")).unwrap()).unwrap();
    assert_eq!(ledger.credits(account), balance);
    let jobs = ledger.records(tl_jobs::KIND_JOB).unwrap();
    assert!(!jobs.iter().any(|(k, _)| *k == job.to_string()), "{job} is still there");
    ledger.audit().unwrap();
}

/// The whole program stands still for a while, as on a computer that is busy with something else.
#[cfg(unix)]
#[test]
fn controls_work_again_right_after_the_server_stood_still() {
    let folder = Folder::new();
    let id = Identity::generate().unwrap();
    launch(&folder.0, &[&id]);
    let server = Program::start(&folder.0, 0);
    let signal = |name: &str| assert!(Command::new("kill").args([name, &server.child.id().to_string()]).status().unwrap().success());
    let mut players = [Player::new(server.addr, "Ann", id).0];
    let (mut stopped, mut going, mut fine) = (None, None, None);
    run_until(&mut players, |t, players| {
        let p = &players[0];
        assert!(t < 60.0, "never in time again: inputs are {} ticks early", p.margin);
        if stopped.is_none() && p.flying > 3.0 {
            signal("-STOP");
            stopped = Some(t);
        }
        if going.is_none() && stopped.is_some_and(|s| t - s > 4.0) {
            signal("-CONT");
            going = Some(t);
        }
        // The first pictures were on their way before.
        if fine.is_none() && going.is_some_and(|g| t - g > 0.2) && (0..=8).contains(&p.margin) {
            fine = Some(t - going.unwrap());
        }
        fine.is_some()
    });
    println!("in time again after {:.2} s", fine.unwrap());
    assert!(fine.unwrap() < 2.0, "{fine:?}");
    assert_eq!((players[0].joins, players[0].lost), (1, 0));
}

/// Someone who only flies asks the server for nothing. They once noticed up to a second late that it was there again.
#[test]
fn a_server_that_comes_back_is_noticed_at_once() {
    let folder = Folder::new();
    let id = Identity::generate().unwrap();
    launch(&folder.0, &[&id]);
    let mut server = Some(Program::start(&folder.0, 0));
    let addr = server.as_ref().unwrap().addr;
    let mut players = [Player::new(addr, "Ann", id).0];
    for round in 1..=4 {
        run_until(&mut players, |t, p| {
            assert!(t < 20.0, "not in");
            p[0].joins == round && p[0].margin > 0 && p[0].clock.is_some() && t > 1.5
        });
        server.take().unwrap().kill();
        // Long enough for their clock to wait for it.
        run_until(&mut players, |t, _| t > 1.2);
        server = Some(Program::start(&folder.0, addr.port()));
        let back = Instant::now();
        run_until(&mut players, |t, p| t > 5.0 || p[0].lost == round);
        println!("noticed after {:?}", back.elapsed());
        assert!(back.elapsed() < Duration::from_millis(500), "round {round}: {:?}", back.elapsed());
    }
}

#[test]
fn a_second_server_on_one_save_is_refused() {
    let folder = Folder::new();
    let first = Program::start(&folder.0, 0);
    let second = Command::new(env!("CARGO_BIN_EXE_tamberlight-server"))
        .args(["--port", "0", "--data"])
        .arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data"))
        .arg("--save")
        .arg(&folder.0)
        .output()
        .unwrap();
    assert!(!second.status.success());
    assert!(String::from_utf8_lossy(&second.stderr).contains("already open"), "{second:?}");
    first.close();
}

/// Starts the program on a save it should refuse, and returns what it said.
fn refusal(folder: &Path, more: &[&str]) -> String {
    let out = Command::new(env!("CARGO_BIN_EXE_tamberlight-server"))
        .args(["--port", "0", "--bind", "127.0.0.1", "--with-parent", "--data"])
        .arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data"))
        .arg("--save")
        .arg(folder)
        .args(more)
        .stdin(Stdio::null())
        .output()
        .unwrap();
    assert!(!out.status.success(), "it opened: {out:?}");
    String::from_utf8_lossy(&out.stderr).into_owned()
}

#[test]
fn single_player_and_online_worlds_never_open_as_each_other() {
    let (alone, online) = (Folder::new(), Folder::new());
    Program::start_with(&alone.0, 0, &["--solo"]).close();
    Program::start(&online.0, 0).close();
    assert!(refusal(&alone.0, &[]).contains("single-player world"));
    assert!(refusal(&online.0, &["--solo"]).contains("online world"));
    // Being refused changed nothing: each still opens as what it is.
    // Killed or closed, it is still itself.
    Program::start_with(&alone.0, 0, &["--solo"]).kill();
    Program::start_with(&alone.0, 0, &["--solo"]).close();
    Program::start(&online.0, 0).close();

    // Killed before its first save, an online world holds only what its player was given.
    let young = Folder::new();
    launch(&young.0, &[&Identity::generate().unwrap()]);
    assert!(refusal(&young.0, &["--solo"]).contains("online world"));
}

#[test]
fn a_test_world_never_opens_as_any_other_and_no_other_as_one() {
    let (test, alone, online) = (Folder::new(), Folder::new(), Folder::new());
    Program::start_with(&test.0, 0, &["--test"]).close();
    Program::start_with(&alone.0, 0, &["--solo"]).close();
    Program::start(&online.0, 0).close();
    assert!(refusal(&test.0, &[]).contains("test world"));
    assert!(refusal(&test.0, &["--solo"]).contains("test world"));
    assert!(refusal(&alone.0, &["--test"]).contains("single-player world"));
    assert!(refusal(&online.0, &["--test"]).contains("online world"));
    Program::start_with(&test.0, 0, &["--test"]).close();
    Program::start_with(&alone.0, 0, &["--solo"]).close();
    Program::start(&online.0, 0).close();
}

#[test]
fn after_time_jumps_the_same_client_is_let_in_again_at_the_new_time() {
    use tl_core::test::{Hour, TestAsk};
    let folder = Folder::new();
    let server = Program::start_with(&folder.0, 0, &["--test"]);
    let mut me = Client::connect(ConnectOptions::new(server.addr.to_string(), "Sam", Identity::generate().unwrap())).unwrap();
    let mut wait_for = |found: &dyn Fn(&ClientEvent) -> bool, asked: Option<Action>| {
        if let Some(a) = asked {
            me.request(a).unwrap();
        }
        let end = Instant::now() + Duration::from_secs(20);
        loop {
            match me.poll() {
                Some(ClientEvent::Ended(why)) => panic!("{why:?}"),
                Some(e) if found(&e) => return e,
                Some(_) => {}
                None => std::thread::sleep(Duration::from_millis(5)),
            }
            assert!(Instant::now() < end, "nothing came");
        }
    };
    let welcome = |e: &ClientEvent| matches!(e, ClientEvent::Message(ToClient::Welcome { .. }));
    let ClientEvent::Message(ToClient::Welcome { you, tick, previews }) = wait_for(&welcome, None) else { unreachable!() };
    assert!(previews.contains(&"test".to_string()));
    wait_for(&|e| matches!(e, ClientEvent::Message(ToClient::Reply { result: Ok(()), .. })), Some(Action::Test(TestAsk::Go { to: "vantry/arrive_1".into(), ship: false })));
    let ClientEvent::Message(ToClient::Welcome { you: again, tick: later, .. }) = wait_for(&welcome, Some(Action::Test(TestAsk::Hour(Hour::Night)))) else { unreachable!() };
    assert_eq!(you, again, "still the same body");
    assert!(later.0 > tick.0 + 1_000, "{tick:?} {later:?}");
    drop(me);
    server.close();
}

/// What is finished nobody has to ask for, in new worlds and in old ones. Friends and parties are for shared
/// worlds only.
#[test]
fn every_world_has_what_is_finished_and_nothing_else() {
    for (how, old, kind) in [(vec![], true, Kind::Online), (vec!["--solo"], false, Kind::Solo), (vec!["--preview", "trade"], false, Kind::Online)] {
        let folder = Folder::new();
        let id = Identity::generate().unwrap();
        if old {
            launch(&folder.0, &[&id]);
        }
        let server = Program::start_with(&folder.0, 0, &how);
        let mut me = Client::connect(ConnectOptions::new(server.addr.to_string(), "Sam", id)).unwrap();
        let end = Instant::now() + Duration::from_secs(20);
        let (mut told, mut open) = (None, false);
        while !(told.is_some() && open) {
            match me.poll() {
                Some(ClientEvent::Ended(why)) => panic!("{why:?}"),
                Some(ClientEvent::Message(ToClient::Welcome { previews, .. })) => told = Some(previews),
                Some(ClientEvent::Message(ToClient::Event(GameEvent::Deal(tl_core::deal::DealNews::Open)))) => open = true,
                Some(_) => {}
                None => std::thread::sleep(Duration::from_millis(5)),
            }
            assert!(Instant::now() < end, "{how:?}: {told:?}, shops open: {open}");
        }
        // Ship combat has no switch any more, and comes first.
        let open: Vec<_> = ["combat"].into_iter().chain(Preview::open_in(kind).map(Preview::name)).collect();
        assert_eq!(told.unwrap(), open, "{how:?}");
        drop(me);
        server.close();
    }
}

#[test]
fn a_single_player_world_lets_in_one_player_from_this_computer() {
    let folder = Folder::new();
    // Even when asked for more.
    let server = Program::start_with(&folder.0, 0, &["--solo", "--players", "4", "--bind", "0.0.0.0"]);
    let join = |name: &str| Client::connect(ConnectOptions::new(server.addr.to_string(), name, Identity::generate().unwrap())).unwrap();
    let settle = |c: &mut Client| {
        let end = Instant::now() + Duration::from_secs(20);
        while Instant::now() < end {
            match c.poll() {
                Some(ClientEvent::Connected { .. }) => return Ok(()),
                Some(ClientEvent::Ended(why)) => return Err(why),
                _ => std::thread::sleep(Duration::from_millis(5)),
            }
        }
        panic!("no answer");
    };
    let mut first = join("Sam");
    settle(&mut first).unwrap();
    assert_eq!(settle(&mut join("Ari")), Err(EndReason::Refused(RefuseReason::Full)));
    drop(first);
    server.close();
}

/// The Wick drive with the real program on a bad line: plotted, warmed, crossed, and foreseen by the
/// client all the way.
#[test]
fn a_ship_crosses_to_another_moon() {
    use tl_sim::wick::{step_fitted, wicks_agree, Fitted};
    let (folder, id) = (Folder::new(), Identity::generate().unwrap());
    launch(&folder.0, &[&id]);
    {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let store = tl_store::SqliteStore::open(folder.0.join("world.tlsave")).unwrap();
        let ships = [("tern".to_string(), ShipSpec::tern())].into();
        let mut game = tl_server::game::Game::open(store, tl_jobs::Content::load(&data).unwrap(), ships, 1_000).unwrap();
        let item = game.jobs().player(id.account()).unwrap().first_ship;
        game.ship_mut(item).unwrap().pose.pos = glam::DVec3::Z * 12_000.0;
        game.save();
    }
    let server = Program::start_with(&folder.0, 0, &["--preview", "wick"]);
    let link = BadLink::start(server.addr, Quality::new(150, 15, 3.0)).unwrap();
    let mut client = Client::connect(ConnectOptions::new(link.addr().to_string(), "Ann", id)).unwrap();
    let (world, spec, doors) = (World::tamber(), ShipSpec::tern(), AllDoors::default());
    let go = PilotInput { mode: tl_core::ship::FlightMode::Travel, throttle: 1.0, ..Default::default() };
    type Craft = (ShipState, Fitted);
    let step = |s: &mut Craft, t: &Tick| {
        step_fitted(&mut s.0, &mut s.1, &go, &spec, &world, &doors, *t);
    };
    let (mut clock, mut me): (Option<InputClock>, Option<Predictor<Craft, Tick>>) = (None, None);
    let (mut crossed, mut plotted, mut late) = (0, false, 0);
    let (mut worst, mut far) = (0.0f64, 0.0f64);
    let start = Instant::now();
    let mut last = start;
    let mut from = None;
    while crossed == 0 || late < 60 {
        assert!(start.elapsed().as_secs() < 150, "crossed {crossed}, plotted {plotted}, {:?}", me.map(|m| m.state().1));
        while let Some(e) = client.poll() {
            match e {
                ClientEvent::Connected { tick, rtt, .. } => clock = Some(InputClock::new(tick, rtt.as_secs_f64())),
                ClientEvent::Message(ToClient::Event(GameEvent::Wick { news: WickNews::Crossed, .. })) => crossed += 1,
                ClientEvent::Message(ToClient::Reply { result, .. }) => assert_eq!(result, Ok(())),
                ClientEvent::Snapshot { snap, own, margin } => {
                    clock.as_mut().unwrap().feedback(snap.tick, margin);
                    let Some(Own::Ship { state, wick: Some(w), .. }) = own.and_then(|o| Own::from_bytes(&o)) else { continue };
                    late += (crossed > 0) as u32;
                    let truth = (*state, *w);
                    let Some(p) = &mut me else {
                        from = Some(world.body_pose_at(tl_world::body::CORRIN, 0.0).pos);
                        me = Some(Predictor::new(truth));
                        continue;
                    };
                    if !plotted {
                        client.request(Action::PlotWick { to: Some(tl_world::body::ORU) });
                        plotted = true;
                    }
                    let before = p.state().clone();
                    let warm = |c: &Craft| c.1.wick.crossing.is_some_and(|c| c.warmed > 0.1) || c.1.wick.dark > 0.0;
                    p.correct(snap.tick, truth, |a, b| ships_agree(&a.0, &b.0) && wicks_agree(&a.1, &b.1), |s, t| step(s, t));
                    let after = p.state();
                    if warm(&before) && warm(after) && before.0.pose.frame == after.0.pose.frame {
                        worst = worst.max(before.0.pose.pos.distance(after.0.pose.pos));
                    }
                    if after.0.pose.frame == tl_core::FrameId::System {
                        far = far.max(after.0.pose.pos.distance(from.unwrap()));
                    }
                }
                ClientEvent::Lost | ClientEvent::Ended(_) => panic!("lost the line"),
                ClientEvent::Message(_) => {}
            }
        }
        let dt = last.elapsed().as_secs_f64();
        last = Instant::now();
        for t in clock.iter_mut().flat_map(|c| c.advance(dt).collect::<Vec<_>>()) {
            client.send_input(InputFrame { tick: t, control: Control::Pilot(go) });
            if let Some(p) = &mut me {
                p.predict(t, t, |s, t| step(s, t));
            }
        }
        std::thread::sleep(Duration::from_millis(8));
    }
    println!("crossed after {:.0} s, worst correction {worst:.3} m", start.elapsed().as_secs_f64());
    assert_eq!(crossed, 1);
    assert!(far > 1.0e7, "only {far} m away");
    assert!(worst < 1.0, "put right by {worst} m");
}

/// Which saves know this player.
fn homes(folder: &Path, who: AccountId) -> Vec<&'static str> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let known = |file: &&str| {
        let ships = [("tern".to_string(), ShipSpec::tern())].into();
        let store = tl_store::SqliteStore::open(folder.join(file)).unwrap();
        let game = tl_server::game::Game::open(store, tl_jobs::Content::load(&data).unwrap(), ships, 1_000).unwrap();
        let ships = game.jobs().ledger().items().filter(|(_, h)| h.owner == who).count();
        assert_eq!(ships, usize::from(game.jobs().player(who).is_some()), "their one ship is where they are");
        ships == 1
    };
    ["world.tlsave", "world-2.tlsave"].into_iter().filter(known).collect()
}

#[test]
fn two_copies_of_the_system_share_one_address() {
    let folder = Folder::new();
    let ids = [Identity::generate().unwrap(), Identity::generate().unwrap()];
    let who = [ids[0].account(), ids[1].account()];
    // Sits still at the controls until the ship is there, and long enough for it to be saved.
    let play = |players: &mut [Player]| {
        let (start, mut last) = (Instant::now(), Instant::now());
        while players.iter().any(|p| p.flying < 1.0) {
            assert!(start.elapsed() < Duration::from_secs(20), "someone never got their ship");
            let dt = last.elapsed().as_secs_f64();
            last = Instant::now();
            players.iter_mut().for_each(|p| p.frame(dt, |_| PilotInput { gear_down: true, ..Default::default() }));
            std::thread::sleep(Duration::from_millis(8));
        }
        for p in players {
            assert_eq!(p.known.values().filter(|person| **person).count(), 1, "nobody from the other copy");
            assert!(p.balance.is_some());
        }
    };

    let server = Program::start_with(&folder.0, 0, &["--players", "1", "--shards", "2"]);
    let mut players = vec![];
    for (id, name) in ids.iter().zip(["Ann", "Bob"]) {
        players.push(Player::new(server.addr, name, id.clone()).0);
        play(&mut players);
    }
    drop(players);
    server.close();
    assert_eq!(who.map(|w| homes(&folder.0, w)), [["world.tlsave"], ["world-2.tlsave"]]);

    // The second copy opens without being asked for. Bob comes first this time, so he is put in
    // the first one, and Ann finds that full: both move, each with their ship.
    let server = Program::start_with(&folder.0, 0, &["--players", "1"]);
    let mut players = vec![];
    for (id, name) in ids.iter().zip(["Ann", "Bob"]).rev() {
        players.push(Player::new(server.addr, name, id.clone()).0);
        play(&mut players);
    }
    drop(players);
    server.close();
    assert_eq!(who.map(|w| homes(&folder.0, w)), [["world-2.tlsave"], ["world.tlsave"]]);
}

/// The whole way a real player goes: two in two copies become a party, the leader presses the button,
/// and whoever was fetched is back in by themselves, in sight of the other, with their ship.
#[test]
fn a_leader_fetches_a_player_who_is_connected() {
    use tl_core::social::*;
    struct One {
        client: Client,
        circle: Option<Circle>,
        joins: u32,
        people: std::collections::HashSet<EntityId>,
        called: Option<Vec<(String, WhyNot)>>,
    }
    fn wait(all: &mut [One], what: &str, done: impl Fn(&[One]) -> bool) {
        let start = Instant::now();
        while !done(all) {
            assert!(start.elapsed() < Duration::from_secs(20), "never happened: {what}");
            for p in all.iter_mut() {
                while let Some(e) = p.client.poll() {
                    match e {
                        ClientEvent::Connected { .. } => {
                            p.joins += 1;
                            p.people.clear();
                        }
                        ClientEvent::Ended(r) => panic!("ended: {r:?}"),
                        ClientEvent::Message(ToClient::Spawn { id, kind: EntityKind::Person { .. }, .. }) => _ = p.people.insert(id),
                        ClientEvent::Message(ToClient::Event(GameEvent::Social(SocialNews::Circle(c)))) => p.circle = Some(*c),
                        ClientEvent::Message(ToClient::Event(GameEvent::Social(SocialNews::Called { waiting }))) => p.called = Some(waiting),
                        ClientEvent::Message(ToClient::Reply { result: Err(why), .. }) => panic!("refused: {why:?}"),
                        _ => {}
                    }
                }
            }
            std::thread::sleep(Duration::from_millis(4));
        }
    }
    let folder = Folder::new();
    let server = Program::start_with(&folder.0, 0, &["--players", "2", "--shards", "2", "--preview", "social"]);
    let ids: Vec<Identity> = (0..3).map(|_| Identity::generate().unwrap()).collect();
    let mut all = vec![];
    for (id, name) in ids.iter().zip(["Ann", "Cy", "Bob"]) {
        let client = Client::connect(ConnectOptions::new(server.addr.to_string(), name, id.clone())).unwrap();
        all.push(One { client, circle: None, joins: 0, people: Default::default(), called: None });
        wait(&mut all, "joining", |all| all.last().unwrap().circle.is_some() && !all.last().unwrap().people.is_empty());
    }
    // Ann and Cy fill the first copy, so Bob is in the other. Then Cy goes home.
    all.remove(1);
    all[0].client.request(Action::Social(SocialAsk::Invite(Whom::Named("Bob".into()))));
    wait(&mut all, "the invitation", |all| !all[1].circle.as_ref().unwrap().invites.is_empty());
    let party = all[1].circle.as_ref().unwrap().invites[0].id;
    all[1].client.request(Action::Social(SocialAsk::AnswerParty { party, yes: true }));
    wait(&mut all, "the party", |all| all[0].circle.as_ref().unwrap().parties.first().is_some_and(|p| p.members.len() == 2));
    let bodies = |one: &One| one.circle.as_ref().unwrap().parties.first().map_or(0, |p| p.members.iter().filter(|m| m.body.is_some()).count());
    assert_eq!(bodies(&all[0]), 1, "Bob is in another copy");

    all[0].client.request(Action::Social(SocialAsk::Reunite));
    wait(&mut all, "coming together", |all| all.iter().all(|p| bodies(p) == 2) && all.iter().any(|p| p.called.is_some()));
    assert_eq!(all[0].called, Some(vec![]), "nobody is left waiting");
    assert_eq!(all.iter().map(|p| p.joins).sum::<u32>(), 3, "only one of them had to move, once");
    drop(all);
    server.close();
    let at = [&ids[0], &ids[2]].map(|i| homes(&folder.0, i.account()));
    assert!(at[0].len() == 1 && at[0] == at[1], "{at:?}");
}

#[test]
fn crewmates_hear_each_other_on_a_bad_connection() {
    use tl_net::voice::{Microphone, Voices, FRAME};
    let folder = Folder::new();
    let ids = [Identity::generate().unwrap(), Identity::generate().unwrap()];
    launch(&folder.0, &[&ids[0], &ids[1]]);
    {
        // Both in the hold of the first one's ship.
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let store = tl_store::SqliteStore::open(folder.0.join("world.tlsave")).unwrap();
        let mut game = tl_server::game::Game::open(store, tl_jobs::Content::load(&data).unwrap(), [("tern".to_string(), ShipSpec::tern())].into(), 1_000).unwrap();
        ids.iter().for_each(|id| _ = game.join(id.account(), "Someone").unwrap());
        let ship = game.ship(game.jobs().player(ids[0].account()).unwrap().first_ship).unwrap().0;
        for (i, id) in ids.iter().enumerate() {
            let _ = game.request(id.account(), tl_core::TxId(i as u128 + 1), Action::LeaveSeat);
            let pos = glam::DVec3::new(-1.0, -2.05, -9.0 + 3.0 * i as f64);
            game.move_person(id.account(), tl_core::Pose { frame: tl_core::FrameId::Interior(ship), pos, rot: glam::DQuat::IDENTITY });
        }
        game.save();
    }
    let server = Program::start(&folder.0, 0);
    let link = BadLink::start(server.addr, Quality::new(150, 20, 3.0)).unwrap();
    let mut clients = ids.map(|id| Client::connect(ConnectOptions::new(link.addr().to_string(), "Someone", id)).unwrap());
    let mut you = [None; 2];
    let mut mic = Microphone::new(48_000.0).unwrap();
    let mut voices = Voices::default();
    let (mut loud, mut spoken, mut came) = (0, 0, 0);
    let mut next = Instant::now();
    // They talk once both are in: on this line a lost packet or two can hold up joining for seconds.
    let (start, mut both) = (next, None::<Instant>);
    while both.is_none_or(|b| b.elapsed() < Duration::from_secs(6)) {
        assert!(both.is_some() || start.elapsed() < Duration::from_secs(20), "only {you:?} got in");
        for (c, you) in clients.iter_mut().zip(&mut you) {
            while let Some(e) = c.poll() {
                if let ClientEvent::Message(ToClient::Welcome { you: id, .. }) = e {
                    *you = Some(id);
                }
            }
        }
        if you.iter().all(Option::is_some) {
            both.get_or_insert_with(Instant::now);
        }
        while let Some(h) = clients[1].poll_voice() {
            assert_eq!(Some(h.from), you[0]);
            voices.hear(h);
            came += 1;
        }
        assert!(clients[0].poll_voice().is_none(), "nobody hears themselves");
        if Instant::now() >= next {
            next += Duration::from_millis(20);
            if both.is_some_and(|b| (1..5).contains(&b.elapsed().as_secs())) {
                let tone: Vec<f32> = (0..FRAME).map(|i| (i as f32 * std::f32::consts::TAU * 200.0 / 48_000.0).sin() * 0.3).collect();
                mic.push(&tone).iter().for_each(|s| clients[0].say_aloud(s));
                spoken += 1;
            }
            let mut out = [0.0; FRAME];
            if let Some(who) = you[0] {
                voices.play(who, &mut out);
            }
            loud += u32::from(out.iter().map(|s| s * s).sum::<f32>() / FRAME as f32 > 0.01);
        }
        std::thread::sleep(Duration::from_millis(2));
    }
    // How well it plays, and how many of 200 frames are spoken, depends on how busy this computer is; tl-net's own tests judge that.
    println!("{came} of {spoken} frames came, {loud} heard");
    assert!(spoken > 100 && came * 10 > spoken * 8 && loud * 2 > spoken, "{came} of {spoken} frames came, {loud} heard");
}

/// Four players on the real server: Ann and Bob in her hold, Cat in Ann's party and Dan in her company, each
/// in a ship of their own far off.
#[test]
fn four_players_talk_and_write_on_every_channel() {
    use tl_core::{social::*, TxId};
    use tl_ledger::{Batch, Entry, Holder, Ledger, RecordChange, MINT};
    use tl_net::voice::{Microphone, Over, FRAME};

    const NAMES: [&str; 4] = ["Ann", "Bob", "Cat", "Dan"];
    struct One {
        client: Client,
        you: Option<EntityId>,
        circle: Option<Circle>,
        /// Who was heard on what, and how many frames of each.
        heard: std::collections::BTreeMap<(EntityId, String), u32>,
        read: Vec<(EntityId, Channel, String, bool)>,
        names: Vec<(EntityId, String)>,
        refused: u32,
        ended: bool,
    }
    struct Four(Vec<One>);
    impl Four {
        fn poll(&mut self) {
            for p in &mut self.0 {
                while let Some(e) = p.client.poll() {
                    match e {
                        ClientEvent::Ended(_) => p.ended = true,
                        ClientEvent::Message(ToClient::Welcome { you, .. }) => p.you = Some(you),
                        ClientEvent::Message(ToClient::Event(GameEvent::Social(SocialNews::Circle(c)))) => p.circle = Some(*c),
                        ClientEvent::Message(ToClient::Event(GameEvent::Said { who, channel, text, spoken })) => p.read.push((who, channel, text, spoken)),
                        ClientEvent::Message(ToClient::Event(GameEvent::OnAir { who, name })) => p.names.push((who, name)),
                        ClientEvent::Message(ToClient::Reply { result: Err(_), .. }) => p.refused += 1,
                        _ => {}
                    }
                }
                while let Some(h) = p.client.poll_voice() {
                    *p.heard.entry((h.from, format!("{:?}", h.on))).or_default() += 1;
                }
            }
            std::thread::sleep(Duration::from_millis(2));
        }
        fn wait(&mut self, what: &str, done: impl Fn(&[One]) -> bool) {
            let start = Instant::now();
            while !done(&self.0) {
                assert!(start.elapsed() < Duration::from_secs(20), "never happened: {what}");
                self.poll();
            }
        }
        fn rest(&mut self, seconds: f64) {
            let start = Instant::now();
            while start.elapsed().as_secs_f64() < seconds {
                self.poll();
            }
        }
        fn clear(&mut self) {
            self.rest(0.3);
            self.0.iter_mut().for_each(|p| (p.heard.clear(), p.read.clear(), p.refused = 0).2);
        }
        /// This one talks for most of a second. Who heard it, by name, and on what.
        fn talk(&mut self, who: usize, over: Over) -> Vec<(&'static str, String)> {
            self.clear();
            let mut mic = Microphone::new(48_000.0).unwrap();
            for _ in 0..40 {
                let tone: Vec<f32> = (0..FRAME).map(|i| (i as f32 * std::f32::consts::TAU * 200.0 / 48_000.0).sin() * 0.3).collect();
                mic.push(&tone).iter().for_each(|s| self.0[who].client.say_over(s, over));
                self.rest(0.02);
            }
            self.rest(0.3);
            let from = self.0[who].you.unwrap();
            let mut out = Vec::new();
            for (p, name) in self.0.iter().zip(NAMES) {
                let frames: u32 = p.heard.values().sum();
                assert!(frames <= 40, "{name} was sent {frames} frames of 40");
                for ((id, on), frames) in &p.heard {
                    assert_eq!(*id, from, "{name} heard someone who said nothing");
                    assert!(*frames >= 20, "{name} heard {frames} of 40 frames");
                    out.push((name, on.clone()));
                }
            }
            out
        }
        /// This one writes a line. Who else got it, by name.
        fn write(&mut self, who: usize, channel: Channel) -> Vec<&'static str> {
            self.rest(1.1);
            self.clear();
            self.0[who].client.request(Action::Say { channel, text: "Ready?".into() });
            self.rest(0.5);
            let line = (self.0[who].you.unwrap(), channel, "Ready?".to_string(), false);
            self.0.iter().zip(NAMES).enumerate().filter(|(i, (p, _))| *i != who && p.read.contains(&line)).map(|(_, (_, name))| name).collect()
        }
        fn ask(&mut self, who: usize, ask: SocialAsk) {
            self.0[who].client.request(Action::Social(ask));
        }
    }

    let folder = Folder::new();
    let ids: Vec<Identity> = (0..4).map(|_| Identity::generate().unwrap()).collect();
    {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let file = folder.0.join("world.tlsave");
        std::fs::create_dir_all(&folder.0).unwrap();
        let store = tl_store::SqliteStore::open(file.clone()).unwrap();
        let mut game = tl_server::game::Game::open(store, tl_jobs::Content::load(&data).unwrap(), [("tern".to_string(), ShipSpec::tern())].into(), 1_000).unwrap();
        game.start = tl_server::game::Start::Seat;
        ids.iter().zip(NAMES).for_each(|(id, name)| _ = game.join(id.account(), name).unwrap());
        let ship = game.ship(game.jobs().player(ids[0].account()).unwrap().first_ship).unwrap().0;
        for (i, id) in ids[..2].iter().enumerate() {
            let _ = game.request(id.account(), TxId(i as u128 + 1), Action::LeaveSeat);
            let pos = glam::DVec3::new(-1.0, -2.05, -9.0 + 3.0 * i as f64);
            game.move_person(id.account(), tl_core::Pose { frame: tl_core::FrameId::Interior(ship), pos, rot: glam::DQuat::IDENTITY });
        }
        game.give(TxId(77), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ids[0].account()), 200_000));
        game.save();
        drop(game);
        // Nobody new may found a company.
        let mut l = Ledger::open(tl_store::SqliteStore::open(file).unwrap()).unwrap();
        let records = l.records(tl_jobs::KIND_PLAYER).unwrap().into_iter().map(|(key, was)| {
            let mut player: serde_json::Value = serde_json::from_slice(&was).unwrap();
            player["done"] = serde_json::json!({ "courier_cake_for_pim": tl_jobs::SETTLED_AFTER_JOBS });
            RecordChange::put(tl_jobs::KIND_PLAYER, key, serde_json::to_vec(&player).unwrap())
        });
        let records = records.collect();
        l.commit(Batch { tx: TxId(78), entries: vec![], records }).unwrap();
    }
    let server = Program::start_with(&folder.0, 0, &["--preview", "social"]);
    let mut all = Four(Vec::new());
    for (id, name) in ids.iter().zip(NAMES) {
        let client = Client::connect(ConnectOptions::new(server.addr.to_string(), name, id.clone())).unwrap();
        all.0.push(One { client, you: None, circle: None, heard: Default::default(), read: vec![], names: vec![], refused: 0, ended: false });
        all.wait("joining", |all| all.last().unwrap().circle.is_some() && all.last().unwrap().you.is_some());
    }
    let (ann, cat, dan) = (0, 2, 3);
    let circle = |p: &One| p.circle.clone().unwrap();
    all.ask(ann, SocialAsk::Invite(Whom::Named("Cat".into())));
    all.wait("the invitation", |all| !circle(&all[cat]).invites.is_empty());
    let party = circle(&all.0[cat]).invites[0].id;
    all.ask(cat, SocialAsk::AnswerParty { party, yes: true });
    all.ask(ann, SocialAsk::Found { name: "Ann's Haulage".into(), tag: "ANN".into() });
    all.wait("the company", |all| circle(&all[ann]).company.is_some());
    all.ask(ann, SocialAsk::Recruit(Whom::Named("Dan".into())));
    all.wait("the offer", |all| !circle(&all[dan]).offers.is_empty());
    let company = circle(&all.0[dan]).offers[0].id;
    all.ask(dan, SocialAsk::AnswerCompany { company, yes: true });
    all.wait("both", |all| circle(&all[dan]).company.is_some() && !circle(&all[cat]).parties.is_empty());
    for who in [0, 1, 3] {
        all.0[who].client.request(Action::Tune { to: Some(4) });
    }

    let on = |c: Channel, names: &[&'static str]| names.iter().map(|n| (*n, format!("{c:?}"))).collect::<Vec<_>>();
    let four = Channel::Radio(4);
    let reaches: [(Channel, &[&str]); 4] = [(Channel::Nearby, &["Bob"]), (Channel::Party, &["Cat"]), (Channel::Company, &["Dan"]), (four, &["Bob", "Dan"])];
    for (c, names) in reaches {
        assert_eq!(all.talk(ann, Over::only(c)), on(c, names), "Ann talks on {c:?}");
        // Typed words carry further than a voice and through a hull, so those parked beside her read her too.
        let read = all.write(ann, c);
        assert!(if c == Channel::Nearby { read.contains(&"Bob") } else { read == names }, "Ann writes on {c:?}: {read:?}");
    }
    assert_eq!(all.talk(cat, Over::only(Channel::Party)), on(Channel::Party, &["Ann"]));
    assert_eq!(all.talk(dan, Over::only(four)), on(four, &["Ann", "Bob"]));
    assert!(all.0[1].names.iter().any(|(id, name)| Some(*id) == all.0[dan].you && name == "Dan"), "Bob knows whom he hears");
    // Both ways at once, and each of them once.
    assert_eq!(all.talk(ann, Over { near: true, radio: Some(four) }), [on(Channel::Nearby, &["Bob"]), on(four, &["Dan"])].concat());
    // Channels that she is not on, whatever she says about it.
    assert_eq!(all.talk(ann, Over::only(Channel::Radio(5))), []);
    assert_eq!(all.talk(cat, Over::only(Channel::Company)), []);
    assert_eq!((all.write(cat, Channel::Company), all.0[cat].refused), (vec![], 1));
    assert_eq!((all.write(cat, four), all.0[cat].refused), (vec![], 1));

    // Written down by her own computer, marked as such.
    all.clear();
    all.0[ann].client.request(Action::Spoke { channel: Channel::Party, text: "On my way".into() });
    all.wait("the words", |all| all[cat].read.iter().any(|(_, c, text, spoken)| *c == Channel::Party && text == "On my way" && *spoken));
    assert!(all.0[1].read.is_empty() && all.0[dan].read.is_empty());

    // Ann wants nothing to do with Dan any more, and neither hears the other on any channel.
    all.ask(ann, SocialAsk::Block { who: Whom::Named("Dan".into()), yes: true });
    all.rest(0.5);
    assert_eq!(all.talk(ann, Over::only(Channel::Company)), []);
    assert_eq!(all.talk(ann, Over::only(four)), on(four, &["Bob"]));
    assert_eq!(all.talk(dan, Over::only(four)), on(four, &["Bob"]));
    assert_eq!((all.write(dan, four), all.write(ann, four)), (vec!["Bob"], vec!["Bob"]));
    assert_eq!((all.write(dan, Channel::Company), all.write(ann, Channel::Company)), (vec![], vec![]));

    // A flood of speech and of words is thinned out, for everybody's sake, and costs nobody the line.
    all.clear();
    let mut mic = Microphone::new(48_000.0).unwrap();
    mic.threshold = 0.0;
    for i in 0..600 {
        mic.push(&[0.1; FRAME]).iter().for_each(|s| all.0[ann].client.say_over(s, Over::only(four)));
        if i % 20 == 0 {
            all.0[ann].client.request(Action::Say { channel: four, text: "spam".into() });
        }
    }
    all.rest(2.0);
    let (frames, lines) = (all.0[1].heard.values().sum::<u32>(), all.0[1].read.len());
    assert!((1..=225).contains(&frames) && (1..=12).contains(&lines), "{frames} frames of 600, {lines} lines of 30");
    assert!(all.0.iter().all(|p| !p.ended));

    // No such channel: whoever makes one up is talking nonsense, and is shown the door. Nobody else notices.
    all.clear();
    let made_up = mic.push(&[0.1; FRAME]);
    made_up.iter().for_each(|s| all.0[ann].client.say_over(s, Over::only(Channel::Radio(5000))));
    all.rest(1.0);
    assert!(all.0[1..].iter().all(|p| p.heard.is_empty() && !p.ended));
    assert_eq!(all.talk(dan, Over::only(four)), on(four, &["Bob"]));
}
