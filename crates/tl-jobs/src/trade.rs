//! Trade between players: sending money, swapping face to face, stalls and standing orders. Every
//! sale is one transaction, so a lost connection leaves both sides whole.

use crate::{contracts::{deal_id, refund}, jobs::Change, Ctx, ItemInfo, ItemKind, JobError, Jobs, Notice};
use serde::{Deserialize, Serialize};
use tl_core::{msg::Refusal, AccountId, ItemId, TxId};
use tl_ledger::{derive_id, Asset, Entry, Holder, LedgerError::NotHeld, Outcome, Place, Storage, MINT, SCRAP};

/// New accounts can give away this much a day, counting goods at their usual value. It slows down
/// cheats and money sellers.
pub const NEW_ACCOUNT_DAILY: i64 = 1_000;
/// An account that has finished no job yet can hand nothing to others, not even at a fair price, or the
/// money everyone starts with could be fetched again and again with new names.
///
/// An account stops being new after this many finished jobs.
pub const SETTLED_AFTER_JOBS: u32 = 10;
pub const MOST_SWAPPED: usize = 24;
pub const MOST_ORDERED: u32 = 200;
/// A standing order takes crates at least this sound, of 1000.
pub const SOUND: u16 = 900;

/// Where guns, armour and parts wait that someone made or bought from their maker, and does not wear.
pub const LOCKER: &str = "locker";

/// The id of the crate that a [`Jobs::pack`] request made.
pub fn crate_id(tx: TxId) -> ItemId {
    ItemId(derive_id("pack", &[tx.0]))
}

/// The id of crate `n`, from 0, that a [`Jobs::buy_from_market`] request made.
pub fn bought_id(tx: TxId, n: u32) -> ItemId {
    ItemId(derive_id("bought", &[tx.0, n.into()]))
}

/// For sale at a stall. The item waits behind the counter.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Listing {
    pub seller: AccountId,
    pub item: ItemId,
    pub site: String,
    pub price: i64,
    pub placed: u64,
}

/// "I will buy this many crates of this, at this price, here." The money is locked.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Order {
    pub buyer: AccountId,
    pub good: String,
    pub site: String,
    pub price: i64,
    pub left: u32,
    pub placed: u64,
    pub ends: u64,
}

/// What a player asks for in a standing order.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct NewOrder {
    pub good: String,
    pub site: String,
    /// For each crate.
    pub price: i64,
    pub crates: u32,
    pub hours: u32,
}

/// What one person puts on the table.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Side {
    pub who: AccountId,
    pub credits: i64,
    pub items: Vec<ItemId>,
    agreed: bool,
}

impl Side {
    pub fn agreed(&self) -> bool {
        self.agreed
    }
}

/// Two people trading face to face. Any change clears both agreements, so nobody can switch the
/// offer at the last moment. Lives only in memory: dropping it changes nothing.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SwapTable {
    sides: [Side; 2],
    rev: u32,
}

impl SwapTable {
    pub fn new(a: AccountId, b: AccountId) -> Self {
        let side = |who| Side { who, credits: 0, items: Vec::new(), agreed: false };
        Self { sides: [side(a), side(b)], rev: 0 }
    }
    pub fn sides(&self) -> &[Side; 2] {
        &self.sides
    }
    /// Goes up with every change. Clients send back the one they were looking at.
    pub fn rev(&self) -> u32 {
        self.rev
    }
    pub fn offer(&mut self, who: AccountId, credits: i64, items: Vec<ItemId>) -> Result<(), Refusal> {
        let distinct = items.iter().enumerate().all(|(i, c)| !items[..i].contains(c));
        if credits < 0 || items.len() > MOST_SWAPPED || !distinct {
            return Err(Refusal::Invalid);
        }
        let side = self.sides.iter_mut().find(|s| s.who == who).ok_or(Refusal::NotAllowed)?;
        side.credits = credits;
        side.items = items;
        self.sides.iter_mut().for_each(|s| s.agreed = false);
        self.rev += 1;
        Ok(())
    }
    /// Agrees to the table as it was at `rev`. True once both have.
    pub fn agree(&mut self, who: AccountId, rev: u32) -> Result<bool, Refusal> {
        if rev != self.rev {
            return Err(Refusal::Invalid);
        }
        self.sides.iter_mut().find(|s| s.who == who).ok_or(Refusal::NotAllowed)?.agreed = true;
        Ok(self.sides.iter().all(|s| s.agreed))
    }
}

