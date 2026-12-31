//! Docking: flying a ship's door on to a station's, and holding it there until the pilot leaves.
//!
//! Put a [`Dock`] in `ShipState::docking`. With the autopilot on, the ship goes round to a point in
//! front of the port, turns, and comes in slowly on its thrusters. By hand or not, once the two doors
//! are close and slow enough the ship is held: nothing moves it until the pilot pushes off.

use crate::{control::turn_between, state::level, Env, ShipSpec, ShipState};
use glam::{DQuat, DVec3};
use serde::{Deserialize, Serialize};
use tl_core::{
    ship::{FlightMode, PilotInput},
    Pose, Velocity,
};

/// How far in front of the port the ship lines up, metres, or further if the station is in the way.
pub const LINE_UP: f64 = 60.0;
/// The ship is held once its door is this near the port, metres, this square to it, radians, and
/// this slow, m/s.
pub const NEAR: f64 = 0.3;
pub const SQUARE: f64 = 0.0524;
pub const SLOW: f64 = 0.5;
/// Pushing any lever further than this lets go.
const PUSH: f64 = 0.02;
/// A held ship is drawn the last bit in at this speed, m/s.
const DRAW_IN: f64 = 0.2;
/// The same for turning, rad/s.
const DRAW_ROUND: f64 = 0.03;
/// Speed along the port's axis: far out and at the end, m/s.
const APPROACH: (f64, f64) = (0.95, 0.25);
/// Never faster than this on the thrusters, m/s.
const FASTEST: f64 = 150.0;
/// Closer in than this, the ship no longer turns much: her nose or tail could hit something.
const NO_TURNING: f64 = 25.0;

/// A station's port and the ship's door for it.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Dock {
    /// Middle of the port's sill, in the same frame as the ship's pose.
    pub port: DVec3,
    /// Straight out of the port.
    pub out: DVec3,
    pub up: DVec3,
    /// Middle of the door's sill on the hull, in ship axes.
    pub door: DVec3,
    /// Straight out of the door, level, in ship axes.
    pub faces: DVec3,
    /// A ball round the station with room for the ship. She stays out of it except in front of the port.
    pub middle: DVec3,
    pub room: f64,
    /// The levers have been let go since the ship was held, so the next push means leaving.
    #[serde(default)]
    pub let_go: bool,
}

impl Dock {
    /// The attitude of a docked ship.
    pub fn attitude(&self) -> DQuat {
        (level(-self.out, self.up) * level(self.faces, DVec3::Y).inverse()).normalize()
    }

    /// Where the middle of a docked ship is.
    pub fn berth(&self) -> DVec3 {
        self.port - self.attitude() * self.door
    }

    /// Where the ship lines up.
    pub fn gate(&self) -> DVec3 {
        // Far enough out along the axis to be outside the ball.
        let from = self.berth() - self.middle;
        let along = from.dot(self.out);
        let aside = from.length_squared() - along * along;
        let edge = (self.room * self.room - aside).max(0.0).sqrt() - along;
        self.berth() + self.out * LINE_UP.max(edge + 10.0)
    }

    /// How far the ship's door is from the port, and how far she has to turn, radians.
    pub fn off(&self, ship: &Pose) -> (f64, f64) {
        ((ship.pos + ship.rot * self.door).distance(self.port), turn_between(ship.rot, self.attitude()).length())
    }
}

/// Holds a docked ship still, and catches one that has just arrived. Gives the levers that keep the
/// rest of her as she is, or `None` if she is flying.
pub fn hold(state: &mut ShipState, input: &PilotInput, env: &Env, dt: f64) -> Option<PilotInput> {
    let Some(d) = &mut state.docking else {
        state.held = false;
        return None;
    };
    let resting = input.throttle <= PUSH && input.translate.abs().max_element() <= PUSH;
    if !state.held {
        let (far, turned) = d.off(&state.pose);
        let slow = (state.vel.linear - env.rest).length() < SLOW && state.vel.angular.length() < SLOW;
        if far > NEAR || turned > SQUARE || !slow {
            return None;
        }
        state.held = true;
        d.let_go = false;
    }
    if resting {
        d.let_go = true;
    } else if d.let_go {
        (state.held, state.docking) = (false, None);
        return None;
    }

    let turn = turn_between(state.pose.rot, d.attitude());
    let part = (DRAW_ROUND * dt / turn.length().max(1e-12)).min(1.0);
    state.pose.rot = if part < 1.0 { (state.pose.rot * DQuat::from_scaled_axis(turn * part)).normalize() } else { d.attitude() };
    let to = d.berth() - state.pose.pos;
    state.pose.pos = if to.length() > DRAW_IN * dt { state.pose.pos + to.normalize() * DRAW_IN * dt } else { d.berth() };
    state.vel = Velocity { linear: env.rest, angular: DVec3::ZERO };
    state.landing = None;
    state.burn = None;
    state.cruise = None;
    state.on_wings = false;
    (state.visible.throttle, state.visible.lift) = (0.0, 0.0);
    state.telemetry = Default::default();
    Some(PilotInput {
        mode: state.visible.mode,
        gear_down: state.visible.gear > 0.5,
        panels_open: state.visible.panels > 0.5,
        ..PilotInput::default()
    })
}

