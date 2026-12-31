//! Turning ore into metal: four methods that trade yield, cost and speed.

use crate::{carry, pay, world, MarketError};
use serde::{Deserialize, Serialize};
use tl_core::AccountId;
use tl_ledger::{Entry, Holder};

/// Most a person at the machine can add, in thousandths of the metal in the ore.
pub const HAND_BONUS: i64 = 40;
pub const MIN_BATCH_KG: i64 = 100;
pub const MAX_BATCH_KG: i64 = 50_000;
/// Quality runs from 0 to this.
pub const MAX_QUALITY: i64 = 1000;

/// One entry of `data/market/refining.ron`.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Method {
    pub key: String,
    pub name: String,
    /// Thousandths of the metal in the ore that come out.
    pub recovery: i64,
    /// Credits per tonne of ore.
    pub cost: i64,
    pub base_minutes: i64,
    pub minutes_per_tonne: i64,
    /// Added to the ore's quality.
    pub quality: i64,
}

/// A load of ore as mined and tested.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Ore {
    pub good: String,
    pub kg: i64,
    /// Thousandths of the weight that is metal.
    pub grade: i64,
    pub quality: i64,
}

/// A batch in the furnace. Save it with the ledger commit that started it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Batch {
    pub owner: AccountId,
    pub gives: String,
    /// Kilograms if nobody touches it, and the most careful tending can add.
    pub kg: i64,
    pub bonus_kg: i64,
    pub quality: i64,
    pub ready: i64,
    /// 0 to 1000: how well it was tended.
    pub tending: i64,
}

pub fn methods() -> Vec<Method> {
    ron::from_str(include_str!("../../../data/market/refining.ron")).expect("data/market/refining.ron")
}

impl Method {
    /// Start a batch. The ore leaves `goods` and the fee leaves the player now.
    pub fn start(&self, who: AccountId, goods: Holder, ore: &Ore, gives: &str, minute: i64) -> Result<(Batch, Vec<Entry>), MarketError> {
        if !(MIN_BATCH_KG..=MAX_BATCH_KG).contains(&ore.kg) || !(0..=1000).contains(&ore.grade) {
            return Err(MarketError::BadAmount);
        }
        let metal = ore.kg * ore.grade;
        let kg = metal * self.recovery / 1_000_000;
        let best = metal * (self.recovery + HAND_BONUS).min(1000) / 1_000_000;
        let batch = Batch {
            owner: who,
            gives: gives.into(),
            kg,
            bonus_kg: best - kg,
            quality: (ore.quality + self.quality).clamp(0, MAX_QUALITY),
            ready: minute + self.base_minutes + (self.minutes_per_tonne * ore.kg + 999) / 1000,
            tending: 0,
        };
        let mut entries = vec![];
        carry(&mut entries, goods, world(), &ore.good, ore.kg);
        let fee = (self.cost * ore.kg + 999) / 1000;
        // Fuel and wages: a money sink.
        pay(&mut entries, Holder::wallet(who), world(), fee);
        Ok((batch, entries))
    }
}

impl Batch {
    /// The server scores the player's work at the machine from 0 to 1000. The best score counts.
    pub fn tend(&mut self, score: i64, minute: i64) {
        if minute < self.ready {
            self.tending = self.tending.max(score.clamp(0, 1000));
        }
    }

    /// Empty the furnace: kilograms of metal and the entries that hand it over. Uses the batch up.
    pub fn collect(self, goods: Holder, minute: i64) -> Result<(i64, Vec<Entry>), (Batch, MarketError)> {
        if minute < self.ready {
            return Err((self, MarketError::NotReady));
        }
        let kg = self.kg + self.bonus_kg * self.tending / 1000;
        let mut entries = vec![];
        carry(&mut entries, world(), goods, &self.gives, kg);
        Ok((kg, entries))
    }
}
