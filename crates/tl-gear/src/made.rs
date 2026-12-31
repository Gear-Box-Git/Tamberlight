//! Things that players made. Quality 500 is what shops sell, and changes nothing.
//!
//! Guns never gain damage, only steadiness, reach and wear, so that a fight is still won by aim.

use crate::stats::Stats;
use serde::{Deserialize, Serialize};

/// What a bench left on a gun or a piece of armour. It stays on it through wear, death and every sale.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Made {
    /// Which thing it is in the books, as `ItemId`. There is only ever one of it.
    pub item: u128,
    /// 0 to 1000.
    pub quality: i64,
    /// The player who made it.
    pub by: String,
}

/// How well something of this quality does, against one from a shop: 0.9 to 1.1.
pub fn performance(quality: i64) -> f64 {
    (900 + quality.clamp(0, 1000) / 5) as f64 / 1000.0
}

/// A gun as made from material of this quality. Apply it to the result of [`crate::stats::fit`].
pub fn gun(mut s: Stats, quality: i64) -> Stats {
    let p = performance(quality);
    s.spread /= p;
    s.hip /= p;
    s.heat /= p;
    s.dirt /= p;
    s.near *= p;
    s.far *= p;
    s
}
