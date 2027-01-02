//! Civil ships that come and go at Corrin Ring, Vantry and the seven lesser ports. Their pilots are residents (`tl_residents`) who are
//! in the air at that minute, in the ship that is theirs, so nobody flies who could be met in a bar.
//!
//! They are not flown by the flight model. Each berth has a lane in and a lane out, worked out once from the
//! pads and the buildings as they stand, clear of both and of every other berth's lanes. A visit runs along
//! them by the clock. All it can do besides is slow down, stop, and go on, for a player in the way or people
//! under it, and turn back from a pad that is not its own any more.
//!
//! At Vantry they use the pads, through the tower like everybody, and always leave one for players. Hangars are
//! players' own, so at ports in open space they lie at moorings off the station, below and above the ways in.
//!
//! Only ports with a player in sight have any. When one comes, the visits that would be under way are put
//! where they would be. Nothing is saved.

use crate::stations::Station;
use glam::{DMat3, DQuat, DVec3};
use std::collections::BTreeMap;
use tl_core::{
    msg::EntityState,
    ship::{FlightMode, ShipVisible},
    EntityId, FrameId, ItemId, Pose, Tick, Velocity, TICK_DT, TICK_HZ,
};
use tl_flight::{ShipSpec, ShipState};
use tl_ledger::derive_id;
use tl_residents::{clock, residents::{Doing, Where}, Population, Setting};
use tl_sim::{cabin::ship_spec, berths, pad_fits, pad_list, pads, scene, ship_in_way};
use tl_world::{body, Environment, World};

/// No more than this many at once in the whole world.
pub const MOST: usize = 50;

/// How busy a port is.
struct Trade {
    /// What residents call it.
    key: &'static str,
    /// Seconds from one visit to the next, and seconds a visit lasts on the ground.
    every: u64,
    stay: (u64, u64),
    /// Moorings, at a port whose pads are players' own.
    moorings: usize,
}

const CORRIN: Trade = Trade { key: "corrin_ring", every: 70, stay: (70, 200), moorings: 6 };
const VANTRY: Trade = Trade { key: "vantry", every: 80, stay: (60, 150), moorings: 0 };
/// The lesser ports, which are there when the outposts are, by the building that holds their hangars.
const LESSER: [(&str, Trade); 7] = [
    ("harrow_refinery", Trade { key: "harrow_refinery", every: 130, stay: (90, 260), moorings: 4 }),
    ("lantern_drum_two", Trade { key: "lantern_gardens", every: 140, stay: (90, 240), moorings: 4 }),
    ("ostrell_bastion", Trade { key: "ostrell_bastion", every: 170, stay: (80, 200), moorings: 3 }),
    ("odd_lot", Trade { key: "patchwork_wheel", every: 120, stay: (90, 300), moorings: 4 }),
    ("reefwright_shell", Trade { key: "reefwright_shell", every: 190, stay: (90, 260), moorings: 3 }),
    ("stackhouse", Trade { key: "stackhouse", every: 130, stay: (80, 220), moorings: 4 }),
    ("burrow", Trade { key: "burrow", every: 150, stay: (90, 260), moorings: 4 }),
];
/// The longest lane, metres: past this nobody at the port can see a ship. `sight.rs` shows them up to 110 km.
const FAR: f64 = 125_000.0;
const SEEN: f64 = 111_000.0;
/// No ship appears or goes this near to a player, metres.
const SUDDEN: f64 = 30_000.0;
/// No ship of theirs reaches further from its middle than this, metres.
pub const REACH: f64 = 27.0;
/// Room they keep from buildings and the ground once off a pad, past their own reach, metres.
const ROOM: f64 = 12.0;
/// Room between ships in two lanes, and to a player's ship, past the reach of both, metres.
const APART: f64 = 8.0;
/// A ship this far out on its way has done with its berth, metres.
const DONE: f64 = 1_500.0;

/// Ships came and went for this long before the world began, seconds.
const BEFORE: f64 = 3_600.0;

/// Seconds from one sample of a leg to the next.
const STEP: f64 = 0.25;
/// Main engines, and the most by thrusters, m/s².
pub const BURN: f64 = 18.0;
const EASE: f64 = 2.5;
/// Extra braking for something in the way, m/s².
const BRAKE: f64 = 5.0;
/// Speed between the burn and the last stretch, m/s, and seconds to turn round in.
const COAST: (f64, f64) = (130.0, 14.0);
/// Fastest turn, rad/s, and how quickly it builds up, rad/s².
pub const TURN: f64 = 0.35;
const TURN_UP: f64 = 0.15;
/// Faster than this nobody can bump into them, m/s. That is kilometres out, and no player could have
/// seen it coming.
const SOLID: f64 = 150.0;
/// Within this far of the port they look out for players, metres along the lane.
const LOOKOUT: f64 = 15_000.0;
/// People and crates lower than this under a ship that lands keep it above `HOVER`, metres.
const UNDER: f64 = 10.0;
const HOVER: f64 = 16.0;
/// Seconds it waits over a pad before it turns back, and for people near before it lifts.
const PATIENCE: f64 = 45.0;
const MIND: f64 = 20.0;

fn mix(mut x: u64) -> u64 {
    x = x.wrapping_add(0x9e37_79b9_7f4a_7c15);
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
    x ^ (x >> 31)
}

fn smooth(x: f64) -> f64 {
    let x = x.clamp(0.0, 1.0);
    x * x * (3.0 - 2.0 * x)
}

/// Nose along `way`, as upright as that allows.
fn look(way: DVec3, up: DVec3) -> DQuat {
    let back = -way.normalize();
    let right = up.cross(back).try_normalize().unwrap_or_else(|| back.any_orthonormal_vector());
    DQuat::from_mat3(&DMat3::from_cols(right, back.cross(right), back))
}

/// A way out from a berth, in the port's own frame: straight up, a bend, then straight on for good. Ships
/// come in along another just like it.
#[derive(Clone, Debug)]
pub struct Lane {
    /// The floor of a pad, or the middle of a mooring.
    from: DVec3,
    up: DVec3,
    pub high: f64,
    /// Four points of a curve, and how far along it each of its equal parts ends.
    bend: [DVec3; 4],
    lengths: Vec<f64>,
    way: DVec3,
    /// The tightest part of the bend, metres.
    radius: f64,
}

const PARTS: usize = 64;

impl Lane {
    fn straight(from: DVec3, up: DVec3, way: DVec3) -> Self {
        Self { from, up, high: 0.0, bend: [from; 4], lengths: vec![0.0], way, radius: f64::INFINITY }
    }

