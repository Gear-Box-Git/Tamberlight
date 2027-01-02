//! Where buildings meet natural ground: Vantry and every outpost on a moon.

use glam::DVec3;
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_sim::place::{Block, Nearest};
use tl_sim::{scene, Built};
use tl_world::data::{Kind, Place};
use tl_world::World;

/// The natural ground as seen from a place.
struct Land<'a> {
    world: &'a World,
    moon: u16,
    radius: f64,
    /// Where the place stands on its moon.
    at: Pose,
}

impl Land<'_> {
    fn back(&self, p: DVec3) -> DVec3 {
        self.at.rot.inverse() * (p - self.at.pos)
    }
    /// Height of the ground above or below a spot.
    fn height(&self, p: DVec3) -> f64 {
        let dir = (self.at.pos + self.at.rot * p).normalize();
        self.back(dir * (self.radius + self.world.surface(self.moon, dir).unwrap().0)).y
    }
}

fn inside(b: &Block, p: DVec3) -> bool {
    matches!(b.nearest(p), Nearest::Inside { .. })
}

/// Loose stones that stick up through a floor. Those under floors, and in walls and mounds, are not seen.
fn stones(b: &Built, land: &Land, reach: f64) -> Option<String> {
    let floors: Vec<&Block> = b.place.colliders.iter().filter(|c| c.half.y < 2.0).collect();
    for id in land.world.solid_near(land.moon, land.at.pos, reach) {
        let piece = land.world.piece(land.moon, id).unwrap();
        for prop in &piece.props {
            let at = land.back(piece.origin + prop.at.as_dvec3());
            let high = at.y + f64::from(prop.size) * 0.8;
            let near = floors.iter().filter(|c| (c.at.x - at.x).hypot(c.at.z - at.z) < c.half.length());
            if near.filter_map(|c| c.top(at.x, at.z)).any(|top| top > at.y - 0.4 && top < high) {
                return Some(format!("a stone comes through the floor at {at:.1}"));
            }
        }
    }
    None
}

/// Things made to stand on the ground, which their builders call height 0, that hang over it.
fn hanging(b: &Built, land: &Land) -> Option<String> {
    let blocks = &b.place.colliders;
    let lowest = |c: &Block| c.at.y - [DVec3::X, DVec3::Y, DVec3::Z].iter().map(|a| (c.rot * *a).y.abs() * c.half.dot(*a)).sum::<f64>();
    for (i, c) in blocks.iter().enumerate().filter(|(_, c)| c.point.is_none() && (-0.5..0.06).contains(&lowest(c))) {
        let low = lowest(c);
        let at = DVec3 { y: low, ..c.at };
        let gap = low - land.height(at);
        let held = || blocks.iter().enumerate().any(|(k, o)| k != i && (inside(o, at) || o.top(at.x, at.z).is_some_and(|t| (low - 0.15..=low + 0.3).contains(&t))));
        if gap > 0.12 && !held() {
            return Some(format!("a block hangs {gap:.2} m over the ground at {at:.1}"));
        }
    }
    None
}

/// A hangar of a town with a part of its floor that has neither ground nor a ledge of the town under it.
fn off_its_ledge(b: &Built, land: &Land) -> Option<String> {
    let town: Vec<&Built> = scene().iter().filter(|o| o.pose.frame == b.pose.frame && o.bay.is_none()).collect();
    let floor = b.place.colliders.iter().filter(|c| c.at.y < 0.0 && c.half.y < 0.5).max_by(|a, b| a.half.length().total_cmp(&b.half.length())).unwrap();
    for (x, z) in [(0.0, 0.0), (1.0, 1.0), (1.0, -1.0), (-1.0, 1.0), (-1.0, -1.0)] {
        let under = floor.at + DVec3::new(floor.half.x * x, 0.0, floor.half.z * z);
        let p = b.out(under, glam::DQuat::IDENTITY).pos;
        // How far over the middle of the slab the nearest thing under it ends.
        let ledges = town.iter().flat_map(|o| {
            let at = o.pose.rot.inverse() * (p - o.pose.pos);
            o.place.colliders.iter().filter(|c| c.point.is_none()).filter_map(move |c| c.top(at.x, at.z)).map(move |t| t - at.y)
        });
        let top = ledges.filter(|t| *t < 1.0).fold(land.height(under) - under.y, f64::max);
        if top < -floor.half.y - 0.12 {
            return Some(format!("its floor is {:.2} m over its ledge at {under:.1}", -floor.half.y - top));
        }
    }
    None
}

#[test]
fn nothing_hangs_over_the_ground_and_no_stones_come_through_floors() {
    tl_world::set_outposts(true);
    let world = World::current();
    let bad: Vec<String> = std::thread::scope(|s| {
        let world = &world;
        let check = move |b: &'static Built| {
            let FrameId::Body(id) = b.pose.frame else { return None };
            let site = world.body(id).filter(|s| s.kind == Kind::Site)?;
            let Place::Ground { body: moon, .. } = site.place else { return None };
                        let (at, _) = world.change_frame(&b.pose, &Velocity::default(), FrameId::Body(moon), Tick(0))?;
            let land = Land { world, moon, radius: world.body(moon)?.radius, at };
            // Vantry stands on shelves of a canyon wall, with its lowest floors on legs.
            // Its hangars stand on ledges that are part of it.
            let hangs = match b.name {
                "vantry" => None,
                n if n.starts_with("pit_") => off_its_ledge(b, &land),
                _ => hanging(b, &land),
            };
            stones(b, &land, site.radius.min(250.0)).or(hangs).map(|e| format!("{}: {e}", b.name))
        };
        let runs: Vec<_> = (0..4).map(|k| s.spawn(move || scene().iter().skip(k).step_by(4).filter_map(check).collect::<Vec<_>>())).collect();
        runs.into_iter().flat_map(|r| r.join().unwrap()).collect()
    });
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}
