//! The shape of the land. One function decides both what is drawn and what is hit.
//!
//! Heights are metres above the body's datum radius, for a direction in the body's own frame.

use crate::data::GroundKind;
use crate::noise::{hash, lerp, noise, smoothstep};
use glam::DVec3;
use std::cell::{Cell, LazyCell};
use std::sync::OnceLock;

/// Degrees to a unit direction. +Y is north, longitude grows eastward from +X.
pub fn direction(lat: f64, lon: f64) -> DVec3 {
    let ((sa, ca), (so, co)) = (lat.to_radians().sin_cos(), lon.to_radians().sin_cos());
    DVec3::new(ca * co, sa, -ca * so)
}

/// East, up and north at a direction. Do not call it at a pole.
pub fn compass(up: DVec3) -> (DVec3, DVec3) {
    let east = DVec3::Y.cross(up).normalize_or(DVec3::X);
    (east, up.cross(east))
}

/// What the ground is made of, for drawing and footsteps. Weights are 0..=1.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Cover {
    pub sand: f64,
    pub rock: f64,
    pub salt: f64,
    pub scrub: f64,
    /// Deep sand in dunes, with no rock or stones.
    pub dune: f64,
    /// Redder (0) to paler (1) country, for looks only.
    pub tone: f64,
}

impl Cover {
    /// Rock and dunes in one number for the shader, since they are never in one place: 0 is deep sand,
    /// 0.1 ordinary ground, and 1 bare rock. `ground.gdshader` takes it apart again.
    pub fn rock_or_dune(&self) -> f32 {
        (0.1 * (1.0 - self.dune) + 0.9 * self.rock) as f32
    }
    /// How much rock there is in that number.
    pub fn rock_of(shown: f32) -> f32 {
        ((shown - 0.1) / 0.9).max(0.0)
    }
}

/// Vantry's canyon, in the Vantry frame of `data/world/system.ron`: origin on the main pad, +Y up,
/// +Z north along the canyon, +X west into the wall. Track G builds the city to this exact shape,
/// so changing a number here means moving buildings.
pub mod vantry {
    use super::*;
    pub const LAT: f64 = 13.0;
    pub const LON: f64 = 0.0;
    /// The pad's height above datum.
    pub const ELEVATION: f64 = -190.0;
    pub const RIM: f64 = 185.0;
    /// Height at a distance from the middle of the canyon, the same on both sides.
    pub const PROFILE: [(f64, f64); 15] = [
        (0.0, -262.0), (80.0, -258.0), (140.0, -205.0), (150.0, -160.0), (195.0, -154.0),
        (207.0, -92.0), (250.0, -86.0), (262.0, -3.0), (330.0, 0.0), (345.0, 62.0),
        (385.0, 68.0), (400.0, 130.0), (430.0, 135.0), (450.0, 172.0), (600.0, RIM),
    ];

    /// The middle of the canyon as an x, for a z.
    pub fn middle(z: f64) -> f64 {
        let city = |z: f64| -236.0 + 110.0 * (1.0 - (z / 800.0).cos());
        let k = z / 1000.0;
        let away = smoothstep(1.5, 7.0, k.abs());
        city(z) + away * (1500.0 * (k * 0.42 + 0.6).sin() + 520.0 * (k * 1.13).sin())
    }

    /// Height and steepness (rise over run) of the plain profile.
    pub fn profile(d: f64) -> (f64, f64) {
        for w in PROFILE.windows(2) {
            let ((d0, y0), (d1, y1)) = (w[0], w[1]);
            if d <= d1 {
                return (lerp(y0, y1, (d - d0) / (d1 - d0)), (y1 - y0) / (d1 - d0));
            }
        }
        (RIM, 0.0)
    }

    /// Buildings stand on both walls up to this far from the middle, and this far north and south.
    /// In between, and at the foot of the lowest shelf, the walls keep to `PROFILE`.
    pub const BUILT: (f64, f64) = (465.0, 1_500.0);

    /// Side valleys that cut into a wall: 1 along the middle of one. `side` is 1 for the pad's wall
    /// and -1 for the other. The same all the way up the wall, so they run straight into it.
    pub(super) fn valley(side: f64, z: f64, wavelength: f64, seed: u32) -> f64 {
        1.0 - smoothstep(0.02, 0.16, noise(DVec3::new(z, side * 5_000.0, 0.0) / wavelength, seed).abs())
    }

    /// How much further from the middle the wall behaves as if it was: spurs and hollows in the scree
    /// under the lowest shelf, and whole side valleys beyond the city.
    pub(super) fn bent(side: f64, z: f64, off: f64) -> f64 {
        let q = DVec3::new(z, side * 5_000.0, 0.0);
        let foot = smoothstep(45.0, 90.0, off) * (1.0 - smoothstep(118.0, 141.0, off));
        // The arch bridge stands here, and pipes hang low.
        let clear = smoothstep(60.0, 130.0, (z - 235.0).abs()) * if side < 0.0 { smoothstep(300.0, 420.0, z.abs()) } else { 1.0 };
        let spurs = foot * clear * (30.0 * noise(q / 130.0, 70) + 14.0 * noise(q / 41.0, 71) - 26.0 * valley(side, z, 260.0, 72));
        let wild = smoothstep(BUILT.1 + 100.0, 2_600.0, z.abs()) * smoothstep(70.0, 260.0, off);
        spurs - wild * 420.0 * valley(side, z, 1_300.0, 73)
    }

    /// Gullies that split the wall across from the pads, where the city leaves gaps: the middle of the
    /// gap, how deep it is cut, and how wide.
    pub(super) const GULLIES: [(f64, f64, f64); 4] = [(150.0, 0.94, 37.0), (-290.0, 1.0, 43.0), (790.0, 0.97, 41.0), (-530.0, 0.7, 34.0)];
    /// Everything a gully changes is this near its middle. Track G builds nothing in there.
    pub const GAP: f64 = 40.0;
    /// Where a full gully's bed lies, like `PROFILE`.
    const BED: [(f64, f64); 9] = [
        (150.0, -160.0), (195.0, -139.0), (262.0, -108.0), (300.0, -74.0), (345.0, -58.0),
        (400.0, -4.0), (470.0, 34.0), (600.0, 108.0), (780.0, RIM),
    ];

