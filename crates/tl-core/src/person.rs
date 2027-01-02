use crate::EntityId;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum Stance {
    #[default]
    Stand,
    Crouch,
    /// Off the ground with weight: jumping or falling.
    Fall,
    Climb,
    Swim,
    /// Zero-g.
    Float,
    Seated,
}

/// The parts of a person's state that everyone nearby can see. Animation is chosen from this
/// and the velocity, so it never has to be sent.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct PersonVisible {
    pub stance: Stance,
    /// Where the head points, relative to the body, radians.
    pub look_yaw: f32,
    pub look_pitch: f32,
    pub helmet_on: bool,
    /// Floating with hands on a hull or a rail.
    pub holding: bool,
    pub carrying: Option<EntityId>,
    pub tool: Option<ToolHead>,
    /// The tool is working now.
    pub tool_on: bool,
    /// Looking at the slate on their forearm. What is on it stays theirs.
    pub reading: bool,
}

/// Heads of the hand tool. `data/gear` says what each does.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum ToolHead {
    Beam,
    Patch,
    Scan,
    Cutter,
    Drill,
    Med,
}

/// Order of [`PersonOwn::limbs`].
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Limb {
    Head,
    Chest,
    LeftArm,
    RightArm,
    LeftLeg,
    RightLeg,
}

/// What only the player themselves is told about their body and suit.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct PersonOwn {
    /// 1 is healthy, 0 is useless. Indexed by [`Limb`].
    pub limbs: [f32; 6],
    /// Air left in the suit, 0..=1.
    pub air: f32,
    pub outside: Outside,
    pub suit_leak: bool,
    /// Inside the suit, kelvin.
    pub temperature: f32,
}

/// The air around a person without a helmet.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum Outside {
    #[default]
    Safe,
    Thin,
    None,
    Bad,
}

impl Default for PersonOwn {
    fn default() -> Self {
        Self { limbs: [1.0; 6], air: 1.0, outside: Outside::Safe, suit_leak: false, temperature: 294.0 }
    }
}
