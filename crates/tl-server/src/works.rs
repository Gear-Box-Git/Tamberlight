//! Furnaces at ports: ore in, metal or glass out some minutes later. The rules are in
//! `tl_market::refine`. A batch is saved with the crates and money that started it, and goes with the
//! crates that come out.

use crate::deals::{here, part, room_aboard, why, Deals, Goods, Port, Town};
use std::collections::BTreeMap;
use tl_core::{
    deal::{BatchCard, DealNews, MeltRow, OwnCrate, Works as WorksNews},
    msg::Refusal,
    AccountId, ItemId, TxId,
};
use tl_jobs::{Ctx, JobError, Jobs, Verb, MOST_SWAPPED};
use tl_ledger::{Asset, Batch as Save, Entry, Holder, Place, RecordChange, Storage};
use tl_market::{
    refine::{furnaces, methods_at, ores, Batch, Furnace, Kind, Method, Ore},
    world,
};

pub const KIND_MELT: &str = "melt";
/// Batches one player can have at one port.
const MOST_BATCHES: usize = 4;
/// How often a batch drifts while it melts. Each time put right adds an equal part of what tending can.
const DRIFTS: i64 = 4;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
struct Melt {
    /// The station it is at.
    port: String,
    method: String,
    batch: Batch,
    /// Minutes in all.
    takes: i64,
    /// The drifts somebody has seen to, a bit each, and how many of them the right way.
    #[serde(default)]
    seen: u8,
    #[serde(default)]
    right: u8,
}

impl Melt {
    fn drift(&self, now: u64) -> i64 {
        (minute(now) - (self.batch.ready - self.takes)).max(0) * DRIFTS / self.takes.max(1)
    }
    /// Kilograms that seeing to every drift still to come would add.
    fn may_gain(&self, now: u64) -> i64 {
        let still = (self.drift(now)..DRIFTS).filter(|n| self.seen & 1 << n == 0).count() as i64;
        let mut best = self.batch.clone();
        best.tending = best.tending.max(score(i64::from(self.right) + still));
        best.now_kg() - self.batch.now_kg()
    }
    /// Which drift it is in now and whether that is a cold one, until somebody has seen to it.
    fn wants(&self, id: u64, now: u64) -> Option<(u8, bool)> {
        let n = self.drift(now);
        let cold = part("works.drift", TxId(id.into()), n as u128).0 & 1 == 0;
        (n < DRIFTS && self.seen & 1 << n == 0).then_some((n as u8, cold))
    }
}

pub(crate) struct Works {
    /// What each place's furnace takes, and the ways to melt it there.
    kinds: Vec<(String, Kind, Vec<Method>)>,
    /// By the id its owner asks with.
    melts: BTreeMap<u64, Melt>,
}

/// Furnaces keep calendar time, so they go on while the server is down.
fn minute(now: u64) -> i64 {
    (now / 60) as i64
}
fn score(right: i64) -> i64 {
    right * tl_market::refine::MAX_TENDING / DRIFTS
}
fn key(id: u64) -> String {
    format!("{id:016x}")
}
fn kept(who: AccountId, port: &Port) -> Holder {
    Holder::new(who, Place::Store(port.freight.into()))
}

impl Works {
    pub fn open<S: Storage>(jobs: &mut Jobs<S>) -> Result<Self, JobError> {
        let ores = ores();
        let of = |f: &Furnace, good: &str| ores.iter().find(|o| o.good == good).map(|o| (f.place.clone(), o.clone(), methods_at(&f.place, good)));
        let kinds = furnaces().iter().flat_map(|f| f.takes.iter().filter_map(|(good, _)| of(f, good)).collect::<Vec<_>>()).collect();
        let mut w = Self { kinds, melts: BTreeMap::new() };
        w.reload(jobs)?;
        Ok(w)
    }

    pub fn reload<S: Storage>(&mut self, jobs: &mut Jobs<S>) -> Result<(), JobError> {
        let bad = |k: &str| JobError::BadRecord(format!("{KIND_MELT}: {k}"));
        self.melts = jobs
            .ledger_mut()
            .records(KIND_MELT)?
            .into_iter()
            .map(|(k, v)| Ok((u64::from_str_radix(&k, 16).map_err(|_| bad(&k))?, serde_json::from_slice(&v).map_err(|_| bad(&k))?)))
            .collect::<Result<_, JobError>>()?;
        Ok(())
    }

