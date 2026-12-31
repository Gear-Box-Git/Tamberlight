//! What quality does to a finished thing. Quality 500 is what shops sell, and changes nothing.
//! What it does to guns and armour is in [`tl_gear::made`], where the fight finds it too.

use crate::rules::GradeSteps;
pub use tl_gear::made::{gun, performance as armour_life};
use tl_market::craft::performance;
use tl_systems::Grade;

fn part(quality: i64) -> f64 {
    performance(quality) as f64 / 1000.0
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