    /// Height and steepness of the wall after the gullies are cut into it, how much of it is gully, and
    /// how much is loose rubble on its bed and at its foot.
    pub(super) fn cut(side: f64, z: f64, off: f64, (y, slope): (f64, f64)) -> (f64, f64, f64, f64) {
        let near = GULLIES.iter().find(|g| (z - g.0).abs() < GAP);
        let Some((middle, deep, wide)) = near.filter(|_| side < 0.0 && (150.0..780.0).contains(&off)) else { return (y, slope, 0.0, 0.0) };
        let q = DVec3::new(off, middle * 10.0, 0.0);
        // It winds, and spurs stand out from its sides, not across from each other.
        let away = z - middle - 9.0 * noise(q / 95.0, 80) - 4.0 * noise(q / 34.0, 81);
        let bank = DVec3::new(0.0, 0.0, 700.0 * away.signum());
        let spur = 0.34 * noise((q + bank) / 47.0, 82) + 0.26 * noise((q + bank) / 17.0, 83);
        let half = wide * lerp(0.7, 1.0, smoothstep(190.0, 330.0, off)) * (1.0 + spur);
        let edge = 1.0 - smoothstep(GAP - 7.0, GAP, (z - middle).abs());
        let t = edge * (1.0 - smoothstep(0.2, 1.0, away.abs() / half));
        let i = BED.iter().rposition(|b| off >= b.0).unwrap_or(0).min(BED.len() - 2);
        let ((d0, y0), (d1, y1)) = (BED[i], BED[i + 1]);
        // Dry falls: the bed goes up in steps of its own, softly.
        let bed = lerp(y0, y1, (off - d0) / (d1 - d0)) + 9.0 * noise(q / 38.0, 84);
        let bed = lerp(y, bed.min(y), *deep);
        // Hard layers make steps in its sides.
        let cut = (y - bed) * lerp(t, ledges(t, 4.0), 0.6);
        // Rubble spills out over the lowest shelf.
        let (from, out) = (DVec3::new(off - 201.0, away, 0.0).length(), smoothstep(150.0, 160.0, off) * edge);
        let fan = out * (18.0 * deep * (1.0 - from / 46.0) + 2.5 * noise(DVec3::new(off, z, 0.0) / 9.0, 85)).max(0.0) * (1.0 - smoothstep(207.0, 225.0, off));
        let rubble = smoothstep(0.5, 3.0, fan).max(edge * (1.0 - smoothstep(0.1, 0.3, away.abs() / half + 0.12 * noise(q / 23.0, 86))));
        let top = y - cut;
        (top.max(PROFILE[4].1.min(y) + fan), lerp(slope, 0.9, t.min(4.0 * t * (1.0 - t) + 0.45)), t, rubble)
    }

    /// Height of the crags that stand on the rim behind the city, and how much of them is bare rock.
    pub(super) fn crags(side: f64, z: f64, off: f64) -> (f64, f64) {
        // Not where Rimwatch stands, and running out to the north.
        let along = smoothstep(-1_950.0, -1_450.0, z) * (1.0 - smoothstep(4_000.0, 6_500.0, z));
        if along == 0.0 || off < BUILT.0 || off > 1_700.0 {
            return (0.0, 0.0);
        }
        let q = DVec3::new(z, side * 5_000.0, 0.0);
        // The eastern ones are lower, or they would keep the morning sun off the pads.
        let tall = if side > 0.0 { 165.0 } else { 110.0 } * (0.8 + 0.5 * noise(q / 700.0, 74) + 0.2 * noise(q / 170.0, 75));
        let front = 0.0f64.max(80.0 + 85.0 * noise(q / 330.0, 76) + 30.0 * noise(q / 85.0, 77) + 150.0 * valley(side, z, 520.0, 78)) + BUILT.0 + 15.0;
        // They step back from the heads of the gullies, or those would not show against the sky.
        let gap = GULLIES.iter().filter(|_| side < 0.0).map(|g| 1.0 - smoothstep(24.0, 95.0, (z - g.0).abs())).fold(0.0, f64::max);
        let front = front + 260.0 * gap;
        let t = ((off - front) / 110.0).clamp(0.0, 1.0);
        let back = 1.0 - smoothstep(900.0, 1_700.0, off);
        (along * tall * ledges(t, 3.0) * back, along * smoothstep(0.0, 0.1, t) * (1.0 - smoothstep(0.85, 1.0, t)))
    }

    /// 1 along most of its 80 km length, running out to 0 at both ends.
    pub fn fade(z: f64) -> f64 {
        1.0 - smoothstep(30_000.0, 42_000.0, z.abs())
    }
}

/// Skips detail too fine for the spacing it will be drawn at.
#[derive(Clone, Copy)]
struct Detail {
    spacing: f64,
}

impl Detail {
    fn octave(&self, p: DVec3, wavelength: f64, seed: u32) -> f64 {
        let keep = smoothstep(1.5, 3.0, wavelength / self.spacing);
        if keep == 0.0 { 0.0 } else { keep * noise(p / wavelength, seed) }
    }
    fn fbm(&self, p: DVec3, mut wavelength: f64, octaves: u32, seed: u32) -> f64 {
        let (mut sum, mut gain) = (0.0, 1.0);
        for i in 0..octaves {
            sum += gain * self.octave(p, wavelength, seed + i);
            wavelength *= 0.47;
            gain *= 0.5;
        }
        sum
    }
}

pub fn height(kind: GroundKind, radius: f64, dir: DVec3) -> f64 {
    land(kind, radius, dir, 0.1).0
}

/// Height and cover with detail finer than about twice `spacing` metres left out.
pub fn land(kind: GroundKind, radius: f64, dir: DVec3, spacing: f64) -> (f64, Cover) {
    match kind {
        GroundKind::Oru => oru(radius, dir, Detail { spacing }),
        GroundKind::Sill => sill(radius, dir, Detail { spacing }),
        GroundKind::Hale => hale(radius, dir, Detail { spacing }),
    }
}

/// Turns a smooth 0..=1 rise into ledges and cliffs.
fn ledges(t: f64, steps: f64) -> f64 {
    let s = t * steps;
    let f = s - s.floor();
    (s.floor() + 0.22 * f + 0.78 * smoothstep(0.55, 0.95, f)) / steps
}

/// Where people have built or work: every site, cave mouth and Vantry. The broken country below
/// stays away from them, so their ground is what it was when they were placed.
fn settled(kind: GroundKind) -> &'static [DVec3] {
    static ALL: OnceLock<[Vec<DVec3>; 3]> = OnceLock::new();
    &ALL.get_or_init(|| {
        let mut all: [Vec<DVec3>; 3] = Default::default();
        for (body, lat, lon) in crate::system::settled().into_iter().chain(crate::cave::settled()) {
            let k = match body {
                crate::body::ORU => 0,
                crate::body::SILL => 1,
                crate::body::HALE => 2,
                _ => continue,
            };
            all[k].push(direction(lat, lon));
        }
        all
    })[kind as usize]
}

/// Nothing new within the first distance of a settled place, everything beyond the second. Metres.
const CALM: (f64, f64) = (2_000.0, 3_500.0);

/// How much of the broken country may show: exactly 0 around settled places, 1 in the open.
fn open(kind: GroundKind, radius: f64, dir: DVec3) -> f64 {
    let near = settled(kind).iter().map(|s| s.distance_squared(dir)).fold(f64::MAX, f64::min);
    smoothstep(CALM.0, CALM.1, near.sqrt() * radius)
}

/// Where people and ships are put down in the open, from `data/world/places.json`: both moons of ice
/// and ash have shapes that came after that list, and must not move the ground from under their feet.
fn landings(kind: GroundKind) -> &'static [DVec3] {
    #[derive(serde::Deserialize)]
    struct Spot {
        body: i32,
        foot: [f64; 3],
        ship: [f64; 3],
    }
    static ALL: OnceLock<[Vec<DVec3>; 3]> = OnceLock::new();
    &ALL.get_or_init(|| {
        let spots: Vec<Spot> = serde_json::from_str(include_str!("../../../data/world/places.json")).expect("built-in places are valid");
        [crate::body::ORU, crate::body::SILL, crate::body::HALE].map(|moon| {
            let here = spots.iter().filter(|s| s.body == i32::from(moon));
            here.flat_map(|s| [s.foot, s.ship]).map(|p| DVec3::from(p).normalize()).collect()
        })
    })[kind as usize]
}

/// How much of the later shapes may show: small ones, those hundreds of metres across, and the ways out
/// of a pit, which start close to the feet of whoever is put down at the bottom of it.
/// All are 0 under everyone's feet and wherever `room`, from [`open`], is.
fn wild(kind: GroundKind, radius: f64, dir: DVec3, room: f64) -> (f64, f64, f64) {
    if room == 0.0 {
        return (0.0, 0.0, 0.0);
    }
    let near = landings(kind).iter().map(|s| s.distance_squared(dir)).fold(f64::MAX, f64::min).sqrt() * radius;
    (room * smoothstep(25.0, 110.0, near), room * smoothstep(300.0, 1_800.0, near), room * smoothstep(2.0, 6.0, near))
}

