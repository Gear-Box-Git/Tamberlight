//! The Tamber system: where everything is, what the air and ground are like, and the wind.
//!
//! Everything here is a pure function of position and tick, so the server, the client and the
//! bots all get the same world without sending it over the network.

pub mod belt;
pub mod boulder;
pub mod cave;
mod cave_mesh;
pub mod coarser;
pub mod data;
#[cfg(feature = "godot")]
mod gd;
#[cfg(feature = "godot")]
mod gd_belt;
#[cfg(feature = "godot")]
mod gd_cave;
pub mod ground;
pub mod noise;
pub mod rock;
mod system;
pub mod terrain;
mod weather;
mod works;

pub use cave_mesh::Chunk;
pub use system::{body, outposts_open, set_outposts, World};
pub use data::StormKind;
pub use weather::{NearStorm, Strike, Weather};

use glam::DVec3;
use tl_core::{Pose, Tick};
pub use tl_flight::Env;

/// What flight, walking and the server may ask of the world.
pub trait Environment: Send + Sync {
    /// Gravity, air and wind at a pose. Vectors come back in the pose's own frame.
    /// `FrameId::Interior` poses must be moved out of the ship first; they give an empty `Env`.
    /// `Env::ground` is always `None`: whoever steps the ship adds it.
    fn sample(&self, pose: &Pose, tick: Tick) -> Env;
    /// Ground height above the body's datum radius, for a unit direction in the body's frame.
    /// Zero for bodies without ground.
    fn height(&self, body: u16, dir: DVec3) -> f64;
    /// Where a body or station is in the system frame. Unknown ids give the system origin.
    fn body_pose(&self, body: u16, tick: Tick) -> Pose;
}
