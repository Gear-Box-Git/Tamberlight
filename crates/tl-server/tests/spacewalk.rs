//! People outside their ships in space, as the server runs it.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{
    msg::*,
    person::{Outside, Stance},
    ship::PilotInput,
    AccountId, EntityId, FrameId, Pose, TxId,
};
use tl_flight::ShipSpec;
use tl_foot::FootState;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, Start};
use tl_sim::Own;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
/// Beside the airlock's door, in the ship's axes.
const PORCH: DVec3 = DVec3::new(5.0, -2.0, -15.2);

fn open(disk: &MemoryStorage) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    game
}

/// Ann outside her ship, at rest in deep space.
fn outside(disk: &MemoryStorage) -> (Game<MemoryStorage>, EntityId) {
    let mut game = open(disk);
    game.join(ANN, "Ann").unwrap();
    let item = game.jobs().player(ANN).unwrap().first_ship;
    let ship = game.ship(item).unwrap().0;
    let s = game.ship_mut(item).unwrap();
    s.pose = Pose { frame: FrameId::System, pos: DVec3::new(2.0e10, 3.0e9, 1.0e9), rot: DQuat::from_rotation_y(0.6) };
    s.vel = Default::default();
    game.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, -2.05, -9.0), rot: DQuat::IDENTITY });
    walk(&mut game, 30, FootInput::default());
    assert!(!seen(&game, ship).1, "no helmet indoors");
    game.move_person(ANN, Pose { frame: FrameId::Beside(ship), pos: PORCH, rot: DQuat::IDENTITY });
    (game, ship)
}

fn walk(game: &mut Game<MemoryStorage>, ticks: u32, input: FootInput) {
    (0..ticks).for_each(|_| game.step(|_, _| Control::Foot(input)));
}

fn person(game: &Game<MemoryStorage>, who: AccountId) -> FootState {
    let Some(Own::Person { state, .. }) = game.snapshot(who).unwrap().1 else { panic!("not on foot: {:?}", game.snapshot(who).unwrap().1) };
    *state
}

/// How far from the ship's middle, and whether the helmet is on, as others see it.
fn seen(game: &Game<MemoryStorage>, _ship: EntityId) -> (f64, bool) {
    let snap = game.snapshot(ANN).unwrap().0;
    let me = snap.entities.iter().find_map(|e| e.person.map(|p| (e.pose.pos.length(), p.helmet_on)));
    me.unwrap()
}

fn suit_news(game: &mut Game<MemoryStorage>) -> Vec<SuitNews> {
    let news = |m| if let ToClient::Event(GameEvent::Suit(n)) = m { Some(n) } else { None };
    game.take_out().into_iter().filter(|(a, _)| *a == ANN).filter_map(|(_, m)| news(m)).collect()
}

#[test]
fn outside_the_helmet_shuts_and_she_stays_beside_the_ship() {
    let (mut game, ship) = outside(&MemoryStorage::new());
    walk(&mut game, 30 * 20, FootInput::default());
    let me = person(&game, ANN);
    assert_eq!((me.frame, me.stance), (FrameId::Beside(ship), Stance::Float));
    assert!(me.pos.distance(PORCH) < 1.0, "{}", me.pos);
    assert!(seen(&game, ship).1, "helmet on");
    let own = game.snapshot(ANN).unwrap().0.own_person.unwrap();
    assert_eq!(own.outside, Outside::None);
    assert!((0.95..1.0).contains(&own.air), "{}", own.air);
    let off = game.request(ANN, TxId(1), Action::Helmet { on: false });
    assert_eq!(off, Err(Refusal::NotAllowed));
}

#[test]
fn a_ship_that_burns_away_leaves_her_behind_and_she_is_fetched() {
    let (mut game, ship) = outside(&MemoryStorage::new());
    walk(&mut game, 30, FootInput::default());
    game.join(BOB, "Bob").unwrap();
    // Away from her, so that no wing takes her along. Nobody flies it here: it is given its speed by hand, as a hard burn would.
    let item = game.jobs().player(ANN).unwrap().first_ship;
    for _ in 0..30 * 40 {
        let s = game.ship_mut(item).unwrap();
        s.vel.linear += s.pose.rot * DVec3::NEG_X;
        game.step(|_, _| Control::Foot(FootInput::default()));
    }
    let me = person(&game, ANN);
    assert_eq!(me.frame, FrameId::System, "left behind at {}", me.pos);
    // Nobody in reach to fly home to: she is picked up.
    suit_news(&mut game);
    walk(&mut game, 30 * 8, FootInput { home: true, ..Default::default() });
    assert_eq!(person(&game, ANN).frame, FrameId::Interior(ship));
    assert_eq!(suit_news(&mut game), [SuitNews::BroughtBack]);
}

