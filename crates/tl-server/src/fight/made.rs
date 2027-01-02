//! Guns and armour that players made. Each is one thing in the books: at `locker` while it is put away,
//! at `worn` while someone carries or wears it. [`Fight::change`] moves it in the same save as the kit,
//! so it can be neither copied nor lost.
//!
//! Gun parts, blades and grenades are the same whoever made them, so they have no such marks. They leave
//! the books when they are first used, and are then like any from a shop.

use super::*;
use fighter::Stored;
use tl_craft::Blueprint;
use tl_gear::{armour::Piece, locker::change_into, made::Made};
use tl_jobs::locker;
use tl_core::fight::StoredCard;
use tl_ledger::{Entry, Holder, Place, SCRAP};

/// How a made thing was when it was put away. Kept with the thing, whoever has it.
pub const KIND_GEAR: &str = "gear";

pub(super) fn worn_by(who: AccountId) -> Holder {
    Holder::new(who, Place::Store("worn".into()))
}

/// Where the books keep what someone dropped or died with, until it is picked up.
pub(super) fn pile_of(who: AccountId) -> Holder {
    Holder::new(who, Place::Store("pile".into()))
}

pub(super) fn record(item: ItemId, what: &Stored) -> RecordChange {
    RecordChange::put(KIND_GEAR, format!("{:032x}", item.0), serde_json::to_vec(what).expect("plain data"))
}

/// What is made and on someone, by its item.
fn on(kit: &Kit) -> BTreeMap<ItemId, Stored> {
    let guns = kit.guns.iter().cloned().map(Stored::Gun);
    guns.chain(kit.worn.pieces.iter().cloned().map(Stored::Piece)).chain(kit.bag.iter().cloned()).filter_map(|s| Some((s.item()?, s))).collect()
}

/// What is made and on someone in the first kit, and not in the second.
pub(super) fn left(a: &Kit, b: &Kit) -> BTreeMap<ItemId, Stored> {
    let b = on(b);
    on(a).into_iter().filter(|(i, _)| !b.contains_key(i)).collect()
}

/// A change to someone that may or may not have been saved.
pub(super) struct Unsure {
    pub who: AccountId,
    pub tx: TxId,
    pub kit: Kit,
    pub off: BTreeMap<ItemId, Stored>,
    /// What lies on the ground changed with it.
    pub piles: Vec<Remains>,
}

impl Stored {
    pub fn made(&self) -> Option<&Made> {
        match self {
            Stored::Gun(g) => g.made.as_ref(),
            Stored::Piece(p) => p.made.as_ref(),
            Stored::Part(_) | Stored::Blade(_) => None,
        }
    }
    pub fn item(&self) -> Option<ItemId> {
        self.made().map(|m| ItemId(m.item))
    }
    /// 1 new to 0 worn out.
    pub fn condition(&self) -> f64 {
        match self {
            Stored::Gun(g) => g.condition,
            Stored::Piece(p) => p.sides.iter().sum::<f64>() / 4.0,
            Stored::Part(_) | Stored::Blade(_) => 1.0,
        }
    }
    /// What is fitted to it.
    pub fn parts(&self) -> &[String] {
        if let Stored::Gun(g) = self { &g.parts } else { &[] }
    }
}

impl Fight {
    /// How a made thing was when it was last put away, if anyone has used it.
    pub fn put_away(&self, item: ItemId) -> Option<&Stored> {
        self.used.get(&item)
    }

    /// Guns and armour that this player made or bought from their maker, and does not have on.
    pub(super) fn in_locker(&self, h: &Here, who: AccountId) -> Vec<Stored> {
        h.books.held(&locker(who)).into_iter().filter_map(|i| self.off_bench(h, i)).collect()
    }

    /// Gun parts, blades and grenades that this player made or bought from their maker, and has not used yet.
    pub(super) fn unused(&self, h: &Here, who: AccountId) -> Vec<(ItemId, StoredCard)> {
        let of = |item| {
            let w = h.making?.work_of(item)?;
            let (Blueprint::GunPart(id) | Blueprint::Blade(id) | Blueprint::Thrown(id)) = &w.design.makes else { return None };
            let made = Some(Made { item: item.0, quality: w.quality, by: w.by.into() });
            Some((item, StoredCard { made: fighter::made_card(&made), ..fighter::stored_card(&self.cat, &Stored::Part(id.clone())) }))
        };
        h.books.held(&locker(who)).into_iter().filter_map(of).collect()
    }

