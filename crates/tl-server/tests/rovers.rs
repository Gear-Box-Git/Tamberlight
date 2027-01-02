//! Rovers: getting one in a test world, driving it, two people in it, carrying it in a hold and keeping it.

use std::{collections::HashMap, path::Path};
use glam::DVec3;
use tl_core::{msg::*, person::Stance, rover::DriveInput, test::TestAsk, AccountId, EntityId, FrameId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::Own;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type Play = Game<MemoryStorage>;

fn open(disk: &MemoryStorage, who: &[AccountId]) -> Play {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    g.start = Start::Flat;
    g.allow_tests();
    g.turn_on(Preview::Rovers).unwrap();
    who.iter().for_each(|a| _ = g.join(*a, "Someone").unwrap());
    g
}

fn ask(g: &mut Play, who: AccountId, a: Action) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), a)
}
fn test(g: &mut Play, who: AccountId, a: TestAsk) {
    ask(g, who, Action::Test(a.clone())).unwrap_or_else(|e| panic!("{a:?}: {e:?}"));
}
/// Everyone does the same: those not at a wheel cannot drive, so it does nothing to them.
fn run(g: &mut Play, seconds: f64, c: Control) {
    (0..(seconds * 30.0) as u32).for_each(|_| g.step(|_, _| c.clone()));
}
fn still(g: &mut Play, seconds: f64) {
    run(g, seconds, Control::None);
}
fn go(throttle: f64) -> Control {
    Control::Drive(DriveInput { throttle, ..Default::default() })
}
fn me(g: &Play, who: AccountId) -> EntityState {
    let here = g.where_is(who).unwrap();
    let people = g.snapshot(who).unwrap().0.entities.into_iter().filter(|e| e.person.is_some() && e.pose.frame == here.frame);
    people.min_by(|a, b| a.pose.pos.distance(here.pos).total_cmp(&b.pose.pos.distance(here.pos))).unwrap()
}
fn at(g: &Play, who: AccountId) -> (EntityId, tl_sim::rover::RoverState) {
    let (id, s) = g.rover(who).expect("a rover");
    (id, *s)
}
fn sit(g: &mut Play, who: AccountId, rover: EntityId, seat: &str) -> Result<(), Refusal> {
    ask(g, who, Action::Interact { target: rover, point: seat.into() })
}

/// Into the passenger's seat, which is on the far side: the rover is turned round for it, and back.
fn sit_far(g: &mut Play, who: AccountId, rover: EntityId) {
    for _ in 0..2 {
        if sit(g, who, rover, "seat_passenger").is_err() {
            assert!(!g.snapshot(who).unwrap().0.entities.is_empty());
        }
        let r = g.rover_mut(ANN).unwrap();
        r.pose.rot *= glam::DQuat::from_rotation_y(std::f64::consts::PI);
    }
    still(g, 0.1);
    assert_eq!(me(g, who).person.unwrap().stance, Stance::Seated);
}

/// Ann on Oru's salt flat beside her Tern, with a rover in front of her, and everyone else near.
fn out(disk: &MemoryStorage, who: &[AccountId]) -> Play {
    let mut g = open(disk, who);
    test(&mut g, ANN, TestAsk::Go { to: "wild/salt_flat".into(), ship: true });
    for w in who {
        test(&mut g, *w, TestAsk::Go { to: "wild/salt_flat".into(), ship: false });
    }
    still(&mut g, 1.0);
    test(&mut g, ANN, TestAsk::Rover { model: "cob".into(), load: None });
    still(&mut g, 2.0);
    // A few steps, until the seat is within reach.
    let walk = Control::Foot(FootInput { move_dir: DVec3::NEG_Z, ..Default::default() });
    run(&mut g, 1.2, walk);
    still(&mut g, 0.5);
    g
}

