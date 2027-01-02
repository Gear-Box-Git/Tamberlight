//! Contracts between players: a flat rate, a share of the profit, or both. The pay is locked when
//! the contract is posted. A signed contract is an ordinary [`Job`] whose client is the poster, so
//! the server checks the work and neither side can cheat the other.

use crate::{jobs::Change, Closed, Ctx, CrewMember, Goal, ItemKind, Job, JobError, Jobs, Notice, Verb};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::{msg::Refusal, AccountId, ItemId, TxId};
use tl_ledger::{derive_id, Entry, Holder, Outcome, Place, Storage};

/// A contract, or its share, is always worth at least this much.
pub const LEAST_PAY: i64 = 50;
/// The most that can be promised: 90 percent.
pub const MOST_SHARE_BP: u16 = 9_000;
pub const MOST_HOURS: u32 = 30 * 24;
/// How long goods stay linked to a contract after the work is done.
pub const SHARE_DAYS: u64 = 14;

/// The terms both sides see.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Contract {
    /// Who or what it is about, for the server to match: an account, a ship, a place. The poster's words.
    pub about: String,
    /// How many, how many minutes or how many kilograms, for goals that say 0.
    pub count: u32,
    /// Hundredths of a percent of the profit from linked goods.
    pub share_bp: u16,
    /// Paid even if the goods sell for less, or never sell.
    pub least_share: i64,
    /// Agreed costs, such as fuel, that come off before the share is worked out.
    pub costs: i64,
}

/// What a player fills in.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct NewContract {
    /// Key into [`crate::Content::contracts`].
    pub kind: String,
    pub terms: Contract,
    pub from: String,
    pub to: String,
    /// The poster's own crates, waiting at `from`. Only for work that delivers crates.
    pub crates: Vec<ItemId>,
    pub flat: i64,
    /// Held from the worker. The poster gets an equal part of it for each crate destroyed, so it can be
    /// at most what the crates are worth, and nobody earns by making a contract fail.
    pub bond: i64,
    /// To find someone, and then again to do the work.
    pub hours: u32,
}

/// Waiting for someone to sign.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Posting {
    pub poster: AccountId,
    pub wanted: NewContract,
    pub placed: u64,
    pub ends: u64,
}

/// A signed contract with a share. It outlives the work until its goods are sold or time runs out.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ShareOwed {
    /// Who sells the goods and owes the share.
    pub owner: AccountId,
    pub leader: AccountId,
    pub crew: Vec<CrewMember>,
    pub terms: Contract,
    /// Agreed costs not yet covered by sales.
    pub costs_left: i64,
    pub paid: i64,
    pub ends: u64,
}

/// The id a posting or order gets from the request that made it.
pub fn deal_id(tx: TxId) -> u64 {
    (derive_id("deal", &[tx.0]) as u64) >> 1
}

