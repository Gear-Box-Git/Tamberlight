//! Friends, who has blocked whom, and who may fly a friend's ship.

use crate::{Ctx, Notice, Social, SocialError};
use tl_core::{msg::Refusal, social::Asking, AccountId};
use tl_ledger::{Ledger, Outcome, Storage};
use tl_match::{Tie, Ties};

impl Social {
    pub fn people(&self) -> impl Iterator<Item = AccountId> + '_ {
        self.people.keys().copied()
    }
    pub fn friends(&self, a: AccountId, b: AccountId) -> bool {
        self.people.get(&a).is_some_and(|p| p.friends.contains(&b))
    }

    /// Remembers what someone is called now.
    pub fn named<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, name: &str) -> Result<(), SocialError> {
        if self.people.get(&who).is_some_and(|p| p.name == name) {
            return Ok(());
        }
        self.change_person(l, ctx, who, |p| p.name = name.into())
    }

    /// Asks to be friends, or says yes to someone who asked.
    pub fn befriend<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, who: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            if by == who || s.friends(by, who) {
                return Err(Refusal::Invalid);
            }
            if s.blocked(by, who) {
                return Err(Refusal::NotAllowed);
            }
            let most = s.rules.friend.most;
            let me = s.person_in(c, by);
            if me.friends.len() >= most {
                return Err(Refusal::NoSpace);
            }
            let yes = me.asked_by.remove(&who);
            if yes {
                me.friends.insert(who);
            }
            let them = s.person_in(c, who);
            if yes && them.friends.len() < most {
                them.friends.insert(by);
            } else if !yes && them.asked_by.len() < s.rules.friend.asking {
                if !them.asked_by.insert(by) {
                    return Ok(()); // asked before
                }
                c.notices.push(Notice::Asked { to: who, by, what: Asking::Friend });
            } else {
                return Err(Refusal::NoSpace);
            }
            c.notices.extend([by, who].map(|who| Notice::PersonChanged { who }));
            Ok(())
        })
    }

    /// Ends a friendship, says no to someone who asked, or takes back a question.
    pub fn unfriend<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, who: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            if s.part_ways(by, who, c) { Ok(()) } else { Err(Refusal::Gone) }
        })
    }

    fn part_ways(&self, a: AccountId, b: AccountId, c: &mut crate::Change) -> bool {
        let mut any = false;
        for (x, y) in [(a, b), (b, a)] {
            if !self.people.get(&x).is_some_and(|p| p.friends.contains(&y) || p.asked_by.contains(&y)) {
                continue;
            }
            let p = self.person_in(c, x);
            p.friends.remove(&y);
            p.asked_by.remove(&y);
            any = true;
        }
        if any {
            c.notices.extend([a, b].map(|who| Notice::PersonChanged { who }));
        }
        any
    }

    /// True if either has blocked the other.
    pub fn blocked(&self, a: AccountId, b: AccountId) -> bool {
        let has = |x, y| self.people.get(&x).is_some_and(|p| p.blocked.contains(&y));
        has(a, b) || has(b, a)
    }

    /// Blocking also ends a friendship, and withdraws whatever either has asked the other.
    pub fn block<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, who: AccountId, yes: bool) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            if by == who {
                return Err(Refusal::Invalid);
            }
            let p = s.person_in(c, by);
            if !yes {
                p.blocked.remove(&who);
            } else if p.blocked.len() >= s.rules.friend.blocked && !p.blocked.contains(&who) {
                return Err(Refusal::NoSpace);
            } else {
                p.blocked.insert(who);
                s.part_ways(by, who, c);
                for (id, p) in s.parties.iter().filter(|(_, p)| (p.leader == who && p.invited.contains_key(&by)) || (p.leader == by && p.invited.contains_key(&who))) {
                    let mut p = p.clone();
                    p.invited.remove(if p.leader == who { &by } else { &who });
                    c.parties.insert(*id, Some(p));
                    c.notices.push(Notice::PartyChanged { party: *id });
                    c.notices.push(Notice::PersonChanged { who });
                }
            }
            c.notices.push(Notice::PersonChanged { who: by });
            Ok(())
        })
    }

    /// Whether this person's party may fly their ships.
    pub fn lend<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, yes: bool) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            s.person_in(c, who).lends = yes;
            c.notices.push(Notice::PersonChanged { who });
            c.notices.extend(s.party_of(who).map(|(party, _)| Notice::PartyChanged { party }));
            Ok(())
        })
    }

    /// Whether `who` may sit down to fly a ship that `owner` owns.
    pub fn may_fly(&self, who: AccountId, owner: AccountId, now: u64) -> bool {
        let lent = || self.people.get(&owner).is_some_and(|p| p.lends) && self.party_of(owner).is_some_and(|(_, p)| p.has(who));
        who == owner || (lent() && self.may_take(who, owner, now))
    }

    fn change_person<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, f: impl FnOnce(&mut crate::Person)) -> Result<(), SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            f(s.person_in(c, who));
            Ok(())
        })
        .map(drop)
    }
}

/// So that groups and friends are put on the same shard, and the same copy of a crowded hall.
impl Ties for Social {
    fn tie(&self, a: AccountId, b: AccountId) -> Option<Tie> {
        if a != b && self.party_of(a).is_some() && self.crew_of(a).contains(&b) {
            Some(Tie::Group)
        } else if self.friends(a, b) {
            Some(Tie::Friend)
        } else if self.same_company(a, b) {
            Some(Tie::Company)
        } else {
            let met = |x, y| self.people.get(&x).and_then(|p| p.met.tie(y));
            met(a, b).into_iter().chain(met(b, a)).min()
        }
    }
    fn blocked(&self, a: AccountId, b: AccountId) -> bool {
        Social::blocked(self, a, b)
    }
    fn same_company(&self, a: AccountId, b: AccountId) -> bool {
        a != b && self.company_of(a).is_some_and(|(_, x)| x.members.contains_key(&b))
    }
}
