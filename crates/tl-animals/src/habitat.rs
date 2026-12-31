use glam::DVec3;
use tl_core::EntityId;

/// The place an animal lives, in the frame its positions use (`FrameId::Body`).
pub trait Habitat {
    /// Straight up here, length 1.
    fn up(&self, pos: DVec3) -> DVec3;
    /// The solid surface nearest below or above `pos`. `None` in open water or cloud.
    fn ground(&self, pos: DVec3) -> Option<Ground>;
    /// Speed of the wind or current.
    fn flow(&self, pos: DVec3) -> DVec3;
    /// May this kind of animal be here? False on pads and streets, inside buildings and rock,
    /// on slopes it cannot climb, and out of the water for eels.
    fn allowed(&self, kind: crate::Kind, pos: DVec3) -> bool;
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Ground {
    pub point: DVec3,
    pub normal: DVec3,
}

/// Something an animal may notice.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Presence {
    pub entity: EntityId,
    pub kind: PresenceKind,
    pub pos: DVec3,
    pub vel: DVec3,
    /// 0 silent, 1 a running person, 10 a small ship hovering, 100 a big one taking off.
    pub noise: f64,
    /// Shining a lamp.
    pub light: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PresenceKind {
    Person,
    Ship,
}
