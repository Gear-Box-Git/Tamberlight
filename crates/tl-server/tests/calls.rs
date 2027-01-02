//! Calling a ship to where its owner is: it always comes, with what was in it, and only once.

use std::{collections::HashMap, path::Path, sync::Once};
use tl_core::{calls::*, msg::*, test::TestAsk, AccountId, FrameId, ItemId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{MemoryStorage, Place};
use tl_server::game::{calls::*, Game, Start};
use tl_world::body;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type World_ = Game<MemoryStorage>;

fn open(disk: &MemoryStorage) -> World_ {
    static OUTPOSTS: Once = Once::new();
    OUTPOSTS.call_once(|| tl_world::set_outposts(true));
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Flat;
    game
}
/// Ann in Corrin's hangar, and her ship on this berth. Test asks only set the scene: `real` turns them off again.
fn scene(disk: &MemoryStorage, ship: &str, foot: &str) -> World_ {
    let mut game = open(disk);
    game.allow_tests();
    game.join(ANN, "Ann").unwrap();
    test(&mut game, TestAsk::Go { to: ship.into(), ship: true });
    run(&mut game, 2);
    let _ = game.request(ANN, TxId(rand::random()), Action::LeaveSeat);
    test(&mut game, TestAsk::Go { to: foot.into(), ship: false });
    run(&mut game, 1);
    game.save();
    real(game, disk)
}
/// The same world as everyone plays it, where calls cost money and take time.
fn real(game: World_, disk: &MemoryStorage) -> World_ {
    drop(game);
    let mut game = open(disk);
    game.join(ANN, "Ann").unwrap();
    run(&mut game, 1);
    game
}
fn test(game: &mut World_, a: TestAsk) {
    game.request(ANN, TxId(rand::random()), Action::Test(a)).unwrap();
}
fn run(game: &mut World_, seconds: u64) -> Vec<ShipNews> {
    for _ in 0..seconds * 30 {
        game.step(|_, _| Control::None);
    }
    game.take_out().into_iter().filter_map(|(who, m)| match m { ToClient::Event(GameEvent::Ships(n)) if who == ANN => Some(n), _ => None }).collect()
}
fn ask(game: &mut World_, a: ShipAsk) -> Result<(), Refusal> {
    game.request(ANN, TxId(rand::random()), Action::Ships(a))
}
fn item(game: &World_) -> ItemId {
    game.jobs().player(ANN).unwrap().first_ship
}
fn card(game: &mut World_) -> ShipCard {
    ask(game, ShipAsk::List).unwrap();
    let news = run(game, 0);
    let Some(ShipNews::Yours { mut ships, .. }) = news.into_iter().next_back() else { panic!("no list") };
    assert_eq!(ships.len(), 1);
    ships.remove(0)
}
fn call(game: &mut World_) -> Result<(), Refusal> {
    let ship = item(game);
    ask(game, ShipAsk::Call { ship, at_most: 1_000_000 })
}
fn credits(game: &World_) -> i64 {
    game.jobs().ledger().credits(ANN)
}
fn aboard(game: &World_) -> usize {
    game.jobs().ledger().items_at(&Place::Ship(item(game))).count()
}
/// Waits until it stands here. Gives how long that took.
fn lands(game: &mut World_, station: u16) -> u64 {
    for s in 1..240 {
        for n in run(game, 1) {
            match n {
                ShipNews::Here { station: at, .. } => {
                    assert_eq!(at, station);
                    run(game, 3);
                    let (_, state) = game.ship(item(game)).unwrap();
                    assert!(state.on_ground() && state.hull > 0.0, "on its legs: {:?}", state.pose);
                    assert_eq!(card(game).at, ShipAt::Pad { station });
                    return s;
                }
                ShipNews::Off { why, .. } => panic!("called off: {why:?}"),
                _ => {}
            }
        }
    }
    panic!("never came: {:?}", game.ship(item(game)).unwrap().1.pose)
}

#[test]
fn it_flies_in_and_lands_at_either_port_as_it_was() {
    for (from, foot, station) in [("pad/7/0", "corrin_hangar/term_ship", body::CORRIN), ("pad/5/1", "vantry/term_port", body::VANTRY), ("wild/salt_flat", "corrin_hangar/term_ship", body::CORRIN)] {
        let mut game = scene(&MemoryStorage::new(), from, foot);
        let (id, before) = (item(&game), game.ship(item(&game)).unwrap().1.clone());
        game.ship_mut(id).unwrap().fuel = before.fuel * 0.5;
        let had = credits(&game);
        assert_eq!(card(&mut game).call, Call::Can { fee: FEE, seconds: WAIT_AWAY as u32, mend: false, unload: false }, "{from}");
        call(&mut game).unwrap();
        call(&mut game).unwrap(); // twice is once
        assert_eq!(credits(&game), had, "nothing is paid until it comes");
        let news = run(&mut game, WAIT_AWAY + 2);
        assert!(news.contains(&ShipNews::Incoming { model: "tern".into(), station, fee: FEE }), "{from}: {news:?}");
        let (_, coming) = game.ship(id).unwrap();
        assert!(!coming.is_down(), "it is seen flying");
        let took = lands(&mut game, station);
        println!("{from} to {station}: {took} s");
        assert!(took < 140, "landed by itself, not set down at the last moment: {took} s");
        assert_eq!(credits(&game), had - FEE);
        assert_eq!(game.ship(id).unwrap().1.fuel, before.fuel * 0.5, "its tank as it was");
        assert_eq!(card(&mut game).call, Call::Not(NoCall::Here));
        // And it can be flown away: its ramp opens and its tower answers.
        assert_eq!(call(&mut game), Err(Refusal::Busy));
    }
}

/// The seven stations once had desks and hangars, but no tower to give one out.
#[test]
fn every_station_with_a_ship_desk_brings_one_up_or_in() {
    tl_world::set_outposts(true);
    let desks: Vec<_> = tl_sim::scene().iter().filter(|b| b.bay.is_none() && b.is_outpost() && b.place.points.iter().any(|p| p.name.starts_with("term_call"))).collect();
    assert!(desks.len() >= 7, "{}", desks.len());
    for b in desks {
        let FrameId::Body(station) = b.pose.frame else { panic!() };
        // From the store below: up into a hangar that the lifts then go to.
        let mut game = scene(&MemoryStorage::new(), "pad/7/0", b.name);
        let id = item(&game);
        assert!(game.store_ship(id, station), "{}", b.name);
        let can = card(&mut game).call;
        assert!(matches!(can, Call::Can { fee: 0, .. }), "{}: {can:?}", b.name);
        call(&mut game).unwrap();
        run(&mut game, 10);
        assert!(game.ship(id).unwrap().1.is_down(), "{}", b.name);
        if tl_sim::pad_list(station).iter().any(|p| p.bay.is_some()) {
            assert_eq!(game.bay_of(ANN).map(|b| b.0), Some(station), "{}", b.name);
        }
        // From Vantry: in through the front door, by herself.
        let mut game = scene(&MemoryStorage::new(), "pad/7/0", b.name);
        call(&mut game).unwrap_or_else(|e| panic!("{}: {e:?}", b.name));
        run(&mut game, WAIT_AWAY + 2);
        assert!(!game.ship(item(&game)).unwrap().1.is_down(), "{}: it is seen flying", b.name);
        let took = lands(&mut game, station);
        assert!(took < 140, "{}: landed by itself, not set down at the last moment: {took} s", b.name);
    }
}

#[test]
fn a_server_that_dies_on_the_way_loses_nothing_and_doubles_nothing() {
    // Killed at many moments, from asking to well after landing. Only what was saved is left.
    for at in [0, 5, 20, 39, 40, 41, 42, 45, 50, 60, 75, 90, 110, 130] {
        let disk = MemoryStorage::new();
        let mut game = scene(&disk, "pad/7/0", "corrin_hangar/term_ship");
        let had = credits(&game);
        call(&mut game).unwrap();
        run(&mut game, at);
        drop(game);
        let mut game = open(&disk);
        game.join(ANN, "Ann").unwrap();
        assert_eq!(game.jobs().ledger().items().filter(|(i, _)| *i == item(&game)).count(), 1);
        let paid = had - credits(&game);
        run(&mut game, 150);
        let c = card(&mut game);
        if paid == 0 {
            assert_eq!(c.at, ShipAt::Pad { station: body::VANTRY }, "after {at} s: still where it was");
            call(&mut game).unwrap();
            lands(&mut game, body::CORRIN);
            assert_eq!(credits(&game), had - FEE);
        } else {
            assert_eq!(paid, FEE, "after {at} s");
            assert_eq!(c.at, ShipAt::Pad { station: body::CORRIN }, "after {at} s: paid for, so it comes");
        }
    }
}

#[test]
fn a_wreck_comes_back_whole_for_more_and_the_poor_pay_what_they_have() {
    let mut game = scene(&MemoryStorage::new(), "wild/salt_flat", "corrin_hangar/term_ship");
    let id = item(&game);
    let s = game.ship_mut(id).unwrap();
    (s.hull, s.fuel) = (0.0, 0.0);
    let had = credits(&game);
    assert!(matches!(card(&mut game).call, Call::Can { fee: MEND_FEE, mend: true, .. }));
    call(&mut game).unwrap();
    lands(&mut game, body::CORRIN);
    let s = game.ship(id).unwrap().1;
    assert!(s.hull > 0.99 && s.fuel > ShipSpec::tern().fuel_capacity * 0.8, "{} {}", s.hull, s.fuel);
    assert_eq!(credits(&game), had - MEND_FEE);

    // Without a credit to their name.
    let disk = MemoryStorage::new();
    let mut game = scene(&disk, "pad/7/0", "corrin_hangar/term_ship");
    broke(&mut game);
    game.ship_mut(id).unwrap().hull = 0.0;
    assert!(matches!(card(&mut game).call, Call::Can { fee: 0, mend: true, .. }));
    call(&mut game).unwrap();
    lands(&mut game, body::CORRIN);
    assert_eq!(credits(&game), 0);
}

/// Everything they have goes to someone else.
fn broke(game: &mut World_) {
    game.join(BOB, "Bob").unwrap();
    let all = credits(game);
    game.give(TxId(rand::random()), &tl_ledger::Entry::credits(tl_ledger::Holder::wallet(ANN), tl_ledger::Holder::wallet(BOB), all));
    assert_eq!(credits(game), 0);
}

#[test]
fn crates_come_along_for_their_price_or_stay_at_the_port() {
    for poor in [false, true] {
        let disk = MemoryStorage::new();
        let mut game = open(&disk);
        game.allow_tests();
        game.join(ANN, "Ann").unwrap();
        test(&mut game, TestAsk::Go { to: "pad/7/0".into(), ship: true });
        run(&mut game, 2);
        test(&mut game, TestAsk::Crates { good: "cold_medicine".into(), count: 3 });
        game.request(ANN, TxId(rand::random()), Action::LeaveSeat).unwrap();
        test(&mut game, TestAsk::Go { to: "corrin_hangar/term_ship".into(), ship: false });
        run(&mut game, 1);
        game.save();
        let mut game = real(game, &disk);
        assert_eq!(aboard(&game), 3);
        if poor {
            broke(&mut game);
        }
        let all: Vec<_> = game.jobs().ledger().items().map(|(i, _)| i).collect();
        let had = credits(&game);
        let fee = if poor { 0 } else { FEE + 3 * CRATE_FEE };
        assert_eq!(card(&mut game).call, Call::Can { fee, seconds: WAIT_AWAY as u32, mend: false, unload: poor });
        call(&mut game).unwrap();
        lands(&mut game, body::CORRIN);
        assert_eq!(credits(&game), had - fee);
        assert_eq!(aboard(&game), if poor { 0 } else { 3 });
        let after: Vec<_> = game.jobs().ledger().items().map(|(i, _)| i).collect();
        assert_eq!(after.len(), all.len(), "none lost and none doubled");
        assert_eq!(game.crates().crates().count(), 3);
        if poor {
            assert_eq!(game.jobs().ledger().items_at(&Place::Site("vantry.pad".into())).count(), 3);
        }
    }
}

#[test]
fn not_from_nowhere_not_twice_and_not_from_under_somebody() {
    let mut game = scene(&MemoryStorage::new(), "pad/7/0", "corrin_hangar/term_ship");
    let ship = item(&game);
    assert_eq!(ask(&mut game, ShipAsk::Call { ship, at_most: FEE - 1 }), Err(Refusal::PriceMoved));
    assert_eq!(ask(&mut game, ShipAsk::Call { ship: ItemId(5), at_most: FEE }), Err(Refusal::Gone));
    game.join(BOB, "Bob").unwrap();
    assert_eq!(game.request(BOB, TxId(1), Action::Ships(ShipAsk::Call { ship, at_most: 9_999 })), Err(Refusal::Gone), "not somebody else's");
    // Called off in time, it stays and costs nothing.
    let had = credits(&game);
    call(&mut game).unwrap();
    assert!(matches!(card(&mut game).call, Call::Waiting { .. }));
    ask(&mut game, ShipAsk::CallOff { ship }).unwrap();
    run(&mut game, WAIT_AWAY + 5);
    assert_eq!((credits(&game), card(&mut game).at), (had, ShipAt::Pad { station: body::VANTRY }));
    // Somebody climbs aboard while it is waited for.
    call(&mut game).unwrap();
    let id = game.ship(ship).unwrap().0;
    game.move_person(BOB, tl_core::Pose { frame: FrameId::Interior(id), pos: glam::DVec3::ZERO, rot: glam::DQuat::IDENTITY });
    let news = run(&mut game, 2);
    assert!(news.contains(&ShipNews::Off { model: "tern".into(), why: NoCall::Aboard }), "{news:?}");
    assert_eq!(credits(&game), had);
    // Far from any port.
    let mut game = scene(&MemoryStorage::new(), "pad/7/0", "wild/salt_flat");
    assert_eq!(card(&mut game).call, Call::Not(NoCall::NoPort));
    assert_eq!(call(&mut game), Err(Refusal::TooFar));
}

#[test]
fn it_waits_for_a_pad_and_only_moves_ships_whose_owners_have_gone() {
    let mut game = scene(&MemoryStorage::new(), "pad/7/0", "corrin_hangar/term_ship");
    let room = tl_sim::pad_list(body::CORRIN).iter().filter(|p| p.size >= tl_sim::Size::of(&ShipSpec::tern())).count();
    let others: Vec<_> = (0..room as u128).map(|i| AccountId(2000 + i)).collect();
    for who in &others {
        game.join(*who, "Someone").unwrap();
    }
    run(&mut game, 1);
    assert!(others.iter().all(|w| game.bay_of(*w).is_some()), "all taken now");
    call(&mut game).unwrap();
    let news = run(&mut game, WAIT_AWAY + 5);
    assert!(!news.iter().any(|n| matches!(n, ShipNews::Incoming { .. })), "{news:?}");
    assert_eq!(card(&mut game).call, Call::Queued { place: 1 });
    game.quit(others[0]);
    lands(&mut game, body::CORRIN);
}

#[test]
fn a_test_world_brings_it_at_once_for_nothing() {
    let mut game = open(&MemoryStorage::new());
    game.allow_tests();
    game.join(ANN, "Ann").unwrap();
    test(&mut game, TestAsk::Go { to: "pad/7/0".into(), ship: true });
    run(&mut game, 2);
    game.request(ANN, TxId(1), Action::LeaveSeat).unwrap();
    test(&mut game, TestAsk::Go { to: "corrin_hangar/term_ship".into(), ship: false });
    let had = credits(&game);
    assert_eq!(card(&mut game).call, Call::Can { fee: 0, seconds: WAIT_TEST as u32, mend: false, unload: false });
    call(&mut game).unwrap();
    lands(&mut game, body::CORRIN);
    assert_eq!(credits(&game), had);
}
