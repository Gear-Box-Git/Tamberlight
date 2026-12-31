//! How thick a person is, clothes and all, so that hands lie on them and never in them.
//!
//! A shell is the outline of a limb in rounds along the line between two joints. The client measures
//! it on the meshes a person wears; without that it is the usual one for their size.

use super::ik::across;
use super::rig::{Bone, Rig};
use glam::{Quat, Vec3};
use std::f32::consts::TAU;

const ROUNDS: usize = 7;
const SPOKES: usize = 12;

/// Outline of one part. Radii go round from the front, by way of the person's left.
#[derive(Clone, Debug, PartialEq)]
pub struct Shell {
    from: Bone,
    to: Bone,
    /// First and last round, as shares of the way between the joints.
    ends: [f32; 2],
    radii: [[f32; SPOKES]; ROUNDS],
}

/// Every outline the arms take notice of.
#[derive(Clone, Debug, PartialEq)]
pub struct Shells {
    /// From the hip to the knee, left then right.
    pub thighs: [Shell; 2],
    /// From the crotch to below the armpits.
    pub trunk: Shell,
    /// Left, where the slate goes.
    pub forearm: Shell,
}

/// The parts of `Shells`, for whoever measures them.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Part {
    Thigh(usize),
    Trunk,
    Forearm,
}

/// A point near a shell.
#[derive(Clone, Copy, Debug)]
pub struct Near {
    /// Straight away from the middle of the part.
    pub out: Vec3,
    /// From the surface to the point; negative inside.
    pub gap: f32,
}

impl Part {
    pub const ALL: [Self; 4] = [Self::Thigh(0), Self::Thigh(1), Self::Trunk, Self::Forearm];

    fn joints(self) -> (Bone, Bone, [f32; 2]) {
        match self {
            Self::Thigh(0) => (Bone::ThighL, Bone::CalfL, [-0.1, 1.0]),
            Self::Thigh(_) => (Bone::ThighR, Bone::CalfR, [-0.1, 1.0]),
            Self::Trunk => (Bone::Pelvis, Bone::Spine3, [-0.5, 1.5]),
            Self::Forearm => (Bone::LowerArmL, Bone::HandL, [0.15, 0.9]),
        }
    }

    /// Whether skin that mostly follows this bone belongs to the part.
    pub fn has(self, bone: Bone) -> bool {
        use Bone::*;
        match self {
            Self::Thigh(0) => matches!(bone, ThighL | CalfL),
            Self::Thigh(_) => matches!(bone, ThighR | CalfR),
            Self::Trunk => matches!(bone, Pelvis | Spine1 | Spine2 | Spine3 | ThighL | ThighR),
            Self::Forearm => matches!(bone, LowerArmL | HandL),
        }
    }

    /// Radius in the middle, for a body of ordinary size: front, side, back, inside.
    fn usual(self, along: f32) -> [f32; 4] {
        match self {
            Self::Thigh(_) => {
                let slim = 1.0 - 0.28 * along.max(0.0).powi(2);
                [0.13 * slim, 0.09 * slim, 0.09 * slim, 0.12 * slim]
            }
            Self::Trunk => {
                let hips = (1.0 - along).clamp(0.0, 1.0);
                let side = 0.16 + 0.035 * hips;
                [0.15, side, 0.13, side]
            }
            Self::Forearm => [0.062 - 0.02 * along; 4],
        }
    }
}

impl Shell {
    fn usual(part: Part, size: f32) -> Self {
        let (from, to, ends) = part.joints();
        let mut s = Self {
            from,
            to,
            ends,
            radii: [[0.0; SPOKES]; ROUNDS],
        };
        for (i, round) in s.radii.iter_mut().enumerate() {
            let along = ends[0] + (ends[1] - ends[0]) * i as f32 / (ROUNDS - 1) as f32;
            let [front, mut left, back, mut right] = part.usual(along);
            if part == Part::Thigh(1) {
                std::mem::swap(&mut left, &mut right);
            }
            for (k, r) in round.iter_mut().enumerate() {
                let (s, c) = (TAU * k as f32 / SPOKES as f32).sin_cos();
                let a = if c > 0.0 { front } else { back };
                let b = if s > 0.0 { left } else { right };
                *r = size / ((c / a).powi(2) + (s / b).powi(2)).sqrt();
            }
        }
        s
    }

