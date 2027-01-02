//! Turns a wish ("go there, this fast") into movement the clips can show honestly:
//! limited turn, limited acceleration, and speeds that fit a gait.

use crate::{Act, Animal, Habitat, Spec};
use glam::{DQuat, DVec3};

/// How quickly the ground stops a body that falls on the run, m/s².
const SKID: f64 = 9.0;

#[derive(Clone, Copy, Debug, Default)]
pub struct Wish {
    /// Direction and speed. Zero to stop.
    pub vel: DVec3,
    /// Look this way when standing still.
    pub face: Option<DVec3>,
    pub low: bool,
}

pub fn flat(v: DVec3, up: DVec3) -> DVec3 {
    v - up * v.dot(up)
}

/// Angle from `a` to `b` around `up`, + to the left.
pub fn angle(a: DVec3, b: DVec3, up: DVec3) -> f64 {
    a.cross(b).dot(up).atan2(a.dot(b))
}

fn toward(from: f64, to: f64, by: f64) -> f64 {
    from + (to - from).clamp(-by, by)
}

/// Walks, runs or sidles over ground.
pub fn on_ground(a: &mut Animal, spec: &Spec, hab: &dyn Habitat, wish: Wish, dt: f64) {
    let up = hab.up(a.pos);
    a.heading = flat(a.heading, up).try_normalize().unwrap_or_else(|| up.any_orthonormal_vector());
    let movable = a.act == Act::Stand || a.act.is_moving();
    let v = if movable { flat(wish.vel, up) } else { DVec3::ZERO };
    let sideways = matches!(spec.mind, crate::Mind::Lurker { .. });
    let mut want = if v.length() > 1e-6 { spec.fit_speed(v.length()) } else { 0.0 };
    let aim = if want > 0.0 { Some(v) } else { wish.face.map(|f| flat(f, up)).filter(|_| movable) };
    let mut turn = 0.0;
    if let Some(d) = aim.and_then(|d| d.try_normalize()) {
        let mut err = angle(a.heading, d, up);
        let mut side = 1.0;
        if sideways && want > 0.0 {
            // crabs run side-on: put the travel direction at right or left, whichever is nearer
            side = if angle(a.heading, d, up) <= 0.0 { 1.0 } else { -1.0 };
            err = angle(a.heading.cross(up) * side, d, up);
        }
        let cruising = a.speed.abs() > spec.gaits[0].min * 0.5 || a.slip.abs() > spec.gaits[0].min * 0.5;
        if err.abs() > 0.9 && !cruising {
            want = 0.0; // turn on the spot first
        } else if err.abs() > 0.6 {
            want = want.min(spec.gaits[0].max);
        }
        let limit = if want == 0.0 && !cruising { spec.pivot } else { spec.gait_at(a.speed.abs().max(a.slip.abs())).turn };
        if err.abs() > 0.03 {
            turn = (err * 2.5).clamp(-limit, limit);
        }
        if sideways {
            a.slip = toward(a.slip, side * want, spec.accel * dt);
        }
    } else if sideways {
        a.slip = toward(a.slip, 0.0, spec.accel * dt);
    }
    if !sideways {
        a.speed = toward(a.speed, want, spec.accel * dt);
    }
    if !movable {
        a.speed = 0.0;
        a.slip = 0.0;
        turn = 0.0;
    }
    a.turn = toward(a.turn, turn, 6.0 * dt * spec.pivot.max(0.3));
    a.heading = DQuat::from_axis_angle(up, a.turn * dt) * a.heading;
    let step = a.heading * a.speed * dt + a.heading.cross(up) * a.slip * dt;
    let mut next = a.pos + step;
    if step != DVec3::ZERO {
        if let Some(g) = hab.ground(next) {
            next = g.point;
        }
        if hab.allowed(a.kind, next) {
            a.pos = next;
        } else {
            a.speed = 0.0;
            a.slip = 0.0;
            a.blocked = true;
        }
    }
    if movable && a.act != Act::Snap {
        let still = a.speed.abs() < 0.02 && a.slip.abs() < 0.02 && a.turn.abs() < 0.04;
        a.set(if still {
            Act::Stand
        } else if wish.low && a.speed <= spec.gaits[0].max && a.speed > 0.0 {
            Act::Stalk
        } else {
            Act::Go
        });
    }
}

