//! Wind, gusts, storms and their lightning. Worked out from position and tick, never stored.

use crate::data::{Air, Body, Storm, StormKind};
use crate::noise::{hash, lerp, noise, smoothstep};
use crate::{ground, World};
use glam::DVec3;
use std::cell::RefCell;
use tl_core::{FrameId, Pose, Tick, TICK_DT};

/// What the sky is doing at a spot, for drawing, scanners and the map.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Weather {
    /// 0 clear, 1 cannot see your hand.
    pub dust: f64,
    /// 0 outside any storm, 1 in the worst of one.
    pub storm: f64,
    /// Of the thickest storm there, if any.
    pub kind: StormKind,
}

/// Directions in which a storm's edge is measured for drawing it.
pub const RIM: usize = 32;

/// Share of the way out to a storm's edge at which its wall is drawn: atmo_storm_inside in client/world/atmosphere.gdshaderinc.
const WALL: f64 = 0.85;

/// A storm as it is drawn from outside.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct NearStorm {
    /// Its middle on the ground, in the body's own frame.
    pub centre: DVec3,
    pub radius: f64,
    pub top: f64,
    pub dust: f64,
    pub kind: StormKind,
    /// The way it moves over the ground, level at its middle.
    pub ahead: DVec3,
    /// Metres from its middle to its ragged edge, all the way round: first ahead, then towards `up x ahead`.
    pub rim: [f32; RIM],
}

/// A flash of lightning.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Strike {
    /// Never the same twice in one storm.
    pub id: u64,
    /// In the body's own frame: the middle of the glow, or where a bolt meets the ground.
    pub at: DVec3,
    /// Seconds since it began.
    pub age: f64,
    /// 0..=1.
    pub power: f64,
    /// Seen in the open at the storm's edge, and not only as a glow in the cloud.
    pub bolt: bool,
}

impl Strike {
    /// Seconds for which any light is left.
    pub const LASTS: f64 = 0.8;

    /// How bright it is now. Two or three strokes run down the same way.
    pub fn light(&self) -> f64 {
        let r = |n: u64| unit(self.id ^ (n << 40));
        let strokes = [(0.0, 1.0), (0.07 + 0.06 * r(1), 0.45 + 0.4 * r(2)), (0.19 + 0.12 * r(3), 0.7 * r(4))];
        let light: f64 = strokes.iter().filter(|s| self.age >= s.0).map(|s| s.1 * (-(self.age - s.0) / 0.055).exp()).sum();
        self.power * light.min(1.0)
    }
}

/// 0..1 from a number.
fn unit(n: u64) -> f64 {
    f64::from(hash(n as i64, (n >> 32) as i64, 5, 90)) / (f64::from(u32::MAX) + 1.0)
}

impl StormKind {
    /// Seconds between chances of lightning, and how often one is taken. Dry dust rubs itself up; snow this cold hardly does.
    fn lightning(self) -> Option<(f64, f64)> {
        match self {
            Self::Dust => Some((11.0, 0.6)),
            Self::Ice | Self::Metal => None,
        }
    }
}

impl World {
    /// `pos` is in the body's own frame.
    pub fn weather(&self, body: u16, pos: DVec3, tick: Tick) -> Weather {
        let Some(b) = self.body(body) else { return Weather::default() };
        storm_at(self, b, pos, tick.0 as f64 * TICK_DT).0
    }

    /// The same for anything with a place, whatever frame it is in. Clear in space, aboard and in rooms.
    pub fn weather_at(&self, pose: &Pose, tick: Tick) -> Weather {
        // Most things are nowhere near a moon with storms, or stand right on it.
        if let FrameId::Body(id) = pose.frame {
            if self.body(id).is_some_and(|b| b.air.is_some()) {
                return self.weather(id, pose.pos, tick);
            }
            if let Some(on) = self.anchor(id).and_then(|a| match a.frame { FrameId::Body(on) => Some((on, a.pos + a.rot * pose.pos)), _ => None }) {
                return self.weather(on.0, on.1, tick);
            }
        }
        Weather::default()
    }

    /// The storm whose edge is nearest to a place in the body's own frame, if it has any.
    pub fn nearest_storm(&self, body: u16, pos: DVec3, tick: Tick) -> Option<NearStorm> {
        let b = self.body(body)?;
        let seconds = tick.0 as f64 * TICK_DT;
        let all = self.storms().iter().filter(|s| s.body == body).map(|s| (s, centre(b, s, seconds)));
        let off = |(s, mid): &(&Storm, DVec3)| (*mid * b.radius - pos).length() - s.radius;
        let (s, mid) = all.min_by(|a, b| off(a).total_cmp(&off(b)))?;
        let (ahead, side) = axes(s, mid);
        let rim = std::array::from_fn(|i| {
            let (sin, cos) = (i as f64 / RIM as f64 * std::f64::consts::TAU).sin_cos();
            edge_towards(b, s, mid, ahead * cos + side * sin) as f32
        });
        Some(NearStorm { centre: mid * b.radius, radius: s.radius, top: s.top, dust: s.dust, kind: s.kind, ahead, rim })
    }

