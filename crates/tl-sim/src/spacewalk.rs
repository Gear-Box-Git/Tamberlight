//! Outside a ship in space: what of her hull is in the way, what there is to hold, and the way home.
//! Everything is in the ship's own axes unless it says otherwise.

use crate::cabin::{Cabin, CabinDoor, CabinDoors, WIDE};
use glam::DVec3;
use tl_foot::{testworld::Convex, Capsule, Tow};

/// The jets find the way home from this far, metres.
pub const HOMING: f64 = 5_000.0;
/// How far from the middle of the body the hands reach, metres.
pub const ARMS: f64 = 1.1;
/// Fastest and slowest the jets fly home, and how gently they stop.
const FAST: f64 = 40.0;
const SLOW: f64 = 1.2;
const STOP: f64 = 2.5;
/// Room kept between a homing person and the hull.
const CLEAR: f64 = 1.2;
/// Closer than this, metres, the way round the hull is worked out.
const NEAR: f64 = 45.0;
/// A door this far from any wall of its room, or with a longer way down than this, has a ramp, metres.
const IN_WALL: f64 = 0.8;
const LONG_RAMP: f64 = 8.0;
/// Spots along each side of the box round a ship, to plan the way home by.
const ROWS: usize = 5;
const BALL: Capsule = Capsule { radius: CLEAR, height: CLEAR * 2.0 };
/// Ways are planned with more room than they are flown with, so that a bit beside one is good too.
/// Someone, seen from the front.
const THIN: Capsule = Capsule { radius: 0.35, height: 0.7 };
const WIDER: Capsule = Capsule { radius: CLEAR + 0.6, height: (CLEAR + 0.6) * 2.0 };
/// How far out from an open door the hull gives way to its steps and sill, metres.
const PORCH: f64 = 3.5;

/// A way out: the middle of the opening, the direction out through it, and how far that way goes on
/// until people are clear of the ship. Down a ramp it slopes.
#[derive(Clone, Copy, Debug)]
pub struct Way {
    pub at: DVec3,
    pub out: DVec3,
    pub long: f64,
}

/// The way home to one door, worked out once for each ship.
#[derive(Clone, Debug)]
pub(crate) struct Route {
    door: usize,
    way: Way,
    /// Where the way out ends. From the porch people come here first, if there is a rail in the way straight on.
    end: DVec3,
    /// Where to line up with the door.
    porch: DVec3,
    /// Spots round the ship, and how far it is from each to the porch.
    spots: Vec<(DVec3, f64)>,
}

impl CabinDoor {
    pub fn middle(&self) -> DVec3 {
        self.pos + DVec3::Y * (self.size[1] * 0.5)
    }
}

impl Cabin {
    pub fn way_out(&self, door: &CabinDoor) -> Option<Way> {
        let room = self.rooms.iter().find(|r| door.joins.contains(&r.name))?;
        let at = door.middle();
        let ways = [(DVec3::X, room.max.x - at.x), (DVec3::NEG_X, at.x - room.min.x), (DVec3::Z, room.max.z - at.z), (DVec3::NEG_Z, at.z - room.min.z)];
        // A door in a wall is as good as on the room's edge, or past it.
        let (out, wall) = ways.into_iter().min_by(|a, b| a.1.total_cmp(&b.1))?;
        // Others are holes in the belly, with a ramp down from them.
        let foot = self.entries.iter().find(|e| e.group.as_ref() == Some(&door.group)).map(|e| e.pos - door.pos);
        if let Some(down) = foot.filter(|f| wall > IN_WALL || f.length() > LONG_RAMP) {
            return Some(Way { at, out: down.normalize(), long: down.length() });
        }
        Some(Way { at, out, long: CLEAR })
    }

    /// Whether a spot is in or just outside a way out that is open.
    pub fn in_doorway(&self, doors: &CabinDoors, at: DVec3) -> bool {
        self.by_door(doors, at, (-1.5, PORCH))
    }

    /// Whether a spot is on the inside of an open way out.
    pub fn past_door(&self, doors: &CabinDoors, at: DVec3) -> bool {
        self.by_door(doors, at, (-1.5, -0.6))
    }

