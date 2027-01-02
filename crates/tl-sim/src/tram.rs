//! Vantry's cable cars. Where each is depends on the world's clock alone, so the server and every player
//! work it out for themselves and nothing is sent. `art/places/vantry/canyon.py` lays the line, and
//! `client/places/tram.gd` draws the cars where this says.
//!
//! A car goes 0.3 m in a tick, and its walls with it. Whoever is inside is taken along first, and then
//! walks about in it as if it stood still.

use crate::place::Block;
use glam::{DQuat, DVec3};
use serde::Deserialize;
use std::sync::OnceLock;
use tl_core::{FrameId, Pose, Tick, TICK_DT};
use tl_foot::FootState;
use tl_world::body::VANTRY;

#[derive(Debug, Deserialize)]
pub struct Line {
    pub lap_seconds: f64,
    ease: f64,
    pub stops: Vec<Stop>,
    /// The stop each leg sets off from.
    pub order: Vec<usize>,
    /// The part of the wait at an end of the line in which a car goes round the wheel, from 0 to 1.
    turns: [f64; 2],
    car: Size,
    legs: Vec<Leg>,
    pub cars: Vec<Car>,
    /// Seconds, x, y, z and degrees, as `canyon.py` works them out.
    pub samples: Vec<[f64; 5]>,
}
#[derive(Debug, Deserialize)]
pub struct Stop {
    pub name: String,
    pub at: [f64; 3],
    /// Degrees.
    pub yaw: f64,
}
/// A car, measured from its grip on the cable. +X is ahead, and the doorway is on the -Z side.
#[derive(Debug, Deserialize)]
struct Size {
    floor: f64,
    /// Half its length inside, its height, and half its width.
    room: [f64; 3],
    /// Half the width of the doorway, and of the gates.
    doorway: f64,
    gate: f64,
    /// Half the thickness of a wall.
    wall: f64,
    /// Half its length, its height, and half its depth.
    bench: [f64; 3],
}
#[derive(Debug, Deserialize)]
struct Leg {
    /// Points the same distance apart.
    path: Vec<[f64; 3]>,
    /// How long a car stands at the stop before it.
    wait: f64,
    start: f64,
    seconds: f64,
    /// The way round the wheel before it: x, y, z and degrees, evenly in time.
    #[serde(default)]
    turn: Vec<[f64; 4]>,
}
#[derive(Debug, Deserialize)]
pub struct Car {
    pub offset: f64,
}

/// Where the grip on the cable is, and which way the car points.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct At {
    pub pos: DVec3,
    pub rot: DQuat,
}

/// Doors shut this long before a car moves, and open this long after it stands.
const SHUT: f64 = 1.5;
/// How long a door takes to slide.
const SLIDES: f64 = 0.7;

fn secs(tick: Tick) -> f64 {
    tick.0 as f64 * TICK_DT
}

pub fn line() -> &'static Line {
    static LINE: OnceLock<Line> = OnceLock::new();
    LINE.get_or_init(|| serde_json::from_str(include_str!("../../../client/assets/places/vantry_tram.json")).expect("the tram's line"))
}

fn on(path: &[[f64; 3]], x: f64) -> DVec3 {
    let x = x.clamp(0.0, (path.len() - 1) as f64);
    let k = (x as usize).min(path.len() - 2);
    DVec3::from(path[k]).lerp(path[k + 1].into(), x - k as f64)
}
fn heading(a: DVec3, b: DVec3) -> f64 {
    (a.z - b.z).atan2(b.x - a.x)
}

impl Line {
    /// Which leg a car is on, or waits to begin, and how many seconds ago that began. Below zero it waits.
    fn leg(&self, t: f64) -> (usize, f64) {
        let t = t.rem_euclid(self.lap_seconds);
        let i = self.legs.iter().rposition(|l| l.start - l.wait <= t).unwrap_or(0);
        (i, t - self.legs[i].start)
    }
    /// How far round an end of the line a car is, 0 to 1, when it waits to begin a leg there.
    fn round(&self, leg: usize, since: f64) -> Option<f64> {
        let (l, [from, to]) = (&self.legs[leg], self.turns);
        (!l.turn.is_empty() && since < 0.0).then(|| ((since / l.wait + 1.0 - from) / (to - from)).clamp(0.0, 1.0))
    }

