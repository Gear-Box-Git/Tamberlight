//! "Bring me back": out of every known trap, and no way to travel, flee or lose cargo.

use glam::DVec3;
use std::{collections::HashMap, path::Path, sync::Once};
use tl_core::{msg::*, person::Stance, test::TestAsk, AccountId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::FootInput;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{bring_back::{AGAIN, WAIT}, Game, Start};
use tl_sim::{scene, spots::ways_in};
use tl_world::{body, World};

const ANN: AccountId = AccountId(1000);
type World_ = Game<MemoryStorage>;

/// Test asks are only there to set the scene.
fn open() -> World_ {
    static OUTPOSTS: Once = Once::new();
    OUTPOSTS.call_once(|| tl_world::set_outposts(true));
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Flat;
    game.allow_tests();
    game.join(ANN, "Ann").unwrap();
    game.take_out();
    game
}
fn test(game: &mut World_, a: TestAsk) {
    game.request(ANN, TxId(rand::random()), Action::Test(a)).unwrap();
}
fn go(game: &mut World_, to: &str, ship: bool) {
    test(game, TestAsk::Go { to: to.into(), ship });
}
fn ask(game: &mut World_) -> Result<(), Refusal> {
    game.request(ANN, TxId(rand::random()), Action::BringBack)
}
fn wait(game: &mut World_, seconds: f64, input: Option<FootInput>) -> Vec<BackNews> {
    for _ in 0..(seconds * 30.0) as u32 {
        game.step(|_, _| input.map_or(Control::None, Control::Foot));
    }
    game.take_out().into_iter().filter_map(|(_, m)| if let ToClient::Event(GameEvent::Back(n)) = m { Some(n) } else { None }).collect()
}
fn me(game: &World_) -> EntityState {
    game.snapshot(ANN).unwrap().0.entities.into_iter().find(|e| e.person.is_some()).unwrap()
}
fn put(game: &mut World_, frame: FrameId, pos: DVec3) {
    game.move_person(ANN, Pose { frame, pos, rot: glam::DQuat::IDENTITY });
}
/// Brought back, for this fee, and standing where they can walk.
fn comes_back(game: &mut World_, what: &str, fee: i64) {
    ask(game).unwrap_or_else(|e| panic!("{what}: {e:?}"));
    let news = wait(game, WAIT as f64 + 0.5, None);
    assert!(news.contains(&BackNews::Done { fee }), "{what}: {news:?}");
    wait(game, 1.0, None);
    walks(game, what);
}
fn walks(game: &mut World_, what: &str) {
    let from = me(game);
    assert!(matches!(from.person.as_ref().unwrap().stance, Stance::Stand | Stance::Crouch), "{what}: {from:?}");
    assert!(can_walk(game), "{what}: cannot walk from {:?}", from.pose);
}
/// At a wreck adrift nobody stands: there is no floor, and no weight.
fn adrift(name: &str, stance: Stance) -> bool {
    name.starts_with("wreck_") && stance == Stance::Float
}
fn can_walk(game: &mut World_) -> bool {
    (0..8).any(|i| {
        let at = me(game).pose;
        wait(game, 1.5, Some(FootInput { move_dir: DVec3::NEG_Z, yaw: f64::from(i) * 0.785, ..Default::default() }));
        let now = me(game).pose;
        now.frame == at.frame && now.pos.distance(at.pos) > 0.8
    })
}

#[test]
fn every_way_in_can_be_stood_on_and_walked_from() {
    let mut game = open();
    let world = World::current();
    let ways = ways_in();
    assert!(ways.len() > 100);
    let mut bad = Vec::new();
    for w in ways {
        game.move_person(ANN, w);
        wait(&mut game, 1.0, None);
        let at = me(&game).pose;
        let was = world.change_frame(&w, &Default::default(), at.frame, game.tick()).unwrap().0;
        let stands = matches!(me(&game).person.unwrap().stance, Stance::Stand | Stance::Crouch);
        let b = scene().iter().filter(|b| b.pose.frame == w.frame).min_by(|a, b| a.pose.pos.distance(w.pos).total_cmp(&b.pose.pos.distance(w.pos))).unwrap();
        let floats = adrift(&b.name, me(&game).person.unwrap().stance);
        if !(stands || floats) || at.pos.distance(was.pos) > 1.0 || !(floats || can_walk(&mut game)) {
            bad.push(format!("{} at {:?}: moved {:.1}, {:?}", b.name, b.pose.rot.inverse() * (w.pos - b.pose.pos), at.pos.distance(was.pos), me(&game).person.unwrap().stance));
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

#[test]
fn out_of_every_known_trap() {
    let hangar = scene().iter().find(|b| b.name == "corrin_hangar").unwrap();
    let mut game = open();
    // Over the wall of the flat, where there is no weight.
    put(&mut game, hangar.pose.frame, hangar.pose.pos + hangar.pose.rot * DVec3::new(37.0, 0.0, 22.0));
    wait(&mut game, 3.0, None);
    comes_back(&mut game, "over the flat's wall", 0);
    // Outside the parapet at Vantry, and down in the canyon.
    for at in [DVec3::new(35.0, 1.0, -10.6), DVec3::new(0.0, -60.0, -28.0)] {
        let mut game = open();
        put(&mut game, FrameId::Body(body::VANTRY), at);
        wait(&mut game, 6.0, None);
        comes_back(&mut game, "over the parapet", 0);
        assert_eq!(me(&game).pose.frame, FrameId::Body(body::VANTRY));
    }
    // On top of the cupboards in the Tern, in flight.
    let mut game = open();
    go(&mut game, "flight/near", true);
    game.request(ANN, TxId(9), Action::LeaveSeat).unwrap();
    let ship = me(&game).pose.frame;
    put(&mut game, ship, DVec3::new(-1.95, 2.0, -13.9));
    comes_back(&mut game, "on the cupboard", 0);
    assert_eq!(me(&game).pose.frame, ship);
}

#[test]
fn outside_a_ship_it_is_the_way_in_and_without_one_home() {
    let mut game = open();
    go(&mut game, "wild/salt_flat", true);
    let ship = me(&game).pose.frame;
    go(&mut game, "wild/salt_flat", false);
    let there = me(&game).pose;
    comes_back(&mut game, "beside the ship", 0);
    assert_eq!(me(&game).pose.frame, ship);
    // The same place, with the ship gone.
    let mut game = open();
    let had = game.jobs().ledger().credits(ANN);
    put(&mut game, there.frame, there.pos);
    let fee = had.min(150);
    comes_back(&mut game, "left behind", fee);
    assert_eq!(me(&game).pose.frame, FrameId::Body(body::CORRIN));
    assert_eq!(game.jobs().ledger().credits(ANN), had - fee);
}

#[test]
fn a_crate_in_hand_comes_along_or_stays_but_is_never_lost_or_doubled() {
    let mut game = open();
    go(&mut game, "wild/salt_flat", true);
    test(&mut game, TestAsk::Crates { good: "cold_medicine".into(), count: 1 });
    let (id, at) = game.crates().crates().map(|(id, c)| (id, c.pose)).next().unwrap();
    game.request(ANN, TxId(8), Action::LeaveSeat).unwrap();
    game.move_person(ANN, at);
    wait(&mut game, 1.0, None);
    game.request(ANN, TxId(9), Action::PickUp { item: id }).unwrap();
    let held = |g: &World_| me(g).person.unwrap().carrying;
    let ship = me(&game).pose.frame;
    ask(&mut game).unwrap();
    assert!(wait(&mut game, 10.5, None).contains(&BackNews::Done { fee: 0 }));
    assert_eq!((held(&game), me(&game).pose.frame), (Some(id), ship), "a short way, with it");
    // Far from everything it is put down where they stood.
    wait(&mut game, AGAIN as f64, None);
    go(&mut game, "wild/salt_flat", false);
    let mut far = me(&game).pose;
    far.pos = (far.pos.normalize() + DVec3::new(0.02, 0.0, 0.0)).normalize() * far.pos.length();
    if held(&game).is_some() {
        put(&mut game, far.frame, far.pos);
        ask(&mut game).unwrap();
        let news = wait(&mut game, 10.5, None);
        assert!(news.iter().any(|n| matches!(n, BackNews::Done { fee } if *fee > 0)), "{news:?}");
        assert_eq!(held(&game), None);
    } else {
        panic!("the crate was let go by the teleport");
    }
    let left: Vec<_> = game.crates().crates().map(|(i, c)| (i, c.pose.frame)).collect();
    assert_eq!(left, [(id, far.frame)]);
}

/// Every place of the test menu: you land on your feet, stay there, and can walk off.
#[test]
fn every_place_in_the_test_menu_can_be_stood_on_and_walked_from() {
    let mut game = open();
    let mut bad = Vec::new();
    for spot in tl_sim::spots::spots(&World::current()) {
        if spot.foot.is_none() {
            continue;
        }
        // With their ship there too, where it can come, as in "Try this".
        if spot.ship.is_some_and(|b| b.fits(&ShipSpec::tern())) {
            go(&mut game, &spot.id, true);
            wait(&mut game, 1.0, None);
        }
        go(&mut game, &spot.id, false);
        let first = me(&game).pose;
        wait(&mut game, 2.0, None);
        let e = me(&game);
        let moved = if e.pose.frame == first.frame { e.pose.pos.distance(first.pos) } else {
            let was = World::current().change_frame(&first, &Default::default(), e.pose.frame, game.tick()).unwrap().0;
            e.pose.pos.distance(was.pos)
        };
        let stance = e.person.unwrap().stance;
        let floats = adrift(&spot.id, stance);
        if !(floats || matches!(stance, Stance::Stand | Stance::Crouch)) || moved > 1.0 || !(floats || can_walk(&mut game)) {
            bad.push(format!("{}: moved {moved:.1}, {stance:?}, {first:?}", spot.id));
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

#[test]
fn not_for_travel() {
    let mut game = open();
    // Moving stops it, and nothing happens.
    ask(&mut game).unwrap();
    game.request(ANN, TxId(7), Action::Say { channel: Channel::Nearby, text: "/stuck".into() }).unwrap(); // twice is once
    assert_eq!(wait(&mut game, 1.0, None), [BackNews::Wait { seconds: WAIT as u32 }]);
    let walk = FootInput { move_dir: DVec3::NEG_Z, ..Default::default() };
    assert_eq!(wait(&mut game, 0.2, Some(walk)), [BackNews::Stopped]);
    let at = me(&game).pose.pos;
    assert_eq!(wait(&mut game, WAIT as f64 + 1.0, None), []);
    assert!(me(&game).pose.pos.distance(at) < 1.0);
    // Once, then not for a while, and leaving the game does not help.
    comes_back(&mut game, "first", 0);
    assert_eq!(ask(&mut game), Err(Refusal::Busy));
    game.leave(ANN);
    wait(&mut game, 1.0, None);
    game.join(ANN, "Ann").unwrap();
    assert_eq!(ask(&mut game), Err(Refusal::Busy));
    wait(&mut game, AGAIN as f64, None);
    assert_eq!(ask(&mut game), Ok(()));
    // In a seat there is the tow.
    let mut game = open();
    go(&mut game, "flight/near", true);
    assert_eq!(ask(&mut game), Err(Refusal::NotAllowed));
}
