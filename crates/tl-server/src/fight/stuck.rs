//! What a thrown thing leaves behind: a lump or a plug of foam, or a light stuck to a wall.

use super::Fight;
use glam::{DQuat, DVec3};
use tl_core::{msg::EntityKind, AccountId, EntityId, FrameId, Pose, Tick, TICK_HZ};
use tl_sim::{
    place::{box_block, Block},
    Around,
};

/// How thick a plug in a doorway is, metres.
const THICK: f64 = 0.5;
/// Foam with nothing to fill, when the most it could close is 3.2 square metres.
const LUMP: DVec3 = DVec3::new(1.5, 1.0, 1.2);
/// So nobody can wall up a town: how long foam lasts, and how many of each one person may have.
const FOAM_LASTS_S: f64 = 180.0;
const MOST_FOAM: usize = 3;
const MOST_LIGHTS: usize = 8;
/// Foam that people will not get out of the way of never sets.
const WAITS_S: f64 = 8.0;

pub struct Stuck {
    pub id: EntityId,
    pub by: AccountId,
    pub kind: String,
    /// The middle of the underside, with +Y out of the surface it is on.
    pub pose: Pose,
    /// Zero for a light.
    pub size: DVec3,
    /// Damage it can still take.
    pub left: f64,
    pub until: Tick,
}

/// Foam that is still growing.
pub struct Growing {
    pub stuck: Stuck,
    pub sets: Tick,
}

impl Stuck {
    pub fn kind(&self) -> EntityKind {
        EntityKind::Stuck { kind: self.kind.clone(), size: self.size.as_vec3().to_array() }
    }

    pub fn solid(&self) -> Option<Block> {
        (self.size.min_element() > 0.0).then(|| box_block(&self.pose, self.size))
    }

    /// Whether a point is in the foam or within `reach` of it.
    fn near(&self, frame: FrameId, p: DVec3, reach: f64) -> bool {
        self.pose.frame == frame && self.solid().is_some_and(|b| (b.rot.inverse() * (p - b.at)).abs().cmple(b.half + reach).all())
    }
}

/// The shape foam takes where it lands: right across an opening of up to `most` square metres if it
/// is in one, else a lump on the surface.
pub fn foam_shape(around: &Around, frame: FrameId, at: DVec3, normal: DVec3, most: f64) -> (Pose, DVec3) {
    let up = -around.weight(frame, at).normalize_or(DVec3::NEG_Y);
    let from = at + normal * 0.25;
    let reach = |way: DVec3| around.struck(frame, from, way * 4.0).map(|s| (s.part * 4.0, s.normal));
    let gap = |way: DVec3| Some(reach(way)?.0 + reach(-way)?.0);
    let level = |v: DVec3| (v - up * v.dot(up)).try_normalize();
    let plug = || {
        let (above, below) = (reach(up)?.0, reach(-up)?.0);
        let first = up.any_orthonormal_vector();
        let ways = (0..12).map(|i| DQuat::from_axis_angle(up, f64::from(i) * std::f64::consts::PI / 12.0) * first);
        let (_, way) = ways.filter_map(|w| Some((gap(w)?, w))).min_by(|a, b| a.0.total_cmp(&b.0))?;
        // Square to the side of the opening.
        let way = level(reach(way)?.1)?;
        let (right, left) = (reach(way)?.0, reach(-way)?.0);
        let (wide, high) = (right + left, above + below);
        let pos = from + way * ((right - left) * 0.5) - up * (below + 0.02);
        let rot = DQuat::from_mat3(&glam::DMat3::from_cols(way, up, way.cross(up)));
        (wide * high <= most).then_some((Pose { frame, pos, rot }, DVec3::new(wide + 0.1, high + 0.04, THICK)))
    };
    plug().unwrap_or_else(|| {
        let pos = at - normal * 0.05;
        (Pose { frame, pos, rot: DQuat::from_rotation_arc(DVec3::Y, normal) }, LUMP * (most / 3.2).sqrt())
    })
}

