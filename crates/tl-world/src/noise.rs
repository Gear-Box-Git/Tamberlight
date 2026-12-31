//! Gradient noise on f64 coordinates. The same answer on every machine that follows IEEE 754.

use glam::DVec3;

pub(crate) fn hash(x: i64, y: i64, z: i64, seed: u32) -> u32 {
    let mut h = (x as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15)
        ^ (y as u64).wrapping_mul(0xC2B2_AE3D_27D4_EB4F)
        ^ (z as u64).wrapping_mul(0x1656_67B1_9E37_79F9)
        ^ (seed as u64).wrapping_mul(0x27D4_EB2F_1656_67C5);
    h ^= h >> 32;
    h = h.wrapping_mul(0xD6E8_FEB8_6659_FD93);
    (h >> 32) as u32
}

fn grad(h: u32, x: f64, y: f64, z: f64) -> f64 {
    // The 12 cube-edge directions, four of them twice.
    match h & 15 {
        0 | 12 => x + y,
        1 | 13 => -x + y,
        2 => x - y,
        3 => -x - y,
        4 => x + z,
        5 => -x + z,
        6 => x - z,
        7 => -x - z,
        8 => y + z,
        9 | 14 => -y + z,
        10 => y - z,
        _ => -y - z,
    }
}

/// Smooth noise in about -1..=1 with features one unit across.
pub fn noise(p: DVec3, seed: u32) -> f64 {
    let f = p.floor();
    let (i, j, k) = (f.x as i64, f.y as i64, f.z as i64);
    let d = p - f;
    let fade = |t: f64| t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
    let (u, v, w) = (fade(d.x), fade(d.y), fade(d.z));
    let g = |a: i64, b: i64, c: i64| {
        grad(hash(i + a, j + b, k + c, seed), d.x - a as f64, d.y - b as f64, d.z - c as f64)
    };
    let mix = |a: f64, b: f64, t: f64| a + (b - a) * t;
    let x0 = mix(mix(g(0, 0, 0), g(1, 0, 0), u), mix(g(0, 1, 0), g(1, 1, 0), u), v);
    let x1 = mix(mix(g(0, 0, 1), g(1, 0, 1), u), mix(g(0, 1, 1), g(1, 1, 1), u), v);
    mix(x0, x1, w)
}

pub fn smoothstep(a: f64, b: f64, x: f64) -> f64 {
    let t = ((x - a) / (b - a)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

pub fn lerp(a: f64, b: f64, t: f64) -> f64 {
    a + (b - a) * t
}
