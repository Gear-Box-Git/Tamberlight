//! Riding Vantry's tram.

use glam::{DQuat, DVec3};
use tl_core::{FrameId, Tick};
use tl_core::person::Stance;
use tl_foot::{FootInput, FootState};
use tl_sim::{step_person, tram::line, AllDoors, Around};
use tl_world::{body::VANTRY, World};

/// Rides one car round from the tick it opens, doing as `what` says on every tick its doors are shut.
/// Gives how many legs were ridden.
fn ride(car: usize, from: u64, what: impl Fn(u64) -> FootInput) -> u32 {
    let (world, doors) = (World::tamber(), AllDoors::default());
    let first = (from..).find(|t| line().open(car, Tick(*t))).unwrap();
    let at = line().car(car, Tick(first));
    let mut s = FootState::new(FrameId::Body(VANTRY), at.floor(0.3, -0.3), DVec3::Y, 0.0);
    let (mut legs, mut was) = (0, true);
    for t in first + 1..first + 1 + (line().lap_seconds * 30.0) as u64 {
        let tick = Tick(t);
        let open = line().open(car, tick);
        let input = if open { FootInput { yaw: s.last_input_yaw, ..Default::default() } } else { what(t) };
        step_person(&mut s, &input, &Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick });
        let c = line().car(car, tick);
        assert!(c.holds(s.pos), "car {car}, tick {t}: out of it at {:.2}, {:?}", c.rot.inverse() * (s.pos - c.floor(0.0, 0.0)), s.stance);
        assert_ne!(s.stance, Stance::Float);
        legs += u32::from(was && !open);
        was = open;
    }
    legs
}

#[test]
fn whoever_stands_runs_and_jumps_in_a_car_stays_in_it_all_the_way_round() {
    std::thread::scope(|all| {
        for car in 0..3 {
            all.spawn(move || {
                let legs = ride(car, 1_000, |t| {
                    let turn = (t / 25 * 7 + car as u64) as f64;
                    FootInput { move_dir: if car == 0 { DVec3::ZERO } else { DVec3::NEG_Z }, yaw: turn, run: t % 90 < 60, jump: car == 2 && t % 40 < 3, ..Default::default() }
                });
                assert!(legs >= 6, "{legs}");
            });
        }
    });
}

#[test]
fn cars_keep_to_the_cable_and_never_jump() {
    for car in 0..line().cars.len() {
        for t in 0..(line().lap_seconds * 30.0) as u64 {
            let (a, b) = (line().car(car, Tick(t)), line().car(car, Tick(t + 1)));
            assert!(a.pos.distance(b.pos) < 0.45, "car {car} goes {:.2} m in tick {t}", a.pos.distance(b.pos));
            assert!(a.rot.angle_between(b.rot) < 0.035, "car {car} turns too fast in tick {t}");
            assert!(!line().open(car, Tick(t)) || a == b || a.pos.distance(b.pos) < 1e-4, "car {car} sets off with its doors open at {t}");
        }
    }
}

/// A car hangs along its cable. At the bends beside two stops it once went 26 degrees off its length. Either end may lead.
#[test]
fn cars_go_along_their_length() {
    let mut worst = (0.0, 0.0);
    for step in 0..(line().lap_seconds * 5.0) as u64 {
        let t = step as f64 * 0.2;
        let (a, b) = (line().at(t), line().at(t + 0.1));
        let way = a.rot.inverse() * (b.pos - a.pos).with_y(0.0);
        if way.length() > 0.02 {
            let off = way.z.abs().atan2(way.x.abs()).to_degrees();
            worst = if off > worst.0 { (off, t) } else { worst };
        }
    }
    assert!(worst.0 < 3.0, "{:.1} degrees at {:.1} s", worst.0, worst.1);
}

#[test]
fn the_rules_the_models_and_the_drawing_agree_on_where_a_car_is() {
    assert!(line().samples.len() > 90);
    for s in &line().samples {
        let at = line().at(s[0]);
        assert!(at.pos.distance(DVec3::new(s[1], s[2], s[3])) < 0.01, "{s:?}: {at:?}");
        assert!((at.rot * DVec3::X).distance(DVec3::new(s[4].to_radians().cos(), 0.0, -s[4].to_radians().sin())) < 0.001, "{s:?}: {at:?}");
    }
}

/// Bots that wait at a gate, leaning on it, walk into the car that comes, ride one stop and walk out.
#[test]
fn whoever_waits_at_a_platform_gets_in_and_out_again_and_never_falls() {
    let world = World::tamber();
    let doors = AllDoors::default();
    let each = |bot: u64| {
        let leg = (bot % 6) as usize;
        let (from, to) = (line().order[leg], line().order[(leg + 1) % 6]);
        let side = if to > from { 1.0 } else { -1.0 };
        let on = |stop: usize, x: f64, z: f64| {
            let s = &line().stops[stop];
            DVec3::from(s.at) + DQuat::from_rotation_y(s.yaw.to_radians()) * DVec3::new(x, 0.0, z)
        };
        let mut s = FootState::new(FrameId::Body(VANTRY), on(from, (bot % 5) as f64 * 0.2 - 0.4, 1.0 * side), DVec3::Y, 0.0);
        let (mut aboard, mut left) = (None, false);
        for t in 0..30 * 400 {
            let tick = Tick(bot * 977 + t);
            let here = (0..line().cars.len()).find(|n| line().car(*n, tick).holds(s.pos));
            let goal = match (aboard, here) {
                // Through the gate, whether it is open or not.
                (None, None) => on(from, 0.0, 4.0 * side),
                (None, Some(n)) => {
                    aboard = Some(n);
                    continue;
                }
                (Some(n), Some(_)) => {
                    let near = line().car(n, tick).floor(0.0, -0.5).distance(on(to, 0.0, 3.0 * side)) < 3.0;
                    if near { on(to, 0.0, 0.0) } else { line().car(n, tick).floor(0.0, 0.2) }
                }
                (Some(_), None) => {
                    left = true;
                    on(to, 0.0, 1.0 * side)
                }
            };
            let way = s.basis.inverse() * (goal - s.pos);
            let far = way.with_y(0.0).length();
            let yaw = s.last_input_yaw + (-way.x).atan2(-way.z) - s.look_yaw;
            let input = FootInput { move_dir: if far > 0.15 { DVec3::NEG_Z } else { DVec3::ZERO }, yaw, run: bot.is_multiple_of(3), ..Default::default() };
            step_person(&mut s, &input, &Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick });
            let deck = if here.is_some() { s.pos.y } else if aboard.is_some() { on(to, 0.0, 0.0).y } else { on(from, 0.0, 0.0).y };
            assert!((s.pos.y - deck).abs() < 0.4, "bot {bot} fell at tick {t}: {:.2} m off the deck, aboard {aboard:?}", s.pos.y - deck);
            if left && far < 0.3 {
                return;
            }
        }
        panic!("bot {bot} is still at {:?}, aboard {aboard:?}", s.pos);
    };
    let bots = std::env::var("TRAM_BOTS").map_or(500, |n| n.parse().unwrap());
    std::thread::scope(|all| (0..4).for_each(|k| drop(all.spawn(move || (k..bots).step_by(4).for_each(each)))));
}
