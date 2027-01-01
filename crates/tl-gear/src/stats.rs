//! What a gun does with its parts fitted: one sum used by the workbench preview and by the game.

use serde::{Deserialize, Serialize};

use crate::{
    catalogue::{Catalogue, GunSpec, Kind, Maker, PartSpec, Slot},
    chance::unit,
};

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Stats {
    // The seven bars on the workbench.
    pub damage: f64,
    pub kick: f64,
    pub aim_s: f64,
    /// Seconds to bring it up from the side.
    pub raise_s: f64,
    /// Share of walking speed left while aiming.
    pub walk: f64,
    /// Half angle of the cone when aimed, in degrees.
    pub spread: f64,
    pub noise_m: f64,
    pub weight_g: f64,
    pub pierce: f64,
    // The rest.
    pub hip: f64,
    pub length_mm: f64,
    pub near: f64,
    pub far: f64,
    pub heat: f64,
    pub dirt: f64,
    pub sway: f64,
    pub cold_sway: f64,
    pub rest: f64,
    pub low_g_kick: f64,
    pub reload: f64,
    pub flash: f64,
    pub zoom: f64,
    pub capacity: u32,
    pub sees_heat: bool,
    pub ranges: bool,
    pub light_m: f64,
}

impl Stats {
    /// Degrees a second the gun can swing: the handling sum. Long and heavy is slow.
    pub fn swing(&self) -> f64 {
        620.0 / (1.0 + 0.55 * self.weight_g / 1000.0 * self.length_mm / 1000.0)
    }

    /// Whether it can be held level with this many metres in front of the shoulder.
    pub fn fits_in(&self, room: f64) -> bool {
        self.length_mm / 1000.0 + 0.1 <= room
    }

    /// Share of damage left at a distance.
    pub fn at_range(&self, metres: f64) -> f64 {
        1.0 - 0.5 * ((metres - self.near) / (self.far - self.near)).clamp(0.0, 1.0)
    }

