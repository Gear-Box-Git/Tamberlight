//! Nobody may be left in a wall, a ceiling or a gap they cannot walk out of.

use glam::{DQuat, DVec3};
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity};
use tl_foot::{sit, FootInput, FootState};
use tl_sim::cabin::{cabin, CabinDoors, SHIPS};
use tl_sim::place::crate_block;
use tl_sim::{bring_in, leave_seat, seat_pose, step_person, Aboard, AllDoors, Around};
use tl_world::World;

const SHIP: EntityId = EntityId(1);

fn aboard(model: &str, test: impl Fn(&Around)) {
    let (world, all, doors) = (World::tamber(), AllDoors::default(), CabinDoors::default());
    let pose = Pose { frame: FrameId::System, pos: DVec3::X * 5.0e10, rot: DQuat::IDENTITY };
    let ship = Aboard { id: SHIP, model, pose, vel: Velocity::default(), doors: &doors, air: None };
    test(&Around { world: &world, doors: &all, ships: vec![ship], crates: vec![], tick: Tick(1) });
}

fn wait(s: &mut FootState, around: &Around, ticks: u32, input: FootInput) {
    (0..ticks).for_each(|_| step_person(s, &input, around));
}

/// How far they get in the best direction in two seconds, with the doors open: small cockpits end
/// at theirs.
fn reach(s: &FootState, around: &Around) -> f64 {
    let ship = &around.ships[0];
    let doors = cabin(ship.model).unwrap().all_open();
    let ships = vec![Aboard { doors: &doors, id: ship.id, model: ship.model, pose: ship.pose, vel: ship.vel, air: None }];
    let around = &Around { world: around.world, doors: around.doors, ships, crates: around.crates.clone(), tick: around.tick };
    let walk = |i: u32| {
        let mut me = *s;
        let yaw = me.last_input_yaw + f64::from(i) * std::f64::consts::FRAC_PI_4;
        wait(&mut me, around, 60, FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() });
        me.pos.distance(s.pos)
    };
    (0..8).map(walk).fold(0.0, f64::max)
}

fn problem(s: &FootState, around: &Around) -> Option<String> {
    let ship = cabin(around.ships[0].model).unwrap();
    let Some(room) = ship.room(s.pos + DVec3::Y * 0.3) else { return Some(format!("in no room at {}", s.pos)) };
    let far = reach(s, around);
    let headroom = room.max.y - (s.pos.y + s.height);
    (!s.grounded || headroom < 0.0 || far < 1.0).then(|| format!("{} at {}: on the floor {}, headroom {headroom:.2}, walks {far:.2} m", room.name, s.pos, s.grounded))
}

#[test]
fn everyone_can_get_up_from_every_seat_and_walk_away() {
    let mut wrong = vec![];
    for model in SHIPS {
        // Rows of the same seat are alike.
        let ship = cabin(model).unwrap();
        for seat in ship.seats.iter().enumerate().filter(|(i, _)| *i < 20 || i % 7 == 0).map(|s| s.1) {
            aboard(model, |around| {
                let mut s = FootState::new(FrameId::Interior(SHIP), seat.pos, DVec3::Y, 0.0);
                sit(&mut s, seat_pose(ship, &seat.name, SHIP).unwrap());
                if !leave_seat(&mut s, around, None) {
                    WRONG.with_borrow_mut(|w| w.push(format!("{model} {}: cannot get up", seat.name)));
                    return;
                }
                let yaw = s.last_input_yaw;
                wait(&mut s, around, 30, FootInput { yaw, ..Default::default() });
                WRONG.with_borrow_mut(|w| w.extend(problem(&s, around).map(|p| format!("{model} {}: {p}", seat.name))));
            });
        }
        wrong.append(&mut WRONG.take());
    }
    assert!(wrong.is_empty(), "{wrong:#?}");
}

thread_local!(static WRONG: std::cell::RefCell<Vec<String>> = const { std::cell::RefCell::new(Vec::new()) });

#[test]
fn whoever_is_put_in_a_ceiling_comes_down_and_can_walk() {
    aboard("tern", |around| {
        let tern = cabin("tern").unwrap();
        let mut wrong = vec![];
        for room in &tern.rooms {
            for up in [0.0, 0.4, 0.9] {
                let mid = (room.min + room.max) * 0.5;
                let mut s = FootState::new(FrameId::Interior(SHIP), mid.with_y(room.min.y + up), DVec3::Y, 0.0);
                wait(&mut s, around, 90, FootInput::default());
                wrong.extend(problem(&s, around).map(|p| format!("{} raised {up}: {p}", room.name)));
            }
        }
        assert!(wrong.is_empty(), "{wrong:#?}");
    });
}

#[test]
fn whoever_was_pushed_out_can_be_brought_back_in() {
    for model in SHIPS {
        aboard(model, |around| {
            let mut s = FootState::new(FrameId::System, DVec3::X * 5.0e10 + DVec3::Y * 40.0, DVec3::Y, 0.0);
            assert!(bring_in(&mut s, SHIP, around), "{model}");
            let yaw = s.last_input_yaw;
            wait(&mut s, around, 30, FootInput { yaw, ..Default::default() });
            assert_eq!(problem(&s, around), None, "{model}");
        });
    }
}

