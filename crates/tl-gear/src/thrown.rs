//! Thrown things. They bounce, stick or drift, and the fuse starts at the first thing they touch.

use glam::DVec3;
use serde::{Deserialize, Serialize};

use crate::catalogue::Maker;

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum Effect {
    /// Full damage inside `inner` metres, none beyond `outer`.
    Frag { damage: f64, inner: f64, outer: f64 },
    Flash { radius: f64, seconds: f64 },
    Smoke { radius: f64, seconds: f64 },
    /// Knocks out suit power, sights and energy guns.
    Pulse { radius: f64, seconds: f64 },
    /// Fills an opening up to `opening_m2` over `grows` seconds. `strength` is damage it takes to break.
    Foam { opening_m2: f64, grows: f64, strength: f64 },
    Light { range: f64, seconds: f64 },
}

impl Effect {
    /// Blast damage at a distance.
    pub fn blast(&self, metres: f64) -> f64 {
        match *self {
            Effect::Frag { damage, inner, outer } => {
                let fall = ((metres - inner) / (outer - inner)).clamp(0.0, 1.0);
                damage * (1.0 - fall) * (1.0 - fall)
            }
            _ => 0.0,
        }
    }

    /// Whether foam holds air in: a doorway is about 1.8 square metres.
    pub fn seals(&self, opening_m2: f64, seconds_since: f64) -> bool {
        matches!(*self, Effect::Foam { opening_m2: most, grows, .. } if opening_m2 <= most && seconds_since >= grows)
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ThrownSpec {
    pub id: String,
    pub name: String,
    pub maker: Maker,
    pub weight_g: f64,
    pub fuse: f64,
    pub bounce: f64,
    pub sticks: bool,
    pub life: f64,
    pub price: i64,
    pub effect: Effect,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Flying {
    pub pos: DVec3,
    pub vel: DVec3,
    pub age: f64,
    /// Seconds left once it has touched something.
    pub fuse: Option<f64>,
    pub stuck: bool,
}

/// Something in the way, found by the caller's ray.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Contact {
    pub point: DVec3,
    pub normal: DVec3,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum ThrownEvent {
    Touched(Contact),
    Goes(Effect),
    /// It never touched anything and gave up.
    Fizzled,
}

impl Flying {
    /// Let go with the thrower's own motion added.
    pub fn throw(from: DVec3, thrower: DVec3, dir: DVec3, speed: f64) -> Self {
        Self { pos: from, vel: thrower + dir.normalize_or_zero() * speed, age: 0.0, fuse: None, stuck: false }
    }

    /// `gravity` points down. `drag` is per metre, 0 in vacuum. `ray` looks from one point to another.
    pub fn step(
        &mut self,
        spec: &ThrownSpec,
        gravity: DVec3,
        drag: f64,
        ray: &dyn Fn(DVec3, DVec3) -> Option<Contact>,
        dt: f64,
    ) -> Option<ThrownEvent> {
        self.age += dt;
        if let Some(left) = self.fuse.as_mut() {
            *left -= dt;
            if *left <= 0.0 {
                return Some(ThrownEvent::Goes(spec.effect));
            }
        } else if self.age >= spec.life {
            return Some(ThrownEvent::Fizzled);
        }
        if self.stuck {
            return None;
        }
        self.vel += gravity * dt;
        self.vel *= 1.0 / (1.0 + drag * self.vel.length() * dt);
        let to = self.pos + self.vel * dt;
        let Some(hit) = ray(self.pos, to) else {
            self.pos = to;
            return None;
        };
        // Stop a finger's width off the surface so the next ray starts outside it.
        self.pos = hit.point + hit.normal * 0.02;
        let into = self.vel.dot(hit.normal).min(0.0);
        self.vel = (self.vel - hit.normal * into) * 0.8 - hit.normal * into * spec.bounce;
        if spec.sticks || self.vel.length() < 0.15 {
            self.vel = DVec3::ZERO;
            self.stuck = spec.sticks;
        }
        if self.fuse.is_some() {
            return None;
        }
        self.fuse = Some(spec.fuse);
        Some(ThrownEvent::Touched(hit))
    }
}