    /// Lightning on a body that began in the last `back` seconds, oldest first.
    pub fn strikes(&self, body: u16, seconds: f64, back: f64) -> Vec<Strike> {
        let Some(b) = self.body(body) else { return Vec::new() };
        let mut all = Vec::new();
        for (i, s) in self.storms().iter().enumerate().filter(|(_, s)| s.body == body) {
            let Some((gap, chance)) = s.kind.lightning() else { continue };
            let last = (seconds / gap).floor() as i64;
            for slot in ((seconds - back) / gap).floor() as i64..=last {
                if slot < 0 {
                    continue;
                }
                let id = slot as u64 | (i as u64) << 48;
                let r = |n: u64| unit(id ^ (n << 52));
                let begins = (slot as f64 + 0.9 * r(1)) * gap;
                if r(2) >= chance || begins > seconds || begins <= seconds - back {
                    continue;
                }
                let mid = centre(b, s, begins);
                let (ahead, side) = axes(s, mid);
                let (sin, cos) = (r(3) * std::f64::consts::TAU).sin_cos();
                let way = ahead * cos + side * sin;
                // Where the cloud meets clear air a bolt can be seen; the rest light it from within.
                let bolt = r(4) < 0.35;
                let out = if bolt { edge_towards(b, s, mid, way) * 0.99 } else { s.radius * 0.8 * r(5).sqrt() };
                let up = (mid * b.radius + way * out).normalize();
                let high = if bolt { b.ground.map_or(0.0, |kind| ground::land(kind, b.radius, up, 20.0).0) } else { s.top * lerp(0.15, 0.4, r(6)) };
                all.push(Strike { id, at: up * (b.radius + high), age: seconds - begins, power: lerp(0.45, 1.0, r(7)), bolt });
            }
        }
        all.sort_by(|a, b| b.age.total_cmp(&a.age));
        all
    }

    /// Centre direction, in the body's frame, and radius of each storm on a body.
    pub fn storm_tracks(&self, body: u16, tick: Tick) -> Vec<(DVec3, f64)> {
        let Some(b) = self.body(body) else { return Vec::new() };
        self.storms().iter().filter(|s| s.body == body).map(|s| (centre(b, s, tick.0 as f64 * TICK_DT), s.radius)).collect()
    }
}

fn centre(b: &Body, s: &crate::data::Storm, seconds: f64) -> DVec3 {
    let round = std::f64::consts::TAU * b.radius * s.lat.to_radians().cos();
    ground::direction(s.lat, s.lon + 360.0 * ((s.drift * seconds) % round) / round)
}

/// Level at a storm's middle: the way it moves, and that turned a quarter from `up x ahead`.
fn axes(s: &Storm, mid: DVec3) -> (DVec3, DVec3) {
    let ahead = ground::compass(mid).0 * if s.drift < 0.0 { -1.0 } else { 1.0 };
    (ahead, mid.cross(ahead))
}

/// Metres from a storm's middle at which it is over, near a place. Ragged, but so little for its size that going straight
/// out from the middle crosses it only once.
fn edge(b: &Body, s: &Storm, up: DVec3) -> f64 {
    s.radius * (1.0 + 0.15 * noise(up * b.radius / 7_000.0, 70))
}

/// The same, going out from the middle in a level direction. Right where the dust gets thick enough to see as a wall,
/// which is some way in.
fn edge_towards(b: &Body, s: &Storm, mid: DVec3, way: DVec3) -> f64 {
    let mut out = s.radius;
    for _ in 0..8 {
        out = lerp(out, edge(b, s, (mid + way * (WALL * out / b.radius)).normalize()), 0.7);
    }
    out
}

/// The weather, and extra wind.
fn storm_at(world: &World, b: &Body, pos: DVec3, seconds: f64) -> (Weather, DVec3) {
    let up = pos.normalize_or(DVec3::Y);
    let altitude = pos.length() - b.radius;
    let (mut now, mut wind) = (Weather::default(), DVec3::ZERO);
    for s in world.storms().iter().filter(|s| s.body == b.id) {
        let mid = centre(b, s, seconds);
        let away = (mid - up).length() * b.radius;
        if away > s.radius * 1.3 {
            continue;
        }
        let edge = edge(b, s, up);
        let k = (1.0 - smoothstep(edge * 0.6, edge, away)) * (1.0 - smoothstep(s.top * 0.5, s.top, altitude));
        now.storm = now.storm.max(k);
        if k * s.dust > now.dust {
            (now.dust, now.kind) = (k * s.dust, s.kind);
        }
        wind += up.cross(mid - up).normalize_or(DVec3::ZERO) * -(s.wind * k);
    }
    (now, wind)
}