/// Benches and cliffs: a height looked up in a table of (share of the rise, metres), and whether
/// the place is on one of the steep parts.
fn benches(table: &[(f64, f64)], t: f64) -> (f64, f64) {
    let k = table.partition_point(|b| b.0 <= t);
    if k == 0 || k == table.len() {
        return (table[k.min(table.len() - 1)].1, 0.0);
    }
    let ((t0, h0), (t1, h1)) = (table[k - 1], table[k]);
    let f = (t - t0) / (t1 - t0);
    let steep = if (h1 - h0) / (t1 - t0) > 200.0 { (0.3 + 3.0 * f.min(1.0 - f)).min(1.0) } else { 0.0 };
    (lerp(h0, h1, f), steep)
}

/// Ragged edges for cliffs: sharp spurs with rounded bays between them, about -1..=1.
fn spurs(p: DVec3, d: Detail, wavelength: f64, seed: u32) -> f64 {
    // Kept twice as far off as other detail: a cliff must not move when its ground is replaced.
    let d = Detail { spacing: d.spacing * 0.5 };
    let bay = |k: f64, seed| 0.5 - 2.0 * d.octave(p, wavelength * k, seed).abs();
    bay(1.0, seed) + 0.4 * bay(0.31, seed + 1) + 0.12 * d.octave(p, wavelength * 0.11, seed + 2)
}

/// Sandstone in broken benches, with isolated buttes where the top layers are left, and dry washes
/// between them. Gives the height to add, bare rock, and how much of the country it takes up.
fn benchland(p: DVec3, d: Detail, room: f64) -> (f64, f64, f64) {
    const LAYERS: [(f64, f64); 10] =
        [(0.28, 0.0), (0.3, 7.0), (0.42, 10.0), (0.445, 23.0), (0.56, 27.0), (0.59, 44.0), (0.7, 48.0), (0.735, 68.0), (0.8, 70.0), (0.83, 82.0)];
    let part = room * smoothstep(0.06, 0.2, noise(p / 7_000.0, 90));
    if part == 0.0 {
        return (0.0, 0.0, 0.0);
    }
    let rough = 0.065 * spurs(p, d, 130.0, 96);
    let bend = d.octave(p, 360.0, 92);
    let t = 0.4 + 0.9 * d.octave(p, 1_100.0, 91) + 0.4 * bend + rough;
    let (cliffs, steep) = benches(&LAYERS, t);
    // Cliffs run out into plain slopes here and there.
    let sharp = smoothstep(-0.42, -0.12, bend);
    let (rise, steep) = (lerp(150.0 * (t - 0.28).clamp(0.0, 0.55), cliffs, sharp), steep * sharp);
    let line = (d.octave(p, 1_500.0, 95) + 0.8 * rough).abs();
    let wash = 1.0 - smoothstep(0.02, 0.042, line);
    (part * (rise - 15.0 * wash), part * steep.max((4.0 * wash * (1.0 - wash)).min(1.0)), part)
}

/// Ice broken into tilted slabs with a sharp step at the upper edge, pushed into ridges and split by
/// narrow cracks where the two noises are 0. Gives the height to add and how much of it is bare broken ice.
fn broken_ice(p: DVec3, d: Detail, room: f64, near: f64, push: f64, line: f64) -> (f64, f64) {
    let part = room * smoothstep(0.08, 0.22, noise(p / 6_000.0, 150));
    if part == 0.0 {
        return (0.0, 0.0);
    }
    let rough = spurs(p, d, 120.0, 156);
    // A saw: a long gentle rise, then a drop within a few metres.
    let slab = |t: f64| -> (f64, f64) {
        let f = t - t.floor();
        if f < 0.89 { (f / 0.89, 0.0) } else { ((1.0 - f) / 0.11, (0.3 + 27.0 * (1.0 - f).min(f - 0.89)).min(1.0)) }
    };
    let broad = d.octave(p, 900.0, 151);
    let (a, a_edge) = slab(3.2 * broad + 0.2 * rough);
    let (b, b_edge) = slab(2.0 * d.octave(p, 420.0, 152) - 0.2 * rough);
    let ridge = (1.0 - 4.0 * push.abs()).max(0.0).powi(2);
    // They close up now and then, so that there is a way out.
    let crack = (1.0 - smoothstep(0.012, 0.03, (line + 0.05 * rough).abs())) * lerp(1.0, 1.0 - smoothstep(-0.15, 0.15, noise(p / 240.0, 167)), near);
    let tall = 0.6 + 1.3 * (broad + 0.2).clamp(0.0, 0.8);
    let h = tall * (11.0 * a + 7.0 * b) + ridge * (14.0 + 16.0 * b) - 12.0 * crack;
    (part * h, part * a_edge.max(b_edge).max(0.7 * ridge).max(crack))
}

/// Dunes in long broken rows across the wind: a slow rise on one side, a sharp crest, and sand at the
/// steepest it can lie on the other. Metres above the ground between them.
fn sand_sea(p: DVec3, d: Detail) -> f64 {
    const APART: f64 = 210.0;
    /// Share of the way from one row to the next that climbs.
    const RISE: f64 = 0.74;
    // Seen from too far off for its rows, a sand sea is a flat one of their middling height.
    let keep = smoothstep(4.0, 9.0, APART / d.spacing);
    let tall = 0.25 + 0.75 * smoothstep(-0.25, 0.3, noise(p / 640.0, 111));
    if keep == 0.0 {
        return 6.0 * tall;
    }
    let wind = DVec3::new(0.35, 0.9, 0.26).normalize();
    let along = p.dot(wind) + 150.0 * noise(p / 520.0, 112) + 34.0 * noise(p / 170.0, 113);
    let t = (along / APART).rem_euclid(1.0);
    let up = if t < RISE { t / RISE } else { (1.0 - t) / (1.0 - RISE) };
    // Hollows are round and crests are sharp.
    lerp(6.0 * tall, 19.0 * tall * up * (0.45 + 0.55 * up), keep)
}

/// Dry salt pans round Vantry, one within reach of a ship that loses its engines on most ways there:
/// kilometres east and north of the town. Everywhere else here breaks a ship's legs at gliding speed.
const PANS: [(f64, f64); 5] = [(-27.0, 16.0), (22.0, 47.0), (-47.0, -38.0), (14.0, -21.0), (19.0, 14.0)];
/// Flat to the first distance from its middle, and gone at the second. Metres.
const PAN: (f64, f64) = (1_800.0, 3_000.0);

