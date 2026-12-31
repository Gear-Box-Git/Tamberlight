//! How good each heap of goods is.
//!
//! The ledger counts kilograms and nothing else. This keeps the quality beside it: when goods move,
//! their quality goes with them, and two heaps poured together become one of the average. Quality is
//! never made by moving goods about: the sum of kilograms times quality stays the same to the unit.
//!
//! A heap nobody has told us about is [`STANDARD`]. So a track that moves goods and forgets to call
//! [`Grades::follow`] loses the good ore's quality, and breaks nothing else.

use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_ledger::{Asset, Entry, Holder, Ledger, RecordChange, Storage, MINT};
use tl_market::refine::MAX_QUALITY;

/// Quality of goods from a shop.
pub const STANDARD: i64 = 500;
pub(crate) const KIND: &str = "craft_heap";

type Key = (Holder, String);

/// Kilograms as last seen, and kilograms times quality.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
struct Heap {
    kg: i64,
    worth: i64,
}

#[derive(Clone, Debug, Default)]
pub struct Grades {
    heaps: BTreeMap<Key, Heap>,
}

/// Heaps changed by a commit that has not been saved yet.
#[derive(Clone, Debug, Default)]
pub struct Moved(BTreeMap<Key, Option<Heap>>);

impl Heap {
    /// What it is worth now that the ledger says it holds `kg`.
    fn now(self, kg: i64) -> i64 {
        if kg >= self.kg {
            self.worth + (kg - self.kg) * STANDARD
        } else {
            (i128::from(self.worth) * i128::from(kg) / i128::from(self.kg)) as i64
        }
    }
}

impl Moved {
    pub fn records(&self) -> Vec<RecordChange> {
        self.0
            .iter()
            .map(|((h, good), heap)| {
                let key = format!("{:032x}|{}|{good}", h.owner.0, h.place);
                match heap {
                    Some(_) => RecordChange::put(KIND, key, serde_json::to_vec(&(h, good, heap)).expect("plain data always serialises")),
                    None => RecordChange::delete(KIND, key),
                }
            })
            .collect()
    }
}

impl Grades {
    pub(crate) fn load(rows: Vec<(String, Vec<u8>)>) -> Result<Self, String> {
        let mut heaps = BTreeMap::new();
        for (k, v) in rows {
            let (h, good, heap): (Holder, String, Heap) = serde_json::from_slice(&v).map_err(|e| format!("{KIND}/{k}: {e}"))?;
            heaps.insert((h, good), heap);
        }
        Ok(Self { heaps })
    }

    fn worth(&self, key: &Key, kg: i64) -> i64 {
        self.heaps.get(key).map_or(kg * STANDARD, |h| h.now(kg))
    }

    /// Average quality of the goods this holder has.
    pub fn of<S: Storage>(&self, ledger: &Ledger<S>, holder: &Holder, good: &str) -> i64 {
        let kg = ledger.balance(holder, &Asset::Bulk(good.into()));
        if kg <= 0 {
            return STANDARD;
        }
        (self.worth(&(holder.clone(), good.into()), kg) / kg).clamp(0, MAX_QUALITY)
    }

    /// Works out where quality goes when these entries are applied. Call it before the commit, save
    /// [`Moved::records`] in the same commit, then hand it to [`Grades::keep`]. `fresh` is the quality
    /// of goods coming out of [`MINT`], where it is not [`STANDARD`].
    pub fn follow<S: Storage>(&self, ledger: &Ledger<S>, entries: &[Entry], fresh: &BTreeMap<String, i64>) -> Moved {
        let mut net: BTreeMap<&str, BTreeMap<&Holder, i64>> = BTreeMap::new();
        for e in entries {
            if let Asset::Bulk(good) = &e.asset {
                *net.entry(good).or_default().entry(&e.holder).or_default() += e.amount;
            }
        }
        let mut out = BTreeMap::new();
        for (good, holders) in net {
            let (mut pool, mut left) = (0i64, 0i64);
            for (h, n) in holders.iter().filter(|(_, n)| **n < 0) {
                let took = -n;
                left += took;
                if h.owner == MINT {
                    pool += took * fresh.get(good).copied().unwrap_or(STANDARD).clamp(0, MAX_QUALITY);
                    continue;
                }
                let key = ((*h).clone(), good.to_owned());
                let had = ledger.balance(h, &Asset::Bulk(good.into()));
                if had < took {
                    // The ledger is about to refuse this.
                    return Moved::default();
                }
                let worth = self.worth(&key, had);
                let part = (i128::from(worth) * i128::from(took) / i128::from(had)) as i64;
                pool += part;
                out.insert(key, heap(had - took, worth - part));
            }
            for (h, n) in holders.iter().filter(|(_, n)| **n > 0) {
                let part = (i128::from(pool) * i128::from(*n) / i128::from(left)) as i64;
                (pool, left) = (pool - part, left - n);
                if h.owner == MINT {
                    continue;
                }
                let key = ((*h).clone(), good.to_owned());
                let had = ledger.balance(h, &Asset::Bulk(good.into()));
                let worth = self.worth(&key, had);
                out.insert(key, heap(had + n, worth + part));
            }
        }
        // Nothing to say about a heap that was ordinary and still is.
        out.retain(|k, h| h.is_some() || self.heaps.contains_key(k));
        Moved(out)
    }

    pub fn keep(&mut self, moved: Moved) {
        for (k, h) in moved.0 {
            match h {
                Some(h) => self.heaps.insert(k, h),
                None => self.heaps.remove(&k),
            };
        }
    }
}

/// `None` for a heap that needs no record: empty, or ordinary.
fn heap(kg: i64, worth: i64) -> Option<Heap> {
    (kg > 0 && worth != kg * STANDARD).then_some(Heap { kg, worth })
}