    /// `reach` is how far in, and how far past the end of the way.
    fn by_door(&self, doors: &CabinDoors, at: DVec3, reach: (f64, f64)) -> bool {
        self.doors.iter().filter(|d| d.is_outer() && doors.open(&d.name) >= WIDE).any(|d| {
            self.way_out(d).is_some_and(|w| {
                let off = at - w.at;
                let along = off.dot(w.out);
                let across = w.out.cross(DVec3::Y).normalize();
                let end = if reach.1 < 0.0 { reach.1 } else { reach.1.max(w.long + 1.5) };
                (reach.0..end).contains(&along) && off.dot(across).abs() < d.size[0] * 0.5 + 0.2 && off.dot(across.cross(w.out)).abs() < d.size[1] * 0.5 + 0.4
            })
        })
    }

    fn routes(&self) -> &[Route] {
        self.routes.get_or_init(|| {
            let (lo, hi) = self.extent();
            let (lo, hi) = (lo - CLEAR * 2.0, hi + CLEAR * 2.0);
            // On a box round the ship, and between its parts.
            let at = |i: usize| lo + (hi - lo) * DVec3::new((i % ROWS) as f64, (i / ROWS % ROWS) as f64, (i / ROWS / ROWS) as f64) / (ROWS - 1) as f64;
            let outer = self.doors.iter().enumerate().filter(|(_, d)| d.is_outer());
            let ways: Vec<_> = outer.filter_map(|(i, d)| Some((i, self.way_out(d)?))).collect();
            // And some straight out from each door: on a big ship the box's own are too far apart to see into a doorway.
            let before = ways.iter().flat_map(|(_, w)| [6.0, 15.0, 40.0].map(|far| w.at + w.out * (w.long + far)));
            let spots: Vec<_> = (0..ROWS.pow(3)).map(at).chain(before).filter(|s| self.room_round(*s) > 0.6).collect();
            ways.into_iter().map(|(door, way)| {
                let on = |far: f64| way.at + way.out * far;
                let far = (0..40).map(|i| way.long + 1.3 + 0.5 * f64::from(i)).find(|far| self.room_round(on(*far)) > 0.6);
                let straight = on(far.unwrap_or(way.long + 1.3));
                // With a rail in the way, over it from above.
                let short = on(way.long + 0.6);
                let over = || (0..20).map(|i| short + DVec3::Y * 0.5 * f64::from(i)).find(|p| self.room_round(*p) > 0.6).filter(|p| self.clear(THIN, short, *p));
                let over = if self.clear(THIN, on(1.0), straight) { None } else { over() };
                let (end, porch) = over.map_or((straight, straight), |p| (short, p));
                let mut left: Vec<_> = spots.iter().map(|s| (*s, if self.clear(WIDER, *s, porch) { s.distance(porch) } else { f64::INFINITY })).collect();
                let mut done: Vec<(DVec3, f64)> = Vec::new();
                while let Some(i) = (0..left.len()).filter(|i| left[*i].1.is_finite()).min_by(|a, b| left[*a].1.total_cmp(&left[*b].1)) {
                    let (from, d) = left.swap_remove(i);
                    done.push((from, d));
                    for (s, best) in &mut left {
                        let by = d + s.distance(from);
                        if by < *best && self.clear(WIDER, *s, from) {
                            *best = by;
                        }
                    }
                }
                Route { door, way, end, porch, spots: done }
            }).collect()
        })
    }

    /// The door to fly home to: an open one if there is any, through an airlock before others, and the nearest.
    fn home_door(&self, doors: &CabinDoors, from: DVec3) -> Option<&Route> {
        let rank = |r: &Route| {
            let door = &self.doors[r.door];
            (doors.open(&door.name) < WIDE, !door.joins.iter().any(|r| r.contains("lock")), r.way.at.distance(from))
        };
        self.routes().iter().min_by(|a, b| rank(a).partial_cmp(&rank(b)).expect("finite"))
    }

