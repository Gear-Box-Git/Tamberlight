//! Tending the flame: what the pilot flies while a Wick warms.
//!
//! Once the ship is lined up the computer holds it there, and the stick moves the flame instead. The
//! flame is pushed about by a draught, and how it blows depends on who made the drive ([`Temper`]).
//! Left alone, the computer keeps it lit and nothing is won or lost. Tended well, the crossing costs
//! less. With a damper on the ship (`crate::damper`) the computer cannot hold it, and the pilot must.
//! How it plays and looks is in `docs/WICK_DRIVE.md`.

use glam::DVec2;
use serde::{Deserialize, Serialize};
use std::f64::consts::TAU;

/// How wide the ring is that the flame must stay in. The glass round it is 1.
pub const THROAT: f64 = 0.4;
/// How fast a full stick moves the flame, a second.
const PACE: f64 = 1.1;
/// The further from the middle, the harder it leans outward.
const LEAN: f64 = 0.4;
/// Seconds the pilot's hands count as on the flame after the stick is let go.
const HANDS: f64 = 3.0;
/// A stick moved less than this is a stick at rest.
const REST: f64 = 0.1;
/// Seconds of good tending that earn everything there is to earn.
const TENDED: f64 = 20.0;
/// Grip won back each second in the ring with a damper on the ship, and with none.
const REGRIP: f64 = 0.05;
const REGRIP_FREE: f64 = 0.15;

/// How a maker's drive burns.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Temper {
    /// Dray & Sons. Wanders a little, and never surprises anyone.
    Steady,
    /// Reefwright. The ring itself swells and shrinks, like something asleep.
    Breathes,
    /// Ostrell. Still as stone, then a kick.
    Kicks,
    /// Halloran Volt. A quick figure of eight, and a flame quick enough to follow it.
    Races,
    /// Calloway & Finch. Round and round, as even as a dance.
    Turns,
    /// Harrow. Slow to answer and slow to stop, so lead it.
    Heavy,
    /// Patchwork Union. Two drives in one housing that take turns.
    TwoMinds,
}

impl Temper {
    pub const ALL: [Self; 7] = [Self::Steady, Self::Breathes, Self::Kicks, Self::Races, Self::Turns, Self::Heavy, Self::TwoMinds];

    /// Seconds the flame takes to answer the stick.
    fn lag(self) -> f64 {
        match self {
            Self::Steady | Self::Breathes | Self::Kicks => 0.16,
            Self::Races => 0.07,
            Self::Turns => 0.2,
            Self::Heavy => 0.45,
            Self::TwoMinds => 0.14,
        }
    }

    /// Where the draught blows `t` seconds after the flame was lit, and how hard. The same `seed`
    /// always blows the same, so a screen can show what is coming.
    pub fn draught(self, seed: u32, t: f64) -> DVec2 {
        let phase = |n: u32| roll(seed, n) * TAU;
        let wander = |size: f64| DVec2::new((0.71 * t + phase(1)).sin(), (0.53 * t + phase(2)).sin()) * size;
        let hand = if roll(seed, 3) < 0.5 { -1.0 } else { 1.0 };
        let turning = |size: f64, seconds: f64| DVec2::from_angle(hand * t * TAU / seconds + phase(4)) * size;
        match self {
            Self::Steady => wander(0.32),
            Self::Breathes => wander(0.28),
            Self::Kicks => {
                const EVERY: f64 = 3.0;
                const LASTS: f64 = 0.45;
                let n = (t / EVERY).floor();
                let into = t - n * EVERY - roll(seed, 10 + n as u32) * (EVERY - LASTS);
                let kick = DVec2::from_angle(roll(seed, 5000 + n as u32) * TAU);
                wander(0.04) + if (0.0..LASTS).contains(&into) { kick * 1.3 * (into / LASTS * TAU / 2.0).sin() } else { DVec2::ZERO }
            }
            Self::Races => {
                let a = hand * t * TAU / 3.4 + phase(4);
                DVec2::new(a.sin(), (2.0 * a).sin() * 0.8) * 0.5
            }
            Self::Turns => turning(0.4, 5.0),
            Self::Heavy => wander(0.2),
            Self::TwoMinds => {
                const EACH: f64 = 4.5;
                let n = (t / EACH).floor();
                let first = (n as i64) % 2 == 0;
                let now = if first { wander(0.15) + DVec2::from_angle(roll(seed, 9000 + n as u32) * TAU) * 0.3 } else { turning(0.42, 3.8) };
                // One dies down before the other takes over.
                now * (((t - n * EACH) / EACH * TAU / 2.0).sin() * 3.0).min(1.0)
            }
        }
    }

    /// How wide the ring is then.
    pub fn throat(self, seed: u32, t: f64, damp: Option<Pull>) -> f64 {
        let breath = if self == Self::Breathes { 1.0 + 0.32 * (t * TAU / 6.5 + roll(seed, 6) * TAU).sin() } else { 1.0 };
        THROAT * breath * (1.0 - 0.2 * damp.map_or(0.0, |d| d.force))
    }
}

/// A damper on the ship, as the flame feels it.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Pull {
    /// Toward the ship that damps: right and up in the pilot's view, of length 1.
    pub way: DVec2,
    /// 0..=1 for one damper, a little over for several.
    pub force: f64,
}

