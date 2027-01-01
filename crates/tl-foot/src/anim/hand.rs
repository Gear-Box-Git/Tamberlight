//! Shapes of a hand: how far each finger bends and where the thumb points.

use super::ik::across;
use super::rig::{Bone, Rig};
use glam::{Quat, Vec3};

/// One hand's shape, for either side.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Shape {
    /// How far the three joints of the index, middle, ring and little finger bend from rest, radians.
    fingers: [[f32; 3]; 4],
    /// 0 spread as at rest, 1 side by side.
    close: f32,
    /// Where the three bones of the thumb point: along the fingers, to the thumb's side, out of the palm.
    thumb: [Vec3; 3],
}

const fn v(x: f32, y: f32, z: f32) -> Vec3 {
    Vec3::new(x, y, z)
}

impl Shape {
    /// Hanging, with nothing to do: each finger bends a little more than the one before it.
    pub const LOOSE: Self = Self {
        fingers: [
            [0.22, 0.42, 0.22],
            [0.32, 0.50, 0.26],
            [0.40, 0.56, 0.28],
            [0.46, 0.60, 0.30],
        ],
        close: 0.75,
        thumb: [
            v(0.80, 0.42, 0.42),
            v(0.92, 0.12, 0.38),
            v(0.96, -0.08, 0.28),
        ],
    };
    /// Held up palm down and forgotten, as over a watch: the first finger nearly straight, the last well under, a little
    /// air between them.
    pub const HELD_UP: Self = Self {
        fingers: [
            [0.06, 0.34, 0.20],
            [0.22, 0.50, 0.28],
            [0.36, 0.64, 0.34],
            [0.46, 0.72, 0.36],
        ],
        close: 0.5,
        thumb: [
            v(0.80, 0.50, 0.32),
            v(0.93, 0.20, 0.30),
            v(0.95, 0.02, 0.32),
        ],
    };
    /// A runner's: closed, but not tight.
    pub const RUNNER: Self = Self {
        fingers: [
            [0.75, 1.05, 0.55],
            [0.85, 1.12, 0.60],
            [0.92, 1.15, 0.60],
            [0.98, 1.15, 0.60],
        ],
        close: 0.95,
        thumb: [
            v(0.72, 0.36, 0.60),
            v(0.86, -0.10, 0.50),
            v(0.80, -0.50, 0.32),
        ],
    };
    /// Laid on something flat or a little round.
    pub const FLAT: Self = Self {
        fingers: [
            [0.02, 0.14, 0.10],
            [0.04, 0.16, 0.10],
            [0.06, 0.16, 0.10],
            [0.06, 0.18, 0.10],
        ],
        close: 0.55,
        thumb: [v(0.80, 0.58, 0.05), v(0.90, 0.42, 0.0), v(0.97, 0.24, 0.02)],
    };
    /// Paddling: flat, with nothing to let the water through.
    pub const PADDLE: Self = Self {
        fingers: [[0.06, 0.12, 0.06]; 4],
        close: 1.0,
        thumb: [
            v(0.90, 0.38, 0.18),
            v(0.98, 0.12, 0.12),
            v(0.99, 0.04, 0.08),
        ],
    };
    /// Round a bar, thumb over the fingers.
    pub const BAR: Self = Self {
        fingers: [
            [1.05, 1.20, 0.75],
            [1.10, 1.22, 0.75],
            [1.12, 1.22, 0.75],
            [1.15, 1.20, 0.75],
        ],
        close: 0.9,
        thumb: [
            v(0.55, 0.30, 0.78),
            v(0.62, -0.25, 0.74),
            v(0.40, -0.80, 0.42),
        ],
    };
    /// Round a handle, with the first finger straight along the side.
    pub const HANDLE: Self = Self {
        fingers: [
            [0.22, 0.22, 0.10],
            [1.00, 1.20, 0.70],
            [1.05, 1.20, 0.70],
            [1.08, 1.18, 0.70],
        ],
        close: 0.85,
        thumb: [
            v(0.62, 0.36, 0.70),
            v(0.92, 0.05, 0.38),
            v(0.98, -0.12, 0.10),
        ],
    };
    /// The same with that finger on the trigger.
    pub const TRIGGER: Self = Self {
        fingers: [
            [0.42, 0.85, 0.40],
            [1.00, 1.20, 0.70],
            [1.05, 1.20, 0.70],
            [1.08, 1.18, 0.70],
        ],
        ..Self::HANDLE
    };
    /// Under the front of a long gun: a cradle, thumb up one side and fingers up the other.
    pub const CRADLE: Self = Self {
        fingers: [
            [0.55, 0.80, 0.45],
            [0.60, 0.82, 0.45],
            [0.62, 0.82, 0.45],
            [0.62, 0.80, 0.45],
        ],
        close: 0.8,
        thumb: [
            v(0.48, 0.62, 0.62),
            v(0.42, 0.40, 0.82),
            v(0.40, 0.18, 0.90),
        ],
    };
    /// Fingertips and thumb together on something small.
    pub const PINCH: Self = Self {
        fingers: [
            [0.62, 0.72, 0.30],
            [0.66, 0.76, 0.32],
            [0.86, 0.95, 0.50],
            [0.98, 1.05, 0.60],
        ],
        close: 0.95,
        thumb: [
            v(0.70, 0.28, 0.66),
            v(0.90, -0.05, 0.42),
            v(0.96, -0.12, 0.25),
        ],
    };
    /// Over the fingers of the other hand.
    pub const OVER: Self = Self {
        fingers: [
            [0.75, 0.95, 0.50],
            [0.78, 0.95, 0.50],
            [0.80, 0.95, 0.50],
            [0.82, 0.95, 0.50],
        ],
        close: 1.0,
        thumb: [v(0.85, 0.42, 0.32), v(0.97, 0.12, 0.15), v(0.99, 0.0, 0.08)],
    };

