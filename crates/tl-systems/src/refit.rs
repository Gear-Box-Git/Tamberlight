//! Parts out of their bays and guns off their mounts: what is pulled, carried, bought and fitted.
//!
//! A unit is in one place at a time: in its bay, on the deck, or in somebody's hands. All three are in
//! [`Systems`], which is saved whole, so a crash can neither lose nor copy one.

use crate::{
    crew::No,
    guns::{Catalogue, GunState},
    parts::*,
    spec::{FitError, Gun, SystemsSpec},
    state::*,
};
use glam::DVec3;
use serde::{Deserialize, Serialize};
use tl_core::EntityId;

/// Most loose units aboard one ship.
pub const MOST_LOOSE: usize = 12;
/// How near its bay a heavy unit on the deck has to lie for the hoist to lift it in, metres.
const HOIST: f64 = 3.0;
/// How far somebody reaches for a unit on the deck, and to put one down, metres.
pub const GRAB: f64 = 1.8;
/// Of what was paid for a part or gun, the share a dock gives for it, in hundredths.
const BACK: i64 = 60;

/// A part outside its bay.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Unit {
    /// Its own number aboard this ship.
    pub id: u32,
    pub kind: PartKind,
    pub state: PartState,
    /// Its underside, ship axes. Goes along with whoever carries it.
    pub at: DVec3,
    pub held: Option<EntityId>,
}

/// What is on one gun mount.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Fitted {
    pub gun: Option<Gun>,
    /// Credits somebody paid for it. 0 came with the ship.
    pub paid: i64,
}

/// Something a dock sells or does for money.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum Refit {
    /// Put into its bay by the dock, or left on the deck at `at`. What was in the bay goes there.
    Part { kind: PartKind, part: Part, fit: bool },
    /// Takes a loose unit away.
    Sell { unit: u32 },
    /// By its place in the catalogue, and its size. `None` takes the gun off. The dock keeps the old one.
    Gun { mount: u8, gun: Option<(u8, u8)> },
}

impl Gun {
    /// Credits, new. What it does in a second, and from how far.
    pub fn price(&self) -> Option<i64> {
        let g = Catalogue::builtin().gun(&self.model).filter(|g| (g.sizes.0..=g.sizes.1).contains(&self.size))?.at(self.size);
        Some((20.0 * g.damage * g.rate * f64::from(g.pellets) * (g.range / 1000.0).sqrt()).round() as i64)
    }
}

impl SystemsSpec {
    /// Kilograms of guns on her mounts.
    pub fn guns_mass(&self) -> f64 {
        self.hardpoints.iter().filter_map(crate::guns::stats).map(|g| g.mass).sum()
    }
    /// On the deck in front of a bay's hatch.
    fn before(&self, kind: PartKind) -> DVec3 {
        let bay = self.bay(kind);
        let r = &self.rooms[bay.room];
        bay.hatch.map_or(bay.at, |h| h.at + h.faces.with_y(0.0) * (0.5 * h.wide + 0.35)).with_y(r.at.y - r.half.y)
    }
    /// Puts the guns this ship really has into her model's layout.
    pub fn wear(&mut self, mounts: &[Fitted]) {
        if mounts.len() == self.hardpoints.len() {
            for (h, m) in self.hardpoints.iter_mut().zip(mounts) {
                h.fitted.clone_from(&m.gun);
            }
        }
    }
}

impl Systems {
    pub fn unit(&self, id: u32) -> Option<&Unit> {
        self.loose.iter().find(|u| u.id == id)
    }
    /// The unit in somebody's hands.
    pub fn carried_by(&self, who: EntityId) -> Option<&Unit> {
        self.loose.iter().find(|u| u.held == Some(who))
    }
    /// Whatever they carry stays where they are.
    pub fn let_go(&mut self, who: EntityId) {
        self.loose.iter_mut().filter(|u| u.held == Some(who)).for_each(|u| u.held = None);
    }

    /// What a dock gives for a part, credits.
    fn worth(p: &PartState) -> i64 {
        (p.paid.max(0) as f64 * p.health.clamp(0.0, 1.0)) as i64 * BACK / 100
    }
    /// What a dock gives for all the parts and guns aboard that somebody paid for.
    pub fn resale(&self) -> i64 {
        let parts = self.parts.iter().filter(|p| !p.out).chain(self.loose.iter().map(|u| &u.state)).map(Self::worth).sum::<i64>();
        parts + self.mounts.iter().map(|m| m.paid.max(0) * BACK / 100).sum::<i64>()
    }

    fn lay(&mut self, kind: PartKind, state: PartState, at: DVec3, held: Option<EntityId>) {
        let id = self.loose.iter().map(|u| u.id).max().map_or(1, |n| n.wrapping_add(1));
        self.loose.push(Unit { id, kind, state: PartState { open: false, ..state }, at, held });
    }

    /// The unit that would go into an empty bay: what somebody has in their hands, or the best on the deck
    /// close by. `who` is `None` for anyone's.
    pub(crate) fn candidate(&self, spec: &SystemsSpec, kind: PartKind, who: Option<EntityId>) -> Result<u32, No> {
        let bay = spec.bay(kind);
        let near = |u: &&Unit| match u.held {
            Some(h) => who.is_none_or(|w| w == h),
            None => (u.at - bay.at).with_y(0.0).length() < HOIST && (u.at.y - bay.at.y).abs() < 2.5,
        };
        let all: Vec<_> = self.loose.iter().filter(|u| u.kind == kind).filter(near).collect();
        let fits = all.iter().filter(|u| u.state.part.size <= bay.size);
        // Away from a dock nobody lifts a heavy one, however good it is.
        let rank = |u: &Unit| (self.docked || u.state.part.swappable_in_flight(), u.held.is_some(), u.state.health);
        let best = fits.max_by(|a, b| rank(a).partial_cmp(&rank(b)).unwrap_or(std::cmp::Ordering::Equal));
        best.map(|u| u.id).ok_or(if all.is_empty() { No::NoSupplies } else { No::TooBig })
    }

