//! Holding a gun: lowered, ready or aiming, how much it sways, and holding your breath.

use glam::DQuat;
use serde::{Deserialize, Serialize};

use crate::stats::Stats;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum Stance {
    /// Muzzle down. No crosshair, and the gun cannot fire.
    #[default]
    Lowered,
    Ready,
    Aiming,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Hold {
    pub stance: Stance,
    /// 0 lowered, 1 ready.
    pub raised: f64,
    /// 0 from the hip, 1 on the sights.
    pub aimed: f64,
    /// Breath spent, 0 fresh to 1 gasping.
    pub winded: f64,
    pub holding: bool,
    /// Held it for as long as they could: they gasp, and cannot hold it again until they have breathed and
    /// let go of the key.
    pub gasping: bool,
    /// How far its holder's turning outruns the gun: 0 not at all, 1 it points somewhere behind.
    pub swung: f64,
}

/// What the holder is doing and feeling.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Holder {
    /// 1 fresh to 0 worn out.
    pub stamina: f64,
    pub moving: bool,
    /// Gun resting on a crate, rail or its own legs.
    pub rested: bool,
    /// Degrees C at the hands.
    pub hands_c: f64,
    pub wants_breath: bool,
    /// Extra hand shake from injuries, 0 none.
    pub shake: f64,
}

/// Turning this share of a gun's own swing speed throws nothing off.
const EASY: f64 = 0.35;
/// Suit air used in litres a second: breathing, and while a breath is held then let go hard.
pub const AIR_CALM: f64 = 0.5;
pub const AIR_HELD: f64 = 1.6;

/// Seconds a breath can be held: five when fresh, one when worn out.
pub fn breath_seconds(stamina: f64) -> f64 {
    1.0 + 4.0 * stamina.clamp(0.0, 1.0)
}

impl Hold {
    /// Advance by `dt`. Returns litres of suit air breathed.
    pub fn step(&mut self, stats: &Stats, want: Stance, who: &Holder, dt: f64) -> f64 {
        self.stance = want;
        let towards = |x: f64, to: f64, step: f64| if x < to { (x + step).min(to) } else { (x - step).max(to) };
        // Sights come up only once the gun is up, and go down before it does.
        let aim_to = if want == Stance::Aiming && self.raised >= 1.0 { 1.0 } else { 0.0 };
        self.aimed = towards(self.aimed, aim_to, dt / stats.aim_s);
        let raise_to = if want == Stance::Lowered && self.aimed <= 0.0 { 0.0 } else { 1.0 };
        self.raised = towards(self.raised, raise_to, dt / stats.raise_s);

        self.gasping = if self.gasping { self.winded > 0.3 || who.wants_breath } else { self.winded >= 1.0 };
        let able = !self.gasping && self.winded < if self.holding { 1.0 } else { 0.5 };
        self.holding = who.wants_breath && want == Stance::Aiming && able;
        if self.holding {
            self.winded = (self.winded + dt / breath_seconds(who.stamina)).min(1.0);
            AIR_HELD * dt
        } else {
            self.winded = (self.winded - dt / 5.0).max(0.0);
            AIR_CALM * dt
        }
    }

    /// The holder turns this fast, in degrees a second. Long and heavy guns cannot keep up.
    pub fn turn(&mut self, stats: &Stats, speed: f64, dt: f64) {
        let to = ((speed / stats.swing() - EASY) / (1.0 - EASY)).clamp(0.0, 1.0);
        let over = if to > self.swung { 0.05 } else { 0.25 };
        self.swung += (to - self.swung) * (dt / over).min(1.0);
    }

    /// Degrees that a gun still on its way round adds to its cone.
    pub fn stray(&self, stats: &Stats) -> f64 {
        0.5 * self.swung * stats.hip * (1.0 - 0.4 * self.aimed)
    }

    pub fn can_fire(&self) -> bool {
        self.stance != Stance::Lowered && self.raised >= 1.0
    }

    /// How far the sights wander, in degrees either side.
    pub fn sway(&self, stats: &Stats, who: &Holder) -> f64 {
        let weight = 0.7 + 0.08 * stats.weight_g / 1000.0;
        let tired = 1.0 + 1.2 * (1.0 - who.stamina.clamp(0.0, 1.0)) + if self.gasping { 2.4 } else { 0.8 } * self.winded + who.shake.max(0.0);
        let cold = 1.0 + ((-who.hands_c - 5.0) / 40.0).clamp(0.0, 1.0) * stats.cold_sway;
        let moving = if who.moving { 2.2 } else { 1.0 };
        let rest = if who.rested && !who.moving { 0.5 * stats.rest } else { 1.0 };
        let breath = if self.holding { 0.15 } else { 1.0 };
        0.35 * stats.sway * weight * tired * cold * moving * rest * breath
    }

    /// The sight's drift at a moment, in degrees right and up. Smooth, and never quite repeating.
    pub fn sway_at(&self, stats: &Stats, who: &Holder, seconds: f64) -> (f64, f64) {
        drift(self.sway(stats, who), seconds)
    }
}

/// Degrees right and up of straight ahead.
pub fn turned(right: f64, up: f64) -> DQuat {
    DQuat::from_rotation_y(-right.to_radians()) * DQuat::from_rotation_x(up.to_radians())
}

/// Where sights that wander `sway` degrees are at a moment.
pub fn drift(sway: f64, seconds: f64) -> (f64, f64) {
    let wave = |a: f64, b: f64| 0.65 * (seconds * a).sin() + 0.35 * (seconds * b + 1.3).sin();
    (sway * wave(1.7, 3.1), sway * wave(2.3, 1.1))
}
