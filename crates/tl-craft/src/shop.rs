//! Benches, orders and what each person knows, saved with the ledger.

use crate::design::Blueprint;
use crate::grades::{Grades, Moved, KIND as KIND_HEAP, STANDARD};
use crate::rules::{Made as Recipe, Rules};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::collections::BTreeMap;
use std::fmt;
use tl_core::{AccountId, ItemId, TxId};
use tl_ledger::{derive_id, Asset, Batch, Entry, Holder, Ledger, LedgerError, Outcome, RecordChange, Storage, SCRAP};
use tl_market::craft::{Knowledge, Made, Material, FULL_PLAN};
use tl_market::{world, MarketError};

const KIND_PERSON: &str = "craft_person";
const KIND_ORDER: &str = "craft_order";
const KIND_MADE: &str = "craft_made";
const KIND_CRATE: &str = "craft_crate";
/// Batches of a process in one order.
const MOST_BATCHES: i64 = 1000;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum CraftError {
    UnknownPlan,
    /// You do not know the whole plan yet.
    NotLearned,
    AlreadyKnown,
    /// The maker does not trust you enough to sell its plan.
    NotTrusted,
    /// This needs a better bench.
    BenchTooSmall,
    /// You have as many orders here as one person may.
    BenchFull,
    BadAmount,
    NotEnoughGoods,
    NotEnoughMoney,
    UnknownOrder,
    NotReady,
    /// Too late to work on it by hand, or to stop it.
    Finished,
    /// You do not hold this thing, or it is not what you said it is.
    NotYours,
}

#[derive(Debug)]
pub enum Fault {
    No(CraftError),
    Ledger(LedgerError),
    BadRecord(String),
}

impl From<CraftError> for Fault {
    fn from(e: CraftError) -> Self {
        Self::No(e)
    }
}
impl From<LedgerError> for Fault {
    fn from(e: LedgerError) -> Self {
        Self::Ledger(e)
    }
}
impl From<MarketError> for Fault {
    fn from(e: MarketError) -> Self {
        Self::No(match e {
            MarketError::NotLearned => CraftError::NotLearned,
            MarketError::NotReady => CraftError::NotReady,
            _ => CraftError::BadAmount,
        })
    }
}
impl fmt::Display for Fault {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::No(e) => write!(f, "refused: {e:?}"),
            Self::Ledger(e) => e.fmt(f),
            Self::BadRecord(e) => write!(f, "unreadable record {e}"),
        }
    }
}
impl std::error::Error for Fault {}

/// The transaction this call saves under, and the time.
#[derive(Clone, Copy, Debug)]
pub struct Ctx {
    pub tx: TxId,
    /// Minutes since the server first opened.
    pub now: i64,
}

/// A place to work. The server checks that the person is standing at it.
#[derive(Clone, Copy, Debug)]
pub struct Bench<'a> {
    /// Names it for good, such as `corrin.works` or `base.12`.
    pub key: &'a str,
    /// 1 to 3.
    pub level: u8,
}

/// Who is working, and with which goods.
#[derive(Clone, Copy, Debug)]
pub struct Maker<'a> {
    pub who: AccountId,
    /// Where the material comes from. The server checks that they may use it.
    pub goods: &'a Holder,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Work {
    /// One thing, by its design key.
    Thing(String),
    /// Goods, by process key.
    Goods { process: String, gives: String, kg: i64 },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Order {
    pub owner: AccountId,
    pub bench: String,
    pub work: Work,
    /// Goods and quality that went in, for giving back.
    pub took: Vec<Material>,
    pub from: Holder,
    /// Paid to the maker when it was ordered.
    pub licence: i64,
    pub quality: i64,
    /// What perfect work by hand would make it.
    pub best: i64,
    /// 0 to 1000: how well someone worked on it.
    pub care: i64,
    pub begins: i64,
    pub ready: i64,
}

impl Order {
    pub fn quality_now(&self) -> i64 {
        self.quality + (self.best - self.quality) * self.care / 1000
    }
}

