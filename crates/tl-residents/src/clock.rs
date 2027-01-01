//! The clock that towns live by. One of their days is one of Oru's, 2 h 30 min to a player, so at Vantry it
//! is noon when the sun stands highest. Every other place keeps the same time. It follows the world's own
//! time, which server and client share, so skipping ahead in test mode moves people along too.

use tl_core::{Tick, TICK_HZ};

/// Seconds to a player that one town day lasts: Oru's `day` in `data/world/system.ron`.
pub const DAY_SECONDS: u64 = 9000;
/// The town's minute of the day when the world begins.
const FIRST: u64 = 7 * 60 + 52;

/// Minutes since the town's first midnight. One passes every 6.25 seconds.
pub fn minute(tick: Tick) -> u64 {
    FIRST + tick.0 * crate::residents::DAY / (DAY_SECONDS * TICK_HZ as u64)
}

/// Hours since midnight, 0 to 23.
pub fn hour(tick: Tick) -> u32 {
    (minute(tick) / 60 % 24) as u32
}