/// Oru's land with the pans laid into it, each at the middling height of what was there.
fn oru(radius: f64, dir: DVec3, d: Detail) -> (f64, Cover) {
    static ALL: OnceLock<Vec<(DVec3, f64)>> = OnceLock::new();
    let (h, cover) = oru_before_pans(radius, dir, d);
    // Most places are nowhere near, and need not know where the pans are.
    if dir.dot(direction(vantry::LAT, vantry::LON)) < (70_000.0 / radius).cos() {
        return (h, cover);
    }
    let all = ALL.get_or_init(|| {
        let up = direction(vantry::LAT, vantry::LON);
        let (east, north) = compass(up);
        PANS.iter().map(|(e, n)| {
            let at = (up * radius + (east * *e + north * *n) * 1_000.0).normalize();
            let (a, b) = compass(at);
            let round = (0..60).map(|i| {
                let (s, c) = (f64::from(i) * 2.4).sin_cos();
                let far = PAN.1 * (f64::from(i) / 60.0).sqrt();
                oru_before_pans(radius, (at * radius + (a * s + b * c) * far).normalize(), Detail { spacing: 100.0 }).0
            });
            (at, round.sum::<f64>() / 60.0)
        }).collect()
    });
    let Some((at, level)) = all.iter().find(|p| p.0.distance(dir) * radius < PAN.1) else { return (h, cover) };
    let p = dir * radius;
    // A ragged shore, as water leaves it.
    let shore = 420.0 * noise(p / 900.0, 130) + 120.0 * noise(p / 210.0, 131);
    let away = at.distance(dir) * radius + shore;
    let bed = 1.0 - smoothstep(PAN.0, PAN.1 - 540.0, away);
    let salt = smoothstep(0.75, 1.0, bed);
    let crust = 0.08 * d.octave(p, 28.0, 63);
    (lerp(h, level + crust, bed), Cover { sand: cover.sand * (1.0 - salt), rock: cover.rock * (1.0 - bed), salt: cover.salt.max(salt), scrub: cover.scrub * (1.0 - bed), dune: cover.dune * (1.0 - bed), ..cover })
}

fn oru_before_pans(radius: f64, dir: DVec3, d: Detail) -> (f64, Cover) {
    let p = dir * radius;
    let broad = d.fbm(p, 90_000.0, 3, 10);
    let region = noise(p / 70_000.0, 20);
    let dry_sea = smoothstep(0.12, 0.35, -broad);
    // Bays and spits, or the shore runs straight along the grid of the slow noise.
    let shore = if dry_sea > 0.0 { 0.3 * noise(p / 17_000.0, 26) + 0.12 * noise(p / 4_300.0, 27) } else { 0.0 };
    let mut salt = smoothstep(0.22, 0.32, region + shore) * dry_sea;
    let sandy = noise(p / 45_000.0, 21);
    let mut dunes = smoothstep(0.08, 0.28, sandy) * (1.0 - salt);

    let hills = d.fbm(p, 9_000.0, 4, 30) * lerp(320.0, 60.0, dry_sea);
    // Tall broken buttes in places.
    let butte_area = smoothstep(0.1, 0.4, noise(p / 38_000.0, 22));
    let butte = smoothstep(0.18, 0.42, d.octave(p, 5_200.0, 40) + 0.18 * d.octave(p, 900.0, 41));
    let buttes = 620.0 * butte_area * ledges(butte, 4.0) * (1.0 - dry_sea);

    let mut h = broad * 1500.0 + hills + buttes;
    let mut rock = smoothstep(0.02, 0.2, butte) * butte_area * (1.0 - dry_sea);

    // Wild canyons follow the zero lines of a slow noise.
    let line = noise(p / 34_000.0, 23) + 0.12 * d.octave(p, 5_000.0, 24);
    let wide = 1.0 - smoothstep(0.012, 0.05, line.abs());
    if wide > 0.0 {
        let fade = smoothstep(-0.05, 0.2, noise(p / 60_000.0, 25));
        h -= 480.0 * fade * ledges(wide, 5.0);
        rock = rock.max(fade * (4.0 * wide * (1.0 - wide)).min(1.0));
    }

    // How much of the small stuff below to keep, and of the broken country.
    let mut loose = 1.0;
    let mut room = open(GroundKind::Oru, radius, dir) * (1.0 - salt) * (1.0 - wide);
    let up = direction(vantry::LAT, vantry::LON);
    if dir.dot(up) > (60_000.0 / radius).cos() {
        let (east, north) = compass(up);
        let (x, z) = (-dir.dot(east) * radius, dir.dot(north) * radius);
        let away = x.hypot(z);
        let near = 1.0 - smoothstep(9_000.0, 48_000.0, away);
        let off = (x - vantry::middle(z)).abs();
        let rim = vantry::ELEVATION + vantry::RIM;
        let plateau = rim + smoothstep(700.0, 2_500.0, off) * (50.0 * d.fbm(p, 2_400.0, 3, 50) + 260.0 * smoothstep(0.1, 0.42, d.octave(p, 3_100.0, 51)));
        // Broken peaks at the north end, framed by the canyon under Ondra.
        let north_end = smoothstep(7_500.0, 11_000.0, z) * (1.0 - smoothstep(20_000.0, 26_000.0, z)) * (1.0 - smoothstep(7_000.0, 14_000.0, x.abs()));
        // Sharp crests are where noise crosses zero; they stand on a broad swell.
        let crest = |wavelength, seed| 1.0 - (2.2 * d.octave(p, wavelength, seed).abs()).min(1.0);
        let swell = smoothstep(-0.25, 0.45, d.octave(p, 4_200.0, 56));
        let peak = swell * (0.62 * crest(2_900.0, 57).powi(2) + 0.24 * crest(1_050.0, 58) + 0.1 * crest(380.0, 59) + 0.12);
        let peaks = north_end * (0.8 * peak + 0.2 * ledges(peak, 9.0));
        h = lerp(h, plateau + 2_700.0 * peaks, near.max(north_end));
        rock *= 1.0 - near;
        rock = rock.max(smoothstep(0.03, 0.15, peaks));
        // Clear of the canyon and of the peaks at its end.
        let along = 1.0 - smoothstep(42_000.0, 46_000.0, z.abs());
        room *= (1.0 - along * (1.0 - smoothstep(2_200.0, 3_600.0, off))) * (1.0 - north_end) * smoothstep(6_000.0, 9_000.0, away);
        salt *= 1.0 - near;
        dunes *= 1.0 - near;

        let (crags, bare) = vantry::crags((x - vantry::middle(z)).signum(), z, off);
        let fade = vantry::fade(z);
        if off < 1_400.0 && fade > 0.0 {
            // The city is laid out on a flat plane, so undo the curve of the moon there. The
            // second pass corrects x and z for the height found by the first.
            let level = radius + vantry::ELEVATION;
            let flat = 1.0 - smoothstep(2_000.0, 5_000.0, away);
            // Beyond the built-up part the walls get ragged.
            let wild = smoothstep(1_100.0, 2_200.0, z.abs());
            let rough = wild * (90.0 * d.octave(p, 520.0, 52) + 38.0 * d.octave(p, 150.0, 53) + 12.0 * d.octave(p, 45.0, 54));
            let (mut y, mut slope, mut gully, mut rubble) = (0.0, 0.0, 0.0, 0.0);
            for _ in 0..2 {
                let reach = lerp(radius, (level + y) / dir.dot(up), flat);
                let (x, z) = (-dir.dot(east) * reach, dir.dot(north) * reach);
                let across = x - vantry::middle(z);
                let off = across.abs();
                let plain = vantry::profile((off + rough * smoothstep(60.0, 200.0, off) + vantry::bent(across.signum(), z, off)).max(0.0));
                (y, slope, gully, rubble) = vantry::cut(across.signum(), z, off, plain);
            }
            let steep = smoothstep(0.3, 1.0, slope);
            let on_plane = (level + y) / dir.dot(up) - radius;
            let carved = lerp(vantry::ELEVATION + y, on_plane, flat);
            let inside = fade * (1.0 - smoothstep(600.0, 1_100.0, off));
            h = lerp(h, carved, inside);
            rock = rock.max(inside * smoothstep(0.12, 0.6, slope)) * (1.0 - 0.75 * rubble);
            // Terraces stay smooth where people build. Cliffs keep their crags, except by the pad.
            let pad = 1.0 - smoothstep(130.0, 220.0, z.abs());
            loose = 1.0 - inside * (1.0 - wild) * (1.0 - (steep * (1.0 - pad)).max(gully).max(0.6 * rubble));
        }
        h += crags;
        rock = rock.max(bare);
    }

    // Rock is buried where the sand is deep. Around settled places the ground is as people found it.
    let sea = smoothstep(0.12, 0.26, sandy) * room * (1.0 - rock);
    room *= 1.0 - sea;
    if room > 0.0 {
        let (rise, bare, part) = benchland(p, d, room * (1.0 - 0.7 * rock));
        h += rise;
        rock = rock.max(bare);
        dunes *= 1.0 - part;
    }

    // Small shapes everywhere.
    let ripple = d.octave(p, 260.0, 60);
    let dune = (dunes - sea).max(0.0) * (28.0 * (1.0 - ripple.abs() * 2.0).max(0.0).powi(2) + 0.35 * d.octave(p, 9.0, 61));
    if sea > 0.0 {
        h += sea * sand_sea(p, d);
    }
    let small = (1.0 - 0.85 * sea) * (3.2 * d.octave(p, 90.0, 62) + 1.1 * d.octave(p, 28.0, 63) + 0.35 * d.octave(p, 8.0, 64)) * (1.0 - 0.95 * salt);
    h += (dune * (1.0 - rock) + small * lerp(1.0, 2.2, rock)) * loose;

    let scrub = smoothstep(0.05, 0.3, noise(p / 1_500.0, 65)) * (1.0 - rock) * (1.0 - salt) * (1.0 - dunes) * loose;
    let sand = (1.0 - rock).max(0.0) * (1.0 - salt);
    let tone = (0.5 + 0.55 * noise(p / 26_000.0, 66) + 0.4 * d.octave(p, 5_500.0, 67) + 0.2 * d.octave(p, 1_300.0, 68)).clamp(0.0, 1.0);
    (h, Cover { sand, rock, salt, scrub, dune: sea, tone })
}

