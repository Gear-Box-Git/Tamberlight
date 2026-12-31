use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::{AccountId, ItemId};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CrewMember {
    pub who: AccountId,
    /// Share of the pay relative to the others. Equal weights split evenly.
    pub weight: u16,
}

/// A signed contract. The terms are copied here, so editing the data never changes a deal.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Job {
    pub id: u64,
    /// Key into `data/jobs/board`.
    pub def: String,
    pub client: AccountId,
    /// Whose money is in escrow, and who gets back what is not earned.
    pub payer: AccountId,
    pub leader: AccountId,
    /// Includes the leader.
    pub crew: Vec<CrewMember>,
    pub from: String,
    pub to: String,
    pub crates: Vec<ItemId>,
    /// Condition of each crate handed over, 0 to 1000, or `None` for one that never will be.
    pub settled: BTreeMap<ItemId, Option<u16>>,
    /// Index into the steps.
    pub stage: u8,
    pub pay: i64,
    pub deposit: i64,
    pub late_loses: u8,
    pub damage_loses: u8,
    /// Unix seconds.
    pub accepted: u64,
    pub due: Option<u64>,
    pub expires: Option<u64>,
    /// Counts saves, so that each has its own transaction id.
    pub rev: u64,
}

impl Job {
    pub fn has(&self, who: AccountId) -> bool {
        self.crew.iter().any(|c| c.who == who)
    }
    pub fn waiting(&self) -> impl Iterator<Item = ItemId> + '_ {
        self.crates.iter().copied().filter(|c| !self.settled.contains_key(c))
    }
    /// What the crates handed over so far are worth at `now`. Each carries an equal part of the pay,
    /// so work done is always paid for, and missing crates earn nothing.
    pub fn earned(&self, now: u64) -> i64 {
        let n = self.crates.len().max(1) as i128;
        let late = if self.due.is_some_and(|due| now > due) { i128::from(self.late_loses) * 1000 } else { 0 };
        // Parts in 100,000 for each crate, so that nothing is rounded before the last step.
        let kept = |c: &u16| (100_000 - late - i128::from(self.damage_loses) * (1000 - i128::from(*c))).max(0);
        let kept: i128 = self.settled.values().flatten().map(kept).sum();
        (i128::from(self.pay) * kept / (100_000 * n)) as i64
    }
    /// Splits `total` by weight. Odd credits go to the leader.
    pub fn split(&self, total: i64) -> Vec<(AccountId, i64)> {
        let weights: i128 = self.crew.iter().map(|c| i128::from(c.weight)).sum();
        let mut shares: Vec<_> = self.crew.iter().map(|c| (c.who, (i128::from(total) * i128::from(c.weight) / weights.max(1)) as i64)).collect();
        let odd = total - shares.iter().map(|s| s.1).sum::<i64>();
        if let Some(s) = shares.iter_mut().find(|s| s.0 == self.leader) {
            s.1 += odd;
        }
        shares
    }
}

/// How a contract ended. Crates already handed over are paid for in every case, but unless it is
/// `Paid`, the deposit is lost and the job does not count as done.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Closed {
    /// Every crate was handed over.
    Paid,
    Abandoned,
    Expired,
    /// The last crate still out was destroyed, or an earlier one was.
    CargoLost,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum ItemKind {
    /// Key into `data/ships`.
    Ship { model: String },
    /// Key into `data/goods`.
    Crate { good: String, job: Option<u64> },
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ItemInfo {
    pub kind: ItemKind,
    /// 1000 is perfect, 0 is ruined.
    pub condition: u16,
    /// Counts knocks, so that each has its own transaction id.
    pub knocks: u32,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Player {
    pub first_ship: ItemId,
    /// How often each job was accepted, and finished.
    pub taken: BTreeMap<String, u32>,
    pub done: BTreeMap<String, u32>,
}
