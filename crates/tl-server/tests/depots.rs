//! Crates go from one depot to the other and back. A file of its own, because outposts are there for the whole
//! program.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, AccountId, EntityId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{bought_id, Content, Ctx, Jobs};
use tl_ledger::{Ledger, MemoryStorage, Place as Held};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Built};

type G = Game<MemoryStorage>;
const ANN: AccountId = AccountId(7_300);
const BOB: AccountId = AccountId(7_301);
const DOCKS: (&str, &str, &str) = ("harrow_depot", "term_manifest", "harrow_depot.dock");
const HALL: (&str, &str, &str) = ("corrin_hall", "term_port_freight", "corrin_hall.freight");

fn place(name: &str) -> &'static Built {
    scene().iter().find(|b| b.name == name).unwrap()
}
/// `crates` of Ann's own wait on the docks, and one of Bob's.
fn open(disk: &MemoryStorage, crates: u128, credits: i64) -> (G, Vec<ItemId>, ItemId) {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let content = || Content::load(&data).unwrap();
    let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), content()).unwrap();
    for who in [ANN, BOB] {
        j.new_player(who).unwrap();
    }
    if credits > 0 {
        j.grant(Ctx::new(TxId(1), 1), ANN, credits).unwrap();
    }
    for n in 0..=crates {
        j.dug(Ctx::new(TxId(10 + n), 1), if n == crates { BOB } else { ANN }, "lampglass", Some(DOCKS.2)).unwrap();
    }
    drop(j);
    (start(disk), (0..crates).map(|n| bought_id(TxId(10 + n), 0)).collect(), bought_id(TxId(10 + crates), 0))
}
fn start(disk: &MemoryStorage) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    g.start = Start::Flat;
    g.turn_on(Preview::Outposts).unwrap();
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    g
}
fn run(g: &mut G, seconds: u32) {
    (0..seconds * 30).for_each(|_| g.step(|_, _| Control::None));
}
/// Puts someone at a desk. Gives the building's number.
fn stand(g: &mut G, who: AccountId, at: (&str, &str, &str)) -> EntityId {
    let b = place(at.0);
    g.take_out();
    g.move_person(who, b.out(b.place.point(at.1).unwrap().at + DVec3::Y * 0.05, DQuat::IDENTITY));
    run(g, 1);
    let seen = g.take_out().into_iter().filter(|(w, _)| *w == who);
    seen.filter_map(|(_, m)| if let ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } = m { (name == at.0).then_some(id) } else { None }).next().unwrap_or_else(|| {
        let me = match g.snapshot(who).unwrap().1 { Some(tl_sim::Own::Person { id, .. }) => id, _ => panic!() };
        g.sight().look(me, &[]).into_iter().find(|i| g.request(who, TxId(rand::random()), Action::Interact { target: *i, point: at.1.into() }).is_ok()).unwrap()
    })
}
fn ask(g: &mut G, who: AccountId, den: EntityId, at: (&str, &str, &str)) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), Action::Interact { target: den, point: at.1.into() })
}
fn site(g: &G, item: ItemId) -> Option<String> {
    if let Held::Site(s) = &g.jobs().ledger().holder(item)?.place { Some(s.clone()) } else { None }
}
fn pose(g: &G, item: ItemId) -> (EntityId, Pose) {
    g.crates().crates().find(|(_, c)| c.item == item).map(|(id, c)| (id, c.pose)).unwrap()
}

