//! Wind, gusts and dust storms. Worked out from position and tick, never stored.

use crate::data::{Air, Body};
use crate::noise::{lerp, noise, smoothstep};
use crate::{ground, World};
use glam::DVec3;
use std::cell::RefCell;
use tl_core::{Tick, TICK_DT};

/// What the sky is doing at a spot, for drawing, scanners and the map.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Weather {
    /// 0 clear, 1 cannot see your hand.
    pub dust: f64,
    /// 0 outside any storm, 1 in the worst of one.
    pub storm: f64,
}

/// A storm as it is drawn from outside.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct NearStorm {
    /// Its middle on the ground, in the body's own frame.
    pub centre: DVec3,
    pub radius: f64,
    pub top: f64,
    pub dust: f64,
}

impl World {
    /// `pos` is in the body's own frame.
    pub fn weather(&self, body: u16, pos: DVec3, tick: Tick) -> Weather {
        let Some(b) = self.body(body) else { return Weather::default() };
        let (storm, dust, _) = storm_at(self, b, pos, tick.0 as f64 * TICK_DT);
        Weather { dust, storm }
    }

    /// The storm whose edge is nearest to a place in the body's own frame, if it has any.
    pub fn nearest_storm(&self, body: u16, pos: DVec3, tick: Tick) -> Option<NearStorm> {
        let b = self.body(body)?;
        let all = self.storms().iter().filter(|s| s.body == body);
        let near = all.map(|s| NearStorm { centre: centre(b, s, tick.0 as f64 * TICK_DT) * b.radius, radius: s.radius, top: s.top, dust: s.dust });
        near.min_by(|a, b| ((a.centre - pos).length() - a.radius).total_cmp(&((b.centre - pos).length() - b.radius)))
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

/// Strength 0..=1, dust 0..=1 and extra wind.
fn storm_at(world: &World, b: &Body, pos: DVec3, seconds: f64) -> (f64, f64, DVec3) {
    let up = pos.normalize_or(DVec3::Y);
    let altitude = pos.length() - b.radius;
    let (mut strength, mut dust, mut wind) = (0.0f64, 0.0f64, DVec3::ZERO);
    for s in world.storms().iter().filter(|s| s.body == b.id) {
        let mid = centre(b, s, seconds);
        let away = (mid - up).length() * b.radius;
        if away > s.radius * 1.3 {
            continue;
        }
        // A ragged edge.
        let edge = s.radius * (1.0 + 0.25 * noise(up * b.radius / 7_000.0, 70));
        let k = (1.0 - smoothstep(edge * 0.6, edge, away)) * (1.0 - smoothstep(s.top * 0.5, s.top, altitude));
        strength = strength.max(k);
        dust = dust.max(k * s.dust);
        wind += up.cross(mid - up).normalize_or(DVec3::ZERO) * -(s.wind * k);
    }
    (strength, dust, wind)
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

    let (storm, _, storm_wind) = storm_at(world, b, p, seconds);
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