/// Everything one call changes. Memory is touched only after it is saved. `None` deletes.
#[derive(Default)]
struct Change {
    entries: Vec<Entry>,
    people: BTreeMap<AccountId, Option<Knowledge>>,
    orders: BTreeMap<u64, Option<Order>>,
    made: BTreeMap<ItemId, Option<Made>>,
    /// Quality of goods that come out of the workshop, by good.
    fresh: BTreeMap<String, i64>,
}

/// What opening or filling a crate does to quality. Save [`Packed::records`] with the crate, then hand
/// this to [`Crafts::packed`].
pub struct Packed {
    moved: Moved,
    crates: BTreeMap<ItemId, Option<i64>>,
}

impl Packed {
    pub fn records(&self) -> Vec<RecordChange> {
        let mut out = self.moved.records();
        record(&mut out, KIND_CRATE, &self.crates, |k| format!("{:032x}", k.0));
        out
    }
}

/// All crafting on one server.
pub struct Crafts {
    rules: Rules,
    people: BTreeMap<AccountId, Knowledge>,
    orders: BTreeMap<u64, Order>,
    made: BTreeMap<ItemId, Made>,
    /// Quality of the goods in a crate, where it is not [`STANDARD`].
    crates: BTreeMap<ItemId, i64>,
    grades: Grades,
    /// `Ledger::reloads` when the rest was last read.
    loaded: Option<u64>,
}

impl Crafts {
    pub fn open<S: Storage>(ledger: &mut Ledger<S>, rules: Rules) -> Result<Self, Fault> {
        let mut s = Self { rules, people: BTreeMap::new(), orders: BTreeMap::new(), made: BTreeMap::new(), crates: BTreeMap::new(), grades: Grades::default(), loaded: None };
        s.ready(ledger)?;
        Ok(s)
    }