#[test]
fn two_people_drive_off_and_get_out_again() {
    let mut g = out(&MemoryStorage::new(), &[ANN, BOB]);
    let (rover, start) = at(&g, ANN);
    assert!(start.asleep, "does not stand still: {start:?}");
    assert_eq!(sit(&mut g, BOB, rover, "seat_driver"), Err(Refusal::NotAllowed), "it is not Bob's");
    assert_eq!(sit(&mut g, ANN, rover, "seat_roof"), Err(Refusal::Invalid));
    sit(&mut g, ANN, rover, "seat_driver").unwrap();
    assert_eq!(sit(&mut g, ANN, rover, "seat_passenger"), Err(Refusal::Busy));
    sit_far(&mut g, BOB, rover);
    still(&mut g, 0.2);
    assert!(matches!(g.snapshot(ANN).unwrap().1, Some(Own::Rover { id, .. }) if id == rover));
    assert!(matches!(g.snapshot(BOB).unwrap().1, Some(Own::Person { .. })), "Bob does not drive");
    run(&mut g, 6.0, go(1.0));
    let (_, now) = at(&g, ANN);
    assert!(now.pose.pos.distance(start.pose.pos) > 25.0 && now.speed() > 6.0, "{now:?}");
    for who in [ANN, BOB] {
        let p = me(&g, who);
        assert!(p.pose.pos.distance(now.pose.pos) < 1.0 && p.person.unwrap().stance == Stance::Seated, "{who:?} was left behind");
        assert_eq!(ask(&mut g, who, Action::LeaveSeat), Err(Refusal::Busy), "nobody jumps off at speed");
    }
    still(&mut g, 6.0);
    let (_, now) = at(&g, ANN);
    assert!(now.speed().abs() < 0.1, "the brakes do not hold: {}", now.speed());
    assert!(now.charge < start.charge);
    for who in [ANN, BOB] {
        ask(&mut g, who, Action::LeaveSeat).unwrap();
    }
    still(&mut g, 1.0);
    for who in [ANN, BOB] {
        let p = me(&g, who);
        let far = p.pose.pos.distance(now.pose.pos);
        assert!(p.person.unwrap().stance == Stance::Stand && far > 0.9 && far < 3.5, "{who:?}: {far}, {p:?}");
    }
}

/// Nobody drives from the passenger's seat, whatever their client sends.
#[test]
fn only_the_one_at_the_wheel_drives() {
    let mut g = out(&MemoryStorage::new(), &[ANN, BOB]);
    let (rover, start) = at(&g, ANN);
    sit_far(&mut g, BOB, rover);
    run(&mut g, 2.0, go(1.0));
    assert!(at(&g, ANN).1.pose.pos.distance(start.pose.pos) < 0.05);
}

#[test]
fn what_a_client_sends_is_cleaned() {
    let clean = |throttle, steer, lamps| tl_net::clean_control(Control::Drive(DriveInput { throttle, steer, brake: false, lamps }));
    assert!(matches!(clean(f64::NAN, f64::INFINITY, 1), Control::Drive(d) if d.throttle == 0.0 && d.steer.abs() <= 1.0));
    assert!(matches!(clean(1e9, -1e9, 200), Control::Drive(d) if d.throttle == 1.0 && d.steer == -1.0 && d.lamps == 2));
}

#[test]
fn one_that_lies_on_its_roof_is_put_on_its_wheels() {
    let mut g = out(&MemoryStorage::new(), &[ANN]);
    let (rover, s) = at(&g, ANN);
    assert_eq!(sit(&mut g, ANN, rover, "right"), Err(Refusal::Invalid), "it stands");
    let r = g.rover_mut(ANN).unwrap();
    r.pose.rot *= glam::DQuat::from_rotation_z(std::f64::consts::PI);
    r.pose.pos += s.pose.up() * 2.2;
    r.asleep = false;
    still(&mut g, 4.0);
    assert!(at(&g, ANN).1.pose.up().dot(s.pose.up()) < 0.2, "the gyros are not that strong");
    sit(&mut g, ANN, rover, "right").unwrap();
    still(&mut g, 2.0);
    assert!(at(&g, ANN).1.pose.up().dot(s.pose.up()) > 0.9);
}

