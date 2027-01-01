use crate::clear::Around;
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
    /// Something solid is close enough to hit when turning on the spot, so the computer must not turn
    /// the ship by itself, nor light a burn.
    #[serde(default)]
    pub crowded: bool,
    /// What a ship that flies itself has to keep clear of.
    #[serde(default)]
    pub around: Around,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Ground {
    /// Height of the ship's origin above the surface, metres, straight up from it.
    pub height: f64,
    /// Points out of the surface, length 1.
    pub normal: DVec3,
}

impl Env {
    /// Straight up here. With next to no gravity it is square to the ground, if there is any.
    pub fn up(&self) -> DVec3 {
        let ground = self.ground.map(|g| g.normal);
        let gravity = (-self.gravity).try_normalize();
        if self.has_weight() { gravity } else { ground.or(gravity) }.unwrap_or(DVec3::Y)
    }

    /// Enough gravity to say which way is down.
    pub fn has_weight(&self) -> bool {
        self.gravity.length() > 0.5
    }

    pub fn sound_speed(&self) -> f64 {
        (1.3 * 208.0 * self.temperature.max(150.0)).sqrt()
    }
}