    /// Up, and then off towards `flat`, climbing as steeply as `climb` says, radians.
    fn bent(from: DVec3, up: DVec3, high: f64, flat: DVec3, climb: f64) -> Self {
        let way = flat * climb.cos() + up * climb.sin();
        let top = from + up * high;
        let end = top + flat * 170.0 + up * (90.0 + 170.0 * climb.tan() * 0.5);
        let bend = [top, top + up * 95.0, end - way * 95.0, end];
        let mut lane = Self { from, up, high, bend, lengths: vec![0.0], way, radius: f64::INFINITY };
        let at = |i: usize| lane.curve(i as f64 / PARTS as f64).0;
        let steps: Vec<f64> = (0..PARTS).map(|i| at(i).distance(at(i + 1))).collect();
        let turns = (0..PARTS).map(|i| {
            let (a, b) = (lane.curve(i as f64 / PARTS as f64).1, lane.curve((i + 1) as f64 / PARTS as f64).1);
            steps[i] / a.angle_between(b).max(1e-6)
        });
        lane.radius = turns.fold(f64::INFINITY, f64::min);
        for s in steps {
            lane.lengths.push(lane.lengths.last().expect("never empty") + s);
        }
        lane
    }

    fn curve(&self, u: f64) -> (DVec3, DVec3) {
        let ([a, b, c, d], w) = (self.bend, 1.0 - u);
        let at = a * (w * w * w) + b * (3.0 * w * w * u) + c * (3.0 * w * u * u) + d * (u * u * u);
        let way = (b - a) * (w * w) + (c - b) * (2.0 * w * u) + (d - c) * (u * u);
        (at, way.normalize_or(self.way))
    }

    /// How far out the bend ends.
    fn open(&self) -> f64 {
        self.high + self.lengths[self.lengths.len() - 1]
    }

    /// A place this far out, metres, and which way is on from there.
    pub fn at(&self, s: f64) -> (DVec3, DVec3) {
        if s < self.high {
            return (self.from + self.up * s, self.up);
        }
        let on = s - self.high;
        let whole = self.lengths[self.lengths.len() - 1];
        if on >= whole {
            return (self.bend[3] + self.way * (on - whole), self.way);
        }
        let i = self.lengths.partition_point(|l| *l <= on).clamp(1, PARTS);
        let (a, b) = (self.lengths[i - 1], self.lengths[i]);
        self.curve((i as f64 - 1.0 + (on - a) / (b - a)) / PARTS as f64)
    }

    /// Places to check it at: every `step` metres as far as `far`.
    fn places(&self, step: f64, far: f64) -> Vec<DVec3> {
        (0..=(far / step) as usize).map(|i| self.at(i as f64 * step).0).collect()
    }
}

#[derive(Clone, Copy, Debug, Default)]
struct Sample {
    s: f64,
    v: f64,
    pos: DVec3,
    vel: DVec3,
    rot: DQuat,
    spin: DVec3,
    throttle: f64,
    lift: f64,
    gear: f64,
    panels: f64,
    /// The main engines are lit for the long burn.
    main: bool,
}

/// One ship's trip along a lane, in or out: where it is every quarter second.
#[derive(Clone, Debug)]
struct Leg(Vec<Sample>);

impl Leg {
    /// `stand` is how the ship stands at the berth. `air` where it needs holding up.
    fn new(lane: &Lane, arriving: bool, stand: DQuat, air: bool) -> Self {
        // Speeds first, outwards from the berth whichever way it goes.
        let (mut s, mut v, mut a, mut coasted) = (0.0, 0.0, 0.0f64, 0.0);
        let rest = if arriving { 3.0 } else { 5.0 };
        let mut run = vec![(0.0, 0.0, false); (rest / STEP) as usize];
        let clear = lane.open() + if air { 60.0 } else { 300.0 };
        while s < FAR {
            let main = if arriving { coasted >= COAST.1 } else { s > clear };
            let (most, gain) = match s {
                _ if main => (f64::INFINITY, BURN),
                s if s < lane.high => (if arriving { 6.0 } else { 9.0 }, if arriving { 0.7 } else { 1.2 }),
                s if s < lane.open() => ((5.0 * lane.radius).sqrt().min(45.0), EASE),
                _ => (COAST.0, EASE),
            };
            if v > COAST.0 - 1.0 {
                coasted += STEP;
            }
            let want = ((most - v) * 0.8).clamp(-EASE, gain);
            let build = if main { 8.0 } else { 2.0 } * STEP;
            a += (want - a).clamp(-build, build);
            run.push((s, v, main));
            s += (v + a * STEP / 2.0).max(0.0) * STEP;
            v = (v + a * STEP).max(0.0);
        }
        if arriving {
            run.reverse();
        }

        // Then the nose, and everything that moves on her, in the order it happens.
        let up = lane.up;
        let mut out: Vec<Sample> = Vec::with_capacity(run.len());
        let (mut rot, mut spin) = ((!arriving).then_some(stand), DVec3::ZERO);
        let (mut lift, mut gear, mut panels) = (0.0, if air && !arriving { 1.0 } else { 0.0 }, 0.0);
        for (i, &(s, v, main)) in run.iter().enumerate() {
            let (pos, off) = lane.at(s);
            let on = if arriving { -off } else { off };
            let next = (i + 1).min(run.len() - 1).max(1);
            let gains = (run[next].1 - run[next - 1].1) / STEP;
            let berthing = if arriving { s < lane.high + (lane.open() - lane.high) * 0.3 && v < 30.0 || v < 12.0 && !air } else { air && s < lane.high * 0.5 };
            let want = if berthing {
                stand
            } else if main && arriving {
                look(off, up) // tail first, to brake
            } else if air {
                // Level, or nearly: she is held up by her lift engines.
                let flat = on.reject_from_normalized(up).try_normalize().unwrap_or_else(|| lane.way.reject_from_normalized(up).normalize());
                let tilt = on.dot(up).clamp(-1.0, 1.0).asin().clamp(-0.25, 1.0) * if arriving { 1.0 } else { smooth((v - 8.0) / 14.0) };
                look(flat * tilt.cos() + up * tilt.sin(), up)
            } else {
                look(on, up)
            };
            let now = rot.unwrap_or(want);
            let gap = want * now.inverse();
            let gap = if gap.w < 0.0 { -gap } else { gap };
            let (axis, angle) = gap.to_axis_angle();
            let goal = axis * (angle * 0.4).min(TURN);
            spin += (goal - spin).clamp_length_max(TURN_UP * STEP);
            rot = Some((DQuat::from_scaled_axis(spin * STEP) * now).normalize());

            let ahead = (now * DVec3::NEG_Z).dot(on);
            let throttle = match gains {
                g if main => g.abs() / BURN * 0.9,
                g if g > 0.3 && ahead > 0.8 => 0.1 + g / BURN,
                _ => 0.0,
            };
            let holds = if s > 0.0 || !arriving { 0.55 * (1.0 - smooth((v - 40.0) / 70.0)) } else { 0.0 };
            let down = if arriving { s < lane.open() + 150.0 } else { s < lane.high * 0.6 };
            let to = |x: &mut f64, want: f64, rate: f64| *x += (want - *x).clamp(-rate * STEP, rate * STEP);
            to(&mut lift, if air { holds } else { 0.0 }, 0.25);
            to(&mut gear, f64::from(u8::from(air && down)), 0.25);
            to(&mut panels, f64::from(u8::from(!air && main)), 0.2);
            out.push(Sample { s, v, pos, vel: on * v, rot: now, spin, throttle, lift, gear, panels, main });
        }
        // Brought to rest exactly as she stands.
        if arriving {
            let n = out.len();
            for (i, p) in out[n - 12..].iter_mut().enumerate() {
                p.rot = p.rot.slerp(stand, smooth((i as f64 + 1.0) / 12.0));
            }
        }
        Self(out)
    }