    /// Whether something of theirs is in a furnace here.
    pub fn melting(&self, who: AccountId) -> bool {
        self.melts.values().any(|m| m.batch.owner == who)
    }

    pub fn furnace(&self, port: &Port) -> bool {
        self.kinds_at(port).next().is_some()
    }
    fn kinds_at<'a>(&'a self, port: &'a Port) -> impl Iterator<Item = (&'a Kind, &'a [Method])> {
        self.kinds.iter().filter(|(p, ..)| p == port.market && port.is_its_own()).map(|(_, k, m)| (k, m.as_slice()))
    }

    fn start(&self, method: &Method, kind: &Kind, who: AccountId, kg: i64, now: u64) -> Result<(Batch, Vec<Entry>), JobError> {
        let ore = Ore { good: kind.good.clone(), kg, grade: kind.grade, quality: kind.quality };
        Ok(method.start(who, world(), &ore, &kind.gives, minute(now)).map_err(why)?)
    }

    #[allow(clippy::too_many_arguments)]
    pub fn melt<S: Storage>(&mut self, jobs: &mut Jobs<S>, port: &Port, mine: &[Goods], ctx: Ctx, who: AccountId, method: &str, items: &[ItemId]) -> Result<(), JobError> {
        let ore = items.iter().map(|i| mine.iter().find(|c| c.item == *i).ok_or(Refusal::Gone)).collect::<Result<Vec<_>, _>>()?;
        let good = &ore.first().ok_or(Refusal::Invalid)?.traded;
        let (kind, methods) = self.kinds_at(port).find(|(k, _)| k.good == *good).filter(|_| ore.iter().all(|c| c.traded == *good)).ok_or(Refusal::Invalid)?;
        let method = methods.iter().find(|m| m.key == method).ok_or(Refusal::Invalid)?;
        if self.melts.values().filter(|m| m.batch.owner == who && m.port == port.station).count() >= MOST_BATCHES {
            return Err(Refusal::Busy.into());
        }
        let kg = ore.iter().map(|c| c.kg).sum();
        let (batch, entries) = self.start(method, kind, who, kg, ctx.now)?;
        let melt = Melt { port: port.station.into(), method: method.key.clone(), takes: batch.ready - minute(ctx.now), batch, seen: 0, right: 0 };
        let id = part("works.batch", ctx.tx, 0).0 as u64 >> 1; // scripts have no unsigned numbers
        let (tx, now, good) = (ctx.tx, ctx.now, good.clone());
        let mut one = Ctx::new(tx, now);
        one.records = ctx.records;
        one.records.push(RecordChange::put(KIND_MELT, key(id), serde_json::to_vec(&melt).expect("plain numbers")));
        jobs.melt(one, who, items, entries, method.fee(kg))?;
        self.melts.insert(id, melt);
        // Like a sale, this stands but is not counted if the server stops right here.
        jobs.did(Ctx::new(part("works.did", tx, 0), now), who, None, Verb::Refine, &good, kg.clamp(0, 1_000_000) as u32)?;
        Ok(())
    }

    /// Someone at the furnace feeds the fire or lets air in. The wrong one does nothing for the metal.
    pub fn tend<S: Storage>(&mut self, jobs: &mut Jobs<S>, port: &Port, mut ctx: Ctx, who: AccountId, id: u64, hotter: bool) -> Result<(), JobError> {
        let mut melt = self.melts.get(&id).filter(|m| m.batch.owner == who && m.port == port.station).cloned().ok_or(Refusal::Gone)?;
        let (n, cold) = melt.wants(id, ctx.now).ok_or(Refusal::Invalid)?;
        melt.seen |= 1 << n;
        if hotter == cold {
            melt.right += 1;
            melt.batch.tend(score(melt.right.into()), minute(ctx.now));
        }
        ctx.records.push(RecordChange::put(KIND_MELT, key(id), serde_json::to_vec(&melt).expect("plain numbers")));
        jobs.ledger_mut().commit(Save { tx: ctx.tx, entries: vec![], records: ctx.records })?;
        self.melts.insert(id, melt);
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    pub fn pour<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, port: &Port, mut ctx: Ctx, who: AccountId, id: u64, aboard: bool) -> Result<(), JobError> {
        let melt = self.melts.get(&id).filter(|m| m.batch.owner == who && m.port == port.station).cloned().ok_or(Refusal::Gone)?;
        let gives = melt.batch.gives.clone();
        let store = kept(who, port);
        let (kg, mut entries) = melt.batch.collect(store.clone(), minute(ctx.now)).map_err(|(_, e)| why(e))?;
        let crate_good = jobs.content().freight(&gives).to_owned();
        let each = crate::deals::crate_kg(jobs, &crate_good)?.max(1);
        let all = jobs.ledger().balance(&store, &Asset::Bulk(gives.clone())) + kg;
        let crates = (all / each).min(MOST_SWAPPED as i64);
        ctx.records.push(RecordChange::delete(KIND_MELT, key(id)));
        if crates == 0 {
            jobs.ledger_mut().commit(Save { tx: ctx.tx, entries, records: ctx.records })?;
        } else {
            let place = if aboard { Place::Ship(room_aboard(jobs, town, port, who, &crate_good, crates as u32)?) } else { Place::Site(port.freight.into()) };
            entries.extend(Entry::transfer(store, world(), Asset::Bulk(gives), crates * each));
            jobs.buy_from_market(ctx, who, &crate_good, crates as u32, place, None, entries, 0)?;
        }
        self.melts.remove(&id);
        Ok(())
    }

    /// `mine` is everything this player could sell here.
    pub fn show<S: Storage>(&self, jobs: &Jobs<S>, port: &Port, mine: &[Goods], who: AccountId, now: u64) -> WorksNews {
        let ore = |good: &str| mine.iter().filter(|c| c.traded == good).take(MOST_SWAPPED).collect::<Vec<_>>();
        let mut melts = Vec::new();
        let (mut crates, mut left) = (Vec::new(), Vec::new());
        for (kind, methods) in self.kinds_at(port) {
            let ore = ore(&kind.good);
            for m in methods {
                let mut row = MeltRow { method: m.key.clone(), good: kind.good.clone(), gives: kind.gives.clone(), per_tonne: m.cost, fee: vec![], kg: vec![], minutes: vec![] };
                let mut kg = 0;
                for c in &ore {
                    kg += c.kg;
                    if kg > tl_market::refine::MAX_BATCH_KG {
                        break;
                    }
                    let batch = self.start(m, kind, who, kg, now).ok().map(|b| b.0);
                    row.fee.push(m.fee(kg));
                    row.kg.push(batch.as_ref().map_or(0, |b| b.kg));
                    row.minutes.push(batch.map_or(0, |b| b.ready - minute(now)));
                }
                melts.push(row);
            }
            crates.extend(ore.iter().map(|c| OwnCrate { item: c.item, good: c.good.clone(), condition: c.condition, aboard: c.aboard, worth: None }));
            let kg = jobs.ledger().balance(&kept(who, port), &Asset::Bulk(kind.gives.clone()));
            if kg > 0 {
                left.push((kind.gives.clone(), kg));
            }
        }
        let batches = self.melts.iter().filter(|(_, m)| m.batch.owner == who && m.port == port.station).map(|(id, m)| BatchCard {
            id: *id,
            method: m.method.clone(),
            gives: m.batch.gives.clone(),
            kg: m.batch.now_kg(),
            more_kg: m.may_gain(now),
            wants: m.wants(*id, now).map(|w| w.1),
            left: (m.batch.ready - minute(now)).max(0),
            takes: m.takes,
        });
        WorksNews { place: port.market.into(), melts, crates, batches: batches.collect(), kept: left }
    }
}

impl Deals {
    pub(crate) fn show_works<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, who: AccountId) -> Result<(), JobError> {
        let port = here(town, who)?;
        let mine = self.all_sellable(jobs, town, port, who);
        let news = self.works.show(jobs, port, &mine, who, self.now);
        self.out.push((who, DealNews::Works(news)));
        Ok(())
    }
}
