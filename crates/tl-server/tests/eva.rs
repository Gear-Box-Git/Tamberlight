//! Out of every ship by every door that leads outside, in space, and home again.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, person::Stance, ship::{FlightMode, PilotInput}, test::TestAsk, AccountId, EntityId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::Game;
use tl_sim::{cabin::{cabin, ship_spec, CabinDoor, SHIPS}, Own};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type World_ = Game<MemoryStorage>;

fn open() -> World_ {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = SHIPS.iter().map(|m| (m.to_string(), ship_spec(m).unwrap().clone())).collect::<HashMap<_, _>>();
    let mut game = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.allow_tests();
    game.join(ANN, "Ann").unwrap();
    game
}

fn test(game: &mut World_, ask: TestAsk) {
    game.request(ANN, TxId(rand::random()), Action::Test(ask.clone())).unwrap_or_else(|e| panic!("{ask:?}: {e:?}"));
}

/// Ann at the controls of a ship like this, in open space.
fn aloft(model: &str) -> (World_, EntityId, ItemId) {
    let mut game = open();
    test(&mut game, TestAsk::Go { to: "flight/far".into(), ship: true });
    test(&mut game, TestAsk::Ship { model: model.into() });
    walk(&mut game, 5, FootInput::default());
    let item = game.jobs().player(ANN).unwrap().first_ship;
    let ship = game.ship(item).unwrap().0;
    (game, ship, item)
}

fn walk(game: &mut World_, ticks: u32, input: FootInput) {
    (0..ticks).for_each(|_| game.step(|_, _| Control::Foot(input)));
}

fn person(game: &World_, who: AccountId) -> FootState {
    let Some((_, Some(Own::Person { state, .. }))) = game.own_view(who) else { panic!("not on foot") };
    *state
}
fn me(game: &World_) -> FootState {
    person(game, ANN)
}

fn press(game: &mut World_, ship: EntityId, door: &str) -> Result<(), Refusal> {
    game.request(ANN, TxId(rand::random()), Action::Interact { target: ship, point: door.into() })
}

/// Follows what she is told of doors.
#[derive(Default)]
struct Told(HashMap<String, f32>);
impl Told {
    fn hear(&mut self, game: &mut World_, ship: EntityId) {
        for (_, m) in game.take_out() {
            match m {
                ToClient::Event(GameEvent::PointChanged { target, point, open }) if target == ship => drop(self.0.insert(point, open)),
                _ => {}
            }
        }
    }
    fn is(&self, point: &str) -> bool {
        self.0.get(point).is_some_and(|v| *v > 0.5)
    }
}

/// Everything someone does to get out by a door and come home, or what went wrong. With `shut`, somebody
/// shuts the door behind them.
fn trip(game: &mut World_, ship: EntityId, model: &str, door: &CabinDoor, shut: bool, burns: bool) -> Result<(), String> {
    let c = cabin(model).unwrap();
    let way = c.way_out(door).ok_or("no way out")?;
    let mut told = Told::default();
    let inside = way.at - way.out * 0.9;
    let floor = c.deck_under(inside).unwrap_or(door.pos.y);
    game.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: DVec3 { y: floor + 0.02, ..inside }, rot: DQuat::from_rotation_arc(DVec3::NEG_Z, DVec3 { y: 0.0, ..way.out }.normalize()) });
    walk(game, 5, FootInput::default());
    // Twice, as someone in a hurry does.
    for _ in 0..2 {
        press(game, ship, &door.name).map_err(|e| format!("refused {e:?}"))?;
        walk(game, 5, FootInput::default());
    }
    for tick in 0.. {
        told.hear(game, ship);
        if told.is(&door.name) {
            break;
        }
        walk(game, 1, FootInput::default());
        if tick > 30 * 5 {
            return Err(format!("still shut: {:?}", told.0));
        }
    }
    walk(game, 30 * (door.seconds as u32 + 1), FootInput::default());
    let yaw = me(game).last_input_yaw;
    for tick in 0.. {
        if !matches!(me(game).frame, FrameId::Interior(_)) {
            break;
        }
        walk(game, 1, FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() });
        if tick > 30 * 15 {
            return Err(format!("not out, at {:.1} {:?}, door at {:.1} out {:.1}", me(game).pos, me(game).frame, way.at, way.out));
        }
    }
    walk(game, 30 * 3, FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() });
    if burns { // pressed against the doorway as like as not
    } else if me(game).stance != Stance::Float {
        return Err(format!("does not float but {:?} at {:.1} {:?}", me(game).stance, me(game).pos, me(game).frame));
    }
    if shut {
        press(game, ship, &door.name).map_err(|e| format!("not shut from outside: {e:?}")).or_else(|e| if e.contains("TooFar") { Ok(()) } else { Err(e) })?;
        walk(game, 30 * 3, FootInput::default());
    }
    // Sooner than those who find no way in are fetched.
    for tick in 0.. {
        if me(game).frame == FrameId::Interior(ship) {
            break;
        }
        walk(game, 1, FootInput { home: true, yaw, ..Default::default() });
        if tick > 30 * 70 {
            told.hear(game, ship);
            return Err(format!("not home, at {:.2} v {:.2} {:?}, {:?} {way:?} {:?}", me(game).pos, me(game).vel, me(game).frame, me(game).stance, told.0));
        }
    }
    Ok(())
}

