//! Whether buildings hide people from each other. Errs towards showing: someone is hidden only if
//! nowhere they could step to in the next moment can be seen from anywhere the viewer could step
//! to, or put their camera.

use glam::{DQuat, DVec3};
use std::sync::OnceLock;
use tl_core::{FrameId, Pose, Tick};
use tl_sim::{scene, AllDoors};
use tl_world::{Environment, World};

/// How far a viewer's camera, or the viewer, may be from their head before the next look, metres.
const PEEK: f64 = 3.0;
/// The same for the one being looked for.
const STEP: f64 = 1.5;
/// Someone at the controls sees from round their whole ship.
const ROUND_SHIP: f64 = 25.0;
const HEAD: f64 = 1.6;

/// A flat piece of wall, in the axes of the station or town it stands in.
struct Pane {
    at: DVec3,
    /// Its own X, Y and Z.
    axes: [DVec3; 3],
    half: DVec3,
    /// Building and name, if it is a door.
    door: Option<(usize, String)>,
}

impl Pane {
    /// Whether it cuts the line. Lines that end within its thickness, or pass an edge, are not cut.
    fn cuts(&self, a: DVec3, b: DVec3) -> bool {
        let (a, b) = (a - self.at, b - self.at);
        let (za, zb) = (a.dot(self.axes[2]), b.dot(self.axes[2]));
        if za * zb >= 0.0 || za.abs() <= self.half.z || zb.abs() <= self.half.z {
            return false;
        }
        let within = |z: f64| {
            let p = a + (b - a) * ((z - za) / (zb - za));
            p.dot(self.axes[0]).abs() < self.half.x && p.dot(self.axes[1]).abs() < self.half.y
        };
        within(self.half.z) && within(-self.half.z)
    }
}

/// All the buildings that share a frame.
struct Site {
    frame: FrameId,
    /// Everything it hides is within this far of its origin.
    reach: f64,
    panes: Vec<Pane>,
}

fn sites() -> &'static [Site] {
    static SITES: OnceLock<Vec<Site>> = OnceLock::new();
    SITES.get_or_init(|| {
        let mut all: Vec<Site> = Vec::new();
        for (i, b) in scene().iter().enumerate() {
            let panes = b.place.opaque.iter().map(|o| {
                let p = b.out(o.at, o.rot);
                Pane { at: p.pos, axes: [p.rot * DVec3::X, p.rot * DVec3::Y, p.rot * DVec3::Z], half: o.half, door: o.point.clone().map(|n| (i, n)) }
            });
            let site = match all.iter().position(|s| s.frame == b.pose.frame) {
                Some(s) => &mut all[s],
                None => {
                    all.push(Site { frame: b.pose.frame, reach: 0.0, panes: Vec::new() });
                    all.last_mut().expect("just added")
                }
            };
            site.panes.extend(panes);
        }
        for s in &mut all {
            s.reach = s.panes.iter().map(|p| p.at.length() + p.half.length()).fold(0.0, f64::max);
        }
        all.retain(|s| !s.panes.is_empty());
        all
    })
}

/// Where someone could be seen, or see from, by the next look.
#[derive(Clone, Debug)]
pub struct Spots {
    site: usize,
    spots: Vec<DVec3>,
}

/// The walls as they stand this tick.
#[derive(Default)]
pub struct Walls {
    sites: &'static [Site],
    /// Where each site is, measured from the star.
    poses: Vec<Pose>,
    /// For each site, which panes are doors not fully shut.
    open: Vec<Vec<bool>>,
}

impl Walls {
    pub fn now(world: &World, doors: &AllDoors, tick: Tick) -> Self {
        Self::of(sites(), world, tick, |(building, name)| {
            doors.0.get(*building).is_none_or(|d| d.open(name) > 0.0 || d.heading(name) > 0.0)
        })
    }

