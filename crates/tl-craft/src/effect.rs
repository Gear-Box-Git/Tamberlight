//! What quality does to a finished thing. Quality 500 is what shops sell, and changes nothing.
//!
//! Guns never gain damage, only steadiness, reach and wear, so that a fight is still won by aim.

use crate::rules::GradeSteps;
use tl_gear::stats::Stats;
use tl_market::craft::performance;
use tl_systems::Grade;

fn part(quality: i64) -> f64 {
    performance(quality) as f64 / 1000.0
}

/// The gun as made from material of this quality. Apply it to the result of [`tl_gear::stats::fit`].
pub fn gun(mut s: Stats, quality: i64) -> Stats {
    let p = part(quality);
    s.spread /= p;
    s.hip /= p;
    s.heat /= p;
    s.dirt /= p;
    s.near *= p;
    s.far *= p;
    s
}

/// Multiplies how much harm an armour piece takes before it is spent.
pub fn armour_life(quality: i64) -> f64 {
    part(quality)
}

/// Multiplies how fast a tool head works.
pub fn tool_speed(quality: i64) -> f64 {
    part(quality)
}

/// Ship parts come in four grades, so quality picks one.
pub fn ship_grade(quality: i64, steps: GradeSteps) -> Grade {
    match quality {
        q if q >= steps.0 => Grade::A,
        q if q >= steps.1 => Grade::B,
        q if q >= steps.2 => Grade::C,
        _ => Grade::D,
    }
}
