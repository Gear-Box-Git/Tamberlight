//! The damper: what stops somebody else's Wick from taking, or pulls its crossing short.
//!
//! A ship points it at another that is warming and draws the light out of her. The rules are the same
//! for players, raiders and the law. What the other pilot can do about it is in `crate::flame`, and the
//! design in `docs/WICK_DRIVE.md`.

use crate::flame::Pull;
use glam::{DVec2, DVec3};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::Pose;

/// How far off the nose the other ship may be, radians. 20 degrees.
pub const CONE: f64 = 0.35;
/// A hit knocks a damper out for this long, seconds: whoever guards the other ship has an answer.
pub const STAGGER: f64 = 6.0;
/// What each damper after the strongest adds, as a part of its own force.
const HELP: f64 = 0.25;
/// The most that any number of them pull with.
const MOST: f64 = 1.3;

/// One entry of `data/ships/drives/damper.ron`.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DamperSpec {
    /// Metres.
    pub range: f64,
    /// 0..=1.
    pub force: f64,
}

/// Every ship that can carry one, by file name in `data/ships`.
pub fn fits() -> BTreeMap<String, DamperSpec> {
    ron::from_str(include_str!("../../../data/ships/drives/damper.ron")).expect("data/ships/drives/damper.ron")
}

impl DamperSpec {
    /// How hard it pulls on a ship at `gap` from it, both in one frame. `None` when it does not reach,
    /// or points elsewhere.
    pub fn force_on(&self, from: &Pose, gap: DVec3) -> Option<f64> {
        let far = gap.length();
        let reaches = far <= self.range && from.forward().angle_between(gap) <= CONE;
        reaches.then(|| self.force * (1.0 - 0.4 * (far / self.range).powi(2)))
    }
}

/// What a ship feels of all the dampers on her: the force of each, and the way to it from her.
pub fn together(ship: &Pose, pulls: &[(f64, DVec3)]) -> Option<Pull> {
    let (top, way) = pulls.iter().copied().max_by(|a, b| a.0.total_cmp(&b.0))?;
    let rest: f64 = pulls.iter().map(|p| p.0).sum::<f64>() - top;
    let local = ship.rot.inverse() * way;
    // Dead ahead or astern there is no side to it, so it pulls down.
    let way = DVec2::new(local.x, local.y).try_normalize().unwrap_or(DVec2::NEG_Y);
    Some(Pull { way, force: (top + rest * HELP).min(MOST) })
}
