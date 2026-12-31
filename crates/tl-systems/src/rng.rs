use glam::DVec3;

/// splitmix64. The seed lives in the state, so a replay gives the same fight.
pub fn next(seed: &mut u64) -> u64 {
    *seed = seed.wrapping_add(0x9E37_79B9_7F4A_7C15);
    let mut z = *seed;
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

/// 0..1.
pub fn unit(seed: &mut u64) -> f64 {
    (next(seed) >> 11) as f64 / (1u64 << 53) as f64
}

pub fn chance(seed: &mut u64, p: f64) -> bool {
    unit(seed) < p
}

/// Each axis -1..1.
pub fn cube(seed: &mut u64) -> DVec3 {
    DVec3::new(unit(seed), unit(seed), unit(seed)) * 2.0 - DVec3::ONE
}
