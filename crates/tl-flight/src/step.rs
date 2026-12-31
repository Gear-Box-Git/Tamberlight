use crate::{Env, ShipSpec, ShipState};
use glam::{DQuat, DVec3};
use tl_core::ship::PilotInput;

/// Moves one ship on by `dt` seconds.
pub fn step(state: &mut ShipState, input: &PilotInput, env: &Env, spec: &ShipSpec, dt: f64) {
    // First version: engines, thrusters and gravity only. The full model replaces this body.
    let mass = state.mass(spec);
    let push = DVec3::new(0.0, 0.0, -spec.main.thrust * input.throttle.clamp(0.0, 1.0))
        + input.translate.clamp(DVec3::NEG_ONE, DVec3::ONE) * spec.thrusters.push;
    state.vel.linear += (state.pose.rot * push / mass + env.gravity) * dt;
    state.pose.pos += state.vel.linear * dt;
    let want = state.pose.rot * (input.rotate.clamp(DVec3::NEG_ONE, DVec3::ONE) * spec.limits.turn_rate);
    state.vel.angular += (want - state.vel.angular) * (dt * 3.0).min(1.0);
    state.pose.rot = (DQuat::from_scaled_axis(state.vel.angular * dt) * state.pose.rot).normalize();
    state.visible.throttle = input.throttle as f32;
    state.visible.mode = input.mode;
}