    pub fn rules(&self) -> &Rules {
        &self.rules
    }
    /// How much of a plan someone knows, 0 to 100.
    pub fn knows(&self, who: AccountId, key: &str) -> u32 {
        self.people.get(&who).map_or(0, |k| k.of(key))
    }
    pub fn order(&self, id: u64) -> Option<&Order> {
        self.orders.get(&id)
    }
    pub fn orders_of(&self, who: AccountId) -> impl Iterator<Item = (u64, &Order)> + '_ {
        self.orders.iter().filter(move |(_, o)| o.owner == who).map(|(id, o)| (*id, o))
    }
    /// Every order on every bench.
    pub fn orders(&self) -> impl Iterator<Item = (u64, &Order)> + '_ {
        self.orders.iter().map(|(id, o)| (*id, o))
    }
    /// Quality and creator of a crafted thing. `None` for things from a shop.
    pub fn made(&self, item: ItemId) -> Option<&Made> {
        self.made.get(&item)
    }
    pub fn quality<S: Storage>(&self, ledger: &Ledger<S>, holder: &Holder, good: &str) -> i64 {
        self.grades.of(ledger, holder, good)
    }

    /// Reads everything again after a storage failure left it unclear what was saved. Every change does this
    /// first; call it before only looking.
    pub fn ready<S: Storage>(&mut self, ledger: &mut Ledger<S>) -> Result<(), Fault> {
        if ledger.needs_reload() {
            ledger.reload()?;
        }
        if self.loaded != Some(ledger.reloads()) {
            let hex = |k: &str| u128::from_str_radix(k, 16).ok();
            self.people = load(ledger, KIND_PERSON, |k| hex(k).map(AccountId))?;
            self.orders = load(ledger, KIND_ORDER, |k| k.parse().ok())?;
            self.made = load(ledger, KIND_MADE, |k| hex(k).map(ItemId))?;
            self.crates = load(ledger, KIND_CRATE, |k| hex(k).map(ItemId))?;
            self.grades = Grades::load(ledger.records(KIND_HEAP)?).map_err(Fault::BadRecord)?;
            self.loaded = Some(ledger.reloads());
        }
        Ok(())
    }

    /// Reads everything again after records were put in or taken out by someone else.
    pub fn read_again<S: Storage>(&mut self, ledger: &mut Ledger<S>) -> Result<(), Fault> {
        self.loaded = None;
        self.ready(ledger)
    }

    fn act<S: Storage>(&mut self, ledger: &mut Ledger<S>, tx: TxId, work: impl FnOnce(&Self, &Ledger<S>, &mut Change) -> Result<(), Fault>) -> Result<Outcome, Fault> {
        self.ready(ledger)?;
        if ledger.applied(tx)?.is_some() {
            return Ok(Outcome::AlreadyApplied);
        }
        let mut c = Change::default();
        work(self, ledger, &mut c)?;
        let moved = self.grades.follow(ledger, &c.entries, &c.fresh);
        let mut records = moved.records();
        record(&mut records, KIND_PERSON, &c.people, |k| format!("{:032x}", k.0));
        record(&mut records, KIND_ORDER, &c.orders, u64::to_string);
        record(&mut records, KIND_MADE, &c.made, |k| format!("{:032x}", k.0));
        match ledger.commit(Batch { tx, entries: c.entries, records }) {
            Ok(Outcome::Applied) => {}
            Ok(done) => return Ok(done),
            Err(LedgerError::NotHeld { asset: Asset::Credits, .. }) => return Err(CraftError::NotEnoughMoney.into()),
            Err(LedgerError::NotHeld { asset: Asset::Bulk(_), .. }) => return Err(CraftError::NotEnoughGoods.into()),
            Err(LedgerError::NotHeld { .. }) => return Err(CraftError::NotYours.into()),
            Err(e) => return Err(e.into()),
        }
        self.grades.keep(moved);
        update(&mut self.people, c.people);
        update(&mut self.orders, c.orders);
        update(&mut self.made, c.made);
        Ok(Outcome::Applied)
    }

    /// Commits any change that moves loose goods, keeping their quality with them. `fresh` is the
    /// quality of goods that come out of the ground or a furnace. Haulage, mining, refining and bases
    /// should all go through this.
    pub fn commit<S: Storage>(&mut self, ledger: &mut Ledger<S>, batch: Batch, fresh: &BTreeMap<String, i64>) -> Result<Outcome, LedgerError> {
        if ledger.needs_reload() || self.loaded != Some(ledger.reloads()) {
            self.ready(ledger).map_err(|e| match e {
                Fault::Ledger(e) => e,
                other => LedgerError::Storage(tl_ledger::StorageError(other.to_string())),
            })?;
        }
        let moved = self.grades.follow(ledger, &batch.entries, fresh);
        let mut batch = batch;
        batch.records.extend(moved.records());
        let done = ledger.commit(batch)?;
        if done == Outcome::Applied {
            self.grades.keep(moved);
        }
        Ok(done)
    }

    /// Quality of what is in a crate.
    pub fn crate_quality(&self, item: ItemId) -> i64 {
        self.crates.get(&item).copied().unwrap_or(STANDARD)
    }
    /// Before a crate is emptied into someone's loose goods: what that does to quality.
    pub fn opening<S: Storage>(&mut self, l: &mut Ledger<S>, item: ItemId, good: &str, kg: i64, to: &Holder) -> Result<Packed, Fault> {
        self.ready(l)?;
        let fresh = BTreeMap::from([(good.to_owned(), self.crate_quality(item))]);
        let moved = self.grades.follow(l, &Entry::transfer(world(), to.clone(), Asset::Bulk(good.into()), kg), &fresh);
        let known = self.crates.contains_key(&item);
        Ok(Packed { moved, crates: known.then_some((item, None)).into_iter().collect() })
    }
    /// Before a crate, which will have this id, is filled from someone's loose goods.
    pub fn filling<S: Storage>(&mut self, l: &mut Ledger<S>, item: ItemId, good: &str, kg: i64, from: &Holder) -> Result<Packed, Fault> {
        self.ready(l)?;
        let quality = self.grades.of(l, from, good);
        let moved = self.grades.follow(l, &Entry::transfer(from.clone(), world(), Asset::Bulk(good.into()), kg), &BTreeMap::new());
        Ok(Packed { moved, crates: (quality != STANDARD).then_some((item, Some(quality))).into_iter().collect() })
    }
    /// After the crate was saved. Leave it out if that turned out to have been done before.
    pub fn packed(&mut self, p: Packed) {
        self.grades.keep(p.moved);
        update(&mut self.crates, p.crates);
    }

    /// When the next order at this bench could begin. Each person has their own queue.
    fn free(&self, who: AccountId, bench: &str, now: i64) -> Result<i64, CraftError> {
        let mine = self.orders.values().filter(|o| o.owner == who && o.bench == bench);
        let (count, last) = mine.fold((0, now), |(n, t), o| (n + 1, t.max(o.ready)));
        if count >= self.rules.most_orders { Err(CraftError::BenchFull) } else { Ok(last) }
    }

    /// The material as it lies in the heap, with its true quality: never what a client claims.
    fn draw<S: Storage>(&self, l: &Ledger<S>, from: &Holder, takes: &[(String, i64)], times: i64) -> Result<Vec<Material>, CraftError> {
        takes
            .iter()
            .map(|(good, kg)| {
                let kg = kg * times;
                if l.balance(from, &Asset::Bulk(good.clone())) < kg {
                    return Err(CraftError::NotEnoughGoods);
                }
                Ok(Material { good: good.clone(), kg, quality: self.grades.of(l, from, good) })
            })
            .collect()
    }

    /// Orders one thing. The material and the maker's licence are taken now.
    pub fn make<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: Maker, bench: Bench, key: &str) -> Result<Outcome, Fault> {
        self.act(l, ctx.tx, |s, l, c| {
            let r = s.recipe(key)?;
            if bench.level < r.bench {
                return Err(CraftError::BenchTooSmall.into());
            }
            let begins = s.free(by.who, bench.key, ctx.now)?;
            let known = s.people.get(&by.who).cloned().unwrap_or_default();
            if known.of(key) < FULL_PLAN {
                return Err(CraftError::NotLearned.into());
            }
            let took = s.draw(l, by.goods, &r.plan.takes, 1)?;
            let (made, entries) = r.plan.make(by.who, by.goods, &known, &took, begins)?;
            c.entries.extend(entries);
            let licence = r.licence_at(made.quality, s.rules.grades);
            pay(c, Holder::wallet(by.who), world(), licence);
            c.orders.insert(id(ctx.tx), Some(Order {
                owner: by.who,
                bench: bench.key.into(),
                work: Work::Thing(key.into()),
                took,
                from: by.goods.clone(),
                licence,
                quality: made.quality,
                best: s.rules.best(r, made.quality),
                care: 0,
                begins,
                ready: begins + s.rules.minutes(r.plan.minutes, bench.level),
            }));
            Ok(())
        })
    }

    /// Orders batches of a process, such as fine steel.
    pub fn process<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: Maker, bench: Bench, key: &str, batches: i64) -> Result<Outcome, Fault> {
        self.act(l, ctx.tx, |s, l, c| {
            let p = s.rules.processes.get(key).ok_or(CraftError::UnknownPlan)?;
            if bench.level < p.bench {
                return Err(CraftError::BenchTooSmall.into());
            }
            if !(1..=MOST_BATCHES).contains(&batches) {
                return Err(CraftError::BadAmount.into());
            }
            let begins = s.free(by.who, bench.key, ctx.now)?;
            let took = s.draw(l, by.goods, &p.takes, batches)?;
            let kg: i64 = took.iter().map(|m| m.kg).sum();
            let quality = took.iter().map(|m| m.kg * m.quality).sum::<i64>() / kg;
            for m in &took {
                carry(c, by.goods.clone(), world(), &m.good, m.kg);
            }
            c.orders.insert(id(ctx.tx), Some(Order {
                owner: by.who,
                bench: bench.key.into(),
                work: Work::Goods { process: key.into(), gives: p.gives.0.clone(), kg: p.gives.1 * batches },
                took,
                from: by.goods.clone(),
                licence: 0,
                quality,
                // A stirred pot makes no better steel: only finished things gain from handwork.
                best: quality,
                care: 0,
                begins,
                ready: begins + s.rules.minutes(p.minutes * batches, bench.level),
            }));
            Ok(())
        })
    }

    /// Someone works on their order by hand while it is on the bench. The server scores the work from
    /// 0 to 1000 and the best score counts.
    pub fn work_on<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, order: u64, score: i64) -> Result<Outcome, Fault> {
        self.act(l, ctx.tx, |s, _, c| {
            let mut o = s.mine(who, order)?.clone();
            if ctx.now < o.begins {
                return Err(CraftError::NotReady.into());
            }
            if ctx.now >= o.ready {
                return Err(CraftError::Finished.into());
            }
            o.care = o.care.max(score.clamp(0, 1000));
            c.orders.insert(order, Some(o));
            Ok(())
        })
    }

    /// Takes a finished order off the bench. The thing's id is [`Crafts::item_of`] the order.
    pub fn collect<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, order: u64, to: &Holder) -> Result<Outcome, Fault> {
        self.act(l, ctx.tx, |s, _, c| {
            let o = s.mine(who, order)?;
            if ctx.now < o.ready {
                return Err(CraftError::NotReady.into());
            }
            match &o.work {
                Work::Thing(key) => {
                    let item = Self::item_of(order);
                    c.entries.extend(Entry::item(world(), to.clone(), item));
                    c.made.insert(item, Some(Made { item: key.clone(), quality: o.quality_now(), creator: who, ready: o.ready }));
                }
                Work::Goods { gives, kg, .. } => {
                    carry(c, world(), to.clone(), gives, *kg);
                    c.fresh.insert(gives.clone(), o.quality_now());
                }
            }
            c.orders.insert(order, None);
            Ok(())
        })
    }

    /// Stops an order. One still waiting gives everything back, and the licence. One on the bench gives
    /// back part of the material. Later orders keep their times.
    pub fn stop<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, order: u64) -> Result<Outcome, Fault> {
        self.act(l, ctx.tx, |s, _, c| {
            let o = s.mine(who, order)?;
            if ctx.now >= o.ready {
                return Err(CraftError::Finished.into());
            }
            let waiting = ctx.now < o.begins;
            for m in &o.took {
                let kg = if waiting { m.kg } else { m.kg * s.rules.stopped_returns / 100 };
                carry(c, world(), o.from.clone(), &m.good, kg);
                c.fresh.insert(m.good.clone(), m.quality);
            }
            if waiting {
                pay(c, world(), Holder::wallet(who), o.licence);
            }
            c.orders.insert(order, None);
            Ok(())
        })
    }

    /// Buys a whole plan. `trust` is how far its maker trusts this person, 0 to 5.
    pub fn buy_plan<S: Storage>(&mut self, l: &mut Ledger<S>, tx: TxId, who: AccountId, key: &str, trust: u8) -> Result<Outcome, Fault> {
        self.act(l, tx, |s, _, c| {
            let r = s.recipe(key)?;
            let mut known = s.people.get(&who).cloned().unwrap_or_default();
            let have = known.of(key);
            if have >= FULL_PLAN {
                return Err(CraftError::AlreadyKnown.into());
            }
            if trust < r.trust {
                return Err(CraftError::NotTrusted.into());
            }
            // What was learned at the bench comes off the price.
            let price = r.plan_price * i64::from(FULL_PLAN - have) / i64::from(FULL_PLAN);
            pay(c, Holder::wallet(who), world(), price);
            known.earn(key, FULL_PLAN);
            c.people.insert(who, Some(known));
            Ok(())
        })
    }

    /// Gives part of a plan as a reward for work.
    pub fn teach<S: Storage>(&mut self, l: &mut Ledger<S>, tx: TxId, who: AccountId, key: &str, points: u32) -> Result<Outcome, Fault> {
        self.act(l, tx, |s, _, c| {
            s.recipe(key)?;
            let mut known = s.people.get(&who).cloned().unwrap_or_default();
            known.earn(key, points);
            c.people.insert(who, Some(known));
            Ok(())
        })
    }

    /// Takes a thing apart for some of its material and part of its plan. `key` says what a thing from
    /// a shop is; the server looks it up.
    pub fn take_apart<S: Storage>(&mut self, l: &mut Ledger<S>, tx: TxId, by: Maker, item: ItemId, key: &str) -> Result<Outcome, Fault> {
        self.act(l, tx, |s, l, c| {
            let r = s.recipe(key)?;
            let made = s.made.get(&item);
            let held = l.holder(item).filter(|h| h.owner == by.who).ok_or(CraftError::NotYours)?;
            if made.is_some_and(|m| m.item != key) {
                return Err(CraftError::NotYours.into());
            }
            c.entries.extend(Entry::item(held.clone(), Holder::wallet(SCRAP), item));
            let mut known = s.people.get(&by.who).cloned().unwrap_or_default();
            c.entries.extend(r.plan.take_apart(by.goods, item, &mut known));
            c.people.insert(by.who, Some(known));
            if let Some(m) = made {
                c.fresh.extend(r.plan.takes.iter().map(|(g, _)| (g.clone(), m.quality)));
                c.made.insert(item, None);
            }
            Ok(())
        })
    }

    /// The id a finished order's thing will have.
    pub fn item_of(order: u64) -> ItemId {
        ItemId(derive_id("craft.item", &[u128::from(order)]))
    }
    /// The id of the order a transaction starts.
    pub fn order_of(tx: TxId) -> u64 {
        id(tx)
    }
    /// What a finished thing is, for the track that builds it.
    pub fn blueprint(&self, item: ItemId) -> Option<&Blueprint> {
        Some(&self.rules.designs.get(&self.made.get(&item)?.item)?.design.makes)
    }

    fn recipe(&self, key: &str) -> Result<&Recipe, CraftError> {
        self.rules.designs.get(key).ok_or(CraftError::UnknownPlan)
    }
    fn mine(&self, who: AccountId, order: u64) -> Result<&Order, CraftError> {
        self.orders.get(&order).filter(|o| o.owner == who).ok_or(CraftError::UnknownOrder)
    }
}

