//! Insurance of ships. A destroyed ship is never out of the books: she waits at the port with everything that was in
//! her until her owner settles, and only then is what they did not have back scrapped. So nothing can be returned
//! twice, or be found by somebody else. What it costs and how long it takes is for the server to say.

use crate::{jobs::Change, Ctx, ItemInfo, ItemKind, Job, JobError, Jobs};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::{calls::Cover, msg::Refusal, AccountId, ItemId};
use tl_ledger::{npc_account, Entry, Holder, Outcome, Place, Storage, MINT};

/// A ship that was destroyed. Times are unix seconds, so that the wait goes on with nobody there.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Loss {
    pub at: u64,
    pub ready: u64,
    /// What the repairs that she needed before would have cost, as far as it is charged.
    #[serde(default)]
    pub owed: i64,
    /// What it costs to have her whole. Fixed when it happens, so that nobody hides their money first.
    #[serde(default)]
    pub whole: i64,
    /// The server's record of her insides as they were.
    #[serde(default)]
    pub insides: String,
}

/// How a loss is settled.
pub struct Settled<'a> {
    pub price: i64,
    /// What she is from now on.
    pub model: &'a str,
    /// Whether the owner's crates come back too.
    pub cargo: bool,
    /// Whether the insurance was used up.
    pub claimed: bool,
}

impl<S: Storage> Jobs<S> {
    pub fn cover_of(&self, ship: ItemId) -> Cover {
        self.item(ship).map_or(Cover::Hull, |i| i.cover)
    }
    pub fn loss_of(&self, ship: ItemId) -> Option<&Loss> {
        self.item(ship)?.lost.as_ref()
    }

    /// Pays for a better level of insurance, both or neither.
    pub fn insure_ship(&mut self, ctx: Ctx, who: AccountId, ship: ItemId, cover: Cover, price: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let now = self.own_ship(who, ship)?;
        if now.lost.is_some() {
            return Err(Refusal::Busy.into());
        }
        if price <= 0 || cover <= now.cover {
            return Err(Refusal::Invalid.into());
        }
        let info = ItemInfo { cover, ..now.clone() };
        let mut c = Change::with(ctx.records);
        c.pay(who, MINT, price);
        c.items.insert(ship, Some(info));
        self.save_sale(ctx.tx, c)
    }

    /// She was destroyed. From now on she waits at `site`, and everything in her with her.
    pub fn lose_ship(&mut self, ctx: Ctx, ship: ItemId, loss: Loss, site: &str) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.ship(ship)?;
        let from = self.ledger.holder(ship).cloned().ok_or(Refusal::Gone)?;
        let info = self.item(ship).cloned().ok_or(Refusal::Gone)?;
        if info.lost.is_some() {
            return Err(Refusal::Busy.into());
        }
        let to = Holder::new(from.owner, self.at(Some(site))?);
        let mut c = Change::with(ctx.records);
        if from != to {
            c.entries.extend(Entry::item(from, to, ship));
        }
        c.items.insert(ship, Some(ItemInfo { lost: Some(loss), ..info }));
        self.save(ctx.tx, c)
    }

    /// Ends it, once: the money, what she is now and what is not coming back, in one save.
    pub fn settle_loss(&mut self, ctx: Ctx, who: AccountId, ship: ItemId, how: Settled<'_>) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let info = self.own_ship(who, ship)?.clone();
        if info.lost.is_none() {
            return Err(Refusal::Gone.into());
        }
        if how.price < 0 {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        c.pay(who, npc_account(&self.content.new_player.port), how.price);
        if !how.cargo {
            self.scrap_cargo(who, ship, ctx.now, &mut c);
        }
        let cover = if how.claimed { Cover::Hull } else { info.cover };
        c.items.insert(ship, Some(ItemInfo { kind: ItemKind::Ship { model: how.model.to_owned() }, cover, lost: None, ..info }));
        self.save_sale(ctx.tx, c)
    }

    /// The crates aboard that are the owner's to lose: their own, and those of work they are on. What somebody else
    /// has in her is not theirs to give up, and always comes back.
    pub fn cargo_at_stake(&self, who: AccountId, ship: ItemId) -> Vec<ItemId> {
        let theirs = |i: &ItemId| match self.crate_job(*i) {
            Ok(Some(job)) => job.has(who),
            Ok(None) => self.ledger.holder(*i).is_some_and(|h| h.owner == who),
            Err(_) => false,
        };
        let mut all: Vec<_> = self.ledger.items_at(&Place::Ship(ship)).filter(theirs).collect();
        all.sort_unstable();
        all
    }

    fn scrap_cargo(&self, who: AccountId, ship: ItemId, now: u64, c: &mut Change) {
        let mut jobs: BTreeMap<u64, Job> = BTreeMap::new();
        for item in self.cargo_at_stake(who, ship) {
            let Some(at) = self.ledger.holder(item).cloned() else { continue };
            if let Ok(Some(job)) = self.crate_job(item) {
                jobs.entry(job.id).or_insert_with(|| job.clone()).settled.insert(item, None);
            }
            self.scrap(at, item, c);
        }
        // Each job once, with all it lost, or the last crate would bring back those before it.
        for job in jobs.into_values() {
            self.go_on(job, true, now, c);
        }
    }

    fn own_ship(&self, who: AccountId, ship: ItemId) -> Result<&ItemInfo, JobError> {
        self.ship(ship)?;
        self.item(ship).filter(|_| self.ledger.holder(ship).is_some_and(|h| h.owner == who)).ok_or(Refusal::Gone.into())
    }
}
