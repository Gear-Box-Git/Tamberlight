//! The outline of the left forearm in whatever is worn on it, armour and all, for what is strapped round it.
//!
//! Outlines are pulled tight, as a strap pulls: no hollows. A place on one is a share of the way from elbow to
//! wrist and one of `SPOKES` directions, round from the front by way of the person's left.

use super::ik::across;
use super::rig::{Bone, Rig};
use super::shell::Shell;
use glam::{Quat, Vec2, Vec3};
use std::array;
use std::f32::consts::TAU;

pub const SPOKES: usize = 48;
const ROWS: usize = 5;
/// First and last row, as shares of the way to the wrist: the length of the slate's cradle.
const ROW_ENDS: [f32; 2] = [0.16, 0.76];
/// Where the cradle's straps go round, each way from its middle, and half their width, metres.
pub const STRAP_AT: f32 = 0.056;
const STRAP_HALF: f32 = 0.0125;
/// Half the depth of the cradle's middle, where its wings hang, and how long those are.
const WING_AT: f32 = 0.023;
const WING_LONG: f32 = 0.042;
/// The wings press this far into what they lie on.
const WING_IN: f32 = 0.002;
/// They turn this far at most.
const WING_MOST: f32 = 1.25;

type Round = [f32; SPOKES];

#[derive(Clone, Debug, PartialEq)]
pub struct Sleeve {
    rows: [Round; ROWS],
    straps: [Round; 2],
    /// How much the cloth under each strap follows the upper arm and the hand, for the strap to move with it.
    pulls: [[Vec2; SPOKES]; 2],
    /// Metres from elbow to wrist.
    long: f32,
    /// At rest: to the wrist, to the front and to the left.
    axes: [Vec3; 3],
}

/// Where the cradle lies: the middle of its underside, its axes, and how far down its two wings turn,
/// the one on the far side first.
#[derive(Clone, Copy, Debug)]
pub struct Seat {
    pub middle: Vec3,
    pub along: Vec3,
    pub up: Vec3,
    pub wings: [f32; 2],
}

fn way(k: usize) -> Vec2 {
    Vec2::from_angle(TAU * k as f32 / SPOKES as f32)
}

fn row_at(i: usize) -> f32 {
    ROW_ENDS[0] + (ROW_ENDS[1] - ROW_ENDS[0]) * i as f32 / (ROWS - 1) as f32
}

/// How far a strap pulled tight lies from the middle each way round, from how far things reach each way.
fn tight(reach: &Round, usual: f32) -> Round {
    if reach.iter().all(|r| *r <= 0.0) {
        return [usual; SPOKES];
    }
    array::from_fn(|k| {
        (0..SPOKES)
            .map(|f| (reach[f], way((k + SPOKES - f) % SPOKES).x))
            .filter(|(_, c)| *c > 0.1)
            .map(|(r, c)| r.max(0.0) / c)
            .fold(f32::MAX, f32::min)
    })
}