/// In the hold it goes where the ship goes, weighs what it weighs, and holds the door open.
#[test]
fn a_ship_carries_it_and_it_is_still_there_after_a_restart() {
    let disk = MemoryStorage::new();
    let mut g = out(&disk, &[ANN]);
    let item = g.jobs().player(ANN).unwrap().first_ship;
    let ship = g.ship(item).unwrap().0;
    let light = g.ship(item).unwrap().1.cargo.mass;
    let hold = tl_sim::cabin::cabin("tern").unwrap();
    let door = hold.door("door_cargo").unwrap();
    let foot = hold.entries.iter().find(|e| hold.way_in(e).is_some_and(|w| w.name == door.name)).unwrap();
    let inward = (door.pos - foot.pos).with_y(0.0).normalize();
    let r = g.rover_mut(ANN).unwrap();
    *r = tl_sim::rover::RoverState::new(tl_core::Pose { frame: FrameId::Interior(ship), pos: door.pos + inward * 2.6 + DVec3::Y * 0.3, rot: glam::DQuat::from_rotation_arc(DVec3::NEG_Z, inward) });
    r.charge = 0.5;
    still(&mut g, 3.0);
    let s = at(&g, ANN).1;
    assert!(s.pose.frame == FrameId::Interior(ship) && s.asleep && s.pose.up().y > 0.99, "{s:?}");
    assert!(g.ship(item).unwrap().1.cargo.mass - light > 400.0, "weighs nothing");
    assert!(s.charge > 0.5, "the ship does not charge it");
    // She flies off with it.
    g.ship_mut(item).unwrap().pose.pos *= 1.01;
    g.ship_mut(item).unwrap().vel = Velocity::default();
    still(&mut g, 2.0);
    let flown = at(&g, ANN).1;
    assert!(flown.pose.frame == s.pose.frame && flown.pose.pos.distance(s.pose.pos) < 0.1, "{flown:?}");
    g.save();
    drop(g);

    let mut g = open(&disk, &[ANN]);
    still(&mut g, 2.0);
    let back = at(&g, ANN).1;
    let ship = g.ship(item).unwrap().0;
    assert!(back.pose.frame == FrameId::Interior(ship) && back.pose.pos.distance(flown.pose.pos) < 0.1, "{back:?}");
    assert!((back.charge - flown.charge).abs() < 0.02);
}

/// One that has rolled out of a hold in open space floats beside the ship, and a restart does not lose it.
#[test]
fn one_afloat_beside_a_ship_is_still_there_after_a_restart() {
    let disk = MemoryStorage::new();
    let mut g = out(&disk, &[ANN]);
    let item = g.jobs().player(ANN).unwrap().first_ship;
    let ship = g.ship(item).unwrap().0;
    g.ship_mut(item).unwrap().pose.pos *= 3.0;
    g.ship_mut(item).unwrap().vel = Velocity::default();
    let pose = tl_core::Pose { frame: FrameId::Beside(ship), pos: DVec3::new(25.0, 2.0, 0.0), rot: glam::DQuat::IDENTITY };
    *g.rover_mut(ANN).unwrap() = tl_sim::rover::RoverState::new(pose);
    still(&mut g, 0.5);
    let afloat = at(&g, ANN).1;
    assert_eq!(afloat.pose.frame, FrameId::Beside(ship));
    g.save();
    drop(g);
    let mut g = open(&disk, &[ANN]);
    still(&mut g, 0.5);
    let back = at(&g, ANN).1;
    assert_eq!(back.pose.frame, FrameId::Beside(g.ship(item).unwrap().0));
    assert!(back.pose.pos.distance(afloat.pose.pos) < 2.0, "{back:?}");
}

#[test]
fn whoever_was_in_one_when_the_server_stopped_stands_beside_it() {
    let disk = MemoryStorage::new();
    let mut g = out(&disk, &[ANN]);
    let (rover, s) = at(&g, ANN);
    sit(&mut g, ANN, rover, "seat_driver").unwrap();
    still(&mut g, 0.5);
    g.save();
    drop(g);
    let mut g = open(&disk, &[ANN]);
    still(&mut g, 2.0);
    let p = me(&g, ANN);
    assert_eq!(p.person.unwrap().stance, Stance::Stand, "{p:?}");
    assert!(p.pose.pos.distance(s.pose.pos) < 5.0, "{:?} {:?}", p.pose, s.pose);
    assert!(at(&g, ANN).1.pose.pos.distance(s.pose.pos) < 0.2);
}

