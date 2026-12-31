//! Legs and hull against the ground plane in `Env::ground`. Walls and other ships are the server's.

use crate::{Env, ShipSpec, ShipState};
use glam::DVec3;

/// Metres of belly clearance when standing. Folding legs rise by this much.
pub const LEG: f64 = 1.2;
/// Anything slower than this, m/s, is held by its grip and not sliding.
pub const CREEP: f64 = 0.2;

#[derive(Clone, Copy, Debug, Default)]
pub struct Contact {
    /// World-axes force and torque about the origin.
    pub force: DVec3,
    pub torque: DVec3,
    pub feet_down: u8,
    /// Fastest downward speed among points that are touching.
    pub sink: f64,
    /// Sliding speed of the hull times how hard it is pressed, m/s times weights.
    pub grind: f64,
    /// Points of any kind that are touching.
    pub points: u8,
    /// Something other than an extended leg is touching.
    pub scraping: bool,
}

/// `height` is the origin's height above the surface now. `brakes` holds the wheels.
pub fn forces(state: &ShipState, env: &Env, spec: &ShipSpec, height: f64, brakes: bool) -> Contact {
    let mut out = Contact::default();
    let Some(ground) = env.ground else { return out };
    if height > spec.size.max_element() {
        return out;
    }
    let n = ground.normal;
    let mass = state.mass(spec);
    let legs = if state.faults.gear_lost { 0.0 } else { state.visible.gear as f64 };
    let load = mass * env.gravity.length().max(2.0) / spec.gear.feet.len() as f64;
    let spring = load / (0.2 * spec.gear.stroke);
    let damper = 1.2 * (spring * mass / spec.gear.feet.len() as f64).sqrt();
    let forward = state.pose.forward().reject_from_normalized(n).normalize_or_zero();

    let mut touch = |local: DVec3, leg: bool| {
        let arm = state.pose.rot * local;
        let depth = -(height + arm.dot(n));
        if depth <= 0.0 {
            return;
        }
        let vel = state.vel.linear - env.rest + state.vel.angular.cross(arm);
        let sink = -vel.dot(n);
        let bottomed = if leg { (depth - spec.gear.stroke).max(0.0) } else { depth };
        // Metal that has been crushed does not spring back.
        let crush = if sink > 0.0 { 6.0 } else { 0.5 };
        let press = (spring * (depth - bottomed + crush * bottomed) + damper * sink).max(0.0);
        let slide = vel.reject_from_normalized(n);
        // Grip builds up to this speed, which keeps slow contact from chattering.
        let grip = |v: DVec3, mu: f64| -v * (mu * press / v.length().max(CREEP));
        let drag = if leg && spec.gear.wheels {
            let roll = forward * slide.dot(forward);
            grip(slide - roll, 0.8) + grip(roll, if brakes { 0.45 } else { 0.015 })
        } else {
            grip(slide, 0.6)
        };
        let force = n * press + drag;
        out.force += force;
        out.torque += arm.cross(force);
        out.sink = out.sink.max(sink);
        out.points += 1;
        if leg {
            out.feet_down += 1;
        } else {
            out.scraping = true;
            // Slower than this the wind is only leaning on it.
            out.grind += (slide.length() - CREEP).max(0.0) * press / (mass * env.gravity.length().max(2.0));
        }
    };

    for &foot in &spec.gear.feet {
        touch(foot + DVec3::Y * LEG * (1.0 - legs), legs > 0.95);
    }
    let half = spec.size / 2.0;
    for p in [
        DVec3::new(0.0, 0.0, -half.x),
        DVec3::new(0.0, 0.0, half.x),
        DVec3::new(half.z, 0.0, half.x * 0.3),
        DVec3::new(-half.z, 0.0, half.x * 0.3),
        DVec3::new(0.0, half.y, half.x * 0.7),
        DVec3::new(0.0, half.y, -half.x * 0.5),
    ] {
        touch(p, false);
    }
    out
}
