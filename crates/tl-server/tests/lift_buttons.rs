//! Rides every lift in the game both ways by its buttons: alone and with others, called from the other floor while it is
//! busy, by somebody who joins part way, and by somebody who left in the car. A file of its own, because outposts are
//! there for the whole program.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{EntityId, msg::{Action, Control, GameEvent, Refusal, ToClient}, AccountId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::Game;
use tl_sim::{place::{Panel, Point}, Built, Own};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const EVE: AccountId = AccountId(1002);
type G = Game<MemoryStorage>;

fn game(disk: &MemoryStorage) -> G {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap()
}

/// One lift, and the people round it.
struct Shaft {
    g: G,
    built: &'static Built,
    lift: &'static Point,
    target: EntityId,
}

impl Shaft {
    fn name(&self) -> String {
        format!("{} of {}", self.lift.name, self.built.name)
    }
    fn floor(&self, n: u8) -> f64 {
        self.lift.origin.y + self.lift.travel.y * f64::from(n)
    }
    /// How high somebody stands in the building, or None in a seat.
    fn height(&self, who: AccountId) -> f64 {
        let Some((_, Some(Own::Person { state, .. }))) = self.g.own_view(who) else { panic!("{who:?} is not on foot") };
        (self.built.pose.rot.inverse() * (state.pos - self.built.pose.pos)).y
    }
    fn panel(&self, rides: bool, floor: u8) -> Option<&'static Panel> {
        self.lift.panels.iter().find(|p| p.rides == rides && p.buttons.contains(&floor))
    }
    /// Stands before the buttons: those in the car at floor `n`, or the one on the landing there. `aside` is along the plate.
    fn stand(&mut self, who: AccountId, rides: bool, n: u8, aside: f64) {
        let p = self.panel(rides, n).unwrap();
        let turn = DQuat::from_rotation_y(p.yaw.to_radians());
        let at = p.at + turn * DVec3::new(aside, 0.0, 0.5);
        self.g.move_person(who, self.built.out(DVec3 { y: self.floor(n) + 0.05, ..at }, DQuat::IDENTITY));
    }
    fn press(&mut self, who: AccountId, n: u8) -> Result<(), Refusal> {
        self.g.request(who, TxId(rand::random()), Action::Interact { target: self.target, point: format!("{}:{n}", self.lift.name) })
    }
    fn wait(&mut self, seconds: f64) {
        for _ in 0..(seconds * 30.0) as u32 {
            self.g.step(|_, _| Control::None);
        }
    }
    /// A whole trip, with the doors.
    fn trip(&self) -> f64 {
        self.lift.seconds + 4.0
    }
    fn is_at(&self, who: AccountId, n: u8, what: &str) {
        let off = self.height(who) - self.floor(n);
        assert!(off.abs() < 0.3, "{}: {what}, {who:?} is {off:.2} m from floor {n}", self.name());
    }
    /// What `who` has heard of the lift since the last time anybody asked.
    fn heard(&mut self, who: AccountId) -> Vec<(String, f32)> {
        let (target, lift) = (self.target, &self.lift.name);
        let all = self.g.take_out().into_iter().filter(|(w, _)| *w == who);
        all.filter_map(|(_, m)| match m {
            ToClient::Event(GameEvent::PointChanged { target: t, point, open }) if t == target && point.starts_with(lift.as_str()) => Some((point, open)),
            _ => None,
        }).collect()
    }
}

/// Every lift with buttons, one of each building.
fn all() -> Vec<(&'static Built, &'static Point)> {
    let mut out: Vec<(&Built, &Point)> = Vec::new();
    for b in tl_sim::scene() {
        for p in b.place.points.iter().filter(|p| p.kind == "lift" && p.moves() && !p.panels.is_empty()) {
            if !out.iter().any(|(o, q)| o.name == b.name && q.name == p.name) {
                out.push((b, p));
            }
        }
    }
    out
}

fn shaft(disk: &MemoryStorage, built: &'static Built, lift: &'static Point) -> Shaft {
    let mut g = game(disk);
    for (who, name) in [(ANN, "Ann"), (BOB, "Bob"), (EVE, "Eve")] {
        g.join(who, name).unwrap();
    }
    let target = g.building_named(built.name).unwrap();
    Shaft { g, built, lift, target }
}

fn there_and_back(s: &mut Shaft) {
    let trip = s.trip();
    // Up and down again alone.
    s.stand(ANN, true, 0, 0.0);
    s.wait(0.5);
    s.press(ANN, 1).unwrap();
    s.wait(trip);
    s.is_at(ANN, 1, "sent to the other floor");
    s.press(ANN, 0).unwrap();
    s.wait(trip);
    s.is_at(ANN, 0, "sent back");

    let landings = s.panel(false, 1).is_some_and(|p| p.buttons.len() == 1);
    // Two in the car, and a third calls it back from where they left: they get there first.
    s.stand(ANN, true, 0, -0.3);
    s.stand(BOB, true, 0, 0.35);
    if landings {
        s.stand(EVE, false, 0, 0.0);
    }
    s.wait(0.5);
    s.press(BOB, 1).unwrap();
    s.wait(s.lift.seconds * 0.5 + 1.0);
    let mid = (s.height(ANN) - s.floor(0)) / s.lift.travel.y;
    assert!((0.1..0.9).contains(&mid), "{}: half way is {mid}", s.name());
    if landings {
        assert_eq!(s.press(EVE, 1), Err(Refusal::TooFar), "{}: that button is in the car", s.name());
        s.press(EVE, 0).unwrap();
    }
    s.wait(s.lift.seconds * 0.5 + 2.5);
    s.is_at(ANN, 1, "with Bob");
    s.is_at(BOB, 1, "with Ann");
    if landings {
        s.is_at(EVE, 0, "waiting");
        s.wait(trip + 6.0);
        s.is_at(ANN, 0, "after Eve's call");
        s.is_at(EVE, 0, "still waiting");
        // And from the other landing.
        s.stand(EVE, false, 1, 0.0);
        s.wait(0.5);
        s.press(EVE, 1).unwrap();
        s.wait(trip);
        s.is_at(ANN, 1, "called from the far floor");
    }
    s.press(ANN, 0).unwrap();
    s.wait(trip);
    s.is_at(ANN, 0, "down at the end");
}