    fn seconds(&self) -> f64 {
        (self.0.len() - 1) as f64 * STEP
    }

    fn part(&self, t: f64) -> (&Sample, &Sample, f64) {
        let x = (t / STEP).clamp(0.0, (self.0.len() - 1) as f64);
        let i = (x as usize).min(self.0.len() - 2);
        (&self.0[i], &self.0[i + 1], x - i as f64)
    }

    /// Only where, and how far out.
    fn place(&self, t: f64) -> (DVec3, f64) {
        let (a, b, k) = self.part(t);
        let (k2, k3) = (k * k, k * k * k);
        let pos = a.pos * (2.0 * k3 - 3.0 * k2 + 1.0) + a.vel * (STEP * (k3 - 2.0 * k2 + k)) + b.pos * (3.0 * k2 - 2.0 * k3) + b.vel * (STEP * (k3 - k2));
        // Straight on past the end.
        let pos = pos + b.vel * (t - self.seconds()).max(0.0);
        (pos, a.s + (b.s - a.s) * k)
    }

    fn speed(&self, t: f64) -> f64 {
        let (a, b, k) = self.part(t);
        a.v + (b.v - a.v) * k
    }

    fn at(&self, t: f64) -> Sample {
        let (a, b, k) = self.part(t);
        let (pos, s) = self.place(t);
        let mix = |x: f64, y: f64| x + (y - x) * k;
        Sample {
            s,
            v: mix(a.v, b.v),
            pos,
            vel: a.vel.lerp(b.vel, k),
            rot: a.rot.slerp(b.rot, k),
            spin: a.spin.lerp(b.spin, k),
            throttle: mix(a.throttle, b.throttle),
            lift: mix(a.lift, b.lift),
            gear: mix(a.gear, b.gear),
            panels: mix(a.panels, b.panels),
            main: a.main,
        }
    }

    /// When an outward leg is this far out.
    fn when(&self, s: f64) -> f64 {
        let i = self.0.partition_point(|p| p.s < s).clamp(1, self.0.len() - 1);
        let (a, b) = (self.0[i - 1].s, self.0[i].s);
        (i as f64 - 1.0 + ((s - a) / (b - a).max(1e-9)).clamp(0.0, 1.0)) * STEP
    }
}

/// Somewhere to come to.
#[derive(Clone, Debug)]
pub struct Berth {
    /// Its number at the tower, if it is a pad.
    pub pad: Option<u16>,
    /// On the floor of a pad, or in open space.
    pub stand: Pose,
    pub arrive: Lane,
    pub leave: Lane,
}

/// A port and its lanes, all in its own frame.
pub struct Port {
    pub body: u16,
    trade: &'static Trade,
    /// The port in the frame that ships near it use.
    there: Pose,
    air: bool,
    pub berths: Vec<Berth>,
    /// Pads they never use, each with what is in the way.
    pub unused: Vec<String>,
    /// Somebody is in sight of it.
    busy: bool,
}

/// What stands about a port: its boxes' middles and reaches, each with its building.
struct Solids<'a> {
    world: &'a World,
    port: u16,
    blocks: Vec<(DVec3, f64, usize, usize)>,
}

impl<'a> Solids<'a> {
    fn new(world: &'a World, port: u16) -> Self {
        let mut blocks = Vec::new();
        for (i, b) in scene().iter().enumerate() {
            let Some((at, _)) = world.change_frame(&b.pose, &Velocity::default(), FrameId::Body(port), Tick(0)) else { continue };
            if at.pos.length() > LOOKOUT {
                continue;
            }
            blocks.extend(b.place.colliders.iter().enumerate().map(|(k, c)| (at.pos + at.rot * c.at, c.half.length(), i, k)));
        }
        Self { world, port, blocks }
    }

    /// How far a place is over the land, metres.
    fn over(&self, at: DVec3) -> f64 {
        let here = Pose { frame: FrameId::Body(self.port), pos: at, rot: DQuat::IDENTITY };
        let Some(FrameId::Body(moon)) = self.world.anchor(self.port).map(|a| a.frame) else { return f64::INFINITY };
        let Some((p, _)) = self.world.change_frame(&here, &Velocity::default(), FrameId::Body(moon), Tick(0)) else { return f64::INFINITY };
        p.pos.length() - self.world.body(moon).map_or(0.0, |b| b.radius) - self.world.height(moon, p.pos.normalize())
    }

