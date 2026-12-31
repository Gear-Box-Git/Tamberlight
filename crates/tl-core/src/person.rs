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
    pub carrying: Option<EntityId>,
}