impl<S: Storage> Jobs<S> {
    /// Contracts anyone can sign.
    pub fn postings(&self) -> impl Iterator<Item = (u64, &Posting)> + '_ {
        self.postings.iter().map(|(id, p)| (*id, p))
    }
    /// Whether money is still to pass between these two for work they signed: one pays for it, leads it or
    /// owes a share of it, and the other works on it or pays.
    pub fn owe_each_other(&self, a: AccountId, b: AccountId) -> bool {
        let tied = |payer: AccountId, leader: AccountId, crew: &[CrewMember]| {
            let head = |x| x == payer || x == leader;
            let any = |x| head(x) || crew.iter().any(|m| m.who == x);
            (head(a) && any(b)) || (head(b) && any(a))
        };
        self.jobs.values().any(|j| tied(j.payer, j.leader, &j.crew)) || self.shares.values().any(|s| tied(s.owner, s.leader, &s.crew))
    }
    pub fn share(&self, id: u64) -> Option<&ShareOwed> {
        self.shares.get(&id)
    }

    /// Offers a contract and locks the pay. Its id is [`deal_id`] of the request. For a bounty, the
    /// server must first check that the target is already wanted.
    pub fn post(&mut self, ctx: Ctx, poster: AccountId, wanted: NewContract) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let t = &wanted.terms;
        let def = self.content.contracts.get(&wanted.kind).ok_or(Refusal::Invalid)?;
        let delivers = def.steps.iter().any(|s| s.goal == Goal::Deliver);
        let places = self.content.sites.contains_key(&wanted.from) && self.content.sites.contains_key(&wanted.to) && !(delivers && wanted.from == wanted.to);
        let share = match t.share_bp {
            0 => t.least_share == 0 && t.costs == 0 && wanted.flat >= LEAST_PAY,
            bp => bp <= MOST_SHARE_BP && t.least_share >= LEAST_PAY && t.costs >= 0,
        };
        let sane = wanted.flat >= 0 && wanted.bond >= 0 && (1..=MOST_HOURS).contains(&wanted.hours) && (1..=100_000).contains(&t.count) && t.about.chars().count() <= 64;
        let distinct = wanted.crates.iter().enumerate().all(|(i, c)| !wanted.crates[..i].contains(c));
        // Time that does not fit before the end could never be served.
        let too_long = def.steps.iter().any(|s| matches!(s.goal, Goal::Do(Verb::Guard, _, 0))) && t.count > wanted.hours.saturating_mul(60);
        if !places || !share || !sane || !distinct || too_long || delivers == wanted.crates.is_empty() || wanted.crates.len() > 200 {
            return Err(Refusal::Invalid.into());
        }
        // A share is worked out later, when it can no longer be counted against a new account's limit.
        if t.share_bp > 0 && self.is_new(poster) {
            return Err(Refusal::NotAllowed.into());
        }
        self.check_crates(poster, &wanted)?;
        let locked = wanted.flat.checked_add(t.least_share).ok_or(Refusal::Invalid)?;
        if self.ledger.credits(poster) < locked {
            return Err(Refusal::NotEnoughMoney.into());
        }
        let id = deal_id(ctx.tx);
        let mut c = Change::with(ctx.records);
        self.allow(&mut c, poster, locked, locked, ctx.now)?;
        c.entries.extend(Entry::credits(Holder::wallet(poster), Holder::new(poster, Place::Escrow(id)), locked));
        c.paid.push((poster, -locked));
        let ends = ctx.now + u64::from(wanted.hours) * 3600;
        c.postings.insert(id, Some(Posting { poster, wanted, placed: ctx.now, ends }));
        self.save(ctx.tx, c)
    }

    fn check_crates(&self, poster: AccountId, wanted: &NewContract) -> Result<(), JobError> {
        for item in &wanted.crates {
            let at = self.own(poster, *item)?;
            if at.place != Place::Site(wanted.from.clone()) || self.crate_job(*item).is_err() {
                return Err(Refusal::Gone.into());
            }
            // Goods can owe a share to one contract at a time.
            if wanted.terms.share_bp > 0 && self.items.get(item).is_some_and(|i| i.share.is_some()) {
                return Err(Refusal::NotAllowed.into());
            }
        }
        if wanted.bond > wanted.crates.iter().map(|c| self.worth(*c)).sum() {
            return Err(Refusal::Invalid.into());
        }
        Ok(())
    }

    /// Takes back a contract nobody has signed.
    pub fn unpost(&mut self, ctx: Ctx, who: AccountId, id: u64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let p = self.postings.get(&id).ok_or(Refusal::Gone)?;
        if p.poster != who {
            return Err(Refusal::NotAllowed.into());
        }
        let mut c = Change::with(ctx.records);
        refund_posting(id, p, &mut c);
        self.ungive(&mut c, who, p.wanted.flat + p.wanted.terms.least_share, p.placed, ctx.now);
        self.save(ctx.tx, c)
    }

    /// Signs a posted contract, which becomes a job with the same id.
    pub fn sign(&mut self, ctx: Ctx, worker: AccountId, id: u64, weight: u16, party: &[CrewMember]) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let p = self.postings.get(&id).cloned().filter(|p| ctx.now < p.ends).ok_or(Refusal::Gone)?;
        let crew = self.crew(worker, weight, party)?;
        if crew.iter().any(|m| m.who == p.poster) {
            return Err(Refusal::NotAllowed.into());
        }
        let w = p.wanted;
        self.check_crates(p.poster, &w)?;
        if self.ledger.credits(worker) < w.bond {
            return Err(Refusal::NotEnoughMoney.into());
        }
        let mut c = Change::with(ctx.records);
        self.allow(&mut c, worker, w.bond, w.bond, ctx.now)?;
        self.hold_deposit(worker, id, w.bond, &mut c);
        for item in &w.crates {
            if let Some(mut info) = self.items.get(item).cloned() {
                if let ItemKind::Crate { job, .. } = &mut info.kind {
                    *job = Some(id);
                }
                c.items.insert(*item, Some(info));
            }
        }
        c.postings.insert(id, None);
        let damage_loses = self.content.contracts.get(&w.kind).map_or(0, |d| d.damage_loses);
        let expires = ctx.now + u64::from(w.hours) * 3600;
        if w.terms.share_bp > 0 {
            // From the start, so that goods sold before the work is done pay their share too.
            let owed = ShareOwed { owner: p.poster, leader: worker, crew: crew.clone(), terms: w.terms.clone(), costs_left: w.terms.costs, paid: 0, ends: expires + SHARE_DAYS * 86_400 };
            c.shares.insert(id, Some(owed));
        }
        let job = Job {
            id,
            def: w.kind,
            client: p.poster,
            payer: p.poster,
            leader: worker,
            crew,
            from: w.from,
            to: w.to,
            before: w.crates.iter().map(|i| self.items.get(i).map_or(1000, |i| i.condition)).collect(),
            crates: w.crates,
            settled: BTreeMap::new(),
            stage: 0,
            reached: 0,
            progress: BTreeMap::new(),
            to_come: 0,
            ship: None,
            lost: 0,
            missing: BTreeMap::new(),
            thanks: Vec::new(),
            score: None,
            contract: Some(w.terms),
            pay: w.flat,
            deposit: w.bond,
            late_loses: 0,
            damage_loses,
            accepted: ctx.now,
            due: None,
            expires: Some(expires),
            rev: 0,
        };
        self.go_on(job, true, ctx.now, &mut c);
        self.save(ctx.tx, c)
    }

    /// The work is over. The share stays owed for a while: in full if all was done, and otherwise for
    /// the crates that did arrive.
    pub(crate) fn close_contract(&self, job: &Job, terms: &Contract, how: Closed, now: u64, c: &mut Change) {
        c.notices.push(Notice::JobClosed { to: job.client, job: job.id, stage: job.stage, how });
        let Some(mut s) = c.shares.get(&job.id).cloned().unwrap_or_else(|| self.shares.get(&job.id).cloned()) else { return };
        let arrived = job.settled.values().flatten().count() as i128;
        s.ends = now + SHARE_DAYS * 86_400;
        if how != Closed::Paid {
            s.terms.least_share = (i128::from(terms.least_share) * arrived / job.crates.len().max(1) as i128) as i64;
            refund(job.id, job.client, terms.least_share - s.terms.least_share, c);
        }
        if how == Closed::Paid || arrived > 0 {
            c.shares.insert(job.id, Some(s));
        } else {
            self.end_share(job.id, c);
        }
    }

    /// Forgets a share and unlinks its goods.
    fn end_share(&self, id: u64, c: &mut Change) {
        c.shares.insert(id, None);
        for (item, info) in self.items.iter().filter(|(_, i)| i.share == Some(id)) {
            c.items.entry(*item).or_insert_with(|| Some(info.clone())).iter_mut().for_each(|i| i.share = None);
        }
    }

    /// Links goods to a contract, so that selling them pays the share: ore from the vein a scout
    /// found, for example. The server calls this when it sees where a crate came from.
    pub fn link(&mut self, ctx: Ctx, id: u64, item: ItemId) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let owner = self.shares.get(&id).ok_or(Refusal::Gone)?.owner;
        let mut info = self.items.get(&item).cloned().ok_or(Refusal::Gone)?;
        if self.ledger.holder(item).map(|h| h.owner) != Some(owner) || info.share.is_some() {
            return Err(Refusal::NotAllowed.into());
        }
        if info.listed || self.crate_job(item).is_ok_and(|j| j.and_then(|j| j.contract.as_ref()).is_some_and(|t| t.share_bp > 0)) {
            return Err(Refusal::Busy.into());
        }
        info.share = Some(id);
        let mut c = Change::with(ctx.records);
        c.items.insert(item, Some(info));
        self.save(ctx.tx, c)
    }

    /// Sells goods loose, by weight, which carry no link of their own, and pays the share in the same
    /// transaction, so the owner cannot spend the money first. `sale` moves the goods and the money.
    /// `value` is what they sold for, or what they were worth if that is more.
    pub fn sell_loose(&mut self, ctx: Ctx, id: u64, sale: Vec<Entry>, value: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        if value < 0 {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        c.entries = sale;
        self.pay_share(id, value, &mut c);
        self.save_sale(ctx.tx, c)
    }

    /// Splits the crew's part of `value` out of the owner's wallet.
    pub(crate) fn pay_share(&self, id: u64, value: i64, c: &mut Change) {
        let now = c.shares.get(&id).cloned().unwrap_or_else(|| self.shares.get(&id).cloned());
        let Some(mut s) = now else { return };
        let costs = s.costs_left.min(value);
        s.costs_left -= costs;
        let share = (i128::from(value - costs) * i128::from(s.terms.share_bp) / 10_000) as i64;
        s.paid += share;
        for (who, part) in split(&s, share) {
            c.pay(s.owner, who, part);
        }
        c.shares.insert(id, Some(s));
    }

    /// Ends contracts, shares and orders whose time is up.
    pub(crate) fn update_deals(&mut self, now: u64) -> Result<(), JobError> {
        let over: Vec<u64> = self.postings.iter().filter(|(_, p)| now >= p.ends).map(|(id, _)| *id).collect();
        for id in over {
            let mut c = Change::default();
            refund_posting(id, &self.postings[&id], &mut c);
            self.save(TxId(derive_id("posting.end", &[id.into()])), c)?;
        }
        let over: Vec<u64> = self.shares.iter().filter(|(_, s)| now >= s.ends).map(|(id, _)| *id).collect();
        for id in over {
            let s = &self.shares[&id];
            let mut c = Change::default();
            let short = (s.terms.least_share - s.paid).max(0);
            for (who, part) in split(s, short).into_iter().filter(|p| p.1 > 0) {
                c.entries.extend(Entry::credits(Holder::new(s.owner, Place::Escrow(id)), Holder::wallet(who), part));
                c.paid.push((who, part));
            }
            refund(id, s.owner, s.terms.least_share - short, &mut c);
            self.end_share(id, &mut c);
            self.save(TxId(derive_id("share.end", &[id.into()])), c)?;
        }
        self.update_orders(now)
    }
}

fn split(s: &ShareOwed, total: i64) -> Vec<(AccountId, i64)> {
    crate::job::split(&s.crew, s.leader, total)
}

/// Gives locked money back to the player who locked it.
pub(crate) fn refund(id: u64, who: AccountId, amount: i64, c: &mut Change) {
    if amount > 0 {
        c.entries.extend(Entry::credits(Holder::new(who, Place::Escrow(id)), Holder::wallet(who), amount));
        c.paid.push((who, amount));
    }
}

fn refund_posting(id: u64, p: &Posting, c: &mut Change) {
    refund(id, p.poster, p.wanted.flat + p.wanted.terms.least_share, c);
    c.postings.insert(id, None);
}