    /// What a ship of any of `models` would touch on its way along a lane, if anything.
    fn in_way(&self, lane: &Lane, stand: DQuat, models: &[&str]) -> Option<String> {
        let name = |b: &(DVec3, f64, usize, usize)| format!("{} box {} at {:.0}", scene()[b.2].name, b.3, b.0);
        // Straight up from a pad there is no more room than she needs, so there it is her own outline.
        for spec in models.iter().filter_map(|m| ship_spec(m)).filter(|_| lane.high > 0.0) {
            let mut h = spec.standing_height();
            while h < lane.high + 30.0 {
                let pose = Pose { frame: FrameId::Body(self.port), pos: lane.from + lane.up * h, rot: stand };
                let near = self.blocks.iter().filter(|b| b.0.distance_squared(pose.pos) < (b.1 + REACH).powi(2));
                if let Some(b) = near.into_iter().find(|b| ship_in_way(self.world, &scene()[b.2], &scene()[b.2].place.colliders[b.3], &pose, spec, Tick(0))) {
                    return Some(format!("{} in {}, {h:.0} m up", spec.name, name(b)));
                }
                h += 1.5;
            }
        }
        let step = 12.0;
        for at in lane.places(step, 1_500.0).into_iter().skip((lane.high / step).ceil() as usize) {
            if let Some(b) = self.blocks.iter().find(|b| b.0.distance_squared(at) < (b.1 + REACH + ROOM).powi(2)) {
                return Some(name(b));
            }
        }
        // Out in space there may be another station, or the belt, on the way.
        if lane.high == 0.0 {
            let far = self.blocks.iter().find(|b| {
                let off = b.0 - lane.from;
                (off - lane.way * off.dot(lane.way).max(0.0)).length() < b.1 + REACH + ROOM
            });
            return far.map(name).or_else(|| self.rock_in_way(lane));
        }
        if self.world.anchor(self.port).is_some() {
            let low = lane.places(60.0, 8_000.0).into_iter().skip((lane.high / 60.0).ceil() as usize).find(|at| self.over(*at) < REACH + ROOM);
            if let Some(at) = low {
                return Some(format!("the ground at {at:.0}"));
            }
        }
        None
    }

    /// Past `LOOKOUT` nobody at the port could see a small rock, nor a ship among them but for its light.
    fn rock_in_way(&self, lane: &Lane) -> Option<String> {
        const EACH: f64 = 400.0;
        const SMALL: f64 = 15.0;
        let belt = self.world.belt()?;
        lane.places(EACH, FAR).into_iter().find_map(|at| {
            let here = Pose { frame: FrameId::Body(self.port), pos: at, rot: DQuat::IDENTITY };
            let way = Pose { pos: at + lane.way, ..here };
            let [p, q] = [here, way].map(|p| self.world.change_frame(&p, &Velocity::default(), FrameId::System, Tick(0)).map(|(p, _)| p.pos));
            let (p, way) = (p?, (q? - p?).normalize());
            let least = if lane.from.distance(at) > LOOKOUT { SMALL } else { 0.0 };
            let near = belt.rocks_near(p, EACH / 2.0 + REACH + ROOM, least).into_iter().find(|r| {
                let off = r.centre - p;
                (off - way * off.dot(way)).length() < r.radius + REACH + ROOM
            });
            near.map(|r| format!("a rock of {:.0} m, {:.0} m out", r.radius, lane.from.distance(at)))
        })
    }

    /// Height of the tallest box near a pad over its floor.
    fn tallest(&self, pad: &Pose) -> f64 {
        let near = self.blocks.iter().filter_map(|b| {
            let off = b.0 - pad.pos;
            let flat = off.reject_from_normalized(pad.up()).length();
            (flat < b.1.min(REACH) + REACH * 2.0).then(|| off.dot(pad.up()) + b.1.min(scene()[b.2].place.colliders[b.3].half.y * 1.5))
        });
        near.fold(0.0, f64::max)
    }
}

/// The least distance between two lanes, once each is off its berth.
fn between(a: &Lane, b: &Lane) -> f64 {
    let (a, b) = (a.places(20.0, 4_000.0), b.places(20.0, 4_000.0));
    a.iter().flat_map(|p| b.iter().map(move |q| p.distance_squared(*q))).fold(f64::INFINITY, f64::min).sqrt() - 5.0
}

/// Whether two lanes that are straight by then come near each other far out, where ships go fast.
fn meet_far_out(a: &Lane, b: &Lane) -> bool {
    let (from, way) = b.at(4_000.0);
    (20..=(FAR / 200.0) as u32).any(|i| {
        let off = a.at(f64::from(i) * 200.0).0 - from;
        (off - way * off.dot(way).max(0.0)).length() < 4.0 * REACH
    })
}

