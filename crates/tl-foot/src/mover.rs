use crate::{Collision, FootState};
use tl_core::msg::FootInput;

/// Moves a person by one tick. Call at `TICK_HZ`.
pub fn step(state: &mut FootState, input: &FootInput, space: &dyn Collision, dt: f64) {
    let _ = (input, space);
    state.pos += state.vel * dt;
}