#[test]
fn a_crate_stops_people_and_whoever_is_in_one_gets_out() {
    let (world, all, doors) = (World::tamber(), AllDoors::default(), CabinDoors::default());
    let pose = Pose { frame: FrameId::System, pos: DVec3::X * 5.0e10, rot: DQuat::IDENTITY };
    let floor = Pose { frame: FrameId::Interior(SHIP), pos: DVec3::new(0.0, -2.05, -3.0), rot: DQuat::IDENTITY };
    for edge in [0.6, 0.8, 1.2] {
        let ship = Aboard { id: SHIP, model: "tern", pose, vel: Velocity::default(), doors: &doors, air: None };
        let crates = vec![(floor.frame, crate_block(&floor, edge))];
        let around = Around { world: &world, doors: &all, ships: vec![ship], crates, tick: Tick(1) };
        let mut s = FootState::new(floor.frame, floor.pos + DVec3::Z * 2.0, DVec3::Y, 0.0);
        wait(&mut s, &around, 90, FootInput { move_dir: DVec3::NEG_Z, ..Default::default() });
        let gap = s.pos.z - floor.pos.z - edge * 0.5;
        assert!((0.25..0.4).contains(&gap), "{gap:.2} m from a crate of {edge} m, at {}", s.pos);
        // Where a killed server puts down a crate that someone was carrying.
        for off in [DVec3::ZERO, DVec3::new(0.1, 0.0, 0.05), DVec3::Z * 0.55] {
            let mut s = FootState::new(floor.frame, floor.pos + off, DVec3::Y, 0.0);
            wait(&mut s, &around, 60, FootInput::default());
            assert_eq!(problem(&s, &around), None, "from {off} in a crate of {edge} m");
        }
    }
}

#[test]
fn someone_outside_comes_to_rest_beside_their_moving_ship() {
    let (world, all, doors) = (World::tamber(), AllDoors::default(), CabinDoors::default());
    let vel = Velocity { linear: DVec3::new(900.0, 20.0, -4000.0), ..Default::default() };
    let mut ships = [("own", DVec3::X * 5.0e10, vel), ("passing", DVec3::X * 5.0e10 + DVec3::Y * 40.0, Velocity::default())]
        .map(|(_, pos, vel)| (Pose { frame: FrameId::System, pos, rot: DQuat::IDENTITY }, vel));
    let mut s = FootState::new(FrameId::System, ships[0].0.pos + DVec3::X * 20.0, DVec3::Y, 0.0);
    s.vel = vel.linear + DVec3::new(0.0, 2.0, 1.0);
    let mut last = DVec3::ZERO;
    for tick in 1..90 {
        let list = ships.iter().enumerate().map(|(i, (pose, vel))| Aboard { id: EntityId(i as u64 + 1), model: "tern", pose: *pose, vel: *vel, doors: &doors, air: None });
        let around = Around { world: &world, doors: &all, ships: list.collect(), crates: vec![], tick: Tick(tick) };
        step_person(&mut s, &FootInput::default(), &around);
        ships.iter_mut().for_each(|(p, v)| p.pos += v.linear * tl_core::TICK_DT);
        last = s.pos - ships[0].0.pos;
    }
    assert_eq!(s.stance, tl_core::person::Stance::Float);
    assert!((s.vel - vel.linear).length() < 1e-6, "{}", s.vel);
    assert!(last.distance(DVec3::X * 20.0) < 2.0, "{last}");
}

#[test]
fn with_every_way_out_shut_nobody_leaves_a_ship() {
    let shaft = cabin("patience").unwrap().ladder("ladder_shaft").unwrap();
    // On an inside stair, letting go half way up a ladder, and at a wall between two windows.
    let spots = [
        ("drudge", DVec3::new(-2.6, -1.6, -4.9)),
        ("patience", shaft.foot.lerp(shaft.top, 0.3)),
        ("patience", shaft.foot.lerp(shaft.top, 0.7)),
        ("meridian", DVec3::new(4.4, -0.65, -13.0)),
        ("meridian", DVec3::new(-4.4, -0.65, -16.0)),
    ];
    for (model, at) in spots {
        aboard(model, |around| {
            for i in 0..8 {
                let mut s = FootState::new(FrameId::Interior(SHIP), at, DVec3::Y, 0.0);
                let input = FootInput { move_dir: DVec3::NEG_Z, yaw: f64::from(i) * std::f64::consts::FRAC_PI_4, run: true, ..Default::default() };
                for _ in 0..90 {
                    step_person(&mut s, &input, around);
                    assert_eq!(s.frame, FrameId::Interior(SHIP), "{model}, from {at:.1} to {:.1}", s.pos);
                }
            }
        });
    }
}