    /// Where a car is this many seconds into the lap. The same sum as `car_at` in `canyon.py`.
    pub fn at(&self, t: f64) -> At {
        let (i, since) = self.leg(t);
        let leg = &self.legs[i];
        let turned = |pos, yaw| At { pos, rot: DQuat::from_rotation_y(yaw) };
        if let Some(w) = self.round(i, since) {
            let x = w * w * (3.0 - 2.0 * w) * (leg.turn.len() - 1) as f64;
            let k = (x as usize).min(leg.turn.len() - 2);
            let ([ax, ay, az, a], [bx, by, bz, b]) = (leg.turn[k], leg.turn[k + 1]);
            let part = x - k as f64;
            return turned(DVec3::new(ax, ay, az).lerp(DVec3::new(bx, by, bz), part), (a + (b - a) * part).to_radians());
        }
        let (u, e) = ((since / leg.seconds).clamp(0.0, 1.0), self.ease);
        let s = if u < e {
            u * u / (2.0 * e)
        } else if u > 1.0 - e {
            1.0 - e - (1.0 - u).powi(2) / (2.0 * e)
        } else {
            u - e / 2.0
        } / (1.0 - e);
        let x = s * (leg.path.len() - 1) as f64;
        turned(on(&leg.path, x), heading(on(&leg.path, x - 2.0), on(&leg.path, x + 2.0)))
    }

    pub fn car_at(&self, n: usize, seconds: f64) -> At {
        self.at(seconds + self.cars[n].offset)
    }
    pub fn car(&self, n: usize, tick: Tick) -> At {
        self.car_at(n, secs(tick))
    }

    /// The stop a car stands at with its doors open, whether it is on its way out from the port, and how
    /// many seconds the doors are from being shut, before or after.
    fn calls(&self, n: usize, seconds: f64) -> Option<(usize, bool, f64)> {
        let (i, since) = self.leg(seconds + self.cars[n].offset);
        let (wait, [from, to]) = (self.legs[i].wait, self.turns);
        let (been, left) = (wait + since, -since);
        // Whoever waits at an end for the turn to be over waits on the other side.
        let (out, been, left) = match self.round(i, since) {
            Some(0.0) => (self.order[i] != 0, been, wait * from - been),
            Some(1.0) => (self.order[i] == 0, been - wait * to, left),
            Some(_) => return None,
            None => (self.order[(i + 1) % self.order.len()] > self.order[i], been, left),
        };
        let spare = been.min(left) - SHUT;
        (spare > 0.0).then_some((self.order[i], out, spare))
    }
    /// How far the doors of a car are drawn open, 0 to 1. They are out of the way only while this is above 0.
    pub fn doors(&self, n: usize, seconds: f64) -> f64 {
        self.calls(n, seconds).map_or(0.0, |c| (c.2 / SLIDES).min(1.0))
    }
    /// The same for the gates of a stop, on the way out from the port and on the way back.
    pub fn gates(&self, stop: usize, seconds: f64) -> [f64; 2] {
        [true, false].map(|side| {
            let here = (0..self.cars.len()).filter_map(|n| self.calls(n, seconds)).filter(|c| (c.0, c.1) == (stop, side));
            here.map(|c| (c.2 / SLIDES).min(1.0)).fold(0.0, f64::max)
        })
    }
    /// The car that someone with their feet at `p` of the town rides in, and where they are in it.
    pub fn riding(&self, p: DVec3, seconds: f64) -> Option<(usize, At)> {
        (0..self.cars.len()).map(|n| (n, self.car_at(n, seconds))).find(|(_, c)| c.holds(p))
    }
    pub fn open(&self, n: usize, tick: Tick) -> bool {
        self.calls(n, secs(tick)).is_some()
    }

    /// The gate of a platform that has no car behind it, in the town's axes.
    fn gate(&self, stop: usize, out: bool) -> Block {
        let s = &self.stops[stop];
        let rot = DQuat::from_rotation_y(s.yaw.to_radians());
        let side = if out { 2.1 } else { -2.1 };
        Block { at: DVec3::from(s.at) + rot * DVec3::new(0.0, 1.2, side), half: DVec3::new(self.car.gate, 1.2, 0.04), rot, point: None }
    }
}