/// Round features scattered over a ball, `size` metres apart. Calls `shape` with the distance from
/// the middle over its radius, that radius, and a random number, and adds up the answers.
pub(crate) fn scattered(p: DVec3, body_radius: f64, size: f64, seed: u32, share: f64, shape: impl Fn(f64, f64, f64) -> f64) -> f64 {
    scattered_about(p, body_radius, size, seed, share, |away, wide, random, _| shape(away, wide, random))
}

/// The same for features with a front and a back: `shape` also gets the way from the middle, in metres.
fn scattered_about(p: DVec3, body_radius: f64, size: f64, seed: u32, share: f64, shape: impl Fn(f64, f64, f64, DVec3) -> f64) -> f64 {
    let cell = (p / size).floor();
    let mut sum = 0.0;
    for k in 0..27 {
        let c = cell + DVec3::new((k % 3) as f64 - 1.0, (k / 3 % 3) as f64 - 1.0, (k / 9) as f64 - 1.0);
        let r = |n: u32| hash(c.x as i64, c.y as i64, c.z as i64, seed + n) as f64 / u32::MAX as f64;
        if r(0) > share {
            continue;
        }
        let middle = (c + DVec3::new(r(1), r(2), r(3))) * size;
        // Only cells the ground passes through count, so depth does not change how many there are.
        if (middle.length() - body_radius).abs() > size * 0.5 {
            continue;
        }
        let wide = size * lerp(0.12, 0.42, r(4) * r(4));
        let out = p - middle.normalize() * body_radius;
        let away = out.length() / wide;
        if away < 2.0 {
            sum += shape(away, wide, r(5), out);
        }
    }
    sum
}

/// How far to one side of a line through the middle of a feature a place is, and how far along it, in
/// metres. `random` turns the line. `dir` is straight up.
fn across(out: DVec3, dir: DVec3, random: f64) -> (f64, f64) {
    let (east, north) = compass(dir);
    let (s, c) = (random * std::f64::consts::TAU).sin_cos();
    (out.dot(north * c - east * s), out.dot(east * c + north * s))
}

pub(crate) fn crater(away: f64, wide: f64) -> f64 {
    let bowl = if away < 1.0 { 0.24 * (away * away - 1.0) + 0.05 } else { 0.05 * (1.0 - smoothstep(1.0, 1.9, away)) };
    bowl.max(-0.16) * wide
}

/// A crater of its own age, from 0, a shallow dish with a round rim, to 1, as it was when it was made.
fn worn(away: f64, wide: f64, age: f64) -> f64 {
    let rim = 0.05 * lerp(0.35, 1.0, age);
    let soft = if away < 1.0 { rim - lerp(0.08, 0.21, age) * (1.0 - smoothstep(0.15, 1.0, away)) } else { rim * (1.0 - smoothstep(1.0, 1.9, away)) };
    let fresh = smoothstep(0.55, 0.9, age);
    lerp(soft * wide, crater(away, wide), fresh)
}

/// The walls of larger craters: a few broad terraces near the top that run out along the wall where
/// `gate` is 0, and a few lumps of what was thrown out. Added to [`worn`]; `bend`, `uneven` and `lumps`
/// are noise.
fn terraces(away: f64, wide: f64, gate: f64, bend: f64, uneven: f64, lumps: f64) -> f64 {
    let size = smoothstep(90.0, 160.0, wide);
    if away >= 1.0 {
        // A large crater throws so far that its lumps would cover the country.
        let thrown = smoothstep(1.0, 1.12, away) * (1.0 - smoothstep(1.35, 1.9, away)) * (1.0 - smoothstep(900.0, 3_000.0, wide));
        return size * thrown * (0.05 * wide).min(13.0) * smoothstep(0.55, 0.95, lumps - 0.3 * (1.0 - gate));
    }
    let deep = 0.21 * wide;
    let steps = (2.0 + deep / 90.0).min(7.0).floor();
    let t = (crater(away, wide) / deep + 0.16 / 0.21).clamp(0.0, 1.0);
    let s = (t * steps + 0.8 * bend + 0.35 * uneven).max(0.0);
    let f = s - s.floor();
    let shelf = if f < 0.6 { 0.25 * f / 0.6 } else { 0.25 + 0.75 * (f - 0.6) / 0.4 };
    size * gate * smoothstep(0.25, 0.5, t) * (1.0 - smoothstep(0.9, 1.0, away)) * (shelf - f) * deep / steps
}

/// What time has done to a larger crater: its wall has slid down in terraces and lumps of what was
/// thrown out lie around the rim. Added to `crater`; `uneven` and `lumps` are noise.
fn slumps(away: f64, wide: f64, uneven: f64, lumps: f64) -> f64 {
    let size = smoothstep(90.0, 160.0, wide);
    if away >= 1.0 {
        let thrown = smoothstep(1.0, 1.12, away) * (1.0 - smoothstep(1.35, 1.9, away));
        return size * thrown * (0.05 * wide).min(13.0) * smoothstep(0.35, 0.75, lumps);
    }
    let deep = 0.21 * wide;
    let steps = (deep / 15.0).clamp(2.0, 60.0).floor();
    let t = (crater(away, wide) / deep + 0.16 / 0.21).clamp(0.0, 1.0);
    // Uneven, or the terraces would be rings drawn with a compass.
    let s = (t * steps + 1.6 * uneven).max(0.0);
    let f = s - s.floor();
    let shelf = if f < 0.7 { 0.12 * f / 0.7 } else { 0.12 + 0.88 * (f - 0.7) / 0.3 };
    size * smoothstep(0.0, 0.12, t) * (1.0 - smoothstep(0.9, 1.0, away)) * (shelf - f) * deep / steps
}

