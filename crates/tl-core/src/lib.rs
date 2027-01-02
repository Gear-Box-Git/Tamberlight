//! Shared types every other crate and the client agree on. No game logic lives here.
//!
//! Units: metres, seconds, kilograms, kelvin, radians. Money is whole credits.
//! Axes: right-handed, +Y up, -Z forward (same as Godot).

pub mod animal;
pub mod clothes;
pub mod fight;
pub mod calls;
pub mod deal;
pub mod event;
pub mod frame;
pub mod id;
pub mod look;
pub mod make;
pub mod msg;
pub mod person;
pub mod shell;
pub mod rover;
pub mod ship;
pub mod test;
pub mod social;
pub mod story;

pub use frame::{FrameId, Pose, Velocity};
pub use id::{AccountId, EntityId, ItemId, TxId};

/// Simulation steps per second, on the server and in client prediction.
pub const TICK_HZ: u32 = 30;
/// Snapshots per second for things close to the player.
pub const SNAPSHOT_HZ: u32 = 15;
pub const TICK_DT: f64 = 1.0 / TICK_HZ as f64;

/// Server tick counter. At 30 Hz a u64 never wraps.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord, Hash, serde::Serialize, serde::Deserialize)]
pub struct Tick(pub u64);