#[test]
fn leaving_the_game_at_the_wheel_stops_it() {
    let mut g = out(&MemoryStorage::new(), &[ANN, BOB]);
    let (rover, _) = at(&g, ANN);
    sit(&mut g, ANN, rover, "seat_driver").unwrap();
    run(&mut g, 4.0, go(1.0));
    g.leave(ANN);
    still(&mut g, 90.0);
    assert!(at(&g, ANN).1.speed().abs() < 0.1);
}

#[test]
fn without_the_preview_there_are_none() {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    g.allow_tests();
    g.join(ANN, "Ann").unwrap();
    assert!(ask(&mut g, ANN, Action::Test(TestAsk::Rover { model: "cob".into(), load: None })).is_err());
    assert!(ask(&mut g, ANN, Action::Test(TestAsk::Rover { model: "../cob".into(), load: None })).is_err());
}

/// Behind a rover, within reach of its bed.
fn behind(r: &tl_sim::rover::RoverState) -> Pose {
    Pose { pos: r.pose.pos + r.pose.rot * DVec3::new(0.0, 0.05, 2.5), ..r.pose }
}
/// The crate there is, when there is one.
fn the_crate(g: &Play) -> (EntityId, tl_server::work::Crate) {
    let mut all = g.crates().crates();
    let (id, c) = all.next().expect("a crate");
    assert!(all.next().is_none());
    (id, c.clone())
}
/// Into someone's hands, from whichever side it can be reached.
fn lift(g: &mut Play, who: AccountId, id: EntityId, at: &Pose) {
    let sides = [DVec3::Z, DVec3::NEG_Z, DVec3::X, DVec3::NEG_X];
    let took = sides.into_iter().any(|side| {
        g.move_person(who, Pose { pos: at.pos + side * 1.2 + DVec3::Y * 0.05, rot: glam::DQuat::IDENTITY, ..*at });
        ask(g, who, Action::PickUp { item: id }).is_ok()
    });
    assert!(took, "nobody reaches it");
}
/// Takes the crate out of the Tern's hold in Ann's hands and puts it on her rover.
fn load(g: &mut Play) -> EntityId {
    test(g, ANN, TestAsk::Crates { good: "tea_and_coffee".into(), count: 1 });
    still(g, 0.1);
    let (id, c) = the_crate(g);
    lift(g, ANN, id, &c.pose);
    let r = at(g, ANN).1;
    g.move_person(ANN, behind(&r));
    still(g, 0.1);
    let front = Pose { pos: r.pose.pos + r.pose.rot * DVec3::new(0.0, 0.0, 1.7), ..r.pose };
    ask(g, ANN, Action::Place { pose: front, strap: true }).unwrap();
    still(g, 0.5);
    id
}
/// How far the crate is from where it goes on the bed.
fn off(g: &Play) -> f64 {
    let (r, c) = (at(g, ANN).1, the_crate(g).1);
    assert_eq!(r.pose.frame, c.pose.frame);
    tl_sim::rover::rover_spec("cob").unwrap().bed(&r.pose, 0).unwrap().pos.distance(c.pose.pos)
}

#[test]
fn a_crate_rides_on_the_bed_and_comes_off_again() {
    let mut g = out(&MemoryStorage::new(), &[ANN, BOB]);
    let (rover, start) = at(&g, ANN);
    let id = load(&mut g);
    let c = the_crate(&g).1;
    assert!(c.strapped && c.on.map(|o| o.0) == Some(rover) && off(&g) < 1e-9, "{c:?}");
    g.move_person(ANN, tl_sim::rover::rover_spec("cob").unwrap().seat_pose("seat_driver", &at(&g, ANN).1.pose).map(|p| Pose { pos: p.pos - p.rot * DVec3::X * 1.1, ..p }).unwrap());
    sit(&mut g, ANN, rover, "seat_driver").unwrap();
    g.take_out();
    run(&mut g, 5.0, go(1.0));
    assert!(off(&g) < 1e-9, "left behind");
    assert!(at(&g, ANN).1.pose.pos.distance(start.pose.pos) > 15.0);
    still(&mut g, 6.0);
    ask(&mut g, ANN, Action::LeaveSeat).unwrap();
    // Not hers to take, and nobody else's rover to load.
    let r = at(&g, ANN).1;
    g.move_person(BOB, behind(&r));
    assert_eq!(ask(&mut g, BOB, Action::PickUp { item: id }), Err(Refusal::NotAllowed));
    g.move_person(BOB, Pose { pos: r.pose.pos + r.pose.up() + r.pose.forward() * 9.0, ..r.pose });
    g.move_person(ANN, behind(&r));
    ask(&mut g, ANN, Action::PickUp { item: id }).unwrap();
    still(&mut g, 0.1);
    let c = the_crate(&g).1;
    assert!(c.on.is_none() && !c.strapped && c.held == Some(ANN), "{c:?}");
    let beside = Pose { pos: r.pose.pos + r.pose.rot * DVec3::new(0.0, 0.0, 3.4), ..r.pose };
    ask(&mut g, ANN, Action::Place { pose: beside, strap: false }).unwrap();
    still(&mut g, 0.5);
    assert!(the_crate(&g).1.held.is_none());
}

