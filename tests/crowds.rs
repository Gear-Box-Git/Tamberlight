//! Crowds on the real server's game: whether it keeps time with everybody in one spot, and whether
//! anything of theirs is lost or doubled when things go wrong for many of them at once.
//!
//! `cargo run --release -p tl-server --example load` measures more, over a real network as well.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeMap, BTreeSet, HashMap}, path::Path, time::Instant};
use tl_core::{msg::*, ship::PilotInput, AccountId, EntityId, FrameId, ItemId, Pose, TxId, TICK_DT};
use tl_jobs::{Content, ItemKind};
use tl_ledger::{Ledger, MemoryStorage, Place};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::cabin::ship_spec;
use tl_world::body;

type G = Game<MemoryStorage>;

fn who(i: usize) -> AccountId {
    AccountId(1000 + i as u128)
}

fn open(disk: &MemoryStorage) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ship_spec("tern").unwrap().clone())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_800_000_000).unwrap();
    g.start = Start::Seat;
    g
}

// Keeping time

/// Everybody at the controls of their own ship within 2.5 km of one point, weaving about and firing.
/// How long the server takes over each tick, in the middle and at its slowest hundredth, milliseconds.
fn battle(players: usize, ticks: usize) -> (f64, f64) {
    let mut g = open(&MemoryStorage::new());
    g.turn_on(Preview::Combat).unwrap();
    let all: Vec<_> = (0..players).map(who).collect();
    for (i, a) in all.iter().enumerate() {
        g.join(*a, &format!("Pilot {i}")).unwrap();
        g.put_at_controls(*a).unwrap();
        let ship = g.jobs().player(*a).unwrap().first_ship;
        // Spread evenly through a ball.
        let n = i as f64 + 0.5;
        let (up, turn) = (1.0 - 2.0 * n / players as f64, n * 2.399_963);
        let way = DVec3::new(turn.cos(), 0.0, turn.sin()) * (1.0 - up * up).sqrt() + DVec3::Y * up;
        let far = 2_500.0 * ((i * 7 % players) as f64 / players as f64).cbrt();
        g.ship_mut(ship).unwrap().pose = Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::NEG_Z * 20_000.0 + way * far, rot: DQuat::from_rotation_y(n) };
    }
    let mut ms = Vec::new();
    for n in 0..ticks + 10 {
        let t = Instant::now();
        g.step(|a, tick| {
            let t = tick.0 as f64 * TICK_DT + a.0 as f64;
            Control::Pilot(PilotInput { throttle: if (t * 0.2).sin() > 0.0 { 0.4 } else { 0.0 }, rotate: DVec3::new((t * 0.7).sin(), (t * 0.4).cos(), 0.0) * 0.5, trigger: 1, ..Default::default() })
        });
        g.take_out();
        // And a picture for each, every other tick.
        if n % 2 == 0 {
            std::hint::black_box((g.sight().encode(), g.picked(&all)));
        }
        // All coming into view of each other happens once.
        if n >= 10 {
            ms.push(t.elapsed().as_secs_f64() * 1000.0);
        }
    }
    let picture = g.snapshot(who(0)).unwrap().0;
    assert!(picture.entities.len() > 40, "they do not see each other: {}", picture.entities.len());
    assert_eq!(g.people(), players);
    ms.sort_by(f64::total_cmp);
    let (middle, slow) = (ms[ms.len() / 2], ms[ms.len() * 99 / 100]);
    println!("{players} in one battle: {middle:.1} ms in the middle, {slow:.1} ms at the slowest hundredth, of {:.1}", TICK_DT * 1000.0);
    (middle, slow)
}

#[test]
fn net_005_fifty_players_in_one_spot_keep_time() {
    // Without optimising, all of this is some ten times slower.
    // A machine that is short of time for a while gets two more tries: 40 ms were measured once where 3 are usual.
    // A server that has become too slow fails them all.
    let tries: Vec<f64> = (0..3).map(|_| battle(50, if cfg!(debug_assertions) { 30 } else { 300 }).0).take_while(|ms| *ms >= TICK_DT * 1000.0).collect();
    assert!(tries.len() < 3, "{tries:?} ms");
}

#[test]
#[cfg_attr(debug_assertions, ignore = "says something only with --release")]
fn net_006_five_hundred_players_in_one_battle_keep_time() {
    let (middle, _) = battle(500, 300);
    assert!(middle < TICK_DT * 1000.0, "{middle} ms");
}

// Property

