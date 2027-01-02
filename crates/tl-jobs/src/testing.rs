//! Property made out of nothing, for test worlds only. The server refuses all of it elsewhere.

use crate::{jobs::Change, Ctx, Goal, ItemInfo, ItemKind, JobError, Jobs, Notice};
use tl_core::{msg::Refusal, AccountId, ItemId, TxId};
use tl_ledger::{derive_id, npc_account, Asset, Entry, Holder, Outcome, Place, Storage, MINT};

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

    /// Takes a job whether or not it is on offer. Its client is given the pay if it cannot afford it.
    pub fn start(&mut self, ctx: Ctx, who: AccountId, key: &str) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let d = self.content.jobs.get(key).ok_or(Refusal::Invalid)?;
        let id = self.offer_id(key, who, self.players.get(&who).ok_or(Refusal::Gone)?);
        let client = npc_account(&d.client);
        let short = d.pay - self.ledger.credits(client);
        if short > 0 && !d.paid_by_mint {
            let tx = TxId(derive_id("test_client", &[ctx.tx.0]));
            self.save(tx, Change { entries: Entry::credits(Holder::wallet(MINT), Holder::wallet(client), short).to_vec(), ..Change::default() })?;
        }
        self.take(ctx, who, id, key.to_owned(), 1, &[])
    }

    /// Counts the step in hand as done, except loading and handing over, which need the crates.
    pub fn skip(&mut self, ctx: Ctx, job: u64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let mut job = self.jobs.get(&job).cloned().ok_or(Refusal::Gone)?;
        let steps = self.steps(&job);
        let i = usize::from(job.stage);
        match steps.get(i).map(|s| &s.goal) {
            None | Some(Goal::Load | Goal::Deliver) => return Err(Refusal::NotAllowed.into()),
            Some(Goal::Do(_, _, n)) => {
                job.progress.insert(job.stage, job.needed(*n));
                job.restage(steps);
            }
            Some(_) => job.passed(i, steps),
        }
        let mut c = Change::with(ctx.records);
        self.go_on(job, true, ctx.now, &mut c);
        self.save(ctx.tx, c)
    }

    /// New crates in a ship's hold or on a rover, if there is room for all of them. `capacity` is how many it holds.
    pub fn stock(&mut self, ctx: Ctx, who: AccountId, good: &str, count: u8, ship: ItemId, capacity: usize) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.ship(ship).or_else(|_| self.rover(ship))?;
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

    /// A rover for nothing, out in the world at once.
    pub fn give_rover(&mut self, ctx: Ctx, who: AccountId, model: &str) -> Result<Outcome, JobError> {
        self.new_rover(ctx, who, model, 0, Place::Loose)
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

    /// Somebody's choice of a first job is open again. They keep the ship, as the same item.
    pub fn choose_again(&mut self, ctx: Ctx, who: AccountId) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let mut player = self.players.get(&who).cloned().ok_or(Refusal::Gone)?;
        (player.began, player.choosing) = (String::new(), true);
        player.done.retain(|def, _| self.content.begun_with(def).is_none());
        let mut c = Change::with(ctx.records);
        c.players.insert(who, Some(player));
        self.save(ctx.tx, c)
    }
}
