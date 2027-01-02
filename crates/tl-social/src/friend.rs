//! Friends, who has blocked whom, and who may fly a friend's ship.

use crate::{Ctx, Notice, Social, SocialError};
use tl_core::{msg::Refusal, social::{Asking, Right}, AccountId};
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
            if s.has_blocked(by, who) {
                return Err(Refusal::NotAllowed);
            }
            if s.has_blocked(who, by) {
                return Ok(()); // as if they were asked and never answered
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

    pub fn has_blocked(&self, a: AccountId, b: AccountId) -> bool {
        self.people.get(&a).is_some_and(|p| p.blocked.contains(&b))
    }
    /// True if either has blocked the other.
    pub fn blocked(&self, a: AccountId, b: AccountId) -> bool {
        self.has_blocked(a, b) || self.has_blocked(b, a)
    }
    /// `by` can lift their own block. One by the other looks as if `who` were not there, so that nobody
    /// learns from a refusal who has blocked them.
    pub(crate) fn unblocked(&self, by: AccountId, who: AccountId) -> Result<(), Refusal> {
        match (self.has_blocked(by, who), self.has_blocked(who, by)) {
            (true, _) => Err(Refusal::NotAllowed),
            (_, true) => Err(Refusal::Gone),
            _ => Ok(()),
        }
    }

    /// Blocking also ends a friendship, withdraws whatever either has asked the other, and takes one of
    /// them out of a party they share: the other if `by` leads it, or else `by`.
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
                s.break_off(by, who, ctx.now, c);
                s.withdraw_asks(by, who, c);
                if let Some((_, p)) = s.party_of(by).filter(|(_, p)| p.has(who)) {
                    s.quit(if p.leader == by { who } else { by }, ctx.now, c);
                }
            }
            c.notices.push(Notice::PersonChanged { who: by });
            Ok(())
        })
    }

    fn withdraw_asks(&self, a: AccountId, b: AccountId, c: &mut crate::Change) {
        let pair = |x: AccountId, y: AccountId| (x == a && y == b) || (x == b && y == a);
        for (id, p) in &self.parties {
            let mut q = p.clone();
            q.invited.retain(|who, _| !pair(p.leader, *who));
            q.link_offer = q.link_offer.filter(|o| self.parties.get(&o.0).is_none_or(|by| !pair(by.leader, p.leader)));
            if q != *p {
                c.notices.extend(p.invited.keys().map(|who| Notice::PersonChanged { who: *who }));
                c.notices.push(Notice::PartyChanged { party: *id });
                c.parties.insert(*id, Some(q));
            }
        }
        for (id, x) in &self.companies {
            if x.invited.iter().any(|(who, i)| pair(i.by, *who)) {
                let mut y = x.clone();
                y.invited.retain(|who, i| !pair(i.by, *who));
                c.notices.extend([a, b].map(|who| Notice::PersonChanged { who }));
                c.companies.insert(*id, Some(y));
            }
        }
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

    /// Whether `who` may sit down to fly a ship that `owner` owns, be that a person or a company.
    pub fn may_fly(&self, who: AccountId, owner: AccountId, now: u64) -> bool {
        if let Some((_, x)) = self.company_with(owner) {
            return x.may(who, Right::Use) && self.no_student(x, &[who], now).is_ok();
        }
        let lent = || self.people.get(&owner).is_some_and(|p| p.lends) && self.party_of(owner).is_some_and(|(_, p)| p.has(who));
        who == owner || (lent() && !self.blocked(who, owner) && self.may_take(who, owner, now))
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
