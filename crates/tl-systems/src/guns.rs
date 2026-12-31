use crate::{
    damage::Damage,
    missiles::Missile,
    parts::Consumer,
    rng,
    spec::{Hardpoint, Mount, Role, SystemsSpec},
    state::*,
};
use glam::{DQuat, DVec3};
use serde::{Deserialize, Serialize};
use std::sync::OnceLock;
use tl_core::{EntityId, Tick};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Shape {
    Cannon,
    Rotary,
    Scatter,
    Rail,
    Cutter,
}

/// One gun design. Figures are for its smallest size; [`GunModel::at`] scales them up.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct GunModel {
    pub name: String,
    pub maker: String,
    pub kind: Damage,
    pub shape: Shape,
    pub sizes: (u8, u8),
    /// For each round.
    pub damage: f64,
    /// Rounds a second.
    pub rate: f64,
    /// Rounds that leave together.
    pub pellets: u8,
    /// Cone half angle, radians.
    pub spread: f64,
    pub range: f64,
    /// m/s. 0 arrives at once.
    pub speed: f64,
    /// 0 needs no rounds, only power.
    pub rounds: u16,
    /// Seconds of steady fire until it is too hot.
    pub hot_after: f64,
    pub mass: f64,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GunStats {
    pub kind: Damage,
    pub shape: Shape,
    pub damage: f64,
    pub rate: f64,
    pub pellets: u8,
    pub spread: f64,
    pub range: f64,
    pub speed: f64,
    pub rounds: u16,
    pub hot_after: f64,
    pub mass: f64,
}

impl GunModel {
    pub fn at(&self, size: u8) -> GunStats {
        let up = size.saturating_sub(self.sizes.0) as i32;
        GunStats {
            kind: self.kind,
            shape: self.shape,
            damage: self.damage * 1.9f64.powi(up),
            rate: self.rate * 0.93f64.powi(up),
            pellets: self.pellets,
            spread: self.spread,
            range: self.range * 1.12f64.powi(up),
            speed: self.speed,
            rounds: (self.rounds as f64 * 0.9f64.powi(up)).round() as u16,
            hot_after: self.hot_after,
            mass: self.mass * 1.7f64.powi(up),
        }
    }
}

/// Every ship gun and missile there is.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Catalogue {
    pub guns: Vec<GunModel>,
    pub missiles: Vec<Missile>,
}

impl Catalogue {
    pub fn builtin() -> &'static Self {
        static CAT: OnceLock<Catalogue> = OnceLock::new();
        CAT.get_or_init(|| ron::from_str(include_str!("../../../data/systems/guns.ron")).expect("guns.ron"))
    }
    pub fn gun(&self, name: &str) -> Option<&GunModel> {
        self.guns.iter().find(|g| g.name == name)
    }
    pub fn missile(&self, name: &str) -> Option<&Missile> {
        self.missiles.iter().find(|m| m.name == name)
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct GunState {
    pub rounds: u16,
    /// 0 cold, 1 too hot to fire. Shown on the gun itself.
    pub heat: f64,
    /// Too hot, and waiting to cool to half.
    pub locked: bool,
    /// Seconds until the next burst.
    pub wait: f64,
    /// Where it points now, ship axes.
    pub aim: DVec3,
}

impl GunState {
    pub fn new(h: &Hardpoint) -> Self {
        let rounds = stats(h).map_or(0, |g| g.rounds);
        Self { rounds, heat: 0.0, locked: false, wait: 0.0, aim: h.facing.normalize_or(DVec3::NEG_Z) }
    }
}

pub fn stats(h: &Hardpoint) -> Option<GunStats> {
    let g = h.fitted.as_ref()?;
    Some(Catalogue::builtin().gun(&g.model)?.at(g.size))
}

/// One burst, sent once. Everybody works out the same rounds from the seed.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct FireEvent {
    pub ship: EntityId,
    pub hardpoint: u8,
    pub tick: Tick,
    /// Ship axes at that tick.
    pub aim: DVec3,
    pub rounds: u8,
    pub seed: u32,
}

