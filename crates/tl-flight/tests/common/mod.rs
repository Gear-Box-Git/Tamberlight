//! A stand-in for the real world, so the flight model can be tested alone. Same figures as Oru.
#![allow(dead_code)]

use glam::{DQuat, DVec3};
use tl_core::{ship::*, FrameId, Pose, TICK_DT};
use tl_flight::{state::level, *};

pub const RADIUS: f64 = 200_000.0;

pub fn oru(pos: DVec3) -> Env {
    let r = pos.length();
    let up = pos / r;
    let h = r - RADIUS;
    let fade = ((90_000.0 - h) / 20_000.0).clamp(0.0, 1.0);
    let density = 1.6 * (-h / 8000.0).exp() * fade;
    let temperature = (290.0 - 0.004 * h).max(200.0);
    Env {
        gravity: -up * 6.0 * (RADIUS / r).powi(2),
        air_density: density,
        pressure: density * 208.0 * temperature,
        temperature,
        ground: (h < 5000.0).then_some(Ground { height: h, normal: up }),
        ..Env::default()
    }
}

pub fn space(_: DVec3) -> Env {
    Env::default()
}

pub fn heavy() -> Load {
    Load { mass: 20_000.0, at: DVec3::ZERO }
}

/// A Tern at a height over the +Y pole, nose along -Z, moving forwards and upwards.
pub fn above(spec: &ShipSpec, height: f64, forward: f64, climb: f64) -> ShipState {
    let pose = Pose { frame: FrameId::Body(1), pos: DVec3::Y * (RADIUS + height), rot: DQuat::IDENTITY };
    let mut s = ShipState::new(pose, spec);
    s.vel.linear = DVec3::new(0.0, climb, -forward);
    s.visible.gear = 0.0;
    s.visible.mode = FlightMode::Air;
    s
}

pub fn air() -> PilotInput {
    PilotInput { mode: FlightMode::Air, ..Default::default() }
}

pub fn no_help() -> Assists {
    Assists { hold_velocity: false, limit_g: false, prevent_stall: false, landing: false, ..Assists::default() }
}

/// A pad on the ground, `range` metres ahead (towards -Z) round the curve.
pub fn pad_ahead(range: f64) -> LandingTarget {
    let turn = range / RADIUS;
    let up = DVec3::new(0.0, turn.cos(), -turn.sin());
    let heading = level(DVec3::NEG_Z, up) * DVec3::NEG_Z;
    LandingTarget { pos: up * RADIUS, up, heading }
}

pub fn height(s: &ShipState) -> f64 {
    s.pose.pos.length() - RADIUS
}

pub fn climb(s: &ShipState) -> f64 {
    s.vel.linear.dot(s.pose.pos.normalize())
}

pub fn run(s: &mut ShipState, spec: &ShipSpec, world: fn(DVec3) -> Env, seconds: f64, mut pilot: impl FnMut(&ShipState, f64) -> PilotInput) {
    let ticks = (seconds / TICK_DT).round() as u32;
    for i in 0..ticks {
        let input = pilot(s, i as f64 * TICK_DT);
        let env = world(s.pose.pos);
        step(s, &input, &env, spec, TICK_DT);
        assert!(s.pose.pos.is_finite() && s.pose.rot.is_normalized() && s.vel.linear.is_finite(), "broke at tick {i}: {s:?}");
    }
}

/// Flies until settled on the ground or `seconds` pass. Returns seconds taken.
pub fn until_down(s: &mut ShipState, spec: &ShipSpec, world: fn(DVec3) -> Env, seconds: f64, input: PilotInput) -> f64 {
    let mut t = 0.0;
    while t < seconds {
        run(s, spec, world, 1.0, |_, _| input);
        t += 1.0;
        if std::env::var("TRACE").is_ok() && (t % 10.0 < 0.5 || height(s) < 400.0) {
            let env = world(s.pose.pos);
            let d = auto::descent(s, &env, spec);
            eprintln!(
                "{t:5} h {:8.1} v {:7.1} climb {:7.1} range {:9.1} T {:6.0} hull {:.2} fuel {:6.0} aoa {:5.2} g {:5.2} lift {:.2} thr {:.2} gear {:.1} upright {:.2}",
                height(s), s.vel.linear.length(), climb(s), d.map_or(0.0, |d| d.range), s.visible.skin_temp, s.hull, s.fuel,
                s.telemetry.attack, s.telemetry.felt_g.y, s.visible.lift, s.visible.throttle, s.visible.gear, s.pose.up().dot(s.pose.pos.normalize())
            );
        }
        if height(s) < 6.0 && s.vel.linear.length() < 0.1 {
            break;
        }
    }
    t
}
