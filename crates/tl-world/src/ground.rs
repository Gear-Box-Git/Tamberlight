//! The shape of the land. One function decides both what is drawn and what is hit.
//!
//! Heights are metres above the body's datum radius, for a direction in the body's own frame.

use crate::data::GroundKind;
use crate::noise::{lerp, noise, smoothstep};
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
    pub const LAT: f64 = 22.0;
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
    let mut salt = smoothstep(0.22, 0.32, region) * dry_sea;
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
        let north_end = smoothstep(9_000.0, 13_000.0, z) * (1.0 - smoothstep(20_000.0, 26_000.0, z)) * (1.0 - smoothstep(7_000.0, 14_000.0, x.abs()));
        let peak = smoothstep(-0.05, 0.62, d.octave(p, 4_200.0, 56) + 0.35 * d.octave(p, 1_500.0, 57) + 0.16 * d.octave(p, 480.0, 58));
        let peaks = north_end * (0.35 * peak + 0.65 * ledges(peak * peak, 5.0));
        h = lerp(h, plateau + 2_300.0 * peaks, near.max(north_end));
        rock *= 1.0 - near;
        rock = rock.max(smoothstep(0.03, 0.15, peaks));
        salt *= 1.0 - near;
        dunes *= 1.0 - near;

        let fade = vantry::fade(z);
        if off < 1_400.0 && fade > 0.0 {
            // The city is laid out on a flat plane, so undo the curve of the moon there. The
            // second pass corrects x and z for the height found by the first.
            let level = radius + vantry::ELEVATION;
            let flat = 1.0 - smoothstep(2_000.0, 5_000.0, away);
            // Beyond the built-up part the walls get ragged.
            let wild = smoothstep(1_100.0, 2_200.0, z.abs());
            let rough = wild * (90.0 * d.octave(p, 520.0, 52) + 38.0 * d.octave(p, 150.0, 53) + 12.0 * d.octave(p, 45.0, 54));
            let (mut y, mut slope) = (0.0, 0.0);
            for _ in 0..2 {
                let reach = lerp(radius, (level + y) / dir.dot(up), flat);
                let (x, z) = (-dir.dot(east) * reach, dir.dot(north) * reach);
                let off = (x - vantry::middle(z)).abs();
                (y, slope) = vantry::profile((off + rough * smoothstep(60.0, 200.0, off)).max(0.0));
            }
            let steep = smoothstep(0.3, 1.0, slope);
            let on_plane = (level + y) / dir.dot(up) - radius;
            let carved = lerp(vantry::ELEVATION + y, on_plane, flat);
            let inside = fade * (1.0 - smoothstep(600.0, 1_100.0, off));
            h = lerp(h, carved, inside);
            rock = rock.max(inside * smoothstep(0.12, 0.6, slope));
            // Terraces stay smooth where people build. Cliffs keep their crags, except by the pad.
            let pad = 1.0 - smoothstep(130.0, 220.0, z.abs());
            loose = 1.0 - inside * (1.0 - wild) * (1.0 - steep * (1.0 - pad));
        }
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
