//! Making things from plans. Better material makes a better item, and taking one apart teaches its plan.

use crate::refine::MAX_QUALITY;
use crate::{carry, world, MarketError};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use tl_core::{AccountId, ItemId};
use tl_ledger::{Entry, Holder};

/// A plan is ready to use at this much knowledge.
pub const FULL_PLAN: u32 = 100;
/// Share of the material that taking an item apart gives back.
pub const SALVAGE_PERCENT: i64 = 40;

/// One entry of `data/market/plans.ron`.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Plan {
    /// The thing it makes.
    pub item: String,
    pub maker: String,
    pub takes: Vec<(String, i64)>,
    pub minutes: i64,
    /// Knowledge gained by taking one apart.
    pub teaches: u32,
}

/// Material put on the bench: good, kilograms, quality 0 to 1000.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Material {
    pub good: String,
    pub kg: i64,
    pub quality: i64,
}

/// A finished item, to be registered with the ledger under a new `ItemId`.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Made {
    pub item: String,
    pub quality: i64,
    /// Stays with the item however often it changes hands.
    pub creator: AccountId,
    pub ready: i64,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Knowledge {
    plans: BTreeMap<String, u32>,
    /// Items already learned from, so one item cannot teach twice.
    studied: BTreeSet<ItemId>,
}

impl Knowledge {
    pub fn of(&self, item: &str) -> u32 {
        self.plans.get(item).copied().unwrap_or(0)
    }

    /// A job reward or a bought plan.
    pub fn earn(&mut self, item: &str, points: u32) {
        let have = self.plans.entry(item.into()).or_default();
        *have = have.saturating_add(points).min(FULL_PLAN);
    }
}

pub fn plans() -> Vec<Plan> {
    ron::from_str(include_str!("../../../data/market/plans.ron")).expect("data/market/plans.ron")
}

/// Performance against a standard item, in thousandths: 900 at quality 0, 1000 at 500, 1100 at 1000.
pub fn performance(quality: i64) -> i64 {
    900 + quality.clamp(0, MAX_QUALITY) / 5
}

impl Plan {
    /// Materials must match the plan exactly. They leave `goods` now.
    pub fn make(&self, who: AccountId, goods: &Holder, known: &Knowledge, bench: &[Material], minute: i64) -> Result<(Made, Vec<Entry>), MarketError> {
        if known.of(&self.item) < FULL_PLAN {
            return Err(MarketError::NotLearned);
        }
        if bench.iter().any(|m| m.kg <= 0 || !(0..=MAX_QUALITY).contains(&m.quality)) {
            return Err(MarketError::BadAmount);
        }
        let mut need: BTreeMap<&str, i64> = BTreeMap::new();
        for (g, kg) in &self.takes {
            *need.entry(g).or_default() += kg;
        }
        let mut have: BTreeMap<&str, i64> = BTreeMap::new();
        for m in bench {
            let sum = have.entry(&m.good).or_default();
            *sum = sum.checked_add(m.kg).ok_or(MarketError::BadAmount)?;
        }
        if need != have {
            return Err(MarketError::WrongMaterial);
        }
        let total: i64 = bench.iter().map(|m| m.kg).sum();
        let quality = bench.iter().map(|m| m.kg * m.quality).sum::<i64>() / total;
        let mut entries = vec![];
        for m in bench {
            carry(&mut entries, goods.clone(), world(), &m.good, m.kg);
        }
        Ok((Made { item: self.item.clone(), quality, creator: who, ready: minute + self.minutes }, entries))
    }

    /// Take an item apart. The caller destroys `item` in the same ledger commit.
    pub fn take_apart(&self, goods: &Holder, item: ItemId, known: &mut Knowledge) -> Vec<Entry> {
        if known.studied.insert(item) {
            known.earn(&self.item, self.teaches);
        }
        let mut entries = vec![];
        for (g, kg) in &self.takes {
            carry(&mut entries, world(), goods.clone(), g, kg * SALVAGE_PERCENT / 100);
        }
        entries
    }
}