    /// The outline of points on the surface, at rest. Keeps the old radius where there are none.
    fn measure(&mut self, rig: &Rig, points: &[Vec3]) {
        let mut most = [[0.0f32; SPOKES]; ROUNDS];
        let (axis, front, left) = self.axes(rig);
        for p in points {
            let v = *p - rig.at(self.from);
            let t = v.dot(axis) / rig.len(self.from, self.to);
            let i = (t - self.ends[0]) / (self.ends[1] - self.ends[0]) * (ROUNDS - 1) as f32;
            let (x, y) = (v.dot(front), v.dot(left));
            let k = y.atan2(x).rem_euclid(TAU) / TAU * SPOKES as f32;
            // Counts for the rounds and spokes on both sides of it, so a buckle between them is not lost.
            for i in [(i - 0.3).round(), (i + 0.3).round()] {
                for k in [(k - 0.2).round(), (k + 0.2).round()] {
                    if (0.0..ROUNDS as f32).contains(&i) {
                        let r = &mut most[i as usize][k.rem_euclid(SPOKES as f32) as usize];
                        *r = r.max(x.hypot(y));
                    }
                }
            }
        }
        for (i, round) in most.iter().enumerate() {
            for (k, &r) in round.iter().enumerate() {
                // Nothing in this spoke: as far as its neighbours.
                let r = if r > 0.0 {
                    r
                } else {
                    round[(k + 1) % SPOKES].max(round[(k + SPOKES - 1) % SPOKES])
                };
                if r > 0.0 {
                    self.radii[i][k] = r;
                }
            }
        }
    }

    fn axes(&self, rig: &Rig) -> (Vec3, Vec3, Vec3) {
        let axis = (rig.at(self.to) - rig.at(self.from)).normalize();
        let front = across(Vec3::NEG_Z, axis, Vec3::NEG_Y);
        let left = across(Vec3::NEG_X, axis, Vec3::Y);
        (axis, front, across(left, front, Vec3::Y))
    }

    /// Radius at `along`, a share of the way between the joints, towards `out` at rest.
    fn radius(&self, rig: &Rig, along: f32, out: Vec3) -> f32 {
        let (_, front, left) = self.axes(rig);
        let i = ((along - self.ends[0]) / (self.ends[1] - self.ends[0])).clamp(0.0, 1.0)
            * (ROUNDS - 1) as f32;
        let k = out.dot(left).atan2(out.dot(front)).rem_euclid(TAU) / TAU * SPOKES as f32;
        let (i0, k0) = (i as usize, k as usize);
        let round = |i: usize| {
            let r = &self.radii[i.min(ROUNDS - 1)];
            r[k0 % SPOKES] + (r[(k0 + 1) % SPOKES] - r[k0 % SPOKES]) * (k - k0 as f32)
        };
        round(i0) + (round(i0 + 1) - round(i0)) * (i - i0 as f32)
    }

    /// Half the height and width at `along`, seen with `up` at the top, at rest.
    pub fn across(&self, rig: &Rig, along: f32, up: Vec3) -> [f32; 2] {
        let (axis, ..) = self.axes(rig);
        let up = across(up, axis, Vec3::Y);
        [up, up.cross(axis)]
            .map(|v| (self.radius(rig, along, v) + self.radius(rig, along, -v)) * 0.5)
    }

    /// Farthest the surface gets from the line of the joints towards `out`, between two places, at rest.
    pub fn depth(&self, rig: &Rig, along: [f32; 2], out: Vec3) -> f32 {
        (0..=4)
            .map(|i| self.radius(rig, along[0] + (along[1] - along[0]) * i as f32 / 4.0, out))
            .fold(0.0, f32::max)
    }