    /// The heaviest armour it gets through, for the last bar.
    pub fn stops_at(&self) -> &'static str {
        match self.pierce {
            p if p < 25.0 => "Stops at light",
            p if p < 45.0 => "Stops at medium",
            p if p < 70.0 => "Stops at heavy",
            _ => "Goes through all",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum FitError {
    UnknownPart,
    /// The gun has no place for this kind of part.
    NoPlace,
    WrongSize,
    WrongKind,
    /// Kettle & Pike guns carry no power.
    NoPower,
    /// Two parts for one place.
    PlaceTaken,
}

pub fn can_fit(gun: &GunSpec, part: &PartSpec) -> Result<(), FitError> {
    if !gun.slots.contains(&part.slot) {
        return Err(FitError::NoPlace);
    }
    if !gun.maker.shares_parts() && !(part.sizes.0..=part.sizes.1).contains(&gun.size) {
        return Err(FitError::WrongSize);
    }
    if !part.kinds.is_empty() && !part.kinds.contains(&gun.kind) {
        return Err(FitError::WrongKind);
    }
    if part.powered && gun.maker == Maker::Kettle {
        return Err(FitError::NoPower);
    }
    Ok(())
}

/// Work out a gun with these parts. `seed` is the gun's own number, which matters only for
/// makers whose guns are each one of a kind.
pub fn fit(cat: &Catalogue, gun: &GunSpec, parts: &[String], seed: u64) -> Result<Stats, FitError> {
    let mut s = Stats {
        damage: gun.damage,
        kick: gun.kick,
        aim_s: gun.aim,
        raise_s: gun.kind.feel().raise_s,
        walk: gun.kind.feel().walk,
        spread: gun.spread.0,
        noise_m: gun.noise,
        weight_g: gun.weight_g,
        pierce: gun.pierce,
        hip: gun.spread.1,
        length_mm: gun.length_mm,
        near: gun.near,
        far: gun.far,
        heat: gun.heat,
        dirt: 1.0,
        sway: 1.0,
        cold_sway: 1.0,
        rest: 0.6,
        low_g_kick: 1.0,
        reload: gun.reload,
        flash: 1.0,
        zoom: gun.zoom,
        capacity: gun.capacity,
        sees_heat: false,
        ranges: false,
        light_m: 0.0,
    };
    if gun.maker.one_of_a_kind() {
        // Four quirks that add up to nothing, so no copy is simply better than another.
        let raw: [f64; 4] = std::array::from_fn(|i| unit(seed, i as u64) - 0.5);
        let mean = raw.iter().sum::<f64>() / 4.0;
        let quirk = raw.map(|r| 1.0 + (r - mean) * 0.16);
        s.damage /= quirk[0];
        s.kick *= quirk[1];
        s.aim_s *= quirk[2];
        s.spread *= quirk[3];
    }
    let mut taken: Vec<Slot> = Vec::new();
    for id in parts {
        let p = cat.part(id).ok_or(FitError::UnknownPart)?;
        can_fit(gun, p)?;
        if taken.contains(&p.slot) {
            return Err(FitError::PlaceTaken);
        }
        taken.push(p.slot);
        s.damage *= p.damage;
        s.kick *= p.kick;
        s.aim_s *= p.aim;
        s.spread *= p.spread;
        s.noise_m *= p.noise;
        s.weight_g += p.weight_g;
        s.pierce *= p.pierce;
        s.hip *= p.hip;
        s.length_mm += p.length_mm;
        s.near *= p.reach;
        s.far *= p.reach;
        s.heat *= p.heat;
        s.dirt *= p.dirt;
        s.sway *= p.sway;
        s.cold_sway *= p.cold_sway;
        s.rest *= p.rest;
        s.low_g_kick *= p.low_g_kick;
        s.reload *= p.reload;
        s.flash *= p.flash;
        if p.slot == Slot::Sight {
            s.zoom = p.zoom; // it takes the place of the maker's own
        }
        s.capacity = ((s.capacity as f64 * p.capacity).round() as u32).max(1);
        s.sees_heat |= p.sees_heat;
        s.ranges |= p.ranges;
        s.light_m = s.light_m.max(p.light_m);
    }
    // Lightening parts cannot take a gun below three fifths of its bare weight.
    s.weight_g = s.weight_g.max(gun.weight_g * 0.6);
    s.length_mm = s.length_mm.max(gun.length_mm * 0.6);
    // What is hung on it has to be lifted too.
    s.raise_s *= 0.7 + 0.3 * s.weight_g / gun.weight_g;
    Ok(s)
}

/// One bar on the workbench: what it was, what it becomes and whether that is good.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Bar {
    pub name: &'static str,
    pub before: f64,
    pub after: f64,
    pub better: Option<bool>,
}

impl Bar {
    pub fn new(name: &'static str, before: f64, after: f64, high_is_good: bool) -> Self {
        Self { name, before, after, better: ((before - after).abs() > 1e-9).then_some((after > before) == high_is_good) }
    }
}

/// The seven bars for changing from one fit to another.
pub fn compare(before: &Stats, after: &Stats) -> [Bar; 7] {
    [
        Bar::new("Damage", before.damage, after.damage, true),
        Bar::new("Kick", before.kick, after.kick, false),
        Bar::new("Aim speed", before.aim_s, after.aim_s, false),
        Bar::new("Accuracy", 1.0 / before.spread, 1.0 / after.spread, true),
        Bar::new("Noise", before.noise_m, after.noise_m, false),
        Bar::new("Weight", before.weight_g, after.weight_g, false),
        Bar::new("Through armour", before.pierce, after.pierce, true),
    ]
}

/// Degrees the muzzle climbs for one shot. Bullets shove harder where little weight holds you down.
pub fn kick_now(gun: &GunSpec, stats: &Stats, gravity: f64) -> f64 {
    let bullet = gun.ammo.energy() == crate::catalogue::Energy::Bullet || gun.kind == Kind::Launcher;
    let float = if bullet { 0.6 * (1.0 - gravity.clamp(0.0, 1.0)) * stats.low_g_kick } else { 0.0 };
    stats.kick * (1.0 + float)
}
