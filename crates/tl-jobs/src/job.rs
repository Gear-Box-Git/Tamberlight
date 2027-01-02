use crate::{Contract, Goal, JobDef, Step, Verb};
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
    /// Key for [`crate::Content::def`].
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
    /// Condition of each of `crates` at signing. Empty if all were new.
    #[serde(default)]
    pub before: Vec<u16>,
    /// Condition of each crate handed over, 0 to 1000, or `None` for one that never will be.
    pub settled: BTreeMap<ItemId, Option<u16>>,
    /// Index into the steps: what the crew is asked to do now.
    pub stage: u8,
    /// How far they have come, if some earlier step were not holding them up.
    #[serde(default)]
    pub reached: u8,
    /// How often each `Do` step was done, by its index.
    #[serde(default)]
    pub progress: BTreeMap<u8, u32>,
    /// How many of each thing in the setup were lost for good.
    #[serde(default)]
    pub missing: BTreeMap<String, u32>,
    /// Crates still to appear.
    #[serde(default)]
    pub to_come: u8,
    /// The ship a crew member last sat down to fly.
    #[serde(default)]
    pub ship: Option<ItemId>,
    /// Percent of the pay lost to mishaps.
    #[serde(default)]
    pub lost: u8,
    #[serde(default)]
    pub score: Option<u32>,
    /// Clients who think better of the crew for what they chose, and by how much, once they are paid.
    #[serde(default)]
    pub thanks: Vec<(String, i32)>,
    /// Set when another player is the client.
    #[serde(default)]
    pub contract: Option<Contract>,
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
    /// How many times a `Do` goal must be done.
    pub fn needed(&self, n: u32) -> u32 {
        if n > 0 { n } else { self.contract.as_ref().map_or(1, |c| c.count.max(1)) }
    }

    pub(crate) fn done(&self, i: usize, s: &Step) -> bool {
        matches!(s.goal, Goal::Do(_, _, n) if self.progress.get(&(i as u8)).copied().unwrap_or(0) >= self.needed(n))
    }

    /// How far along the current stage is, if it is one that counts.
    pub fn count(&self) -> u32 {
        self.progress.get(&self.stage).copied().unwrap_or(0)
    }

    /// The steps somebody can be doing now: the one in hand and, past each that is optional, the next.
    pub fn open_steps<'a>(&self, steps: &'a [Step]) -> impl Iterator<Item = u8> + 'a {
        let from = usize::from(self.stage);
        let skips = steps.get(from..).unwrap_or_default().iter().take_while(|s| s.optional).count();
        (from..=from + skips).filter(|i| *i < steps.len()).map(|i| i as u8)
    }
    /// How far along any step is.
    pub fn count_at(&self, step: u8) -> u32 {
        self.progress.get(&step).copied().unwrap_or(0)
    }

    /// The first step that has to be finished before the job can end.
    fn blocked_at(&self, steps: &[Step]) -> usize {
        let open = |(i, s): (usize, &Step)| match s.goal {
            Goal::Do(..) => !s.optional && !self.done(i, s),
            Goal::Deliver => self.to_come > 0 || self.waiting().next().is_some(),
            _ => false,
        };
        (0..steps.len()).find(|i| open((*i, &steps[*i]))).unwrap_or(steps.len())
    }

    pub fn finished(&self, steps: &[Step]) -> bool {
        self.to_come == 0 && self.waiting().next().is_none() && self.blocked_at(steps) == steps.len()
    }

    /// Notes that step `i` was reached and works out what to ask for next.
    pub(crate) fn passed(&mut self, i: usize, steps: &[Step]) {
        self.reached = self.reached.max(i as u8 + 1);
        self.restage(steps);
    }

    pub(crate) fn restage(&mut self, steps: &[Step]) {
        let block = self.blocked_at(steps);
        let mut stage = usize::from(self.reached).min(block);
        // Everything before `block` that has to be done is done, handing over included.
        while stage < block && (steps[stage].goal == Goal::Deliver || self.done(stage, &steps[stage])) {
            stage += 1;
        }
        self.stage = stage as u8;
        self.reached = self.reached.max(self.stage);
    }

    /// The next step not yet passed whose goal matches. Landing somewhere before the work on the way is done
    /// does not count: she has to come back for that, and then make the journey.
    pub(crate) fn next(&self, steps: &[Step], matches: impl Fn(&Goal) -> bool) -> Option<usize> {
        let work = (0..steps.len()).find(|i| matches!(steps[*i].goal, Goal::Do(..)) && !steps[*i].optional && !self.done(*i, &steps[*i]));
        (usize::from(self.stage)..work.unwrap_or(steps.len())).find(|i| *i >= usize::from(self.reached) && matches(&steps[*i].goal))
    }

    /// The first step this deed still counts for, whatever the order.
    pub(crate) fn wants(&self, steps: &[Step], matches: impl Fn(&Goal) -> bool) -> Option<usize> {
        (0..steps.len()).find(|i| matches(&steps[*i].goal) && !self.done(*i, &steps[*i]))
    }

    /// `n` more of `tag` are gone for good. Steps then ask only for those that are left, so that a loss
    /// costs pay but never leaves a job that cannot be finished.
    pub(crate) fn lost_for_good(&mut self, def: &JobDef, tag: &str, n: u32) {
        let Some(prop) = def.setup.iter().find(|p| p.tag == tag) else { return };
        let gone = self.missing.entry(tag.to_owned()).or_default();
        let before = *gone;
        *gone = gone.saturating_add(n).min(prop.count);
        let after = *gone;
        for (i, s) in def.steps.iter().enumerate() {
            let Goal::Do(verb, target, want) = &s.goal else { continue };
            if target != tag {
                continue;
            }
            let credit = if after == prop.count {
                *want
            } else if matches!(verb, Verb::Hold | Verb::Guard | Verb::Scoop | Verb::Pump) {
                0 // Counted in seconds, minutes or kilograms, which the others can still supply.
            } else {
                want.saturating_sub(prop.count - after) - want.saturating_sub(prop.count - before)
            };
            let p = self.progress.entry(i as u8).or_default();
            *p = p.saturating_add(credit);
        }
    }

    /// Percent of the pay left after mishaps, skipped extras and the score.
    pub fn quality(&self, def: Option<&JobDef>) -> i64 {
        let skipped: u32 = def.map_or(0, |d| d.steps.iter().enumerate().filter(|(i, s)| s.optional && !self.done(*i, s)).map(|(_, s)| u32::from(s.worth)).sum());
        let kept = 100i64.saturating_sub(i64::from(self.lost) + i64::from(skipped)).max(0);
        let score = def.and_then(|d| d.score.as_ref()).map_or(100, |s| i64::from(s.percent(self.score)));
        kept * score / 100
    }

    /// What the crates handed over so far are worth at `now`, as `quality` percent of the pay. Each
    /// carries an equal part, so work done is always paid for, and missing crates earn nothing. A job
    /// without crates pays only when it is `finished`.
    pub fn earned(&self, now: u64, quality: i64, finished: bool) -> i64 {
        let n = (self.crates.len() + usize::from(self.to_come)).max(1) as i128;
        let late = if self.due.is_some_and(|due| now > due) { i128::from(self.late_loses) * 1000 } else { 0 };
        // Parts in 100,000 for each crate, so that nothing is rounded before the last step.
        // Harm is measured from how the crate was at signing.
        let harm = |start: u16, c: u16| if start == 0 { 0 } else { 1000 * i128::from(start.saturating_sub(c)) / i128::from(start) };
        let kept = |start: u16, c: u16| (100_000 - late - i128::from(self.damage_loses) * harm(start, c)).max(0);
        let start = |item: &ItemId| self.crates.iter().position(|c| c == item).and_then(|i| self.before.get(i).copied()).unwrap_or(1000);
        let kept: i128 = match self.settled.is_empty() {
            true if finished => kept(1000, 1000),
            _ => self.settled.iter().filter_map(|(item, c)| Some(kept(start(item), (*c)?))).sum(),
        };
        (i128::from(self.pay) * kept * i128::from(quality) / (10_000_000 * n)) as i64
    }
    /// Splits `total` by weight. Odd credits go to the leader.
    pub fn split(&self, total: i64) -> Vec<(AccountId, i64)> {
        split(&self.crew, self.leader, total)
    }
}

