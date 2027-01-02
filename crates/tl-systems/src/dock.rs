//! Repair at a dock: slow, paid for, and complete. Nothing done by hand in flight is as good.

use crate::{parts::PartKind, spec::SystemsSpec, state::*, Unit};
use serde::{Deserialize, Serialize};

/// Credits for putting a unit back into its bay.
const LABOUR: f64 = 50.0;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Quote {
    /// Credits. The ledger takes these; this crate never touches money.
    pub price: i64,
    pub seconds: i64,
}

/// What putting everything right would cost, including restocking fuses and patches but not
/// ammunition.
pub fn quote(s: &Systems, spec: &SystemsSpec) -> Quote {
    let mut price = 0.0;
    let mut seconds = 0.0;
    let hull = (spec.hull - s.hull) + (spec.structure - s.structure);
    price += hull * 0.8;
    seconds += hull * 0.05;
    for k in PartKind::ALL {
        let p = s.part(k);
        if p.out {
            // A unit that lies about aboard goes back in. Without one it is a new one.
            let lying = spare(s, spec, k).map(|u| u.state);
            let part = lying.map_or(spec.bay(k).fitted, |p| p.part);
            price += part.price() as f64 * lying.map_or(1.0, |p| (1.0 - p.health).max(if p.patched { 0.25 } else { 0.0 }) * 0.7) + LABOUR + (FUSES - p.good_fuses()) as f64 * 5.0;
            seconds += 20.0;
            continue;
        }
        // Clearing a scar means stripping the part down.
        let wear = (1.0 - p.health).max(if p.patched { 0.25 } else { 0.0 });
        price += wear * p.part.price() as f64 * 0.7 + (FUSES - p.good_fuses()) as f64 * 5.0;
        seconds += wear * 20.0;
    }
    for (hp, p) in s.plates.iter().zip(&spec.plates) {
        price += (p.hp - hp) * 0.5;
        seconds += (p.hp - hp) * 0.02;
    }
    price += s.rooms.iter().map(|r| r.breach * 10000.0).sum::<f64>();
    price += s.flap_jam.iter().flatten().count() as f64 * 150.0 + s.tiles_lost * spec.hull * 0.5;
    let full = Systems::new(spec, 0).stores;
    price += full.fuses.saturating_sub(s.stores.fuses) as f64 * 5.0;
    price += full.patches.saturating_sub(s.stores.patches) as f64 * 40.0;
    let price = price.ceil() as i64;
    Quote { price, seconds: if price > 0 { seconds.ceil() as i64 + 5 } else { 0 } }
}

/// Puts everything right. People, power settings, ammunition and trim stay as they are.
/// `false` for a ship that blew up: that is a matter for insurance.
pub fn repair(s: &mut Systems, spec: &SystemsSpec) -> bool {
    if s.status(spec) == Status::Destroyed {
        return false;
    }
    fill(s, spec);
    let new = Systems::new(spec, s.seed);
    *s = Systems {
        blocks: s.blocks,
        doors: std::mem::take(&mut s.doors),
        guns: std::mem::take(&mut s.guns),
        racks: std::mem::take(&mut s.racks),
        tubes: std::mem::take(&mut s.tubes),
        decoys: s.decoys,
        people: std::mem::take(&mut s.people),
        // Parts of the owner's choosing stay, as good as new.
        parts: s.parts.iter().map(|p| PartState { paid: p.paid, ..PartState::new(p.part) }).collect(),
        loose: std::mem::take(&mut s.loose),
        mounts: std::mem::take(&mut s.mounts),
        docked: s.docked,
        trim: s.trim,
        ..new
    };
    true
}

/// Puts something into every empty bay: the best that lies about aboard, or else a new one like the first.
pub fn fill(s: &mut Systems, spec: &SystemsSpec) {
    for k in PartKind::ALL {
        match spare(s, spec, k).map(|u| u.id).filter(|_| s.part(k).out) {
            Some(id) => s.push_in(k, id),
            None if s.part(k).out => *s.part_mut(k) = PartState::new(spec.bay(k).fitted),
            None => {}
        }
    }
}

/// The best unit aboard for an empty bay. The dock takes it out of somebody's hands too, or they would have
/// that one and a new one.
fn spare<'a>(s: &'a Systems, spec: &SystemsSpec, kind: PartKind) -> Option<&'a Unit> {
    let fits = s.loose.iter().filter(|u| u.kind == kind && u.state.part.size <= spec.bay(kind).size);
    fits.max_by(|a, b| a.state.health.total_cmp(&b.state.health))
}