impl Sleeve {
    /// From points on everything worn there, at rest, with the joints where they are at rest. Each comes with how much
    /// it follows the upper arm and the hand.
    pub fn new(elbow: Vec3, wrist: Vec3, points: impl Iterator<Item = (Vec3, Vec2)>) -> Self {
        let long = elbow.distance(wrist);
        let axis = (wrist - elbow) / long;
        let front = across(Vec3::NEG_Z, axis, Vec3::NEG_Y);
        let left = axis.cross(front);
        // The same way round as a person's left, whichever way the arm hangs.
        let left = if left.dot(Vec3::NEG_X) < 0.0 { -left } else { left };
        let (mut rows, mut straps): ([Round; ROWS], [Round; 2]) = ([[0.0; SPOKES]; ROWS], [[0.0; SPOKES]; 2]);
        let step = (ROW_ENDS[1] - ROW_ENDS[0]) / (ROWS - 1) as f32;
        let middle = (ROW_ENDS[0] + ROW_ENDS[1]) * 0.5 * long;
        let mut pulls = [[Vec2::ZERO; SPOKES]; 2];
        let ways: [Vec2; SPOKES] = array::from_fn(way);
        for (p, pull) in points {
            let v = p - elbow;
            let at = v.dot(axis);
            let flat = Vec2::new(v.dot(front), v.dot(left));
            let row = (0..ROWS).find(|&i| (at / long - row_at(i)).abs() < step * 0.5);
            let strap = (0..2).find(|&i| (at - middle - [-STRAP_AT, STRAP_AT][i]).abs() < STRAP_HALF);
            if row.is_none() && strap.is_none() {
                continue;
            }
            for (k, way) in ways.iter().enumerate() {
                let r = flat.dot(*way);
                if let Some(i) = row {
                    rows[i][k] = rows[i][k].max(r);
                }
                if let Some(i) = strap.filter(|&i| r > straps[i][k]) {
                    (straps[i][k], pulls[i][k]) = (r, pull);
                }
            }
        }
        // A strap is one piece: no part of it is pulled much otherwise than what is beside it.
        for ring in &mut pulls {
            for _ in 0..6 {
                let was = *ring;
                *ring = array::from_fn(|k| (was[(k + SPOKES - 1) % SPOKES] + was[k] * 2.0 + was[(k + 1) % SPOKES]) * 0.25);
            }
        }
        Self {
            rows: rows.map(|r| tight(&r, 0.05)),
            pulls,
            straps: straps.map(|r| tight(&r, 0.05)),
            long,
            axes: [axis, front, left],
        }
    }

    /// For someone nobody has measured.
    pub fn usual(rig: &Rig, shell: &Shell) -> Self {
        let (elbow, wrist) = (rig.at(Bone::LowerArmL), rig.at(Bone::HandL));
        let mut s = Self::new(elbow, wrist, std::iter::empty());
        let round = |t: f32| -> Round {
            let out = |k: usize| s.axes[1] * way(k).x + s.axes[2] * way(k).y;
            let on: [Vec2; SPOKES] = array::from_fn(|k| way(k) * shell.radius(rig, t, out(k)));
            tight(&array::from_fn(|f| on.iter().map(|p| p.dot(way(f))).fold(0.0, f32::max)), 0.05)
        };
        let middle = (ROW_ENDS[0] + ROW_ENDS[1]) * 0.5;
        let (rows, straps) = (
            array::from_fn(|i| round(row_at(i))),
            [-STRAP_AT, STRAP_AT].map(|x| round(middle + x / s.long)),
        );
        (s.rows, s.straps) = (rows, straps);
        s
    }

    /// The two straps, elbow's first: points round the middle of each, from the elbow, at rest.
    pub fn straps(&self) -> [[Vec3; SPOKES]; 2] {
        let middle = (ROW_ENDS[0] + ROW_ENDS[1]) * 0.5 * self.long;
        array::from_fn(|i| {
            array::from_fn(|k| {
                let v = way(k) * self.straps[i][k];
                self.axes[0] * (middle + [-STRAP_AT, STRAP_AT][i]) + self.axes[1] * v.x + self.axes[2] * v.y
            })
        })
    }

    /// How much each of those points follows the upper arm and the hand. The rest is the forearm's.
    pub fn pulls(&self) -> &[[Vec2; SPOKES]; 2] {
        &self.pulls
    }

