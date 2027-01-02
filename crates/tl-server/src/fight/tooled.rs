//! What the hand tool sees of bodies and suits, and does to them.

use super::*;
use tl_body::LIMBS;
use tl_core::tool::{LifeSeen, Reading};

impl Fight {
    /// Everybody with a body that a tool can point at: which entity, and where they stand.
    pub fn bodies(&self) -> impl Iterator<Item = (EntityId, &FootState)> {
        self.fighters.values().map(|f| (f.id, &f.foot))
    }

    pub fn is_torn(&self, on: EntityId) -> bool {
        self.fighters.values().any(|f| f.id == on && f.torn)
    }

    /// Makes a suit whole again. False if it was.
    pub fn seal(&mut self, on: EntityId) -> bool {
        self.fighters.values_mut().find(|f| f.id == on).is_some_and(|f| std::mem::take(&mut f.torn))
    }

    /// The worst part of a living body, and whether anything bleeds.
    fn worst(f: &Fighter) -> (Limb, f64, bool) {
        let worst = LIMBS.into_iter().max_by(|a, b| f.body.harm(*a).total_cmp(&f.body.harm(*b))).expect("there are six");
        (worst, f.body.harm(worst), f.body.bleed_rate() > 0.0)
    }

    /// Whether the med head can do anything for somebody hurt. `None` for the dead, the sound and who is not here.
    pub fn can_mend(&self, on: EntityId) -> Option<bool> {
        let f = self.fighters.values().find(|f| f.id == on && !f.body.is_dead())?;
        let (_, harm, bleeds) = Self::worst(f);
        (bleeds || harm >= 1.0).then_some(bleeds || harm > self.body.field_limit)
    }

    pub fn bleeds(&self, on: EntityId) -> bool {
        self.fighters.values().any(|f| f.id == on && f.body.bleed_rate() > 0.0)
    }

    /// Closes the wound that bleeds most.
    pub fn close_wound(&mut self, on: EntityId) {
        if let Some(f) = self.fighters.values_mut().find(|f| f.id == on) {
            if let Some(worst) = f.body.worst_wound() {
                f.body.dress(worst);
            }
        }
    }

    /// Mends the worst part, as far as can be done without a bed. Gives how much it mended.
    pub fn heal(&mut self, on: EntityId, health: f64) -> f64 {
        let limit = self.body.field_limit;
        let Some(f) = self.fighters.values_mut().find(|f| f.id == on && !f.body.is_dead()) else { return 0.0 };
        let (worst, ..) = Self::worst(f);
        f.body.mend(worst, health, limit)
    }

    pub fn reading(&self, on: EntityId, by: EntityId) -> Option<Reading> {
        let f = self.fighters.values().find(|f| f.id == on)?;
        let (limb, harm, bleeding) = Self::worst(f);
        let life = match f.body.life {
            Life::Up => LifeSeen::Up,
            Life::Down { .. } | Life::Out { .. } => LifeSeen::Down,
            Life::Dead => LifeSeen::Dead,
        };
        let worst = (harm >= 1.0).then_some((limb, (1.0 - harm / 100.0).clamp(0.0, 1.0) as f32));
        Some(Reading::Person { name: f.name.clone(), you: on == by, worst, bleeding, torn: f.torn, life })
    }

    /// For tests and the test world.
    pub fn tear(&mut self, who: AccountId) {
        if let Some(f) = self.fighters.get_mut(&who) {
            f.torn = true;
        }
    }
}
