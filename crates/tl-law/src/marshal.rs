//! Player marshals: joining, shifts, ranks, and stops that need a reason the game can see.

use crate::book::{Arrest, LawBook, Relation};
use crate::{LawError, Level, Time, DAY, MINUTE};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::AccountId;
use tl_ledger::{Entry, Holder, MINT};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Rank {
    /// Flies a borrowed one-seat Stoat.
    Cadet,
    /// Crewed gunship.
    Officer,
    /// Leads boarding teams.
    Sergeant,
    /// May run a checkpoint.
    Captain,
}

impl Rank {
    /// The ships that are lent for a shift.
    pub fn ships(self) -> &'static [&'static str] {
        if self == Rank::Cadet { &["stoat"] } else { &["stoat", "mastiff"] }
    }

    /// Merit needed for each rank. An arrest that sticks earns 10, an answered call 2.
    fn for_merit(merit: u32) -> Self {
        match merit {
            0..=49 => Rank::Cadet,
            50..=149 => Rank::Officer,
            150..=399 => Rank::Sergeant,
            _ => Rank::Captain,
        }
    }
}

/// Why a marshal stopped someone. The server checks each against what really happened.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Cause {
    Wanted,
    /// A scan showed banned or stolen goods.
    ScanHit,
    /// Fitting a crime reported nearby in the last few minutes.
    FitsReport,
    /// Ran from an earlier stop.
    Fled,
    /// At a checkpoint, in a Crackdown or worse, run by a captain.
    Checkpoint,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Stop {
    pub at: Time,
    pub marshal: AccountId,
    pub who: AccountId,
    /// `None` is a stop without cause, which was refused and counts as a strike.
    pub cause: Option<Cause>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Badge {
    merit: u32,
    strikes: u32,
    on_shift: bool,
    /// The day number and paid minutes in it.
    day: i64,
    minutes: i64,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct MarshalOffice {
    badges: BTreeMap<AccountId, Badge>,
    stops: Vec<Stop>,
}

/// Stops kept on record.
const STOPS_KEPT: Time = 30 * DAY;

impl MarshalOffice {
    pub fn join(&mut self, who: AccountId, book: &mut LawBook, now: Time) -> Result<(), LawError> {
        if book.is_outlaw(who) || book.owed(who) > 0 || book.dismissed(who, now) {
            return Err(LawError::BadRecord);
        }
        self.badges.entry(who).or_insert(Badge { merit: 0, strikes: 0, on_shift: false, day: 0, minutes: 0 });
        book.badge(who, now);
        Ok(())
    }

    pub fn rank(&self, who: AccountId) -> Option<Rank> {
        self.badges.get(&who).map(|b| Rank::for_merit(b.merit))
    }

    pub fn badge_of(&self, who: AccountId) -> Option<&Badge> {
        self.badges.get(&who)
    }
    /// Someone has left for another world.
    pub fn moved_away(&mut self, who: AccountId) {
        self.badges.remove(&who);
    }
    /// A marshal came from another world, off duty.
    pub fn moved_in(&mut self, who: AccountId, badge: Badge) {
        self.badges.insert(who, Badge { on_shift: false, ..badge });
    }

    pub fn on_shift(&self, who: AccountId) -> bool {
        self.badges.get(&who).is_some_and(|b| b.on_shift)
    }

    pub fn set_shift(&mut self, who: AccountId, on: bool, book: &mut LawBook, now: Time) -> Result<(), LawError> {
        self.still_fit(who, book, now)?.on_shift = on;
        Ok(())
    }

    /// Marshals to call when an area is in Lockdown: everyone online with a badge.
    pub fn call_up(&self, online: &[AccountId], level: Level) -> Vec<AccountId> {
        if level != Level::Lockdown {
            return vec![];
        }
        online.iter().copied().filter(|w| self.badges.contains_key(w)).collect()
    }

    /// Everyone with a badge.
    pub fn marshals(&self) -> impl Iterator<Item = AccountId> + '_ {
        self.badges.keys().copied()
    }

    /// Pay for minutes of real patrol: the server counts only minutes in which the marshal passed a
    /// waypoint, scanned a ship or answered a call, so parking earns nothing.
    pub fn pay_shift(&mut self, who: AccountId, area: &str, active: i64, book: &mut LawBook, now: Time) -> Result<Vec<Entry>, LawError> {
        if active < 0 {
            return Err(LawError::BadAmount);
        }
        let percent = book.policing(area, now)?.map_or(0, |l| l.shift_percent);
        let m = book.spec().marshal.clone();
        let b = self.still_fit(who, book, now)?;
        if !b.on_shift {
            return Err(LawError::OffDuty);
        }
        if b.day != now.div_euclid(DAY) {
            (b.day, b.minutes) = (now.div_euclid(DAY), 0);
        }
        let minutes = active.min(m.most_minutes_a_day - b.minutes);
        b.minutes += minutes;
        Ok(mint(who, minutes * m.shift_minute * percent / 100))
    }

    /// Stop someone. Without a cause it is refused, noted and counted against the marshal.
    pub fn stop(&mut self, who: AccountId, target: AccountId, cause: Option<Cause>, area: &str, book: &mut LawBook, now: Time) -> Result<(), LawError> {
        let level = book.level(area, now)?;
        let rank = Rank::for_merit(self.still_fit(who, book, now)?.merit);
        if !self.on_shift(who) {
            return Err(LawError::OffDuty);
        }
        let cause = match cause {
            Some(Cause::Wanted) if !book.is_outlaw(target) => None,
            Some(Cause::Checkpoint) if level < Some(Level::Crackdown) => None,
            Some(Cause::Checkpoint) if rank < Rank::Captain => return Err(LawError::RankTooLow),
            c => c,
        };
        self.stops.retain(|s| now - s.at < STOPS_KEPT);
        self.stops.push(Stop { at: now, marshal: who, who: target, cause });
        if cause.is_none() {
            self.strike(who, book, now);
            return Err(LawError::NoCause);
        }
        Ok(())
    }

    /// Broke a rule: a stop without cause, or firing on someone with none. Three and the badge is gone.
    pub fn strike(&mut self, who: AccountId, book: &mut LawBook, now: Time) {
        let limit = book.spec().marshal.strikes;
        if let Some(b) = self.badges.get_mut(&who) {
            b.strikes += 1;
            if b.strikes >= limit {
                self.dismiss(who, book, now);
            }
        }
    }

    pub fn stops(&self) -> &[Stop] {
        &self.stops
    }

    /// Bring in an outlaw while on duty: the usual bounty, plus the marshal's bonus if it sticks.
    #[allow(clippy::too_many_arguments)]
    pub fn arrest(&mut self, who: AccountId, outlaw: AccountId, alive: bool, relation: Relation, area: &str, book: &mut LawBook, now: Time) -> Result<Arrest, LawError> {
        self.still_fit(who, book, now)?;
        if !self.on_shift(who) {
            return Err(LawError::OffDuty);
        }
        let mut a = book.arrest(who, outlaw, alive, relation, area, now)?;
        if alive && a.reward > 0 {
            let bonus = book.spec().marshal.arrest;
            a.reward += bonus;
            a.entries.extend(mint(who, bonus));
            self.badges.get_mut(&who).expect("checked above").merit += 10;
        }
        Ok(a)
    }

    /// Take in someone who has a sentence to serve but is no outlaw, such as a smuggler. There is no
    /// bounty on them, so it pays nothing, and it counts as much as an answered call.
    pub fn detain(&mut self, who: AccountId, on: AccountId, area: &str, book: &mut LawBook, now: Time) -> Result<Time, LawError> {
        self.still_fit(who, book, now)?;
        if !self.on_shift(who) {
            return Err(LawError::OffDuty);
        }
        if who == on {
            return Err(LawError::NotWanted);
        }
        let sentence = book.detain(on, area, now)?;
        self.answered_call(who);
        Ok(sentence)
    }

    pub fn answered_call(&mut self, who: AccountId) {
        if let Some(b) = self.badges.get_mut(&who).filter(|b| b.on_shift) {
            b.merit = b.merit.saturating_add(2);
        }
    }

    /// A marshal who has become wanted loses the badge the moment they try to use it.
    fn still_fit(&mut self, who: AccountId, book: &mut LawBook, now: Time) -> Result<&mut Badge, LawError> {
        if self.badges.contains_key(&who) && book.is_outlaw(who) {
            self.dismiss(who, book, now);
            return Err(LawError::BadRecord);
        }
        book.badge_if(self.badges.contains_key(&who), who, now);
        self.badges.get_mut(&who).ok_or(LawError::NotAMarshal)
    }

    fn dismiss(&mut self, who: AccountId, book: &mut LawBook, now: Time) {
        self.badges.remove(&who);
        book.dismiss(who, now);
    }
}

fn mint(who: AccountId, credits: i64) -> Vec<Entry> {
    if credits <= 0 {
        return vec![];
    }
    Entry::credits(Holder::wallet(MINT), Holder::wallet(who), credits).to_vec()
}

/// Minutes of a patrol in which something happened, from the times of each action.
pub fn active_minutes(actions: &[Time]) -> i64 {
    let mut m: Vec<_> = actions.iter().map(|t| t.div_euclid(MINUTE)).collect();
    m.sort_unstable();
    m.dedup();
    m.len() as i64
}
