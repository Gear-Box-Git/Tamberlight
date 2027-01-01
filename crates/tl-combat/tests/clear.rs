//! Ships that the server flies keep clear of stations and of other ships.

use glam::{DQuat, DVec3};
use tl_combat::*;
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity};
use tl_flight::ShipSpec;
use tl_sim::{balls, cabin::ship_spec, room_round, AllDoors, Other};
use tl_world::{body, World};

fn flights() -> std::collections::HashMap<String, ShipSpec> {
    ["drudge", "gannet"].into_iter().map(|m| (m.into(), ship_spec(m).unwrap().clone())).collect()
}

/// Sends a freighter from one place to another. Gives the seconds it took, if it came there, and the
/// least room round it, of stations and of `other`.
fn trip(model: &str, frame: FrameId, from: DVec3, to: DVec3, other: Option<DVec3>) -> (Option<u64>, f64) {
    let world = World::tamber();
    let at = |pos| Pose { frame, pos, rot: DQuat::IDENTITY };
    let ships = other.iter().map(|o| Other { pose: at(*o), vel: Velocity::default(), spec: ship_spec("mastiff").unwrap() }).collect();
    let doors = AllDoors { 2: ships, ..Default::default() };
    let mut c = Combat::new(flights(), RaiderData::builtin(), 3);
    let mut next = 0;
    let mut id = || { next += 1; EntityId(next) };
    c.convoy(&world, 7, model, "Patient Margin", &at(from), &at(to), 80.0, true, &mut id).unwrap();
    let (spec, mut least) = (ship_spec(model).unwrap(), f64::INFINITY);
    for t in 1..30 * 400 {
        c.step(&world, &doors, Tick(t), &[], &[], &mut id);
        let Some((_, pose, _)) = c.convoy_pose(7) else { return (None, -1_000.0) }; // wrecked
        if t % 5 == 0 {
            let (pose, _) = world.change_frame(&pose, &Velocity::default(), frame, Tick(t)).unwrap();
            least = least.min(room_round(&world, &doors, &pose, spec, 100.0, Tick(t)));
            for (p, r) in balls(spec) {
                let p = pose.pos + pose.rot * p;
                if frame == FrameId::Body(body::CORRIN) {
                    least = least.min((p.x.hypot(p.z) - 236.0).max(p.y.abs() - 12.0) - r);
                }
                for o in &doors.2 {
                    least = least.min(balls(o.spec).iter().map(|(q, s)| p.distance(o.pose.pos + *q) - r - s).fold(f64::INFINITY, f64::min));
                }
            }
        }
        if c.take_happened().iter().any(|h| matches!(h, Happened::Arrived { .. })) {
            return (Some(t / 30), least);
        }
    }
    (None, least)
}

#[test]
fn freighters_go_round_a_station_and_ships_in_their_way() {
    let hub = FrameId::Body(body::CORRIN);
    let mut runs = vec![];
    for n in 0..6 {
        let way = DQuat::from_rotation_y(f64::from(n) * 1.05) * DVec3::new(1.0, f64::from(n % 3) * 0.4 - 0.4, 0.0).normalize();
        runs.push((["drudge", "gannet"][n as usize % 2], hub, way * 1_500.0, way * -1_500.0, None));
    }
    for off in [0.0, 30.0] {
        runs.push(("drudge", FrameId::System, DVec3::new(1.0e8, 2.0e7, 5.0e7), DVec3::new(1.0e8 + 3_000.0, 2.0e7, 5.0e7), Some(DVec3::new(1.0e8 + 1_500.0, 2.0e7 + off, 5.0e7))));
    }
    let bad: Vec<_> = std::thread::scope(|all| {
        let runs: Vec<_> = runs.into_iter().map(|(m, f, a, b, o)| all.spawn(move || {
            let (took, least) = trip(m, f, a, b, o);
            (took.is_none() || least < 3.0).then(|| format!("{m} from {a:.0}: {took:?} s, {least:.1} m clear"))
        })).collect();
        runs.into_iter().filter_map(|r| r.join().unwrap()).collect()
    });
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

#[test]
fn a_freighter_goes_round_a_rock_in_the_belt() {
    let world = World::tamber();
    let belt = world.open_belt();
    let (heart, pocket) = belt.station();
    let rock = belt.rocks_near(heart + DVec3::X * (pocket + 9_000.0), 9_000.0, 40.0).into_iter().filter(|r| r.radius < 200.0).min_by(|a, b| a.centre.distance(heart).total_cmp(&b.centre.distance(heart))).unwrap();
    let frame = FrameId::System;
    let (from, to) = (rock.centre - DVec3::Z * 1_200.0, rock.centre + DVec3::Z * 1_200.0);
    let mut c = Combat::new(flights(), RaiderData::builtin(), 3);
    let mut next = 0;
    let mut id = || { next += 1; EntityId(next) };
    let at = |pos| Pose { frame, pos, rot: DQuat::IDENTITY };
    c.convoy(&world, 7, "drudge", "Patient Margin", &at(from), &at(to), 80.0, true, &mut id).unwrap();
    let mut least = f64::INFINITY;
    for t in 1..30 * 200 {
        c.step(&world, &AllDoors::default(), Tick(t), &[], &[], &mut id);
        let (_, pose, _) = c.convoy_pose(7).expect("she is whole");
        let (here, _) = world.change_frame(&pose, &Velocity::default(), frame, Tick(t)).unwrap();
        let own = rock.pose(t as f64 * tl_core::TICK_DT);
        for (p, r) in balls(ship_spec("drudge").unwrap()) {
            least = least.min(rock.distance(own.rot.inverse() * (here.pos + here.rot * p - own.pos)).0 - r);
        }
        if c.take_happened().iter().any(|h| matches!(h, Happened::Arrived { .. })) {
            assert!(least > 3.0, "{least:.1} m from a rock of {:.0} m", rock.radius);
            return;
        }
    }
    panic!("never got there, {least:.1} m clear");
}
