//! Vantry's taxis: cabs that fly themselves from any tram platform to any other. The server says which
//! cab leaves for where and when, a little ahead, and from that everybody works out the same place for
//! it at every tick. `art/places/vantry/canyon.py` lays the ways and `client/places/taxis.gd` draws them.
//!
//! [`riding`], [`floor`] and [`ride`] are for everything in the town that people ride in, trams too.

use crate::place::Block;
use crate::tram::{line, secs, At, Size, SHUT, SLIDES};
use glam::{DQuat, DVec3};
use serde::Deserialize;
use std::sync::OnceLock;
use tl_core::{FrameId, Pose, Tick};
use tl_foot::FootState;
use tl_world::body::VANTRY;

pub const CABS: usize = 3;

#[derive(Debug, Deserialize)]
pub struct Air {
    size: Size,
    /// Seconds between two points of a way.
    step: f64,
    home: [usize; CABS],
    /// The middle of the list of places inside a cab, and how high one line of it is.
    pub panel: [f64; 3],
    pub row: f64,
    pub bays: Vec<Bay>,
    ways: Vec<Way>,
}
#[derive(Debug, Deserialize)]
pub struct Bay {
    pub name: String,
    at: [f64; 3],
    /// Degrees.
    yaw: f64,
    gate: [f64; 3],
    /// Beside the cab, where one waits for it.
    pub stand: [f64; 3],
}
#[derive(Debug, Deserialize)]
struct Way {
    from: usize,
    to: usize,
    fare: i64,
    /// Evenly in time: x, y, z and degrees.
    path: Vec<[f64; 4]>,
}

/// What a cab does: where it last came from, where it goes or stands, and when it set off.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Trip {
    pub from: usize,
    pub to: usize,
    pub at: Tick,
}
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Cabs(pub [Trip; CABS]);

impl Default for Cabs {
    fn default() -> Self {
        Self(air().home.map(|bay| Trip { from: bay, to: bay, at: Tick(0) }))
    }
}

pub fn air() -> &'static Air {
    static AIR: OnceLock<Air> = OnceLock::new();
    AIR.get_or_init(|| serde_json::from_str(include_str!("../../../client/assets/places/vantry_taxi.json")).expect("the taxis' ways"))
}

impl Air {
    fn way(&self, from: usize, to: usize) -> Option<&Way> {
        self.ways.iter().find(|w| (w.from, w.to) == (from, to))
    }
    pub fn fare(&self, from: usize, to: usize) -> Option<i64> {
        self.way(from, to).map(|w| w.fare)
    }
    /// How long a cab is in the air.
    pub fn seconds(&self, from: usize, to: usize) -> f64 {
        self.way(from, to).map_or(0.0, |w| (w.path.len() - 1) as f64 * self.step)
    }
    fn parked(&'static self, bay: usize) -> At {
        let b = &self.bays[bay];
        At { pos: b.at.into(), rot: DQuat::from_rotation_y(b.yaw.to_radians()), size: &self.size }
    }
    /// Someone on the stand beside a bay, looking at the cab.
    pub fn stand(&self, bay: usize) -> Pose {
        let b = &self.bays[bay];
        Pose { frame: FrameId::Body(VANTRY), pos: b.stand.into(), rot: DQuat::from_rotation_y((b.yaw + 180.0).to_radians()) }
    }
    /// Whether feet at `p` are in the hole that a cab lands in.
    pub fn under_a_cab(&'static self, bay: usize, p: DVec3) -> bool {
        let p = self.parked(bay).local(p);
        p.x.abs() < 3.1 && p.z > -1.1 && p.z < 1.1 && (-1.0..6.0).contains(&p.y)
    }
}

impl Trip {
    /// Seconds since it set off: below zero while its doors shut.
    fn since(&self, seconds: f64) -> f64 {
        seconds - secs(self.at)
    }
    /// Seconds until it stands again. Below zero, how long ago that was.
    pub fn left(&self, seconds: f64) -> f64 {
        air().seconds(self.from, self.to) - self.since(seconds)
    }
    /// The bay it stands in with its doors open.
    pub fn stands(&self, seconds: f64) -> Option<usize> {
        self.calls(seconds).map(|c| c.0)
    }
    /// The bay it stands in with nowhere to go yet.
    pub fn waits(&self, seconds: f64) -> Option<usize> {
        self.stands(seconds).filter(|bay| *bay == self.to)
    }
    /// The bay, and how many seconds the doors are from being shut, before or after.
    fn calls(&self, seconds: f64) -> Option<(usize, f64)> {
        if self.from == self.to {
            return Some((self.to, f64::MAX));
        }
        let (before, after) = (-self.since(seconds) - SHUT, -self.left(seconds) - SHUT / 2.0);
        if before > 0.0 { Some((self.from, before)) } else { (after > 0.0).then_some((self.to, after)) }
    }
    /// Where the middle of its floor is, in the town's axes, and which way it points.
    pub fn place(&self, seconds: f64) -> At {
        let (air, t) = (air(), self.since(seconds));
        let Some(w) = air.way(self.from, self.to).filter(|_| t > 0.0 && self.left(seconds) > 0.0) else {
            return air.parked(if t > 0.0 { self.to } else { self.from });
        };
        let x = t / air.step;
        let k = (x as usize).min(w.path.len() - 2);
        let p = |i: isize| glam::DVec4::from(w.path[(k as isize + i).clamp(0, w.path.len() as isize - 1) as usize]);
        let (a, b, c, d, u) = (p(-1), p(0), p(1), p(2), x - k as f64);
        // A curve through the points, so that nothing jerks at them.
        let at = b + 0.5 * u * (c - a + u * (2.0 * a - 5.0 * b + 4.0 * c - d + u * (3.0 * (b - c) + d - a)));
        At { pos: at.truncate(), rot: DQuat::from_rotation_y(at.w.to_radians()), size: &air.size }
    }
    /// How far its doors are drawn open, 0 to 1.
    pub fn doors(&self, seconds: f64) -> f64 {
        self.calls(seconds).map_or(0.0, |c| (c.1 / SLIDES).min(1.0))
    }
}

