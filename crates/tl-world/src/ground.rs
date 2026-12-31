//! The shape of the land. One function decides both what is drawn and what is hit.
//!
//! Heights are metres above the body's datum radius, for a direction in the body's own frame.

use crate::data::GroundKind;
use crate::noise::{hash, lerp, noise, smoothstep};
use glam::DVec3;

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
    /// Redder (0) to paler (1) country, for looks only.
    pub tone: f64,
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

fn oru(radius: f64, dir: DVec3, d: Detail) -> (f64, Cover) {
    let p = dir * radius;
    let broad = d.fbm(p, 90_000.0, 3, 10);
    let region = noise(p / 70_000.0, 20);
    let dry_sea = smoothstep(0.12, 0.35, -broad);
    // Bays and spits, or the shore runs straight along the grid of the slow noise.
    let shore = if dry_sea > 0.0 { 0.3 * noise(p / 17_000.0, 26) + 0.12 * noise(p / 4_300.0, 27) } else { 0.0 };
    let mut salt = smoothstep(0.22, 0.32, region + shore) * dry_sea;
    let mut dunes = smoothstep(0.08, 0.28, noise(p / 45_000.0, 21)) * (1.0 - salt);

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

    // How much of the small stuff below to keep.
    let mut loose = 1.0;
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

    // Small shapes everywhere.
    let ripple = d.octave(p, 260.0, 60);
    let dune = dunes * (28.0 * (1.0 - ripple.abs() * 2.0).max(0.0).powi(2) + 0.35 * d.octave(p, 9.0, 61));
    let small = (3.2 * d.octave(p, 90.0, 62) + 1.1 * d.octave(p, 28.0, 63) + 0.35 * d.octave(p, 8.0, 64)) * (1.0 - 0.95 * salt);
    h += (dune * (1.0 - rock) + small * lerp(1.0, 2.2, rock)) * loose;

    let scrub = smoothstep(0.05, 0.3, noise(p / 1_500.0, 65)) * (1.0 - rock) * (1.0 - salt) * (1.0 - dunes) * loose;
    let sand = (1.0 - rock).max(0.0) * (1.0 - salt);
    let tone = (0.5 + 0.55 * noise(p / 26_000.0, 66) + 0.4 * d.octave(p, 5_500.0, 67) + 0.2 * d.octave(p, 1_300.0, 68)).clamp(0.0, 1.0);
    (h, Cover { sand, rock, salt, scrub, tone })
}

/// Round features scattered over a ball, `size` metres apart. Calls `shape` with the distance from
/// the middle over its radius, that radius, and a random number, and adds up the answers.
pub(crate) fn scattered(p: DVec3, body_radius: f64, size: f64, seed: u32, share: f64, shape: impl Fn(f64, f64, f64) -> f64) -> f64 {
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
        let away = (middle.normalize() * body_radius - p).length() / wide;
        if away < 2.0 {
            sum += shape(away, wide, r(5));
        }
    }
    sum
}

pub(crate) fn crater(away: f64, wide: f64) -> f64 {
    let bowl = if away < 1.0 { 0.24 * (away * away - 1.0) + 0.05 } else { 0.05 * (1.0 - smoothstep(1.0, 1.9, away)) };
    bowl.max(-0.16) * wide
}

