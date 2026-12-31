//! Which server, or shard, each player goes to, and which copy of a crowded hall.
//!
//! No network and no storage: [`Shards`] is told who is where, and answers. Whoever runs several
//! servers asks it before letting anyone in. A server on its own does not need it.
//!
//! * A group goes together or not at all.
//! * People are put with their group first, then friends, company, past contacts, and people they
//!   have only seen. Blocked people are kept apart while there is anywhere else to go.
//! * Nobody gets away from a fight, stolen cargo or a bounty by changing shard or leaving and
//!   coming back: see [`Why`].

mod halls;
mod people;

pub use halls::Halls;
pub use people::{Contacts, Tie, Ties};

use std::collections::{BTreeMap, BTreeSet};
use tl_core::AccountId;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct ShardId(pub u32);

/// What keeps someone on the shard they are on.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Why {
    Fighting,
    StolenCargo,
    Bounty,
}

/// What the rest of the game knows about people. Times are Unix seconds.
pub trait Standing: Ties {
    /// Asked afresh each time, also about people who are offline.
    fn held(&self, who: AccountId, now: u64) -> Option<Why>;
    /// Whether this is a moment to be moved: not flying, falling, trading or mid-conversation.
    fn settled(&self, who: AccountId) -> bool;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Refused {
    /// Someone in the group has to stay on, or go back to, a shard that cannot take them all.
    Held { who: AccountId, why: Why, shard: ShardId },
    /// Not now, but soon.
    Unsettled { who: AccountId },
    /// No shard has room, so start another.
    Full,
    NoSuchShard,
    /// Someone there has blocked someone here, or the other way round.
    Blocked,
}

/// Where someone goes when their leader calls the group together.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Call {
    Here,
    Move,
    Wait(Refused),
}

#[derive(Clone, Copy, Debug)]
pub struct Limits {
    pub players: usize,
    /// Places that only people with a group or friends there may take, so that friends can still join.
    pub spare: usize,
    /// Places never filled by people who are all in one company, so that strangers still meet.
    pub strangers: usize,
    /// How far past `players` someone who must come back to this shard may take it.
    pub over: usize,
    /// Seconds a place is kept for whoever drops out.
    pub keep: u64,
}

impl Default for Limits {
    fn default() -> Self {
        Self { players: 500, spare: 50, strangers: 100, over: 10, keep: 300 }
    }
}

#[derive(Default)]
struct Shard {
    here: BTreeSet<AccountId>,
    /// Places kept for people who dropped out, and until when.
    kept: BTreeMap<AccountId, u64>,
    closing: bool,
}

pub struct Shards {
    limits: Limits,
    shards: BTreeMap<ShardId, Shard>,
    /// The shard each person was last on. This is what a hold sends them back to.
    last: BTreeMap<AccountId, ShardId>,
}

impl Shards {
    pub fn new(limits: Limits) -> Self {
        Self { limits, shards: BTreeMap::new(), last: BTreeMap::new() }
    }

    pub fn open(&mut self, id: ShardId) {
        self.shards.entry(id).or_default().closing = false;
    }

    /// Lets nobody new in. Those there stay, and those held there may return.
    pub fn closing(&mut self, id: ShardId) {
        if let Some(s) = self.shards.get_mut(&id) {
            s.closing = true;
        }
    }

    /// The shard is gone, so nobody can be sent back to it.
    pub fn closed(&mut self, id: ShardId) {
        self.shards.remove(&id);
        self.last.retain(|_, s| *s != id);
    }

    pub fn shard_of(&self, who: AccountId) -> Option<ShardId> {
        self.last.get(&who).copied().filter(|s| self.shards.get(s).is_some_and(|s| s.here.contains(&who)))
    }

    pub fn players(&self, id: ShardId) -> usize {
        self.shards.get(&id).map_or(0, |s| s.here.len())
    }

    /// Someone's connection ended. Their place is kept a while.
    pub fn left(&mut self, who: AccountId, now: u64) {
        let Some(id) = self.shard_of(who) else { return };
        if let Some(s) = self.shards.get_mut(&id) {
            s.here.remove(&who);
            s.kept.insert(who, now + self.limits.keep);
        }
    }

