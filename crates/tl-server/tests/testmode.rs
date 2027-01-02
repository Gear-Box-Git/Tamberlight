//! Test worlds: every place can be reached, everything can be had, and nowhere else.

use std::{collections::HashMap, path::Path, sync::Once};
use tl_core::{msg::*, person::Stance, ship::PilotInput, test::{Hour, TestAsk, Trouble}, AccountId, FrameId, Tick, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start, PILOT}, preview::Preview};
use tl_sim::{ground_under, spots::{spots, Berth, Spot}};
use tl_world::{body, Environment, World};

const ANN: AccountId = AccountId(1000);
type World_ = Game<MemoryStorage>;

fn open(disk: &MemoryStorage, testing: bool) -> World_ {
    static OUTPOSTS: Once = Once::new();
    OUTPOSTS.call_once(|| tl_world::set_outposts(true));
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let mut ships = HashMap::new();
    for f in std::fs::read_dir(data.join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron")) {
        ships.insert(f.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&f).unwrap()).unwrap());
    }
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Flat;
    if testing {
        game.allow_tests();
    }
    game.join(ANN, "Ann").unwrap();
    game
}

fn ask(game: &mut World_, ask: TestAsk) -> Result<(), Refusal> {
    game.request(ANN, TxId(rand::random()), Action::Test(ask))
}
fn go(game: &mut World_, to: &str, ship: bool) {
    ask(game, TestAsk::Go { to: to.into(), ship }).unwrap_or_else(|e| panic!("{to}: {e:?}"));
}
/// Hands off, unless `p` says otherwise.
fn wait(game: &mut World_, seconds: f64, p: Option<PilotInput>) {
    for _ in 0..(seconds * 30.0) as u32 {
        game.step(|_, _| p.map_or(Control::None, Control::Pilot));
    }
}
fn item(game: &World_) -> tl_core::ItemId {
    game.jobs().player(ANN).unwrap().first_ship
}
fn me(game: &World_) -> EntityState {
    let snap = game.snapshot(ANN).unwrap().0;
    snap.entities.into_iter().find(|e| e.person.is_some()).unwrap()
}
fn all() -> Vec<Spot> {
    spots(&World::current())
}

fn stands(b: Berth) -> bool {
    matches!(b, Berth::Pad { .. } | Berth::Wild { air: false, .. })
}

#[test]
fn every_other_world_refuses_all_of_it() {
    let mut game = open(&MemoryStorage::new(), false);
    let was = game.jobs().ledger().credits(ANN);
    for a in [
        TestAsk::Go { to: "corrin_hangar/hangar".into(), ship: false },
        TestAsk::Ship { model: "tern".into() },
        TestAsk::Mend,
        TestAsk::Upright,
        TestAsk::Money { amount: 5 },
        TestAsk::Crates { good: "tea_and_coffee".into(), count: 1 },
        TestAsk::EmptyHold,
        TestAsk::Job { key: "courier_letters_down".into() },
        TestAsk::Skip,
        TestAsk::Begin,
        TestAsk::Hour(Hour::Noon),
        TestAsk::Safe { on: true },
        TestAsk::Event { kind: "relief".into() },
        TestAsk::Interdict { runaway: true },
    ] {
        assert_eq!(ask(&mut game, a.clone()), Err(Refusal::NotAllowed), "{a:?}");
    }
    assert_eq!(game.jobs().ledger().credits(ANN), was);
    assert!(!game.take_jump());
}

/// "Contracts" in the test menu gave money, and then refused to post one before a first job was done.
#[test]
fn test_money_can_be_spent_on_other_players() {
    let mut game = open(&MemoryStorage::new(), true);
    let settled = |g: &World_| g.jobs().player(ANN).unwrap().done.values().any(|n| *n > 0);
    assert!(!settled(&game), "a new player still has a first job to do");
    for _ in 0..2 {
        ask(&mut game, TestAsk::Money { amount: 1_000 }).unwrap();
        assert!(settled(&game));
    }
}

