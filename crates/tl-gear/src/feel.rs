//! What makes a kind of gun feel like itself, on top of the numbers each gun has of its own.

use crate::catalogue::Kind;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Feel {
    /// Seconds to bring a gun of ordinary weight up from the side.
    pub raise_s: f64,
    /// Degrees each shot widens the cone from the hip, the most that adds up to, and how many go
    /// again in a second. On the sights it is `ON_SIGHTS` of that.
    pub bloom: f64,
    pub most: f64,
    pub calm: f64,
    /// Share of the climb that goes sideways: small for what is braced, large for what walks about.
    pub loose: f64,
    /// Share of the climb the hands bring back by themselves, and over how many seconds.
    pub back: f64,
    pub settle_s: f64,
    /// Metres it jumps back into the shoulder for each degree of kick.
    pub shove: f64,
    /// Seconds it trails behind when its holder turns.
    pub lag_s: f64,
    /// Share of walking speed left while on the sights.
    pub walk: f64,
}

/// Aiming keeps this share of the spread that firing fast adds.
pub const ON_SIGHTS: f64 = 0.4;

impl Kind {
    pub const fn feel(self) -> Feel {
        match self {
            // Up at once, snaps and comes back. Hurried shots stray.
            Self::Pistol => Feel { raise_s: 0.16, bloom: 0.45, most: 2.2, calm: 2.0, loose: 0.30, back: 0.78, settle_s: 0.15, shove: 0.012, lag_s: 0.02, walk: 0.90 },
            // Chatters: hardly climbs but wanders, and sprays when the trigger is held.
            Self::ShortGun => Feel { raise_s: 0.20, bloom: 0.17, most: 1.8, calm: 1.1, loose: 0.80, back: 0.50, settle_s: 0.18, shove: 0.010, lag_s: 0.03, walk: 0.86 },
            // One great shove, straight up, then time to come back.
            Self::Shotgun => Feel { raise_s: 0.28, bloom: 0.40, most: 0.8, calm: 1.2, loose: 0.18, back: 0.85, settle_s: 0.34, shove: 0.014, lag_s: 0.05, walk: 0.76 },
            // Climbs steadily, so that short bursts are the way to use it.
            Self::Rifle => Feel { raise_s: 0.27, bloom: 0.14, most: 1.4, calm: 0.9, loose: 0.38, back: 0.45, settle_s: 0.25, shove: 0.011, lag_s: 0.05, walk: 0.72 },
            // Slow to everything but the shot itself.
            Self::LongGun => Feel { raise_s: 0.42, bloom: 1.20, most: 2.4, calm: 1.3, loose: 0.12, back: 0.92, settle_s: 0.50, shove: 0.016, lag_s: 0.09, walk: 0.50 },
            // Its weight holds it: it never sprays much, and walks slowly off to the side.
            Self::SupportGun => Feel { raise_s: 0.55, bloom: 0.05, most: 0.7, calm: 0.4, loose: 0.65, back: 0.35, settle_s: 0.30, shove: 0.009, lag_s: 0.12, walk: 0.45 },
            Self::Launcher => Feel { raise_s: 0.50, bloom: 0.80, most: 1.6, calm: 0.8, loose: 0.15, back: 0.90, settle_s: 0.55, shove: 0.016, lag_s: 0.10, walk: 0.55 },
            Self::Thrown | Self::Blade => Feel { raise_s: 0.35, bloom: 0.0, most: 0.0, calm: 1.0, loose: 1.0, back: 0.5, settle_s: 0.10, shove: 0.0, lag_s: 0.05, walk: 0.80 },
        }
    }
}