/// Ice broken into plates, some of them lifted, with gaps to walk through between all of them. `size`
/// is about how far apart they are. Metres.
fn plates(p: DVec3, d: Detail, size: f64, seed: u32) -> f64 {
    let keep = smoothstep(1.5, 3.0, 1.5 * size / d.spacing);
    if keep == 0.0 {
        return 0.0;
    }
    let q = p / size;
    let cell = q.floor();
    let (mut first, mut second, mut mine) = ((f64::MAX, DVec3::ZERO), (f64::MAX, DVec3::ZERO), cell);
    for k in 0..27 {
        let c = cell + DVec3::new((k % 3) as f64 - 1.0, (k / 3 % 3) as f64 - 1.0, (k / 9) as f64 - 1.0);
        let r = |n: u32| hash(c.x as i64, c.y as i64, c.z as i64, seed + n) as f64 / u32::MAX as f64;
        let middle = c + DVec3::new(r(0), r(1), r(2));
        let far = middle.distance_squared(q);
        if far < first.0 {
            (second, first, mine) = (first, (far, middle), c);
        } else if far < second.0 {
            second = (far, middle);
        }
    }
    let r = |n: u32| hash(mine.x as i64, mine.y as i64, mine.z as i64, seed + n) as f64 / u32::MAX as f64;
    // Metres to the nearest edge of this plate.
    let edge = (second.0 - first.0) / (2.0 * first.1.distance(second.1)) * size;
    let lift = ((r(3) - 0.45) / 0.55).max(0.0) * 5.5;
    let lean = (DVec3::new(r(4), r(5), r(6)) - 0.5) * lerp(0.12, 0.5, lift / 5.5);
    keep * smoothstep(0.5, 4.5, edge) * (lift + lean.dot(q - first.1) * size).max(0.0)
}

/// Ice: plains, crevasses, a frozen sea and geyser cones. `salt` means bare clear ice.
fn sill(radius: f64, dir: DVec3, d: Detail) -> (f64, Cover) {
    let p = dir * radius;
    let broad = d.fbm(p, 60_000.0, 4, 110);
    let sea = smoothstep(0.02, 0.2, -broad);
    let room = open(GroundKind::Sill, radius, dir);
    let (near, far, out_of) = wild(GroundKind::Sill, radius, dir, room);
    // The land runs out under the sea in a bend, not in a fold that shows as a line for miles.
    let bent = 0.5 * (broad - 0.05 + ((broad + 0.05).powi(2) + 0.0004).sqrt());
    let mut h = lerp(lerp(broad.max(-0.05), bent, far) * 1_300.0 + 160.0 * d.fbm(p, 6_000.0, 4, 120), -90.0, sea);

    // Slabs pushed up along pressure ridges.
    let push = d.octave(p, 2_600.0, 130);
    let ridge = 1.0 - (push * 3.2).abs().min(1.0);
    let (mut swell, mut crest) = (34.0 * ridge.powi(6), ridge.powi(6));
    if near > 0.0 && sea > 0.0 {
        // A ragged line of blocks that comes and goes, on a low swell, not one smooth fold.
        let rough = spurs(p, d, 80.0, 165);
        let sharp = (1.0 - 11.0 * (push + 0.03 * rough).abs()).max(0.0) * smoothstep(-0.2, 0.2, noise(p / 1_300.0, 168));
        swell = lerp(swell, 6.0 * (1.0 - (push * 3.2).powi(2)).max(0.0).powi(3) + 17.0 * sharp * (0.75 + 0.35 * rough), near);
        crest = lerp(crest, sharp, near);
    }
    h += swell * sea;
    // Crevasses: long, narrow, in bundles.
    let field = smoothstep(0.05, 0.3, noise(p / 24_000.0, 131)) * (1.0 - sea);
    let stretch = DVec3::new(1.0, 0.28, 0.7);
    let line = d.octave(p * stretch, 700.0, 132) + 0.06 * d.octave(p, 90.0, 133);
    let mut split = field * (1.0 - smoothstep(0.012, 0.05, line.abs()));
    if near > 0.0 && field > 0.0 {
        // The same courses, but bent as a whole: small noise added to `line` cut them into pits without a way out.
        let bent = p + DVec3::new(20.0, 13.0, -17.0) * d.octave(p, 130.0, 159);
        let line = d.octave(bent * stretch, 700.0, 132).abs();
        if line < 0.2 {
            // Wider and narrower, and every few hundred metres drifted snow fills one up: the way out on foot.
            let wide = 1.0 + 0.6 * noise(p / 450.0, 161);
            let drift = smoothstep(-0.25, 0.22, noise(p / 700.0, 160));
            let torn = line * (1.0 + 0.4 * d.octave(p, 90.0, 133) + 0.25 * d.octave(p, 34.0, 162));
            split = lerp(split, field * (1.0 - drift) * (1.0 - smoothstep(0.012 * wide, 0.05 * wide, torn)), near);
        } else {
            split = lerp(split, 0.0, near);
        }
    }
    h -= 85.0 * split;
    // Geyser cones, each with a throat.
    let vents = smoothstep(0.18, 0.34, noise(p / 30_000.0, 134)) * (1.0 - sea);
    let cones = if vents > 0.0 && d.spacing < 200.0 {
        let bend = LazyCell::new(|| if near > 0.0 { near * (0.14 + 0.14 * noise(p / 110.0, 163) + 0.05 * noise(p / 31.0, 164)) } else { 0.0 });
        vents * scattered_about(p, radius, 900.0, 140, 0.5, |a, wide, random, out| {
            let a = a * (1.0 + *bend);
            let tall = lerp(0.32, lerp(0.22, 0.34, random), near);
            let cone = tall * (1.0 - smoothstep(0.0, 1.0, a)) - 0.5 * (1.0 - smoothstep(0.03, 0.12, a));
            // One side of each is broken down to the bottom of its throat, or nobody who fell in could leave.
            let (side, along) = across(out, dir, random);
            let side = (side / wide + 2.0 * (*bend - 0.14 * near) * a).abs();
            let breach = if along > 0.0 { out_of * (1.0 - smoothstep(0.03, 0.08 + 0.35 * a, side)) * smoothstep(0.0, 0.03, along / wide) } else { 0.0 };
            let way = lerp(tall - 0.5, 0.0, ((a - 0.03) / 0.97).clamp(0.0, 1.0));
            wide * lerp(cone, cone.min(way), breach)
        })
    } else {
        0.0
    };
    h += cones;
    let room = room * (1.0 - vents) * (1.0 - split);
    let (broken, bare) = if room > 0.0 { broken_ice(p, d, room, near, push, line) } else { (0.0, 0.0) };
    h += broken;
    // Broken blocks and wind-cut snow.
    let blocks = smoothstep(0.1, 0.4, noise(p / 5_000.0, 135));
    if blocks > 0.0 {
        let steps = if near < 1.0 { 7.0 * ledges((0.5 + d.octave(p, 46.0, 136)).clamp(0.0, 1.0), 3.0) } else { 0.0 };
        // None down in a crevasse, where they would bar the way along it.
        let clear = 1.0 - (3.0 * split).min(1.0);
        h += blocks * lerp(steps, if near > 0.0 { 2.0 + clear * plates(p, d, 27.0, 170) } else { 0.0 }, near) * lerp(1.0, 0.4, sea);
    }
    h += 1.6 * d.octave(p, 70.0, 137) + 0.5 * d.octave(p * DVec3::new(1.0, 1.0, 3.0), 22.0, 138) + 0.15 * d.octave(p, 7.0, 139);

    let rock = (split.max(blocks * 0.5).max(0.8 * bare) + 0.6 * crest * sea).min(1.0);
    let salt = sea * smoothstep(-0.1, 0.25, noise(p / 3_000.0, 141)) * (1.0 - rock);
    let tone = (0.5 + 0.5 * noise(p / 18_000.0, 142) + 0.3 * d.octave(p, 2_000.0, 143)).clamp(0.0, 1.0);
    (h, Cover { sand: 1.0 - rock, rock, salt, scrub: 0.0, dune: 0.0, tone })
}

