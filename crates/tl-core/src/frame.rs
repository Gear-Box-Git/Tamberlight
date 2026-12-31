use crate::EntityId;
use glam::{DQuat, DVec3};
use serde::{Deserialize, Serialize};

/// What a position is measured from. People and cargo inside a ship use that ship's frame,
/// so a rolling or burning ship never shakes them through the floor.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum FrameId {
    /// Centred on the star, not rotating.
    System,
    /// Centred on a body or station listed in `data/world`, rotating with it.
    Body(u16),
    /// The inside of a ship or other moving structure.
    Interior(EntityId),
    /// The same axes, for someone floating outside that ship. She can turn and speed along under
    /// their hands without a tick between them.
    Beside(EntityId),
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Pose {
    pub frame: FrameId,
    pub pos: DVec3,
    pub rot: DQuat,
}

impl Pose {
    pub fn forward(&self) -> DVec3 {
        self.rot * DVec3::NEG_Z
    }
    pub fn up(&self) -> DVec3 {
        self.rot * DVec3::Y
    }
    /// Treats `self` as a pose inside `parent` and expresses it in the parent's own frame.
    pub fn out_of(&self, parent: &Pose) -> Pose {
        Pose { frame: parent.frame, pos: parent.pos + parent.rot * self.pos, rot: parent.rot * self.rot }
    }
    /// The reverse of [`Pose::out_of`]. Both poses must be in the same frame.
    pub fn into_frame(&self, parent: &Pose, frame: FrameId) -> Pose {
        debug_assert_eq!(self.frame, parent.frame);
        let inv = parent.rot.inverse();
        Pose { frame, pos: inv * (self.pos - parent.pos), rot: inv * self.rot }
    }
}

/// Measured in the same frame as the pose it goes with.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Velocity {
    pub linear: DVec3,
    pub angular: DVec3,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn leaving_and_entering_a_ship_is_lossless() {
        let ship = Pose { frame: FrameId::System, pos: DVec3::new(4.0e8, -2.0e7, 9.0e8), rot: DQuat::from_rotation_y(1.1) };
        let inside = FrameId::Interior(EntityId(7));
        let person = Pose { frame: inside, pos: DVec3::new(0.4, 1.0, -8.0), rot: DQuat::from_rotation_x(0.3) };
        let back = person.out_of(&ship).into_frame(&ship, inside);
        assert_eq!(back.frame, inside);
        assert!((back.pos - person.pos).length() < 1e-6);
        assert!(back.rot.dot(person.rot).abs() > 1.0 - 1e-12);
    }

    #[test]
    fn forward_is_minus_z() {
        let p = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
        assert_eq!(p.forward(), DVec3::NEG_Z);
    }
}