/// The flame of one warm-up.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Flame {
    pub seed: u32,
    /// Seconds since it was lit.
    pub age: f64,
    /// Right and up from the middle of the glass, whose edge is 1.
    pub at: DVec2,
    vel: DVec2,
    /// How well the drive still holds the crossing, 1 down to 0. Only a damper takes it away.
    pub grip: f64,
    /// Seconds the pilot has tended it, and those of them that it was in the ring.
    pub tended: f64,
    pub held: f64,
    /// Seconds before the computer takes over from a pilot who has let go.
    hands: f64,
}

/// How a warm-up that got to the end comes out.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Finish {
    /// All the way. `skill` is 0 for leaving it to the computer and 1 for tending it perfectly.
    Whole { skill: f64 },
    /// Pulled short, this far along the line, 0..1.
    Short { reached: f64 },
}

impl Flame {
    pub fn new(seed: u32) -> Self {
        Self { seed, age: 0.0, at: DVec2::ZERO, vel: DVec2::ZERO, grip: 1.0, tended: 0.0, held: 0.0, hands: 0.0 }
    }

    /// Whether the pilot has it, and not the computer.
    pub fn in_hand(&self, damp: Option<Pull>) -> bool {
        self.hands > 0.0 || damp.is_some()
    }

    pub fn in_ring(&self, temper: Temper, damp: Option<Pull>) -> bool {
        self.at.length() <= temper.throat(self.seed, self.age, damp)
    }

    /// All that pushes the flame now, or a moment from now: for the screen.
    pub fn push(&self, temper: Temper, damp: Option<Pull>, ahead: f64) -> DVec2 {
        let t = self.age + ahead;
        // A damper comes in waves, or one steady push on the stick would answer it.
        let damper = damp.map_or(DVec2::ZERO, |d| d.way * d.force * (0.3 + 0.14 * (t * TAU / 4.3).sin()));
        temper.draught(self.seed, t) * (1.0 + 0.25 * damp.map_or(0.0, |d| d.force)) + damper
    }

    /// One tick. `stick` is right and up, -1..=1 each. Returns false when it has gone out.
    pub fn step(&mut self, temper: Temper, stick: DVec2, damp: Option<Pull>, dt: f64) -> bool {
        let stick = if stick.is_finite() { stick.clamp_length_max(1.0) } else { DVec2::ZERO };
        self.hands = if stick.length() > REST { HANDS } else { (self.hands - dt).max(0.0) };
        let push = self.push(temper, damp, 0.0);
        self.age += dt;
        if !self.in_hand(damp) {
            // The computer keeps it near the middle, and no better than that.
            self.vel = DVec2::ZERO;
            self.at += (push * 0.5 - self.at * 1.5) * dt;
            self.grip = (self.grip + REGRIP_FREE * dt).min(1.0);
            return true;
        }
        self.vel += (stick * PACE - self.vel) * (1.0 - (-dt / temper.lag()).exp());
        self.at = (self.at + (self.vel + push + self.at * LEAN) * dt).clamp_length_max(1.0);
        self.tended += dt;
        let inside = self.in_ring(temper, damp);
        if inside {
            self.held += dt;
        }
        self.grip = match damp {
            None => self.grip + REGRIP_FREE * dt,
            Some(_) if inside => self.grip + REGRIP * dt,
            Some(d) => self.grip - (0.08 + 0.08 * d.force) * dt,
        }
        .min(1.0);
        self.grip > 0.0
    }

    /// 0 for no better than the computer, 1 for perfect.
    pub fn skill(&self) -> f64 {
        ((self.held / self.tended.max(TENDED) - 0.5) / 0.45).clamp(0.0, 1.0)
    }

    /// What becomes of the crossing now that the glass is burned.
    pub fn finish(&self, damp: Option<Pull>) -> Finish {
        if damp.is_some() && self.grip < 0.5 {
            return Finish::Short { reached: 0.3 + self.grip };
        }
        Finish::Whole { skill: self.skill() }
    }

    /// What a hand of this `skill`, 0..=1, does with the stick. For ships the computer flies, and tests.
    pub fn tend(&self, temper: Temper, damp: Option<Pull>, skill: f64) -> DVec2 {
        // A poor hand sees what is happening late, answers by halves and wanders.
        let wrong = 1.0 - skill.clamp(0.0, 1.0);
        let seen = self.push(temper, damp, if temper == Temper::Heavy { 0.4 } else { 0.1 } - 0.5 * wrong);
        let shake = DVec2::new((self.age * 2.3).sin(), (self.age * 1.7 + 1.0).sin()) * wrong * 0.7;
        ((-seen * (1.0 - 0.65 * wrong) - self.at * 2.5 * (1.0 - 0.6 * wrong)) / PACE + shake).clamp_length_max(1.0)
    }
}

/// 0..1, the same every time for the same two numbers.
fn roll(seed: u32, n: u32) -> f64 {
    let mut x = (u64::from(seed) << 32 | u64::from(n)).wrapping_add(0x9E37_79B9_7F4A_7C15);
    x = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    ((x ^ (x >> 31)) >> 11) as f64 / (1u64 << 53) as f64
}
