//! Whether buildings hide people from each other. Errs towards showing: someone is hidden only if
//! nowhere they could step to in the next moment can be seen from anywhere the viewer could step
//! to, or put their camera.

use glam::{DQuat, DVec3};
use std::sync::OnceLock;
use tl_core::{FrameId, Pose, Tick};
use tl_sim::{scene, AllDoors};
use tl_world::{Environment, World};

/// How far someone standing still may lean, jump or set off before the next look, metres.
const PEEK: f64 = 1.2;
/// The same for the one being looked for.
const STEP: f64 = 0.8;
/// Someone on the move also gets as far as they go in this long, seconds. Players look round six
/// times a second, and hear of it a moment later.
const AHEAD: f64 = 0.35;
/// Someone at the controls sees from round their whole ship.
const ROUND_SHIP: f64 = 25.0;
const HEAD: f64 = 1.6;
/// Walls are this much bigger than listed, to close the cracks between them, metres.
const SEAM: f64 = 0.06;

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

    /// Whether someone going from `a` to `b` would walk into it.
    fn stops(&self, a: DVec3, b: DVec3) -> bool {
        let (a, b) = (a - self.at, b - self.at);
        let (za, zb) = (a.dot(self.axes[2]), b.dot(self.axes[2]));
        let face = self.half.z.copysign(za);
        if za.abs() <= self.half.z || (zb - face) * za > 0.0 {
            return false;
        }
        let p = a + (b - a) * ((face - za) / (zb - za));
        p.dot(self.axes[0]).abs() < self.half.x && p.dot(self.axes[1]).abs() < self.half.y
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
    // One for the world without outposts and one with, as `scene()` has.
    static SITES: [OnceLock<Vec<Site>>; 2] = [const { OnceLock::new() }; 2];
    SITES[usize::from(tl_world::outposts_open())].get_or_init(|| {
        let mut all: Vec<Site> = Vec::new();
        for (i, b) in scene().iter().enumerate() {
            let panes = b.place.opaque.iter().map(|o| {
                let p = b.out(o.at, o.rot);
                Pane { at: p.pos, axes: [p.rot * DVec3::X, p.rot * DVec3::Y, p.rot * DVec3::Z], half: o.half + DVec3::new(SEAM, SEAM, 0.0), door: o.point.clone().map(|n| (i, n)) }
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
    fn local(&self, at: DVec3, vel: DVec3) -> Option<(usize, DVec3, DVec3)> {
        self.sites.iter().zip(&self.poses).enumerate().find_map(|(i, (s, p))| {
            let from = at - p.pos;
            let inv = p.rot.inverse();
            (from.length_squared() < s.reach * s.reach).then(|| (i, inv * from, inv * vel * AHEAD))
        })
    }

    /// Whoever has their feet at `at`, to be looked for. `vel` is over the ground.
    pub fn standing(&self, at: DVec3, vel: DVec3) -> Option<Spots> {
        let (site, feet, on) = self.local(at, vel)?;
        let mut spots = self.around(site, feet + DVec3::Y * HEAD, STEP, on);
        spots.push(feet + DVec3::Y * 0.3);
        Some(Spots { site, spots })
    }

    /// A crate, which may be carried.
    pub fn lying(&self, at: DVec3, vel: DVec3) -> Option<Spots> {
        let (site, at, on) = self.local(at, vel)?;
        Some(Spots { site, spots: self.around(site, at + DVec3::Y * 0.5, 0.6, on) })
    }

    /// A viewer: on foot with their feet at `at`, or in a ship whose middle is there.
    pub fn viewer(&self, at: DVec3, vel: DVec3, in_ship: bool) -> Option<Spots> {
        let (site, at, on) = self.local(at, vel)?;
        let (eye, far) = if in_ship { (at, ROUND_SHIP) } else { (at + DVec3::Y * HEAD, PEEK) };
        Some(Spots { site, spots: self.around(site, eye, far, on) })
    }

    /// A spot and those a little to each side and above that can be reached without going through a
    /// wall, or, where one is in the way, as far as one can go.
    fn around(&self, site: usize, middle: DVec3, far: f64, on: DVec3) -> Vec<DVec3> {
        let ways = [DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z, DVec3::Y].map(|w| w * far);
        let reached = ways.into_iter().chain([on].into_iter().filter(|on| on.length() > 0.1)).filter_map(|w| {
            [1.0, 0.5, 0.2].into_iter().map(|k| middle + w * k).find(|to| !self.stopped(site, middle, *to))
        });
        std::iter::once(middle).chain(reached).collect()
    }

    fn stopped(&self, site: usize, a: DVec3, b: DVec3) -> bool {
        self.sites[site].panes.iter().zip(&self.open[site]).any(|(p, open)| p.stops(a, b) && !open)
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
            half: DVec3::new(wide + SEAM, 4.0, 0.1),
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
        w.hide(&w.viewer(out(me), DVec3::ZERO, false).unwrap(), &w.standing(out(them), DVec3::ZERO).unwrap())
    }

    #[test]
    fn walls_hide_and_corners_and_doors_do_not() {
        let at = DVec3::new;
        assert!(hidden(false, at(0.0, 0.0, 5.0), at(2.0, 0.0, -5.0)));
        assert!(!hidden(false, at(0.0, 0.0, 5.0), at(2.0, 0.0, 9.0)), "same side");
        assert!(!hidden(false, at(-19.3, 0.0, 5.0), at(-19.3, 0.0, -5.0)), "one step from the corner");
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
        assert!(w.viewer(far, DVec3::ZERO, true).is_none() && w.standing(far, DVec3::ZERO).is_none());
    }

    /// Whether anything solid is in the way.
    fn blocked(blocks: &[tl_sim::place::Block], a: DVec3, b: DVec3) -> bool {
        blocks.iter().any(|k| {
            let inv = k.rot.inverse();
            let (from, way) = (inv * (a - k.at), inv * (b - a));
            let (mut enter, mut leave) = (0.0f64, 1.0f64);
            for i in 0..3 {
                if way[i].abs() < 1e-12 {
                    if from[i].abs() > k.half[i] {
                        return false;
                    }
                    continue;
                }
                let (p, q) = ((-k.half[i] - from[i]) / way[i], (k.half[i] - from[i]) / way[i]);
                (enter, leave) = (enter.max(p.min(q)), leave.min(p.max(q)));
            }
            enter <= leave
        })
    }

    /// Vantry as built, with its clinic's door shut or a crack open.
    fn vantry(world: &World, ajar: bool) -> (Walls, impl Fn(DVec3) -> DVec3) {
        let walls = Walls::of(sites(), world, Tick(700), |(_, n)| ajar && n == "door_clinic");
        let town = world.body_pose(body::VANTRY, Tick(700));
        let place = scene().iter().find(|b| b.name == "vantry").unwrap();
        (walls, move |p| town.pos + town.rot * place.out(p, DQuat::IDENTITY).pos)
    }

    #[test]
    fn the_street_does_not_show_who_is_in_the_clinic_until_its_door_opens() {
        let world = World::tamber();
        // Beside the windows, so that only the door can give anyone away.
        let (street, inside) = (DVec3::new(69.0, 0.3, -0.5), DVec3::new(69.0, 0.3, 6.0));
        for (ajar, hidden) in [(false, true), (true, false)] {
            let (w, out) = vantry(&world, ajar);
            let see = |me, them| !w.hide(&w.viewer(out(me), DVec3::ZERO, false).unwrap(), &w.standing(out(them), DVec3::ZERO).unwrap());
            assert_eq!(see(street, inside), !hidden, "looking in, ajar {ajar}");
            assert_eq!(see(inside, street), !hidden, "looking out, ajar {ajar}");
            assert!(see(street, street + DVec3::X * 6.0));
        }
    }

    #[test]
    fn someone_running_for_the_corner_is_shown_before_they_get_there() {
        let (world, w) = wall(false);
        let town = world.body_pose(body::VANTRY, Tick(700));
        let out = |p: DVec3| town.pos + town.rot * p;
        let me = w.viewer(out(DVec3::new(-22.0, 0.0, 8.0)), DVec3::ZERO, false).unwrap();
        let them = |vel| w.standing(out(DVec3::new(-18.5, 0.0, -1.0)), town.rot * vel).unwrap();
        assert!(w.hide(&me, &them(DVec3::ZERO)));
        assert!(w.hide(&me, &them(DVec3::X * 5.5)));
        assert!(!w.hide(&me, &them(DVec3::X * -5.5)));
    }

    #[test]
    fn nobody_in_plain_view_is_ever_hidden() {
        let world = World::tamber();
        let (w, out) = vantry(&world, false);
        let place = &scene().iter().find(|b| b.name == "vantry").unwrap().place;
        let mut seed = 5u64;
        let mut dice = || {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            (seed >> 33) as f64 / (1u64 << 31) as f64
        };
        let (mut plain, mut behind, mut hidden) = (0, 0, 0);
        for _ in 0..6_000 {
            let me = place.spawns[(dice() * place.spawns.len() as f64) as usize].at;
            let me = me + DVec3::new(dice() * 16.0 - 8.0, 0.05, dice() * 16.0 - 8.0);
            let them = me + DVec3::new(dice() * 60.0 - 30.0, 0.0, dice() * 60.0 - 30.0);
            let (Some(a), Some(b)) = (w.viewer(out(me), DVec3::ZERO, false), w.standing(out(them), DVec3::ZERO)) else { continue };
            let gone = w.hide(&a, &b);
            let up = DVec3::Y * HEAD;
            if blocked(&place.colliders, me + up, them + up) {
                let eyes = |at| w.local(out(at), DVec3::ZERO).map(|(site, l, _)| Spots { site, spots: vec![l + up] }).unwrap();
                behind += usize::from(w.hide(&eyes(me), &eyes(them)));
                hidden += usize::from(gone);
            } else {
                plain += 1;
                assert!(!gone, "{me} cannot see {them}");
            }
        }
        println!("{plain} in plain view, {behind} behind a wall, {hidden} of those hidden");
        assert!(plain > 500 && hidden * 5 > behind * 2, "{plain} {behind} {hidden}");
    }
}
