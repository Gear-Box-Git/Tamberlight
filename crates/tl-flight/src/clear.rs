//! How a ship that flies itself keeps clear of things. `tl-sim` looks round and fills in [`Around`];
//! here the autopilot bends what it was about to do so that it can always still stop or climb in time.

use crate::aero::smooth;
use glam::DVec3;
use serde::{Deserialize, Serialize};

/// The most things at once that a ship minds.
pub const MOST: usize = 4;
/// Places ahead at which the height of the land is known.
pub const LOOKS: usize = 12;

/// What is round a ship that flies itself, in the frame of its pose. Empty for one that a person flies.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Around {
    /// Other ships and rocks, the most pressing first.
    pub near: [Option<Near>; MOST],
    pub land: Option<Ahead>,
    /// A corner to go round on the way to a hangar.
    pub via: Option<Via>,
    /// The bay that the pad is in, if ships come down into it through its roof.
    pub roof: Option<Roof>,
}

/// Something that a ship could run into.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Near {
    /// From its nearest point to the ship's, length 1.
    pub away: DVec3,
    /// Metres between the two.
    pub gap: f64,
    pub vel: DVec3,
    /// Its middle, seen from the ship's, and how far it reaches from there.
    pub at: DVec3,
    pub size: f64,
    /// It stands still, so less room will do.
    pub still: bool,
}

/// How high the land and the roofs on it come along the way the ship is moving.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Ahead {
    /// Metres from one look to the next. The first is one step ahead.
    pub step: f64,
    /// Metres above the ship's middle, less than 0 below it.
    pub tops: [f64; LOOKS],
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Via {
    pub to: DVec3,
    /// Fastest to go there, m/s.
    pub most: f64,
}

/// A hangar on the ground, whose roof slides open.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Roof {
    /// Metres from the pad up to the highest part of the bay.
    pub top: f64,
    /// The roof is not fully open, or there is a ship in the bay.
    pub shut: bool,
}

/// Room to leave, metres: round something that moves, round something that stands still, and over a
/// ship that stands where this one wants to land.
const ROOM: f64 = 20.0;
const ROOM_STILL: f64 = 16.0;
const ROOM_WAITING: f64 = 30.0;
/// Fastest to slip sideways round something, and to back away from it, m/s.
const SLIP: f64 = 12.0;
const BACK: f64 = 4.0;

/// Nearer than this, metres, nobody drops fast towards another.
const SHORT_DROP: f64 = 2_000.0;

/// Seconds ahead in which a ship on its wings minds another.
const SOON: f64 = 25.0;
/// Room to leave between two that cannot stop, metres.
const PASS: f64 = 120.0;
/// Two whose speeds differ by less than this, m/s, fly together, and keep this far apart, metres.
const TOGETHER: f64 = 40.0;
const APART: f64 = 80.0;
/// Climb, m/s, that the land ahead may ask for before the ship slows down for it instead.
const EASY_CLIMB: f64 = 35.0;

impl Near {
    /// Whether the place the ship is going, seen from the ship, is taken by this.
    fn on(&self, to: DVec3) -> bool {
        self.at.distance(to) < self.size.max(25.0)
    }

    /// Whether a ship that goes this fast, no further aside than over `to`, passes it with room to
    /// spare. What stands beside the pad is no reason to stop over it.
    fn missed_by(&self, speed: DVec3, to: DVec3, up: DVec3) -> bool {
        // One that moves may still turn.
        let reach = self.size + if self.still { ROOM_STILL * 0.5 } else { ROOM + self.at.length() * 0.01 };
        let near = |from: DVec3, speed: DVec3, most: f64| {
            let when = (self.at - from).dot(speed) / speed.length_squared().max(1e-9);
            self.at.distance(from + speed * when.clamp(0.0, most))
        };
        if !self.still {
            return near(DVec3::ZERO, speed - self.vel, f64::INFINITY) > reach;
        }
        let speed = speed - self.vel;
        let (aside, flat) = (to.reject_from_normalized(up), speed.reject_from_normalized(up));
        let over = if flat.dot(aside) > 0.0 { aside.length_squared() / flat.dot(aside) } else { f64::INFINITY };
        let first = near(DVec3::ZERO, speed, over);
        first > reach && (over.is_infinite() || near(speed * over, speed - flat, f64::INFINITY) > reach)
    }
}