#[test]
fn air_runs_out_with_warnings_and_she_wakes_aboard() {
    let (mut game, ship) = outside(&MemoryStorage::new());
    walk(&mut game, 30 * 850, FootInput::default());
    assert_eq!(suit_news(&mut game), [SuitNews::AirLow]);
    assert_eq!(person(&game, ANN).frame, FrameId::Beside(ship));
    walk(&mut game, 30 * 90, FootInput::default());
    assert_eq!(suit_news(&mut game), [SuitNews::AirGone, SuitNews::BroughtBack]);
    assert_eq!(person(&game, ANN).frame, FrameId::Interior(ship));
    walk(&mut game, 30 * 25, FootInput::default());
    let own = game.snapshot(ANN).unwrap().0.own_person.unwrap();
    assert_eq!((own.air, own.outside, own.limbs), (1.0, Outside::Safe, [1.0; 6]));
    assert!(!seen(&game, ship).1, "helmet off indoors");
}

#[test]
fn dropping_out_on_a_spacewalk_or_a_restart_ends_aboard() {
    for restart in [false, true] {
        let disk = MemoryStorage::new();
        let (mut game, _) = outside(&disk);
        // Out through the door, so the server knows which ship she left.
        walk(&mut game, 30 * 60, FootInput::default());
        if restart {
            game.save();
            drop(game);
            game = open(&disk);
        } else {
            game.quit(ANN);
            for _ in 0..30 * 10 {
                game.step(|_, _| Control::Pilot(PilotInput::default()));
            }
            assert!(!game.has(ANN));
        }
        game.join(ANN, "Ann").unwrap();
        let me = person(&game, ANN);
        assert!(matches!(me.frame, FrameId::Interior(_)), "{:?}", me.frame);
        let air = game.snapshot(ANN).unwrap().0.own_person.unwrap().air;
        assert!(air < 0.95, "the suit was used: {air}");
    }
}

/// Ann and Bob in the airlock of a ship that drifts in deep space.
fn both_in_the_lock() -> (Game<MemoryStorage>, EntityId) {
    let (mut game, ship) = outside(&MemoryStorage::new());
    game.join(BOB, "Bob").unwrap();
    for (who, x, z) in [(ANN, 1.2, -14.5), (BOB, 0.4, -15.4)] {
        game.move_person(who, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(x, -2.03, z), rot: DQuat::IDENTITY });
    }
    walk(&mut game, 2, FootInput::default());
    (game, ship)
}

fn door(game: &mut Game<MemoryStorage>, who: AccountId, ship: EntityId, name: &str, n: u64) -> Result<(), Refusal> {
    game.request(who, TxId(n.into()), Action::Interact { target: ship, point: name.into() }).map(|_| ())
}

/// How far a door is open, as last told to either of them.
fn heard(game: &mut Game<MemoryStorage>, doors: &mut HashMap<String, f32>) {
    for (_, m) in game.take_out() {
        if let ToClient::Event(GameEvent::PointChanged { point, open, .. }) = m {
            doors.insert(point, open);
        }
    }
}

#[test]
fn a_door_that_shuts_on_someone_neither_throws_nor_traps_them() {
    // From well inside the lock to well outside, a little further each time.
    for step in 0..12 {
        let (mut game, ship) = both_in_the_lock();
        door(&mut game, ANN, ship, "door_side", 1).unwrap();
        walk(&mut game, 30 * 10, FootInput::default());
        let at = DVec3::new(1.6 + 0.15 * f64::from(step), -2.03, -15.2);
        let frame = if at.x < 2.4 { FrameId::Interior(ship) } else { FrameId::Beside(ship) };
        game.move_person(BOB, Pose { frame, pos: at, rot: DQuat::IDENTITY });
        walk(&mut game, 1, FootInput::default());
        door(&mut game, ANN, ship, "door_side", 2).unwrap();
        let mut last = person(&game, BOB);
        for tick in 0..30 * 8 {
            walk(&mut game, 1, FootInput::default());
            let now = person(&game, BOB);
            if now.frame == last.frame {
                assert!(now.pos.distance(last.pos) < 0.25, "from {at}, tick {tick}: {} to {}", last.pos, now.pos);
            }
            assert!(now.pos.distance(at) < 3.0, "from {at}, tick {tick}: thrown to {}", now.pos);
            last = now;
        }
        // Whichever side he ended on, he can still move.
        let from = person(&game, BOB).pos;
        let went = |yaw: f64, game: &mut Game<MemoryStorage>| {
            walk(game, 45, FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() });
            person(game, BOB).pos.distance(from) > 0.3
        };
        assert!((0..4).any(|i| went(f64::from(i) * 1.571, &mut game)), "stuck at {from}, put at {at}");
    }
}

