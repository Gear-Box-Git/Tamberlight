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
/// How far out from an open door the hull gives way to its steps and sill, metres.
const PORCH: f64 = 3.5;

/// A way out: the middle of the opening and the direction out through it.
#[derive(Clone, Copy, Debug)]
pub struct Way {
    pub at: DVec3,
    pub out: DVec3,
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
        let out = ways.into_iter().min_by(|a, b| a.1.total_cmp(&b.1))?.0;
        Some(Way { at, out })
    }

    /// Whether a spot is in or just outside a way out that is open.
    pub fn in_doorway(&self, doors: &CabinDoors, at: DVec3) -> bool {
        self.by_door(doors, at, (-1.5, PORCH))
    }

    /// Whether a spot is on the inside of an open way out.
    pub fn past_door(&self, doors: &CabinDoors, at: DVec3) -> bool {
        self.by_door(doors, at, (-1.5, -0.6))
    }

    fn by_door(&self, doors: &CabinDoors, at: DVec3, reach: (f64, f64)) -> bool {
        self.doors.iter().filter(|d| d.is_outer() && doors.open(&d.name) >= WIDE).any(|d| {
            self.way_out(d).is_some_and(|w| {
                let off = at - w.at;
                let along = off.dot(w.out);
                let side = off.dot(w.out.cross(DVec3::Y)).abs();
                (reach.0..reach.1).contains(&along) && side < d.size[0] * 0.5 + 0.2 && off.y.abs() < d.size[1] * 0.5 + 0.4
            })
        })
    }

    /// The door to fly home to: through an airlock if there is one, else the nearest.
    fn home_door(&self, from: DVec3) -> Option<(&CabinDoor, Way)> {
        let ways = self.doors.iter().filter(|d| d.is_outer()).filter_map(|d| Some((d, self.way_out(d)?)));
        let lock = |d: &CabinDoor| d.joins.iter().any(|r| r.contains("lock"));
        ways.min_by(|a, b| (!lock(a.0), a.1.at.distance(from)).partial_cmp(&(!lock(b.0), b.1.at.distance(from))).expect("finite"))
    }

    /// Whether the straight way between two spots is clear of the hull by `CLEAR`.
    fn clear(&self, from: DVec3, to: DVec3) -> bool {
        let ball = Capsule { radius: CLEAR, height: CLEAR * 2.0 };
        !self.hull().iter().any(|sides| {
            let piece = Convex { sides: sides.clone(), centre: DVec3::ZERO, rot: glam::DQuat::IDENTITY, vel: DVec3::ZERO, spin: DVec3::ZERO };
            piece.crossed(ball, from, to - from)
        })
    }

    /// The next spot to fly to on the way home, and how fast to go. `None` when already in.
    pub fn homeward(&self, doors: &CabinDoors, s: DVec3) -> Option<DVec3> {
        // From afar, make for the ship. Which side to come round matters only close by, and she may turn.
        let far = s.length() - NEAR;
        if far > 0.0 {
            return Some(s.normalize() * -(3.0 + (2.0 * STOP * far).sqrt()).min(FAST));
        }
        let (door, way) = self.home_door(s)?;
        let off = s - way.at;
        let along = off.dot(way.out);
        let aside = (off - way.out * along).length();
        let porch = way.at + way.out * (CLEAR + 1.3);
        if along < CLEAR + 1.6 && along > -1.0 && aside < 0.8 {
            // In front of the door: in if it is open, else wait before it.
            let open = doors.open(&door.name) >= WIDE;
            let goal = if open && aside < 0.25 { way.at - way.out * 0.9 } else { way.at + way.out * f64::clamp(along, 1.0, 1.4) };
            let to = goal - s;
            return Some(to.clamp_length_max(SLOW));
        }
        let goal = if self.clear(s, porch) { porch } else { self.round(s, porch) };
        let left = (goal - s).length();
        // Round a corner without stopping at it.
        let slow = if goal == porch { 0.0 } else { 2.0 };
        Some((goal - s).normalize_or_zero() * (slow + (2.0 * STOP * left).sqrt()).min(FAST).min(left / tl_core::TICK_DT))
    }

    /// The best corner to turn at when the hull is in the way.
    fn round(&self, s: DVec3, porch: DVec3) -> DVec3 {
        let (lo, hi) = self.extent();
        let (lo, hi) = (lo - CLEAR * 2.0, hi + CLEAR * 2.0);
        let spots = (0..27).filter(|i| *i != 13).map(|i| {
            let pick = |k: i32, a: f64, b: f64| [a, (a + b) * 0.5, b][k as usize];
            DVec3::new(pick(i % 3, lo.x, hi.x), pick(i / 3 % 3, lo.y, hi.y), pick(i / 9, lo.z, hi.z))
        });
        let spots = spots.chain([porch + DVec3::Y * (hi.y - porch.y), porch + DVec3::Y * (lo.y - porch.y)]);
        let cost = |c: &DVec3| {
            // Standing at a corner already, look on from there.
            let blocked = if self.clear(*c, porch) { 0.0 } else { 60.0 };
            c.distance(s) + c.distance(porch) + blocked
        };
        let open = spots.filter(|c| c.distance(s) > 0.5 && self.clear(s, *c));
        // With no way in sight, straight away from the middle of the ship.
        open.min_by(|a, b| cost(a).total_cmp(&cost(b))).unwrap_or(s + s.normalize_or(DVec3::Y) * 5.0)
    }
}

/// The jets' pull on someone at `s` in the ship's axes, in those same axes. `vel` of the ship is added
/// by whoever asks.
pub(crate) fn tow(cabin: &Cabin, doors: &CabinDoors, s: DVec3) -> Option<Tow> {
    Some(Tow { vel: cabin.homeward(doors, s)?, up: DVec3::Y })
}