impl Cabs {
    pub fn set(&mut self, cab: u8, from: u8, to: u8, at: Tick) {
        let (from, to, n) = (from as usize, to as usize, air().bays.len());
        if let Some(t) = self.0.get_mut(cab as usize).filter(|_| from < n && to < n) {
            *t = Trip { from, to, at };
        }
    }
    /// How far the gate of a bay is open, 0 to 1.
    pub fn gate(&self, bay: usize, seconds: f64) -> f64 {
        self.0.iter().filter(|t| t.stands(seconds) == Some(bay)).map(|t| t.doors(seconds)).fold(0.0, f64::max)
    }
    /// The cab that someone with their feet at `p` of the town is in.
    pub fn riding(&self, p: DVec3, seconds: f64) -> Option<usize> {
        self.0.iter().position(|t| t.place(seconds).holds(p))
    }
}

/// The tram or the cab that someone with their feet at `p` of the town rides in, and where it is. Cabs
/// are numbered on from the trams.
pub fn riding(cabs: &Cabs, p: DVec3, seconds: f64) -> Option<(usize, At)> {
    line().riding(p, seconds).or_else(|| cabs.riding(p, seconds).map(|n| (line().cars.len() + n, cabs.0[n].place(seconds))))
}
/// Where the tram or cab that [`riding`] gave this number is.
pub fn floor(cabs: &Cabs, n: usize, seconds: f64) -> At {
    match n.checked_sub(line().cars.len()) {
        Some(cab) => cabs.0[cab].place(seconds),
        None => line().car_at(n, seconds),
    }
}

/// Takes someone along who was in a tram or a cab a tick ago. Says which.
pub(crate) fn carry(s: &mut FootState, cabs: &Cabs, tick: Tick) -> Option<usize> {
    ride(s, cabs, Tick(tick.0.saturating_sub(1)), tick)
}

/// Takes someone along who was in a tram or a cab at one tick to where it is at another, as they stood.
/// For a game that stalled and leaves ticks out.
pub fn ride(s: &mut FootState, cabs: &Cabs, from: Tick, to: Tick) -> Option<usize> {
    if s.frame != FrameId::Body(VANTRY) {
        return None;
    }
    let (n, was) = riding(cabs, s.pos, secs(from))?;
    let is = floor(cabs, n, secs(to));
    s.pos = is.pos + is.rot * was.local(s.pos);
    let turn = is.rot * was.rot.inverse();
    s.basis = (turn * s.basis).normalize();
    (s.vel, s.floor_vel) = (turn * s.vel, DVec3::ZERO);
    Some(n)
}

/// Where someone gets out who leaves the game in a tram or a cab: the nearest stop, or where the cab was
/// going. It will be somewhere else when they are back, and they would be left high over the canyon.
pub fn ashore(pose: &Pose, cabs: &Cabs, tick: Tick) -> Option<Pose> {
    if pose.frame != FrameId::Body(VANTRY) {
        return None;
    }
    let (n, _) = riding(cabs, pose.pos, secs(tick))?;
    match n.checked_sub(line().cars.len()) {
        Some(cab) => Some(air().stand(cabs.0[cab].to)),
        None => Some(line().nearest(pose)),
    }
}

/// What is solid of the cabs and the gates near a spot of the town.
pub(crate) fn near(cabs: &Cabs, mid: DVec3, reach: f64, tick: Tick) -> Vec<Block> {
    let (air, t) = (air(), secs(tick));
    let shut = air.bays.iter().enumerate().filter(|(i, b)| DVec3::from(b.gate).distance(mid) < reach + 4.0 && cabs.gate(*i, t) == 0.0);
    let gate = |b: &Bay| Block { at: DVec3::from(b.gate) + DVec3::Y * 1.2, half: DVec3::new(air.size.gate, 1.2, 0.04), rot: DQuat::from_rotation_y(b.yaw.to_radians()), point: None };
    let mut out: Vec<_> = shut.map(|(_, b)| gate(b)).collect();
    let close = cabs.0.iter().map(|c| (c, c.place(t))).filter(|(_, at)| at.pos.distance(mid) < reach + 6.0);
    out.extend(close.flat_map(|(c, at)| at.blocks(c.stands(t).is_some())));
    out
}
