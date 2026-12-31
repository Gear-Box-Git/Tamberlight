//! Property made out of nothing, for test worlds only. The server refuses all of it elsewhere.

use crate::{jobs::Change, Ctx, ItemInfo, ItemKind, JobError, Jobs, Notice};
use tl_core::{msg::Refusal, AccountId, ItemId};
use tl_ledger::{derive_id, Asset, Entry, Holder, Outcome, Place, Storage, MINT};

impl<S: Storage> Jobs<S> {
    /// New credits for a player.
    pub fn grant(&mut self, ctx: Ctx, who: AccountId, amount: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        if amount <= 0 || self.ledger.credits(who).checked_add(amount).is_none() {
            return Err(Refusal::Invalid.into());
        }
        let entries = Entry::credits(Holder::wallet(MINT), Holder::wallet(who), amount).to_vec();
        self.save(ctx.tx, Change { entries, records: ctx.records, paid: vec![(who, amount)], ..Change::default() })
    }

    /// New crates in a ship's hold, if there is room for all of them. `capacity` is how many it holds.
    pub fn stock(&mut self, ctx: Ctx, who: AccountId, good: &str, count: u8, ship: ItemId, capacity: usize) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.ship(ship)?;
        if count == 0 || !self.content.goods.contains_key(good) {
            return Err(Refusal::Invalid.into());
        }
        let hold = Holder::new(who, Place::Ship(ship));
        if self.ledger.items_at(&hold.place).count() + usize::from(count) > capacity {
            return Err(Refusal::NoSpace.into());
        }
        let mut c = Change::with(ctx.records);
        for n in 0..count {
            let item = ItemId(derive_id("test_crate", &[ctx.tx.0, n.into()]));
            c.entries.extend(Entry::item(Holder::wallet(MINT), hold.clone(), item));
            c.items.insert(item, Some(ItemInfo::new(ItemKind::Crate { good: good.to_owned(), job: None })));
            c.notices.push(Notice::CrateMoved { item });
        }
        self.save(ctx.tx, c)
    }

    /// Makes a ship another model. It stays the same item, so jobs and whoever owns it still know it.
    /// Refused while anything is aboard, because the bays differ.
    pub fn remodel(&mut self, ctx: Ctx, ship: ItemId, model: &str) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.ship(ship)?;
        let aboard = Place::Ship(ship);
        if self.ledger.holdings().any(|(h, a, n)| h.place == aboard && n != 0 && matches!(a, Asset::Item(_) | Asset::Bulk(_))) {
            return Err(Refusal::Busy.into());
        }
        let mut info = self.items[&ship].clone();
        info.kind = ItemKind::Ship { model: model.to_owned() };
        let mut c = Change::with(ctx.records);
        c.items.insert(ship, Some(info));
        self.save(ctx.tx, c)
    }
}