impl Around {
    /// The nearest thing to the speed `want` that does not run into anything. `brake` is how hard the
    /// ship can push any way, m/s², and `to` is where it is going, seen from where it is.
    pub fn keep_clear(&self, want: DVec3, to: DVec3, up: DVec3, brake: f64) -> DVec3 {
        let mut out = want;
        // Away from one can be towards another.
        for _ in 0..3 {
            for n in self.near.iter().flatten() {
                let taken = n.on(to);
                if !taken && n.missed_by(out, to, up) {
                    continue;
                }
                let spare = n.gap - if taken { ROOM_WAITING } else if n.still { ROOM_STILL } else { ROOM };
                // Half of the brakes: the other one may be speeding up.
                let most = if spare > 0.0 { (brake * spare).sqrt().min(spare * 0.35) } else { (spare * 0.35).max(-BACK) };
                let over = -(out - n.vel).dot(n.away) - most;
                if over <= 0.0 {
                    continue;
                }
                out += n.away * over;
                if taken || to.dot(n.away) >= 0.0 {
                    continue;
                }
                // Round it on the side the way already leans to. Two that meet head on both go right.
                let side = to.normalize_or_zero().reject_from_normalized(n.away);
                let right = (-n.away).cross(up).try_normalize().unwrap_or_else(|| n.away.any_orthonormal_vector());
                let side = if side.length() > 0.15 { side.normalize() } else { right };
                let now = (out - n.vel).dot(side);
                out += side * (over.min(SLIP) - now).max(0.0);
            }
        }
        out
    }

    /// Whether anything is under the ship for a fast drop to hit: straight to `to`, which is where the
    /// drop ends, well above those that stand on the ground. One far below has time to land first.
    pub fn below(&self, to: DVec3, vel: DVec3) -> bool {
        self.near.iter().flatten().any(|n| {
            let part = (n.at.dot(to) / to.length_squared().max(1.0)).clamp(0.0, 1.0);
            let far = n.at.length();
            let closing = (vel - n.vel).dot(n.at) / far.max(1.0);
            far < SHORT_DROP + closing.max(0.0) * 10.0 && n.at.distance(to * part) < n.size + ROOM_WAITING
        })
    }

    /// For a ship on its wings, which cannot stop: how much steeper to climb, as an angle, and how far
    /// to bank, positive left, to pass what it is about to meet.
    pub fn dodge(&self, vel: DVec3, up: DVec3) -> (f64, f64) {
        let mut out = (0.0, 0.0);
        let right = vel.cross(up).normalize_or_zero();
        for n in self.near.iter().flatten() {
            let speed = n.vel - vel;
            if speed.length() < TOGETHER {
                // Two that fly the same way drift together too slowly to see it coming: keep a distance.
                let much = (1.0 - n.gap / APART).clamp(0.0, 1.0);
                let (beside, over) = (n.at.dot(right), -n.at.dot(up));
                if beside.abs() > over.abs().max(10.0) {
                    out.1 += much * 0.5 * beside.signum();
                } else {
                    // The one behind goes over.
                    out.0 += much * if over > 1.0 || over > -1.0 && n.at.dot(vel) > 0.0 { 0.25 } else { -0.12 };
                }
                continue;
            }
            let when = -n.at.dot(speed) / speed.length_squared().max(1.0);
            if !(0.0..SOON).contains(&when) {
                continue;
            }
            let miss = n.at + speed * when;
            let reach = (n.at.length() - n.gap).max(0.0) + PASS;
            if miss.length() > reach {
                continue;
            }
            let much = smooth((SOON - when) / (SOON * 0.5)) * (1.0 - miss.length() / reach).max(0.3);
            // Whoever passes over goes higher still.
            let over = -miss.dot(up);
            out.0 += much * if over >= 0.0 { 0.35 } else { -0.15 };
            if over.abs() < 30.0 {
                out.1 -= much * 0.7;
            }
        }
        out
    }

    /// Least climb, m/s, to keep `room` metres over the land ahead at this speed over the ground, and
    /// the fastest to go so that the climb can be done.
    pub fn over_land(&self, speed: f64, room: f64) -> (f64, f64) {
        let (mut climb, mut most) = (f64::NEG_INFINITY, f64::INFINITY);
        let Some(land) = &self.land else { return (climb, most) };
        for (i, top) in land.tops.iter().enumerate() {
            let (far, need) = ((i + 1) as f64 * land.step, top + room);
            climb = climb.max(need / (far / speed.max(1.0) - 3.0).max(1.0));
            if need > 0.0 {
                most = most.min((far * EASY_CLIMB / need).max(5.0));
            }
        }
        (climb, most)
    }
}

/// The way from outside a ball to a place outside it, past the ball if it is between them.
pub fn around(middle: DVec3, room: f64, up: DVec3, pos: DVec3, goal: DVec3) -> DVec3 {
    let (to, from) = (goal - pos, pos - middle);
    let part = (-from.dot(to) / to.length_squared().max(1e-9)).clamp(0.0, 1.0);
    let nearest = from + to * part;
    if nearest.length() >= room {
        return to;
    }
    // Round the side it already leans to, or over the top.
    let side = nearest.reject_from(to).try_normalize().unwrap_or_else(|| (up + to.any_orthonormal_vector() * 1e-3).reject_from(to).normalize());
    let mut way = side * room * 1.25 - from;
    let out = from.normalize_or(up);
    let down = way.dot(out);
    if from.length() < room * 1.12 && down < 0.0 {
        // Along the ball, not into it.
        way -= out * down;
        way = way.try_normalize().unwrap_or(side) * 40.0 + out * 2.0;
    }
    way
}