pub fn locker(who: AccountId) -> Holder {
    Holder::new(who, Place::Store(LOCKER.into()))
}

impl<S: Storage> Jobs<S> {
    pub fn listings(&self) -> impl Iterator<Item = (u64, &Listing)> + '_ {
        self.listings.iter().map(|(id, l)| (*id, l))
    }
    pub fn orders(&self) -> impl Iterator<Item = (u64, &Order)> + '_ {
        self.orders.iter().map(|(id, o)| (*id, o))
    }

    /// What an item is usually worth. New accounts cannot give ships away at all.
    pub fn worth(&self, item: ItemId) -> i64 {
        match self.items.get(&item) {
            Some(i) => match &i.kind {
                ItemKind::Crate { good, .. } => self.content.goods.get(good).map_or(0, |g| g.value * i64::from(i.condition) / 1000),
                ItemKind::Ship { .. } | ItemKind::Rover { .. } => 1_000_000,
                ItemKind::Gear { worth, .. } => *worth,
            },
            None => 0,
        }
    }

    /// Lets someone trade with others as if their first job were done, for tests.
    pub fn vouch(&mut self, who: AccountId) -> Result<(), JobError> {
        let mut c = Change::default();
        let p = self.player_in(&mut c, who).ok_or(Refusal::NotAllowed)?;
        p.done.entry("vouched".into()).or_insert(1);
        self.save(TxId(derive_id("vouch", &[who.0])), c)?;
        Ok(())
    }

    /// New accounts can only give a little away each day.
    pub fn is_new(&self, who: AccountId) -> bool {
        self.players.get(&who).is_none_or(|p| p.done.values().sum::<u32>() < SETTLED_AFTER_JOBS)
    }

    /// Something counted by `allow` at `then` came back, so it was no gift after all.
    pub(crate) fn ungive(&self, c: &mut Change, who: AccountId, amount: i64, then: u64, now: u64) {
        if let Some(p) = self.player_in(c, who).filter(|p| p.given.0 == now / 86_400 && then / 86_400 == p.given.0) {
            p.given.1 = (p.given.1 - amount.max(0)).max(0);
        }
    }

    /// Checks `gift`, what someone gives beyond what they get, against the limit for new accounts. `pays` is
    /// all the money that leaves them, whatever they get for it.
    pub(crate) fn allow(&self, c: &mut Change, who: AccountId, gift: i64, pays: i64, now: u64) -> Result<(), JobError> {
        let p = self.player_in(c, who).ok_or(Refusal::NotAllowed)?;
        if (gift > 0 || pays > 0) && p.done.values().all(|n| *n == 0) {
            return Err(Refusal::NotAllowed.into());
        }
        if gift <= 0 || !self.is_new(who) {
            return Ok(());
        }
        let today = now / 86_400;
        let before = if p.given.0 == today { p.given.1 } else { 0 };
        let total = before.saturating_add(gift);
        if total > NEW_ACCOUNT_DAILY {
            return Err(Refusal::NotAllowed.into());
        }
        p.given = (today, total);
        Ok(())
    }

    /// Where an item is, if `who` is free to sell it: theirs, not on a job, not on a stall, not in
    /// someone else's hands, and not the ship every player gets for free.
    pub(crate) fn own(&self, who: AccountId, item: ItemId) -> Result<Holder, JobError> {
        let at = self.ledger.holder(item).ok_or(Refusal::Gone)?;
        let info = self.items.get(&item).ok_or(Refusal::Gone)?;
        let busy = matches!(info.kind, ItemKind::Crate { job: Some(_), .. }) || info.listed;
        let of_a_story = matches!(&info.kind, ItemKind::Crate { good, .. } if good.starts_with(tl_core::story::STORY_GOOD));
        let free_ship = self.players.get(&who).is_some_and(|p| p.first_ship == item);
        if at.owner != who || busy || of_a_story || free_ship || matches!(at.place, Place::Hands(h) if h != who) {
            return Err(Refusal::NotAllowed.into());
        }
        Ok(at.clone())
    }

    /// Moves an item to a new owner, and pays any share the seller owes on it. A low price does not
    /// lower the share: goods count for at least their usual value.
    fn sell(&self, item: ItemId, from: Holder, to: Holder, price: i64, c: &mut Change) {
        c.entries.extend(Entry::item(from, to, item));
        if let Some(mut info) = self.items.get(&item).cloned() {
            if let Some(id) = info.share.take() {
                self.pay_share(id, price.max(self.worth(item)), c);
            }
            info.listed = false;
            c.items.insert(item, (!self.is_gear(item)).then_some(info));
        }
    }

    /// As `save`, but if the ledger finds too little money, the player hears that.
    pub(crate) fn save_sale(&mut self, tx: TxId, c: Change) -> Result<Outcome, JobError> {
        match self.save(tx, c) {
            Err(JobError::Ledger(NotHeld { asset: Asset::Credits, .. })) => Err(Refusal::NotEnoughMoney.into()),
            other => other,
        }
    }

    pub fn send_money(&mut self, ctx: Ctx, from: AccountId, to: AccountId, amount: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        if !self.players.contains_key(&to) {
            return Err(Refusal::Invalid.into());
        }
        self.pay_into(ctx, from, to, amount)
    }

    /// As `send_money`, into an account that belongs to no one player, such as a company's bank. It
    /// counts as a gift all the same, since others can take it out.
    pub fn pay_into(&mut self, ctx: Ctx, from: AccountId, to: AccountId, amount: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        if amount <= 0 || from == to {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        self.allow(&mut c, from, amount, amount, ctx.now)?;
        c.pay(from, to, amount);
        self.save_sale(ctx.tx, c)
    }

    /// Carries out a swap both have agreed to. Things stay where they are and change owner, except
    /// that what one was carrying goes into the other's hands. Afterwards both must agree afresh.
    pub fn swap(&mut self, ctx: Ctx, table: &mut SwapTable) -> Result<Outcome, JobError> {
        let done = self.swap_once(ctx, table)?;
        table.sides.iter_mut().for_each(|s| s.agreed = false);
        table.rev += 1;
        Ok(done)
    }

    fn swap_once(&mut self, ctx: Ctx, table: &SwapTable) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let [a, b] = &table.sides;
        if !a.agreed || !b.agreed || a.who == b.who {
            return Err(Refusal::NotAllowed.into());
        }
        let mut c = Change::with(ctx.records);
        let worth = |s: &Side| s.items.iter().map(|i| self.worth(*i)).sum::<i64>().saturating_add(s.credits);
        let is_ship = |i: &ItemId| matches!(self.items.get(i).map(|i| &i.kind), Some(ItemKind::Ship { .. } | ItemKind::Rover { .. }));
        // A ship has no fixed price, so it cannot excuse a large payment by a new account.
        let got = |s: &Side| worth(s) - s.items.iter().filter(|i| is_ship(i)).map(|i| self.worth(*i)).sum::<i64>();
        let linked = |i: &&ItemId| self.items.get(i).is_some_and(|i| i.share.is_some());
        for (giver, taker) in [(a, b), (b, a)] {
            self.allow(&mut c, giver.who, worth(giver).saturating_sub(got(taker)), giver.credits, ctx.now)?;
            c.pay(giver.who, taker.who, giver.credits);
            let mut hands = self.ledger.items_at(&Place::Hands(taker.who)).filter(|i| !taker.items.contains(i)).count();
            // What came in for the goods that owe a share, once everything else is taken at its usual value.
            let owing = giver.items.iter().filter(linked).count() as i64;
            let others = giver.items.iter().filter(|i| !linked(i)).map(|i| self.worth(*i)).sum::<i64>().saturating_add(giver.credits);
            let price = worth(taker).saturating_sub(others).max(0) / owing.max(1);
            for item in &giver.items {
                let at = self.own(giver.who, *item)?;
                if matches!(at.place, Place::Store(_)) {
                    return Err(Refusal::TooFar.into());
                }
                let place = if at.place == Place::Hands(giver.who) { Place::Hands(taker.who) } else { at.place.clone() };
                hands += usize::from(place == Place::Hands(taker.who));
                if hands > 1 {
                    return Err(Refusal::Busy.into());
                }
                if place == Place::Hands(taker.who) {
                    c.notices.push(Notice::CrateMoved { item: *item });
                }
                self.sell(*item, at, Holder::new(taker.who, place), price, &mut c);
            }
        }
        self.save_sale(ctx.tx, c)
    }

    /// Fills one crate from a player's own loose goods, such as ore, at a site or aboard a ship. The
    /// crate stands where the goods were. Its id comes from the request.
    pub fn pack(&mut self, ctx: Ctx, who: AccountId, good: &str, at: Place) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let site = match &at {
            Place::Site(s) => Some(s.clone()),
            Place::Ship(_) => None,
            _ => return Err(Refusal::TooFar.into()),
        };
        let item = crate_id(ctx.tx);
        let mut c = Change::with(ctx.records);
        self.box_up(who, item, good, Holder::new(who, at.clone()), at, &mut c)?;
        if let Some(site) = site {
            c.notices.push(Notice::CrateAppeared { item, good: good.to_owned(), site });
        } else {
            c.notices.push(Notice::CrateMoved { item });
        }
        self.save(ctx.tx, c)
    }

    /// As [`Jobs::pack`], from goods kept in a store, such as a workshop's. The server checks that the
    /// crate fits where it goes: a site, a ship, or the asker's empty hands. Its id is [`crate_id`].
    pub fn fill_crate(&mut self, ctx: Ctx, who: AccountId, good: &str, from: Holder, at: Place) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        match &at {
            Place::Site(s) if self.content.sites.contains_key(s) => {}
            Place::Ship(s) => drop(self.ship(*s)?),
            Place::Hands(h) if *h != who || self.ledger.items_at(&at).next().is_some() => return Err(Refusal::Busy.into()),
            Place::Hands(_) => {}
            _ => return Err(Refusal::TooFar.into()),
        }
        let item = crate_id(ctx.tx);
        let mut c = Change::with(ctx.records);
        c.notices.push(match &at {
            Place::Site(site) => Notice::CrateAppeared { item, good: good.to_owned(), site: site.clone() },
            _ => Notice::CrateMoved { item },
        });
        self.box_up(who, item, good, from, at, &mut c)?;
        self.save(ctx.tx, c)
    }

    fn box_up(&self, who: AccountId, item: ItemId, good: &str, from: Holder, at: Place, c: &mut Change) -> Result<(), JobError> {
        let kg = self.crate_kg(good)?;
        let loose = Asset::Bulk(self.content.traded(good).to_owned());
        if self.ledger.balance(&from, &loose) < kg {
            return Err(Refusal::Gone.into());
        }
        c.entries.extend(Entry::transfer(from, Holder::wallet(SCRAP), loose, kg));
        c.entries.extend(Entry::item(Holder::wallet(MINT), Holder::new(who, at), item));
        c.items.insert(item, Some(ItemInfo::new(ItemKind::Crate { good: good.to_owned(), job: None })));
        Ok(())
    }

    /// Empties a crate into loose goods where it stands. What was ruined is lost. A crate that owes a
    /// share must be sold as it is.
    pub fn unpack(&mut self, ctx: Ctx, who: AccountId, item: ItemId) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let at = self.own(who, item)?;
        if !matches!(at.place, Place::Site(_) | Place::Ship(_)) {
            return Err(Refusal::NotAllowed.into());
        }
        self.empty(ctx, item, at.clone(), at)
    }

    /// As [`Jobs::unpack`], into a store. The crate may also stand loose in the world, or be in the
    /// asker's own hands. The server checks that it is near enough.
    pub fn open_crate(&mut self, ctx: Ctx, who: AccountId, item: ItemId, to: Holder) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let at = self.own(who, item)?;
        if matches!(at.place, Place::Store(_)) || !matches!(to.place, Place::Store(_)) {
            return Err(Refusal::NotAllowed.into());
        }
        self.empty(ctx, item, at, to)
    }

    /// The loose goods that a crate would give, and how many kilograms. What was ruined is lost.
    pub fn contents(&self, item: ItemId) -> Option<(&str, i64)> {
        let info = self.items.get(&item)?;
        let ItemKind::Crate { good, .. } = &info.kind else { return None };
        Some((self.content.traded(good), self.crate_kg(good).ok()? * i64::from(info.condition) / 1000))
    }

    fn empty(&mut self, ctx: Ctx, item: ItemId, at: Holder, to: Holder) -> Result<Outcome, JobError> {
        if self.items[&item].share.is_some() {
            return Err(Refusal::NotAllowed.into());
        }
        let (good, kg) = self.contents(item).map(|(g, kg)| (g.to_owned(), kg)).ok_or(Refusal::Invalid)?;
        let mut c = Change::with(ctx.records);
        c.entries.extend(Entry::item(at, Holder::wallet(SCRAP), item));
        if kg > 0 {
            c.entries.extend(Entry::transfer(Holder::wallet(MINT), to, Asset::Bulk(good), kg));
        }
        c.items.insert(item, None);
        c.notices.push(Notice::CrateGone { item });
        self.save(ctx.tx, c)
    }

    pub fn crate_kg(&self, good: &str) -> Result<i64, JobError> {
        Ok((self.content.goods.get(good).ok_or(Refusal::Invalid)?.crate_mass_kg.round() as i64).max(1))
    }

    /// Sells an item to a shop, which must already have agreed the price. `buyer` pays from its
    /// wallet and gets the item at `place`.
    pub fn sell_to_shop(&mut self, ctx: Ctx, seller: AccountId, item: ItemId, buyer: AccountId, place: Place, price: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        if price < 0 || self.players.contains_key(&buyer) {
            return Err(Refusal::Invalid.into());
        }
        let at = self.own(seller, item)?;
        let mut c = Change::with(ctx.records);
        c.pay(buyer, seller, price);
        self.sell(item, at, Holder::new(buyer, place), price, &mut c);
        c.notices.push(Notice::CrateGone { item });
        self.save_sale(ctx.tx, c)
    }

    /// Sells a crate to a shop that keeps loose goods. The crate is scrapped, and `sale` holds the shop's
    /// own entries: new goods into its warehouse, its money to the seller, and the tax. `net` is what the
    /// seller gets after tax. If the answer is `AlreadyApplied`, throw the shop's changes away.
    pub fn sell_to_market(&mut self, ctx: Ctx, seller: AccountId, item: ItemId, sale: Vec<Entry>, net: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.crate_job(item)?;
        if net < 0 {
            return Err(Refusal::Invalid.into());
        }
        let at = self.own(seller, item)?;
        let mut c = Change::with(ctx.records);
        c.entries = sale;
        self.sell(item, at, Holder::wallet(SCRAP), net, &mut c);
        c.items.insert(item, None);
        c.paid.push((seller, net));
        c.notices.push(Notice::CrateGone { item });
        self.save_sale(ctx.tx, c)
    }

    /// Scraps crates that go into a furnace, all or none. `entries` holds the furnace's own, with its `fee`
    /// from the owner. If the answer is `AlreadyApplied`, throw the furnace's changes away.
    pub fn melt(&mut self, ctx: Ctx, owner: AccountId, items: &[ItemId], entries: Vec<Entry>, fee: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let distinct = items.iter().collect::<std::collections::BTreeSet<_>>().len() == items.len();
        if items.is_empty() || items.len() > MOST_SWAPPED || !distinct || fee < 0 {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        c.entries = entries;
        for item in items {
            self.crate_job(*item)?;
            let at = self.own(owner, *item)?;
            // Whoever is owed a share of these crates is paid as if they had been sold.
            self.sell(*item, at, Holder::wallet(SCRAP), 0, &mut c);
            c.items.insert(*item, None);
            c.notices.push(Notice::CrateGone { item: *item });
        }
        c.paid.push((owner, -fee));
        self.save_sale(ctx.tx, c)
    }

    /// Buys crates from a shop that keeps loose goods. `sale` holds the shop's own entries: the goods
    /// out of its warehouse, and `gross` from the buyer to its till. The crates are put `at` a site
    /// or aboard a ship, with ids from [`bought_id`]; the server checks first that they fit. If the answer is `AlreadyApplied`, throw the shop's changes away.
    #[allow(clippy::too_many_arguments)]
    pub fn buy_from_market(&mut self, ctx: Ctx, buyer: AccountId, good: &str, crates: u32, at: Place, sale: Vec<Entry>, gross: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let real = match &at {
            Place::Site(site) => self.content.sites.contains_key(site),
            Place::Ship(ship) => self.ship(*ship).is_ok(),
            _ => false,
        };
        let known = real && self.content.goods.contains_key(good) && self.players.contains_key(&buyer);
        if !known || !(1..=MOST_SWAPPED as u32).contains(&crates) || gross < 0 {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        c.entries = sale;
        if gross > 0 {
            c.paid.push((buyer, -gross));
        }
        for n in 0..crates {
            let item = bought_id(ctx.tx, n);
            c.entries.extend(Entry::item(Holder::wallet(MINT), Holder::new(buyer, at.clone()), item));
            c.items.insert(item, Some(ItemInfo::new(ItemKind::Crate { good: good.to_owned(), job: None })));
            c.notices.push(match &at {
                Place::Site(site) => Notice::CrateAppeared { item, good: good.to_owned(), site: site.clone() },
                _ => Notice::CrateMoved { item },
            });
        }
        self.save_sale(ctx.tx, c)
    }

    /// A new crate out of the ground for whoever dug it, lying at a site or anywhere else (`None`). Its id is [`bought_id`] 0 of the
    /// request. Give the server's record of where it lies with `ctx`.
    pub fn dug(&mut self, ctx: Ctx, who: AccountId, good: &str, site: Option<&str>) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        if !self.content.goods.contains_key(good) || !self.players.contains_key(&who) {
            return Err(Refusal::Invalid.into());
        }
        let place = self.at(site)?;
        let item = bought_id(ctx.tx, 0);
        let mut c = Change::with(ctx.records);
        c.entries.extend(Entry::item(Holder::wallet(MINT), Holder::new(who, place), item));
        c.items.insert(item, Some(ItemInfo::new(ItemKind::Crate { good: good.to_owned(), job: None })));
        c.notices.push(Notice::CrateMoved { item });
        self.save(ctx.tx, c)
    }

    /// A new crate that somebody takes out of an old wreck, straight into their hands, which must be empty. Give the server's
    /// record that it is gone from there with `ctx`.
    pub fn found(&mut self, ctx: Ctx, who: AccountId, good: &str) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        if !self.content.goods.get(good).is_some_and(|g| g.by_hand) || !self.players.contains_key(&who) {
            return Err(Refusal::Invalid.into());
        }
        let hands = Place::Hands(who);
        if self.ledger.items_at(&hands).next().is_some() {
            return Err(Refusal::Busy.into());
        }
        let item = crate_id(ctx.tx);
        let mut c = Change::with(ctx.records);
        c.entries.extend(Entry::item(Holder::wallet(MINT), Holder::new(who, hands), item));
        c.items.insert(item, Some(ItemInfo::new(ItemKind::Crate { good: good.to_owned(), job: None })));
        c.notices.push(Notice::CrateMoved { item });
        self.save(ctx.tx, c)
    }

    /// A tug takes somebody's own crate to another site and is paid for it, in one save.
    pub fn freight(&mut self, ctx: Ctx, who: AccountId, item: ItemId, to: &str, fee: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let from = self.ledger.holder(item).ok_or(Refusal::Gone)?.clone();
        let free = matches!(self.items.get(&item).map(|i| &i.kind), Some(ItemKind::Crate { job: None, .. }));
        if !free || fee < 0 || from.owner != who || !matches!(from.place, Place::Site(_) | Place::Loose) {
            return Err(Refusal::NotAllowed.into());
        }
        if self.ledger.credits(who) < fee {
            return Err(Refusal::NotEnoughMoney.into());
        }
        let place = self.at(Some(to))?;
        let mut c = Change::with(ctx.records);
        if fee > 0 {
            c.pay(who, tl_ledger::npc_account(&self.content.new_player.port), fee);
        }
        c.entries.extend(Entry::item(from, Holder::new(who, place), item));
        c.notices.push(Notice::CrateMoved { item });
        self.save(ctx.tx, c)
    }

    /// Dock hands carry a crate from the quay into a ship, or out of it to a site, for someone who
    /// could have carried it. `ship` comes with how many crates it can hold. Two saves: repeating the
    /// request finishes a half-done one, unless the server restarted and put the crate down in between.
    /// Then it is refused, and a new request moves the crate.
    pub fn shift(&mut self, ctx: Ctx, who: AccountId, item: ItemId, ship: Option<(ItemId, usize)>, site: &str) -> Result<Outcome, JobError> {
        let (up, down) = (derive_id("shift.up", &[ctx.tx.0]), derive_id("shift.down", &[ctx.tx.0]));
        if self.repeated(TxId(down))? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.pick_up(Ctx::new(TxId(up), ctx.now), who, item)?;
        let down = Ctx { tx: TxId(down), ..ctx };
        let done = match ship {
            Some((ship, room)) => self.load(down, who, item, ship, room)?,
            None => self.set_down(down, who, item, Some(site))?,
        };
        if self.items.contains_key(&item) {
            self.notices.insert(0, Notice::CrateMoved { item });
        }
        Ok(done)
    }

    /// Puts an item that stands at a site on sale there. The listing's id is [`deal_id`] of the request.
    pub fn list(&mut self, ctx: Ctx, seller: AccountId, item: ItemId, price: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let at = self.own(seller, item)?;
        let Place::Site(site) = at.place.clone() else { return Err(Refusal::TooFar.into()) };
        if price <= 0 {
            return Err(Refusal::Invalid.into());
        }
        self.crate_job(item)?;
        let mut c = Change::with(ctx.records);
        self.allow(&mut c, seller, self.worth(item) - price, 0, ctx.now)?;
        c.entries.extend(Entry::item(at, Holder::new(seller, Place::Store(site.clone())), item));
        c.items.insert(item, self.items.get(&item).map(|i| ItemInfo { listed: true, ..i.clone() }));
        c.notices.push(Notice::CrateGone { item });
        c.listings.insert(deal_id(ctx.tx), Some(Listing { seller, item, site, price, placed: ctx.now }));
        self.save(ctx.tx, c)
    }

    /// Puts something a player made on a stall, straight from the seller's locker. What is worn, on a
    /// rack or already for sale is elsewhere, so it is refused.
    pub fn list_gear(&mut self, ctx: Ctx, seller: AccountId, item: ItemId, site: &str, price: i64, info: ItemInfo) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let at = locker(seller);
        if self.ledger.holder(item) != Some(&at) {
            return Err(Refusal::Gone.into());
        }
        let ItemKind::Gear { worth, .. } = info.kind else { return Err(Refusal::Invalid.into()) };
        if price <= 0 || !self.content.sites.contains_key(site) {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        self.allow(&mut c, seller, worth - price, 0, ctx.now)?;
        c.entries.extend(Entry::item(at, Holder::new(seller, Place::Store(site.into())), item));
        c.items.insert(item, Some(ItemInfo { listed: true, ..info }));
        c.listings.insert(deal_id(ctx.tx), Some(Listing { seller, item, site: site.into(), price, placed: ctx.now }));
        self.save(ctx.tx, c)
    }

    fn is_gear(&self, item: ItemId) -> bool {
        matches!(self.items.get(&item).map(|i| &i.kind), Some(ItemKind::Gear { .. }))
    }

    /// Where something from a stall goes when it leaves.
    fn off_stall(&self, l: &Listing, to: AccountId) -> Holder {
        if self.is_gear(l.item) { locker(to) } else { Holder::new(to, Place::Site(l.site.clone())) }
    }

    /// Buys from a stall. The buyer must be there; a crate is put out for them, and gear goes to their
    /// locker.
    pub fn buy(&mut self, ctx: Ctx, buyer: AccountId, id: u64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let l = self.listings.get(&id).cloned().ok_or(Refusal::Gone)?;
        if l.seller == buyer {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        self.allow(&mut c, buyer, l.price - self.worth(l.item), l.price, ctx.now)?;
        c.pay(buyer, l.seller, l.price);
        let store = Holder::new(l.seller, Place::Store(l.site.clone()));
        let to = self.off_stall(&l, buyer);
        self.sell(l.item, store, to, l.price, &mut c);
        c.listings.insert(id, None);
        self.put_out(l.item, &l.site, &mut c);
        self.save_sale(ctx.tx, c)
    }

    pub fn unlist(&mut self, ctx: Ctx, who: AccountId, id: u64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let l = self.listings.get(&id).cloned().ok_or(Refusal::Gone)?;
        if l.seller != who {
            return Err(Refusal::NotAllowed.into());
        }
        let mut c = Change::with(ctx.records);
        c.entries.extend(Entry::item(Holder::new(who, Place::Store(l.site.clone())), self.off_stall(&l, who), l.item));
        c.items.insert(l.item, self.items.get(&l.item).filter(|_| !self.is_gear(l.item)).map(|i| ItemInfo { listed: false, ..i.clone() }));
        c.listings.insert(id, None);
        self.ungive(&mut c, who, self.worth(l.item) - l.price, l.placed, ctx.now);
        self.put_out(l.item, &l.site, &mut c);
        self.save(ctx.tx, c)
    }

    /// Brings out something of yours that waits behind the counter, such as delivered goods.
    pub fn fetch(&mut self, ctx: Ctx, who: AccountId, item: ItemId) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.crate_job(item)?;
        let at = self.own(who, item)?;
        let Place::Store(site) = at.place.clone() else { return Err(Refusal::Invalid.into()) };
        let mut c = Change::with(ctx.records);
        c.entries.extend(Entry::item(at, Holder::new(who, Place::Site(site.clone())), item));
        self.put_out(item, &site, &mut c);
        self.save(ctx.tx, c)
    }

    fn put_out(&self, item: ItemId, site: &str, c: &mut Change) {
        if let Some(ItemKind::Crate { good, .. }) = self.items.get(&item).map(|i| &i.kind) {
            c.notices.push(Notice::CrateAppeared { item, good: good.clone(), site: site.to_owned() });
        }
    }

    /// Places a standing order and locks the money. Its id is [`deal_id`] of the request.
    pub fn order(&mut self, ctx: Ctx, buyer: AccountId, wanted: NewOrder) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let NewOrder { good, site, price, crates, hours } = wanted;
        let value = self.content.goods.get(&good).ok_or(Refusal::Invalid)?.value;
        let hours_fine = (1..=crate::contracts::MOST_HOURS).contains(&hours);
        if price <= 0 || !(1..=MOST_ORDERED).contains(&crates) || !hours_fine || !self.content.sites.contains_key(&site) {
            return Err(Refusal::Invalid.into());
        }
        let locked = price.checked_mul(i64::from(crates)).ok_or(Refusal::Invalid)?;
        let id = deal_id(ctx.tx);
        let mut c = Change::with(ctx.records);
        self.allow(&mut c, buyer, (price - value).saturating_mul(i64::from(crates)), locked, ctx.now)?;
        c.entries.extend(Entry::credits(Holder::wallet(buyer), Holder::new(buyer, Place::Escrow(id)), locked));
        c.paid.push((buyer, -locked));
        c.orders.insert(id, Some(Order { buyer, good, site, price, left: crates, placed: ctx.now, ends: ctx.now + u64::from(hours) * 3600 }));
        self.save_sale(ctx.tx, c)
    }

    /// Sells one crate to a standing order. It must be in the seller's hands or standing at the site.
    pub fn fill(&mut self, ctx: Ctx, seller: AccountId, id: u64, item: ItemId) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let mut o = self.orders.get(&id).cloned().filter(|o| ctx.now < o.ends).ok_or(Refusal::Gone)?;
        let at = self.own(seller, item)?;
        let fits = self.items.get(&item).is_some_and(|i| i.condition >= SOUND && matches!(&i.kind, ItemKind::Crate { good, .. } if *good == o.good));
        if !fits || seller == o.buyer || !self.players.contains_key(&seller) {
            return Err(Refusal::Invalid.into());
        }
        if at.place != Place::Hands(seller) && at.place != Place::Site(o.site.clone()) {
            return Err(Refusal::TooFar.into());
        }
        let mut c = Change::with(ctx.records);
        self.allow(&mut c, seller, self.worth(item) - o.price, 0, ctx.now)?;
        c.entries.extend(Entry::credits(Holder::new(o.buyer, Place::Escrow(id)), Holder::wallet(seller), o.price));
        c.paid.push((seller, o.price));
        self.sell(item, at, Holder::new(o.buyer, Place::Store(o.site.clone())), o.price, &mut c);
        c.notices.push(Notice::CrateGone { item });
        o.left -= 1;
        c.orders.insert(id, Some(o).filter(|o| o.left > 0));
        self.save_sale(ctx.tx, c)
    }

    pub fn cancel_order(&mut self, ctx: Ctx, who: AccountId, id: u64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let o = self.orders.get(&id).ok_or(Refusal::Gone)?;
        if o.buyer != who {
            return Err(Refusal::NotAllowed.into());
        }
        let mut c = Change::with(ctx.records);
        refund(id, who, o.price * i64::from(o.left), &mut c);
        let over = o.price - self.content.goods.get(&o.good).map_or(0, |g| g.value);
        self.ungive(&mut c, who, over.saturating_mul(i64::from(o.left)), o.placed, ctx.now);
        c.orders.insert(id, None);
        self.save(ctx.tx, c)
    }

    pub(crate) fn update_orders(&mut self, now: u64) -> Result<(), JobError> {
        let over: Vec<u64> = self.orders.iter().filter(|(_, o)| now >= o.ends).map(|(id, _)| *id).collect();
        for id in over {
            let o = &self.orders[&id];
            let mut c = Change::default();
            refund(id, o.buyer, o.price * i64::from(o.left), &mut c);
            c.orders.insert(id, None);
            self.save(TxId(derive_id("order.end", &[id.into()])), c)?;
        }
        Ok(())
    }
}
