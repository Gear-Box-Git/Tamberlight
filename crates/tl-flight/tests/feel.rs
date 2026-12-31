//! How quickly ships answer the pilot. Stephen flew the first Tern and called it sluggish.

mod common;
use common::*;
use glam::{DQuat, DVec3};
use tl_core::{ship::*, FrameId, Pose};
use tl_flight::*;

fn load(file: &str) -> ShipSpec {
    let path = format!("{}/../../data/ships/{file}.ron", env!("CARGO_MANIFEST_DIR"));
    ShipSpec::from_ron(&std::fs::read_to_string(path).unwrap()).unwrap()
}

/// As a player gets it: tanks full, half a hold of cargo, legs down after leaving the hangar.
fn ship(spec: &ShipSpec) -> ShipState {
    let mut s = ShipState::new(Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, spec);
    s.cargo.mass = spec.cargo_capacity * 0.5;
    s
}

/// Seconds until `done`, up to 60.
fn until(s: &mut ShipState, spec: &ShipSpec, input: PilotInput, done: impl Fn(&ShipState) -> bool) -> f64 {
    let mut t = 0.0;
    while !done(s) && t < 60.0 {
        step(s, &input, &space(s.pose.pos), spec, tl_core::TICK_DT);
        t += tl_core::TICK_DT;
    }
    t
}

struct Feel {
    /// Seconds to turn the nose about 65 degrees and stop there, by pitch.
    turn: f64,
    /// Seconds from pressing to nine tenths of full turn rate, for pitch, yaw and roll.
    bite: [f64; 3],
    /// Seconds to reach 100 m/s, and to stop from there with thrusters.
    go: f64,
    stop: f64,
    /// Seconds to lose a 30 m/s sideways slide once the pilot lets go.
    slide: f64,
}

fn feel(spec: &ShipSpec) -> Feel {
    let legs = PilotInput { gear_down: true, ..Default::default() };
    let bite = [DVec3::X, DVec3::Y, DVec3::Z].map(|axis| {
        let full = spec.limits.turn_rate.dot(axis);
        until(&mut ship(spec), spec, PilotInput { rotate: axis, ..legs }, |s| s.vel.angular.length() > full * 0.9)
    });
    let mut s = ship(spec);
    let turn = until(&mut s, spec, PilotInput { rotate: DVec3::X, ..legs }, |s| s.pose.forward().y > 0.9)
        + until(&mut s, spec, legs, |s| s.vel.angular.length() < 0.02);
    let mut s = ship(spec);
    let go = until(&mut s, spec, PilotInput { throttle: 1.0, ..legs }, |s| s.vel.linear.length() > 100.0);
    let stop = until(&mut s, spec, PilotInput { translate: DVec3::Z, ..legs }, |s| s.vel.linear.z > -1.0);
    let mut s = ship(spec);
    s.vel.linear = DVec3::X * 30.0;
    let slide = until(&mut s, spec, legs, |s| s.vel.linear.length() < 1.0);
    Feel { turn, bite, go, stop, slide }
}

// Before this was tuned the Tern took 4.3 s to turn, 6.9 s to reach 100 m/s and 20.6 s to stop, and
// with its legs down it never got past 60% of its turn rate, even far from anything.
#[test]
fn the_tern_answers_quickly_and_keeps_some_weight() {
    let f = feel(&ShipSpec::tern());
    println!("turn {:.1} bite {:.2?} go {:.1} stop {:.1} slide {:.1}", f.turn, f.bite, f.go, f.stop, f.slide);
    assert!(f.bite.iter().all(|b| (0.25..0.5).contains(b)), "{:?}", f.bite);
    assert!((1.5..2.6).contains(&f.turn), "{}", f.turn);
    assert!((3.5..5.2).contains(&f.go), "{}", f.go);
    assert!((6.0..9.5).contains(&f.stop), "{}", f.stop);
    assert!((2.5..4.5).contains(&f.slide), "{}", f.slide);
}

#[test]
fn the_fleet_keeps_its_order() {
    let turn = |file| feel(&load(file)).turn;
    let order = ["arc_44", "stoat_crew", "wren", "tern", "drudge", "meridian", "commons", "patience"].map(turn);
    assert!(order.is_sorted(), "{order:?}");
}

#[test]
fn legs_soften_turns_only_near_the_ground() {
    let spec = ShipSpec::tern();
    let input = PilotInput { rotate: DVec3::Y, lift_engines: true, gear_down: true, ..air() };
    let rate = |height: f64| {
        let mut s = above(&spec, height, 0.0, 0.0);
        run(&mut s, &spec, oru, 2.0, |_, _| input);
        s.vel.angular.length()
    };
    assert!(rate(30.0) < 0.65 * rate(300.0), "{} {}", rate(30.0), rate(300.0));
}