fn come_and_go(s: &mut Shaft) {
    let trip = s.trip();
    s.stand(ANN, true, 0, -0.3);
    s.stand(BOB, true, 0, 0.35);
    s.wait(0.5);
    s.press(ANN, 1).unwrap();
    s.wait(s.lift.seconds * 0.5 + 1.0);
    // Somebody who comes half way hears where it is before they hear where it goes, and which button is lit.
    s.g.leave(BOB);
    s.g.take_out();
    s.g.join(BOB, "Bob").unwrap();
    s.g.step(|_, _| Control::None);
    let heard = s.heard(BOB);
    let lift = s.lift.name.clone();
    let mine: Vec<f32> = heard.iter().filter(|(n, _)| *n == lift).map(|h| h.1).collect();
    let now = ((s.height(ANN) - s.floor(0)) / s.lift.travel.y) as f32;
    assert!(mine.len() == 2 && (mine[0] - now).abs() < 0.05 && mine[1] == 1.0, "{}: heard {heard:?} at {now}", s.name());
    assert!(heard.contains(&(format!("{lift}:1"), 1.0)), "{}: {heard:?}", s.name());
    s.wait(trip);
    s.is_at(BOB, 1, "come back half way");

    // Bob goes home half way down. When he comes back it has long arrived.
    s.press(ANN, 0).unwrap();
    s.wait(s.lift.seconds * 0.5 + 1.0);
    s.g.quit(BOB);
    s.wait(trip + 15.0);
    s.g.join(BOB, "Bob").unwrap();
    s.wait(2.0);
    s.is_at(BOB, 0, "come back to a lift with Ann in it");

    // He goes home at the far floor, and it leaves for the other without him: nobody is in it, so it comes for him.
    s.press(BOB, 1).unwrap();
    s.wait(trip);
    s.g.quit(BOB);
    s.wait(15.0);
    s.press(ANN, 0).unwrap();
    s.wait(trip);
    s.is_at(ANN, 0, "without Bob");
    let far = s.built.pose.pos + s.built.pose.rot * (s.lift.origin + DVec3::new(0.0, 400.0, 0.0));
    s.g.move_person(ANN, tl_core::Pose { pos: far, ..s.built.pose });
    s.g.quit(ANN);
    s.wait(8.0);
    s.g.join(BOB, "Bob").unwrap();
    s.wait(2.0);
    let (at, ends) = (s.height(BOB), [s.floor(0), s.floor(1)]);
    assert!(ends.iter().any(|f| (at - f).abs() < 0.3), "{}: back in an empty shaft at {at}, not {ends:?}", s.name());
}

/// As many at once as the machine has hands for.
fn each(check: impl Fn(&mut Shaft) + Sync) {
    tl_world::set_outposts(true);
    let lifts = all();
    assert!(lifts.len() >= 13, "{}", lifts.len());
    let next = std::sync::atomic::AtomicUsize::new(0);
    std::thread::scope(|t| {
        for _ in 0..std::thread::available_parallelism().map_or(2, |n| n.get()) {
            t.spawn(|| {
                while let Some((b, p)) = lifts.get(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed)) {
                    check(&mut shaft(&MemoryStorage::new(), b, p));
                }
            });
        }
    });
}

#[test]
fn every_lift_goes_there_and_back() {
    each(there_and_back);
}

#[test]
fn people_come_and_go_while_lifts_move() {
    each(come_and_go);
}

#[test]
fn whoever_was_up_in_a_lift_when_the_server_stopped_is_not_in_an_empty_shaft() {
    tl_world::set_outposts(true);
    let (b, p) = all().into_iter().find(|(b, _)| b.name == "hale_prison").unwrap();
    let disk = MemoryStorage::new();
    let mut s = shaft(&disk, b, p);
    s.stand(ANN, true, 0, 0.0);
    s.wait(0.5);
    s.press(ANN, 1).unwrap();
    s.wait(s.trip());
    s.is_at(ANN, 1, "before");
    s.g.quit(ANN);
    s.wait(15.0);
    drop(s);
    disk.restart();
    let mut g = game(&disk);
    g.join(ANN, "Ann").unwrap();
    let target = g.building_named(b.name).unwrap();
    let mut s = Shaft { g, built: b, lift: p, target };
    s.wait(2.0);
    s.is_at(ANN, 1, "after");
    s.press(ANN, 0).unwrap();
    s.wait(s.trip());
    s.is_at(ANN, 0, "and down again");
}