/// Splits `total` by weight. Odd credits go to the leader.
pub(crate) fn split(crew: &[CrewMember], leader: AccountId, total: i64) -> Vec<(AccountId, i64)> {
    let weights: i128 = crew.iter().map(|c| i128::from(c.weight)).sum();
    let mut shares: Vec<_> = crew.iter().map(|c| (c.who, (i128::from(total) * i128::from(c.weight) / weights.max(1)) as i64)).collect();
    let odd = total - shares.iter().map(|s| s.1).sum::<i64>();
    if let Some(s) = shares.iter_mut().find(|s| s.0 == leader) {
        s.1 += odd;
    }
    shares
}

/// How a contract ended. Crates already handed over are paid for in every case, but unless it is
/// `Paid`, the deposit is lost and the job does not count as done.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Closed {
    /// Every crate was handed over.
    Paid,
    Abandoned,
    Expired,
    /// A mishap ended it.
    Failed,
    /// The last crate still out was destroyed, or an earlier one was.
    CargoLost,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum ItemKind {
    /// Key into `data/ships`.
    Ship { model: String },
    /// Key into `data/goods`.
    Crate { good: String, job: Option<u64> },
    /// A ground vehicle. Key into `data/vehicles`.
    Rover { model: String },
    /// Something a player made, by its design and what it is worth as it is. Only while it is
    /// for sale: otherwise `tl-craft` alone knows it.
    Gear { design: String, worth: i64 },
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ItemInfo {
    pub kind: ItemKind,
    /// 1000 is perfect, 0 is ruined.
    pub condition: u16,
    /// Counts knocks, so that each has its own transaction id.
    pub knocks: u32,
    /// The contract that is owed a share when this is sold.
    #[serde(default)]
    pub share: Option<u64>,
    /// On sale at a stall, so it cannot be moved.
    #[serde(default)]
    pub listed: bool,
    /// The port whose shop it was bought from. Selling it there again is no trade.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub bought: Option<String>,
}

impl ItemInfo {
    pub fn new(kind: ItemKind) -> Self {
        Self { kind, condition: 1000, knocks: 0, share: None, listed: false, bought: None }
    }
}

/// Why a client thinks what it does of a player.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Why {
    GoodWork,
    Late,
    Broken,
    LostCargo,
    Quit,
    Failed,
    /// Worked for a rival.
    Rival,
}

