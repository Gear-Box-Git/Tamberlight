//! Calling, paying for and riding Vantry's taxis in the running game, without a network.

use glam::DVec3;
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, AccountId, EntityId, FrameId, Pose, TxId, TICK_DT};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Ctx, Jobs};
use tl_ledger::{Ledger, MemoryStorage};
use tl_server::game::{Game, Start};
use tl_sim::taxi::{air, Cabs};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

struct Town {
    g: Game<MemoryStorage>,
    /// What each of them has been told of the cabs.
    cabs: HashMap<AccountId, Cabs>,
    vantry: Option<EntityId>,
}

fn open(disk: &MemoryStorage) -> Town {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), 1_800_000_000).unwrap();
    g.start = Start::Seat;
    Town { g, cabs: HashMap::new(), vantry: None }
}

impl Town {
    fn come(&mut self, who: AccountId, bay: usize) {
        self.g.join(who, &format!("P{}", who.0)).unwrap();
        self.put(who, air().stand(bay));
    }
    fn put(&mut self, who: AccountId, at: Pose) {
        self.g.move_person(who, at);
        self.run(3);
    }
    fn run(&mut self, ticks: u32) {
        for _ in 0..ticks {
            self.g.step(|_, _| Control::None);
            self.hear();
        }
    }
    fn hear(&mut self) {
        for (who, m) in self.g.take_out() {
            match m {
                ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "vantry" => self.vantry = Some(id),
                ToClient::Event(GameEvent::Taxi { cab, from, to, at }) => self.cabs.entry(who).or_default().set(cab, from, to, at),
                _ => {}
            }
        }
    }
    fn ask(&mut self, who: AccountId, point: &str) -> Result<(), Refusal> {
        let r = self.g.request(who, TxId(rand::random()), Action::Interact { target: self.vantry.unwrap(), point: point.into() });
        self.hear();
        r
    }
    fn now(&self) -> f64 {
        self.g.tick().0 as f64 * TICK_DT
    }
    fn at(&self, who: AccountId) -> DVec3 {
        let p = self.g.where_is(who).unwrap();
        assert_eq!(p.frame, FrameId::Body(tl_world::body::VANTRY));
        p.pos
    }
    /// The cab that stands at a bay, as somebody was told.
    fn stands(&self, who: AccountId, bay: usize) -> Option<usize> {
        self.cabs[&who].0.iter().position(|t| t.waits(self.now()) == Some(bay))
    }
    fn get_in(&mut self, who: AccountId, bay: usize) {
        let cab = self.cabs[&who].0[self.stands(who, bay).expect("a cab stands there")];
        let at = cab.place(self.now());
        self.put(who, Pose { frame: FrameId::Body(tl_world::body::VANTRY), pos: at.floor(0.3, 0.1), rot: at.rot });
    }
    fn wait_for(&mut self, who: AccountId, bay: usize) {
        for _ in 0..60 * 30 {
            if self.stands(who, bay).is_some() {
                return;
            }
            self.run(1);
        }
        panic!("no cab came to {bay}: {:?}", self.cabs[&who]);
    }
    fn money(&self, who: AccountId) -> i64 {
        self.g.jobs().ledger().credits(who)
    }
}

/// At the post of a stand, and beside it in the bay.
fn beside(bay: usize, x: f64, z: f64) -> Pose {
    let stand = air().stand(bay);
    Pose { pos: stand.pos - stand.rot * DVec3::new(x, 0.0, z), ..stand }
}
fn post(bay: usize) -> Pose {
    beside(bay, -4.5, 2.4)
}

#[test]
fn a_cab_is_called_paid_once_and_flies_everybody_in_it() {
    let mut t = open(&MemoryStorage::new());
    t.come(ANN, 2);
    t.come(BOB, 2);
    t.put(ANN, post(2));
    t.put(BOB, post(2));
    assert_eq!(t.cabs[&ANN], t.cabs[&BOB]);
    assert_eq!(t.stands(ANN, 2), None, "nobody stands at East Wall at first");
    assert_eq!(t.ask(ANN, "taxi_go_1"), Err(Refusal::TooFar), "not in a cab");
    assert_eq!(t.ask(ANN, "taxi_call_1"), Err(Refusal::TooFar), "another stand's post");
    for bad in ["taxi_call_0", "taxi_call_5", "taxi_go_", "taxi_go_-1", "taxi_"] {
        assert!(t.ask(ANN, bad).is_err(), "{bad}");
    }
    let had = t.money(ANN);
    t.ask(ANN, "taxi_call_3").unwrap();
    t.ask(BOB, "taxi_call_3").unwrap(); // it is coming, and a second call sends no other
    assert_eq!(t.cabs[&ANN].0.iter().filter(|c| c.to == 2).count(), 1);
    t.wait_for(ANN, 2);
    t.get_in(ANN, 2);
    t.get_in(BOB, 2);
    assert_eq!(t.ask(ANN, "taxi_go_3"), Err(Refusal::Invalid), "it is there already");
    t.ask(ANN, "taxi_go_1").unwrap();
    assert!(t.ask(BOB, "taxi_go_2").is_err(), "it is under way");
    assert_eq!(t.money(ANN), had - air().fare(2, 0).unwrap());
    for _ in 0..((air().seconds(2, 0) + 3.0) / TICK_DT) as u32 {
        t.run(1);
        let (now, cabs) = (t.now(), t.cabs[&ANN]);
        let in_it = |p| cabs.0.iter().any(|c| c.to == 0 && c.place(now).holds(p));
        assert!(in_it(t.at(ANN)) && in_it(t.at(BOB)), "{:?}", t.at(ANN));
    }
    t.wait_for(ANN, 0);
    assert!(t.at(ANN).distance(air().stand(0).pos) < 4.0);
    assert_eq!(t.money(ANN), had - air().fare(2, 0).unwrap(), "once");
    assert_eq!(t.cabs[&ANN], t.cabs[&BOB]);
}