fn id(tx: TxId) -> u64 {
    (derive_id("craft.order", &[tx.0]) as u64) >> 1
}

fn pay(c: &mut Change, from: Holder, to: Holder, credits: i64) {
    if credits > 0 {
        c.entries.extend(Entry::credits(from, to, credits));
    }
}

fn carry(c: &mut Change, from: Holder, to: Holder, good: &str, kg: i64) {
    if kg > 0 {
        c.entries.extend(Entry::transfer(from, to, Asset::Bulk(good.into()), kg));
    }
}

fn load<K: Ord, V: DeserializeOwned, S: Storage>(ledger: &mut Ledger<S>, kind: &str, key: impl Fn(&str) -> Option<K>) -> Result<BTreeMap<K, V>, Fault> {
    ledger
        .records(kind)?
        .into_iter()
        .map(|(k, v)| {
            let id = key(&k).ok_or_else(|| Fault::BadRecord(format!("{kind}/{k}: bad key")))?;
            let value = serde_json::from_slice(&v).map_err(|e| Fault::BadRecord(format!("{kind}/{k}: {e}")))?;
            Ok((id, value))
        })
        .collect()
}

fn record<K, V: Serialize>(out: &mut Vec<RecordChange>, kind: &str, changes: &BTreeMap<K, Option<V>>, name: impl Fn(&K) -> String) {
    out.extend(changes.iter().map(|(k, v)| match v {
        Some(v) => RecordChange::put(kind, name(k), serde_json::to_vec(v).expect("plain data always serialises")),
        None => RecordChange::delete(kind, name(k)),
    }));
}

fn update<K: Ord, V>(table: &mut BTreeMap<K, V>, changes: BTreeMap<K, Option<V>>) {
    for (k, v) in changes {
        match v {
            Some(v) => table.insert(k, v),
            None => table.remove(&k),
        };
    }
}
