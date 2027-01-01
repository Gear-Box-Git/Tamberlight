//! What somebody outside the ship can mend with their own hands: jammed flaps and lost heat tiles.

use crate::{state::Systems, SystemsSpec};
use glam::DVec3;

/// How far somebody reaches from their middle, metres.
const ARM: f64 = 1.9;
/// How far under the belly it can still be worked on, from the ground or afloat.
const UNDER: f64 = 3.0;
/// Share of all the heat tiles one patch covers.
const TILES: f64 = 0.25;
/// Fewer tiles gone than this are not worth a patch.
const FEW: f64 = 0.02;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HullJob {
    FreeFlap { right: bool },
    LayTiles,
}

impl HullJob {
    pub const ALL: [Self; 3] = [Self::FreeFlap { right: false }, Self::FreeFlap { right: true }, Self::LayTiles];

    /// Its name where clients ask for it and hear how far it is.
    pub fn name(self) -> &'static str {
        match self {
            Self::FreeFlap { right: false } => "mend_flap_left",
            Self::FreeFlap { right: true } => "mend_flap_right",
            Self::LayTiles => "mend_tiles",
        }
    }
    pub fn named(name: &str) -> Option<Self> {
        Self::ALL.into_iter().find(|o| o.name() == name)
    }

    pub fn seconds(self) -> f64 {
        match self {
            Self::FreeFlap { .. } => 8.0,
            Self::LayTiles => 10.0,
        }
    }

    /// The box it is done on, middle and half size, ship axes, and how far from it hands may be.
    pub fn place(self, spec: &SystemsSpec) -> Option<(DVec3, DVec3, f64)> {
        match self {
            Self::FreeFlap { right } => spec.flaps.map(|(at, half)| (if right { at } else { at * DVec3::new(-1.0, 1.0, 1.0) }, half, ARM)),
            Self::LayTiles => Some((DVec3::NEG_Y * spec.half.y, DVec3::new(spec.half.x, 0.0, spec.half.z) * 0.8, UNDER)),
        }
    }

    /// Whether somebody whose middle is at `at`, ship axes, can do it.
    pub fn in_reach(self, spec: &SystemsSpec, at: DVec3) -> bool {
        self.place(spec).is_some_and(|(middle, half, reach)| {
            let under = self != Self::LayTiles || at.y < middle.y + 0.5 * spec.half.y;
            under && at.distance(at.clamp(middle - half, middle + half)) <= reach
        })
    }

    /// Whether there is anything to do.
    pub fn needed(self, s: &Systems) -> bool {
        match self {
            Self::FreeFlap { right } => s.flap_jam[usize::from(right)].is_some(),
            Self::LayTiles => s.tiles_lost > FEW,
        }
    }

    /// Whether it can be done now: tiles take a patch from the ship's stores.
    pub fn possible(self, s: &Systems) -> bool {
        self.needed(s) && (self != Self::LayTiles || s.stores.patches > 0)
    }

    pub fn finish(self, s: &mut Systems) {
        if !self.possible(s) {
            return;
        }
        match self {
            Self::FreeFlap { right } => s.flap_jam[usize::from(right)] = None,
            Self::LayTiles => {
                s.stores.patches -= 1;
                s.tiles_lost = if s.tiles_lost <= TILES + FEW { 0.0 } else { s.tiles_lost - TILES };
            }
        }
    }
}
