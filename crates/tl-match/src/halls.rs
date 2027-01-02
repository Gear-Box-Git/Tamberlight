use crate::Ties;
use std::collections::BTreeSet;
use tl_core::AccountId;

/// Copies of one indoor place. The first holds everyone until it is full; then another opens.
/// Copies that empty are used again, and no numbers move.
pub struct Halls {
    most: usize,
    copies: Vec<BTreeSet<AccountId>>,
}

impl Halls {
    /// `most` is how many one copy holds, about 100.
    pub fn new(most: usize) -> Self {
        Self { most, copies: Vec::new() }
    }

    pub fn copy_of(&self, who: AccountId) -> Option<usize> {
        self.copies.iter().position(|c| c.contains(&who))
    }

    pub fn players(&self, copy: usize) -> usize {
        self.copies.get(copy).map_or(0, |c| c.len())
    }

    /// Lets in people who came together, and says which copy they are in. They are never split:
    /// if one of them is inside already, the rest follow, or if that copy is full all move to one
    /// with room. A group larger than a copy gets one to itself.
    pub fn enter(&mut self, group: &[AccountId], ties: &impl Ties) -> usize {
        let to = self.choose(group, ties);
        self.put(to, group);
        to
    }

    /// Where [`Halls::enter`] would put them.
    pub fn choose(&self, group: &[AccountId], ties: &impl Ties) -> usize {
        let room = |c: &BTreeSet<AccountId>| c.len() + group.iter().filter(|w| !c.contains(w)).count() <= self.most;
        let score = |c: &BTreeSet<AccountId>| {
            let mut n = [0usize; crate::Tie::KINDS];
            let mut blocked = 0;
            for (a, b) in group.iter().flat_map(|a| c.iter().filter(|b| !group.contains(b)).map(move |b| (*a, *b))) {
                blocked += usize::from(ties.blocked(a, b));
                if let Some(t) = ties.tie(a, b) {
                    n[t as usize] += 1;
                }
            }
            (group.iter().filter(|w| c.contains(w)).count(), std::cmp::Reverse(blocked), n, c.len())
        };
        let open = self.copies.iter().enumerate().filter(|(_, c)| room(c));
        let best = open.max_by_key(|(i, c)| (score(c), std::cmp::Reverse(*i))).map(|(i, _)| i);
        best.or_else(|| self.copies.iter().position(|c| c.is_empty())).unwrap_or(self.copies.len())
    }

    /// Into this copy, whether or not there is room.
    pub fn put(&mut self, to: usize, group: &[AccountId]) {
        while self.copies.len() <= to {
            self.copies.push(BTreeSet::new());
        }
        group.iter().for_each(|w| self.leave(*w));
        self.copies[to].extend(group);
    }

    pub fn leave(&mut self, who: AccountId) {
        for c in &mut self.copies {
            c.remove(&who);
        }
    }
}