#[test]
fn crates_leave_one_depot_and_arrive_at_the_other_before_everybodys_eyes() {
    let disk = MemoryStorage::new();
    let (mut g, mine, bobs) = open(&disk, 3, 5_000);
    let hall = place(HALL.0);
    // Bob watches the floor at Corrin.
    stand(&mut g, BOB, HALL);
    let depot = stand(&mut g, ANN, DOCKS);
    let have = g.jobs().ledger().credits(ANN);
    ask(&mut g, ANN, depot, DOCKS).unwrap();
    run(&mut g, 110);
    assert!(mine.iter().all(|i| site(&g, *i).as_deref() == Some(DOCKS.2)), "they wait for the tug");
    assert_eq!(g.jobs().ledger().credits(ANN), have, "and cost nothing yet");
    let before: Vec<_> = mine.iter().map(|i| pose(&g, *i)).collect();
    assert!(before.iter().all(|(_, p)| p.frame == place(DOCKS.0).pose.frame));
    g.take_out();
    run(&mut g, 12);
    assert!(mine.iter().all(|i| site(&g, *i).as_deref() == Some(HALL.2)));
    assert_eq!(g.jobs().ledger().credits(ANN), have - 3 * (25 + 176));
    assert_eq!(site(&g, bobs).as_deref(), Some(DOCKS.2), "nobody sends what is not theirs");
    // Ann saw them go and Bob saw them come.
    let out = g.take_out();
    let gone = out.iter().filter(|(w, m)| *w == ANN && matches!(m, ToClient::Despawn { id } if before.iter().any(|b| b.0 == *id))).count();
    let came = out.iter().filter(|(w, m)| *w == BOB && matches!(m, ToClient::Spawn { kind: EntityKind::Crate { .. }, .. })).count();
    assert_eq!((gone, came), (3, 3));
    let floor = hall.place.volumes("job").find(|v| v.name == "freight_floor").unwrap();
    let there: Vec<Pose> = mine.iter().map(|i| pose(&g, *i).1).collect();
    for (i, p) in there.iter().enumerate() {
        let at = hall.pose.rot.inverse() * (p.pos - hall.pose.pos);
        assert!(p.frame == hall.pose.frame && floor.holds(at + DVec3::Y * 0.1), "off the floor: {at}");
        assert!(there[..i].iter().all(|o| o.pos.distance(p.pos) > 0.55), "one inside another");
    }
    // And back again, after a restart. Those in her hands stay with her.
    drop(g);
    let mut g = start(&disk);
    let den = stand(&mut g, ANN, HALL);
    let _ = ask(&mut g, ANN, den, HALL);
    let (id, at) = pose(&g, mine[0]);
    g.move_person(ANN, Pose { pos: at.pos + at.rot * DVec3::new(0.0, 0.05, 1.2), ..at });
    run(&mut g, 1);
    g.request(ANN, TxId(rand::random()), Action::PickUp { item: id }).unwrap();
    run(&mut g, 125);
    assert_eq!(site(&g, mine[0]), None, "still in her hands");
    assert!(mine[1..].iter().all(|i| site(&g, *i).as_deref() == Some(DOCKS.2)));
}

#[test]
fn a_tug_takes_only_what_is_paid_for_and_what_there_is_room_for() {
    let disk = MemoryStorage::new();
    let (mut g, mine, _) = open(&disk, 8, 50_000);
    let depot = stand(&mut g, ANN, DOCKS);
    ask(&mut g, ANN, depot, DOCKS).unwrap();
    ask(&mut g, ANN, depot, DOCKS).unwrap();
    run(&mut g, 125);
    let there = |g: &G| mine.iter().filter(|i| site(g, **i).as_deref() == Some(HALL.2)).count();
    assert_eq!(there(&g), 6, "no more than six on one floor");
    assert!(mine.iter().all(|i| g.jobs().ledger().holder(*i).unwrap().owner == ANN));
    // Without money nothing goes.
    let disk = MemoryStorage::new();
    let (mut g, mine, _) = open(&disk, 1, 0);
    let have = g.jobs().ledger().credits(ANN);
    let depot = stand(&mut g, ANN, DOCKS);
    let asked = ask(&mut g, ANN, depot, DOCKS);
    assert_eq!(asked.is_ok(), have >= 201, "{have}");
    run(&mut g, 125);
    assert_eq!(site(&g, mine[0]).as_deref(), Some(if have >= 201 { HALL.2 } else { DOCKS.2 }));
    // Too far from the desk.
    stand(&mut g, ANN, HALL);
    assert_eq!(ask(&mut g, ANN, depot, DOCKS), Err(Refusal::TooFar));
}