    /// Someone left on purpose, so their place is free at once.
    pub fn quit(&mut self, who: AccountId) {
        if let Some(s) = self.shard_of(who).and_then(|id| self.shards.get_mut(&id)) {
            s.here.remove(&who);
        }
    }

    /// Gives up the place kept the longest here, for someone new.
    pub fn let_go(&mut self, id: ShardId) {
        let Some(s) = self.shards.get_mut(&id) else { return };
        if let Some(who) = s.kept.iter().min_by_key(|(_, until)| **until).map(|(who, _)| *who) {
            s.kept.remove(&who);
        }
    }

    /// Where someone was, as far as the books tell. After a restart this is what a hold goes by.
    pub fn was_on(&mut self, who: AccountId, id: ShardId) {
        self.last.entry(who).or_insert(id);
    }

    /// Forgets places kept too long, and where people were who nothing holds there. Every minute
    /// or so is enough.
    pub fn tidy(&mut self, people: &impl Standing, now: u64) {
        for s in self.shards.values_mut() {
            s.kept.retain(|_, until| *until > now);
        }
        let shards = &self.shards;
        self.last.retain(|who, id| {
            shards.get(id).is_some_and(|s| s.here.contains(who) || s.kept.contains_key(who)) || people.held(*who, now).is_some()
        });
    }

    /// Finds a shard for people who are offline, all of whom want to be together, and puts them
    /// there. Someone alone is a group of one.
    pub fn place(&mut self, group: &[AccountId], people: &impl Standing, now: u64) -> Result<ShardId, Refused> {
        let to = self.find(group, people, now)?;
        self.put(group, to);
        Ok(to)
    }

    /// Someone is on this shard, whatever was decided: their ship could not be moved, say.
    pub fn stay(&mut self, who: AccountId, on: ShardId) {
        self.put(&[who], on);
    }

    /// Moves someone who is playing to a shard of their choice.
    pub fn switch(&mut self, who: AccountId, to: ShardId, people: &impl Standing, now: u64) -> Result<(), Refused> {
        let target = self.shards.get(&to).ok_or(Refused::NoSuchShard)?;
        if target.here.contains(&who) {
            return Ok(());
        }
        self.free(who, to, people, now)?;
        if !people.settled(who) {
            return Err(Refused::Unsettled { who });
        }
        if target.here.iter().any(|o| people.blocked(who, *o)) {
            return Err(Refused::Blocked);
        }
        if !self.fits(target, &[who], people, now) {
            return Err(Refused::Full);
        }
        self.put(&[who], to);
        Ok(())
    }

    /// The leader's one button. Everyone who can move goes to the leader. If the leader's shard
    /// has no room, or holds nobody while another holds one of them, all go where all fit.
    /// Whoever has to wait is told why, and pressing again later moves them.
    pub fn reunite(&mut self, leader: AccountId, group: &[AccountId], people: &impl Standing, now: u64) -> (Option<ShardId>, Vec<(AccountId, Call)>) {
        let mut all: Vec<_> = group.iter().copied().chain([leader]).collect();
        all.sort_unstable();
        all.dedup();
        let home = self.shard_of(leader);
        let away = |id: ShardId| -> Vec<_> { all.iter().copied().filter(|who| self.shard_of(*who) != Some(id)).collect() };
        let suits = |id: ShardId| self.shards.get(&id).is_some_and(|s| self.fits(s, &away(id), people, now));
        let to = match self.bound(&all, people, now) {
            // A held leader stays. Otherwise go to whoever cannot come.
            Some((_, _, shard)) if people.held(leader, now).is_none() && suits(shard) => Some(shard),
            _ if people.held(leader, now).is_some() => home,
            _ => home.filter(|h| suits(*h)).or_else(|| self.best(&all, people, now)),
        };
        let Some(to) = to else {
            return (None, all.into_iter().map(|w| (w, Call::Wait(Refused::Full))).collect());
        };
        let mut calls = Vec::new();
        for who in all {
            let call = if self.shard_of(who) == Some(to) {
                Call::Here
            } else if let Err(e) = self.free(who, to, people, now) {
                Call::Wait(e)
            } else if !people.settled(who) {
                Call::Wait(Refused::Unsettled { who })
            } else if !self.shards.get(&to).is_some_and(|s| self.fits(s, &[who], people, now)) {
                Call::Wait(Refused::Full)
            } else {
                self.put(&[who], to);
                Call::Move
            };
            calls.push((who, call));
        }
        (Some(to), calls)
    }

