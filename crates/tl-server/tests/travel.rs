//! Players going from one server to another, with no network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, ship::PilotInput, AccountId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{Content, ItemKind};
use tl_ledger::{Ledger, MemoryStorage, Place};
use tl_server::{game::{Game, Start}, preview::Preview, save::Kind};
use tl_sim::Own;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const CAT: AccountId = AccountId(1002);
type World = Game<MemoryStorage>;

fn open(disk: &MemoryStorage) -> World {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    game
}
fn wait(game: &mut World, ticks: u32) {
    for _ in 0..ticks {
        game.step(|_, _| Control::Pilot(PilotInput { gear_down: true, ..Default::default() }));
    }
}
/// A server with these players in their ships, standing in their hangars.
fn server(who: &[AccountId]) -> (MemoryStorage, World) {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    for a in who {
        game.join(*a, "Someone").unwrap();
    }
    wait(&mut game, 60);
    game.take_out();
    (disk, game)
}
fn ship(game: &World, who: AccountId) -> ItemId {
    game.jobs().player(who).unwrap().first_ship
}
fn place(game: &World, who: AccountId) -> Pose {
    game.ship(ship(game, who)).unwrap().1.pose
}
fn audit(disk: &MemoryStorage) -> usize {
    Ledger::open(disk.clone()).unwrap().audit().unwrap().items
}

#[test]
fn a_pilot_with_a_job_moves_to_a_busy_server_and_carries_on() {
    let (from, mut a) = server(&[ANN, CAT]);
    let (to, mut b) = server(&[BOB]);
    let offer = a.jobs().offers(ANN)[0].id;
    a.request(ANN, TxId(5), Action::AcceptJob { offer }).unwrap();
    wait(&mut a, 30);
    let crate_of = |g: &World| g.jobs().jobs_of(ANN).next().and_then(|j| j.waiting().next()).expect("a crate to deliver");
    let cargo = crate_of(&a);
    let (money, item, all) = (a.jobs().ledger().credits(ANN), ship(&a, ANN), audit(&from) + audit(&to));
    let state = a.ship(item).unwrap().1.clone();
    assert!(place(&b, BOB).pos.distance(state.pose.pos) < 5.0, "Bob is in the hangar she has at home");

    let parcel = a.pack(&[ANN], TxId(77), "b").unwrap();
    assert!(!a.has(ANN) && a.ship(item).is_none() && a.jobs().item(cargo).is_none());
    assert_eq!(a.join(ANN, "Ann"), Err(Refusal::Gone), "no second start for whoever comes back early");
    b.unpack(&parcel).unwrap();
    b.unpack(&parcel).unwrap();
    a.delivered(parcel.id).unwrap();
    assert!(a.parcels().unwrap().is_empty());
    assert_eq!(audit(&from) + audit(&to), all);

    for restarted in [false, true] {
        if restarted {
            b.save();
            b = open(&to);
            b.join(BOB, "Bob").unwrap();
        }
        b.join(ANN, "Ann").unwrap();
        wait(&mut b, 30);
        let (snap, own) = b.snapshot(ANN).unwrap();
        assert!(matches!(own, Some(Own::Ship { .. })) && snap.own_ship.is_some(), "at the controls again");
        assert_eq!(b.jobs().ledger().credits(ANN), money);
        assert_eq!(crate_of(&b), cargo);
        assert!(b.crates().crates().any(|(_, c)| c.item == cargo), "the crate is in the world");
        assert!(place(&b, ANN).pos.distance(place(&b, BOB).pos) > 30.0, "each in a hangar of their own");
        assert!((b.ship(item).unwrap().1.fuel - state.fuel).abs() < 1.0);
    }
    wait(&mut a, 30);
    assert!(a.jobs().player(CAT).is_some(), "Cat stays");
    a.save();
    assert!(open(&from).ship(item).is_none(), "not there after a restart either");
}