    /// Where the cradle lies on the side that faces `up`, in the pose that puts the elbow and wrist here and turns
    /// the arm by `turn` from rest.
    pub fn seat(&self, elbow: Vec3, wrist: Vec3, turn: Quat, up: Vec3) -> Seat {
        let axis = (wrist - elbow).normalize_or(Vec3::NEG_Y);
        let up = across(up, axis, Vec3::Y);
        let front = axis.cross(up);
        // Every outline with `up` at the top: x to the front, y up.
        let (a, b) = (turn * self.axes[1], turn * self.axes[2]);
        let (a, b) = (Vec2::new(a.dot(front), a.dot(up)), Vec2::new(b.dot(front), b.dot(up)));
        let seen = |i: usize, k: usize| (a * way(k).x + b * way(k).y) * self.rows[i][k];
        let high: [f32; ROWS] = array::from_fn(|i| {
            let under = (0..SPOKES).map(|k| seen(i, k)).filter(|p| p.x.abs() < WING_AT + 0.003);
            under.map(|p| p.y).fold(0.0, f32::max)
        });
        // Flat from end to end, on the highest thing in between.
        let line = |i: usize| high[0] + (high[ROWS - 1] - high[0]) * i as f32 / (ROWS - 1) as f32;
        let raise = (0..ROWS).map(|i| high[i] - line(i)).fold(0.0, f32::max);
        let at = |i: usize| elbow + axis * (row_at(i) * self.long) + up * (line(i) + raise);
        let (from, to) = (at(0), at(ROWS - 1));
        let along = (to - from).normalize_or(axis);
        let wings = [-1.0, 1.0].map(|side| {
            let mut most = WING_MOST;
            for i in 0..ROWS {
                for k in 0..SPOKES {
                    let p = seen(i, k);
                    let q = Vec2::new(p.x * side - WING_AT, p.y - line(i) - raise);
                    let far = q.length();
                    if q.x > 0.0 && far < WING_LONG + 0.006 && far > WING_IN {
                        most = most.min((WING_IN / far).asin() - q.y.atan2(q.x));
                    }
                }
            }
            most.max(-0.2)
        });
        Seat {
            middle: from.lerp(to, 0.5),
            along,
            up: across(up, along, Vec3::Y),
            wings,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const LONG: f32 = 0.26;

    /// A sleeve 10 cm across, with a guard 1 cm thick on the left of it over half its length.
    fn sleeve() -> Sleeve {
        let points = (0..=130).flat_map(|i| {
            (0..720).map(move |a| {
                let (y, a) = (i as f32 * 0.002, a as f32 * TAU / 720.0);
                let guard = y > 0.13 && (a - TAU / 4.0).abs() < 0.6;
                let r = if guard { 0.06 } else { 0.05 };
                let hand = ((y - 0.13) / 0.13).max(0.0);
                (Vec3::new(-a.sin() * r, -y, -a.cos() * r), Vec2::new(0.0, hand))
            })
        });
        Sleeve::new(Vec3::ZERO, Vec3::NEG_Y * LONG, points)
    }

    #[test]
    fn straps_lie_on_what_is_worn_and_span_its_hollows() {
        let s = sleeve();
        let [upper, lower] = s.straps();
        let out = |p: Vec3| Vec2::new(p.x, p.z).length();
        assert!(upper.iter().all(|p| (out(*p) - 0.05).abs() < 0.0003), "{upper:?}");
        // On the guard's middle, on the bare sleeve across from it, and straight from its edge in between.
        let at = |k: usize| out(lower[k]);
        assert!((at(SPOKES / 4) - 0.06).abs() < 0.0003);
        assert!((at(SPOKES * 3 / 4) - 0.05).abs() < 0.0003);
        let beside = SPOKES / 4 + 6;
        assert!(at(beside) > 0.0515 && at(beside) < 0.06, "{}", at(beside));
        assert!(s.pulls()[0].iter().all(|p| p.y < 0.01) && s.pulls()[1].iter().all(|p| p.y > 0.05));
    }

    #[test]
    fn the_cradle_rests_on_the_sleeve_and_moves_smoothly_round_it() {
        let s = sleeve();
        let wrist = Vec3::NEG_Y * LONG;
        let mut last: Option<Seat> = None;
        for i in 0..=720 {
            let a = i as f32 * TAU / 720.0;
            let seat = s.seat(Vec3::ZERO, wrist, Quat::IDENTITY, Vec3::new(-a.sin(), 0.0, -a.cos()));
            let high = Vec2::new(seat.middle.x, seat.middle.z).length();
            assert!((0.0499..0.0615).contains(&high), "{a}: {high}");
            assert!(seat.wings.iter().all(|w| (0.0..=WING_MOST).contains(w)), "{a}: {:?}", seat.wings);
            if let Some(l) = last {
                assert!(l.middle.distance(seat.middle) < 0.003, "{a}: jumps");
                for (x, y) in l.wings.iter().zip(seat.wings) {
                    assert!((x - y).abs() < 0.12, "{a}: a wing jumps from {x} to {y}");
                }
            }
            last = Some(seat);
        }
    }
}