    fn of(sites: &'static [Site], world: &World, tick: Tick, ajar: impl Fn(&(usize, String)) -> bool) -> Self {
        let pose = |s: &Site| match s.frame {
            FrameId::Body(id) => world.body_pose(id, tick),
            _ => Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY },
        };
        let open = sites.iter().map(|s| s.panes.iter().map(|p| p.door.as_ref().is_some_and(&ajar)).collect()).collect();
        Self { sites, poses: sites.iter().map(pose).collect(), open }
    }

    /// `at` is measured from the star. `None` away from every building.
    fn local(&self, at: DVec3) -> Option<(usize, DVec3)> {
        self.sites.iter().zip(&self.poses).enumerate().find_map(|(i, (s, p))| {
            let from = at - p.pos;
            (from.length_squared() < s.reach * s.reach).then(|| (i, p.rot.inverse() * from))
        })
    }

    /// Whoever stands with their feet at `at`, to be looked for.
    pub fn standing(&self, at: DVec3) -> Option<Spots> {
        let (site, feet) = self.local(at)?;
        let mut spots = self.around(site, feet + DVec3::Y * HEAD, STEP);
        spots.push(feet + DVec3::Y * 0.3);
        Some(Spots { site, spots })
    }

    /// Something that stays put, such as a crate.
    pub fn lying(&self, at: DVec3) -> Option<Spots> {
        let (site, at) = self.local(at)?;
        Some(Spots { site, spots: self.around(site, at + DVec3::Y * 0.5, 0.6) })
    }

    /// A viewer: on foot with their feet at `at`, or in a ship whose middle is there.
    pub fn viewer(&self, at: DVec3, in_ship: bool) -> Option<Spots> {
        let (site, at) = self.local(at)?;
        let (eye, far) = if in_ship { (at, ROUND_SHIP) } else { (at + DVec3::Y * HEAD, PEEK) };
        Some(Spots { site, spots: self.around(site, eye, far) })
    }

    /// A spot and those a little to each side and above that can be reached without going through a
    /// wall, or, where one is in the way, as far as one can go.
    fn around(&self, site: usize, middle: DVec3, far: f64) -> Vec<DVec3> {
        let ways = [DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z, DVec3::Y];
        let reached = ways.into_iter().filter_map(|w| {
            [1.0, 0.5, 0.2].into_iter().map(|k| middle + w * far * k).find(|to| self.cut(site, middle, *to, 0).is_none())
        });
        std::iter::once(middle).chain(reached).collect()
    }

    /// A pane that cuts this line, trying one of them first.
    fn cut(&self, site: usize, a: DVec3, b: DVec3, first: usize) -> Option<usize> {
        let (panes, open) = (&self.sites[site].panes, &self.open[site]);
        let cuts = |i: &usize| panes[*i].cuts(a, b) && !open[*i];
        Some(first).filter(|i| *i < panes.len()).filter(cuts).or_else(|| (0..panes.len()).find(cuts))
    }

    pub fn hide(&self, viewer: &Spots, target: &Spots) -> bool {
        if viewer.site != target.site {
            return false;
        }
        // Whatever cut the last line most likely cuts the next.
        let mut last = 0;
        viewer.spots.iter().all(|a| {
            target.spots.iter().all(|b| match self.cut(viewer.site, *a, *b, last) {
                Some(i) => {
                    last = i;
                    true
                }
                None => false,
            })
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tl_world::body;

    /// A wall 10 m wide and 4 m high across Z at Vantry, and a door beside it.
    fn wall(ajar: bool) -> (World, Walls) {
        let pane = |x: f64, wide: f64, door: Option<&str>| Pane {
            at: DVec3::new(x, 2.0, 0.0),
            axes: [DVec3::X, DVec3::Y, DVec3::Z],
            half: DVec3::new(wide, 4.0, 0.1),
            door: door.map(|d| (0, d.to_owned())),
        };
        let site = Site { frame: FrameId::Body(body::VANTRY), reach: 100.0, panes: vec![pane(0.0, 20.0, None), pane(21.0, 1.0, Some("d")), pane(42.0, 20.0, None)] };
        let world = World::tamber();
        let sites: &'static [Site] = Box::leak(Box::new([site]));
        let walls = Walls::of(sites, &world, Tick(700), |_| ajar);
        (world, walls)
    }
    fn hidden(ajar: bool, me: DVec3, them: DVec3) -> bool {
        let (world, w) = wall(ajar);
        let town = world.body_pose(body::VANTRY, Tick(700));
        let out = |p: DVec3| town.pos + town.rot * p;
        w.hide(&w.viewer(out(me), false).unwrap(), &w.standing(out(them)).unwrap())
    }

    #[test]
    fn walls_hide_and_corners_and_doors_do_not() {
        let at = DVec3::new;
        assert!(hidden(false, at(0.0, 0.0, 5.0), at(2.0, 0.0, -5.0)));
        assert!(!hidden(false, at(0.0, 0.0, 5.0), at(2.0, 0.0, 9.0)), "same side");
        assert!(!hidden(false, at(-18.0, 0.0, 5.0), at(-18.0, 0.0, -5.0)), "one step from the corner");
        assert!(hidden(false, at(21.0, 0.0, 5.0), at(21.0, 0.0, -5.0)), "shut door");
        assert!(!hidden(true, at(21.0, 0.0, 5.0), at(21.0, 0.0, -5.0)), "door ajar");
        // Leaning on the wall does not show through it, from either side.
        assert!(hidden(false, at(0.0, 0.0, 0.5), at(0.0, 0.0, -0.5)));
        assert!(!hidden(false, at(0.0, 9.0, 0.5), at(0.0, 9.0, -0.5)), "over the top");
    }

    #[test]
    fn nothing_is_hidden_away_from_buildings() {
        let (world, w) = wall(false);
        let far = world.body_pose(body::VANTRY, Tick(700)).pos + DVec3::Y * 5_000.0;
        assert!(w.viewer(far, true).is_none() && w.standing(far).is_none());
    }
}
