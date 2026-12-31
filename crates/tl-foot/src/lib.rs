//! People: how they move (`step`) and how they look while moving (`anim`).
//!
//! `step` runs on the server and in client prediction. It has no clock, no network and no
//! global state. `anim` runs only where a person is drawn.

pub mod anim;
pub mod collision;
mod mover;
pub mod state;
pub mod testworld;

#[cfg(feature = "godot")]
mod godot_rig;

pub use collision::{Capsule, Collision, Fluid, Grip, Hit, Ladder, Surroundings, Tow};
#[cfg(feature = "godot")]
pub use godot_rig::PersonRig;
pub use mover::{get_up_at, grab_ladder, leave_seat, load_scale, pick_up, put_down, sit, step};
pub use state::{Climb, Exit, FootState};
pub use tl_core::msg::FootInput;