/// Ice: plains, crevasses, a frozen sea and geyser cones. `salt` means bare clear ice.
fn sill(radius: f64, dir: DVec3, d: Detail) -> (f64, Cover) {
    let p = dir * radius;
    let broad = d.fbm(p, 60_000.0, 4, 110);
    let sea = smoothstep(0.02, 0.2, -broad);
    let mut h = lerp(broad.max(-0.05) * 1_300.0 + 160.0 * d.fbm(p, 6_000.0, 4, 120), -90.0, sea);

    // Slabs pushed up along pressure ridges.
    let ridge = 1.0 - (d.octave(p, 2_600.0, 130) * 3.2).abs().min(1.0);
    h += 34.0 * ridge.powi(6) * sea;
    // Crevasses: long, narrow, in bundles.
    let field = smoothstep(0.05, 0.3, noise(p / 24_000.0, 131)) * (1.0 - sea);
    let stretch = DVec3::new(1.0, 0.28, 0.7);
    let line = d.octave(p * stretch, 700.0, 132) + 0.06 * d.octave(p, 90.0, 133);
    let split = field * (1.0 - smoothstep(0.012, 0.05, line.abs()));
    h -= 85.0 * split;
    // Geyser cones, each with a throat.
    let vents = smoothstep(0.18, 0.34, noise(p / 30_000.0, 134)) * (1.0 - sea);
    let cones = if vents > 0.0 && d.spacing < 200.0 {
        vents * scattered(p, radius, 900.0, 140, 0.5, |a, wide, _| {
            wide * (0.32 * (1.0 - smoothstep(0.0, 1.0, a)) - 0.5 * (1.0 - smoothstep(0.03, 0.12, a)))
        })
    } else {
        0.0
    };
    h += cones;
    // Broken blocks and wind-cut snow.
    let blocks = smoothstep(0.1, 0.4, noise(p / 5_000.0, 135));
    h += blocks * 7.0 * ledges((0.5 + d.octave(p, 46.0, 136)).clamp(0.0, 1.0), 3.0) * lerp(1.0, 0.4, sea);
    h += 1.6 * d.octave(p, 70.0, 137) + 0.5 * d.octave(p * DVec3::new(1.0, 1.0, 3.0), 22.0, 138) + 0.15 * d.octave(p, 7.0, 139);

    let rock = (split.max(blocks * 0.5) + 0.6 * ridge.powi(6) * sea).min(1.0);
    let salt = sea * smoothstep(-0.1, 0.25, noise(p / 3_000.0, 141)) * (1.0 - rock);
    let tone = (0.5 + 0.5 * noise(p / 18_000.0, 142) + 0.3 * d.octave(p, 2_000.0, 143)).clamp(0.0, 1.0);
    (h, Cover { sand: 1.0 - rock, rock, salt, scrub: 0.0, tone })
}

/// Grey and half eaten: craters, stepped mine pits and spoil heaps beside them.
fn hale(radius: f64, dir: DVec3, d: Detail) -> (f64, Cover) {
    let p = dir * radius;
    let mut h = d.fbm(p, 45_000.0, 4, 210) * 1_500.0 + 130.0 * d.fbm(p, 4_000.0, 4, 220);
    for (k, size) in [26_000.0, 7_000.0, 1_900.0, 420.0, 95.0].into_iter().enumerate() {
        if size * 0.12 > d.spacing {
            h += scattered(p, radius, size, 230 + 10 * k as u32, 0.75, |a, wide, _| crater(a, wide));
        }
    }
    let worked = smoothstep(0.0, 0.2, noise(p / 33_000.0, 290));
    let mut cut = 0.0;
    if worked > 0.0 {
        let pit = scattered(p, radius, 9_000.0, 300, 0.6, |a, _, _| 1.0 - smoothstep(0.35, 1.0, a)).min(1.0);
        h -= worked * 520.0 * ledges(pit, 9.0);
        cut = worked * (4.0 * pit * (1.0 - pit)).min(1.0);
        if d.spacing < 200.0 {
            let heaps = scattered(p, radius, 1_300.0, 310, 0.5, |a, wide, _| 0.3 * wide * (1.0 - a).max(0.0));
            h += worked * (1.0 - pit) * heaps.min(95.0);
        }
    }
    h += 2.2 * d.octave(p, 60.0, 320) + 0.7 * d.octave(p, 18.0, 321) + 0.2 * d.octave(p, 7.0, 322);
    let tone = (0.5 + 0.5 * noise(p / 14_000.0, 323) + 0.3 * d.octave(p, 1_700.0, 324)).clamp(0.0, 1.0);
    (h, Cover { sand: 1.0 - cut, rock: cut, salt: 0.0, scrub: 0.0, tone })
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
