use glam::DVec3;
use serde::{Deserialize, Serialize};

/// The world around a ship at one moment. Every vector is in the same frame as the ship's pose.
///
/// Track C fills in everything except `ground`, which whoever calls `step` adds when the ship is
/// within a few kilometres of something solid. Build it with `..Env::default()` so that new fields
/// do not break you.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Env {
    /// m/s². In a rotating frame this already includes the centrifugal part.
    pub gravity: DVec3,
    /// kg/m³. Exactly 0 above the top of the air.
    pub air_density: f64,
    /// Pa.
    pub pressure: f64,
    /// K, of the air.
    pub temperature: f64,
    /// Velocity of the air in this frame, gusts included.
    pub wind: DVec3,
    /// Angular velocity of the frame itself, rad/s. Zero in `FrameId::System`.
    pub frame_spin: DVec3,
    /// Velocity of the nearest body or station in this frame. "Standing still" means this.
    /// Zero in `FrameId::Body`.
    pub rest: DVec3,
    /// The surface under the ship. `None` when nothing solid is near.
    pub ground: Option<Ground>,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Ground {
    /// Height of the ship's origin above the surface, metres, straight up from it.
    pub height: f64,
    /// Points out of the surface, length 1.
    pub normal: DVec3,
}

impl Env {
    /// Straight up here. Falls back to the ground, then +Y, when there is no gravity.
    pub fn up(&self) -> DVec3 {
        (-self.gravity)
            .try_normalize()
            .or(self.ground.map(|g| g.normal))
            .unwrap_or(DVec3::Y)
    }

    pub fn sound_speed(&self) -> f64 {
        (1.3 * 208.0 * self.temperature.max(150.0)).sqrt()
    }
}
