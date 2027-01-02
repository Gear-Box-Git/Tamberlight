//! What is saved about ships besides who owns them. Written by hand rather than from `ShipState`,
//! which changes often: a save must still open after the flight model has moved on.

use glam::DVec3;
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
use tl_core::{
    ship::{FlightMode, PilotInput},
    AccountId, FrameId, ItemId, Pose, TxId, Velocity,
};
use tl_flight::{ShipSpec, ShipState};
use tl_ledger::{Batch, RecordChange, Storage};
use tl_sim::coasting;

pub const KIND_SHIP: &str = "ship_state";
pub const KIND_PERSON: &str = "person";
/// What `tl-combat` keeps of a ship: damage, rounds left, power settings. Its own bytes.
pub const KIND_SYSTEMS: &str = "ship_systems";
/// Ships that players took from raiders and have not sold yet, by item.
pub const KIND_PRIZE: &str = "prize";
/// Pirate nets that are out.
pub const KIND_NET: &str = "net";
pub const KIND_WORLD: &str = "world";
pub const KEY_TICK: &str = "tick";

/// What a save was begun as.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Kind {
    #[default]
    Online,
    Solo,
    /// For looking for faults: anything can be had for nothing there.
    Test,
}

impl Kind {
    /// The record that marks such a save. Online ones have none.
    fn mark(self) -> Option<&'static str> {
        match self {
            Self::Online => None,
            Self::Solo => Some("solo"),
            Self::Test => Some("test"),
        }
    }
}

/// Keeps the property of the three kinds apart: a save stays the kind it was begun as. One
/// without a mark is online, unless nothing has happened in it yet.
pub fn claim(store: &mut impl Storage, kind: Kind) -> Result<(), String> {
    let say = |e: tl_ledger::StorageError| e.to_string();
    let world = store.records(KIND_WORLD).map_err(say)?;
    let marked = |kind: Kind| kind.mark().is_some_and(|m| world.iter().any(|(k, _)| k == m));
    let was = [Kind::Test, Kind::Solo].into_iter().find(|k| marked(*k)).unwrap_or_default();
    if was == kind {
        return Ok(());
    }
    match (was, kind.mark()) {
        (Kind::Test, _) => return Err("This is a test world, so it cannot be used for playing.".into()),
        (Kind::Solo, Some(_)) => return Err("This is a single-player world, so it cannot be used for tests.".into()),
        (Kind::Solo, None) => return Err("This is a single-player world, so it cannot be opened for others.".into()),
        (Kind::Online, _) => {}
    }
    if !world.is_empty() || !store.balances().map_err(say)?.is_empty() {
        return Err("This is an online world, so it cannot be used for single player or tests.".into());
    }
    let records = vec![RecordChange::put(KIND_WORLD, kind.mark().expect("online is not claimed"), b"true".to_vec())];
    store.commit(&Batch { tx: TxId(rand::random()), entries: Vec::new(), records }).map_err(say)?;
    Ok(())
}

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
    /// The ship they were out on a spacewalk from.
    #[serde(default)]
    pub from: Option<ItemId>,
    #[serde(default)]
    pub suit: Option<tl_sim::Suit>,
    /// How they look, a `tl_core::look::Look`. Kept loose, so that one from another version costs them only their look.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub look: Option<serde_json::Value>,
    /// The everyday clothes they have bought, by id. What is free for everyone is not listed.
    #[serde(default, skip_serializing_if = "BTreeSet::is_empty")]
    pub clothes: BTreeSet<String>,
    /// Which of them they have on, a `tl_core::clothes::Outfit`. Loose, as the look is.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub outfit: Option<serde_json::Value>,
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
    /// In the store of this station.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub stowed: Option<u16>,
    /// The place in the sky its long burn ends at: for where, which one, and the tick it is free again.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub lane: Option<(u16, u64, u64)>,
    /// The ship whose burn it shares.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub along: Option<ItemId>,
    /// What to plot when the burn under way has taken it round a moon, as in `game::Ship`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub onward: Option<(u16, Option<DVec3>, (u16, DVec3))>,
    /// Who flew it last, if that was not its owner.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub borrower: Option<AccountId>,
    /// Pressure in the rooms that are not full of air.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub air: Vec<(String, f64)>,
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
            stowed: None,
            lane: None,
            along: None,
            onward: None,
            borrower: None,
            air: Vec::new(),
            burn: s.burn.and_then(|b| serde_json::to_value(b).ok()),
            fuel: s.fuel,
            hull: s.hull,
            reserve: Some(s.reserve),
            mode: s.visible.mode,
            gear: s.visible.gear,
            panels: s.visible.panels,
        }
    }

    pub fn pose(&self) -> Pose {
        self.pose
    }
    pub fn set_pose(&mut self, pose: Pose) {
        self.pose = pose;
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
