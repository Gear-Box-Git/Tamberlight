//! What is saved about ships besides who owns them. Written by hand rather than from `ShipState`,
//! which changes often: a save must still open after the flight model has moved on.

use serde::{Deserialize, Serialize};
use tl_core::{ship::FlightMode, FrameId, ItemId, Pose, Velocity};
use tl_flight::{ShipSpec, ShipState};

pub const KIND_SHIP: &str = "ship_state";
pub const KIND_WORLD: &str = "world";
pub const KEY_TICK: &str = "tick";

pub fn key(item: ItemId) -> String {
    format!("{:032x}", item.0)
}

#[derive(Debug, Serialize, Deserialize)]
pub struct SavedShip {
    pose: Pose,
    vel: Velocity,
    fuel: f64,
    #[serde(default = "one")]
    hull: f64,
    #[serde(default)]
    reserve: Option<f64>,
    #[serde(default)]
    mode: FlightMode,
    #[serde(default)]
    gear: f32,
    #[serde(default)]
    panels: f32,
}

fn one() -> f64 {
    1.0
}

impl SavedShip {
    pub fn of(s: &ShipState) -> Self {
        Self {
            pose: s.pose,
            vel: s.vel,
            fuel: s.fuel,
            hull: s.hull,
            reserve: Some(s.reserve),
            mode: s.visible.mode,
            gear: s.visible.gear,
            panels: s.visible.panels,
        }
    }

    /// `None` if the numbers make no sense.
    pub fn restore(&self, spec: &ShipSpec) -> Option<ShipState> {
        let sound = self.pose.pos.is_finite()
            && self.pose.rot.is_finite()
            && self.pose.rot.length_squared() > 0.5
            && self.vel.linear.is_finite()
            && self.vel.angular.is_finite()
            && self.fuel.is_finite()
            && self.hull.is_finite()
            && !matches!(self.pose.frame, FrameId::Interior(_));
        if !sound {
            return None;
        }
        let mut s = ShipState::new(Pose { rot: self.pose.rot.normalize(), ..self.pose }, spec);
        s.vel = self.vel;
        s.fuel = self.fuel.clamp(0.0, spec.fuel_capacity);
        s.hull = self.hull.clamp(0.0, 1.0);
        s.reserve = self.reserve.unwrap_or(s.reserve).clamp(0.0, s.reserve);
        s.visible.mode = self.mode;
        s.visible.gear = self.gear.clamp(0.0, 1.0);
        s.visible.panels = self.panels.clamp(0.0, 1.0);
        Some(s)
    }
}
