use crate::{
    rng,
    spec::{Role, SystemsSpec},
    state::{Signature, Systems},
};
use glam::DVec3;
use serde::{Deserialize, Serialize};
use tl_core::EntityId;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Lock {
    Heat,
    Radar,
    Shape,
}

/// Each fools one kind of lock.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Decoy {
    Flare,
    Chaff,
    /// A bright flash that blinds the camera of a shape seeker.
    Blinder,
}

impl Lock {
    pub fn answer(self) -> Decoy {
        match self {
            Lock::Heat => Decoy::Flare,
            Lock::Radar => Decoy::Chaff,
            Lock::Shape => Decoy::Blinder,
        }
    }
    fn sees(self, sig: &Signature) -> f64 {
        match self {
            Lock::Heat => sig.heat,
            Lock::Radar => sig.radar,
            Lock::Shape => sig.shape,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Missile {
    pub name: String,
    pub maker: String,
    /// 1 to 9.
    pub size: u8,
    pub lock: Lock,
    /// Slow, heavy, and loaded into tubes by hand.
    pub torpedo: bool,
    pub damage: f64,
    /// Damage it takes to shoot it down.
    pub hp: f64,
    pub speed: f64,
    /// Hardest turn, m/s².
    pub turn: f64,
    /// Seconds of motor.
    pub burn: f64,
    /// Seconds to lock an ordinary ship in range.
    pub lock_time: f64,
    /// Metres at which it locks an ordinary ship.
    pub range: f64,
}

/// A missile in flight.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct InFlight {
    pub model: String,
    pub from: EntityId,
    /// `None` once it has been fooled.
    pub target: Option<EntityId>,
    pub pos: DVec3,
    pub vel: DVec3,
    /// How the ship that let it go was moving. Its motor's speed counts from there.
    pub base: DVec3,
    pub hp: f64,
    pub left: f64,
}

/// How much lock builds per second, 0 when the target is out of reach. At 1 it is locked.
pub fn lock_rate(m: &Missile, target: &Signature, distance: f64) -> f64 {
    let reach = m.range * m.lock.sees(target);
    if distance > reach {
        0.0
    } else {
        (1.0 - 0.5 * distance / reach) / m.lock_time
    }
}

/// Takes a missile off a rack.
pub fn launch_rack(s: &mut Systems, rack: usize) -> bool {
    match s.racks.get_mut(rack) {
        Some(n) if *n > 0 && !s.dark => {
            *n -= 1;
            true
        }
        _ => false,
    }
}

/// Fires a loaded tube. Somebody has to load the next one.
pub fn launch_tube(s: &mut Systems, tube: usize) -> bool {
    !s.dark && s.tubes.get_mut(tube).is_some_and(|t| std::mem::take(&mut t.loaded))
}

/// Throws out a decoy. `true` if it fooled the missile.
pub fn decoy(s: &mut Systems, spec: &SystemsSpec, d: Decoy, m: &Missile) -> bool {
    let left = &mut s.decoys[d as usize];
    if *left == 0 {
        return false;
    }
    *left -= 1;
    let p = decoy_chance(s, spec, d, m);
    rng::chance(&mut s.seed, p)
}

pub fn decoy_chance(s: &Systems, spec: &SystemsSpec, d: Decoy, m: &Missile) -> f64 {
    if m.lock.answer() != d {
        return 0.05;
    }
    let jam = if jamming(s, spec) { 0.25 } else { 0.0 };
    0.45 + jam
}

/// Somebody in the scanner seat with a working scanner.
pub fn jamming(s: &Systems, spec: &SystemsSpec) -> bool {
    s.manned(spec, Role::Scanner)
        && s.supply(spec) > 0.0
        && s.part(crate::PartKind::Scanner).health > 0.0
}

/// Moves a missile on. `target` is where its target is and how fast. Returns `true` when it arrives
/// within `reach` metres.
pub fn fly(f: &mut InFlight, m: &Missile, target: Option<(DVec3, DVec3)>, reach: f64, dt: f64) -> bool {
    f.left -= dt;
    let mut arrived = false;
    if let (Some((pos, vel)), true) = (target.filter(|_| f.target.is_some()), f.left > 0.0) {
        let time = f.pos.distance(pos) / m.speed;
        let want = f.base + (pos + (vel - f.base) * time - f.pos).normalize_or(f.vel - f.base) * m.speed;
        f.vel += (want - f.vel).clamp_length_max(m.turn * dt);
        // Closest approach within this tick, so fast ones cannot jump over the target.
        let (gap, drift) = (pos - f.pos, f.vel - vel);
        let t = (gap.dot(drift) / drift.length_squared().max(1.0e-9)).clamp(0.0, dt);
        arrived = (gap - drift * t).length() <= reach;
    }
    f.pos += f.vel * dt;
    arrived
}