#[test]
fn two_people_mashing_everything_in_one_airlock() {
    let (mut game, ship) = both_in_the_lock();
    let mut roll = 7_u64;
    let mut next = |n: u64| {
        roll ^= roll << 13;
        roll ^= roll >> 7;
        roll ^= roll << 17;
        roll % n
    };
    let mut doors = HashMap::new();
    let mut input = [FootInput::default(); 2];
    let (mut outs, mut last) = ([0; 2], [ANN, BOB].map(|w| person(&game, w)));
    for tick in 0..30 * 240_u64 {
        if tick % 15 == 0 {
            for i in &mut input {
                // Half the time straight for the outer door.
                let door = next(2) == 0;
                let way = if door { DVec3::X } else { [DVec3::NEG_Z, DVec3::Z, DVec3::X, DVec3::NEG_X, DVec3::Y, DVec3::ZERO][next(6) as usize] };
                *i = FootInput {
                    move_dir: way,
                    yaw: if door { 0.0 } else { next(628) as f64 / 100.0 },
                    pitch: next(200) as f64 / 100.0 - 1.0,
                    run: next(3) == 0,
                    jump: next(4) == 0,
                    crouch: next(4) == 0,
                    hold: next(5) == 0,
                    home: next(3) == 0,
                    dampeners: next(2) == 0,
                    ..Default::default()
                };
            }
        }
        // Sometimes twice in a row, sometimes left to finish.
        if next(400) == 0 || tick % 500 < 20 && next(15) == 0 {
            let who = [ANN, BOB][next(2) as usize];
            let what = ["door_side", "door_airlock", "door_side", "door_airlock", "door_cargo"][next(5) as usize];
            let _ = door(&mut game, who, ship, what, tick + 10);
            let _ = game.request(who, TxId((100_000 + tick).into()), Action::Helmet { on: next(2) == 0 });
        }
        game.step(|who, _| Control::Foot(input[usize::from(who == BOB)]));
        heard(&mut game, &mut doors);
        for (n, who) in [ANN, BOB].into_iter().enumerate() {
            let now = person(&game, who);
            assert!(now.pos.is_finite() && now.vel.is_finite());
            if now.frame == last[n].frame {
                assert!(now.pos.distance(last[n].pos) < 1.0, "tick {tick}: {who:?} jumps from {} to {}", last[n].pos, now.pos);
            }
            match now.frame {
                FrameId::Beside(_) => outs[n] += 1,
                FrameId::Interior(_) => assert!(now.pos.y > -2.6 && now.pos.y < 6.0, "tick {tick}: {who:?} through the floor at {}", now.pos),
                f => assert!(now.pos.is_finite(), "{f:?}"),
            }
            let snap = game.snapshot(who).unwrap();
            assert!(snap.0.own_person.unwrap().limbs[0] > 0.9, "tick {tick}: {who:?} chokes with a full suit");
            last[n] = now;
        }
    }
    assert!(outs.iter().all(|n| *n > 30), "nobody got out: {outs:?}");
}

#[test]
fn whoever_holds_on_goes_along_until_she_lets_go() {
    let (mut game, ship) = outside(&MemoryStorage::new());
    let item = game.jobs().player(ANN).unwrap().first_ship;
    // Up against the hull, then held. A ship that pulls harder than about 12 m/s² tears her loose.
    walk(&mut game, 60, FootInput { move_dir: DVec3::NEG_X, ..Default::default() });
    let held = FootInput { hold: true, ..Default::default() };
    walk(&mut game, 45, held);
    let at = person(&game, ANN);
    assert!(at.holding, "{}", at.pos);
    for _ in 0..30 * 10 {
        let s = game.ship_mut(item).unwrap();
        s.vel.linear += s.pose.rot * DVec3::NEG_Z * 0.15;
        s.vel.angular = DVec3::new(0.0, 0.0, 0.3);
        game.step(|_, _| Control::Foot(held));
    }
    let after = person(&game, ANN);
    assert_eq!(after.frame, FrameId::Beside(ship));
    assert!(after.pos.distance(at.pos) < 0.3, "{} to {}", at.pos, after.pos);
}

#[test]
fn whoever_flies_home_to_a_shut_door_is_let_in_in_the_end() {
    let (mut game, ship) = outside(&MemoryStorage::new());
    let home = FootInput { home: true, ..Default::default() };
    walk(&mut game, 30 * 60, home);
    assert_eq!(person(&game, ANN).frame, FrameId::Beside(ship), "she waits at the door first");
    walk(&mut game, 30 * 20, home);
    assert_eq!(person(&game, ANN).frame, FrameId::Interior(ship));
}
