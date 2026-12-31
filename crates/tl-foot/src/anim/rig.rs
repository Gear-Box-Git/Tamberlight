use super::shell::Shells;
use glam::Vec3;

macro_rules! bones {
    ($($v:ident $name:literal $parent:expr;)*) => {
        /// The bones the animator moves, parents before children. Fingers are in here too.
        #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
        #[repr(usize)]
        pub enum Bone { $($v),* }
        /// Bone, name in the model, parent.
        pub const BONES: &[(Bone, &str, Option<Bone>)] = { use Bone::*; &[$(($v, $name, $parent)),*] };
    };
}

bones! {
    Root "Root" None;
    Pelvis "pelvis" Some(Root);
    Spine1 "spine_01" Some(Pelvis);
    Spine2 "spine_02" Some(Spine1);
    Spine3 "spine_03" Some(Spine2);
    Neck "neck_01" Some(Spine3);
    Head "head" Some(Neck);
    ClavicleL "clavicle_l" Some(Spine3);
    UpperArmL "upperarm_l" Some(ClavicleL);
    LowerArmL "lowerarm_l" Some(UpperArmL);
    HandL "hand_l" Some(LowerArmL);
    ClavicleR "clavicle_r" Some(Spine3);
    UpperArmR "upperarm_r" Some(ClavicleR);
    LowerArmR "lowerarm_r" Some(UpperArmR);
    HandR "hand_r" Some(LowerArmR);
    ThighL "thigh_l" Some(Pelvis);
    CalfL "calf_l" Some(ThighL);
    FootL "foot_l" Some(CalfL);
    BallL "ball_l" Some(FootL);
    ThighR "thigh_r" Some(Pelvis);
    CalfR "calf_r" Some(ThighR);
    FootR "foot_r" Some(CalfR);
    BallR "ball_r" Some(FootR);
    Thumb1L "thumb_01_l" Some(HandL);
    Thumb2L "thumb_02_l" Some(Thumb1L);
    Thumb3L "thumb_03_l" Some(Thumb2L);
    Index1L "index_01_l" Some(HandL);
    Index2L "index_02_l" Some(Index1L);
    Index3L "index_03_l" Some(Index2L);
    Middle1L "middle_01_l" Some(HandL);
    Middle2L "middle_02_l" Some(Middle1L);
    Middle3L "middle_03_l" Some(Middle2L);
    Ring1L "ring_01_l" Some(HandL);
    Ring2L "ring_02_l" Some(Ring1L);
    Ring3L "ring_03_l" Some(Ring2L);
    Pinky1L "pinky_01_l" Some(HandL);
    Pinky2L "pinky_02_l" Some(Pinky1L);
    Pinky3L "pinky_03_l" Some(Pinky2L);
    Thumb1R "thumb_01_r" Some(HandR);
    Thumb2R "thumb_02_r" Some(Thumb1R);
    Thumb3R "thumb_03_r" Some(Thumb2R);
    Index1R "index_01_r" Some(HandR);
    Index2R "index_02_r" Some(Index1R);
    Index3R "index_03_r" Some(Index2R);
    Middle1R "middle_01_r" Some(HandR);
    Middle2R "middle_02_r" Some(Middle1R);
    Middle3R "middle_03_r" Some(Middle2R);
    Ring1R "ring_01_r" Some(HandR);
    Ring2R "ring_02_r" Some(Ring1R);
    Ring3R "ring_03_r" Some(Ring2R);
    Pinky1R "pinky_01_r" Some(HandR);
    Pinky2R "pinky_02_r" Some(Pinky1R);
    Pinky3R "pinky_03_r" Some(Pinky2R);
}

/// Rest position of every joint in character space, in `BONES` order. Rest rotations are identity,
/// because the exporter writes them that way.
#[derive(Clone, Debug, PartialEq)]
pub struct Rig {
    pub rest: Vec<Vec3>,
    /// How thick they are, clothes and all.
    pub shells: Shells,
}

/// A model that would walk, reach or look the wrong way.
#[derive(Clone, Debug, PartialEq)]
pub struct WrongRig(pub &'static str);

impl std::fmt::Display for WrongRig {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(self.0)
    }
}
impl std::error::Error for WrongRig {}

impl Rig {
    /// Refuses a model that faces backwards or has left and right swapped, before anything animates it.
    pub fn new(rest: Vec<Vec3>) -> Result<Self, WrongRig> {
        if rest.len() != BONES.len() {
            return Err(WrongRig("a bone is missing"));
        }
        let size = rest[Bone::ThighL as usize].y / 0.93;
        let r = Self {
            rest,
            shells: Shells::usual(size),
        };
        let check = [
            (
                r.at(Bone::BallL).z < r.at(Bone::FootL).z
                    && r.at(Bone::BallR).z < r.at(Bone::FootR).z,
                "toes do not point to -Z",
            ),
            (
                r.at(Bone::HandL).x < 0.0 && r.at(Bone::HandR).x > 0.0,
                "left and right are swapped",
            ),
            (
                r.at(Bone::Head).y > r.at(Bone::Pelvis).y
                    && r.at(Bone::Pelvis).y > r.at(Bone::CalfL).y,
                "not standing upright",
            ),
            (r.at(Bone::FootL).y.abs() < 0.2, "origin is not at the feet"),
        ];
        match check.iter().find(|c| !c.0) {
            Some(c) => Err(WrongRig(c.1)),
            None => Ok(r),
        }
    }

    /// In boots: everything is higher by their soles, `drop` metres thick, which stand on the floor.
    pub fn on_soles(mut self, drop: f32) -> Self {
        for p in &mut self.rest {
            p.y += drop;
        }
        self
    }

    pub fn at(&self, b: Bone) -> Vec3 {
        self.rest[b as usize]
    }

    pub fn len(&self, a: Bone, b: Bone) -> f32 {
        self.at(a).distance(self.at(b))
    }
}
