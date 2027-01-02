//! A firefight between real clients on a bad line, with the real server killed under them. Every
//! gun, piece and credit has to be there afterwards.

use glam::{DQuat, DVec3};
use std::{
    collections::BTreeMap,
    io::{BufRead, BufReader},
    net::SocketAddr,
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    time::{Duration, Instant},
};
use tl_core::{fight::*, msg::*, EntityId, TxId};
use tl_flight::ShipSpec;
use tl_ledger::{Entry, Holder, MINT};
use tl_net::{badlink::{BadLink, Quality}, *};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::scene;

const PLAYERS: usize = 8;
const KILLS: u32 = 3;
const MONEY: i64 = 200_000;

struct Folder(PathBuf);
impl Drop for Folder {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

struct Program(Child, SocketAddr);
impl Program {
    fn start(folder: &Path, port: u16) -> Self {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let mut child = Command::new(env!("CARGO_BIN_EXE_tamberlight-server"))
            .args(["--port", &port.to_string(), "--bind", "127.0.0.1", "--with-parent", "--players", "8", "--preview", "fight", "--save"])
            .arg(folder)
            .arg("--data")
            .arg(data)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap();
        let mut line = String::new();
        BufReader::new(child.stdout.take().unwrap()).read_line(&mut line).unwrap();
        let port = line.strip_prefix("LISTENING port=").and_then(|l| l.split(' ').next()).unwrap_or_else(|| panic!("said {line:?}"));
        Self(child, ([127, 0, 0, 1], port.parse().unwrap()).into())
    }
}
impl Drop for Program {
    /// With no warning, as when the power goes.
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

/// The lodgings over the hall at Corrin, with the gun wall, the wardrobe and the bunks.
fn lodge() -> &'static tl_sim::Built {
    scene().iter().find(|b| b.name == "corrin_hall").unwrap()
}
fn open(folder: &Path) -> Game<tl_store::SqliteStore> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    std::fs::create_dir_all(folder).unwrap();
    let store = tl_store::SqliteStore::open(folder.join("world.tlsave")).unwrap();
    let ships = [("tern".to_string(), ShipSpec::tern())].into();
    let mut game = Game::open(store, tl_jobs::Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Flat;
    game.turn_on(Preview::Fight).unwrap();
    game
}
fn for_ever(t: BTreeMap<String, i64>) -> BTreeMap<String, i64> {
    t.into_iter().filter(|(k, _)| ["gun ", "piece ", "blade ", "part "].iter().any(|p| k.starts_with(p))).collect()
}

struct Shooter {
    client: Client,
    clock: Option<InputClock>,
    hangar: Option<EntityId>,
    joins: u32,
    asked: u32,
    shelf: Vec<ShelfRow>,
    shots: u32,
    downs: u32,
}

#[test]
fn a_firefight_on_a_bad_line_with_the_server_killed_loses_nothing() {
    let folder = Folder(std::env::temp_dir().join(format!("tl-fight-{:016x}", rand::random::<u64>())));
    let ids: Vec<_> = (0..PLAYERS).map(|_| Identity::generate().unwrap()).collect();
    let accounts: Vec<_> = ids.iter().map(|i| i.account()).collect();
    let mut game = open(&folder.0);
    // Close together round the gun wall over the hall, so that they can buy between shots.
    let locker = lodge().place.point("term_guns").unwrap();
    for (i, who) in accounts.iter().enumerate() {
        game.join(*who, "Someone").unwrap();
        let turn = i as f64 * std::f64::consts::TAU / PLAYERS as f64;
        // On the hall's side of it, near each other.
        let at = locker.at + DVec3::new(-locker.at.x.signum() * 0.9 + 0.7 * turn.cos(), 0.0, 0.7 * turn.sin());
        game.move_person(*who, lodge().out(at, DQuat::from_rotation_y(std::f64::consts::FRAC_PI_2 - turn)));
        game.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(*who), MONEY));
    }
    let credits = |g: &Game<tl_store::SqliteStore>| accounts.iter().map(|w| g.jobs().ledger().credits(*w)).sum::<i64>();
    let had = for_ever(game.with_fight(|f, h| f.tally(h)).unwrap());
    let money = credits(&game);
    game.save();
    drop(game);

    let mut server = Some(Program::start(&folder.0, 0));
    let port = server.as_ref().unwrap().1.port();
    let link = BadLink::start(server.as_ref().unwrap().1, Quality::new(120, 30, 3.0)).unwrap();
    let mut all: Vec<_> = ids.into_iter().map(|id| Shooter {
        client: Client::connect(ConnectOptions::new(link.addr().to_string(), "Someone", id)).unwrap(),
        clock: None, hangar: None, joins: 0, asked: 0, shelf: Vec::new(), shots: 0, downs: 0,
    }).collect();
    let (start, mut last) = (Instant::now(), Instant::now());
    let (mut kills, mut since) = (0, Instant::now());
    // On a busy computer the first death can take longer.
    while kills < KILLS || since.elapsed() < Duration::from_secs(8) || (all.iter().all(|p| p.downs == 0) && start.elapsed() < Duration::from_secs(200)) {
        // Three restarts once took a busy Windows computer longer than 90 seconds.
        assert!(start.elapsed() < Duration::from_secs(300), "{:?}", all.iter().map(|p| p.joins).collect::<Vec<_>>());
        let dt = last.elapsed().as_secs_f64();
        last = Instant::now();
        if kills < KILLS && since.elapsed() > Duration::from_secs(6) && all.iter().all(|p| p.joins > kills) {
            server = None;
            server = server.or_else(|| Some(Program::start(&folder.0, port)));
            (kills, since) = (kills + 1, Instant::now());
        }
        for (i, p) in all.iter_mut().enumerate() {
            while let Some(e) = p.client.poll() {
                match e {
                    ClientEvent::Connected { tick, rtt, .. } => {
                        p.joins += 1;
                        p.clock = Some(InputClock::new(tick, rtt.as_secs_f64()));
                    }
                    ClientEvent::Lost => p.clock = None,
                    ClientEvent::Ended(r) => panic!("ended: {r:?}"),
                    ClientEvent::Snapshot { snap, margin, .. } => {
                        if let Some(c) = &mut p.clock {
                            c.feedback(snap.tick, margin);
                        }
                    }
                    ClientEvent::Message(ToClient::Spawn { id, kind: EntityKind::Place { name }, .. }) if name == "corrin_hall" => {
                        // The first of them is the one they stand in.
                        p.hangar = Some(p.hangar.filter(|h| h.0 < id.0).unwrap_or(id));
                    }
                    ClientEvent::Message(ToClient::Welcome { .. }) => p.hangar = None,
                    ClientEvent::Message(ToClient::Event(GameEvent::Fight(e))) => match e {
                        FightEvent::Shots { burst, .. } => p.shots += burst.shots.len() as u32,
                        FightEvent::Died { .. } => p.downs += 1,
                        FightEvent::Shelf { rows, .. } => p.shelf = rows.into_iter().filter(|r| ["gun", "part", "blade"].contains(&r.kind.as_str())).collect(),
                        _ => {}
                    },
                    ClientEvent::Message(_) => {}
                }
            }
            let Some(clock) = &mut p.clock else { continue };
            for t in clock.advance(dt) {
                let input = FootInput { gun: GunHold::Aiming, trigger: t.0 % 10 < 4, seen: t, ..Default::default() };
                p.client.send_input(InputFrame { tick: t, control: Control::Foot(input) });
                if (t.0 + i as u64 * 7).is_multiple_of(20) {
                    p.asked += 1;
                    let point = || "term_guns".to_string();
                    let pick = (!p.shelf.is_empty()).then(|| p.shelf[(p.asked as usize * 13 + i * 31) % p.shelf.len()].id.clone());
                    let ask = match (p.asked % 8, p.hangar) {
                        (0, Some(target)) => FightAction::Browse { target, point: point() },
                        (1 | 2 | 5, Some(target)) if pick.is_some() => FightAction::Buy { target, point: point(), id: pick.unwrap_or_default(), count: 1 },
                        (3, _) => FightAction::Reload { round: RoundKind::Standard },
                        (4, _) => FightAction::Store { gun: 1 },
                        (6, _) => FightAction::Take { stored: 0 },
                        // Only who is down and gives up dies within this test. Asked less often, some runs had no death.
                        (7, _) => FightAction::LetGo,
                        _ => FightAction::Draw { gun: Some(0) },
                    };
                    p.client.request(Action::Fight(ask));
                }
            }
        }
        std::thread::sleep(Duration::from_millis(5));
    }
    let shots: u32 = all.iter().map(|p| p.shots).sum();
    let deaths: u32 = all.iter().map(|p| p.downs).sum();
    let prices: BTreeMap<_, _> = all.iter().flat_map(|p| &p.shelf).map(|r| (format!("{} {}", r.kind, r.id), r.price)).collect();
    drop(all);
    drop(server);

    let mut game = open(&folder.0);
    let have = for_ever(game.with_fight(|f, h| f.tally(h)).unwrap());
    let (mut bought, mut cost) = (0, 0);
    for (what, n) in &have {
        let new = n - had.get(what).copied().unwrap_or(0);
        assert!(new >= 0, "{what} is gone");
        bought += new;
        cost += new * prices.get(what).copied().unwrap_or(0);
    }
    assert!(had.keys().all(|k| have.contains_key(k)));
    println!("{shots} shots seen, {deaths} deaths, {bought} things bought for {cost}");
    assert_eq!(money - credits(&game), cost, "each thing paid for once");
    assert!(shots > 100 && deaths > 0 && bought > 5, "{shots} shots, {deaths} deaths, {bought} bought: not much of a test");
}
