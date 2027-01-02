//! How a person looks while moving, worked out live from their motion.
//!
//! There are no recorded clips, so nothing can play backwards. Feet are locked to the ground in the
//! world while they carry weight, and step to where the body is going. Hands on ladders lock to rungs.
//! Every speed, direction and body shape goes through the same code, and the tests sweep all of them.
//!
//! Character space: origin between the feet, +Y up, -Z where the chest points, left is -X.

mod animator;
mod blink;
pub mod bodies;
mod gait;
mod hand;
mod hold;
mod ik;
mod manner;
pub mod rig;
pub mod shell;
pub mod sleeve;
#[cfg(test)]
mod tests;

pub use animator::Animator;
pub use blink::Blink;
pub use hold::Hold;
pub use manner::{Doing, Manner, WALL};
pub use rig::{Bone, Rig, BONES};
pub use shell::{Part, Shells};
pub use sleeve::Sleeve;

use crate::Ladder;
use glam::{DQuat, DVec3, Quat, Vec3};
use tl_core::person::Stance;

/// What the animator is told each drawn frame. Positions are in the person's current `FrameId`,
/// or any other space that is still relative to the floor they walk on.
#[derive(Clone, Copy, Debug)]
pub struct AnimInput {
    pub pos: DVec3,
    /// -Z is where the chest points, +Y is up through the body.
    pub rot: DQuat,
    pub vel: DVec3,
    /// How fast the floor itself moves (a tram), part of `vel`.
    pub floor_vel: DVec3,
    pub stance: Stance,
    /// Head relative to the body, radians. Positive yaw is left, positive pitch is up.
    pub look_yaw: f32,
    pub look_pitch: f32,
    /// The ladder being climbed, if `stance` is `Climb`. None means pulling up over a ledge.
    pub ladder: Option<Ladder>,
    /// Where the hands hold something, in character space: a crate's handles, a yoke, a door switch.
    /// The hands lie flat on something instead of closing round it.
    pub flat_hands: bool,
    pub left_hand: Option<Grip>,
    pub right_hand: Option<Grip>,
    /// Seat height above the feet when `Seated`, or 0 for a usual one. `pos` is then the floor right
    /// under the hips.
    pub seat_height: f32,
    /// Sitting as on a horse, over something this much wide to each side at the knees, metres. 0 on a chair.
    pub astride: f32,
    pub tool: ToolPose,
    /// Looking at the slate on the left forearm.
    pub reading: bool,
    /// A gun in both hands. It comes before the tool and the slate.
    pub gun: Option<Gun>,
    pub down: Down,
    pub hurt: Hurt,
    pub manner: Manner,
}

/// A gun as the hands and the eye need it. Points are in the gun's own space: the right hand's grip
/// is the origin, -Z is out of the barrel, +Y is up.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Gun {
    /// Where the left hand holds it.
    pub left: Vec3,
    /// Where the eye goes to look along the sights.
    pub eye: Vec3,
    /// 0 lowered, 1 ready.
    pub raised: f32,
    /// 1 with the eye behind the sights.
    pub aimed: f32,
    pub loading: Option<Loading>,
    /// Where the right hand is when it works a bolt or a lever, in the gun's own space, and how much, 0..1. The gun stays.
    pub work: Option<(Grip, f32)>,
}

/// A gun being loaded. Points and directions are in the gun's own space, which `turn` has turned.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Loading {
    /// How both hands turn and move the gun, to show where the rounds go in.
    pub turn: Quat,
    pub shift: Vec3,
    /// Where the left hand is instead of holding the gun, and how much, 0..1.
    pub hand: Grip,
    pub away: f32,
    /// 1 with that hand at the belt, for the next rounds.
    pub belt: f32,
    pub grasp: Grasp,
    /// How much they look down at what their hands do. 0 when drawn from their own eyes, which stay free.
    pub look: f32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Grasp {
    #[default]
    Hold,
    /// Round a magazine.
    Wrap,
    /// A round, or the handle of a bolt, between thumb and fingers.
    Pinch,
    /// Under the foot of a magazine.
    Palm,
}

/// On the ground or not. The animator times the fall and the getting up, which are separate moves.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Down {
    #[default]
    Up,
    Alive,
    /// Alive, holding a hand to a wound.
    Pressing,
    /// Dead or knocked out.
    Still,
}

/// How bad each limb is, 0 well to 1 useless. Left, then right.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Hurt {
    pub legs: [f32; 2],
    pub arms: [f32; 2],
}

/// What the right hand does with the hand tool. Hands that climb leave it hanging.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum ToolPose {
    #[default]
    None,
    /// Held low, out of the way.
    Low,
    /// Pointed where the person looks.
    Aim,
    /// Pointed at a tear in the suit's left forearm, held up in view.
    Patch,
}

/// Where a thing sits, in character space. -Z is the way a tool points and +Y its top;
/// for the slate +X runs along the arm to the wrist, +Y away from it and +Z to the reader.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Mount {
    pub pos: Vec3,
    pub rot: Quat,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Grip {
    /// Middle of the palm.
    pub pos: Vec3,
    /// Direction the fingers point.
    pub fingers: Vec3,
    /// Direction the palm faces.
    pub palm: Vec3,
}

impl Grip {
    fn towards(self, to: Self, w: f32) -> Self {
        let turn = |a: Vec3, b: Vec3| a.lerp(b, w).normalize_or(b);
        Self { pos: self.pos.lerp(to.pos, w), fingers: turn(self.fingers, to.fingers), palm: turn(self.palm, to.palm) }
    }
}

/// Finds the floor under a foot: given a point and a downward reach, both in the space of
/// `AnimInput::pos`, returns the point and normal.
pub type Ground<'a> = &'a dyn Fn(DVec3, DVec3) -> Option<(DVec3, DVec3)>;

/// The finished pose in character space, one entry per bone in `BONES` order.
#[derive(Clone, Debug)]
pub struct Posed {
    /// Turn from the rest pose, in character space. Rest is the identity for every bone.
    pub rot: Vec<Quat>,
    /// Joint position.
    pub pos: Vec<Vec3>,
    /// Middle of the hand tool's grip.
    pub tool: Mount,
    /// The left hand: -Z along its fingers, -Y out of its palm.
    pub left: Mount,
    /// Hinge of the slate, on the forearm.
    pub slate: Mount,
    /// The same place, square on the arm: what the slate's joint is fixed to. Only the slate turns to its reader.
    pub cradle: Mount,
    /// How far the cradle's two wings turn down on to the arm, the far one first.
    pub wings: [f32; 2],
    /// Things that happened this frame, for sounds and dust.
    pub footfalls: Vec<Footfall>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Footfall {
    pub left: bool,
    /// Character space.
    pub pos: Vec3,
    /// 0 a careful step, 1 a sprint or hard landing.
    pub force: f32,
}