/// All the ways to begin, one after another, without a new world.
#[test]
fn a_first_day_can_be_had_again_and_again() {
    let mut game = open(&MemoryStorage::new(), true);
    game.market = Some(tl_market::MarketSpec::standard());
    game.turn_on(Preview::Trade).unwrap();
    let starts = game.jobs().content().starts.clone();
    for s in starts.iter().filter(|s| s.key != "hunter").chain(&starts[..1]) {
        ask(&mut game, TestAsk::Begin).unwrap();
        assert!(!game.jobs().starts(ANN).is_empty() && game.jobs().jobs_of(ANN).next().is_none());
        let hall = me(&game).pose;
        game.request(ANN, TxId(rand::random()), Action::Begin { start: s.key.clone() }).unwrap();
        let ship = item(&game);
        game.request(ANN, TxId(rand::random()), Action::Ships(tl_core::calls::ShipAsk::Call { ship, at_most: 0 })).unwrap();
        wait(&mut game, 7.0, None);
        wait(&mut game, 1.0, None);
        let (_, ship) = game.ship(item(&game)).unwrap();
        assert!(matches!(&game.jobs().item(item(&game)).unwrap().kind, tl_jobs::ItemKind::Ship { model } if *model == s.ship), "{}", s.key);
        assert!(ship.on_ground(), "{} stands in a hangar: {ship:?}", s.ship);
        let now = me(&game).pose;
        assert!(now.frame == hall.frame && now.pos.distance(hall.pos) < 0.5, "{}: still in the hall", s.key);
        let mine: Vec<_> = game.jobs().jobs_of(ANN).map(|j| j.def.clone()).collect();
        assert_eq!(mine, std::slice::from_ref(&s.job));
        while ask(&mut game, TestAsk::Skip).is_ok() {}
        // Whatever the first job left aboard is in the way of another ship.
        ask(&mut game, TestAsk::EmptyHold).unwrap();
    }
}

/// Every job can be had at once, replaces the one before, and can be skipped through as far as its crates.
#[test]
fn every_job_can_be_started_and_its_steps_skipped() {
    let mut game = open(&MemoryStorage::new(), true);
    ask(&mut game, TestAsk::Money { amount: 100_000 }).unwrap();
    let keys: Vec<_> = game.jobs().content().jobs.iter().filter(|(_, d)| d.trial).map(|(k, d)| (k.clone(), d.crates, d.pay)).collect();
    assert!(keys.len() >= 43);
    for (key, crates, pay) in keys {
        ask(&mut game, TestAsk::Job { key: key.clone() }).unwrap_or_else(|e| panic!("{key}: {e:?}"));
        ask(&mut game, TestAsk::Job { key: key.clone() }).unwrap_or_else(|e| panic!("{key} again: {e:?}"));
        let mine: Vec<_> = game.jobs().jobs_of(ANN).map(|j| j.def.clone()).collect();
        assert_eq!(mine, std::slice::from_ref(&key));
        let was = game.jobs().ledger().credits(ANN);
        let mut skipped = 0;
        while ask(&mut game, TestAsk::Skip).is_ok() {
            skipped += 1;
            assert!(skipped < 20, "{key} never ends");
        }
        if crates == 0 {
            assert!(game.jobs().jobs_of(ANN).next().is_none(), "{key} is not over");
            assert!(game.jobs().ledger().credits(ANN) > was + pay / 4, "{key} was not paid");
        }
    }
    assert_eq!(ask(&mut game, TestAsk::Job { key: "no_such_job".into() }), Err(Refusal::Invalid));
}

#[test]
fn the_list_has_every_place_once() {
    let _on = open(&MemoryStorage::new(), true); // A test world is what puts the outposts there.
    let all = all();
    let ids: std::collections::BTreeSet<_> = all.iter().map(|s| &s.id).collect();
    assert_eq!(ids.len(), all.len());
    assert!(all.iter().all(|s| s.foot.is_some() || s.ship.is_some()));
    let outposts = all.iter().filter(|s| s.group.starts_with("Outposts") || s.group == "Stations in space");
    assert_eq!(outposts.filter(|s| s.foot.is_some() && !s.id.contains('/')).count(), 58, "each outpost can be walked round");
}

