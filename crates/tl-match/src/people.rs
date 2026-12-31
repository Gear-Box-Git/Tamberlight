use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::AccountId;

/// What two people are to each other, closest first.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Tie {
    Group,
    Friend,
    Company,
    /// Worked, traded or fought together.
    Contact,
    /// Only been near.
    Seen,
}

impl Tie {
    pub const KINDS: usize = 5;
}

pub trait Ties {
    /// The closest tie there is. The same both ways round.
    fn tie(&self, a: AccountId, b: AccountId) -> Option<Tie>;
    /// Either has blocked the other.
    fn blocked(&self, a: AccountId, b: AccountId) -> bool;
    /// Also when a closer tie hides it.
    fn same_company(&self, a: AccountId, b: AccountId) -> bool {
        self.tie(a, b) == Some(Tie::Company)
    }
}

/// People one player has met, for the last two ties. Saved with the player.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Contacts {
    met: BTreeMap<AccountId, Met>,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
struct Met {
    worked: bool,
    last: u64,
}

impl Contacts {
    const MOST: usize = 200;

    pub fn seen(&mut self, who: AccountId, now: u64) {
        self.note(who, false, now);
    }
    pub fn worked_with(&mut self, who: AccountId, now: u64) {
        self.note(who, true, now);
    }
    pub fn tie(&self, who: AccountId) -> Option<Tie> {
        self.met.get(&who).map(|m| if m.worked { Tie::Contact } else { Tie::Seen })
    }

    /// Everyone worked with, latest first.
    pub fn worked(&self) -> Vec<AccountId> {
        let mut all: Vec<_> = self.met.iter().filter(|(_, m)| m.worked).map(|(w, m)| (std::cmp::Reverse(m.last), *w)).collect();
        all.sort_unstable();
        all.into_iter().map(|(_, w)| w).collect()
    }

    fn note(&mut self, who: AccountId, worked: bool, now: u64) {
        let m = self.met.entry(who).or_insert(Met { worked, last: now });
        (m.worked, m.last) = (m.worked || worked, m.last.max(now));
        if self.met.len() > Self::MOST {
            // People only seen go first, then whoever was met longest ago.
            let oldest = self.met.iter().min_by_key(|(_, m)| (m.worked, m.last)).map(|(w, _)| *w);
            oldest.and_then(|w| self.met.remove(&w));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn contacts_keep_the_ones_that_matter() {
        let mut c = Contacts::default();
        c.worked_with(AccountId(1), 5);
        c.seen(AccountId(1), 6);
        for i in 0..1000 {
            c.seen(AccountId(100 + i), 10 + i as u64);
        }
        assert_eq!(c.tie(AccountId(1)), Some(Tie::Contact));
        assert_eq!(c.tie(AccountId(1099)), Some(Tie::Seen));
        assert_eq!(c.tie(AccountId(100)), None);
        assert_eq!(c.met.len(), Contacts::MOST);
    }
}