/// Every credit and every thing there is.
#[derive(Debug, PartialEq)]
struct Count {
    credits: i64,
    scrapped: usize,
    things: BTreeSet<ItemId>,
}

struct Crowd {
    disk: MemoryStorage,
    g: G,
    n: usize,
    asked: u128,
}

impl Crowd {
    fn new(n: usize) -> Self {
        let disk = MemoryStorage::new();
        let mut c = Self { g: open(&disk), disk, n, asked: 0 };
        c.join();
        c
    }
    fn join(&mut self) {
        for i in 0..self.n {
            self.g.join(who(i), &format!("Guest {i}")).unwrap();
        }
        self.wait(1.0);
    }
    fn wait(&mut self, seconds: f64) {
        for _ in 0..(seconds / TICK_DT) as u32 {
            self.g.step(|_, _| Control::None);
        }
        self.g.take_out();
    }
    fn ask(&mut self, i: usize, action: Action) -> Result<(), Refusal> {
        self.asked += 1;
        // Everything is asked twice, as over a bad line.
        let tx = TxId(self.asked);
        let first = self.g.request(who(i), tx, action.clone());
        let again = self.g.request(who(i), tx, action);
        assert!(first.is_err() || again.is_ok(), "{first:?}, then {again:?}");
        first
    }
    fn crate_of(&self, i: usize) -> Option<(EntityId, ItemId)> {
        let mine: Vec<_> = self.g.jobs().jobs_of(who(i)).flat_map(|j| j.waiting().collect::<Vec<_>>()).collect();
        self.g.crates().crates().find(|(_, c)| mine.contains(&c.item)).map(|(id, c)| (id, c.item))
    }
    fn take_a_job(&mut self, i: usize) {
        let offer = self.g.jobs().offers(who(i)).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
        self.ask(i, Action::AcceptJob { offer }).unwrap();
    }
    fn pick_up(&mut self, i: usize) {
        let (id, _) = self.crate_of(i).expect("a crate for the job");
        let at = self.g.crates().get(id).unwrap().pose;
        self.g.move_person(who(i), at);
        self.ask(i, Action::PickUp { item: id }).unwrap();
    }
    fn in_hand(&self, i: usize) -> bool {
        self.g.crates().crates().any(|(_, c)| c.held == Some(who(i)))
    }
    fn money(&self) -> Vec<i64> {
        (0..self.n).map(|i| self.g.jobs().ledger().credits(who(i))).collect()
    }

    /// Counts it all, as saved, and sees that each crate there is stands in the world once.
    fn count(&self, when: &str) -> Count {
        let sums = Ledger::open(self.disk.clone()).unwrap().audit().unwrap_or_else(|e| panic!("{when}: {e}"));
        let jobs = self.g.jobs();
        let mut bodies: BTreeMap<ItemId, usize> = BTreeMap::new();
        for (_, c) in self.g.crates().crates() {
            *bodies.entry(c.item).or_default() += 1;
        }
        for (item, h) in jobs.ledger().items() {
            if jobs.item(item).is_some_and(|i| matches!(i.kind, ItemKind::Crate { .. })) {
                let due = usize::from(!matches!(h.place, Place::Store(_)));
                assert_eq!(bodies.remove(&item).unwrap_or(0), due, "{when}: {item:?} at {:?}", h.place);
            }
        }
        assert!(bodies.is_empty(), "{when}: crates that are on nobody's books: {bodies:?}");
        for i in 0..self.n {
            let ship = jobs.player(who(i)).unwrap().first_ship;
            assert_eq!(jobs.ledger().holder(ship).map(|h| h.owner), Some(who(i)), "{when}: the ship of {i}");
            assert!(self.g.ship(ship).is_some(), "{when}: the ship of {i} is nowhere");
        }
        Count { credits: sums.credits, scrapped: sums.scrapped, things: jobs.ledger().items().map(|(i, _)| i).collect() }
    }
}

