use serde::{Deserialize, Serialize};

/// What whoever is at the wheel of a ground vehicle asks for.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct DriveInput {
    /// -1..=1, backwards below 0. Against the way it rolls, it brakes first.
    pub throttle: f64,
    /// -1..=1, positive to the left.
    pub steer: f64,
    pub brake: bool,
    /// 0 off, 1 head lamps, 2 the bar on the cage too.
    pub lamps: u8,
}