impl At {
    pub fn local(&self, p: DVec3) -> DVec3 {
        self.rot.inverse() * (p - self.pos)
    }
    /// Whether feet at `p`, in the town's axes, are inside.
    pub fn holds(&self, p: DVec3) -> bool {
        let (p, c) = (self.local(p), &line().car);
        p.x.abs() < c.room[0] && p.z.abs() < c.room[2] + c.wall && (c.floor - 0.3..c.floor + c.room[1]).contains(&p.y)
    }
    /// Where a spot of the floor is, in the town's axes.
    pub fn floor(&self, x: f64, z: f64) -> DVec3 {
        self.pos + self.rot * DVec3::new(x, line().car.floor, z)
    }
    /// The solid parts, in the town's axes.
    fn blocks(&self, open: bool) -> Vec<Block> {
        let c = &line().car;
        let [long, high, wide] = c.room;
        let b = |at: [f64; 3], half: [f64; 3]| Block { at: self.pos + self.rot * DVec3::from(at), half: half.into(), rot: self.rot, point: None };
        let (mid, half, out) = (c.floor + high / 2.0, high / 2.0, wide + c.wall);
        let side = (long - c.doorway) / 2.0;
        let mut all = vec![
            b([0.0, c.floor - 0.15, 0.0], [long + 2.0 * c.wall, 0.15, wide + 2.0 * c.wall]),
            b([0.0, c.floor + high + 0.15, 0.0], [long + 2.0 * c.wall, 0.15, wide + 2.0 * c.wall]),
            b([0.0, mid, out], [long, half, c.wall]),
            b([0.0, c.floor + c.bench[1] / 2.0, wide - c.bench[2]], [c.bench[0], c.bench[1] / 2.0, c.bench[2]]),
        ];
        for s in [-1.0, 1.0] {
            all.push(b([s * (long + c.wall), mid, 0.0], [c.wall, half, wide + 2.0 * c.wall]));
            all.push(b([s * (c.doorway + side), mid, -out], [side, half, c.wall]));
        }
        if !open {
            all.push(b([0.0, mid, -out], [c.doorway, half, c.wall]));
        }
        all
    }
}

/// Takes someone along who was in a car a tick ago. Says which car.
pub(crate) fn carry(s: &mut FootState, tick: Tick) -> Option<usize> {
    ride(s, Tick(tick.0.saturating_sub(1)), tick)
}

/// Takes someone along who was in a car at one tick to where it is at another, as they stood.
/// For a game that stalled and leaves ticks out.
pub fn ride(s: &mut FootState, from: Tick, to: Tick) -> Option<usize> {
    if s.frame != FrameId::Body(VANTRY) {
        return None;
    }
    let (n, was) = line().riding(s.pos, secs(from))?;
    let is = line().car(n, to);
    s.pos = is.pos + is.rot * was.local(s.pos);
    let turn = is.rot * was.rot.inverse();
    s.basis = (turn * s.basis).normalize();
    (s.vel, s.floor_vel) = (turn * s.vel, DVec3::ZERO);
    Some(n)
}

/// The platform of the nearest stop, for someone who leaves the game in a car. It will be somewhere else
/// when they are back, and they would be left high over the canyon.
pub fn ashore(pose: &Pose, tick: Tick) -> Option<Pose> {
    if pose.frame != FrameId::Body(VANTRY) {
        return None;
    }
    line().riding(pose.pos, secs(tick))?;
    let stop = line().stops.iter().min_by(|a, b| DVec3::from(a.at).distance(pose.pos).total_cmp(&DVec3::from(b.at).distance(pose.pos)))?;
    Some(Pose { pos: DVec3::from(stop.at) + DQuat::from_rotation_y(stop.yaw.to_radians()) * DVec3::new(0.0, 0.0, 1.2), ..*pose })
}

/// What is solid of the cars and the gates near a spot of the town.
pub(crate) fn near(mid: DVec3, reach: f64, tick: Tick) -> Vec<Block> {
    let line = line();
    let mut out = Vec::new();
    for (i, _) in line.stops.iter().enumerate().filter(|(_, s)| DVec3::from(s.at).distance(mid) < reach + 4.0) {
        for side in [false, true] {
            if (0..line.cars.len()).all(|n| line.calls(n, secs(tick)).is_none_or(|c| (c.0, c.1) != (i, side))) {
                out.push(line.gate(i, side));
            }
        }
    }
    let close = (0..line.cars.len()).map(|n| (n, line.car(n, tick))).filter(|(_, c)| c.pos.distance(mid) < reach + 12.0);
    out.extend(close.flat_map(|(n, c)| c.blocks(line.open(n, tick))));
    out
}