/// More of them than there are hangars, each with a crate in hand when it happens.
#[test]
fn eco_011_nothing_is_lost_or_doubled_whatever_happens_to_a_crowd() {
    let mut c = Crowd::new(30);
    (0..c.n).for_each(|i| c.take_a_job(i));
    c.wait(1.0);
    fn unchanged(c: &Crowd, all: &Count, money: &[i64], when: &str) {
        assert_eq!(c.count(when), *all, "{when}");
        assert_eq!(c.money(), money, "{when}");
        (0..c.n).for_each(|i| assert!(c.crate_of(i).is_some(), "{when}: the crate of {i} is gone"));
    }
    let (at_first, money) = (c.count("at first"), c.money());
    let same = |c: &Crowd, when: &str| unchanged(c, &at_first, &money, when);
    let hands = |c: &mut Crowd| (0..c.n).filter(|i| !c.in_hand(*i)).collect::<Vec<_>>().into_iter().for_each(|i| c.pick_up(i));
    hands(&mut c);
    same(&c, "all in hand");

    // Every other line drops. Some come back soon, the others when their bodies have gone.
    (0..c.n).step_by(2).for_each(|i| c.g.leave(who(i)));
    c.wait(2.0);
    same(&c, "lines dropped");
    (0..c.n).step_by(4).for_each(|i| _ = c.g.join(who(i), &format!("Guest {i}")).unwrap());
    c.wait(61.0);
    same(&c, "some came back");

    // The shard is full: whoever dropped out longest ago is let go to make room, each in turn.
    (0..c.n).skip(1).step_by(3).for_each(|i| c.g.leave(who(i)));
    c.wait(65.0);
    let was = c.g.people();
    while c.g.free_a_place() {
        c.wait(0.1);
    }
    assert!(c.g.people() < was, "nobody was let go");
    same(&c, "full");
    c.join();
    same(&c, "all back");

    // Nobody's pad is free for them, and everybody wants to be towed to one at once.
    for i in 0..c.n {
        let ship = c.g.jobs().player(who(i)).unwrap().first_ship;
        let s = c.g.ship_mut(ship).unwrap();
        s.pose.pos += s.pose.forward() * 12.0;
        (s.vel, s.fuel) = (Default::default(), 0.0);
    }
    c.wait(0.1);
    let towed: Vec<_> = (0..c.n).map(|i| c.ask(i, Action::Say { channel: Channel::Nearby, text: "/tow".into() })).collect();
    let refused = towed.iter().filter(|t| **t == Err(Refusal::NoSpace)).count();
    assert!((1..c.n).contains(&refused) && towed.iter().filter(|t| t.is_ok()).count() == c.n - refused, "{towed:?}");
    c.wait(2.0);
    // A tow costs its fee, which the port now has. Whoever was not towed pays nothing.
    let (all, paid) = (c.count("blocked pads"), c.money());
    assert_eq!(all, at_first);
    for (i, t) in towed.iter().enumerate() {
        assert_eq!(t.is_ok(), paid[i] < money[i], "{i} had {} and has {}", money[i], paid[i]);
    }
    let money = paid;
    let same = |c: &Crowd, when: &str| unchanged(c, &all, &money, when);
    same(&c, "towed");

    // Stuck, with a crate.
    hands(&mut c);
    (0..c.n).for_each(|i| _ = c.ask(i, Action::BringBack));
    c.wait(40.0);
    same(&c, "brought back");

    // The server dies with everybody's hands full, and nothing was saved on purpose.
    hands(&mut c);
    c.disk.restart();
    c.g = open(&c.disk);
    same(&c, "killed");
    c.join();
    same(&c, "back after a kill");

    // A third give their jobs up with the crate in hand. The crate is the client's, and goes back.
    hands(&mut c);
    let gave_up: Vec<_> = (0..c.n).step_by(3).collect();
    for i in &gave_up {
        let job = c.g.jobs().jobs_of(who(*i)).next().unwrap().id;
        c.ask(*i, Action::AbandonJob { job }).unwrap();
        assert!(!c.in_hand(*i));
    }
    c.wait(2.0);
    let (after, now) = (c.count("given up"), c.money());
    // What a first job pays was put aside for it out of nothing, and goes back there.
    let pay = c.g.jobs().content().jobs["first_delivery"].pay;
    assert_eq!(after.credits, all.credits - pay * gave_up.len() as i64);
    assert_eq!(after.things.len() + after.scrapped, all.things.len() + all.scrapped, "a crate came from nowhere or went there");
    assert!(after.things.is_subset(&all.things));
    for i in 0..c.n {
        assert!(if gave_up.contains(&i) { now[i] <= money[i] } else { now[i] == money[i] && c.crate_of(i).is_some() }, "{i}: {} and now {}", money[i], now[i]);
    }
    // And once more, for what giving up changed.
    c.disk.restart();
    c.g = open(&c.disk);
    c.join();
    assert_eq!((c.count("killed again"), c.money()), (after, now));
}