impl Fight {
    /// Everything foam has made solid.
    pub fn solid(&self) -> impl Iterator<Item = (FrameId, Block)> + '_ {
        self.stuck.iter().filter_map(|s| Some((s.pose.frame, s.solid()?)))
    }

    pub(super) fn stick(&mut self, s: Stuck) {
        let most = if s.size == DVec3::ZERO { MOST_LIGHTS } else { MOST_FOAM };
        let same = |x: &&Stuck| x.by == s.by && x.kind == s.kind;
        if self.stuck.iter().filter(same).count() >= most {
            let oldest = self.stuck.iter().find(same).map(|x| x.id);
            self.stuck.retain(|x| Some(x.id) != oldest);
        }
        self.stuck.push(s);
    }

    /// Foam sets once nobody is in it. What has lost its wall, its ship or its time goes.
    pub(super) fn set_foam(&mut self, around: &Around, tick: Tick) {
        for g in std::mem::take(&mut self.growing) {
            let inside = |f: &super::Fighter| around.pose_in(&Pose { pos: f.foot.centre(), ..f.foot.pose() }, g.stuck.pose.frame).is_some_and(|p| g.stuck.near(p.frame, p.pos, 0.4));
            if tick < g.sets || self.fighters.values().any(inside) {
                if tick.0 < g.sets.0 + (WAITS_S * f64::from(TICK_HZ)) as u64 {
                    self.growing.push(g);
                }
                continue;
            }
            let until = Tick(tick.0 + (FOAM_LASTS_S * f64::from(TICK_HZ)) as u64);
            self.stick(Stuck { until, ..g.stuck });
        }
        self.stuck.retain(|s| {
            let ship_here = !matches!(s.pose.frame, FrameId::Interior(ship) if !around.ships.iter().any(|x| x.id == ship));
            // A light goes with the door or the ship it was on, now and then checked.
            let held = s.size != DVec3::ZERO || !(tick.0 + s.id.0).is_multiple_of(15) || around.struck(s.pose.frame, s.pose.pos + s.pose.up() * 0.05, s.pose.up() * -0.15).is_some();
            s.left > 0.0 && tick < s.until && ship_here && held
        });
    }

    /// Something struck here, which may be foam.
    pub(super) fn wear_foam(&mut self, frame: FrameId, at: DVec3, reach: f64, damage: f64) {
        for s in self.stuck.iter_mut().filter(|s| s.near(frame, at, reach)) {
            s.left -= damage;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tl_sim::AllDoors;
    use tl_world::World;

    #[test]
    fn foam_fills_a_doorway_but_only_lumps_up_in_a_wide_one() {
        let (world, doors) = (World::tamber(), AllDoors(Vec::new(), Vec::new(), Vec::new(), Default::default()));
        let frame = FrameId::System;
        let block = |at, half| (frame, Block { at, half, rot: DQuat::IDENTITY, point: None });
        for (wide, plugs) in [(1.4, true), (2.4, false)] {
            let side = wide / 2.0 + 0.5;
            let crates = vec![
                block(DVec3::new(-side, 1.0, 0.0), DVec3::new(0.5, 1.5, 0.1)),
                block(DVec3::new(side, 1.0, 0.0), DVec3::new(0.5, 1.5, 0.1)),
                block(DVec3::new(0.0, -0.5, 0.0), DVec3::new(9.0, 0.5, 9.0)),
                block(DVec3::new(0.0, 2.6, 0.0), DVec3::new(9.0, 0.5, 9.0)),
            ];
            let around = Around { world: &world, doors: &doors, ships: vec![], crates, tick: Tick(1) };
            let side = (DVec3::new(-wide / 2.0, 1.0, 0.0), DVec3::X);
            for (at, normal) in [side, (DVec3::new(0.2, 0.0, 0.0), DVec3::Y)] {
                let (pose, size) = foam_shape(&around, frame, at, normal, 3.2);
                let b = box_block(&pose, size);
                let blocks = |x: f64, y: f64| tl_sim::through(&b, DVec3::new(x, y, 3.0), DVec3::NEG_Z * 6.0).is_some();
                let all = [-0.65, 0.0, 0.65].iter().all(|x| [0.05, 1.0, 2.05].iter().all(|y| blocks(*x, *y)));
                assert_eq!(all, plugs, "{wide} wide from {at}: {pose:?} {size}");
            }
        }
    }
}