    pub(super) fn off_bench(&self, h: &Here, item: ItemId) -> Option<Stored> {
        let w = h.making?.work_of(item)?;
        let made = Some(Made { item: item.0, quality: w.quality, by: w.by.into() });
        let mut it = match (&w.design.makes, self.used.get(&item).cloned()) {
            (Blueprint::Gun(_), Some(used @ Stored::Gun(_))) | (Blueprint::Wear { .. }, Some(used @ Stored::Piece(_))) => used,
            (Blueprint::Gun(id), _) => Stored::Gun(gun::Gun::new(self.cat.gun(id)?, item.0 as u64)),
            (Blueprint::Wear { maker, weight, slot }, _) => Stored::Piece(Piece::new(*maker, *weight, *slot)),
            _ => return None,
        };
        match &mut it {
            Stored::Gun(g) => g.made = made,
            Stored::Piece(p) => p.made = made,
            Stored::Part(_) | Stored::Blade(_) => {}
        }
        Some(it)
    }

    pub(super) fn take_made(&mut self, h: &mut Here, who: AccountId, tx: TxId, item: ItemId) -> Result<(), Refusal> {
        self.at_a_shelf(h, who)?;
        if h.books.holder(item) != Some(&locker(who)) {
            return Err(Refusal::Gone);
        }
        let mut kit = self.fighters[&who].kit.clone();
        let used_up = Entry::item(locker(who), Holder::wallet(SCRAP), item).to_vec();
        match h.making.and_then(|m| m.work_of(item)).map(|w| &w.design.makes) {
            Some(Blueprint::GunPart(id)) => {
                shop::put_by(&mut kit, Stored::Part(id.clone()))?;
                return self.change(h, who, tx, kit, used_up, Vec::new());
            }
            Some(Blueprint::Blade(id)) => {
                shop::wear_blade(&mut kit, id)?;
                return self.change(h, who, tx, kit, used_up, Vec::new());
            }
            Some(Blueprint::Thrown(id)) => {
                shop::pocket(&mut kit, id, 1)?;
                return self.change(h, who, tx, kit, used_up, Vec::new());
            }
            _ => {}
        }
        match self.off_bench(h, item).ok_or(Refusal::Invalid)? {
            Stored::Gun(g) => {
                let spec = self.cat.gun(&g.spec).ok_or(Refusal::Invalid)?;
                if !kit.may_carry(&self.cat, spec) {
                    return Err(Refusal::NoSpace);
                }
                kit.guns.push(g);
            }
            Stored::Piece(p) => {
                let off = change_into(&mut kit.worn, &self.cat.armour, p).map_err(|_| Refusal::NotAllowed)?;
                shop::put_all_by(&mut kit, off)?;
            }
            Stored::Part(_) | Stored::Blade(_) => return Err(Refusal::Invalid),
        }
        self.change(h, who, tx, kit, Vec::new(), Vec::new())
    }

    /// Finds out what became of saves that failed without saying whether they were done, once the disk
    /// answers again.
    pub(super) fn settle_up(&mut self, h: &mut Here) {
        if self.unsure.is_empty() || h.books.settle().is_err() {
            return;
        }
        for u in std::mem::take(&mut self.unsure) {
            let Some(f) = self.fighters.get_mut(&u.who).filter(|_| h.books.did(u.tx)) else { continue };
            f.draw(&self.cat, None);
            *f.own_kit_mut() = u.kit;
            (f.untold, f.unsaved) = (true, true);
            self.used.extend(u.off);
            self.lay(u.piles);
        }
    }

    /// Makes someone's kit and the books agree on joining, should an old kit have been saved over a newer
    /// one. The books are right about where a thing is.
    pub(super) fn square(&mut self, h: &mut Here, who: AccountId) {
        if let Err(e) = h.books.settle() {
            return log("made gear", e);
        }
        let Some(f) = self.fighters.get_mut(&who) else { return };
        let has = on(f.own_kit());
        let held = h.books.held(&worn_by(who));
        let gone = |m: &Option<Made>| m.as_ref().is_some_and(|m| !held.contains(&ItemId(m.item)));
        if has.keys().any(|i| !held.contains(i)) {
            f.draw(&self.cat, None);
            f.own_kit_mut().guns.retain(|g| !gone(&g.made));
            f.own_kit_mut().worn.pieces.retain(|p| !gone(&p.made));
            f.unsaved = true;
        }
        let stray: Vec<_> = held.into_iter().filter(|i| !has.contains_key(i)).collect();
        if !stray.is_empty() {
            let entries = stray.into_iter().flat_map(|i| Entry::item(worn_by(who), locker(who), i)).collect();
            if let Err(e) = h.books.commit(Batch { tx: TxId(rand::random()), entries, records: Vec::new() }) {
                log("made gear", e);
            }
        }
    }
}
