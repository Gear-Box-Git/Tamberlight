//! Where hands go on a hull or a rock that somebody floating holds on to: flat on it before the
//! shoulders, and one after the other when the person moves along.

use super::{Grip, Ground};
use glam::{DQuat, DVec3};

/// From the feet to between the shoulders, and out to each hand, for the body in `suit_pressure`.
const SHOULDERS: DVec3 = DVec3::new(0.0, 1.36, 0.0);
const ASIDE: f64 = 0.24;
/// Furthest a palm goes from there.
const REACH: f64 = 0.74;
/// A hand is moved once it is this far from where it would be best.
const STRIDE: f64 = 0.24;
/// Seconds it is on its way, and how far it comes off the surface.
const MOVE: f64 = 0.26;
const LIFT: f64 = 0.07;
/// From the palm's bones to the outside of a glove.
const GLOVE: f64 = 0.012;

#[derive(Clone, Copy, Debug)]
struct Hand {
    from: DVec3,
    to: DVec3,
    normal: DVec3,
    /// How far it has got, 0 to 1.
    way: f64,
}

/// What both hands hold, in the space of `AnimInput::pos`.
#[derive(Clone, Debug, Default)]
pub struct Hold([Option<Hand>; 2]);

impl Hold {
    pub fn clear(&mut self) {
        self.0 = [None; 2];
    }

    /// The person moved to other floor: `turn` and then `by` take old places to new ones.
    pub fn rebase(&mut self, turn: DQuat, by: DVec3) {
        for h in self.0.iter_mut().flatten() {
            (h.from, h.to, h.normal) = (turn * h.from + by, turn * h.to + by, turn * h.normal);
        }
    }

    /// Both grips from the person's own axes, for somebody whose feet are at `pos`.
    pub fn step(&mut self, pos: DVec3, rot: DQuat, feel: Ground, dt: f32) -> [Option<Grip>; 2] {
        let middle = pos + rot * SHOULDERS;
        let Some(into) = self.towards(middle, rot, feel) else {
            self.clear();
            return [None; 2];
        };
        let best = [-1.0, 1.0].map(|side| {
            let shoulder = middle + rot * DVec3::X * side * ASIDE;
            let hit = feel(shoulder, into * REACH).filter(|(at, _)| at.distance(shoulder) < REACH);
            hit.map(|(at, normal)| (at + normal * GLOVE, normal))
        });
        for i in 0..2 {
            let still = self.0[1 - i].is_none_or(|h| h.way >= 1.0);
            let far = |h: &Hand, to: DVec3| h.to.distance(to);
            let other = match (self.0[1 - i], best[1 - i]) {
                (Some(h), Some((to, _))) => far(&h, to),
                _ => 0.0,
            };
            match (&mut self.0[i], best[i]) {
                (held, None) => *held = None,
                (held @ None, Some((to, normal))) => {
                    *held = Some(Hand {
                        from: to,
                        to,
                        normal,
                        way: 1.0,
                    })
                }
                (Some(h), Some((to, normal))) => {
                    h.way = (h.way + f64::from(dt) / MOVE).min(1.0);
                    let off = far(h, to);
                    // The hand that is further behind goes first. Pulled out of reach, both go.
                    if h.way >= 1.0 && (off > STRIDE && still && off >= other || off > 2.5 * STRIDE)
                    {
                        // It lands ahead, so that it lasts longer.
                        let ahead = (to - h.to) * 0.6;
                        let to = feel(to + ahead + normal * 0.2, normal * -0.4)
                            .map_or(to, |(at, n)| at + n * GLOVE);
                        *h = Hand {
                            from: h.to,
                            to,
                            normal,
                            way: 0.0,
                        };
                    }
                }
            }
        }
        let back = rot.inverse();
        self.0.map(|h| {
            let h = h?;
            let t = h.way * h.way * (3.0 - 2.0 * h.way);
            let at = h.from.lerp(h.to, t) + h.normal * LIFT * (std::f64::consts::PI * h.way).sin();
            // Fingers up along the surface, as far as it allows.
            let up = (rot * DVec3::new(0.0, 1.0, -0.35)).reject_from(h.normal);
            let fingers = up.try_normalize()?;
            Some(Grip {
                pos: (back * (at - pos)).as_vec3(),
                fingers: (back * fingers).as_vec3(),
                palm: (back * -h.normal).as_vec3(),
            })
        })
    }

    /// The way to the surface, unless it is behind their back.
    fn towards(&self, middle: DVec3, rot: DQuat, feel: Ground) -> Option<DVec3> {
        let known = self.0.iter().flatten().map(|h| -h.normal).next();
        let ways = [
            (0.0, 0.0),
            (0.0, 0.8),
            (0.0, -0.8),
            (0.8, 0.0),
            (-0.8, 0.0),
            (0.0, 1.5),
            (0.0, -1.5),
            (1.4, 0.0),
            (-1.4, 0.0),
        ];
        let ways = ways.map(|(yaw, pitch): (f64, f64)| {
            rot * DQuat::from_rotation_y(yaw) * DQuat::from_rotation_x(pitch) * DVec3::NEG_Z
        });
        let hits = known.into_iter().chain(ways).filter_map(|way| {
            let (at, normal) = feel(middle, way * 1.1)?;
            Some((at.distance(middle), -normal))
        });
        let (_, into) = hits.min_by(|a, b| a.0.total_cmp(&b.0))?;
        (into.dot(rot * DVec3::NEG_Z) > -0.4).then_some(into)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A flat hull in front, at z = -0.5.
    fn wall(from: DVec3, delta: DVec3) -> Option<(DVec3, DVec3)> {
        let t = (-0.5 - from.z) / delta.z;
        (0.0..=1.0)
            .contains(&t)
            .then(|| (from + delta * t, DVec3::Z))
    }

    #[test]
    fn hands_lie_flat_and_stay_put_until_they_step_in_turn() {
        let mut hold = Hold::default();
        let mut pos = DVec3::ZERO;
        let mut moved = [0, 0];
        for _ in 0..600 {
            let was = hold.0;
            pos.y += 0.6 / 60.0;
            let grips = hold.step(pos, DQuat::IDENTITY, &wall, 1.0 / 60.0);
            let mut in_the_air = 0;
            for i in 0..2 {
                let (g, h) = (grips[i].expect("in reach"), hold.0[i].unwrap());
                let at = pos + g.pos.as_dvec3();
                assert!(
                    at.z > -0.5 && at.z < -0.4 && g.palm.dot(glam::Vec3::NEG_Z) > 0.99,
                    "{g:?}"
                );
                assert!(
                    at.distance(pos + SHOULDERS) < 0.95,
                    "stretched to {at} from {pos}"
                );
                in_the_air += u32::from(h.way < 1.0);
                if let Some(old) = was[i].filter(|_| h.way == 1.0) {
                    assert!(old.to == h.to, "slides");
                }
                moved[i] += u32::from(h.way == 0.0);
            }
            assert!(in_the_air < 2, "lets go with both hands");
        }
        assert!(moved[0] > 5 && moved[0].abs_diff(moved[1]) < 2, "{moved:?}");
        // Nothing near, or only behind them.
        assert!(hold.step(DVec3::Z * 9.0, DQuat::IDENTITY, &wall, 0.1) == [None; 2]);
        assert!(
            hold.step(
                DVec3::ZERO,
                DQuat::from_rotation_y(std::f64::consts::PI),
                &wall,
                0.1
            ) == [None; 2]
        );
    }
}