#[test]
fn a_bed_takes_one_crate_and_only_from_those_who_may_drive() {
    let mut g = out(&MemoryStorage::new(), &[ANN, BOB]);
    load(&mut g);
    let r = at(&g, ANN).1;
    test(&mut g, ANN, TestAsk::Crates { good: "tea_and_coffee".into(), count: 1 });
    test(&mut g, BOB, TestAsk::Go { to: "wild/salt_flat".into(), ship: true });
    test(&mut g, BOB, TestAsk::Crates { good: "tea_and_coffee".into(), count: 1 });
    still(&mut g, 0.1);
    let front = Pose { pos: r.pose.pos + r.pose.rot * DVec3::new(0.0, 0.0, 1.7), ..r.pose };
    for who in [ANN, BOB] {
        let (id, c) = g.crates().crates().filter(|(_, c)| c.on.is_none() && c.held.is_none()).find(|(_, c)| g.jobs().ledger().holder(c.item).unwrap().owner == who).map(|(i, c)| (i, c.clone())).unwrap();
        lift(&mut g, who, id, &c.pose);
        g.move_person(who, behind(&r));
        let refused = ask(&mut g, who, Action::Place { pose: front, strap: true });
        assert_eq!(refused, Err(if who == ANN { Refusal::NoSpace } else { Refusal::Invalid }));
        g.move_person(who, Pose { pos: r.pose.pos + r.pose.rot * DVec3::new(6.0, 0.3, 6.0), ..r.pose });
    }
    assert_eq!(g.crates().crates().filter(|(_, c)| c.on.is_some()).count(), 1);
}

#[test]
fn a_loaded_rover_keeps_its_crate_through_a_hold_and_a_restart() {
    let disk = MemoryStorage::new();
    let mut g = out(&disk, &[ANN]);
    load(&mut g);
    let item = g.jobs().player(ANN).unwrap().first_ship;
    for aboard in [false, true] {
        if aboard {
            let ship = g.ship(item).unwrap().0;
            let light = g.ship(item).unwrap().1.cargo.mass;
            let hold = tl_sim::cabin::cabin("tern").unwrap();
            let door = hold.door("door_cargo").unwrap();
            let foot = hold.entries.iter().find(|e| hold.way_in(e).is_some_and(|w| w.name == door.name)).unwrap();
            let inward = (door.pos - foot.pos).with_y(0.0).normalize();
            let pose = Pose { frame: FrameId::Interior(ship), pos: door.pos + inward * 2.6 + DVec3::Y * 0.3, rot: glam::DQuat::from_rotation_arc(DVec3::NEG_Z, inward) };
            *g.rover_mut(ANN).unwrap() = tl_sim::rover::RoverState::new(pose);
            still(&mut g, 3.0);
            let more = g.ship(item).unwrap().1.cargo.mass - light;
            assert!(more > 540.0, "the ship feels only {more} kg");
        }
        assert!(off(&g) < 1e-9);
        let was = the_crate(&g).1;
        g.save();
        drop(g);
        g = open(&disk, &[ANN]);
        still(&mut g, 1.0);
        let now = the_crate(&g).1;
        assert!(now.item == was.item && now.strapped && now.on.is_some() && off(&g) < 1e-9, "{now:?}");
        assert_eq!(matches!(now.pose.frame, FrameId::Interior(_)), aboard);
    }
}

