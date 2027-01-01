//! The Hale mine: 5 to 40 minutes, served by the clock whether you are online or not, and less if
//! you work. What one inmate digs takes time off for the whole block.

use crate::spec::{LONGEST_MINUTES, SHORTEST_MINUTES};
use crate::{LawBook, LawError, Time, MINUTE};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::AccountId;

/// Seconds off for the digger, per 10 kg over the weigh gate.
pub const DIG_SECONDS: Time = 6;
/// Seconds off for each other inmate of the block, per 10 kg.
pub const BLOCK_SECONDS: Time = 1;
/// Most ore one trip through the gate can weigh.
pub const MOST_CARRIED_KG: i64 = 60;
/// Work can take off at most this share of a sentence, so nobody is out in a moment.
pub const MOST_OFF_PERCENT: i64 = 60;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Chore {
    /// Mend a pump, a lamp or a cart.
    Repair,
    /// Cook for the block.
    Cook,
}

impl Chore {
    fn seconds(self) -> Time {
        match self {
            Chore::Repair => 45,
            Chore::Cook => 30,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct Inmate {
    block: u8,
    entered: Time,
    sentence: Time,
    /// Time worked off so far.
    earned: Time,
    /// Grams dug that have not yet made a full 10 kg.
    spare_grams: i64,
    /// Next moment a chore will be accepted, so the same lamp cannot be mended ten times a second.
    next_chore: Time,
}

impl Inmate {
    fn most_off(&self) -> Time {
        self.sentence * MOST_OFF_PERCENT / 100
    }
    fn left(&self, now: Time) -> Time {
        (self.sentence - self.earned - (now - self.entered).max(0)).max(0)
    }
    fn earn(&mut self, seconds: Time) {
        self.earned = (self.earned + seconds).min(self.most_off());
    }
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Prison {
    inmates: BTreeMap<AccountId, Inmate>,
    /// Kilograms each block has dug, for the board over the tracks.
    board: BTreeMap<u8, i64>,
}

pub const BLOCKS: u8 = 3;

impl Prison {
    /// Take someone in, to the emptiest block. `sentence` comes from [`LawBook::arrest`]. Whoever is
    /// inside already stays in their block, and serves it on top of what they have left.
    pub fn admit(&mut self, who: AccountId, sentence: Time, now: Time) -> u8 {
        if let Some(i) = self.inmates.get_mut(&who) {
            let left = i.left(now);
            i.sentence = (left + sentence).clamp(SHORTEST_MINUTES * MINUTE, LONGEST_MINUTES * MINUTE);
            (i.entered, i.earned) = (now, 0);
            return i.block;
        }
        let block = (0..BLOCKS).min_by_key(|b| self.inmates.values().filter(|i| i.block == *b).count()).unwrap_or(0);
        let sentence = sentence.clamp(SHORTEST_MINUTES * MINUTE, LONGEST_MINUTES * MINUTE);
        self.inmates.insert(who, Inmate { block, entered: now, sentence, earned: 0, spare_grams: 0, next_chore: now });
        block
    }

    /// More to serve, for breaking the rules inside.
    pub fn add(&mut self, who: AccountId, seconds: Time, now: Time) {
        if let Some(i) = self.inmates.get_mut(&who) {
            i.sentence += seconds.min(LONGEST_MINUTES * MINUTE - i.left(now)).max(0);
        }
    }

    /// When this sentence began.
    pub fn since(&self, who: AccountId) -> Option<Time> {
        self.inmates.get(&who).map(|i| i.entered)
    }

    /// Seconds still to serve, or `None` for a free person.
    pub fn left(&self, who: AccountId, now: Time) -> Option<Time> {
        self.inmates.get(&who).map(|i| i.left(now))
    }

    pub fn block(&self, who: AccountId) -> Option<u8> {
        self.inmates.get(&who).map(|i| i.block)
    }

    /// Weigh what an inmate carries through the gate.
    pub fn weigh(&mut self, who: AccountId, grams: i64) -> Result<(), LawError> {
        if grams <= 0 || grams > MOST_CARRIED_KG * 1000 {
            return Err(LawError::BadAmount);
        }
        let i = self.inmates.get_mut(&who).ok_or(LawError::NotAPrisoner)?;
        let total = i.spare_grams + grams;
        let tens = total / 10_000;
        i.spare_grams = total % 10_000;
        i.earn(tens * DIG_SECONDS);
        let block = i.block;
        *self.board.entry(block).or_default() += grams;
        for (_, mate) in self.inmates.iter_mut().filter(|(w, m)| **w != who && m.block == block) {
            mate.earn(tens * BLOCK_SECONDS);
        }
        Ok(())
    }

    /// Grams dug by a block.
    pub fn board(&self, block: u8) -> i64 {
        self.board.get(&block).copied().unwrap_or(0)
    }

    /// A finished chore. One a minute at most.
    pub fn chore(&mut self, who: AccountId, chore: Chore, now: Time) -> Result<(), LawError> {
        let i = self.inmates.get_mut(&who).ok_or(LawError::NotAPrisoner)?;
        if now < i.next_chore {
            return Err(LawError::BadAmount);
        }
        i.next_chore = now + MINUTE;
        i.earn(chore.seconds());
        Ok(())
    }

    /// Trade favours: give another inmate some of the time you worked off.
    pub fn favour(&mut self, from: AccountId, to: AccountId, seconds: Time, now: Time) -> Result<(), LawError> {
        let gives = self.inmates.get(&from).ok_or(LawError::NotAPrisoner)?;
        let takes = self.inmates.get(&to).ok_or(LawError::NotAPrisoner)?;
        let fits = seconds > 0 && seconds <= gives.earned && takes.earned + seconds <= takes.most_off();
        if from == to || !fits || gives.left(now) == 0 {
            return Err(LawError::BadAmount);
        }
        self.inmates.get_mut(&from).expect("found above").earned -= seconds;
        self.inmates.get_mut(&to).expect("found above").earned += seconds;
        Ok(())
    }

    /// Open the gate for everyone whose time is up and who is `here` to walk out. Call on a timer.
    pub fn release(&mut self, now: Time, here: impl Fn(AccountId) -> bool) -> Vec<AccountId> {
        let out: Vec<_> = self.inmates.iter().filter(|(w, i)| i.left(now) == 0 && here(**w)).map(|(w, _)| *w).collect();
        out.iter().for_each(|w| {
            self.inmates.remove(w);
        });
        out
    }

    /// Lets someone go at once, with nothing left to serve. Returns whether they were inside.
    pub fn pardon(&mut self, who: AccountId) -> bool {
        self.inmates.remove(&who).is_some()
    }

    /// Found a way out. The time left waits for them, and more.
    pub fn escape(&mut self, who: AccountId, book: &mut LawBook, area: &str, now: Time) -> Result<(), LawError> {
        let i = self.inmates.remove(&who).ok_or(LawError::NotAPrisoner)?;
        let left = i.left(now);
        if left > 0 {
            book.broke_out(who, left, area, now);
        }
        Ok(())
    }
}