impl Port {
    /// `keep` are places where players' ships may wait.
    fn new(world: &World, (id, trade): (u16, &'static Trade), keep: &[DVec3]) -> Self {
        let own = Pose { frame: FrameId::Body(id), pos: DVec3::ZERO, rot: DQuat::IDENTITY };
        let host = world.anchor(id).map(|a| a.frame).filter(|f| *f != FrameId::System);
        let there = host.and_then(|f| world.change_frame(&own, &Velocity::default(), f, Tick(0))).map_or(own, |(p, _)| p);
        let mut port = Self { body: id, trade, there, air: host.is_some(), berths: Vec::new(), unused: Vec::new(), busy: false };
        let solids = Solids::new(world, id);
        (port.berths, port.unused) = if port.air { port.pads(&solids) } else { port.moorings(world, &solids, keep) };
        port
    }

    /// On every open pad that has a clear way in and out. They fan out the way the pads face. The hangars are
    /// for players: nobody would see who stands in them.
    fn pads(&self, solids: &Solids) -> (Vec<Berth>, Vec<String>) {
        let all: Vec<Pose> = pad_list(self.body).iter().filter(|p| p.bay.is_none()).map(|p| p.pose).collect();
        let every = pads(self.body);
        let middle = all.iter().map(|p| p.pos).sum::<DVec3>() / all.len().max(1) as f64;
        let wide = all.iter().map(|p| p.pos.distance(middle)).fold(1.0, f64::max);
        let (mut out, mut unused): (Vec<Berth>, _) = (Vec::new(), Vec::new());
        for (i, pad) in (0u16..).zip(&all) {
            let up = pad.up();
            let high = (solids.tallest(pad) + REACH + ROOM).clamp(45.0, 120.0);
            let fan = (pad.forward() + (pad.pos - middle) / wide * 0.9).reject_from_normalized(up).normalize_or(pad.forward());
            let wrong = |lane: &Lane| {
                if let Some(b) = out.iter().find(|b| between(lane, &b.arrive).min(between(lane, &b.leave)) < 2.0 * REACH + APART / 2.0) {
                    return Some(format!("the way to pad {:?}", b.pad));
                }
                if let Some(b) = out.iter().find(|b| meet_far_out(lane, &b.arrive) || meet_far_out(lane, &b.leave)) {
                    return Some(format!("the way to pad {:?}, far out", b.pad));
                }
                // Nor over another pad, where a player may rise at any time.
                let over = every.iter().enumerate().filter(|(k, _)| *k != usize::from(i)).find(|(_, p)| {
                    lane.places(20.0, 1_000.0).iter().any(|at| (*at - p.pos).reject_from_normalized(p.up()).length() < 2.0 * REACH)
                });
                over.map(|(k, _)| format!("the air over pad {k}")).or_else(|| solids.in_way(lane, pad.rot, &self.models()))
            };
            // As near to where it should go as is clear.
            let find = |first: f64| {
                let turns = (0..14).flat_map(|k| [1.0, -1.0].map(|side| first + side * f64::from(k) * 0.12));
                let mut first = None;
                for lane in turns.map(|a| Lane::bent(pad.pos, up, high, DQuat::from_axis_angle(up, a) * fan, 0.62)) {
                    match wrong(&lane) {
                        None => return Ok(lane),
                        Some(why) => drop(first.get_or_insert(why)),
                    }
                }
                Err(format!("pad {i}: {}", first.unwrap_or_default()))
            };
            match (find(0.25), find(-0.25)) {
                (Ok(arrive), Ok(leave)) => out.push(Berth { pad: Some(i), stand: *pad, arrive, leave }),
                (Err(why), _) | (_, Err(why)) => unused.push(why),
            }
        }
        (out, unused)
    }

    /// In open space round a station, clear of the ways to its pads.
    fn moorings(&self, world: &World, solids: &Solids, keep: &[DVec3]) -> (Vec<Berth>, Vec<String>) {
        let (up, size) = (DVec3::Y, world.body(self.body).map_or(0.0, |b| b.radius));
        let ways: Vec<(DVec3, DVec3)> = berths(self.body).iter().map(|p| (p.pos, p.forward())).collect();
        // Ships come to the pads level or from a little above, from every side at last.
        let in_way = |at: DVec3| ways.iter().any(|(p, way)| {
            let off = at - *p;
            (off - *way * off.dot(*way).clamp(0.0, 4_000.0)).length() < 200.0 || (-60.0..260.0).contains(&off.y) && off.length() < 2_600.0
        });
        let mut spots: Vec<(f64, DVec3, DVec3)> = Vec::new();
        for i in 0..16 {
            let flat = DQuat::from_rotation_y(f64::from(i) * std::f64::consts::TAU / 16.0) * DVec3::X;
            let near = ways.iter().map(|w| w.1.dot(flat)).fold(-1.0, f64::max);
            for (n, climb) in [-0.5f64, 0.8].into_iter().enumerate() {
                spots.push((near + 0.05 * n as f64, flat * climb.cos() + up * climb.sin(), up.cross(flat)));
            }
        }
        // Between the ways in first.
        spots.sort_by(|a, b| a.0.total_cmp(&b.0));
        let (mut out, mut unused): (Vec<Berth>, _) = (Vec::new(), Vec::new());
        for (_, way, side) in spots {
            if out.len() == self.trade.moorings {
                break;
            }
            let at = way * (size + 300.0);
            let lane = |lean: f64| Lane::straight(at, up, (way + side * lean).normalize());
            let (arrive, leave) = (lane(0.6), lane(-0.6));
            let stand = Pose { frame: FrameId::Body(self.body), pos: at, rot: look(-side, up) };
            let good = |lane: &Lane| {
                let places = lane.places(40.0, 3_000.0);
                places.iter().all(|p| !in_way(*p) && p.length() > size + REACH && keep.iter().all(|k| k.distance(*p) > 3.0 * REACH))
                    && out.iter().all(|b| between(lane, &b.arrive).min(between(lane, &b.leave)) > 4.0 * REACH)
                    && !out.iter().any(|b| meet_far_out(lane, &b.arrive) || meet_far_out(lane, &b.leave))
            };
            if !good(&arrive) || !good(&leave) {
                continue;
            }
            match solids.in_way(&arrive, stand.rot, &[]).or_else(|| solids.in_way(&leave, stand.rot, &[])) {
                Some(why) => unused.push(format!("mooring at {at:.0}: {why}")),
                None => out.push(Berth { pad: None, stand, arrive, leave }),
            }
        }
        (out, unused)
    }

    /// Every model a resident might bring here.
    pub fn models(&self) -> Vec<&'static str> {
        let fits = |m: &&str| ship_spec(m).is_some_and(|s| s.size.x.hypot(s.size.z) / 2.0 < REACH && (!self.air || s.lift.is_some() && pad_fits(self.body, s)));
        ["tern", "relay", "evensong", "wren", "stray", "drudge", "pick", "stoat", "magpie", "fry", "conger"].into_iter().filter(fits).collect()
    }