    pub fn lerp(self, to: Self, w: f32) -> Self {
        let mix = |a: f32, b: f32| a + (b - a) * w;
        let mut s = self;
        for (a, b) in s
            .fingers
            .iter_mut()
            .flatten()
            .zip(to.fingers.iter().flatten())
        {
            *a = mix(*a, *b);
        }
        s.close = mix(s.close, to.close);
        for (a, b) in s.thumb.iter_mut().zip(to.thumb) {
            *a = a.lerp(b, w);
        }
        s
    }
}

/// What the rig says about one hand at rest.
#[derive(Clone, Debug)]
pub struct Hand {
    /// Which way the fingers point and the palm faces.
    pub fingers: Vec3,
    pub palm: Vec3,
    thumb: Vec3,
    /// How far each finger leans away from the middle one, about the palm.
    lean: [f32; 4],
    /// Directions of the thumb's first two bones; the last goes on like the second.
    bones: [Vec3; 2],
}

impl Hand {
    /// 0 for the left, 1 for the right.
    pub fn new(r: &Rig, i: usize) -> Self {
        use Bone::*;
        let first = first(i);
        let at = |k: usize| r.rest[first + k];
        let wrist = r.at([HandL, HandR][i]);
        // Index, middle, little finger: their first joints.
        let fingers = (at(6) - wrist).normalize();
        let thumb = across(at(3) - at(12), fingers, Vec3::NEG_Z);
        let palm = thumb.cross(fingers) * [-1.0, 1.0][i];
        let lean = |f: usize| {
            let d = at(3 * f + 4) - at(3 * f + 3);
            d.dot(thumb).atan2(d.dot(fingers))
        };
        let middle = lean(1);
        Self {
            fingers,
            palm,
            thumb,
            lean: [0, 1, 2, 3].map(|f| lean(f) - middle),
            bones: [0, 1].map(|k| (at(k + 1) - at(k)).normalize()),
        }
    }

    /// Turns the fingers of a hand turned by `hand`.
    pub fn show(&self, rot: &mut [Quat], i: usize, hand: Quat, shape: &Shape) {
        let first = first(i);
        // About this, fingers bend towards the palm.
        let hinge = self.fingers.cross(self.palm);
        // About the palm, away from the thumb.
        let aside = self.thumb.cross(self.fingers);
        for f in 0..4 {
            let base = hand * Quat::from_axis_angle(aside, self.lean[f] * shape.close * 0.85);
            // The finger's own hinge, square to where it points.
            let own = Quat::from_axis_angle(aside, -self.lean[f]) * hinge;
            let mut bend = 0.0;
            for j in 0..3 {
                bend += shape.fingers[f][j];
                rot[first + 3 * (f + 1) + j] = base * Quat::from_axis_angle(own, bend);
            }
        }
        let mut turn = Quat::IDENTITY;
        for j in 0..3 {
            let to = shape.thumb[j];
            let to = (self.fingers * to.x + self.thumb * to.y + self.palm * to.z).normalize();
            turn = Quat::from_rotation_arc(turn * self.bones[j.min(1)], to) * turn;
            rot[first + j] = hand * turn;
        }
    }
}

/// Place in `BONES` of a hand's first thumb bone. Its fifteen finger bones follow each other.
fn first(i: usize) -> usize {
    [Bone::Thumb1L, Bone::Thumb1R][i] as usize
}
