//! Ships that are not out: calling them up from under a port, and crowds that want more hangars than
//! there are.

use std::{collections::{BTreeMap, HashMap, HashSet}, path::Path, sync::Once};
use tl_core::{calls::*, msg::*, AccountId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, MemoryStorage, RecordChange, Storage};
use tl_server::game::{Game, Start};
use tl_sim::{pad_list, Own, ride::{cars, Car}, scene};
use tl_world::body::CORRIN;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type Play = Game<MemoryStorage>;

fn open(disk: &MemoryStorage) -> Play {
    static OUTPOSTS: Once = Once::new();
    OUTPOSTS.call_once(|| tl_world::set_outposts(true));
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Flat;
    game
}
/// Everything said about ships, by whom it was said to.
fn run(g: &mut Play, seconds: u64) -> Vec<(AccountId, ShipNews)> {
    (0..seconds * 30).for_each(|_| g.step(|_, _| Control::None));
    g.take_out().into_iter().filter_map(|(who, m)| if let ToClient::Event(GameEvent::Ships(n)) = m { Some((who, n)) } else { None }).collect()
}
fn ask(g: &mut Play, who: AccountId, action: Action) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), action)
}
fn item(g: &Play, who: AccountId) -> ItemId {
    g.jobs().player(who).unwrap().first_ship
}
fn card(g: &mut Play, who: AccountId) -> ShipCard {
    ask(g, who, Action::Ships(ShipAsk::List)).unwrap();
    let news = run(g, 0).into_iter().rev().find_map(|(a, n)| if let (true, ShipNews::Yours { ships, .. }) = (a == who, n) { Some(ships) } else { None });
    news.expect("a list").remove(0)
}
fn call(g: &mut Play, who: AccountId, at_most: i64) -> Result<(), Refusal> {
    let ship = item(g, who);
    ask(g, who, Action::Ships(ShipAsk::Call { ship, at_most }))
}
fn hall(station: u16) -> &'static tl_sim::Built {
    &scene()[tl_sim::ride::hall(station).unwrap()]
}
fn to_hall(g: &mut Play, who: AccountId, n: usize) {
    let at = hall(CORRIN).place.spawns.iter().filter(|s| s.name.starts_with("arrive")).nth(n % 12).unwrap();
    g.move_person(who, hall(CORRIN).out(at.at, at.rot()));
}
fn foot(g: &Play, who: AccountId) -> Pose {
    match g.own_view(who) {
        Some((_, Some(Own::Person { state, .. }))) => state.pose(),
        _ => panic!("not on foot"),
    }
}
fn car(pad: Option<u16>) -> &'static Car {
    cars().iter().find(|c| (c.station, c.pad) == (CORRIN, pad)).unwrap()
}
fn in_hall(p: &Pose) -> bool {
    p.frame == hall(CORRIN).pose.frame && p.pos.distance(hall(CORRIN).pose.pos) < 80.0
}
fn press(g: &mut Play, who: AccountId, c: &Car) -> Result<(), Refusal> {
    let target = g.building_at(c.built).unwrap();
    ask(g, who, Action::Interact { target, point: c.run.clone() })
}
fn stored(g: &mut Play, who: AccountId) {
    let ship = item(g, who);
    assert!(g.store_ship(ship, CORRIN));
}

/// It was hurt again by its old dents on every tick in there, until it was a wreck.
#[test]
fn a_damaged_ship_gets_no_worse_in_the_store() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    to_hall(&mut g, ANN, 0);
    let ship = item(&g, ANN);
    let (id, _) = g.ship(ship).unwrap();
    g.combat_mut().unwrap().systems_mut(id).unwrap().hull *= 0.8;
    run(&mut g, 1);
    stored(&mut g, ANN);
    run(&mut g, 5);
    assert!((card(&mut g, ANN).hull - 0.8).abs() < 0.01, "{}", card(&mut g, ANN).hull);
    g.save();
    drop(g);
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    to_hall(&mut g, ANN, 0);
    run(&mut g, 5);
    let c = card(&mut g, ANN);
    assert!((c.hull - 0.8).abs() < 0.01 && matches!(c.call, Call::Can { mend: false, .. }), "{c:?}");
    call(&mut g, ANN, 0).unwrap();
    run(&mut g, 8);
    assert!((g.ship(ship).unwrap().1.hull - 0.8).abs() < 0.02);
}

