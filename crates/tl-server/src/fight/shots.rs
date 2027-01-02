//! Bullets, beams and thrown things in flight, and which part of whom they meet.

use super::fighter::Fighter;
use crate::game::copies::parted;
use glam::{DQuat, DVec3};
use std::collections::{BTreeMap, HashMap};
use tl_core::{AccountId, EntityId, FrameId, Pose, Tick, TICK_DT};
use tl_gear::{
    armour::{BodyPart, Side, Spot},
    catalogue::Energy,
    gun::Round,
    thrown::Flying,
};
use tl_sim::Around;

pub struct Bullet {
    pub by: AccountId,
    pub frame: FrameId,
    pub pos: DVec3,
    pub vel: DVec3,
    pub far: f64,
    pub most: f64,
    /// Ticks in the past that the shooter was looking at.
    pub late: u64,
    pub damage: f64,
    pub pierce: f64,
    pub energy: Energy,
    pub round: Round,
    /// Full damage to here, and half from there.
    pub near: f64,
    pub half: f64,
}

impl Bullet {
    /// How far it flies in a tick.
    pub fn along(&self) -> DVec3 {
        (self.vel * TICK_DT).clamp_length_max(self.most - self.far)
    }
}

pub struct Tossed {
    pub id: u64,
    pub by: AccountId,
    pub kind: String,
    pub frame: FrameId,
    pub fly: Flying,
    /// Out of the surface it touched first.
    pub on: DVec3,
}

/// Nearest approach of a line to an upright rod: part along the line, and the squared gap.
fn rod(from: DVec3, along: DVec3, low: DVec3, high: DVec3) -> (f64, f64) {
    let (u, v, w) = (along, high - low, from - low);
    let (a, b, c, d, e) = (u.dot(u), u.dot(v), v.dot(v), u.dot(w), v.dot(w));
    let det = a * c - b * b;
    let mut s = if det > 1e-12 { ((b * e - c * d) / det).clamp(0.0, 1.0) } else { 0.0 };
    let t = if c > 1e-12 { ((b * s + e) / c).clamp(0.0, 1.0) } else { 0.0 };
    if a > 1e-12 {
        s = ((b * t - d) / a).clamp(0.0, 1.0);
    }
    (s, (from + u * s).distance_squared(low + v * t))
}

/// Where a line first touches someone standing, crouched, seated or lying, with their feet at the
/// origin, -Z ahead and +Y up. Returns how far along, and where.
pub fn body_hit(from: DVec3, along: DVec3, height: f64, lying: bool) -> Option<(f64, Spot)> {
    // Someone on the ground lies on their back, head away from where they faced.
    let flat = |v: DVec3| if lying { DVec3::new(v.x, v.z, -v.y) } else { v };
    let (from, along) = (flat(from) + if lying { DVec3::Z * 0.15 } else { DVec3::ZERO }, flat(along));
    let h = if lying { 1.8 } else { height };
    let y = |part: f64| DVec3::Y * (h * part);
    let side = |x: f64| DVec3::X * x;
    let rods = [
        (BodyPart::Head, y(0.92), y(0.925), 0.125),
        (BodyPart::Chest, y(0.56), y(0.76), 0.19),
        (BodyPart::LeftArm, y(0.50) - side(0.27), y(0.78) - side(0.24), 0.065),
        (BodyPart::RightArm, y(0.50) + side(0.27), y(0.78) + side(0.24), 0.065),
        (BodyPart::LeftLeg, y(0.03) - side(0.10), y(0.50) - side(0.10), 0.09),
        (BodyPart::RightLeg, y(0.03) + side(0.10), y(0.50) + side(0.10), 0.09),
    ];
    let long = along.length().max(1e-9);
    let met = rods.into_iter().filter_map(|(part, low, high, r)| {
        let (s, gap) = rod(from, along, low, high);
        // Back from the nearest approach to the skin.
        (gap <= r * r).then(|| (part, (s - (r * r - gap).sqrt() / long).max(0.0)))
    });
    let (part, s) = met.min_by(|a, b| a.1.total_cmp(&b.1))?;
    let at = from + along * s;
    let way = along / long;
    let across = if way.x.abs() > way.z.abs() { if way.x > 0.0 { Side::Left } else { Side::Right } } else if way.z > 0.0 { Side::Front } else { Side::Back };
    let tip = match part {
        BodyPart::LeftLeg | BodyPart::RightLeg => at.y < h * 0.07,
        BodyPart::LeftArm | BodyPart::RightArm => at.y < h * 0.53,
        _ => false,
    };
    Some((s, Spot { part, side: across, tip }))
}

/// Nobody is touched by a line that passes further than this from their feet, metres.
const ARM: f64 = 2.5;

/// Meets a line with one fighter as they were at `when`.
fn meets(around: &Around, f: &Fighter, when: Tick, frame: FrameId, from: DVec3, along: DVec3) -> Option<(f64, Spot)> {
    let foot = f.at(when);
    let pose = around.pose_in(&foot.pose(), frame)?;
    let inv = pose.rot.inverse();
    let height = if f.seated { 1.35 } else { foot.height };
    body_hit(inv * (from - pose.pos), inv * along, height, !f.body.is_up() && !f.seated)
}

