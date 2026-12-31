//! Knives, bars and taking someone from behind.

use glam::DVec3;
use serde::{Deserialize, Serialize};

use crate::catalogue::BladeSpec;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Takedown {
    Kill,
    /// Out cold but alive, which bounty jobs pay more for.
    KnockOut,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Outcome {
    Dead,
    KnockedOut,
}

impl Outcome {
    pub fn alive(self) -> bool {
        self == Outcome::KnockedOut
    }
}

/// How long someone stays out after a knock-out, in seconds.
pub const OUT_COLD_S: f64 = 240.0;
pub const TAKEDOWN_REACH: f64 = 1.1;

/// From behind, within reach, and before they know you are there.
pub fn can_take_down(attacker: DVec3, target: DVec3, target_facing: DVec3, target_aware: bool) -> bool {
    let to = target - attacker;
    // Within 60 degrees of straight behind.
    !target_aware && to.length() <= TAKEDOWN_REACH && to.normalize_or_zero().dot(target_facing.normalize_or_zero()) > 0.5
}

pub fn take_down(how: Takedown) -> Outcome {
    match how {
        Takedown::Kill => Outcome::Dead,
        Takedown::KnockOut => Outcome::KnockedOut,
    }
}

/// A plain swing. Returns damage if it lands.
pub fn swing(blade: &BladeSpec, distance: f64) -> Option<f64> {
    (0.0..=blade.reach).contains(&distance).then_some(blade.damage)
}