#[test]
fn a_ship_from_the_store_comes_up_for_nothing_and_the_lift_goes_to_it() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    to_hall(&mut g, ANN, 0);
    g.join(BOB, "Bob").unwrap();
    to_hall(&mut g, BOB, 1);
    run(&mut g, 2);
    // Aboard it cannot be put away.
    let (id, _) = g.ship(item(&g, ANN)).unwrap();
    g.move_person(ANN, Pose { frame: FrameId::Interior(id), pos: glam::DVec3::ZERO, rot: glam::DQuat::IDENTITY });
    let ship = item(&g, ANN);
    assert!(!g.store_ship(ship, CORRIN));
    to_hall(&mut g, ANN, 0);
    stored(&mut g, ANN);
    stored(&mut g, BOB);
    assert_eq!(g.bay_of(ANN), None);
    let had = g.jobs().ledger().credits(ANN);
    // Nobody has a hangar yet, so the lift has nowhere to go, and says so.
    g.move_person(ANN, car(None).floor);
    assert_eq!(press(&mut g, ANN, car(None)), Err(Refusal::NoHangar));

    let c = card(&mut g, ANN);
    assert_eq!(c.at, ShipAt::Store { station: CORRIN });
    assert!(matches!(c.call, Call::Can { fee: 0, mend: false, unload: false, .. }), "{:?}", c.call);
    call(&mut g, ANN, 0).unwrap();
    let news = run(&mut g, 8);
    let pad = news.iter().find_map(|n| if let (ANN, ShipNews::Here { station: CORRIN, pad, .. }) = n { Some(*pad) } else { None }).unwrap_or_else(|| panic!("{news:?}"));
    assert_eq!((g.bay_of(ANN), g.jobs().ledger().credits(ANN)), (Some((CORRIN, pad)), had));
    let (_, s) = g.ship(item(&g, ANN)).unwrap();
    assert!(s.on_ground() && s.hull > 0.0 && s.vel.linear.length() < 0.05);

    // Bob has none, and goes along with her.
    g.move_person(BOB, Pose { pos: car(None).floor.pos + car(None).floor.rot * glam::DVec3::X * 0.6, ..car(None).floor });
    press(&mut g, ANN, car(None)).unwrap();
    run(&mut g, 14);
    for who in [ANN, BOB] {
        assert!(car(Some(pad)).holds(&foot(&g, who)), "{who:?} is at {:?}", foot(&g, who));
    }

    // It all holds after a restart, hers in its hangar and his in the store.
    g.save();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    run(&mut g, 1);
    assert_eq!(g.bay_of(ANN), Some((CORRIN, pad)));
    assert_eq!(card(&mut g, BOB).at, ShipAt::Store { station: CORRIN });
    assert!(in_hall(&foot(&g, BOB)), "a hangar that is not his is no place to come back to");
}

#[test]
fn nobody_can_keep_a_hangar_by_standing_in_it() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    run(&mut g, 1);
    to_hall(&mut g, ANN, 0);
    stored(&mut g, ANN);
    let (first, _) = pad_list(CORRIN).iter().enumerate().find(|(_, p)| p.size == tl_sim::Size::of(&ShipSpec::tern())).unwrap();
    let mid = pad_list(CORRIN)[first].pose;
    g.join(BOB, "Bob").unwrap();
    stored(&mut g, BOB);
    g.move_person(BOB, Pose { pos: mid.pos + mid.rot * glam::DVec3::new(9.0, 0.1, 0.0), ..mid });
    call(&mut g, ANN, 0).unwrap();
    run(&mut g, 15);
    assert!(g.bay_of(ANN).is_none() && !in_hall(&foot(&g, BOB)), "not on top of him, and he has time to go");
    run(&mut g, 15);
    assert!(in_hall(&foot(&g, BOB)), "{:?}", foot(&g, BOB));
    assert_eq!(g.bay_of(ANN), Some((CORRIN, first as u16)));
}