#[test]
fn a_test_world_gives_one_loaded() {
    let mut g = out(&MemoryStorage::new(), &[ANN]);
    let rover = |good: &str| Action::Test(TestAsk::Rover { model: "cob".into(), load: Some(good.into()) });
    assert_eq!(ask(&mut g, ANN, rover("tea_and_coffee_tonne")), Err(Refusal::NoSpace), "freight is too large");
    for _ in 0..2 {
        ask(&mut g, ANN, rover("tea_and_coffee")).unwrap();
        still(&mut g, 1.0);
        assert!(the_crate(&g).1.on.is_some() && off(&g) < 1e-9);
    }
}

const HERE: Pose = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: glam::DQuat::IDENTITY };

/// Four places, filled one by one from beside it, each crate in its own, through a drive and a restart.
#[test]
fn a_tug_takes_four_crates_and_keeps_each_in_its_place() {
    let disk = MemoryStorage::new();
    let mut g = out(&disk, &[ANN]);
    test(&mut g, ANN, TestAsk::Rover { model: "ox".into(), load: Some("tea_and_coffee".into()) });
    test(&mut g, ANN, TestAsk::Crates { good: "tea_and_coffee".into(), count: 3 });
    still(&mut g, 1.5);
    let ox = |g: &Play| {
        let who = g.jobs().rovers().into_iter().find(|r| r.2 == "ox").unwrap().0;
        g.crates().crates().filter_map(|(id, c)| c.on.filter(|o| o.1 == who).map(|o| (o.2, id, c.clone()))).collect::<Vec<_>>()
    };
    assert_eq!(ox(&g).len(), 2, "half of them are full to begin with");
    let spec = tl_sim::rover::rover_spec("ox").unwrap();
    let whole = |g: &Play| {
        let mut all = ox(g);
        all.sort_by_key(|c| c.0);
        let back = all[0].2.pose;
        for (place, _, c) in &all {
            let apart = spec.bed(&HERE, *place).unwrap().pos - spec.bed(&HERE, all[0].0).unwrap().pos;
            assert!((back.pos + back.rot * apart).distance(c.pose.pos) < 1e-6, "{c:?}");
        }
        all.iter().map(|c| (c.0, c.2.item)).collect::<Vec<_>>()
    };
    for n in 3..=5 {
        let (id, c) = g.crates().crates().find(|(_, c)| c.on.is_none() && c.held.is_none()).map(|(i, c)| (i, c.clone())).unwrap();
        lift(&mut g, ANN, id, &c.pose);
        let first = ox(&g).into_iter().find(|c| c.0 == 0).unwrap().2.pose;
        let root = Pose { pos: first.pos - first.rot * spec.bed(&HERE, 0).unwrap().pos, ..first };
        g.move_person(ANN, Pose { pos: root.pos + root.rot * DVec3::new(0.3, 0.1, 2.2), ..root });
        still(&mut g, 0.1);
        let near = Pose { pos: root.pos + root.rot * DVec3::new(0.2, 0.6, 1.5), ..root };
        let done = ask(&mut g, ANN, Action::Place { pose: near, strap: true });
        assert_eq!(done, if n > 4 { Err(Refusal::NoSpace) } else { Ok(()) }, "crate {n}");
    }
    still(&mut g, 0.5);
    let was = whole(&g);
    assert_eq!(was.iter().map(|c| c.0).collect::<Vec<_>>(), [0, 1, 2, 3]);
    g.save();
    drop(g);
    g = open(&disk, &[ANN]);
    still(&mut g, 1.0);
    assert_eq!(whole(&g), was, "each where it was");
}

#[test]
fn a_snow_bike_carries_two_people_and_no_crate() {
    let mut g = out(&MemoryStorage::new(), &[ANN]);
    let bike = |load: Option<&str>| Action::Test(TestAsk::Rover { model: "wisp".into(), load: load.map(Into::into) });
    assert_eq!(ask(&mut g, ANN, bike(Some("tea_and_coffee"))), Err(Refusal::NoSpace));
    ask(&mut g, ANN, bike(None)).unwrap();
    still(&mut g, 1.0);
    assert!(g.crates().crates().all(|(_, c)| c.on.is_none()));
    assert_eq!(g.jobs().rovers().len(), 2);
}