/// Grey and half eaten: craters, stepped mine pits and spoil heaps beside them.
fn hale(radius: f64, dir: DVec3, d: Detail) -> (f64, Cover) {
    let p = dir * radius;
    let mut h = d.fbm(p, 45_000.0, 4, 210) * 1_500.0 + 130.0 * d.fbm(p, 4_000.0, 4, 220);
    let room = open(GroundKind::Hale, radius, dir);
    // Most of it lies in patches, with calm ground to set down on between them.
    let part = if room > 0.0 { room * smoothstep(0.07, 0.21, noise(p / 5_500.0, 332)) } else { 0.0 };
    let (uneven, lumps) = if room > 0.0 { (d.octave(p, 240.0, 330) + 0.25 * spurs(p, d, 90.0, 334), 0.5 + 0.8 * d.octave(p, 65.0, 331)) } else { (0.0, 0.0) };
    let (near, far, out_of) = wild(GroundKind::Hale, radius, dir, room);
    for (k, size) in [26_000.0, 7_000.0, 1_900.0, 420.0, 95.0].into_iter().enumerate() {
        if size * 0.12 > d.spacing {
            let (k, new) = (k as u32, if size > 1_000.0 { far } else { near });
            // No two outlines alike, and none of them drawn with a compass. Never below 1, or the far edge would be cut off.
            // Worked out only where there is a crater.
            let bend = LazyCell::new(|| noise(p / (0.3 * size), 340 + k));
            let fray = LazyCell::new(|| noise(p / (0.08 * size), 345 + k));
            let gate = LazyCell::new(|| smoothstep(-0.15, 0.25, noise(p / (0.17 * size), 350 + k)));
            h += scattered(p, radius, size, 230 + 10 * k, 0.75, |a, wide, random| {
                let b = if new > 0.0 { a * (1.0 + new * (0.15 + 0.12 * *bend + 0.03 * *fray).max(0.0)) } else { a };
                // The largest keep their depth: a change of hundreds of metres would show as a slope round every landing.
                let age = if size > 5_000.0 { 1.0 } else { random };
                let bowl = if new > 0.0 { lerp(crater(a, wide), worn(b, wide, age), new) } else { crater(a, wide) };
                let aged = room > 0.0 && wide > 90.0 && a < 1.9;
                if !aged {
                    return bowl;
                }
                let old = if new < 1.0 { slumps(a, wide, uneven, lumps * part) } else { 0.0 };
                let later = if new > 0.0 { lerp(0.4, 1.0, age) * terraces(b, wide, *gate, *bend, uneven, lumps * part) } else { 0.0 };
                bowl + lerp(part, room, smoothstep(250.0, 600.0, wide)) * lerp(old, later, new)
            });
        }
    }
    // Low scarps where the crust has cracked and dropped, some of them the edges of old diggings.
    const SCARPS: [(f64, f64); 8] = [(0.3, 0.0), (0.32, 9.0), (0.45, 11.0), (0.475, 25.0), (0.6, 27.0), (0.62, 36.0), (0.74, 38.0), (0.765, 52.0)];
    let mut bare = 0.0;
    if part > 0.0 {
        let (rise, steep) = benches(&SCARPS, 0.4 + 0.9 * d.octave(p, 950.0, 333) + 0.16 * uneven + 0.03 * lumps);
        h += part * rise;
        bare = 0.7 * part * steep;
    }
    let worked = smoothstep(0.0, 0.2, noise(p / 33_000.0, 290));
    let mut cut = bare;
    if worked > 0.0 {
        let bend = if far > 0.0 { far * (0.1 + 0.1 * noise(p / 1_900.0, 360) + 0.02 * noise(p / 330.0, 361)).max(0.0) } else { 0.0 };
        let road = Cell::new(0.0f64);
        let pit = scattered_about(p, radius, 9_000.0, 300, 0.6, |a, wide, random, out| {
            // A way for machines cuts straight through the steps on both sides, as craters may have spoilt one.
            let (side, _) = across(out, dir, random);
            let b = a * (1.0 + bend);
            let here = if a < 1.0 { out_of * (1.0 - smoothstep(16.0, 46.0, (side + 250.0 * bend).abs())) } else { 0.0 };
            road.set(road.get().max(here));
            // As even as it can be. Small pits are shallower, or it would still be too steep to climb.
            lerp(1.0 - smoothstep(0.35, 1.0, b), 1.0 - ((b - 0.35) / 0.65).clamp(0.0, 1.0), here) * lerp(1.0, (wide / 2_200.0).min(1.0), far)
        }).min(1.0);
        h -= worked * 520.0 * lerp(ledges(pit, 9.0), pit, road.get());
        cut = (worked * (4.0 * pit * (1.0 - pit)).min(1.0)).max(bare);
        if d.spacing < 200.0 {
            let bend = LazyCell::new(|| if near > 0.0 { near * (0.18 + 0.18 * noise(p / 120.0, 362) + 0.05 * noise(p / 37.0, 363)) } else { 0.0 });
            let heaps = scattered(p, radius, 1_300.0, 310, 0.5, |a, wide, _| {
                // Rounded at the top by those who tipped it there.
                let b = a * (1.0 + *bend);
                0.3 * wide * (1.0 - lerp(b, (b * b + 0.006).sqrt(), near)).max(0.0)
            });
            h += worked * (1.0 - pit) * heaps.min(95.0);
        }
    }
    h += 2.2 * d.octave(p, 60.0, 320) + 0.7 * d.octave(p, 18.0, 321) + 0.2 * d.octave(p, 7.0, 322);
    let tone = (0.5 + 0.5 * noise(p / 14_000.0, 323) + 0.3 * d.octave(p, 1_700.0, 324)).clamp(0.0, 1.0);
    (h, Cover { sand: 1.0 - cut, rock: cut, salt: 0.0, scrub: 0.0, dune: 0.0, tone })
}

#[cfg(test)]
mod canyon_tests {
    use super::vantry::*;

