//! Limb maths. A limb is two bones with one hinge; `frame` fixes a bone's direction and its hinge.

use glam::{Mat3, Quat, Vec3};

pub fn smooth(t: f32) -> f32 {
    let t = t.clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

/// Like `smooth`, with a gentler start and stop.
pub fn gentle(t: f32) -> f32 {
    let t = t.clamp(0.0, 1.0);
    t * t * t * (t * (t * 6.0 - 15.0) + 10.0)
}

pub fn ramp(from: f32, to: f32, x: f32) -> f32 {
    smooth((x - from) / (to - from))
}

/// Part of the way to a target that a value with time constant `tau` covers in `dt`.
pub fn ease(tau: f32, dt: f32) -> f32 {
    1.0 - (-dt / tau).exp()
}

/// `v` with its part along `n` taken out, unit length; `or` where nothing is left.
pub fn across(v: Vec3, n: Vec3, or: Vec3) -> Vec3 {
    let flat = v - n * v.dot(n);
    if flat.length_squared() > 1e-8 {
        flat.normalize()
    } else {
        (or - n * or.dot(n))
            .try_normalize()
            .unwrap_or_else(|| n.any_orthonormal_vector())
    }
}

/// Axes of a bone pointing along `dir` that hinges about `hinge`.
fn frame(dir: Vec3, hinge: Vec3) -> Mat3 {
    let d = dir.normalize_or(Vec3::NEG_Y);
    let h = across(hinge, d, Vec3::X);
    Mat3::from_cols(h, d, h.cross(d))
}

/// Turn that takes a bone from its rest direction and hinge to new ones.
pub fn aim(rest_dir: Vec3, rest_hinge: Vec3, dir: Vec3, hinge: Vec3) -> Quat {
    Quat::from_mat3(&(frame(dir, hinge) * frame(rest_dir, rest_hinge).transpose())).normalize()
}

/// Directions of the two bones and the hinge that put the limb's end at `target`, or as near as it
/// reaches. The middle joint points to `pole`. Bending is always a positive turn about the hinge.
pub fn two_bone(root: Vec3, target: Vec3, pole: Vec3, a: f32, b: f32) -> (Vec3, Vec3, Vec3) {
    let to = target - root;
    let dir = to.normalize_or(Vec3::NEG_Y);
    let d = to
        .length()
        .clamp((a - b).abs() * 1.05 + 0.02, (a + b) * 0.9995);
    let pole = across(pole, dir, Vec3::NEG_Z);
    let hinge = pole.cross(dir);
    let along = (a * a + d * d - b * b) / (2.0 * d);
    let out = (a * a - along * along).max(0.0).sqrt();
    let joint = dir * along + pole * out;
    (joint / a, (dir * d - joint) / b, hinge)
}
