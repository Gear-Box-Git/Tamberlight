//! How ships fly, in space and in air. Pure functions: no clock, no network, no global state.
//!
//! ```
//! use tl_flight::{step, Env, ShipSpec, ShipState};
//! # use glam::*; use tl_core::*;
//! let spec = ShipSpec::tern();
//! let pose = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
//! let mut ship = ShipState::new(pose, &spec);
//! let input = ship::PilotInput { throttle: 1.0, ..Default::default() };
//! step(&mut ship, &input, &Env::default(), &spec, TICK_DT);
//! assert!(ship.vel.linear.z < 0.0);
//! ```

pub mod burn;
pub mod env;
pub mod spec;
pub mod state;
mod step;

pub use burn::Burn;
pub use env::{Env, Ground};
pub use spec::ShipSpec;
pub use state::{LandingTarget, Load, ShipState};
pub use step::step;
