//! What is saved about ships besides who owns them. Written by hand rather than from `ShipState`,
//! which changes often: a save must still open after the flight model has moved on.

use serde::{Deserialize, Serialize};
use tl_core::{
    ship::{FlightMode, PilotInput},
    FrameId, ItemId, Pose, Velocity,
};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::coasting;

pub const KIND_SHIP: &str = "ship_state";
pub const KIND_PERSON: &str = "person";
/// What `tl-combat` keeps of a ship: damage, rounds left, power settings. Its own bytes.
pub const KIND_SYSTEMS: &str = "ship_systems";
pub const KIND_WORLD: &str = "world";
pub const KEY_TICK: &str = "tick";

pub fn key(item: ItemId) -> String {
    format!("{:032x}", item.0)
}

/// Where someone was. Ship numbers change from run to run, so a ship is named by its item.
#[derive(Debug, Serialize, Deserialize)]
pub struct SavedPerson {
    pub pose: Pose,
    #[serde(default)]
    pub aboard: Option<ItemId>,
    #[serde(default)]
    pub seat: Option<String>,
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
    /// The long burn under way. Kept loose, so that a save with one from another version still
    /// opens: the ship is then left drifting where it was, at the speed in `vel`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    burn: Option<serde_json::Value>,
    /// How the pilot had left the levers, so that an autopilot landing goes on. Loose, as above.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    levers: Option<serde_json::Value>,
    /// The pad it was cleared for: station and number.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub pad: Option<(u16, u16)>,
}

fn one() -> f64 {
    1.0
}

impl SavedShip {
    pub fn of(s: &ShipState, levers: &PilotInput, pad: Option<(u16, u16)>) -> Self {
        let mut vel = s.vel;
        if let Some((burn, t)) = s.burn.and_then(|b| Some((b, b.elapsed?))) {
            vel.linear = burn.drift(t);
        }
        Self {
            pose: s.pose,
            vel,
            levers: serde_json::to_value(coasting(levers)).ok(),
            pad,
            burn: s.burn.and_then(|b| serde_json::to_value(b).ok()),
            fuel: s.fuel,
            hull: s.hull,
            reserve: Some(s.reserve),
            mode: s.visible.mode,
            gear: s.visible.gear,
            panels: s.visible.panels,
        }
    }

    pub fn levers(&self) -> Option<PilotInput> {
        serde_json::from_value(self.levers.clone()?).ok()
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
        s.burn = self.burn.clone().and_then(|b| serde_json::from_value(b).ok());
        Some(s)
    }
}
