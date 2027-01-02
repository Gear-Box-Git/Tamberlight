//! The lights that a tower means when it says "follow the lights": small lamps that hang in two rows along
//! a way a ship can fly, to the pad, hangar or port it was given, and a ring of them round where it stops.

use crate::{avoid::rim, docks::ports, pads::{pad_list, Pad, Size}, scene::scene};
use glam::{DQuat, DVec3};
use std::f64::consts::TAU;
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_world::{Environment, World};

/// Metres between one pair of lamps and the next: near the pad, and further out.
const APART: (f64, f64) = (40.0, 100.0);
/// Near is nearer than this, metres.
const NEAR: f64 = 500.0;
/// How far over land the lamps reach, metres.
const REACH: f64 = 2_400.0;
/// How far straight out of a hangar or port they go at least, metres.
const STRAIGHT: f64 = 1_200.0;
/// The same for a ship that leaves: by then she is free.
const AWAY: f64 = 450.0;
/// Room between a station, arms and all, and the lamps that lead round it, metres.
const ROUND: f64 = 60.0;
/// They lead round a station until a ship this far off their end, as an angle, can see them all.
const IN_SIGHT: f64 = 0.5;
/// Over the roof of a hangar in the ground, and over an open pad, the rows end this high, metres.
const OVER: f64 = 12.0;
/// The rows never come down flatter than this, rise over run.
const SLOPE: f64 = 0.14;
/// Of the ways in over land, one this much less steep, as an angle, is worth going round for, per radian.
const DETOUR: f64 = 0.3;
/// The rows are at least this far from their middle, metres.
const ASIDE: f64 = 10.0;
/// Lamps round a pad are this far apart, metres.
const EDGE: f64 = 6.0;

/// All in the station's own frame.
#[derive(Clone, Debug, PartialEq)]
pub struct Lamps {
    /// Left and right, by pairs, the one at the pad first.
    pub rows: Vec<[DVec3; 2]>,
    /// Round the pad, on its floor. Empty at a docking port.
    pub edge: Vec<DVec3>,
    pub up: DVec3,
}

/// The lamps for a berth, as [`crate::berths`] counts them, for a ship that is `from` there in the station's
/// frame and has `half` its width. One that leaves is shown only the way straight out of a hangar. Slow: work it out once.
pub fn lamps(world: &World, station: u16, berth: u16, from: DVec3, half: f64, leaving: bool) -> Option<Lamps> {
    let pads = pad_list(station);
    let pad = pads.get(usize::from(berth));
    let there = match pad {
        Some(p) => p.pose,
        None => ports().iter().map(|p| p.pose).filter(|p| p.frame == FrameId::Body(station)).nth(usize::from(berth) - pads.len())?,
    };
    let on_land = world.anchor(station).is_some_and(|a| matches!(a.frame, FrameId::Body(_)));
    let way = match pad {
        Some(pad) if on_land => down_to(world, station, pad, from),
        _ => out_of(&there, pad.map_or(0.0, crate::pads::way_out), from, leaving),
    };
    let aside = (half + 5.0).max(ASIDE);
    let rows = spaced(&way).into_iter().map(|(at, along)| {
        let right = along.cross(there.up()).try_normalize().unwrap_or(there.rot * DVec3::X);
        [at - right * aside, at + right * aside]
    });
    Some(Lamps { rows: rows.collect(), edge: pad.map_or_else(Vec::new, edge), up: there.up() })
}

/// From over a pad on the ground up and away, clear of land and roofs, towards the ship or to whichever side near
/// that is the least steep: down a canyon, not over its wall.
fn down_to(world: &World, station: u16, pad: &Pad, from: DVec3) -> Vec<DVec3> {
    let (there, up) = (pad.pose, pad.pose.up());
    let roof = pad.bay.map_or(0.0, |i| scene()[i].pose.pos.y + scene()[i].top - there.pos.y);
    let start = there.pos + up * (roof + OVER);
    let ahead = (from - there.pos).reject_from_normalized(up).try_normalize().unwrap_or(there.forward());
    let houses: Vec<_> = scene().iter().filter(|b| b.pose.frame == there.frame).collect();
    let steep = |way: DVec3| {
        let steps = (REACH / NEAR_STEP) as u32;
        let beside = way.cross(up) * ABREAST;
        (1..=steps).flat_map(|i| [-1.0, 0.0, 1.0].map(|side| (f64::from(i) * NEAR_STEP, side))).fold(SLOPE, |most, (far, side)| {
            let at = start + way * far + beside * side;
            let roofs = houses.iter().filter(|b| b.pose.pos.distance(at) < b.reach + 500.0).filter_map(|b| b.roof(at));
            let top = roofs.fold(land(world, station, at).unwrap_or(f64::MIN), f64::max);
            most.max((top + (12.0 + far * 0.08).min(35.0) - start.y) / (far - NOSE).max(NEAR_STEP))
        })
    };
    let ways = (-5..=5).map(|i| f64::from(i) * 0.26).map(|turn| {
        let way = DQuat::from_axis_angle(up, turn) * ahead;
        let slope = steep(way);
        (slope.atan() + turn.abs() * DETOUR, way, slope)
    });
    let Some((_, way, slope)) = ways.min_by(|a, b| a.0.total_cmp(&b.0)) else { return vec![] };
    vec![start, start + (way + up * slope) * REACH]
}