    /// Lifts the unit out of its bay. One that is too heavy to carry is set down in front of it.
    pub(crate) fn pull(&mut self, spec: &SystemsSpec, kind: PartKind, who: EntityId) {
        let p = *self.part(kind);
        if p.out {
            return;
        }
        let empty = self.part_mut(kind);
        // The fuses are the shelf's, and stay. A bay with nothing in it counts as a dead part everywhere.
        *empty = PartState { health: 0.0, patched: false, spent: false, paid: 0, out: true, temp: AMBIENT, ..p };
        self.lay(kind, p, spec.before(kind), p.part.swappable_in_flight().then_some(who));
    }

    pub(crate) fn push_in(&mut self, kind: PartKind, id: u32) {
        let Some(i) = self.loose.iter().position(|u| u.id == id && u.kind == kind) else { return };
        let u = self.loose.remove(i);
        let bay = self.part_mut(kind);
        *bay = PartState { fuses: bay.fuses, open: bay.open, out: false, ..u.state };
    }

    /// Kilograms aboard beyond what the ship was built with. Below 0 with lighter parts or empty bays.
    pub fn extra_mass(&self, spec: &SystemsSpec) -> f64 {
        let bays: f64 = self.parts.iter().zip(&spec.bays).map(|(p, b)| if p.out { 0.0 } else { p.part.mass(b.part) } - b.fitted.mass(b.part)).sum();
        bays + self.loose.iter().map(|u| u.state.part.mass(u.kind)).sum::<f64>()
    }

    /// What a dock asks for this, or gives if it is below 0. `Err` if it cannot be done.
    pub fn refit_price(&self, spec: &SystemsSpec, what: Refit) -> Result<i64, FitError> {
        let broken = |s: &str| FitError::Broken(s.into());
        match what {
            Refit::Part { kind, part, fit } => {
                let limit = spec.bay(kind).size;
                if part.size > limit {
                    return Err(FitError::TooBig { slot: format!("{kind:?}"), size: part.size, limit });
                }
                // Changing places adds one to the deck only if there was one in the bay.
                if (!fit || !self.part(kind).out) && self.loose.len() >= MOST_LOOSE {
                    return Err(broken("no room for more loose parts"));
                }
                if fit && kind == PartKind::Reactor && self.runaway.is_some() {
                    return Err(broken("the reactor is running away"));
                }
                Ok(part.price())
            }
            Refit::Sell { unit } => {
                let u = self.unit(unit).filter(|u| u.held.is_none()).ok_or(broken("not there"))?;
                // Or anyone short of money would be rid of a reactor to have the rest mended for nothing.
                let vital = matches!(u.kind, PartKind::Reactor | PartKind::Engines | PartKind::Tanks);
                if vital && self.part(u.kind).out && self.loose.iter().filter(|o| o.kind == u.kind).count() == 1 {
                    return Err(broken("she could not fly without it"));
                }
                Ok(-Self::worth(&u.state))
            }
            Refit::Gun { mount, gun } => {
                let h = spec.hardpoints.get(usize::from(mount)).ok_or(broken("no such mount"))?;
                let old = self.mounts.get(usize::from(mount)).ok_or(broken("no such mount"))?;
                let new = gun.map(|g| named(g).ok_or(FitError::Unknown(String::new()))).transpose()?;
                if new == old.gun {
                    return Err(broken("it is there already"));
                }
                let limit = h.size.saturating_sub(h.mount.size_cost());
                let price = match &new {
                    Some(g) if g.size > limit => return Err(FitError::TooBig { slot: h.name.clone(), size: g.size, limit }),
                    Some(g) => g.price().ok_or(FitError::Unknown(g.model.clone()))?,
                    None => 0,
                };
                Ok(price - old.paid.max(0) * BACK / 100)
            }
        }
    }

    /// Does it. `spec` is this ship's own and learns of new guns. `at` is where loose units are put, but
    /// for the heavy ones: nobody could bring those to their bay from there.
    pub fn refit(&mut self, spec: &mut SystemsSpec, what: Refit, at: DVec3) -> Result<(), FitError> {
        self.refit_price(spec, what)?;
        match what {
            Refit::Part { kind, part, fit } => {
                let new = PartState { paid: part.price(), ..PartState::new(part) };
                let spot = |p: Part| if p.swappable_in_flight() { at } else { spec.before(kind) };
                if !fit {
                    self.lay(kind, new, spot(part), None);
                    return Ok(());
                }
                let old = *self.part(kind);
                if !old.out {
                    self.lay(kind, old, spot(old.part), None);
                }
                *self.part_mut(kind) = PartState { fuses: old.fuses, open: old.open, ..new };
            }
            Refit::Sell { unit } => self.loose.retain(|u| u.id != unit),
            Refit::Gun { mount, gun } => {
                let gun = gun.and_then(named);
                let paid = gun.as_ref().and_then(Gun::price).unwrap_or(0);
                let i = usize::from(mount);
                self.mounts[i] = Fitted { gun, paid };
                spec.wear(&self.mounts);
                self.guns[i] = GunState::new(&spec.hardpoints[i]);
            }
        }
        Ok(())
    }
}

fn named((i, size): (u8, u8)) -> Option<Gun> {
    Catalogue::builtin().guns.get(usize::from(i)).map(|g| Gun { model: g.name.clone(), size })
}