const AHEAD: Velocity = Velocity { linear: DVec3::new(0.0, 0.0, -900.0), angular: DVec3::ZERO };
const LONG: Velocity = Velocity { linear: DVec3::new(120.0, -40.0, 900.0), angular: DVec3::ZERO };

/// Lights a long burn and keeps at it for a while.
fn burn(game: &mut World_, item: ItemId) {
    game.request(ANN, TxId(rand::random()), Action::PlotBurn { to: Some(tl_world::body::VANTRY) }).unwrap();
    let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
    for _ in 0..30 * 120 {
        if game.ship(item).unwrap().1.burn.is_some_and(|b| b.elapsed.is_some_and(|t| t > 3.0)) {
            return;
        }
        game.step(|_, _| Control::Pilot(go));
    }
    panic!("the burn never lit");
}

/// Over a moon and above its air, where long burns end.
fn over_a_moon(game: &mut World_, item: ItemId, vel: Velocity) {
    test(game, TestAsk::Go { to: "flight/entry".into(), ship: true });
    let s = game.ship_mut(item).unwrap();
    s.pose.pos += s.pose.pos.normalize() * 5_000.0;
    s.vel = Velocity { linear: s.pose.rot * vel.linear, ..vel };
}

#[test]
fn every_way_out_of_every_ship_can_be_used_anywhere_in_space() {
    let turning = Velocity { angular: DVec3::new(0.02, 0.1, -0.05), ..LONG };
    let faults: Vec<_> = std::thread::scope(|all| {
        let one = |part: usize| move || {
            let mut faults = vec![];
            for model in SHIPS.iter().skip(part).step_by(4) {
                for door in cabin(model).unwrap().doors.iter().filter(|d| d.is_outer()) {
                    for how in ["drifting", "turning", "still over a moon", "flying over a moon", "in a burn"] {
                        let (mut game, ship, item) = aloft(model);
                        match how {
                            "drifting" => game.ship_mut(item).unwrap().vel = LONG,
                            "turning" => game.ship_mut(item).unwrap().vel = turning,
                            "in a burn" => burn(&mut game, item),
                            _ => over_a_moon(&mut game, item, if how.starts_with("still") { Velocity::default() } else { AHEAD }),
                        }
                        // The pilot goes too, and nobody flies her.
                        game.request(ANN, TxId(rand::random()), Action::LeaveSeat).unwrap();
                        if let Err(e) = trip(&mut game, ship, model, door, how == "drifting" || how.starts_with("still"), how == "in a burn") {
                            faults.push(format!("{model} {} {how}: {e}", door.name));
                        }
                    }
                }
            }
            faults
        };
        let parts: Vec<_> = (0..4).map(|p| all.spawn(one(p))).collect();
        parts.into_iter().flat_map(|p| p.join().unwrap()).collect()
    });
    assert!(faults.is_empty(), "{} faults:\n{}", faults.len(), faults.join("\n"));
}

#[test]
fn a_burn_is_warned_of_before_a_door_opens_and_leaves_whoever_steps_out_behind() {
    let (mut game, ship, item) = aloft("wren");
    burn(&mut game, item);
    game.request(ANN, TxId(rand::random()), Action::LeaveSeat).unwrap();
    game.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.6, -0.98, -1.4), rot: DQuat::from_rotation_y(-1.571) });
    walk(&mut game, 5, FootInput::default());
    let mut told = Told::default();
    press(&mut game, ship, "door_entry").unwrap();
    walk(&mut game, 30 * 5, FootInput::default());
    told.hear(&mut game, ship);
    assert_eq!((told.0.get("warn_door_entry"), told.is("door_entry")), (Some(&2.0), false));
    walk(&mut game, 60, FootInput::default());
    press(&mut game, ship, "door_entry").unwrap();
    press(&mut game, ship, "door_entry").unwrap();
    walk(&mut game, 30 * 6, FootInput::default());
    told.hear(&mut game, ship);
    assert!(told.is("door_entry"));
    // Clear of the wings, which would sweep her along.
    game.move_person(ANN, Pose { frame: FrameId::Beside(ship), pos: DVec3::new(0.0, 12.0, 0.0), rot: DQuat::IDENTITY });
    let yaw = me(&game).last_input_yaw;
    walk(&mut game, 30 * 2, FootInput { yaw, hold: true, ..Default::default() });
    let b = game.ship(item).unwrap().1;
    assert_eq!(me(&game).frame, FrameId::System, "left behind {:?} {} {}", b.burn, b.vel.linear, me(&game).pos);
    assert!(me(&game).vel.length() < 5_000.0, "at the burn's speed, {}", me(&game).vel);
    let away = tl_world::World::current().change_frame(&me(&game).pose(), &Velocity::default(), FrameId::System, game.tick()).unwrap().0.pos.distance(game.ship(item).unwrap().1.pose.pos);
    assert!(away > 1_000.0, "only {away} m");
    walk(&mut game, 30 * 6, FootInput { home: true, yaw, ..Default::default() });
    assert_eq!(me(&game).frame, FrameId::Interior(ship), "and fetched");
}

