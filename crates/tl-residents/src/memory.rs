//! What each named character remembers about each player.
//!
//! This decides tone and wording only. Which jobs and shops open is the trust system's business.

use crate::{Character, Deed, Line};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// Opinion runs from here below zero to the same above it.
pub const OPINION_LIMIT: i32 = 10;
const WARM_FROM: i32 = 3;
const COLD_FROM: i32 = -3;
/// Oldest deeds are forgotten past this many. The opinion they caused stays.
const DEEDS_KEPT: usize = 16;
/// Somebody brings the same deed up again after this many days.
const RETELL_DAYS: u32 = 14;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Remembered {
    pub deed: Deed,
    pub day: u32,
    /// Identifies the event, so a repeated report counts once.
    pub source: u128,
    pub last_told: Option<u32>,
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Acquaintance {
    pub opinion: i32,
    pub meetings: u32,
    /// Oldest first.
    pub deeds: Vec<Remembered>,
}

/// Every pair of player and character that have something between them. Save this whole.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Memories {
    /// Player account number, then character id.
    known: BTreeMap<u128, BTreeMap<String, Acquaintance>>,
}

impl Memories {
    pub fn of(&self, player: u128, who: &str) -> Option<&Acquaintance> {
        self.known.get(&player)?.get(who)
    }

    fn entry(&mut self, player: u128, who: &str) -> &mut Acquaintance {
        self.known.entry(player).or_default().entry(who.to_owned()).or_default()
    }

    /// Returns false if this event was already known.
    pub fn remember(&mut self, player: u128, who: &Character, deed: Deed, day: u32, source: u128) -> bool {
        let known = self.entry(player, &who.id);
        if known.deeds.iter().any(|d| d.source == source && d.deed == deed) {
            return false;
        }
        known.opinion = clamp(known.opinion + who.opinion_of(deed));
        known.deeds.push(Remembered { deed, day, source, last_told: None });
        if known.deeds.len() > DEEDS_KEPT {
            known.deeds.remove(0);
        }
        true
    }

    /// Moves an opinion without a deed behind it, as story choices do.
    pub fn shift_opinion(&mut self, player: u128, who: &str, by: i32) {
        let known = self.entry(player, who);
        known.opinion = clamp(known.opinion.saturating_add(by));
    }

    /// What somebody says when you walk up. Deeds come first, newest first, each told once and
    /// then not again for a while. Otherwise the greeting suits their opinion of you.
    pub fn greeting<'a>(&mut self, player: u128, who: &'a Character, day: u32) -> &'a Line {
        let known = self.entry(player, &who.id);
        known.meetings = known.meetings.wrapping_add(1);
        for memory in known.deeds.iter_mut().rev() {
            let ready = memory.last_told.is_none_or(|told| day.saturating_sub(told) >= RETELL_DAYS);
            if let (true, Some(line)) = (ready, who.recall_line(memory.deed)) {
                let deed = memory.deed;
                // Two crashes make one story, not the same sentence twice running.
                for same in known.deeds.iter_mut().filter(|d| d.deed == deed) {
                    same.last_told = Some(day);
                }
                return line;
            }
        }
        let choices = if known.opinion >= WARM_FROM {
            &who.warm
        } else if known.opinion <= COLD_FROM {
            &who.cold
        } else {
            &who.greet
        };
        &choices[(known.meetings as usize - 1) % choices.len()]
    }

    /// For when a player deletes their account.
    pub fn forget_player(&mut self, player: u128) {
        self.known.remove(&player);
    }
}

fn clamp(opinion: i32) -> i32 {
    opinion.clamp(-OPINION_LIMIT, OPINION_LIMIT)
}