/// Three times as many as there are hangars for, all at once. Nobody's ship is lost or doubled, no two stand in one
/// hangar, and whoever keeps calling gets theirs.
#[test]
fn a_crowd_that_wants_more_hangars_than_there_are() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    let room = pad_list(CORRIN).iter().filter(|p| p.size >= tl_sim::Size::of(&ShipSpec::tern())).count();
    let all: Vec<_> = (0..room as u128 * 3).map(|i| AccountId(3000 + i)).collect();
    for (i, who) in all.iter().enumerate() {
        g.join(*who, &format!("Pilot {i}")).unwrap();
        to_hall(&mut g, *who, i);
    }
    run(&mut g, 1);
    let out = |g: &Play| -> BTreeMap<u16, AccountId> {
        let bays: Vec<_> = all.iter().filter_map(|w| Some((g.bay_of(*w)?.1, *w))).collect();
        let by: BTreeMap<_, _> = bays.iter().copied().collect();
        assert_eq!(by.len(), bays.len(), "two in one hangar");
        by
    };
    assert_eq!(out(&g).len(), room, "the first have hangars, the rest are in the store");
    for w in &all {
        let _ = call(&mut g, *w, 0); // refused to those whose ship is up already
    }
    run(&mut g, 6);
    let queue: Vec<_> = all.iter().filter_map(|w| if let Call::Queued { place } = card(&mut g, *w).call { Some(place) } else { None }).collect();
    assert_eq!(queue.len(), all.len() - room, "everyone else is told their place");
    assert_eq!(queue.iter().collect::<HashSet<_>>().len(), queue.len());
    // Nobody is with their ships: once they have been alone long enough, they go below one by one.
    let mut had: HashSet<AccountId> = HashSet::new();
    for _ in 0..50 {
        let news = run(&mut g, 10);
        had.extend(news.iter().filter(|n| matches!(n.1, ShipNews::Here { .. })).map(|n| n.0));
        out(&g);
        if had.len() == all.len() - room {
            break;
        }
    }
    assert_eq!(had.len(), all.len() - room, "everyone who waited got theirs");
    g.save();
    let mut g = open(&disk);
    let ships: HashSet<_> = all.iter().map(|w| item(&g, *w)).collect();
    assert_eq!(ships.len(), all.len());
    for (i, w) in all.iter().enumerate() {
        g.join(*w, &format!("Pilot {i}")).unwrap();
        let at = card(&mut g, *w).at;
        assert!(matches!(at, ShipAt::Store { station: CORRIN } | ShipAt::Pad { station: CORRIN }), "{at:?}");
    }
}

#[test]
fn a_ship_moved_out_of_the_way_in_an_old_save_is_in_the_store() {
    let mut disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    run(&mut g, 1);
    g.save();
    let ship = item(&g, ANN);
    drop(g);
    // As it used to be: lying in space off the ring, with a note of the port that it belongs in.
    let rows = disk.records("ship_state").unwrap();
    let (key, bytes) = rows.into_iter().find(|(k, _)| *k == format!("{:032x}", ship.0)).unwrap();
    let mut old: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    old["stowed"] = CORRIN.into();
    let records = vec![RecordChange::put("ship_state", key, serde_json::to_vec(&old).unwrap())];
    disk.commit(&Batch { tx: TxId(rand::random()), entries: vec![], records }).unwrap();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    run(&mut g, 1);
    assert_eq!(card(&mut g, ANN).at, ShipAt::Store { station: CORRIN });
    to_hall(&mut g, ANN, 0);
    call(&mut g, ANN, 0).unwrap();
    run(&mut g, 10);
    assert!(g.bay_of(ANN).is_some());
}