/// How far one client trusts one player.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Standing {
    pub points: i32,
    /// The latest reasons, newest last, with the time.
    pub why: Vec<(Why, u64)>,
}

impl Standing {
    /// Points needed for each of the five steps. Early steps come quickly.
    pub const STEPS: [i32; 5] = [20, 60, 140, 280, 500];

    pub fn level(&self) -> u8 {
        Self::STEPS.iter().filter(|s| self.points >= **s).count() as u8
    }
    pub(crate) fn add(&mut self, points: i32, why: Why, now: u64) {
        self.points = (self.points + points).clamp(-100, 1000);
        self.why.push((why, now));
        if self.why.len() > 8 {
            self.why.remove(0);
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Player {
    pub first_ship: ItemId,
    /// How often each job was accepted, and finished.
    pub taken: BTreeMap<String, u32>,
    pub done: BTreeMap<String, u32>,
    /// By client key.
    #[serde(default)]
    pub trust: BTreeMap<String, Standing>,
    /// The day, and how much this player has given to others on it.
    #[serde(default)]
    pub given: (u64, i64),
    /// Work of events taken, by its key, with the event it was last taken for.
    #[serde(default)]
    pub rushed: BTreeMap<String, u64>,
    /// When each job that rests that then paid was last taken, Unix seconds. See [`crate::RESTS`].
    #[serde(default)]
    pub rests: BTreeMap<String, u64>,
    /// How they began: a key in `data/jobs/starts.ron`. Empty for those who were given the free Tern.
    #[serde(default)]
    pub began: String,
    /// They have still to choose, and own no ship until they do.
    #[serde(default)]
    pub choosing: bool,
}

impl Player {
    pub fn trust(&self, client: &str) -> u8 {
        self.trust.get(client).map_or(0, Standing::level)
    }
}