    /// Fails if something keeps this person from being on `to`.
    fn free(&self, who: AccountId, to: ShardId, people: &impl Standing, now: u64) -> Result<(), Refused> {
        match self.bound(&[who], people, now) {
            Some((who, why, shard)) if shard != to => Err(Refused::Held { who, why, shard }),
            _ => Ok(()),
        }
    }

    /// The first of these who is held, and where.
    fn bound(&self, group: &[AccountId], people: &impl Standing, now: u64) -> Option<(AccountId, Why, ShardId)> {
        group.iter().find_map(|who| Some((*who, people.held(*who, now)?, *self.last.get(who)?)))
    }

    fn find(&self, group: &[AccountId], people: &impl Standing, now: u64) -> Result<ShardId, Refused> {
        if let Some((who, why, shard)) = self.bound(group, people, now) {
            let held = Refused::Held { who, why, shard };
            for other in group {
                self.free(*other, shard, people, now)?;
            }
            let s = self.shards.get(&shard).ok_or(held)?;
            let alone = group.len() == 1 && s.here.len() < self.limits.players + self.limits.over;
            return if alone || self.fits(s, group, people, now) { Ok(shard) } else { Err(held) };
        }
        // Whoever dropped out a moment ago goes back, whatever else has filled up or opened.
        let back = self.shards.iter().find(|(_, s)| group.iter().all(|w| s.kept.get(w).is_some_and(|until| *until > now)));
        if let Some((id, _)) = back {
            return Ok(*id);
        }
        self.best(group, people, now).ok_or(Refused::Full)
    }

    fn best(&self, group: &[AccountId], people: &impl Standing, now: u64) -> Option<ShardId> {
        let open = self.shards.iter().filter(|(_, s)| self.fits(s, group, people, now));
        let scored = open.map(|(id, s)| {
            let mut ties = [0usize; Tie::KINDS];
            let mut blocked = 0;
            for (a, b) in pairs(group, s) {
                blocked += usize::from(people.blocked(a, b));
                if let Some(t) = people.tie(a, b) {
                    ties[t as usize] += 1;
                }
            }
            // Then the busiest, so that nobody starts out in an empty system.
            ((std::cmp::Reverse(blocked), ties, s.here.len(), std::cmp::Reverse(*id)), *id)
        });
        scored.max().map(|(_, id)| id)
    }

    fn fits(&self, s: &Shard, group: &[AccountId], people: &impl Standing, now: u64) -> bool {
        let kept = s.kept.iter().filter(|(who, until)| **until > now && !group.contains(who)).count();
        let after = s.here.len() + kept + group.iter().filter(|w| !s.here.contains(w)).count();
        let l = &self.limits;
        if s.closing || after > l.players {
            return false;
        }
        let (crowded, near) = (after + l.spare > l.players, after + l.strangers > l.players);
        if !crowded && !near {
            return true;
        }
        let close = pairs(group, s).any(|(a, b)| people.tie(a, b).is_some_and(|t| t <= Tie::Friend));
        let mates = group.first().map_or(0, |a| s.here.iter().filter(|b| people.same_company(*a, **b)).count());
        close || (!crowded && mates + group.len() + l.strangers <= l.players)
    }

    fn put(&mut self, group: &[AccountId], to: ShardId) {
        for who in group {
            if let Some(old) = self.last.insert(*who, to).and_then(|id| self.shards.get_mut(&id)) {
                old.here.remove(who);
                old.kept.remove(who);
            }
            if let Some(s) = self.shards.get_mut(&to) {
                s.here.insert(*who);
            }
        }
    }
}

fn pairs<'a>(group: &'a [AccountId], s: &'a Shard) -> impl Iterator<Item = (AccountId, AccountId)> + 'a {
    group.iter().flat_map(move |a| s.here.iter().filter(move |b| !group.contains(b)).map(move |b| (*a, *b)))
}