    /// What is in the way of a berth's two lanes, for tests: nothing, if it was made for these buildings.
    pub fn in_way(&self, world: &World, berth: &Berth) -> Option<String> {
        let solids = Solids::new(world, self.body);
        [&berth.arrive, &berth.leave].into_iter().find_map(|l| solids.in_way(l, berth.stand.rot, &self.models()))
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Phase {
    Arriving,
    Standing,
    Leaving,
}

pub struct Craft {
    pub model: &'static str,
    /// The resident who flies it.
    pub pilot: u32,
    pub name: String,
    pub phase: Phase,
    /// By place in [`Traffic::ports`], and in its berths.
    pub port: usize,
    pub berth: usize,
    spec: &'static ShipSpec,
    item: ItemId,
    legs: [Leg; 2],
    /// From the lane to the middle of this ship: it stands on legs.
    rise: DVec3,
    /// Seconds along the leg, and how much of a second passes in one.
    t: f64,
    pace: f64,
    /// Fastest it may go for what is in the way, m/s.
    limit: f64,
    waited: f64,
    /// Ticks.
    until: u64,
    /// Left over from a change of plan.
    twist: DQuat,
    /// She never landed, and leaves by the lane she came by.
    back: bool,
    /// Not before this tick again.
    quiet: u64,
    state: EntityState,
}

impl Craft {
    fn leg(&self) -> &Leg {
        &self.legs[usize::from(self.phase == Phase::Leaving)]
    }
    pub fn state(&self) -> &EntityState {
        &self.state
    }
    pub fn spec(&self) -> &'static ShipSpec {
        self.spec
    }
    pub fn reach(&self) -> f64 {
        self.spec.size.x.hypot(self.spec.size.z) / 2.0
    }
    /// Metres along its lane from the berth.
    pub fn out(&self) -> f64 {
        if self.phase == Phase::Standing { 0.0 } else { self.leg().place(self.t).1 }
    }
    /// The long burn is lit, so it may well be tail first.
    pub fn burning(&self) -> bool {
        self.phase != Phase::Standing && self.leg().at(self.t).main
    }
    fn speed(&self) -> f64 {
        if self.phase == Phase::Standing { 0.0 } else { self.leg().speed(self.t) * self.pace }
    }

    /// For a player's ship that runs into it: as a ship that nothing can move, or nothing at all.
    pub fn solid(&self) -> Option<ShipState> {
        (self.speed() < SOLID).then(|| {
            let mut s = ShipState::new(self.state.pose, self.spec);
            s.vel = self.state.vel;
            s.held = true;
            s
        })
    }

    /// Where it is now, as everybody sees it.
    fn show(&mut self, port: &Port) {
        let p = match self.phase {
            Phase::Standing => Sample { s: 0.0, rot: port.berths[self.berth].stand.rot, pos: port.berths[self.berth].stand.pos, gear: f64::from(u8::from(port.air)), ..Sample::default() },
            _ => self.leg().at(self.t),
        };
        let (inner, turn) = (p.pos + self.rise, port.there.rot);
        let high = port.there.pos.length() > 10_000.0 && inner.length() > 90_000.0;
        let hangs = if port.air && p.s > 0.0 && p.v < 200.0 { (1.0 - self.pace) * 0.5 } else { 0.0 };
        self.state.pose = Pose { frame: port.there.frame, pos: port.there.pos + turn * inner, rot: (turn * self.twist * p.rot).normalize() };
        self.state.vel = Velocity { linear: turn * p.vel * self.pace, angular: turn * p.spin * self.pace };
        self.state.ship = Some(ShipVisible {
            mode: if port.air && !high { FlightMode::Air } else if p.main { FlightMode::Travel } else { FlightMode::Work },
            throttle: (p.throttle * self.pace) as f32,
            lift: p.lift.max(hangs) as f32,
            gear: p.gear as f32,
            panels: p.panels as f32,
            skin_temp: 300.0,
            ..ShipVisible::default()
        });
    }

    /// The fastest it may go for the sake of a ship at `at`, going `vel`, that reaches `far`: none of both's
    /// ways may come near each other. All in the port's frame.
    fn yields(&self, at: DVec3, vel: DVec3, far: f64) -> f64 {
        let (leg, v) = (self.leg(), self.leg().speed(self.t));
        let brake = if v > SOLID { BURN } else { BRAKE };
        let ahead = (v / brake + 6.0).max(14.0);
        let room = far + self.reach() + APART;
        let (now, s) = leg.place(self.t);
        let first = (now + self.rise).distance(at);
        if first > room + (v + BURN * ahead * 0.5 + vel.length()) * ahead {
            return f64::INFINITY;
        }
        let mut t = 0.0;
        while t < ahead {
            let (p, on) = leg.place(self.t + t);
            let apart = (p + self.rise).distance(at + vel * t);
            // Whoever stands beside it, and comes no nearer, is not in the way.
            if apart < room && apart < first - 0.5 {
                let gap = ((on - s).abs() - 5.0).max(0.0);
                return (brake * gap).sqrt();
            }
            // No further than they could have come together by then.
            t += ((apart - room) / (leg.speed(self.t + t) + vel.length()).max(1.0)).clamp(0.05, 1.0);
        }
        f64::INFINITY
    }
}

/// What the game knows that matters here. Everything in any frame.
pub struct Around<'a> {
    pub world: &'a World,
    pub tick: Tick,
    /// Unix seconds.
    pub now: u64,
    pub setting: &'a Setting,
    pub people: &'a Population,
    /// Where players are, aboard or not.
    pub eyes: Vec<Pose>,
    /// Every other ship, and how far it reaches from its middle.
    pub ships: Vec<(Pose, Velocity, f64)>,
    /// People on foot and loose crates.
    pub small: Vec<Pose>,
}

pub struct Traffic {
    pub ports: Vec<Port>,
    ships: BTreeMap<EntityId, Craft>,
    /// Nobody is let in twice for one turn: the last one looked at, by port.
    turn: Vec<u64>,
    /// What pilots said, and to whose ship or person.
    pub says: Vec<(EntityId, String, &'static str)>,
}

const BUMPED: [&str; 4] = ["Mind your distance! That's my hull you're leaning on.", "Hey! Look where you're flying.", "You've scratched my paint. Back off, please.", "Port control, somebody just ran into me."];
const SHOT: [&str; 4] = ["Are you shooting at me? I carry groceries!", "Cease fire! This is a civil ship.", "My shields can take that all day. What is wrong with you?", "Port control, somebody is shooting at me."];

impl Traffic {
    /// `keep` are places at the first port where players' ships may wait.
    pub fn new(world: &World, keep: &[DVec3]) -> Self {
        let lesser = LESSER.iter().filter_map(|(building, trade)| {
            let b = scene().iter().find(|b| b.name == *building)?;
            let FrameId::Body(id) = b.pose.frame else { return None };
            Some((id, trade))
        });
        let all = [(body::CORRIN, &CORRIN), (body::VANTRY, &VANTRY)].into_iter().chain(lesser);
        let ports: Vec<_> = all.enumerate().map(|(i, p)| Port::new(world, p, if i == 0 { keep } else { &[] })).collect();
        Self { turn: vec![0; ports.len()], ports, ships: BTreeMap::new(), says: Vec::new() }
    }

    pub fn ships(&self) -> impl Iterator<Item = (EntityId, &Craft)> {
        self.ships.iter().map(|(id, c)| (*id, c))
    }
    pub fn get(&self, id: EntityId) -> Option<&Craft> {
        self.ships.get(&id)
    }
    /// The pads of a station that are theirs for now.
    pub fn pads(&self, station: u16) -> impl Iterator<Item = u16> + '_ {
        self.ships.values().filter(move |c| self.ports[c.port].body == station && !c.back && self.keeps(c)).filter_map(|c| self.ports[c.port].berths[c.berth].pad)
    }
    /// Whether a ship still needs its berth, or its lane.
    fn keeps(&self, c: &Craft) -> bool {
        c.back || c.phase != Phase::Leaving || c.out() < if self.ports[c.port].air { self.ports[c.port].berths[c.berth].leave.high } else { DONE }
    }

    /// Somebody ran into a ship, or shot it. Its pilot has a word to say, but not every time.
    pub fn complain(&mut self, id: EntityId, to: EntityId, shot: bool, tick: Tick) {
        let Some(c) = self.ships.get_mut(&id).filter(|c| c.quiet <= tick.0) else { return };
        c.quiet = tick.0 + 15 * u64::from(TICK_HZ);
        let lines = if shot { SHOT } else { BUMPED };
        self.says.push((to, c.name.clone(), lines[mix(tick.0 ^ id.0) as usize % lines.len()]));
    }

    /// Whether they look about them in this tick. In others `Around` need not say who is there.
    pub fn looks(tick: Tick) -> bool {
        tick.0.is_multiple_of(u64::from(TICK_HZ) / 3)
    }