impl FireEvent {
    /// Which way round `i` goes, ship axes. The same on every machine for the same event.
    pub fn direction(&self, i: u8, spread: f64) -> DVec3 {
        let mut seed = (self.seed as u64) << 8 | i as u64;
        let turn = rng::unit(&mut seed) * std::f64::consts::TAU;
        let off = rng::unit(&mut seed).sqrt() * spread;
        let side = self.aim.any_orthonormal_vector();
        DQuat::from_axis_angle(self.aim, turn) * (DQuat::from_axis_angle(side, off) * self.aim)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum NoFire {
    NoGun,
    /// Nobody is at the seat that works it.
    Unmanned,
    /// Belongs to somebody else's seat.
    NotYours,
    NoPower,
    Waiting,
    TooHot,
    Empty,
    OutOfArc,
}

/// Seconds of fire put into one message.
const BURST: f64 = 0.2;

/// Whether this person's station works that gun. The pilot has the forward guns, everybody else the turrets.
pub fn may_use(s: &Systems, spec: &SystemsSpec, who: EntityId, hardpoint: usize) -> Result<(), NoFire> {
    let h = spec.hardpoints.get(hardpoint).ok_or(NoFire::NoGun)?;
    let seat = s.person(who).and_then(|p| p.working_seat());
    let role = seat.map(|i| spec.seats[i].role);
    let ok = |yes: bool, no: NoFire| if yes { Ok(()) } else { Err(no) };
    match h.mount {
        Mount::Fixed | Mount::Swivel => ok(role == Some(Role::Pilot), NoFire::NotYours),
        Mount::Crewed(i) if !s.seat_manned(i) => Err(NoFire::Unmanned),
        Mount::Crewed(i) => ok(seat == Some(i), NoFire::NotYours),
        Mount::Remote if !s.people.iter().any(|p| p.turret() == Some(hardpoint)) => Err(NoFire::Unmanned),
        Mount::Remote => ok(s.person(who).and_then(|p| p.turret()) == Some(hardpoint), NoFire::NotYours),
        Mount::PointDefence => Err(NoFire::NotYours),
    }
}

/// Where somebody at a turret looks from, ship axes: the first of the guns they work. The pilot and
/// everybody else look from the middle of the ship.
pub fn eye(s: &Systems, spec: &SystemsSpec, who: EntityId) -> DVec3 {
    let turret = |i: &usize| spec.hardpoints[*i].mount.is_turret() && may_use(s, spec, who, *i).is_ok();
    (0..spec.hardpoints.len()).find(turret).map_or(DVec3::ZERO, |i| spec.hardpoints[i].at)
}

/// Point defence works by itself, but only on a crewed ship.
pub fn point_defence_awake(s: &Systems, spec: &SystemsSpec) -> bool {
    s.people.iter().any(|p| p.working_seat().is_some_and(|i| spec.seats[i].role != Role::Pilot))
}

/// Multiplies every gunner's aim wander aboard. A scanner feeds the sights with a better lead mark.
pub fn wander(s: &Systems, spec: &SystemsSpec) -> f64 {
    if s.manned(spec, Role::Scanner) && s.part(crate::PartKind::Scanner).health > 0.0 { 0.4 } else { 1.0 }
}

/// Swings a gun towards `want` (ship axes). Returns whether it points there.
pub fn swing(s: &mut Systems, spec: &SystemsSpec, hardpoint: usize, want: DVec3, dt: f64) -> bool {
    let h = &spec.hardpoints[hardpoint];
    let Some(want) = want.try_normalize().filter(|_| !s.dark) else { return false };
    let speed = if h.mount.is_turret() {
        // Turret motors run off the guns' power, and big ones are slow.
        (2.4 - 0.22 * h.size as f64).max(0.5) * s.effect(spec, Consumer::Guns).clamp(0.0, 1.2)
    } else {
        3.0
    };
    let mid = h.facing.normalize_or(DVec3::NEG_Z);
    let off = mid.angle_between(want);
    let goal = if off > h.arc { toward(mid, want, h.arc) } else { want };
    let g = &mut s.guns[hardpoint];
    g.aim = toward(g.aim, goal, speed * dt);
    g.aim.angle_between(want) < 0.03
}

/// `from` turned toward `to`, by `most` radians or less.
pub fn toward(from: DVec3, to: DVec3, most: f64) -> DVec3 {
    let angle = from.angle_between(to);
    if angle <= most || angle < 1.0e-9 {
        return to;
    }
    let axis = from.cross(to).try_normalize().unwrap_or_else(|| from.any_orthonormal_vector());
    (DQuat::from_axis_angle(axis, most) * from).normalize()
}

/// Pulls the trigger where the gun points now. Call every tick while it is held.
/// `who` is `None` only for point defence.
pub fn try_fire(
    s: &mut Systems,
    spec: &SystemsSpec,
    ship: EntityId,
    who: Option<EntityId>,
    hardpoint: usize,
    tick: Tick,
) -> Result<FireEvent, NoFire> {
    let h = spec.hardpoints.get(hardpoint).ok_or(NoFire::NoGun)?;
    let gun = stats(h).ok_or(NoFire::NoGun)?;
    match who {
        Some(who) => may_use(s, spec, who, hardpoint)?,
        None if h.mount != Mount::PointDefence => return Err(NoFire::NotYours),
        None if !point_defence_awake(s, spec) => return Err(NoFire::Unmanned),
        None => {}
    }
    let power = s.effect(spec, Consumer::Guns);
    if power <= 0.0 || s.dark {
        return Err(NoFire::NoPower);
    }
    // Shell guns only need enough to turn the feed. Beams and stunners fire as fast as they are fed.
    let speed = if gun.rounds > 0 { power.clamp(0.5, 1.0) } else { power.min(1.3) };
    let g = &mut s.guns[hardpoint];
    if g.locked {
        return Err(NoFire::TooHot);
    }
    if g.wait > 0.0 {
        return Err(NoFire::Waiting);
    }
    if gun.rounds > 0 && g.rounds == 0 {
        return Err(NoFire::Empty);
    }
    if h.facing.angle_between(g.aim) > h.arc + 1.0e-3 {
        return Err(NoFire::OutOfArc);
    }
    let mut shots = (gun.rate * BURST).round().max(1.0);
    let time = shots / gun.rate;
    if gun.rounds > 0 {
        shots = shots.min(g.rounds as f64);
        g.rounds -= shots as u16;
    }
    g.wait = time / speed;
    g.heat += time / gun.hot_after;
    if g.heat >= 1.0 {
        g.heat = 1.0;
        g.locked = true;
    }
    let aim = g.aim;
    let rounds = (shots * gun.pellets as f64).min(255.0) as u8;
    Ok(FireEvent { ship, hardpoint: hardpoint as u8, tick, aim, rounds, seed: rng::next(&mut s.seed) as u32 })
}

pub(crate) fn cool(s: &mut Systems, spec: &SystemsSpec, dt: f64) {
    let rate = 0.12 * s.effect(spec, Consumer::Cooling).clamp(0.3, 1.3);
    for g in &mut s.guns {
        g.wait = (g.wait - dt).max(0.0);
        g.heat = (g.heat - rate * dt).max(0.0);
        g.locked &= g.heat > 0.5;
    }
}