/// Metres from one look at the land and roofs to the next: a pipe across the canyon is 7 m wide.
const NEAR_STEP: f64 = 6.0;
/// And how far to either side of the middle to look, metres.
const ABREAST: f64 = 16.0;
/// A ship's nose is this far ahead of its middle, and has to be over a wall first, metres.
const NOSE: f64 = 16.0;

/// How high the land is at a place in a town's frame.
fn land(world: &World, station: u16, at: DVec3) -> Option<f64> {
    let host = world.anchor(station)?.frame;
    let FrameId::Body(moon) = host else { return None };
    let spot = Pose { frame: FrameId::Body(station), pos: at, rot: DQuat::IDENTITY };
    // It turns with its moon, so any tick gives the same answer.
    let (p, _) = world.change_frame(&spot, &Velocity::default(), host, Tick(0))?;
    Some(at.y + world.body(moon)?.radius + world.height(moon, p.pos.normalize()) - p.pos.length())
}

/// Straight out of a hangar's door or a port, and then round the station to the side that the ship is on.
fn out_of(there: &Pose, door: f64, from: DVec3, leaving: bool) -> Vec<DVec3> {
    let out = there.forward();
    let start = there.pos + there.up() + out * (door + 8.0);
    if leaving {
        return vec![start, start + out * AWAY];
    }
    let reach = scene().iter().filter(|b| b.pose.frame == there.frame).map(|b| b.pose.pos.length() + b.reach);
    let room = reach.fold(rim(there.frame), f64::max) + ROUND;
    // Where the straight part leaves the ball round all of it.
    let along = start.dot(out);
    let far = ((along * along + room * room - start.length_squared()).max(0.0).sqrt() - along).max(STRAIGHT);
    let end = start + out * far;
    let mut way = vec![start, end];
    let (a, b) = (end.normalize(), from.normalize_or(out));
    let axis = a.cross(b).try_normalize().unwrap_or_else(|| a.any_orthonormal_vector());
    let turn = a.angle_between(b) - IN_SIGHT;
    let steps = (turn / 0.2).ceil().max(0.0) as u32;
    way.extend((1..=steps).map(|i| DQuat::from_axis_angle(axis, turn * f64::from(i) / f64::from(steps)) * end));
    way
}

/// Places along a way, and which way it goes there.
fn spaced(way: &[DVec3]) -> Vec<(DVec3, DVec3)> {
    let mut all = vec![];
    let (mut gone, mut next) = (0.0, 0.0);
    for w in way.windows(2) {
        let (long, along) = (w[0].distance(w[1]), (w[1] - w[0]).normalize_or_zero());
        while next <= gone + long {
            all.push((w[0] + along * (next - gone), along));
            next += if next < NEAR { APART.0 } else { APART.1 };
        }
        gone += long;
    }
    all
}

/// Round where the ship stops: a circle on an open pad, and in a hangar most of its floor, its corners cut.
fn edge(pad: &Pad) -> Vec<DVec3> {
    let circle = |r: f64| (0..=48).map(|i| (f64::from(i) / 48.0 * TAU).sin_cos()).map(|(s, c)| DVec3::new(r * c, 0.08, r * s)).collect();
    let floor = |x: f64, z: f64| {
        let (a, b) = (x - CUT, z - CUT);
        [(x, b), (a, z), (-a, z), (-x, b), (-x, -b), (-a, -z), (a, -z), (x, -b), (x, b)].map(|(x, z)| DVec3::new(x, 0.08, z)).to_vec()
    };
    let line: Vec<DVec3> = match (pad.size, pad.bay) {
        (Size::Medium, None) => circle(20.0),
        (_, None) => circle(11.0),
        (Size::Small, _) => floor(9.0, 12.5),
        (Size::Medium, _) => floor(14.0, 20.0),
        _ => floor(30.0, 100.0),
    };
    let long: f64 = line.windows(2).map(|w| w[0].distance(w[1])).sum();
    // The same distance from each to the next, all the way round.
    let count = (long / EDGE).round() as u32;
    let mut left = (0..count).map(|i| f64::from(i) * long / f64::from(count)).peekable();
    let (mut all, mut gone) = (vec![], 0.0);
    for w in line.windows(2) {
        let side = w[0].distance(w[1]);
        while let Some(at) = left.next_if(|at| *at < gone + side) {
            all.push(pad.pose.pos + pad.pose.rot * w[0].lerp(w[1], (at - gone) / side));
        }
        gone += side;
    }
    all
}

/// How much of a hangar's corners the lamps leave out, metres.
const CUT: f64 = 4.0;