#[test]
fn two_people_in_and_out_while_one_of_them_flies_badly() {
    let mut roll = 11_u64;
    let mut next = |n: u64| {
        roll ^= roll << 13;
        roll ^= roll >> 7;
        roll ^= roll << 17;
        roll % n
    };
    for (n, model) in ["tern", "wren", "gannet", "mastiff", "relay", "stray"].into_iter().enumerate() {
        let (mut game, ship, item) = aloft(model);
        game.join(BOB, "Bob").unwrap();
        if n % 2 == 1 {
            over_a_moon(&mut game, item, AHEAD);
        }
        let c = cabin(model).unwrap();
        let outer: Vec<_> = c.doors.iter().filter(|d| d.is_outer()).collect();
        let way = c.way_out(outer[0]).unwrap();
        let inside = way.at - way.out * 0.9;
        let at = DVec3 { y: c.deck_under(inside).unwrap_or(outer[0].pos.y) + 0.02, ..inside };
        let by_the_door = Pose { frame: FrameId::Interior(ship), pos: at, rot: DQuat::from_rotation_arc(DVec3::NEG_Z, DVec3 { y: 0.0, ..way.out }.normalize()) };
        game.move_person(BOB, by_the_door);
        walk(&mut game, 5, FootInput::default());
        let ahead = person(&game, BOB).last_input_yaw;
        let mut walks = FootInput::default();
        let mut flies = PilotInput::default();
        let mut outs = 0;
        for tick in 0..30 * 120_u32 {
            // Back to the way out whenever he is in, and asks for it twice.
            if tick % 450 == 0 && matches!(person(&game, BOB).frame, FrameId::Interior(_)) {
                game.move_person(BOB, by_the_door);
                for _ in 0..2 {
                    let _ = game.request(BOB, TxId(rand::random()), Action::Interact { target: ship, point: outer[0].name.clone() });
                }
            }
            if tick % 20 == 0 {
                let ways = [DVec3::NEG_Z, DVec3::NEG_Z, DVec3::Z, DVec3::X, DVec3::Y, DVec3::ZERO];
                walks = FootInput { move_dir: ways[next(6) as usize], yaw: ahead + if next(3) == 0 { next(628) as f64 / 100.0 } else { next(3) as f64 * 0.1 - 0.1 }, home: next(4) == 0, hold: next(5) == 0, jump: next(5) == 0, dampeners: next(2) == 0, ..Default::default() };
                let some = |n: u64| n as f64 / 50.0 - 1.0;
                flies = PilotInput { translate: DVec3::new(some(next(100)), some(next(100)), some(next(100))), rotate: DVec3::new(some(next(100)), some(next(100)), some(next(100))) * 0.3, ..Default::default() };
            }
            if next(60) == 0 {
                let door = &c.doors[next(c.doors.len() as u64) as usize];
                let door = if next(3) > 0 { outer[0] } else { door };
                let _ = game.request(BOB, TxId(rand::random()), Action::Interact { target: ship, point: door.name.clone() });
            }
            game.step(|who, _| if who == ANN { Control::Pilot(flies) } else { Control::Foot(walks) });
            let bob = person(&game, BOB);
            assert!(bob.pos.is_finite() && bob.vel.is_finite());
            outs += u32::from(!matches!(bob.frame, FrameId::Interior(_)));
        }
        assert!(outs > 60, "{model}: he hardly got out, {outs}");
        // However that ended, with Ann out of her seat he gets home.
        game.request(ANN, TxId(rand::random()), Action::LeaveSeat).unwrap();
        for _ in 0..30 * 80 {
            game.step(|who, _| Control::Foot(FootInput { home: who == BOB, ..Default::default() }));
        }
        assert_eq!(person(&game, BOB).frame, FrameId::Interior(ship), "{model}: at {:.1}", person(&game, BOB).pos);
    }
}