#[test]
fn nobody_leaves_in_flight_or_with_a_guest_aboard_and_nothing_changes() {
    let (disk, mut a) = server(&[ANN, BOB]);
    let before = audit(&disk);
    let home = place(&a, ANN);
    let hers = ship(&a, ANN);
    a.ship_mut(hers).unwrap().pose.pos += DVec3::new(0.0, 5_000.0, -9_000.0);
    wait(&mut a, 2);
    assert_eq!(a.pack(&[ANN], TxId(1), "b"), Err(Refusal::Busy));
    a.ship_mut(hers).unwrap().pose = home;
    a.ship_mut(hers).unwrap().vel = Default::default();
    wait(&mut a, 60);
    let aboard = FrameId::Interior(a.ship(hers).unwrap().0);
    a.move_person(BOB, Pose { frame: aboard, pos: DVec3::new(-1.2, -2.05, -9.0), rot: DQuat::IDENTITY });
    assert_eq!(a.pack(&[ANN], TxId(2), "b"), Err(Refusal::Busy), "Bob would be left in the air");
    assert_eq!(a.pack(&[BOB], TxId(3), "b"), Err(Refusal::Busy));
    assert!(a.parcels().unwrap().is_empty() && a.has(ANN) && audit(&disk) == before);

    // Together they can.
    let parcel = a.pack(&[ANN, BOB], TxId(4), "b").unwrap();
    let (to, mut b) = server(&[]);
    b.unpack(&parcel).unwrap();
    b.join(BOB, "Bob").unwrap();
    let Some(Own::Person { state, .. }) = b.snapshot(BOB).unwrap().1 else { panic!("on foot") };
    assert_eq!(state.frame, FrameId::Interior(b.ship(hers).unwrap().0), "still in her hold");
    assert_eq!((audit(&disk), audit(&to)), (0, 2));
}

#[test]
fn a_server_that_turns_them_away_leaves_them_where_they_were() {
    let (from, mut a) = server(&[ANN]);
    let (_, mut b) = server(&[]);
    let was = place(&a, ANN);
    let parcel = a.pack(&[ANN], TxId(9), "b").unwrap();
    b.turn_away(&parcel).unwrap();
    assert!(b.unpack(&parcel).is_err(), "never after that");
    // The first server stops before it hears.
    drop(a);
    let mut a = open(&from);
    let waiting = a.parcels().unwrap();
    assert_eq!(waiting, [parcel]);
    a.take_back(&waiting[0]).unwrap();
    a.join(ANN, "Ann").unwrap();
    assert!(place(&a, ANN).pos.distance(was.pos) < 0.5);
    assert_eq!(a.jobs().item(ship(&a, ANN)).unwrap().kind, ItemKind::Ship { model: "tern".into() });
    assert!(matches!(a.jobs().ledger().holder(ship(&a, ANN)).unwrap().place, Place::Site(_)));
    assert!(a.parcels().unwrap().is_empty());
}

#[test]
fn when_the_hangars_are_full_there_is_room_outside() {
    let (_, mut a) = server(&[ANN]);
    let others: Vec<_> = (0..5).map(|i| AccountId(2_000 + i)).collect();
    let (_, mut b) = server(&others);
    let parcel = a.pack(&[ANN], TxId(9), "b").unwrap();
    b.unpack(&parcel).unwrap();
    b.join(ANN, "Ann").unwrap();
    let nearest = others.iter().map(|o| place(&b, *o).pos.distance(place(&b, ANN).pos)).fold(f64::INFINITY, f64::min);
    assert!(nearest > 40.0, "{nearest}");
}

/// With residents and events on everywhere, nobody could be moved to their friends any more.
#[test]
fn nothing_that_every_world_has_keeps_anyone_from_moving() {
    tl_world::set_outposts(true);
    let (from, mut a) = server(&[ANN, CAT]);
    let (to, mut b) = server(&[BOB]);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    for g in [&mut a, &mut b] {
        g.data = Some(data.clone());
        g.market = Some(tl_market::MarketSpec::standard());
        Preview::open_in(Kind::Solo).for_each(|p| g.turn_on(p).unwrap());
        wait(g, 400);
    }
    let (hers, before) = (ship(&a, ANN), audit(&from) + audit(&to));
    let parcel = a.pack(&[ANN], TxId(31), "b").unwrap();
    b.unpack(&parcel).unwrap();
    a.delivered(parcel.id).unwrap();
    b.join(ANN, "Ann").unwrap();
    wait(&mut a, 400);
    wait(&mut b, 400);
    assert!(a.ship(hers).is_none() && b.ship(hers).is_some());
    assert!(a.jobs().player(ANN).is_none() && a.jobs().player(CAT).is_some());
    assert_eq!(audit(&from) + audit(&to), before);
}