    /// Mean radius at `along`.
    pub fn thickness(&self, along: f32) -> f32 {
        let i = (along - self.ends[0]) / (self.ends[1] - self.ends[0]) * (ROUNDS - 1) as f32;
        let round = &self.radii[i.round().clamp(0.0, (ROUNDS - 1) as f32) as usize];
        round.iter().sum::<f32>() / SPOKES as f32
    }

    /// Turn of the part from rest at `along`.
    fn turn(&self, rot: &[Quat], along: f32) -> Quat {
        let a = rot[self.from as usize];
        if self.from == Bone::Pelvis {
            a.slerp(rot[self.to as usize], along.clamp(0.0, 1.0))
        } else {
            a
        }
    }

    /// How a point lies to the part of someone in this pose.
    pub fn near(&self, rig: &Rig, rot: &[Quat], pos: &[Vec3], p: Vec3) -> Near {
        let (a, b) = (pos[self.from as usize], pos[self.to as usize]);
        let axis = (b - a).normalize_or(Vec3::Y);
        let along = (p - a).dot(axis) / rig.len(self.from, self.to);
        let flat = (p - a) - axis * (p - a).dot(axis);
        let turn = self.turn(rot, along);
        let out = across(flat, axis, turn * Vec3::NEG_Z);
        let r = self.radius(rig, along, turn.inverse() * out);
        // Rounded off at the ends.
        let past =
            (self.ends[0] - along).max(along - self.ends[1]).max(0.0) * rig.len(self.from, self.to);
        let r = (r * r - past * past).max(0.0).sqrt() - (past - r).max(0.0);
        Near {
            out,
            gap: flat.length() - r,
        }
    }

    /// The point on the surface at `along`, on the side that faces `out`, both in the pose given.
    pub fn surface(&self, rig: &Rig, rot: &[Quat], pos: &[Vec3], along: f32, out: Vec3) -> Vec3 {
        let (a, b) = (pos[self.from as usize], pos[self.to as usize]);
        let axis = (b - a).normalize_or(Vec3::Y);
        let turn = self.turn(rot, along);
        let out = across(out, axis, turn * Vec3::NEG_Z);
        a + (b - a) * along + out * self.radius(rig, along, turn.inverse() * out)
    }
}

impl Shells {
    pub fn usual(size: f32) -> Self {
        let s = |p| Shell::usual(p, size);
        Self {
            thighs: [s(Part::Thigh(0)), s(Part::Thigh(1))],
            trunk: s(Part::Trunk),
            forearm: s(Part::Forearm),
        }
    }

    /// Takes the outline of one part from points on whatever is worn over it, at rest.
    pub fn measure(&mut self, rig: &Rig, part: Part, points: &[Vec3]) {
        match part {
            Part::Thigh(i) => &mut self.thighs[i],
            Part::Trunk => &mut self.trunk,
            Part::Forearm => &mut self.forearm,
        }
        .measure(rig, points);
    }

    /// Points all round one part at rest, with its radius made `wider` times as large.
    #[cfg(test)]
    pub fn outline(&self, rig: &Rig, part: Part, wider: f32) -> Vec<Vec3> {
        let s = match part {
            Part::Thigh(i) => &self.thighs[i],
            Part::Trunk => &self.trunk,
            Part::Forearm => &self.forearm,
        };
        let (axis, front, left) = s.axes(rig);
        let mut points = vec![];
        for (i, round) in s.radii.iter().enumerate() {
            let along = s.ends[0] + (s.ends[1] - s.ends[0]) * i as f32 / (ROUNDS - 1) as f32;
            for (k, r) in round.iter().enumerate() {
                let (sin, cos) = (TAU * k as f32 / SPOKES as f32).sin_cos();
                points.push(
                    rig.at(s.from)
                        + axis * along * rig.len(s.from, s.to)
                        + (front * cos + left * sin) * r * wider,
                );
            }
        }
        points
    }
}
