//! Repair at a port, and the tow home. Prices are worked out here; the server takes the money.

use crate::{crew, Combat, Docked, Happened, Hull};
use serde::{Deserialize, Serialize};
use tl_core::{msg::Refusal, EntityId, TICK_DT};
use tl_systems::{dock::{self, Quote}, guns::{Catalogue, GunState}, Status, Systems, SystemsSpec};

const TOW: i64 = 400;
/// Credits for each hit point's worth of rounds, missiles and decoys put back.
const SHELL: f64 = 0.02;
const WARHEAD: f64 = 0.6;
const DECOY: f64 = 6.0;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Bill {
    Repair { ship: EntityId, price: i64 },
    Tow { ship: EntityId, price: i64 },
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

impl Combat {
    /// What the damage on her would cost to put right, when she was last out of a fight for a while.
    pub fn owed(&self, id: EntityId) -> i64 {
        self.hull(id).map_or(0, |h| h.owed)
    }
    /// The ship that did most of the damage to this one.
    pub fn worst_enemy(&self, id: EntityId) -> Option<EntityId> {
        self.hull(id).and_then(|h| crate::raiders::culprits(h).first().copied())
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
        // Blown up: a new hull, with the people the insurer fished out.
        s = fresh.clone();
        s.people.clone_from(&was.people);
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
    h.owed = 0;
}

/// The insides of a ship that replaces a destroyed one, to be saved. She is whole. With `parts` she also has the
/// shells, missiles and decoys that the old one had left, and no more; without, her racks are empty.
///
/// `was` is the old one's record, with all that `Systems` holds. Parts that an owner can change belong here: with
/// `parts` take them over from `old`, and without it leave her those she is built with.
pub fn replaced(was: &[u8], model: &str, to: &str, parts: bool) -> Option<Vec<u8>> {
    let mut s = Systems::new(&SystemsSpec::named(to)?, 0);
    let old = crew::restore(was, &SystemsSpec::named(model)?).filter(|_| parts && model == to);
    match old {
        Some(old) => {
            s.guns.iter_mut().zip(&old.guns).for_each(|(g, o)| g.rounds = o.rounds);
            (s.racks, s.tubes, s.decoys, s.blocks) = (old.racks, old.tubes, old.decoys, old.blocks);
        }
        None => {
            s.guns.iter_mut().for_each(|g| g.rounds = 0);
            s.racks.fill(0);
            s.tubes.iter_mut().for_each(|t| (t.loaded, t.spares) = (false, 0));
            s.decoys = [0; 3];
        }
    }
    crew::record(&s)
}

/// Whether a saved ship has anything in her racks.
pub fn is_armed(was: &[u8], model: &str) -> bool {
    let s = SystemsSpec::named(model).and_then(|spec| crew::restore(was, &spec));
    s.is_some_and(|s| s.guns.iter().any(|g| g.rounds > 0) || s.racks.iter().chain(&s.decoys).any(|n| *n > 0) || s.tubes.iter().any(|t| t.loaded || t.spares > 0))
}
