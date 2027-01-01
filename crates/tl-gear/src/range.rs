//! A firing range for trying a gun before buying it. It fires the same `Gun`, held by the same
//! `Hold`, as a fight does, so a gun shoots here exactly as it will out there. Rounds are free.

use crate::{
    catalogue::{Catalogue, FireMode, GunSpec},
    gun::{pellets, Around, Gun, GunEvent, GunInput, Magazine, Pouch, Round},
    hold::{Hold, Holder, Stance},
    stats::{fit, FitError, Stats},
};

/// Someone standing still, rested and well.
const HOLDER: Holder = Holder { stamina: 1.0, moving: false, rested: false, hands_c: 15.0, wants_breath: false, shake: 0.0 };

pub struct Range {
    spec: GunSpec,
    pub gun: Gun,
    pub stats: Stats,
    pub hold: Hold,
    /// Degrees right and up that the sights are off by now.
    pub sway: (f64, f64),
    seconds: f64,
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Fired {
    pub events: Vec<GunEvent>,
    /// Each bullet or pellet, in degrees right and up of where the player pointed.
    pub shots: Vec<(f64, f64)>,
}

impl Range {
    pub fn new(cat: &Catalogue, id: &str, parts: &[String], seed: u64) -> Result<Self, FitError> {
        let spec = cat.gun(id).ok_or(FitError::UnknownPart)?.clone();
        let stats = fit(cat, &spec, parts, seed)?;
        let mut gun = Gun::new(&spec, seed);
        gun.parts = parts.to_vec();
        gun.mag = Some(full(&spec));
        Ok(Self { spec, gun, stats, hold: Hold::default(), sway: (0.0, 0.0), seconds: 0.0 })
    }

    /// The same gun, made by a player from material of this quality.
    pub fn made(mut self, quality: i64) -> Self {
        self.stats = crate::made::gun(self.stats, quality);
        self
    }

    pub fn mode(&self) -> FireMode {
        self.spec.modes[self.gun.mode.min(self.spec.modes.len() - 1)]
    }

    pub fn step(&mut self, input: &GunInput, aim: bool, breath: bool, dt: f64) -> Fired {
        self.seconds += dt;
        let holder = Holder { wants_breath: breath, ..HOLDER };
        self.hold.step(&self.stats, if aim { Stance::Aiming } else { Stance::Ready }, &holder, dt);
        self.sway = self.hold.sway_at(&self.stats, &holder, self.seconds);
        let input = GunInput { trigger: input.trigger && self.hold.can_fire(), ..*input };
        // The counter hands over another magazine whenever one is wanted.
        let mut pouch = Pouch { belt: vec![full(&self.spec)], ..Pouch::default() };
        pouch.loose.insert((self.spec.ammo, Round::Standard), self.spec.capacity);
        let events = self.gun.step(&self.spec, &self.stats, &input, &mut pouch, &Around { gravity: 1.0, dust: 0.0 }, dt);
        let cone = self.gun.cone(&self.stats, self.hold.aimed);
        let shots = events.iter().filter_map(|e| if let GunEvent::Shot { seed, .. } = e { Some(*seed) } else { None });
        let shots = shots.flat_map(|seed| pellets(seed, self.spec.pellets, cone)).map(|(x, y)| (x + self.sway.0, y + self.sway.1)).collect();
        Fired { events, shots }
    }
}

fn full(spec: &GunSpec) -> Magazine {
    Magazine { maker: spec.maker, ammo: spec.ammo, round: Round::Standard, count: spec.capacity, capacity: spec.capacity }
}

/// How wide a group of holes is: the distance between the furthest two.
pub fn group(holes: &[(f64, f64)]) -> f64 {
    let mut most: f64 = 0.0;
    for (i, a) in holes.iter().enumerate() {
        for b in &holes[i + 1..] {
            most = most.max((a.0 - b.0).hypot(a.1 - b.1));
        }
    }
    most
}
