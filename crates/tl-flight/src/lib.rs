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

mod aero;
pub mod auto;
pub mod burn;
pub mod clear;
mod contact;
mod control;
pub mod damper;
pub mod dock;
pub mod env;
pub mod flame;
mod heat;
pub mod spec;
pub mod state;
mod step;
pub mod wick;

pub use burn::Burn;
pub use dock::Dock;
pub use env::{Env, Ground};
pub use spec::ShipSpec;
pub use state::{Condition, LandingTarget, Load, ShipState};
pub use step::{step, THIN_AIR};