/// Swims or floats: same limits, plus climbing and diving.
pub fn in_flow(a: &mut Animal, spec: &Spec, hab: &dyn Habitat, wish: Wish, carried: bool, dt: f64) {
    let up = hab.up(a.pos);
    a.heading = flat(a.heading, up).try_normalize().unwrap_or_else(|| up.any_orthonormal_vector());
    let movable = matches!(a.act, Act::Stand | Act::Go);
    let v = if movable { wish.vel } else { DVec3::ZERO };
    let level = flat(v, up);
    let mut want = if v.length() > 1e-6 { spec.fit_speed(v.length()) } else { 0.0 };
    let aim = if level.length() > 0.05 * v.length().max(1e-6) { Some(level) } else { wish.face.map(|f| flat(f, up)) };
    let mut turn = 0.0;
    if let Some(d) = aim.and_then(|d| d.try_normalize()) {
        let err = angle(a.heading, d, up);
        if err.abs() > 0.8 {
            want = want.min(spec.gaits[0].min).max(spec.gaits[0].min); // swimmers must move to turn
        }
        let limit = spec.gait_at(a.speed).turn;
        if err.abs() > 0.02 && movable {
            turn = (err * 1.5).clamp(-limit, limit);
        }
    }
    a.speed = toward(a.speed, want, spec.accel * dt);
    a.turn = toward(a.turn, turn, 3.0 * dt * spec.pivot.max(0.1));
    a.heading = DQuat::from_axis_angle(up, a.turn * dt) * a.heading;
    let steep = if v.length() > 1e-6 { (v.dot(up) / v.length()).clamp(-0.6, 0.6) } else { 0.0 };
    a.climb = toward(a.climb, steep * a.speed.max(spec.gaits[0].min * 0.5) * f64::from(v.length() > 1e-6), spec.accel * dt);
    let mut step = a.heading * (a.speed * a.speed - a.climb * a.climb).max(0.0).sqrt() * dt + up * a.climb * dt;
    if carried {
        step += hab.flow(a.pos) * dt;
    }
    // Past what is in the way, if it can: over or under it, or along it to one side.
    let rise = up * step.dot(up);
    let past = [0.7, -0.7, 1.4, -1.4].map(|t: f64| (DQuat::from_axis_angle(up, t) * (step - rise) + rise) * t.cos());
    let around = [step, step - rise + up * step.length() * 0.6, step - rise - up * step.length() * 0.6].into_iter().chain(past);
    match around.map(|s| a.pos + s).find(|to| hab.allowed(a.kind, *to)) {
        Some(to) => a.pos = to,
        None => {
            a.speed = spec.gaits[0].min.min(a.speed);
            a.climb = 0.0;
            a.blocked = true;
        }
    }
    if movable {
        a.set(if a.speed > 0.05 { Act::Go } else { Act::Stand });
    }
}

/// Killed on the move, a body goes on the way it went until the ground or the air has stopped it.
pub fn carry_on(a: &mut Animal, hab: &dyn Habitat, dt: f64) {
    let step = a.velocity(hab.up(a.pos)) * dt;
    if step == DVec3::ZERO {
        return;
    }
    let solid = crate::wildlife::on_solid(a.kind);
    let next = solid.then(|| hab.ground(a.pos + step)).flatten().map_or(a.pos + step, |g| g.point);
    let pace = a.speed.abs().max(a.slip.abs()).max(a.climb.abs());
    // Skidding takes off so much each second, and floating a share of what is left.
    let less = if solid { SKID * dt } else { (pace * 1.2 + 0.05) * dt };
    let left = if hab.allowed(a.kind, next) { (1.0 - less / pace).max(0.0) } else { 0.0 };
    if left > 0.0 {
        a.pos = next;
    }
    a.speed *= left;
    a.slip *= left;
    a.climb *= left;
}