    /// What to fly round: the hull, and the ramps and stairs, as if all were down.
    fn pieces(&self) -> impl Iterator<Item = Convex> + '_ {
        self.hull().iter().chain(self.ramps()).chain(self.bumps()).map(|sides| Convex { sides: sides.clone(), centre: DVec3::ZERO, rot: glam::DQuat::IDENTITY, vel: DVec3::ZERO, spin: DVec3::ZERO })
    }

    /// Whether the straight way between two spots is clear of the hull for a ball.
    fn clear(&self, ball: Capsule, from: DVec3, to: DVec3) -> bool {
        !self.pieces().any(|p| p.crossed(ball, from, to - from))
    }

    /// How much more than `CLEAR` there is round a spot.
    fn room_round(&self, at: DVec3) -> f64 {
        self.pieces().map(|p| p.gap(BALL, at, DVec3::Y).0).fold(f64::INFINITY, f64::min)
    }

    /// The next spot to fly to on the way home, and how fast to go. `None` when already in.
    pub fn homeward(&self, doors: &CabinDoors, s: DVec3) -> Option<DVec3> {
        // From afar, make for the ship. Which side to come round matters only close by, and she may turn.
        let (lo, hi) = self.extent();
        let far = s.length() - NEAR.max(lo.abs().max(hi.abs()).length() + 10.0);
        if far > 0.0 {
            return Some(s.normalize() * -(3.0 + (2.0 * STOP * far).sqrt()).min(FAST));
        }
        let route = self.home_door(doors, s)?;
        let way = route.way;
        let off = s - way.at;
        let along = off.dot(way.out);
        let aside = (off - way.out * along).length();
        let end = (route.end - way.at).dot(way.out);
        if along < end + 0.3 && along > -1.0 && aside < 0.8 {
            // In front of the door: in if it is open, else wait before it.
            let open = doors.open(&self.doors[route.door].name) >= WIDE;
            // Back towards the line first, then along it.
            let ahead = if !open { along.clamp(0.0, way.long + 0.2) } else if aside < 0.25 { -1.3 } else if aside < 0.6 { along - 1.0 } else { along };
            let goal = way.at + way.out * ahead;
            return Some((goal - s).clamp_length_max(SLOW + 0.4 * (along - 1.5).max(0.0)));
        }
        // Down from the porch on to the way in.
        let down = (route.end - route.porch).normalize_or_zero();
        let left = (route.end - s).dot(down);
        if left > 0.0 && (route.end - down * left).distance(s) < 0.8 && left < route.end.distance(route.porch) + 0.3 {
            return Some((route.end - s).clamp_length_max(SLOW));
        }
        let goal = if self.clear(BALL, s, route.porch) { route.porch } else { self.round(s, route) };
        let left = (goal - s).length();
        // Round a corner without stopping at it.
        let slow = if goal == route.porch { 0.0 } else { 2.0 };
        Some((goal - s).normalize_or_zero() * (slow + (2.0 * STOP * left).sqrt()).min(FAST).min(left / tl_core::TICK_DT))
    }

    /// The shut door that someone flying home at `s` waits before.
    pub fn waits_at(&self, doors: &CabinDoors, s: DVec3) -> Option<&CabinDoor> {
        let route = self.home_door(doors, s)?;
        let off = s - route.way.at;
        let along = off.dot(route.way.out);
        let near = along < route.way.long + 1.0 && along > -1.0 && (off - route.way.out * along).length() < 0.8;
        Some(&self.doors[route.door]).filter(|d| near && doors.heading(&d.name) == 0.0)
    }

    /// The best spot to turn at when the hull is in the way.
    fn round(&self, s: DVec3, route: &Route) -> DVec3 {
        // The nearest wall may be too close to fly past: away from it first.
        let near = self.pieces().map(|p| p.gap(BALL, s, DVec3::Y)).min_by(|a, b| a.0.total_cmp(&b.0));
        if let Some((gap, out)) = near.filter(|n| n.0 < 0.0) {
            return s + out * (0.5 - gap);
        }
        // Standing at a spot already, look on from there.
        let mut by: Vec<_> = route.spots.iter().filter(|(at, _)| at.distance(s) > 0.5).map(|(at, left)| (at.distance(s) + left, *at)).collect();
        by.sort_by(|a, b| a.0.total_cmp(&b.0));
        by.into_iter().find(|(_, at)| self.clear(BALL, s, *at)).map_or(s + s.normalize_or(DVec3::Y) * 5.0, |(_, at)| at)
    }
}

/// The jets' pull on someone at `s` in the ship's axes, in those same axes. `vel` of the ship is added
/// by whoever asks.
pub(crate) fn tow(cabin: &Cabin, doors: &CabinDoors, s: DVec3) -> Option<Tow> {
    Some(Tow { vel: cabin.homeward(doors, s)?, up: DVec3::Y })
}