#[test]
fn a_cab_in_the_way_changes_places_unless_somebody_is_in_it() {
    let mut t = open(&MemoryStorage::new());
    t.come(ANN, 0);
    t.come(BOB, 1);
    t.get_in(ANN, 0);
    t.get_in(BOB, 1);
    let had = t.money(ANN);
    assert_eq!(t.ask(ANN, "taxi_go_2"), Err(Refusal::Busy), "Bob is in the cab there");
    assert_eq!(t.money(ANN), had, "nothing is paid for a flight that is refused");
    t.put(BOB, air().stand(1));
    t.ask(ANN, "taxi_go_2").unwrap();
    t.wait_for(ANN, 1);
    t.wait_for(ANN, 0); // the other
    // Whoever only sits there has to get out in the end.
    t.get_in(BOB, 1);
    t.run(60 * 30);
    t.put(ANN, air().stand(0));
    t.get_in(ANN, 0);
    t.ask(ANN, "taxi_go_2").unwrap();
    t.run(1);
    assert!(t.at(BOB).distance(air().stand(1).pos) < 0.5, "{:?}", t.at(BOB));
}

#[test]
fn nobody_without_the_fare_flies() {
    let disk = MemoryStorage::new();
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let mut jobs = Jobs::open(Ledger::open(disk.clone()).unwrap(), Content::load(&data).unwrap()).unwrap();
    jobs.new_player(ANN).unwrap();
    let all = jobs.ledger().credits(ANN);
    jobs.fine(Ctx::new(TxId(7), 1_800_000_000), ANN, all - 5).unwrap();
    drop(jobs);
    let mut t = open(&disk);
    t.come(ANN, 0);
    t.get_in(ANN, 0);
    assert_eq!(t.ask(ANN, "taxi_go_4"), Err(Refusal::NotEnoughMoney));
    assert_eq!(t.money(ANN), 5);
}

/// With nobody by, cabs fly people of the town about, and never two to one bay.
#[test]
fn cabs_come_and_go_by_themselves() {
    let mut t = open(&MemoryStorage::new());
    t.come(ANN, 0);
    t.put(ANN, Pose { pos: DVec3::new(0.0, 1.0, 0.0), ..air().stand(0) });
    let mut flights = 0;
    let mut was = t.cabs[&ANN];
    for _ in 0..30 * 400 {
        t.run(1);
        let is = t.cabs[&ANN];
        flights += usize::from(is != was);
        let mut to: Vec<_> = is.0.iter().map(|c| c.to).collect();
        to.sort();
        to.dedup();
        assert_eq!(to.len(), 3, "{is:?}");
        was = is;
    }
    assert!((4..20).contains(&flights), "{flights}");
}

/// Somebody who got down into an empty bay is not crushed when a cab lands there.
#[test]
fn a_cab_lands_on_nobody() {
    let mut t = open(&MemoryStorage::new());
    t.come(ANN, 2);
    t.put(ANN, post(2));
    t.ask(ANN, "taxi_call_3").unwrap();
    t.put(ANN, beside(2, 2.0, 2.0));
    assert!(t.at(ANN).y < air().stand(2).pos.y - 0.2, "down in the bay");
    t.wait_for(ANN, 2);
    assert!(t.at(ANN).distance(air().stand(2).pos) < 1.0, "{:?}", t.at(ANN));
}

/// The cab they were in is somewhere else when they are back.
#[test]
fn whoever_leaves_the_game_in_a_cab_is_back_where_it_went() {
    let disk = MemoryStorage::new();
    let mut t = open(&disk);
    t.come(ANN, 0);
    t.get_in(ANN, 0);
    t.ask(ANN, "taxi_go_4").unwrap();
    t.run(600);
    assert!(t.at(ANN).y > 100.0);
    t.g.save();
    drop(t);
    let mut t = open(&disk);
    t.g.join(ANN, "Ann").unwrap();
    t.run(30);
    assert!(t.at(ANN).distance(air().stand(3).pos) < 1.0, "{:?}", t.at(ANN));
}
