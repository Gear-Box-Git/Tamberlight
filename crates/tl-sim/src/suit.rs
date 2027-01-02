//! A person's suit: its helmet, its air, and what happens without either.

use crate::{person::Around, scene::nearby};
use serde::{Deserialize, Serialize};
use tl_core::{
    msg::SuitNews,
    person::{Limb, Outside, PersonOwn},
    FrameId, Velocity, TICK_DT,
};
use tl_foot::FootState;
use tl_world::Environment;

/// Air people can breathe, and air that only stings, Pa.
const GOOD: f64 = 50_000.0;
const THIN: f64 = 20_000.0;
/// A room at its usual pressure, Pa.
const ROOM: f64 = 101_000.0;
/// How long a full suit lasts, and how long it takes to fill in good air, seconds.
const LASTS: f32 = 900.0;
const FILLS: f32 = 20.0;
/// Hard work uses this much more.
pub const PUFFING: f32 = 1.5;
/// The helmet comes off by itself after this long in good air, seconds.
const TRUST: f32 = 3.0;
/// From the last breath to blacking out, seconds.
const FAINT: f32 = 25.0;
const LOW: f32 = 0.25;

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Suit {
    pub helmet: bool,
    /// The wearer put it on by hand, so it stays on.
    pub kept_on: bool,
    /// Left in the tanks, 0..=1.
    pub air: f32,
    /// Seconds without breath, less those since.
    pub faint: f32,
    /// Seconds of good air so far.
    good: f32,
    outside: Pressure,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
enum Pressure {
    #[default]
    Good,
    Thin,
    None,
    Foul,
}

impl Default for Suit {
    fn default() -> Self {
        Self { helmet: false, kept_on: false, air: 1.0, faint: 0.0, good: TRUST, outside: Pressure::Good }
    }
}

impl Suit {
    /// One tick with this pressure round the wearer, Pa. `foul` is air that presses well enough but
    /// cannot be breathed, such as smoke. They breathe `uses` times as much as when calm, and a tear
    /// `leaks` this share of a full suit each second.
    pub fn step(&mut self, pressure: f64, foul: bool, uses: f32, leaks: f32) -> Option<SuitNews> {
        let dt = TICK_DT as f32;
        self.outside = match pressure {
            p if p >= GOOD && foul => Pressure::Foul,
            p if p >= GOOD => Pressure::Good,
            p if p >= THIN => Pressure::Thin,
            _ => Pressure::None,
        };
        if self.outside == Pressure::Good {
            self.air = (self.air + dt / FILLS).min(1.0);
            self.faint = (self.faint - 2.0 * dt).max(0.0);
            self.good += dt;
            if self.good > TRUST && !self.kept_on {
                self.helmet = false;
            }
            return None;
        }
        self.good = 0.0;
        self.helmet = true;
        let was = self.air;
        self.air = (was - dt * (uses / LASTS + leaks)).max(0.0);
        if self.air > 0.0 {
            self.faint = (self.faint - dt).max(0.0);
            return (was >= LOW && self.air < LOW).then_some(SuitNews::AirLow);
        }
        self.faint += dt;
        (was > 0.0).then_some(SuitNews::AirGone)
    }

    /// Asks for the helmet on or off. It stays on where the air is bad.
    pub fn wear(&mut self, on: bool) -> bool {
        let may = on || self.outside == Pressure::Good;
        if may {
            (self.helmet, self.kept_on) = (on, on);
        }
        may
    }

    pub fn blacked_out(&self) -> bool {
        self.faint >= FAINT
    }

    /// Someone has got them indoors: they come round with a little air.
    pub fn revive(&mut self) {
        (self.faint, self.air) = (0.0, self.air.max(LOW));
    }

    pub fn own(&self) -> PersonOwn {
        let mut own = PersonOwn { air: self.air, ..Default::default() };
        let left = 1.0 - (self.faint / FAINT).clamp(0.0, 1.0);
        own.limbs[Limb::Head as usize] = left;
        own.limbs[Limb::Chest as usize] = left;
        own.outside = match self.outside {
            Pressure::Good => Outside::Safe,
            Pressure::Thin => Outside::Thin,
            Pressure::None => Outside::None,
            Pressure::Foul => Outside::Bad,
        };
        own
    }
}

/// How hard the air presses on someone, Pa.
pub fn pressure_at(around: &Around, s: &FootState) -> f64 {
    let pose = s.pose();
    if let FrameId::Interior(id) = s.frame {
        return ROOM * around.cabin_air(id, s.pos + s.up());
    }
    let env = around.world.calm(&pose, around.tick);
    if env.pressure >= GOOD {
        return env.pressure;
    }
    if sheltered(around, s) { ROOM } else { env.pressure }
}

/// Whether a town's air or a building's rooms are round someone who is in no ship.
fn sheltered(around: &Around, s: &FootState) -> bool {
    let pose = s.pose();
    let pull = around.world.calm(&pose, around.tick).gravity.length();
    let head = tl_core::Pose { pos: s.centre(), ..pose };
    let holds = |b: &crate::Built| {
        let Some((here, _)) = around.world.change_frame(&head, &Velocity::default(), b.pose.frame, around.tick) else { return false };
        let at = b.pose.rot.inverse() * (here.pos - b.pose.pos);
        // Towns on the ground keep their own air. Stations have it only in their rooms.
        pull > 0.35 && at.length() < b.reach + 5.0 || b.place.keeps_air(at)
    };
    let towns = nearby(around.world, pose, 3_000.0, around.tick).map(|(_, b)| b);
    let built = around.doors.1.iter().map(|b| &*b.built);
    towns.chain(built).any(holds)
}

/// Whether someone stands out in a storm so thick that nobody can breathe in it, and a suit works hard to clean what it
/// takes in. Ships, rooms, towns and caves keep it out.
pub fn in_storm(around: &Around, s: &FootState) -> bool {
    const THICK: f64 = 0.5;
    let pose = s.pose();
    !matches!(s.frame, FrameId::Interior(_))
        && around.world.weather_at(&pose, around.tick).dust > THICK
        && around.world.sample(&pose, around.tick).wind.length() > 1.0
        && !sheltered(around, s)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn seconds(s: &mut Suit, n: f64, pressure: f64) -> Vec<SuitNews> {
        (0..(n / TICK_DT).round() as u32).filter_map(|_| s.step(pressure, false, 1.0, 0.0)).collect()
    }

    #[test]
    fn the_helmet_looks_after_itself_and_air_runs_out() {
        let mut s = Suit::default();
        assert!(!s.helmet && seconds(&mut s, 5.0, ROOM).is_empty() && !s.helmet);
        seconds(&mut s, 0.04, 0.0);
        assert!(s.helmet && !s.wear(false) && s.helmet, "it shuts at once in vacuum and will not open there");
        assert_eq!(s.own().outside, Outside::None);
        let told = seconds(&mut s, 899.0, 0.0);
        assert_eq!(told, [SuitNews::AirLow]);
        assert_eq!(seconds(&mut s, 3.0, 0.0), [SuitNews::AirGone]);
        assert!(!s.blacked_out() && s.own().limbs[0] < 1.0);
        seconds(&mut s, 25.0, 0.0);
        assert!(s.blacked_out());
        s.revive();
        assert!(!s.blacked_out() && s.air >= LOW);
        seconds(&mut s, 3.5, ROOM);
        assert!(!s.helmet);
        seconds(&mut s, 20.0, ROOM);
        assert_eq!((s.air, s.faint), (1.0, 0.0));
        assert!(s.wear(true));
        seconds(&mut s, 60.0, ROOM);
        assert!(s.helmet && s.wear(false) && !s.helmet, "on by hand stays on until taken off by hand");
    }

    #[test]
    fn smoke_shuts_the_helmet_and_uses_the_suits_air() {
        let mut s = Suit::default();
        for _ in 0..30 * 60 {
            s.step(ROOM, true, 1.0, 0.0);
        }
        assert!(s.helmet && !s.wear(false) && s.air < 0.95 && s.own().outside == Outside::Bad);
        seconds(&mut s, 30.0, ROOM);
        assert!(!s.helmet && s.air == 1.0);
    }
}
