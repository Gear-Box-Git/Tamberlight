//! Players leaving for another server with everything they own, and arriving from one.
//! Whoever is on a job together, or owes each other a share, goes together or not at all.

use crate::{jobs::*, ItemInfo, Job, JobError, Jobs, Notice, Player};
use std::collections::BTreeSet;
use tl_core::{msg::Refusal, AccountId, ItemId};
use tl_ledger::{parcel::{self, Parcel}, Asset, Outcome, Place, Storage, AWAY, MINT, SCRAP};

type Row = (String, String, Vec<u8>);

fn row(kind: &str, key: String, value: &impl serde::Serialize) -> Row {
    (kind.into(), key, serde_json::to_vec(value).expect("plain data"))
}

impl<S: Storage> Jobs<S> {
    /// Fills a parcel with all that these players own, their jobs and their progress. Refused with
    /// `Busy` while anything of theirs is tied up with someone who is not going.
    pub fn belongings(&mut self, parcel: &mut Parcel, who: &[AccountId]) -> Result<Vec<ItemId>, JobError> {
        self.ready()?;
        let busy = || JobError::from(Refusal::Busy);
        let going = |a: &AccountId| who.contains(a);
        for a in who {
            let p = self.players.get(a).ok_or(Refusal::Gone)?;
            parcel.records.push(row(KIND_PLAYER, format!("{:032x}", a.0), p));
        }
        let mut deals = BTreeSet::new();
        for j in self.jobs.values().filter(|j| who.iter().any(|a| j.has(*a) || j.payer == *a || j.client == *a)) {
            // Work for another player needs both of them here.
            if j.contract.is_some() || !j.crew.iter().all(|c| going(&c.who)) {
                return Err(busy());
            }
            deals.insert(j.id);
            parcel.records.push(row(KIND_JOB, j.id.to_string(), j));
        }
        let owed = self.shares.values().any(|s| going(&s.owner) || going(&s.leader) || s.crew.iter().any(|c| going(&c.who)));
        let trading = self.postings.values().any(|p| going(&p.poster)) || self.listings.values().any(|l| going(&l.seller)) || self.orders.values().any(|o| going(&o.buyer));
        if owed || trading {
            return Err(busy());
        }
        let mine: BTreeSet<ItemId> = self.ledger.items().filter(|(_, h)| going(&h.owner)).map(|(i, _)| i).collect();
        let hauled: BTreeSet<ItemId> = deals.iter().flat_map(|id| self.jobs[id].waiting()).collect();
        let mut items = Vec::new();
        for (holder, asset, amount) in self.ledger.holdings().filter(|(h, ..)| !matches!(h.owner, MINT | SCRAP | AWAY)) {
            let escrow = match holder.place {
                Place::Escrow(job) => Some(deals.contains(&job)),
                _ => None,
            };
            let item = if let Asset::Item(i) = asset { Some(*i) } else { None };
            let aboard = matches!(holder.place, Place::Ship(s) if mine.contains(&s)) || matches!(holder.place, Place::Hands(a) if going(&a));
            let takes = escrow == Some(true) || item.is_some_and(|i| mine.contains(&i) || hauled.contains(&i)) || (item.is_none() && going(&holder.owner));
            // Somebody else's goods in their hold, their goods in somebody else's, or their money
            // locked in a deal that stays.
            let elsewhere = match holder.place {
                Place::Ship(s) => !mine.contains(&s),
                Place::Hands(a) => !going(&a),
                _ => false,
            };
            if (aboard && !takes) || (takes && (elsewhere || escrow == Some(false))) {
                return Err(busy());
            }
            if takes {
                parcel.holdings.push((holder.clone(), asset.clone(), amount));
                items.extend(item);
            }
        }
        // The same parcel however memory is laid out.
        parcel.holdings.sort();
        items.sort_unstable();
        for i in &items {
            let info = self.items.get(i).ok_or_else(|| JobError::BadRecord(format!("nothing known of item {:032x}", i.0)))?;
            if info.listed || info.share.is_some() {
                return Err(busy());
            }
            parcel.records.push(row(KIND_ITEM, format!("{:032x}", i.0), info));
        }
        Ok(items)
    }

    /// Takes the parcel's contents out of this server, and keeps the parcel until
    /// [`parcel::delivered`].
    pub fn depart(&mut self, p: &Parcel) -> Result<Outcome, JobError> {
        self.ready()?;
        if parcel::send(&mut self.ledger, p)? == Outcome::AlreadyApplied {
            return Ok(Outcome::AlreadyApplied);
        }
        for (kind, key, _) in &p.records {
            let hex = || u128::from_str_radix(key, 16).ok();
            match kind.as_str() {
                KIND_JOB => drop(key.parse().ok().and_then(|id: u64| self.jobs.remove(&id))),
                KIND_PLAYER => drop(hex().and_then(|a| self.players.remove(&AccountId(a)))),
                KIND_ITEM => {
                    let Some(item) = hex().map(ItemId) else { continue };
                    self.items.remove(&item);
                    self.tell(Notice::CrateGone { item });
                }
                _ => {}
            }
        }
        Ok(Outcome::Applied)
    }

    /// Puts a parcel from another server into this one. Doing it again does nothing.
    pub fn arrive(&mut self, p: &Parcel) -> Result<Outcome, JobError> {
        self.learn(p, |l| p.open(l))
    }

    /// Puts a parcel back that the other server has refused.
    pub fn take_back(&mut self, p: &Parcel) -> Result<Outcome, JobError> {
        self.learn(p, |l| p.take_back(l))
    }

    fn learn(&mut self, p: &Parcel, put: impl FnOnce(&mut tl_ledger::Ledger<S>) -> Result<Outcome, tl_ledger::LedgerError>) -> Result<Outcome, JobError> {
        self.ready()?;
        // Everything must be readable before any of it is taken in.
        let (mut jobs, mut items, mut players) = (Vec::new(), Vec::new(), Vec::new());
        for (kind, key, value) in &p.records {
            let bad = || JobError::BadRecord(format!("{kind} {key}"));
            let hex = || u128::from_str_radix(key, 16).map_err(|_| bad());
            match kind.as_str() {
                KIND_JOB => jobs.push(serde_json::from_slice::<Job>(value).map_err(|_| bad())?),
                KIND_ITEM => items.push((ItemId(hex()?), serde_json::from_slice::<ItemInfo>(value).map_err(|_| bad())?)),
                KIND_PLAYER => players.push((AccountId(hex()?), serde_json::from_slice::<Player>(value).map_err(|_| bad())?)),
                _ => {}
            }
        }
        if put(&mut self.ledger)? == Outcome::AlreadyApplied {
            return Ok(Outcome::AlreadyApplied);
        }
        self.jobs.extend(jobs.into_iter().map(|j| (j.id, j)));
        self.items.extend(items);
        self.players.extend(players);
        Ok(Outcome::Applied)
    }
}
