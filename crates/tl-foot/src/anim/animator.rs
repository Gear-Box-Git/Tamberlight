use super::{AnimInput, Ground, Posed, Rig};
use glam::{DQuat, DVec3, Quat};

/// One person's animation. Keep one per drawn person and call `update` every frame.
#[derive(Clone, Debug)]
pub struct Animator {
    rig: Rig,
}

impl Animator {
    pub fn new(rig: Rig) -> Self {
        Self { rig }
    }

    /// Call when the person's `FrameId` changes (boarding a ship): `turn` and `shift` take old
    /// coordinates to new ones, so planted feet stay where they were.
    pub fn rebase(&mut self, _turn: DQuat, _shift: DVec3) {}

    pub fn update(&mut self, _input: &AnimInput, _ground: Ground, _dt: f32) -> Posed {
        Posed {
            rot: vec![Quat::IDENTITY; self.rig.rest.len()],
            pos: self.rig.rest.clone(),
            footfalls: vec![],
        }
    }
}