    #[test]
    fn the_wild_shapes_of_the_canyon_stay_clear_of_everything_built() {
        let plain = |side: f64, z: f64, off: f64| {
            let p = profile(off);
            cut(side, z, off, p) == (p.0, p.1, 0.0, 0.0)
        };
        let gap = |side: f64, z: f64| side < 0.0 && GULLIES.iter().any(|g| (z - g.0).abs() < GAP);
        let same = |side: f64, z: f64, off: f64| bent(side, z, off) == 0.0 && crags(side, z, off).0 == 0.0 && (gap(side, z) || plain(side, z, off));
        for side in [-1.0, 1.0] {
            for z in (-BUILT.1 as i32..=BUILT.1 as i32).step_by(7) {
                for off in (141..=BUILT.0 as i32).step_by(3) {
                    assert!(same(side, z.into(), off.into()), "side {side}, z {z}, {off} m from the middle");
                }
            }
        }
        // The turned and moved copies of every piece: twelve numbers each, the place last.
        let city = include_str!("../../../client/assets/places/vantry.json");
        let mut seen = 0;
        for set in city.split("\"xf\":[").skip(1) {
            let set = set.split("]]").next().unwrap();
            let numbers: Vec<f64> = set.split([',', '[', ']']).filter_map(|n| n.trim().parse().ok()).collect();
            for at in numbers.as_chunks::<12>().0.iter().map(|n| &n[9..]) {
                let across = at[0] - middle(at[2]);
                let on_ground = at[1] - profile(across.abs()).0 < 40.0;
                for reach in [-8.0, 0.0, 8.0] {
                    assert!(!on_ground || same(across.signum(), at[2], across.abs() + reach), "the ground under {at:?} has moved");
                }
                seen += 1;
            }
        }
        assert!(seen > 900, "only {seen} pieces read");
    }

    #[test]
    fn the_gullies_are_deep_and_open_to_the_sky() {
        for (z, ..) in GULLIES {
            let depth = |off: f64| {
                let lowest = (-25..=25).map(|k| cut(-1.0, z + f64::from(k), off, profile(off)).0).fold(f64::MAX, f64::min);
                profile(off).0 - lowest
            };
            assert!(depth(290.0) > 25.0 && depth(360.0) > 60.0 && depth(480.0) > 60.0, "at {z}: {:.0}, {:.0} and {:.0} m", depth(290.0), depth(360.0), depth(480.0));
            // Rubble lies at its foot, and both ends join the wall without a step.
            assert!(depth(190.0) < -3.0, "at {z}: {:.0} m", depth(190.0));
            assert!(depth(151.0).abs() < 3.0 && depth(779.0).abs() < 3.0, "at {z}: {:.1} and {:.1} m", depth(151.0), depth(779.0));
        }
    }
}

#[cfg(test)]
mod pan_tests {
    use super::*;

    #[test]
    fn pans_are_flat_and_keep_away_from_where_people_are() {
        const R: f64 = 200_000.0;
        let up = direction(vantry::LAT, vantry::LON);
        let (east, north) = compass(up);
        for (e, n) in PANS {
            let at = (up * R + (east * e + north * n) * 1_000.0).normalize();
            let nearest = settled(GroundKind::Oru).iter().map(|s| s.distance(at) * R).fold(f64::MAX, f64::min);
            let (a, b) = compass(at);
            let spots: Vec<DVec3> = (0..400).map(|i| {
                let ((s, c), far) = ((f64::from(i) * 2.4).sin_cos(), 1_200.0 * (f64::from(i) / 400.0).sqrt());
                (at * R + (a * s + b * c) * far).normalize()
            }).collect();
            let before = spots.iter().map(|p| oru_before_pans(R, *p, Detail { spacing: 0.1 }).0);
            let (low, high) = before.fold((f64::MAX, f64::MIN), |(l, h), y| (l.min(y), h.max(y)));
            println!("pan {e} {n}: nearest place {nearest:.0} m, the land there rose {:.0} m", high - low);
            assert!(nearest > PAN.1 + 1_000.0, "pan {e} {n} is {nearest:.0} m from a place");
            let heights: Vec<f64> = spots.iter().map(|p| height(GroundKind::Oru, R, *p)).collect();
            let (low, high) = heights.iter().fold((f64::MAX, f64::MIN), |(l, h), y| (l.min(*y), h.max(*y)));
            assert!(high - low < 0.5, "pan {e} {n} rises {:.1} m", high - low);
            assert!(spots.iter().all(|p| land(GroundKind::Oru, R, *p, 2.4).1.salt > 0.95));
        }
    }
}

#[cfg(test)]
mod open_tests {
    use super::*;

    const MOONS: [(GroundKind, f64); 3] = [(GroundKind::Oru, 200_000.0), (GroundKind::Sill, 125_000.0), (GroundKind::Hale, 90_000.0)];

    /// Evenly spread directions.
    fn spread(n: usize) -> impl Iterator<Item = DVec3> {
        (0..n).map(move |k| {
            let y = 1.0 - (k as f64 + 0.5) * 2.0 / n as f64;
            let (s, c) = (k as f64 * 2.399963).sin_cos();
            DVec3::new((1.0 - y * y).sqrt() * c, y, (1.0 - y * y).sqrt() * s)
        })
    }

    #[test]
    fn broken_country_keeps_clear_of_everything_built() {
        assert_eq!(MOONS.map(|(k, _)| settled(k).len() > 10), [true; 3], "sites, caves and Vantry are known");
        for (kind, r) in MOONS {
            for &up in settled(kind) {
                let (east, north) = compass(up);
                for k in 0..200 {
                    let (s, c) = (f64::from(k) * 2.399963).sin_cos();
                    let away = 1_950.0 * (f64::from(k) / 199.0).sqrt();
                    let dir = (up * r + (east * c + north * s) * away).normalize();
                    assert_eq!(open(kind, r, dir), 0.0, "{kind:?}: {away:.0} m from {up}");
                }
            }
        }
    }

    #[test]
    fn the_ground_people_built_on_is_what_it_was() {
        let mut seen = 0;
        for line in include_str!("../tests/ground_before.txt").lines().filter(|l| !l.starts_with('#')) {
            let mut words = line.split(' ');
            let name = words.next().unwrap();
            let [lat, lon, was] = [(); 3].map(|()| words.next().unwrap().parse::<f64>().unwrap());
            let (kind, r) = *MOONS.iter().find(|m| format!("{:?}", m.0) == name).unwrap();
            let h = height(kind, r, direction(lat, lon));
            assert!((h - was).abs() < 1e-3, "{name} {lat}, {lon}: {h:.4}, not {was}");
            seen += 1;
        }
        assert_eq!(seen, 95);
    }

    #[test]
    fn open_country_has_cliffs_and_plenty_of_calm_ground_between() {
        for (kind, r) in MOONS {
            let (mut cliffs, mut dunes, mut calm, mut all) = (0, 0, 0, 0);
            for up in spread(400) {
                let (east, _) = compass(up);
                // Along 2 km, as a low flight sees it.
                let line: Vec<f64> = (0..=250).map(|k| height(kind, r, (up * r + east * f64::from(k) * 8.0).normalize())).collect();
                all += 1;
                let cliff = line.windows(2).any(|w| (w[1] - w[0]).abs() > 5.5);
                cliffs += usize::from(cliff);
                dunes += usize::from(!cliff && land(kind, r, up, 2.4).1.dune > 0.5);
                // A hundred metres in a row to set down on, no steeper than one in eight.
                calm += usize::from(line.windows(13).any(|w| w.windows(2).all(|w| (w[1] - w[0]).abs() < 1.0)));
            }
            let [cliffs, dunes, calm] = [cliffs, dunes, calm].map(|n| n as f64 / f64::from(all));
            println!("{kind:?}: cliffs in {cliffs:.2}, dunes in {dunes:.2}, room to land in {calm:.2}");
            assert!(cliffs > 0.3 && cliffs + dunes > 0.4, "{kind:?}: cliffs in {cliffs:.2} of the places, dunes in {dunes:.2}");
            // Hale was full of craters before, and had 0.94.
            assert!(calm > if kind == GroundKind::Hale { 0.7 } else { 0.9 }, "{kind:?}: room to land in {calm:.2} of the places");
        }
    }
}
