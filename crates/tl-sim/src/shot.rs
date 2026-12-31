//! The first solid thing on a straight line: walls, doors, ship insides and land.

use crate::{cabin::cabin, person::Around, place::Block, rough::boulders_at, scene::{indoors, scene}, ship::land_under};
use glam::{DQuat, DVec3};
use tl_core::{EntityId, FrameId, Pose, Velocity};
use tl_world::Environment;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Struck {
    /// 0 to 1 along the line.
    pub part: f64,
    /// Unit length, out of the surface.
    pub normal: DVec3,
}

/// Land is looked for this often along the line, metres.
const STRIDE: f64 = 12.0;

/// Where a line enters a box, if it does. Starting inside counts, at 0.
pub fn through(b: &Block, from: DVec3, along: DVec3) -> Option<Struck> {
    let inv = b.rot.inverse();
    let (from, along) = (inv * (from - b.at), inv * along);
    let (mut enter, mut leave, mut normal) = (0.0_f64, 1.0_f64, -along.normalize_or(DVec3::Y));
    for i in 0..3 {
        if along[i].abs() < 1e-12 {
            if from[i].abs() > b.half[i] {
                return None;
            }
            continue;
        }
        let side = -along[i].signum();
        let (near, far) = ((side * b.half[i] - from[i]) / along[i], (-side * b.half[i] - from[i]) / along[i]);
        if near > enter {
            (enter, normal) = (near, DVec3::ZERO);
            normal[i] = side;
        }
        leave = leave.min(far);
    }
    (enter <= leave).then(|| Struck { part: enter, normal: b.rot * normal })
}