/// How high the land is 700 m off in eight directions, from east round by north. The same for a few
/// metres round, and remembered, since it is slow to work out and people ask several times a tick.
fn land_around(b: &Body, up: DVec3) -> [f64; 8] {
    type Spot = (u16, [i64; 3]);
    const KEPT: usize = 1024;
    thread_local!(static SEEN: RefCell<Vec<(Spot, [f64; 8])>> = RefCell::new(vec![((u16::MAX, [0; 3]), [0.0; 8]); KEPT]));
    const GRID: f64 = 4.0;
    let Some(kind) = b.ground else { return [0.0; 8] };
    let cell = (up * b.radius / GRID).round();
    let spot = (b.id, cell.to_array().map(|x| x as i64));
    let mix = |n: u64, x: i64| (n ^ x as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15).rotate_left(29);
    let slot = spot.1.into_iter().fold(u64::from(b.id), mix) as usize % KEPT;
    if let Some(known) = SEEN.with_borrow(|s| (s[slot].0 == spot).then(|| s[slot].1)) {
        return known;
    }
    let up = cell.normalize_or(DVec3::Y);
    let (east, north) = ground::compass(up);
    let land = std::array::from_fn(|i| {
        let a = i as f64 * std::f64::consts::FRAC_PI_4;
        ground::land(kind, b.radius, (up * b.radius + (east * a.cos() + north * a.sin()) * 700.0).normalize(), 100.0).0
    });
    SEEN.with_borrow_mut(|s| s[slot] = (spot, land));
    land
}

/// Air velocity over the ground, in the body's frame.
pub(crate) fn wind(world: &World, b: &Body, air: &Air, p: DVec3, tick: Tick) -> DVec3 {
    let seconds = tick.0 as f64 * TICK_DT;
    let up = p.normalize_or(DVec3::Y);
    let (east, north) = ground::compass(up);
    let altitude = p.length() - b.radius;
    let surface = up * b.radius;
    let ground_height = b.ground.map_or(0.0, |kind| ground::land(kind, b.radius, up, 20.0).0);
    let above = (altitude - ground_height).max(0.0);

    // The big slow pattern, changing over about 20 minutes.
    let slow = DVec3::splat(seconds / 1_200.0);
    let angle = 3.0 * noise(surface / 60_000.0 + slow, 71);
    let speed = air.wind * (1.0 + 0.7 * noise(surface / 40_000.0 - slow, 72));
    // Slower close to the ground, up to three times faster high up.
    let lift = lerp(0.35, 1.0, smoothstep(0.0, 60.0, above)) * lerp(1.0, 3.0, smoothstep(300.0, 9_000.0, altitude));
    let mut along = east * angle.cos() + north * angle.sin();
    let mut turbulence = 0.12;

    // Below a canyon rim the air can only follow the canyon, and it tumbles off the walls.
    if above < 1_500.0 && b.ground.is_some() {
        let around = land_around(b, up);
        let walls: [f64; 4] = std::array::from_fn(|i| ((around[i] + around[i + 4]) * 0.5 - altitude).max(0.0));
        let highest = walls.iter().copied().fold(0.0, f64::max);
        let shut_in = smoothstep(40.0, 350.0, highest);
        if shut_in > 0.0 {
            // Doubled angles average directions that have no front or back.
            let (mut s2, mut c2) = (0.0, 0.0);
            for (i, w) in walls.iter().enumerate() {
                let a = 2.0 * i as f64 * std::f64::consts::FRAC_PI_4;
                s2 += w * a.sin();
                c2 += w * a.cos();
            }
            let open = 0.5 * s2.atan2(c2) + std::f64::consts::FRAC_PI_2;
            let channel = east * open.cos() + north * open.sin();
            along = along.lerp(channel * along.dot(channel), shut_in);
            turbulence = lerp(turbulence, 0.4, shut_in);
        }
    }

    let (Weather { storm, .. }, storm_wind) = storm_at(world, b, p, seconds);
    let mean = along * speed * lift + storm_wind * lift.min(1.0);
    let strength = speed * lift * turbulence + 9.0 * storm;
    // Gusts are carried along by the wind, so you fly through them.
    let q = p - mean * (seconds % 3_600.0);
    let gust = |size: f64, seed: u32| {
        let q = q / size + DVec3::splat(seconds % 3_600.0 / (size * 0.12));
        DVec3::new(noise(q, seed), noise(q, seed + 1), noise(q, seed + 2))
    };
    let shake = (gust(420.0, 80) * 1.4 + gust(110.0, 84) * 0.8) * strength;
    // Air cannot blow through the ground.
    let sink = shake.dot(up);
    mean + shake - up * sink * (1.0 - smoothstep(0.0, 40.0, above))
}