/// Flies to `state.docking`. `None` without one, or without engines.
pub fn fly(state: &ShipState, env: &Env, spec: &ShipSpec, input: &PilotInput) -> Option<PilotInput> {
    let d = state.docking.filter(|_| !state.faults.engines_dead && state.fuel > 0.0)?;
    let (pos, vel) = (state.pose.pos, state.vel.linear - env.rest);
    let mass = state.mass(spec);
    // Half of what the weakest thrusters can do, so that there is some left for mistakes.
    let brake = spec.thrusters.push.min_element() * state.condition.thrusters.max(0.1) / mass * 0.35;
    let ease = |far: f64| (2.0 * brake * far).sqrt().min(far * 0.35);

    let off = pos - d.berth();
    let along = off.dot(d.out);
    let aside = off - d.out * along;
    let (_, turned) = d.off(&state.pose);
    let gate = d.gate();
    let in_line = along > -1.0 && aside.length() < 0.5 + along.max(0.0) * 0.06 && along < (gate - d.berth()).dot(d.out) + 5.0;
    // In front of the port nothing is in the way, whatever the ball says.
    let in_front = along > 0.0 && aside.length() < along;

    let mut face = d.attitude();
    let mut want;
    if in_line {
        want = -aside.normalize_or_zero() * ease(aside.length()).min(1.0);
        // Turn first. Close in, stop until she is square.
        if turned < SQUARE * 0.5 || turned < 0.3 && along > NO_TURNING {
            want -= d.out * (along * 0.12).clamp(APPROACH.1, APPROACH.0);
        }
    } else {
        let to_gate = gate - pos;
        let from = pos - d.middle;
        let way = if in_front {
            to_gate
        } else if from.length() < d.room * 0.98 {
            // Too close to the station: straight away from it first.
            from.normalize_or(d.out) * (d.room * 1.02 - from.length())
        } else {
            around(&d, pos, gate)
        };
        let gap = (from.length() - d.room).max(0.0);
        let fastest = if in_front { 10.0 } else { (6.0 + ease(gap)).min(FASTEST) };
        let far = if to_gate.length() < way.length() * 1.01 { to_gate.length() } else { way.length().max(20.0) };
        want = way.normalize_or_zero() * ease(far).min(fastest);
        if from.length() < d.room && !(in_front && along > NO_TURNING) {
            face = state.pose.rot; // swinging round here could hit something
        } else if to_gate.length() > 400.0 {
            face = level(way, state.pose.up());
        }
    }

    let inv = state.pose.rot.inverse();
    let push = inv * ((want - vel) * 1.2 - env.gravity) * mass / (spec.thrusters.push * state.condition.thrusters.max(0.1));
    let turn = turn_between(state.pose.rot, face) * 0.7;
    let turn = turn.clamp_length_max(0.35);
    let mut out = PilotInput { translate: push.clamp(DVec3::NEG_ONE, DVec3::ONE), rotate: (turn / spec.limits.turn_rate).clamp(DVec3::NEG_ONE, DVec3::ONE), ..*input };
    out.throttle = 0.0;
    out.boost = false;
    out.mode = FlightMode::Work;
    out.lift_engines = false;
    out.assists.hold_velocity = false;
    out.assists.landing = false;
    out.assists.cruise = false;
    Some(out)
}

/// The way from outside the ball to the gate, past the ball if it is between them.
fn around(d: &Dock, pos: DVec3, gate: DVec3) -> DVec3 {
    let (to, from) = (gate - pos, pos - d.middle);
    let part = (-from.dot(to) / to.length_squared().max(1e-9)).clamp(0.0, 1.0);
    let nearest = from + to * part;
    if nearest.length() >= d.room {
        return to;
    }
    // Round the side it already leans to, or over the top.
    let side = nearest.reject_from(to).try_normalize().unwrap_or_else(|| (d.up + to.any_orthonormal_vector() * 1e-3).reject_from(to).normalize());
    let mut way = side * d.room * 1.25 - from;
    let up = from.normalize_or(d.up);
    let down = way.dot(up);
    if from.length() < d.room * 1.12 && down < 0.0 {
        // Along the ball, not into it.
        way -= up * down;
        way = way.try_normalize().unwrap_or(side) * 40.0 + up * 2.0;
    }
    way
}
