//! Crates in the holds of ships that players have taken. Such a ship is not in the books herself, so the
//! server says which there are. What was in her hold belongs to nobody until somebody picks it up.

use crate::{bought_id, jobs::Change, Ctx, ItemInfo, ItemKind, JobError, Jobs, Notice};
use tl_core::{msg::Refusal, AccountId, ItemId};
use tl_ledger::{npc_account, Entry, Holder, Outcome, Place, Storage, MINT};

/// Whoever had the crates in a taken ship.
pub fn finders_keepers() -> AccountId {
    npc_account("prize_hold")
}

impl<S: Storage> Jobs<S> {
    /// Crates may be put down in this ship from now on, or no longer.
    pub fn know_prize(&mut self, ship: ItemId, yes: bool) {
        if yes {
            self.prizes.insert(ship);
        } else {
            self.prizes.remove(&ship);
        }
    }

    /// Fills the hold of a ship that was just taken: a new crate of each of these goods. Give the server's
    /// record of the ship with `ctx`.
    pub fn stock_prize(&mut self, ctx: Ctx, ship: ItemId, goods: &[String]) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        if !self.prizes.contains(&ship) || goods.iter().any(|g| !self.content.goods.contains_key(g)) {
            return Err(Refusal::Invalid.into());
        }
        let tx = ctx.tx;
        let mut c = Change::with(ctx.records);
        for (n, good) in goods.iter().enumerate() {
            let item = bought_id(tx, n as u32);
            c.entries.extend(Entry::item(Holder::wallet(MINT), Holder::new(finders_keepers(), Place::Ship(ship)), item));
            c.items.insert(item, Some(ItemInfo::new(ItemKind::Crate { good: good.clone(), job: None })));
            c.notices.push(Notice::CrateMoved { item });
        }
        self.save(tx, c)
    }

    /// Brings a crate that somebody left in a taken ship to a site, still theirs.
    pub fn bring_ashore(&mut self, ctx: Ctx, item: ItemId, site: &str) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let at = self.ledger.holder(item).cloned().ok_or(Refusal::Gone)?;
        if !matches!(&at.place, Place::Ship(s) if self.prizes.contains(s)) {
            return Err(Refusal::Invalid.into());
        }
        let to = Holder::new(at.owner, self.at(Some(site))?);
        let mut c = Change::with(ctx.records);
        c.entries.extend(Entry::item(at, to, item));
        c.notices.push(Notice::CrateMoved { item });
        self.save(ctx.tx, c)
    }
}