/// Where everybody stood, worked out once for all the shots of a tick that ask about the same
/// moment and frame.
#[derive(Default)]
pub struct Stood(HashMap<(FrameId, Tick), Vec<(AccountId, DVec3)>>);

impl Stood {
    /// The first person on a line.
    #[allow(clippy::too_many_arguments)]
    pub fn first(
        &mut self,
        around: &Around,
        all: &BTreeMap<AccountId, Fighter>,
        but: AccountId,
        when: Tick,
        frame: FrameId,
        from: DVec3,
        along: DVec3,
    ) -> Option<(f64, AccountId, Spot)> {
        let stood = self.0.entry((frame, when)).or_insert_with(|| {
            let feet = |f: &Fighter| {
                let foot = f.at(when);
                around.pose_in(&Pose { frame: foot.frame, pos: foot.pos, rot: DQuat::IDENTITY }, frame).map(|p| p.pos)
            };
            all.iter().filter_map(|(who, f)| Some((*who, feet(f)?))).collect()
        });
        let part = 1.0 / along.length_squared().max(1e-9);
        let near = stood.iter().filter(|(_, at)| {
            let to = *at - from;
            (to - along * (to.dot(along) * part).clamp(0.0, 1.0)).length_squared() < ARM * ARM
        });
        let copy = all.get(&but).and_then(|f| f.copy);
        let met = near.filter(|(who, _)| *who != but).filter_map(|(who, _)| {
            let f = all.get(who).filter(|f| !f.body.is_dead() && !parted(f.copy, copy))?;
            meets(around, f, when, frame, from, along).map(|(s, spot)| (s, *who, spot))
        });
        met.min_by(|a, b| a.0.total_cmp(&b.0))
    }
}

/// The first animal on a line, and how far along.
pub(super) fn first_beast(around: &Around, all: &[super::Beast], frame: FrameId, from: DVec3, along: DVec3) -> Option<(f64, EntityId)> {
    let long = along.length().max(1e-9);
    let met = all.iter().filter_map(|b| {
        let pose = around.pose_in(&b.pose, frame)?;
        let size = b.shape.iter().map(|(a, c, r)| a.length().max(c.length()) + r).fold(0.0, f64::max);
        if (pose.pos - from).length() > size + long {
            return None;
        }
        let inv = pose.rot.inverse();
        let (from, along) = (inv * (from - pose.pos), inv * along);
        let first = b.shape.iter().filter_map(|(low, high, r)| {
            let (s, gap) = rod(from, along, *low, *high);
            (gap <= r * r).then(|| (s - (r * r - gap).sqrt() / long).max(0.0))
        });
        Some((first.min_by(f64::total_cmp)?, b.id))
    });
    met.min_by(|a, b| a.0.total_cmp(&b.0))
}

/// Something lying in the world that belongs to nobody alive.
#[derive(Clone)]
pub struct Remains {
    pub entity: EntityId,
    pub owner: AccountId,
    pub name: String,
    pub pose: Pose,
    /// The ship it lies in, if any: ship numbers change from run to run.
    pub since: i64,
    /// Tells apart what one person put down in the same second. 0 for those who died.
    pub nth: u64,
    /// Left by one of the computer's people: not saved, and cleared away after a while.
    pub npc: bool,
    pub pack: super::fighter::Pack,
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hit(from: DVec3, to: DVec3) -> Option<Spot> {
        body_hit(from, to - from, 1.8, false).map(|(_, s)| s)
    }

    #[test]
    fn each_part_is_where_it_looks_and_sides_follow_the_shot() {
        let ahead = |x: f64, y: f64| hit(DVec3::new(x, y, -10.0), DVec3::new(x, y, 10.0));
        use BodyPart::*;
        for (x, y, part) in [(0.0, 1.66, Head), (0.0, 1.2, Chest), (-0.26, 1.15, LeftArm), (0.26, 1.15, RightArm), (-0.1, 0.5, LeftLeg), (0.1, 0.5, RightLeg)] {
            let s = ahead(x, y).unwrap_or_else(|| panic!("missed {part:?}"));
            assert_eq!((s.part, s.side), (part, Side::Front));
        }
        assert!(ahead(0.5, 1.2).is_none() && ahead(0.0, 1.95).is_none());
        assert_eq!(hit(DVec3::new(0.0, 1.2, 9.0), DVec3::new(0.0, 1.2, -9.0)).unwrap().side, Side::Back);
        // From their left, the left arm is in the way of the chest.
        let left = hit(DVec3::new(-9.0, 1.2, 0.0), DVec3::new(9.0, 1.2, 0.0)).unwrap();
        assert_eq!((left.part, left.side), (LeftArm, Side::Left));
        assert!(ahead(0.1, 0.06).unwrap().tip && !ahead(0.1, 0.5).unwrap().tip);
    }

    #[test]
    fn someone_lying_down_is_hit_low_and_missed_high() {
        let over = |y: f64| body_hit(DVec3::new(-5.0, y, 1.2), DVec3::X * 10.0, 1.8, true);
        assert!(over(1.2).is_none());
        assert!(over(0.15).is_some());
        let head = body_hit(DVec3::new(-5.0, 0.15, 1.66), DVec3::X * 10.0, 1.8, true).unwrap().1;
        assert_eq!(head.part, BodyPart::Head);
    }
}
