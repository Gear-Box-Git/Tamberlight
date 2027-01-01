//! The towns' clock against the sky.

use glam::DVec3;
use tl_core::{Tick, TICK_HZ};
use tl_residents::clock::{hour, minute, DAY_SECONDS};
use tl_world::{body, World};

#[test]
fn noon_at_vantry_is_when_the_sun_is_highest() {
    let world = World::tamber();
    let high = |s: u64| world.sun_direction(body::VANTRY, Tick(s * TICK_HZ as u64)).dot(DVec3::Y);
    let noon = (0..DAY_SECONDS).step_by(10).max_by(|a, b| high(*a).total_cmp(&high(*b))).unwrap();
    let at = minute(Tick(noon * TICK_HZ as u64)) % 1440;
    assert!(at.abs_diff(12 * 60) < 15, "the sun is highest at minute {at}");
    assert_eq!(hour(Tick((noon + DAY_SECONDS) * TICK_HZ as u64)), hour(Tick(noon * TICK_HZ as u64)));
}