    /// One tick.
    pub fn step(&mut self, a: &Around, stations: &mut [Station], new_id: &mut impl FnMut() -> EntityId) {
        let looks = Self::looks(a.tick);
        if !looks && self.ships.is_empty() {
            return;
        }
        for i in 0..self.ports.len() {
            let port = &self.ports[i];
            let frame = FrameId::Body(port.body);
            let here = |p: &Pose, v: &Velocity| a.world.change_frame(p, v, frame, a.tick);
            let tower = stations.iter_mut().find(|s| s.id == port.body).map(|s| &mut s.tower);
            if looks {
                let was = port.busy;
                let busy = a.eyes.iter().filter_map(|p| here(p, &Velocity::default())).any(|(p, _)| p.pos.length() < SEEN);
                self.ports[i].busy = busy;
                if !busy {
                    let gone: Vec<_> = self.ships.iter().filter(|(_, c)| c.port == i).map(|(id, c)| (*id, c.item)).collect();
                    let mut tower = tower;
                    for (id, item) in gone {
                        self.ships.remove(&id);
                        if let Some(t) = &mut tower {
                            t.left(item);
                        }
                    }
                    continue;
                }
                let Some(tower) = tower else { continue };
                let eyes: Vec<DVec3> = a.eyes.iter().filter_map(|p| here(p, &Velocity::default())).map(|(p, _)| p.pos).collect();
                let others: Vec<(DVec3, DVec3, f64)> = a.ships.iter().filter_map(|(p, v, r)| here(p, v).map(|(p, v)| (p.pos, v.linear, *r))).filter(|o| o.0.length() < 2.0 * LOOKOUT).collect();
                let small: Vec<DVec3> = if self.ports[i].air { a.small.iter().filter_map(|p| here(p, &Velocity::default())).map(|(p, _)| p.pos).filter(|p| p.length() < 1_000.0).collect() } else { Vec::new() };
                self.look_out(a, i, tower, &others, &small, &eyes);
                self.let_in(a, i, !was, tower, &others, &small, &eyes, new_id);
            } else if !self.ships.values().any(|c| c.port == i) {
                continue;
            }
            for c in self.ships.values_mut().filter(|c| c.port == i) {
                if c.phase != Phase::Standing {
                    let v = c.leg().speed(c.t);
                    let want = if v < 0.3 { f64::from(u8::from(c.limit > 0.3)) } else { (c.limit / v).min(1.0) };
                    let most = if v > SOLID { BURN } else { BRAKE } / v.max(4.0) * TICK_DT;
                    c.pace += (want - c.pace).clamp(-most, most * 0.5);
                    c.t += c.pace * TICK_DT;
                    c.waited = if c.pace < 0.05 { c.waited + TICK_DT } else { 0.0 };
                    let left = c.twist.angle_between(DQuat::IDENTITY);
                    if left > 0.0 {
                        c.twist = c.twist.slerp(DQuat::IDENTITY, (TURN * 0.7 * TICK_DT / left).min(1.0)).normalize();
                    }
                }
                c.show(&self.ports[i]);
            }
        }
    }

    /// Three times a second: what each ship of a port should do about everybody else.
    fn look_out(&mut self, a: &Around, i: usize, tower: &mut tl_jobs::Tower, others: &[(DVec3, DVec3, f64)], small: &[DVec3], eyes: &[DVec3]) {
        let port = &self.ports[i];
        let mut gone = Vec::new();
        for (id, c) in self.ships.iter_mut().filter(|(_, c)| c.port == i) {
            let berth = &port.berths[c.berth];
            let (floor, up) = (berth.stand.pos, berth.stand.up());
            let mut mine = berth.pad.is_none_or(|p| tower.pad(c.item) == Some(p));
            let reach = c.reach();
            // How high everybody on foot near the berth is over its floor.
            let about = || small.iter().map(|p| *p - floor).filter(|o| o.reject_from_normalized(up).length() < reach + 3.0).map(|o| o.dot(up));
            let (s, seen) = (c.out(), c.leg().place(c.t).0);
            c.limit = match c.phase {
                Phase::Standing => 0.0,
                _ if s > LOOKOUT => f64::INFINITY,
                _ => others.iter().map(|(p, v, r)| c.yields(*p, *v, *r)).fold(f64::INFINITY, f64::min),
            };
            match c.phase {
                Phase::Arriving => {
                    let high = berth.arrive.high;
                    if berth.pad.is_some() {
                        // Players who wait for a pad come first, unless she is all but down.
                        if mine && tower.waiting() > 0 && s > high {
                            tower.left(c.item);
                            mine = false;
                        }
                        // Somebody is under her: she stops over them.
                        if s > HOVER * 0.5 && about().any(|h| (-2.0..UNDER).contains(&h)) {
                            c.limit = c.limit.min((2.0 * (s - HOVER - 0.5).max(0.0)).sqrt());
                        }
                        if !mine {
                            c.limit = 0.0;
                        }
                        if c.speed() < 1.0 && (!mine || c.waited > PATIENCE && s < high) {
                            // Back the way she came.
                            let was = c.leg().at(c.t).rot;
                            c.legs[1] = Leg::new(&berth.arrive, false, berth.stand.rot, port.air);
                            (c.phase, c.pace, c.waited, c.back) = (Phase::Leaving, 0.0, 0.0, true);
                            c.t = c.legs[1].when(s);
                            c.twist = was * c.legs[1].at(c.t).rot.inverse();
                            tower.left(c.item);
                            continue;
                        }
                    }
                    if c.t >= c.leg().seconds() {
                        c.phase = Phase::Standing;
                        if let Some(p) = berth.pad {
                            tower.parked(c.item, p);
                        }
                    }
                }
                Phase::Standing => {
                    let wanted = berth.pad.is_some() && tower.waiting() > 0;
                    if a.tick.0 < c.until && !wanted {
                        continue;
                    }
                    // Not with somebody on her back, and with people beside her only after a while.
                    c.waited += 1.0 / 3.0;
                    if about().any(|h| h > 1.9) || c.waited < MIND && about().next().is_some() {
                        continue;
                    }
                    (c.phase, c.t, c.pace, c.waited, c.limit) = (Phase::Leaving, 0.0, 0.0, 0.0, 0.0);
                }
                Phase::Leaving => {
                    // Not much way on before she has turned round.
                    if c.twist.angle_between(DQuat::IDENTITY) > 0.5 {
                        c.limit = c.limit.min(3.0);
                    }
                    if berth.pad.is_some() && s > berth.leave.high {
                        tower.left(c.item);
                    }
                    let end = c.leg().seconds();
                    if c.t >= end && !eyes.iter().any(|e| e.distance(seen) < SUDDEN) || c.t > end + 60.0 {
                        gone.push((*id, c.item));
                    }
                }
            }
        }
        for (id, item) in gone {
            tower.left(item);
            self.ships.remove(&id);
        }
    }

