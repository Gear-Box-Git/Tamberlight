//! Repair at a port, and the tow home. Prices are worked out here; the server takes the money.

use crate::{Combat, Docked, Happened, Hull, To};
use glam::DVec3;
use serde::{Deserialize, Serialize};
use tl_core::{msg::Refusal, EntityId, TICK_DT};
use tl_systems::{dock::{self, Quote}, guns::{Catalogue, GunState}, spec::FitError, Order, Refit, Status, Systems, SystemsSpec};

const TOW: i64 = 400;
/// Credits for each hit point's worth of rounds, missiles and decoys put back.
const SHELL: f64 = 0.02;
const WARHEAD: f64 = 0.6;
const DECOY: f64 = 6.0;

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum Bill {
    Repair { ship: EntityId, price: i64 },
    Tow { ship: EntityId, price: i64 },
    /// Below 0 the dock pays. `at` is where the buyer stands.
    Refit { ship: EntityId, price: i64, what: Refit, at: DVec3 },
}

/// Damage and empty racks together.
fn quote(h: &Hull) -> Quote {
    let mut q = dock::quote(&h.sys, &h.spec);
    let mut price = 0.0;
    for (g, p) in h.sys.guns.iter().zip(&h.spec.hardpoints) {
        if let Some(s) = tl_systems::guns::stats(p) {
            price += f64::from(s.rounds.saturating_sub(g.rounds)) * s.damage * SHELL;
        }
    }
    let warhead = |name: &str| Catalogue::builtin().missile(name).map_or(0.0, |m| m.damage) * WARHEAD;
    for (n, r) in h.sys.racks.iter().zip(&h.spec.racks) {
        price += f64::from(r.count.saturating_sub(*n)) * warhead(&r.missile);
    }
    for (t, s) in h.sys.tubes.iter().zip(&h.spec.tubes) {
        price += f64::from(s.spares.saturating_sub(t.spares) + u16::from(!t.loaded)) * warhead(&s.torpedo);
    }
    price += h.sys.decoys.iter().map(|d| f64::from(h.spec.decoys.saturating_sub(*d))).sum::<f64>() * DECOY;
    let price = price.ceil() as i64;
    if price > 0 {
        q.seconds = q.seconds.max(5);
    }
    q.price += price;
    q
}

pub fn docked(h: &Hull) -> Docked {
    Docked { quote: quote(h), left: h.mending.map(|s| s as f32) }
}

pub fn bill(ship: EntityId, h: &Hull) -> Result<Bill, Refusal> {
    if !h.docked {
        return Err(Refusal::TooFar);
    }
    if h.mending.is_some() {
        return Err(Refusal::Busy);
    }
    match quote(h).price {
        0 => Err(Refusal::Gone),
        price => Ok(Bill::Repair { ship, price }),
    }
}

/// Only for a ship that is dead in space and out of the fight.
pub fn tow(ship: EntityId, h: &Hull) -> Result<Bill, Refusal> {
    if h.status() == Status::Working || h.docked {
        return Err(Refusal::NotAllowed);
    }
    if h.quiet < 10.0 {
        return Err(Refusal::Busy);
    }
    Ok(Bill::Tow { ship, price: TOW })
}

pub fn refit(ship: EntityId, h: &Hull, what: Refit, at: DVec3) -> Result<Bill, Refusal> {
    if !h.docked {
        return Err(Refusal::TooFar);
    }
    if h.mending.is_some() || h.prize {
        return Err(Refusal::Busy);
    }
    let price = h.sys.refit_price(&h.spec, what).map_err(|e| match e {
        FitError::TooBig { .. } => Refusal::NoSpace,
        FitError::Unknown(_) => Refusal::Invalid,
        FitError::Broken(_) => Refusal::Gone,
    })?;
    Ok(Bill::Refit { ship, price, what, at })
}

/// What a dock gives for the parts and guns that were bought for a saved ship.
pub fn resale(model: &str, saved: &[u8]) -> Option<i64> {
    Some(crate::crew::restore(saved, &SystemsSpec::named(model)?)?.resale())
}

impl Combat {
    /// What to save once a change of parts or guns is paid.
    pub fn record_refitted(&self, bill: Bill) -> Option<Vec<u8>> {
        let Bill::Refit { ship, what, at, .. } = bill else { return None };
        let h = self.ships.get(&ship)?;
        let (mut sys, mut spec) = (h.sys.clone(), h.spec.clone());
        sys.refit(&mut spec, what, at).ok()?;
        crate::crew::record(&sys)
    }

    /// What a repair would cost, for a ship that is docked.
    pub fn docked(&self, ship: EntityId) -> Option<Docked> {
        self.ships.get(&ship).filter(|h| h.docked).map(docked)
    }

    /// What somebody who is not aboard would pay.
    pub fn bill(&self, ship: EntityId) -> Result<Bill, Refusal> {
        bill(ship, self.ships.get(&ship).ok_or(Refusal::Gone)?)
    }

    /// The server has taken the money.
    pub fn paid(&mut self, bill: Bill) {
        if let Bill::Repair { ship, .. } = bill {
            if let Some(h) = self.ships.get_mut(&ship) {
                h.mending = Some(quote(h).seconds as f64);
                // The price was for what is in the bays now.
                let busy: Vec<_> = h.sys.people.iter().filter(|p| p.task().is_some_and(|t| h.is_docks(t.0))).map(|p| p.id).collect();
                for who in busy {
                    let _ = tl_systems::order(&mut h.sys, &h.spec, who, Order::Stop);
                }
            }
        }
        if let Bill::Refit { ship, what, at, .. } = bill {
            let Some(h) = self.ships.get_mut(&ship) else { return };
            if h.sys.refit(&mut h.spec, what, at).is_ok() && matches!(what, Refit::Gun { .. }) {
                // Everybody who can see her draws her shots by the guns she has.
                self.out.extend(self.introduce(ship).map(|t| (To::Seers(ship), t)));
            }
        }
    }
}

pub fn work(id: EntityId, h: &mut Hull, happened: &mut Vec<Happened>) {
    let Some(left) = h.mending else { return };
    // Leaving early keeps what was paid for: the crew packs up and finishes in a hurry.
    if left > 0.0 && h.docked {
        h.mending = Some(left - TICK_DT);
        return;
    }
    renew(h);
    happened.push(Happened::Mended { ship: id });
}

pub fn mended(was: &Systems, spec: &SystemsSpec) -> Systems {
    let fresh = Systems::new(spec, 0);
    let mut s = was.clone();
    if !dock::repair(&mut s, spec) {
        // Blown up: a new hull, with the people the insurer fished out, and every part they had once.
        dock::fill(&mut s, spec);
        let was = std::mem::replace(&mut s, fresh.clone());
        for (now, old) in s.parts.iter_mut().zip(&was.parts) {
            (now.part, now.paid) = (old.part, old.paid);
        }
        (s.people, s.loose, s.mounts, s.docked) = (was.people, was.loose, was.mounts, was.docked);
    }
    s.guns = spec.hardpoints.iter().map(GunState::new).collect();
    (s.racks, s.tubes, s.decoys) = (fresh.racks, fresh.tubes, fresh.decoys);
    s
}

/// Whole, stocked and full of rounds. The crew and their settings stay.
pub fn renew(h: &mut Hull) {
    h.sys = mended(&h.sys, &h.spec);
    h.mending = None;
    h.marks.clear();
    h.target = None;
    h.hurt_by.clear();
}