impl Around<'_> {
    /// Where a ship is, in a frame.
    pub fn ship_pose(&self, id: EntityId, frame: FrameId) -> Option<Pose> {
        let s = self.ships.iter().find(|s| s.id == id)?;
        self.world.change_frame(&s.pose, &s.vel, frame, self.tick).map(|(p, _)| p)
    }

    /// The frame a shot from here flies in. Someone in a parked ship shoots out into the open; aboard
    /// a moving one the shot stays aboard.
    pub fn open_frame(&self, at: &Pose) -> FrameId {
        let FrameId::Interior(id) = at.frame else { return self.outside_frame(at) };
        match self.ships.iter().find(|s| s.id == id) {
            Some(s) if s.pose.frame != FrameId::System && s.vel.linear.length() < 0.5 => self.outside_frame(&s.pose),
            _ => at.frame,
        }
    }

    /// A pose measured in another frame, also out of a ship or into one.
    pub fn pose_in(&self, pose: &Pose, frame: FrameId) -> Option<Pose> {
        if pose.frame == frame {
            return Some(*pose);
        }
        let ship = |id| self.ships.iter().find(|s| s.id == id).map(|s| s.pose);
        let out = match pose.frame {
            FrameId::Interior(id) => pose.out_of(&ship(id)?),
            _ => *pose,
        };
        let still = Velocity::default();
        if let FrameId::Interior(id) = frame {
            let ship = ship(id)?;
            let (p, _) = self.world.change_frame(&out, &still, ship.frame, self.tick)?;
            return Some(p.into_frame(&ship, frame));
        }
        self.world.change_frame(&out, &still, frame, self.tick).map(|(p, _)| p)
    }

    /// The first solid thing between `from` and `from + along`. In a ship's own frame that is only
    /// the ship and its load; anywhere else it is buildings, crates, land and the ships standing about.
    pub fn struck(&self, frame: FrameId, from: DVec3, along: DVec3) -> Option<Struck> {
        let mut best: Option<Struck> = None;
        let mut meet = |s: Struck| {
            if best.is_none_or(|b| s.part < b.part) {
                best = Some(s);
            }
        };
        let (mid, reach) = (from + along * 0.5, along.length() * 0.5);
        let crates = self.crates.iter().filter(|(f, b)| *f == frame && b.at.distance(mid) < reach + b.half.length());
        crates.filter_map(|(_, b)| through(b, from, along)).for_each(&mut meet);
        if let FrameId::Interior(id) = frame {
            let ship = self.ships.iter().find(|s| s.id == id)?;
            cabin(ship.model)?.solid_docked(ship.doors, ship.docked()).filter_map(|b| through(&b, from, along)).for_each(&mut meet);
            return best;
        }
        for (i, b) in scene().iter().enumerate().filter(|(_, b)| b.pose.frame == frame) {
            let turn = b.pose.rot.inverse();
            let (local, way, centre) = (turn * (from - b.pose.pos), turn * along, turn * (mid - b.pose.pos));
            if centre.length() > b.reach + reach {
                continue;
            }
            let out = |s: Struck| Struck { normal: b.pose.rot * s.normal, ..s };
            let still = b.place.colliders.iter().zip(&b.round).filter(|(c, (at, r))| c.point.is_none() && at.distance(centre) < reach + r);
            still.filter_map(|(c, _)| through(c, local, way)).map(out).for_each(&mut meet);
            let Some(doors) = self.doors.0.get(i) else { continue };
            b.leaves(doors).filter_map(|(c, _)| through(&c, local, way)).map(out).for_each(&mut meet);
        }
        let middle = self.whole(&Pose { frame, pos: mid, rot: DQuat::IDENTITY });
        for ship in &self.ships {
            // There may be hundreds, so first a quick look. The metre is for rounding.
            if ship.pose.frame != frame && self.whole(&ship.pose).distance_squared(middle) > (reach + 41.0).powi(2) {
                continue;
            }
            let Some(c) = cabin(ship.model) else { continue };
            let Some((p, _)) = self.world.change_frame(&ship.pose, &Velocity::default(), frame, self.tick) else { continue };
            if p.pos.distance(mid) > reach + 40.0 {
                continue;
            }
            let turn = p.rot.inverse();
            let (local, way) = (turn * (from - p.pos), turn * along);
            c.solid_docked(ship.doors, ship.docked()).filter_map(|b| through(&b, local, way)).map(|s| Struck { normal: p.rot * s.normal, ..s }).for_each(&mut meet);
        }
        if let Some(s) = self.land(frame, from, along) {
            meet(s);
        }
        best
    }

    fn land(&self, frame: FrameId, from: DVec3, along: DVec3) -> Option<Struck> {
        let under = |part: f64| land_under(self.world, &Pose { frame, pos: from + along * part, rot: DQuat::IDENTITY }, self.tick);
        let start = under(0.0)?;
        if start.height > along.length() + STRIDE {
            return None;
        }
        // Boulders are only on open land.
        let middle = Pose { frame, pos: from + along * 0.5, rot: DQuat::IDENTITY };
        let boulders = boulders_at(self.world, self.doors, &middle, along.length() * 0.5, self.tick);
        let boulder = boulders.iter().filter_map(|b| b.struck(from, along)).min_by(|a, b| a.part.total_cmp(&b.part));
        let steps = (along.length() / STRIDE).ceil().max(1.0);
        let mut above = 0.0;
        for i in 1..=steps as u32 {
            let mut below = f64::from(i) / steps;
            if under(below)?.height > 0.0 {
                above = below;
                continue;
            }
            for _ in 0..7 {
                let mid = (above + below) / 2.0;
                if under(mid)?.height > 0.0 { above = mid } else { below = mid }
            }
            return boulder.filter(|b| b.part < above).or(Some(Struck { part: above, normal: under(above)?.normal }));
        }
        boulder
    }

    /// Which way things fall at a spot, and how hard: a moon's pull or a powered floor.
    pub fn weight(&self, frame: FrameId, pos: DVec3) -> DVec3 {
        if let FrameId::Interior(_) = frame {
            return DVec3::NEG_Y * 9.81;
        }
        let here = Pose { frame, pos, rot: DQuat::IDENTITY };
        let mut env = self.world.sample(&here, self.tick);
        indoors(self.world, &here, &mut env, self.tick);
        env.gravity
    }

    /// Whether nothing solid stands between two spots.
    pub fn clear(&self, frame: FrameId, from: DVec3, to: DVec3) -> bool {
        self.struck(frame, from, to - from).is_none()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{cabin::CabinDoors, hull::AllDoors, person::Aboard};
    use tl_core::Tick;
    use tl_world::{body, World};

    #[test]
    fn a_line_meets_the_near_face_of_a_turned_box() {
        let b = Block { at: DVec3::new(0.0, 0.0, -10.0), half: DVec3::new(2.0, 2.0, 1.0), rot: DQuat::from_rotation_y(0.4), point: None };
        let s = through(&b, DVec3::ZERO, DVec3::NEG_Z * 20.0).unwrap();
        assert!((DVec3::NEG_Z * 20.0 * s.part).z > -9.5 && s.normal.z > 0.9);
        assert!(through(&b, DVec3::ZERO, DVec3::Z * 20.0).is_none(), "behind");
        assert!(through(&b, DVec3::X * 6.0, DVec3::NEG_Z * 20.0).is_none(), "beside");
        assert!(through(&b, DVec3::ZERO, DVec3::NEG_Z * 5.0).is_none(), "short");
        assert_eq!(through(&b, b.at, DVec3::X).unwrap().part, 0.0);
    }

    #[test]
    fn walls_doors_and_land_stop_a_line_and_an_open_door_does_not() {
        let world = World::tamber();
        let mut doors = AllDoors::default();
        let vantry = scene().len() - 1;
        let clinic = |doors: &AllDoors| {
            let around = Around { world: &world, doors, ships: vec![], crates: vec![], tick: Tick(5) };
            around.clear(FrameId::Body(body::VANTRY), DVec3::new(69.0, 1.5, 0.5), DVec3::new(69.0, 1.5, 5.0))
        };
        assert!(!clinic(&doors), "shut door");
        doors.0[vantry].put(&scene()[vantry].place, "door_clinic", true);
        assert!(clinic(&doors), "open door");
        let around = Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(5) };
        let v = FrameId::Body(body::VANTRY);
        // A crate is cover.
        let crates = vec![(v, crate::place::crate_block(&Pose { frame: v, pos: DVec3::new(69.0, 0.8, 3.5), rot: DQuat::IDENTITY }, 1.2))];
        let behind = Around { world: &world, doors: &doors, ships: vec![], crates, tick: Tick(5) };
        assert!(!behind.clear(v, DVec3::new(69.0, 1.5, 0.5), DVec3::new(69.0, 1.5, 5.0)));
        // Straight down beside the town, on to the desert.
        let down = around.struck(v, DVec3::new(300.0, 900.0, -400.0), DVec3::NEG_Y * 1500.0).expect("land");
        assert!(down.normal.y > 0.3 && down.part > 0.01 && down.part < 0.99, "{down:?}");
    }

    #[test]
    fn a_parked_ship_is_cover_from_outside_and_inside() {
        let world = World::tamber();
        let (doors, shut) = (AllDoors::default(), CabinDoors::default());
        let id = EntityId(3);
        let pose = Pose { frame: FrameId::System, pos: DVec3::new(4.0e8, 0.0, 9.0e8), rot: DQuat::from_rotation_y(0.5) };
        let ship = Aboard { id, model: "tern", pose, vel: Velocity::default(), doors: &shut, air: None };
        let around = Around { world: &world, doors: &doors, ships: vec![ship], crates: vec![], tick: Tick(5) };
        let side = pose.rot * DVec3::X;
        assert!(!around.clear(FrameId::System, pose.pos - side * 20.0, pose.pos + side * 20.0));
        assert!(!around.clear(FrameId::Interior(id), DVec3::new(-1.2, -1.0, -9.0), DVec3::new(-1.2, -1.0, -60.0)));
    }
}