    /// Visits whose turn has come. When somebody has only just come in sight of the port, those under way too.
    #[allow(clippy::too_many_arguments)]
    fn let_in(&mut self, a: &Around, i: usize, fresh: bool, tower: &mut tl_jobs::Tower, others: &[(DVec3, DVec3, f64)], small: &[DVec3], eyes: &[DVec3], new_id: &mut impl FnMut() -> EntityId) {
        let (every, body) = (self.ports[i].trade.every, u64::from(self.ports[i].body));
        let now = a.tick.0 as f64 / f64::from(TICK_HZ) + BEFORE;
        let begins = |n: u64| (n * every) as f64 + (mix(body << 32 ^ n) % (every / 3)) as f64;
        let last = now as u64 / every;
        let from = if fresh { last.saturating_sub(10) } else { self.turn[i].max(last.saturating_sub(1)) };
        for n in from..=last {
            let age = now - begins(n);
            if age < 0.0 {
                break;
            }
            if fresh || n >= self.turn[i] {
                self.turn[i] = n + 1;
                self.visit(a, i, n, age, tower, others, small, eyes, new_id);
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn visit(&mut self, a: &Around, i: usize, n: u64, age: f64, tower: &mut tl_jobs::Tower, others: &[(DVec3, DVec3, f64)], small: &[DVec3], eyes: &[DVec3], new_id: &mut impl FnMut() -> EntityId) {
        let port = &self.ports[i];
        let roll = mix(mix(u64::from(port.body)) ^ n);
        if self.ships.len() >= MOST {
            return;
        }
        let Some((pilot, model)) = self.who_flies(a, port, roll) else { return };
        // A berth nobody has. Of the pads, one is always left for players.
        let free = |k: &usize| {
            let b = &port.berths[*k];
            let taken = self.ships.values().any(|c| c.port == i && c.berth == *k && self.keeps(c));
            let near = others.iter().any(|o| o.0.distance(b.stand.pos) < o.2 + REACH + APART);
            !taken && !near && b.pad.is_none_or(|p| tower.is_free(p))
        };
        let open: Vec<usize> = (0..port.berths.len()).filter(free).collect();
        if open.is_empty() || port.air && (tower.waiting() > 0 || pad_list(port.body).iter().zip(0..).filter(|(pad, n)| pad.bay.is_none() && tower.is_free(*n)).count() < 2) {
            return;
        }
        let berth = open[(roll >> 8) as usize % open.len()];
        let b = &port.berths[berth];
        let Some(spec) = ship_spec(model) else { return };
        let rise = if port.air { b.stand.up() * (spec.standing_height() - 0.05) } else { DVec3::ZERO };
        let legs = [Leg::new(&b.arrive, true, b.stand.rot, port.air), Leg::new(&b.leave, false, b.stand.rot, port.air)];
        let stay = (port.trade.stay.0 + (roll >> 20) % (port.trade.stay.1 - port.trade.stay.0)) as f64;
        let (inward, outward) = (legs[0].seconds(), legs[1].seconds());
        let (phase, t) = match age {
            g if g < inward => (Phase::Arriving, g),
            g if g < inward + stay => (Phase::Standing, 0.0),
            g if g < inward + stay + outward => (Phase::Leaving, g - inward - stay),
            _ => return,
        };
        // Nobody sees one appear beside them, and it lands on nobody.
        let at = if phase == Phase::Standing { b.stand.pos } else { legs[usize::from(phase == Phase::Leaving)].place(t).0 };
        let sudden = if age < 2.0 { SUDDEN } else { 0.0 };
        if eyes.iter().any(|e| e.distance(at) < sudden) || others.iter().any(|o| o.0.distance(at) < o.2 + 300.0 && phase != Phase::Standing) {
            return;
        }
        if phase == Phase::Standing && small.iter().any(|p| p.distance(at) < REACH + 3.0) {
            return;
        }
        let id = new_id();
        let item = ItemId(derive_id("port_call", &[id.0.into()]));
        if let Some(p) = b.pad {
            match phase {
                Phase::Standing => tower.parked(item, p),
                Phase::Leaving if t > 0.0 && legs[1].place(t).1 > b.leave.high => {}
                _ if !tower.keep(item, p, a.now) => return,
                _ => {}
            }
        }
        let name = a.people.get(pilot).map_or_else(String::new, |r| a.people.name(a.setting, r));
        let until = a.tick.0 + ((inward + stay - age).max(0.0) * f64::from(TICK_HZ)) as u64;
        let state = EntityState { id, pose: b.stand, vel: Velocity::default(), ship: None, person: None };
        let mut c = Craft { model, pilot, name, phase, port: i, berth, spec, item, legs, rise, t, pace: 1.0, limit: f64::INFINITY, waited: 0.0, until, twist: DQuat::IDENTITY, back: false, quiet: 0, state };
        c.show(port);
        self.ships.insert(id, c);
    }

    /// A resident who is on a flight now, rather one to or from this port, and the ship. At night, when nobody
    /// is, every other turn goes to one who is off duty somewhere else.
    fn who_flies(&self, a: &Around, port: &Port, roll: u64) -> Option<(u32, &'static str)> {
        let models = port.models();
        let minute = clock::minute(a.tick);
        let mut best: Option<(u8, u64, u32, &'static str)> = None;
        for r in a.people.people() {
            let Some(model) = r.ship(a.setting).and_then(|s| models.iter().find(|m| **m == s)) else { continue };
            if self.ships.values().any(|c| c.pilot == r.id) {
                continue;
            }
            let rank = match a.people.whereabouts(a.setting, r, minute) {
                Where::Flying { from, to, .. } if from == port.trade.key || to == port.trade.key => 0,
                Where::Flying { .. } => 1,
                Where::At { place, doing: Doing::Asleep | Doing::AtHome, .. } if !self.ports.iter().any(|p| p.busy && p.trade.key == place) => 2,
                _ => continue,
            };
            let key = (rank, mix(roll ^ u64::from(r.id)));
            if best.is_none_or(|b| key < (b.0, b.1)) {
                best = Some((key.0, key.1, r.id, model));
            }
        }
        best.filter(|b| b.0 < 2 || roll.is_multiple_of(2)).map(|b| (b.2, b.3))
    }
}