#[test]
fn on_foot_every_place_has_a_floor() {
    let world = World::current();
    let mut game = open(&MemoryStorage::new(), true);
    let mut bad = Vec::new();
    for s in all().iter().filter(|s| s.foot.is_some()) {
        let to = s.foot.unwrap();
        go(&mut game, &s.id, false);
        wait(&mut game, 2.0, None);
        let at = me(&game);
        // Near a town its frame takes over.
        let to = world.change_frame(&to, &Velocity::default(), at.pose.frame, game.tick()).map_or(to, |t| t.0);
        let off = at.pose.pos.distance(to.pos);
        let stance = at.person.unwrap().stance;
        if at.pose.frame != to.frame || off > 1.5 || !matches!(stance, Stance::Stand | Stance::Crouch) {
            bad.push(format!("{} ({}): {stance:?}, {off:.1} m away in {:?}", s.id, s.name, at.pose.frame));
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

#[test]
fn a_ship_put_on_any_pad_stands_there() {
    let mut game = open(&MemoryStorage::new(), true);
    let mut bad = Vec::new();
    let world = World::current();
    for s in all().iter().filter(|s| s.ship.is_some_and(stands)) {
        ask(&mut game, TestAsk::Mend).unwrap();
        go(&mut game, &s.id, true);
        let (_, was) = game.ship(item(&game)).map(|(i, s)| (i, s.clone())).unwrap();
        wait(&mut game, 3.0, Some(PilotInput { gear_down: true, ..Default::default() }));
        let now = game.ship(item(&game)).unwrap().1;
        let moved = if now.pose.frame == was.pose.frame { now.pose.pos.distance(was.pose.pos) } else { f64::NAN };
        let tilt = now.pose.up().angle_between(was.pose.up()).to_degrees();
        if moved.is_nan() || moved > 1.0 || tilt > 5.0 || now.hull < 1.0 || !now.on_ground() {
            let g = ground_under(&world, &now.pose, game.tick()).map(|g| g.height);
            bad.push(format!("{} ({}): moved {moved:.2} m, leans {tilt:.0}, hull {:.2}, down {}, ground {g:?}", s.id, s.name, now.hull, now.on_ground()));
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

#[test]
fn a_ship_put_in_the_air_or_in_space_flies_on() {
    let mut game = open(&MemoryStorage::new(), true);
    let mut bad = Vec::new();
    for s in all().iter().filter(|s| s.ship.is_some_and(|b| !stands(b))) {
        go(&mut game, &s.id, true);
        let v = game.ship(item(&game)).unwrap().1.visible;
        let p = PilotInput { mode: v.mode, throttle: v.throttle.into(), gear_down: false, ..Default::default() };
        wait(&mut game, 15.0, Some(p));
        let now = game.ship(item(&game)).unwrap().1;
        let air = World::current().sample(&now.pose, game.tick());
        println!("{}: {:.0} m/s, hull {}, density {:.4}, up {:.2}, skin {:.0}", s.id, now.vel.linear.length(), now.hull, air.air_density, now.pose.up().dot(-air.gravity.normalize_or(-now.pose.up())), now.visible.skin_temp);
        if now.hull < 1.0 || now.on_ground() {
            bad.push(format!("{}: hull {}", s.id, now.hull));
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

#[test]
fn going_by_ship_takes_the_pilots_seat_and_going_on_foot_leaves_it() {
    let mut game = open(&MemoryStorage::new(), true);
    game.take_out();
    go(&mut game, "pad/7/1", true);
    let ship = game.ship(item(&game)).unwrap().0;
    let told = |game: &mut World_| game.take_out().into_iter().map(|(_, m)| m).collect::<Vec<_>>();
    assert!(told(&mut game).iter().any(|m| matches!(m, ToClient::Event(GameEvent::Seated { seat, .. }) if seat == PILOT)));
    assert_eq!(me(&game).pose.frame, FrameId::Interior(ship));
    assert_eq!(game.jobs().ledger().holder(item(&game)).unwrap().place, tl_ledger::Place::Site("vantry.pad".into()), "the books know");
    // The tower lets it go like any other ship there.
    game.request(ANN, TxId(1), Action::HailTower { station: body::VANTRY }).unwrap();
    assert!(told(&mut game).iter().any(|m| matches!(m, ToClient::Event(GameEvent::Tower { line: TowerLine::Cleared { pad: 1 }, .. }))));

    go(&mut game, "vantry/term_clinic", false);
    assert!(told(&mut game).iter().any(|m| matches!(m, ToClient::Event(GameEvent::LeftSeat { .. }))));
    assert_eq!(me(&game).pose.frame, FrameId::Body(body::VANTRY));
    assert_eq!(ask(&mut game, TestAsk::Go { to: "nowhere".into(), ship: true }), Err(Refusal::Invalid));
    assert_eq!(ask(&mut game, TestAsk::Go { to: "vantry/term_clinic".into(), ship: true }), Err(Refusal::Invalid));
}

#[test]
fn a_wrecked_empty_ship_on_its_back_is_made_good() {
    let mut game = open(&MemoryStorage::new(), true);
    go(&mut game, "pad/7/0", true);
    let id = item(&game);
    // Through the ship's systems: they say what the hull is worth.
    let ship = game.ship(id).unwrap().0;
    game.combat_mut().unwrap().systems_mut(ship).unwrap().hull = 0.0;
    wait(&mut game, 0.1, None);
    assert_eq!(game.ship(id).unwrap().1.hull, 0.0);
    let s = game.ship_mut(id).unwrap();
    s.pose.rot *= glam::DQuat::from_rotation_z(3.0);
    (s.fuel, s.faults.gear_lost) = (0.0, true);
    ask(&mut game, TestAsk::Mend).unwrap();
    ask(&mut game, TestAsk::Upright).unwrap();
    wait(&mut game, 5.0, Some(PilotInput { gear_down: true, ..Default::default() }));
    let s = game.ship(id).unwrap().1;
    assert!(s.hull > 0.95 && s.fuel > 100.0 && !s.faults.gear_lost && s.on_ground(), "{s:?}");
}

#[test]
fn nothing_hurts_while_safe() {
    let mut game = open(&MemoryStorage::new(), true);
    ask(&mut game, TestAsk::Safe { on: true }).unwrap();
    go(&mut game, "flight/sill", true);
    let down = PilotInput { throttle: 1.0, rotate: glam::DVec3::NEG_X, mode: tl_core::ship::FlightMode::Air, ..Default::default() };
    wait(&mut game, 60.0, Some(down));
    let id = item(&game);
    let s = game.ship(id).unwrap().1;
    assert_eq!((s.hull, s.fuel), (1.0, ShipSpec::tern().fuel_capacity));
}

#[test]
fn money_and_crates_come_from_nothing_once_and_survive() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk, true);
    let was = game.jobs().ledger().credits(ANN);
    for _ in 0..2 {
        game.request(ANN, TxId(77), Action::Test(TestAsk::Money { amount: 50_000 })).unwrap(); // sent twice, counted once
        game.request(ANN, TxId(78), Action::Test(TestAsk::Crates { good: "tea_and_coffee".into(), count: 3 })).unwrap();
    }
    for amount in [-5, 0, i64::MAX] {
        assert_eq!(ask(&mut game, TestAsk::Money { amount }), Err(Refusal::Invalid));
    }
    assert_eq!(ask(&mut game, TestAsk::Crates { good: "tea_and_coffee".into(), count: 255 }), Err(Refusal::NoSpace));
    assert_eq!(ask(&mut game, TestAsk::Crates { good: "moonbeams".into(), count: 1 }), Err(Refusal::Invalid));
    // They go where the ship goes.
    go(&mut game, "pad/7/0", true);
    wait(&mut game, 1.0, None);
    game.save();
    drop(game);
    let mut game = open(&disk, true);
    assert_eq!(game.jobs().ledger().credits(ANN), was + 50_000);
    assert_eq!(game.crates().crates().count(), 3);
    let ship = game.ship(item(&game)).unwrap().0;
    assert!(game.crates().crates().all(|(_, c)| c.pose.frame == FrameId::Interior(ship)));
    ask(&mut game, TestAsk::EmptyHold).unwrap();
    assert_eq!(game.crates().crates().count(), 0);
}

#[test]
fn every_ship_that_is_ready_can_be_had() {
    let mut game = open(&MemoryStorage::new(), true);
    let ready: Vec<String> = std::fs::read_dir(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data/ships")).unwrap()
        .filter_map(|f| Some(f.unwrap().path().file_stem()?.to_string_lossy().into_owned())).filter(|m| tl_sim::cabin::cabin(m).is_some()).collect();
    assert!(ready.contains(&"tern".to_string()));
    for m in &ready {
        ask(&mut game, TestAsk::Ship { model: m.clone() }).unwrap_or_else(|e| panic!("{m}: {e:?}"));
        wait(&mut game, 1.0, None);
        let ship = game.ship(item(&game)).unwrap().0;
        assert_eq!(me(&game).pose.frame, FrameId::Interior(ship), "{m}");
    }
    assert_eq!(ask(&mut game, TestAsk::Ship { model: "teapot".into() }), Err(Refusal::Invalid));
}

#[test]
fn the_sun_stands_where_asked_and_time_never_goes_back() {
    let mut game = open(&MemoryStorage::new(), true);
    go(&mut game, "vantry/arrive_1", false);
    let world = World::current();
    let height = |tick: Tick| {
        let at = world.body_pose(body::VANTRY, tick);
        at.up().dot(-at.pos.normalize())
    };
    for hour in [Hour::Morning, Hour::Noon, Hour::Evening, Hour::Night, Hour::Noon] {
        let was = game.tick();
        ask(&mut game, TestAsk::Hour(hour)).unwrap();
        assert!(game.take_jump() && !game.take_jump());
        let (now, soon) = (game.tick(), Tick(game.tick().0 + 1800));
        assert!(now > was && now.0 - was.0 <= (9_000 + 60) * 30, "within a day");
        let (h, rising) = (height(now), height(soon) > height(now));
        println!("{hour:?}: {h:.2}, rising {rising}");
        match hour {
            Hour::Morning => assert!(h > 0.05 && h < 0.5 && rising),
            Hour::Noon => assert!(h > 0.7),
            Hour::Evening => assert!(h > 0.05 && h < 0.5 && !rising),
            Hour::Night => assert!(h < -0.5),
        }
        wait(&mut game, 0.5, None);
    }
}

/// With ship systems and the Wick drive on, which keep a state of their own for every ship.
#[test]
fn systems_and_drives_are_made_good_too() {
    let mut game = open(&MemoryStorage::new(), true);
    for p in [Preview::Combat, Preview::Wick] {
        game.turn_on(p).unwrap();
    }
    go(&mut game, "flight/raiders", true);
    let id = game.ship(item(&game)).unwrap().0;
    game.combat_mut().unwrap().systems_mut(id).unwrap().hull = 1.0;
    game.wicks_mut().unwrap().get_mut(id).unwrap().wick.glass = 0.0;
    ask(&mut game, TestAsk::Mend).unwrap();
    wait(&mut game, 0.1, None);
    assert!(game.ship(item(&game)).unwrap().1.hull > 0.99);
    let w = *game.wicks_mut().unwrap().get(id).unwrap();
    assert_eq!(w.wick.glass, w.drive.glass);
    wait(&mut game, 5.0, None);
    assert!(game.combat_mut().unwrap().npcs().count() > 0, "raiders come");
}

/// More than once too, and while the last one is still there.
#[test]
fn a_beaten_raider_lies_ready_to_be_boarded() {
    let mut game = open(&MemoryStorage::new(), true);
    let to = |kind: &str| TestAsk::Go { to: format!("beaten/{kind}"), ship: true };
    assert_eq!(ask(&mut game, to("nothing")), Err(Refusal::Invalid));
    for kind in ["wren", "scrap", "wren"] {
        ask(&mut game, to(kind)).unwrap_or_else(|e| panic!("{kind}: {e:?}"));
        wait(&mut game, 3.0, None);
        let (id, s) = game.ship(item(&game)).unwrap();
        let at = s.pose;
        let c = game.combat_mut().unwrap();
        let near: Vec<_> = c.npcs().filter(|n| n.2.pose.frame == at.frame && n.2.pose.pos.distance(at.pos) < 200.0).map(|n| n.0).collect();
        assert_eq!(near.len(), 1, "{kind}");
        let mark = tl_combat::Ask::Target(Some(near[0]));
        game.request(ANN, TxId(rand::random()), Action::Combat(tl_combat::encode(&mark))).unwrap();
        game.request(ANN, TxId(rand::random()), Action::Combat(tl_combat::encode(&tl_combat::Ask::Clamp))).unwrap();
        wait(&mut game, 1.0, None);
        // Whoever comes next has an id of their own: it was hers once, and the server stopped.
        ask(&mut game, TestAsk::Crates { good: "tea_and_coffee".into(), count: 1 }).unwrap();
        wait(&mut game, 0.2, None);
        ask(&mut game, TestAsk::EmptyHold).unwrap();
        assert!(game.combat_mut().unwrap().npc(near[0]).is_none() && game.ship_pose(near[0]).is_some(), "{kind} is held by {id:?}");
    }
}

#[test]
fn every_story_can_be_started_at_any_chapter() {
    let mut game = open(&MemoryStorage::new(), true);
    game.data = Some(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data"));
    let start = |story: &str, chapter: &str| TestAsk::Story { story: story.into(), chapter: chapter.into() };
    assert_eq!(ask(&mut game, start("second_place", "")), Err(Refusal::Invalid), "not without the stories");
    game.turn_on(Preview::Outposts).unwrap();
    game.turn_on(Preview::Stories).unwrap();
    for (story, chapter) in [("second_place", ""), ("second_place", "canyon"), ("cold_hands", "")] {
        ask(&mut game, start(story, chapter)).unwrap_or_else(|e| panic!("{story}/{chapter}: {e:?}"));
        wait(&mut game, 1.0, None);
    }
    assert_eq!(ask(&mut game, start("second_place", "nowhere")), Err(Refusal::Invalid));
    assert_eq!(ask(&mut game, start("nothing", "")), Err(Refusal::Invalid));
}

#[test]
fn ships_too_big_for_vantrys_pads_are_told_so_and_never_towed_onto_one() {
    let too_big = ["commons", "gannet", "meridian", "nocturne", "patience", "shoal", "slow_lorry"];
    let pads = tl_sim::pads(body::VANTRY);
    for model in tl_sim::cabin::SHIPS {
        let mut game = open(&MemoryStorage::new(), true);
        go(&mut game, "pad/7/1", true);
        ask(&mut game, TestAsk::Ship { model: (*model).into() }).unwrap();
        let big = too_big.contains(model);
        let told = game.request(ANN, TxId(1), Action::HailTower { station: body::VANTRY });
        assert_eq!(told, if big { Err(Refusal::NoSpace) } else { Ok(()) }, "{model}");
        let ship = item(&game);
        // Through the ship's systems: they say what the hull is worth.
        wait(&mut game, 0.1, None); // a tick, for a ship just made to get her insides
        let id = game.ship(ship).unwrap().0;
        game.combat_mut().unwrap().systems_mut(id).unwrap().hull = 0.0;
        wait(&mut game, 0.1, None);
        assert_eq!(game.ship(ship).unwrap().1.hull, 0.0);
        game.request(ANN, TxId(2), Action::HailTower { station: body::VANTRY }).unwrap_or_else(|e| panic!("{model}: {e:?}"));
        assert!(game.ship(ship).unwrap().1.hull > 0.0, "{model} is not towed");
        let at = game.ship(item(&game)).unwrap().1.pose;
        let near = |p: &tl_core::Pose| World::current().change_frame(&at, &Velocity::default(), p.frame, game.tick()).is_some_and(|(s, _)| s.pos.distance(p.pos) < 60.0);
        assert_eq!(pads.iter().any(near), !big, "{model} is towed to {at:?}");
    }
}

#[test]
fn large_ships_towed_to_the_ring_keep_clear_of_each_other() {
    const BOB: AccountId = AccountId(1001);
    const CAT: AccountId = AccountId(1002);
    let mut game = open(&MemoryStorage::new(), true);
    let mut towed: Vec<(tl_core::ItemId, f64)> = vec![];
    for (who, model) in [(ANN, "patience"), (BOB, "shoal"), (CAT, "patience")] {
        if who != ANN {
            game.join(who, "Mate").unwrap();
        }
        let test = |game: &mut World_, t| game.request(who, TxId(rand::random()), Action::Test(t)).unwrap();
        test(&mut game, TestAsk::Go { to: "pad/7/1".into(), ship: true });
        test(&mut game, TestAsk::Ship { model: model.into() });
        let ship = game.jobs().player(who).unwrap().first_ship;
        // Through the ship's systems: they say what the hull is worth.
        wait(&mut game, 0.1, None); // a tick, for a ship just made to get her insides
        let id = game.ship(ship).unwrap().0;
        game.combat_mut().unwrap().systems_mut(id).unwrap().hull = 0.0;
        wait(&mut game, 0.1, None);
        assert_eq!(game.ship(ship).unwrap().1.hull, 0.0);
        game.request(who, TxId(rand::random()), Action::HailTower { station: body::VANTRY }).unwrap();
        towed.push((ship, tl_sim::cabin::ship_spec(model).unwrap().size.max_element() * 0.5));
    }
    let before: Vec<_> = towed.iter().map(|(s, _)| game.ship(*s).unwrap().1.clone()).collect();
    wait(&mut game, 5.0, None);
    for (i, (a, long)) in towed.iter().enumerate() {
        let now = game.ship(*a).unwrap().1;
        assert_eq!(now.hull, before[i].hull, "it touches nothing");
        assert!(now.pose.pos.distance(before[i].pose.pos) < 1.0, "it stays where it was put");
        for (b, other) in &towed[..i] {
            assert!(now.pose.pos.distance(game.ship(*b).unwrap().1.pose.pos) >= long + other - 1.0);
        }
    }
}

/// The menu's wreck lies nine kilometres off, and her job is on the board.
#[test]
fn a_wreck_to_bring_in_can_be_had() {
    let mut game = open(&MemoryStorage::new(), true);
    game.turn_on(tl_server::preview::Preview::Combat).unwrap();
    for kind in ["wren", "scrap"] {
        ask(&mut game, TestAsk::Go { to: format!("wreck/{kind}"), ship: true }).unwrap();
        wait(&mut game, 2.0, None);
    }
    let on: Vec<_> = game.jobs().offers(ANN).into_iter().map(|o| o.def).filter(|d| d.starts_with("wreck_")).collect();
    assert_eq!(on, ["wreck_corrin_ring_stray", "wreck_corrin_ring_wren"]);
    assert!(ask(&mut game, TestAsk::Go { to: "wreck/nobody".into(), ship: true }).is_err());
}

/// Testers look at places that are on no list: any spot on a moon, in a cave, or in the storm.
#[test]
fn any_spot_on_a_moon_can_be_typed_in() {
    let mut game = open(&MemoryStorage::new(), true);
    for (to, moon) in [("at/2/10/20", body::ORU), ("at/3/-40.5/170/0/90", body::SILL), ("at/4/89/-10", body::HALE), ("storm", body::ORU)] {
        go(&mut game, to, false);
        wait(&mut game, 1.0, None);
        let at = me(&game).pose;
        assert_eq!(at.frame, FrameId::Body(moon), "{to}");
        let world = World::current();
        let over = at.pos.length() - world.body(moon).unwrap().radius - world.surface(moon, at.pos.normalize()).unwrap().0;
        assert!((-0.3..0.5).contains(&over), "{to}: {over} m over the ground");
    }
    for to in ["at", "at/2", "at/2/nan/0", "at/2/inf/0", "at/2.5/0/0", "at/-1/0/0", "at/999/0/0", "cave/999/0/0/0", "cave/0/1", "storm/1", "at/2/x/0"] {
        assert!(ask(&mut game, TestAsk::Go { to: to.into(), ship: false }).is_err(), "{to}");
    }
}

/// The rows in the test menu that start with something wrong, as far as a ship left alone shows it.
#[test]
fn trouble_to_fly_with_is_there_and_is_mended_again() {
    let mut g = open(&MemoryStorage::new(), true);
    let it = item(&g);
    let trouble = |g: &mut World_, model: &str, what| {
        ask(g, TestAsk::Mend).unwrap();
        ask(g, TestAsk::Ship { model: model.into() }).unwrap();
        go(g, "flight/salt", true);
        ask(g, TestAsk::Trouble(what))
    };
    trouble(&mut g, "tern", Trouble::JammedFlap).unwrap();
    wait(&mut g, 2.0, Some(PilotInput { mode: tl_core::ship::FlightMode::Air, throttle: 0.2, ..Default::default() }));
    let s = g.ship(it).unwrap().1;
    assert!(s.faults.flap_jam[1].is_some() && s.vel.angular.length() > 0.03, "{:?}", s.vel.angular);
    trouble(&mut g, "tern", Trouble::LostTiles).unwrap();
    wait(&mut g, 0.5, None);
    let s = g.ship(it).unwrap().1;
    assert!(s.condition.tiles_lost == 0.5 && s.faults.flap_jam[1].is_none());
    // The Pick falls until her lift engines are switched on, and lives.
    assert_eq!(trouble(&mut g, "pick", Trouble::JammedFlap), Err(Refusal::Invalid), "no flaps");
    trouble(&mut g, "pick", Trouble::NoFuel).unwrap();
    let mut lit = false;
    for _ in 0..120 * 30 {
        let s = g.ship(it).unwrap().1;
        lit |= s.telemetry.reserve_in == Some(0.0);
        if s.telemetry.feet_down > 2 {
            break;
        }
        wait(&mut g, 0.034, Some(PilotInput { mode: tl_core::ship::FlightMode::Air, gear_down: true, lift_engines: lit, ..Default::default() }));
    }
    let s = g.ship(it).unwrap().1;
    assert!(lit && s.telemetry.feet_down > 0 && s.hull > 0.5, "lit {lit}, hull {}, {:?}", s.hull, s.telemetry);
}

/// WLD-010: dust that nobody can breathe shuts the helmet and uses up a suit's air. Clear air and a ship's cabin do not.
#[test]
fn a_storm_drains_the_suit_of_whoever_stands_out_in_it() {
    let mut game = open(&MemoryStorage::new(), true);
    let own = |g: &World_| g.snapshot(ANN).unwrap().0.own_person.unwrap();
    // The same flat of Oru, far from the storm and then inside it.
    go(&mut game, "at/2/10/20", false);
    wait(&mut game, 60.0, None);
    let clear = own(&game);
    assert_eq!((clear.air, clear.outside), (1.0, tl_core::person::Outside::Safe), "clear air costs nothing");
    go(&mut game, "storm", false);
    wait(&mut game, 60.0, None);
    let blown = own(&game);
    assert_eq!(blown.outside, tl_core::person::Outside::Bad, "the suit says to shut the helmet");
    assert!(me(&game).person.unwrap().helmet_on, "the helmet shuts by itself");
    assert!((0.80..0.97).contains(&blown.air), "{}", blown.air);
    wait(&mut game, 60.0, None);
    assert!(own(&game).air < blown.air - 0.02, "and it goes on");
    // Aboard, in the thick of it, the suit fills again.
    go(&mut game, "flight/storm", true);
    wait(&mut game, 30.0, None);
    assert_eq!(own(&game).air, 1.0, "a cabin keeps the dust out");
}

/// Every row of the test menu that sends somebody to a place by name sends them to one that there is, in a ship
/// that fits there. A row with a bed for its place once did nothing, and only the long check of the client saw it.
#[test]
fn every_row_of_the_menu_leads_somewhere() {
    let list = std::fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../client/test/try_list.gd")).unwrap();
    let mut game = open(&MemoryStorage::new(), true);
    let specs: HashMap<String, ShipSpec> = std::fs::read_dir(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data/ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"))
        .map(|f| (f.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&f).unwrap()).unwrap())).collect();
    let (mut tried, mut bad) = (0, vec![]);
    for row in list.split("{\"title\": \"").skip(1) {
        let title = row.split('"').next().unwrap();
        let mut model = "tern";
        for step in row.split("[\"").skip(1) {
            let mut words = step.split('"');
            let (what, to) = (words.next().unwrap(), words.nth(1).unwrap_or(""));
            if what == "model" {
                model = to;
            }
            // Animals, beaten ships and stories are met where they are, and need more than a place.
            let by_name = !["animal/", "beaten/", "wreck/"].iter().any(|p| to.starts_with(p)) && !["next", "story", ""].contains(&to);
            if !matches!(what, "foot" | "ship") || !by_name {
                continue;
            }
            tried += 1;
            let spot = all().into_iter().find(|s| s.id == to).or_else(|| tl_sim::spots::anywhere(&World::current(), Tick(0), to));
            let good = spot.as_ref().is_some_and(|s| if what == "foot" { s.foot.is_some() } else { s.ship.is_some_and(|b| b.fits(&specs[model])) });
            if !good {
                bad.push(format!("{title}: {what} {to} in a {model}"));
            }
            if what == "foot" && good {
                go(&mut game, to, false);
            }
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
    assert!(tried > 60, "only {tried} places read from the list");
}
