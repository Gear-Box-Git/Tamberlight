//! Small groups who play together now. Several can link up under one leader for a big day out.

use crate::{Change, Ctx, Notice, Social, SocialError};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::{msg::Refusal, social::Asking, AccountId, Pose, TxId};
use tl_ledger::{derive_id, Ledger, Outcome, Storage};

/// A point everyone in the party sees. Each member has one.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Marker {
    pub at: Pose,
    pub label: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Party {
    pub leader: AccountId,
    /// In the order they joined, the leader included, with their share of the pay beside the others'.
    pub members: Vec<(AccountId, u16)>,
    /// Who was asked, and until when they can answer.
    pub invited: BTreeMap<AccountId, u64>,
    pub markers: BTreeMap<AccountId, Marker>,
    /// The party whose leader this one follows, for linked crews.
    pub follows: Option<u64>,
    /// Asked to follow that party, and until when they can answer.
    pub link_offer: Option<(u64, u64)>,
}

impl Party {
    pub fn has(&self, who: AccountId) -> bool {
        self.members.iter().any(|m| m.0 == who)
    }
    /// True if one person is left and nobody can still join them.
    fn over(&self, now: u64) -> bool {
        self.members.len() < 2 && self.invited.values().all(|until| *until <= now)
    }
}

impl Social {
    pub fn party(&self, id: u64) -> Option<&Party> {
        self.parties.get(&id)
    }
    /// Parties that wait for this person's answer.
    pub fn invites(&self, who: AccountId, now: u64) -> impl Iterator<Item = (u64, &Party)> + '_ {
        self.parties.iter().filter(move |(_, p)| p.invited.get(&who).is_some_and(|until| *until > now) && !self.has_blocked(who, p.leader)).map(|(id, p)| (*id, p))
    }
    pub fn parties(&self) -> impl Iterator<Item = (u64, &Party)> + '_ {
        self.parties.iter().map(|(id, p)| (*id, p))
    }
    pub fn party_of(&self, who: AccountId) -> Option<(u64, &Party)> {
        self.in_party.get(&who).and_then(|id| Some((*id, self.parties.get(id)?)))
    }
    /// Everyone in this party and all parties linked with it, for markers, voice and travelling together.
    pub fn crew_of(&self, who: AccountId) -> Vec<AccountId> {
        let Some((id, p)) = self.party_of(who) else { return vec![who] };
        self.crew(p.follows.unwrap_or(id))
    }
    fn crew(&self, head: u64) -> Vec<AccountId> {
        let linked = self.parties.iter().filter(|(id, p)| **id == head || p.follows == Some(head));
        linked.flat_map(|(_, p)| p.members.iter().map(|m| m.0)).collect()
    }

    /// Everyone but `leader` who should share the pay of a job the leader signs, with their weights,
    /// and the leader's own weight. A mentor never takes a part of their student's pay.
    pub fn pay_split(&self, leader: AccountId, now: u64) -> (u16, Vec<(AccountId, u16)>) {
        let Some((_, p)) = self.party_of(leader) else { return (1, Vec::new()) };
        let own = p.members.iter().find(|m| m.0 == leader).map_or(1, |m| m.1);
        let others = p.members.iter().filter(|m| m.0 != leader && self.may_take(m.0, leader, now)).copied();
        (own, others.collect())
    }

    /// Asks someone to join. Starts a party if there is none yet. Someone who has blocked `by` never
    /// hears of it, and `by` sees only that there is no answer.
    pub fn invite<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, who: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (id, mut p) = match s.party_of(by) {
                Some((id, p)) => (id, p.clone()),
                None => (ctx.id(), Party { leader: by, members: vec![(by, 1)], invited: BTreeMap::new(), markers: BTreeMap::new(), follows: None, link_offer: None }),
            };
            if p.leader != by {
                return Err(Refusal::NotAllowed);
            }
            if s.has_blocked(by, who) {
                return Err(Refusal::NotAllowed);
            }
            if by == who || p.has(who) {
                return Err(Refusal::Invalid);
            }
            p.invited.retain(|_, until| *until > ctx.now);
            if p.members.len() + p.invited.len() >= s.rules.party.most && !p.invited.contains_key(&who) {
                return Err(Refusal::NoSpace);
            }
            let quiet = p.invited.insert(who, ctx.now + s.rules.party.invite_seconds).is_some() || s.has_blocked(who, by);
            c.parties.insert(id, Some(p));
            // Asking again only gives them longer to answer.
            c.notices.push(if quiet { Notice::PartyChanged { party: id } } else { Notice::Asked { to: who, by, what: Asking::Party } });
            Ok(())
        })
    }

    /// Joins a party that asked. Leaves the old one.
    pub fn join<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, party: u64) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let mut p = s.parties.get(&party).cloned().ok_or(Refusal::Gone)?;
            if p.invited.remove(&who).is_none_or(|until| until <= ctx.now) {
                return Err(Refusal::Gone);
            }
            if p.members.len() >= s.rules.party.most || s.crew(p.follows.unwrap_or(party)).len() >= s.rules.party.crew {
                return Err(Refusal::NoSpace);
            }
            for (mate, _) in &p.members {
                s.unblocked(who, *mate)?;
            }
            s.quit(who, ctx.now, c);
            // Leaving may have ended the party this one followed.
            if let Some(Some(q)) = c.parties.get(&party) {
                p.follows = q.follows;
            }
            for (mate, _) in &p.members {
                s.person_in(c, who).met.worked_with(*mate, ctx.now);
                s.person_in(c, *mate).met.worked_with(who, ctx.now);
            }
            p.members.push((who, 1));
            c.parties.insert(party, Some(p));
            c.notices.push(Notice::PartyChanged { party });
            Ok(())
        })
    }

    pub fn refuse_party<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, party: u64) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let mut p = s.parties.get(&party).cloned().ok_or(Refusal::Gone)?;
            p.invited.remove(&who).ok_or(Refusal::Gone)?;
            c.notices.push(Notice::PersonChanged { who });
            if p.over(ctx.now) {
                s.end_party(party, c);
            } else {
                c.parties.insert(party, Some(p));
                c.notices.push(Notice::PartyChanged { party });
            }
            Ok(())
        })
    }

    pub fn leave_party<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| if s.quit(who, ctx.now, c) { Ok(()) } else { Err(Refusal::Gone) })
    }

    /// The leader sends someone away.
    pub fn kick<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, leader: AccountId, who: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (_, p) = s.led_by(leader)?;
            if who == leader || !p.has(who) {
                return Err(Refusal::Invalid);
            }
            s.quit(who, ctx.now, c);
            Ok(())
        })
    }

    pub fn hand_over<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, leader: AccountId, to: AccountId) -> Result<Outcome, SocialError> {
        self.change_party(l, ctx, leader, |p| {
            if !p.has(to) {
                return Err(Refusal::Invalid);
            }
            p.leader = to;
            Ok(())
        })
    }

    /// Sets how pay is split from the next job on: all 1 is even, anything else is by role.
    pub fn set_split<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, leader: AccountId, weights: &[(AccountId, u16)]) -> Result<Outcome, SocialError> {
        self.change_party(l, ctx, leader, |p| {
            let fine = weights.len() == p.members.len() && weights.iter().all(|w| (1..=1000).contains(&w.1)) && p.members.iter().all(|m| weights.iter().any(|w| w.0 == m.0));
            if !fine {
                return Err(Refusal::Invalid);
            }
            for m in &mut p.members {
                m.1 = weights.iter().find(|w| w.0 == m.0).map_or(1, |w| w.1);
            }
            Ok(())
        })
    }

    /// Sets this member's marker, or takes it away.
    pub fn mark<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, marker: Option<Marker>) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (party, p) = s.party_of(who).ok_or(Refusal::Gone)?;
            let mut p = p.clone();
            match marker {
                Some(m) if m.label.chars().count() <= 32 && m.at.pos.is_finite() && m.at.rot.is_finite() => drop(p.markers.insert(who, m)),
                Some(_) => return Err(Refusal::Invalid),
                None => drop(p.markers.remove(&who)),
            }
            c.parties.insert(party, Some(p));
            c.notices.push(Notice::PartyChanged { party });
            Ok(())
        })
    }

    /// Asks another party's leader to link up and follow this one.
    pub fn offer_link<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, leader: AccountId, other: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (id, p) = s.led_by(leader)?;
            s.unblocked(leader, other)?;
            let (theirs, q) = s.party_of(other).ok_or(Refusal::Gone)?;
            if theirs == id || p.follows.is_some() || s.parties.values().any(|x| x.follows == Some(theirs)) {
                return Err(Refusal::Invalid);
            }
            s.unblocked(leader, q.leader)?;
            if q.link_offer.is_none_or(|o| o.0 != id || o.1 <= ctx.now) {
                c.notices.push(Notice::Asked { to: q.leader, by: leader, what: Asking::Link });
            }
            let q = Party { link_offer: Some((id, ctx.now + s.rules.party.invite_seconds)), ..q.clone() };
            c.parties.insert(theirs, Some(q));
            Ok(())
        })
    }

    pub fn accept_link<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, leader: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (id, p) = s.led_by(leader)?;
            let head = p.link_offer.filter(|o| o.1 > ctx.now).map(|o| o.0).ok_or(Refusal::Gone)?;
            // The other party may have changed since it asked.
            if s.parties.get(&head).is_none_or(|h| h.follows.is_some() || s.blocked(leader, h.leader)) || s.parties.values().any(|x| x.follows == Some(id)) {
                return Err(Refusal::Gone);
            }
            if s.crew(head).len() + p.members.len() > s.rules.party.crew {
                return Err(Refusal::NoSpace);
            }
            c.parties.insert(id, Some(Party { follows: Some(head), link_offer: None, ..p.clone() }));
            c.notices.extend([Notice::PartyChanged { party: id }, Notice::PartyChanged { party: head }]);
            Ok(())
        })
    }

    pub fn refuse_link<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, leader: AccountId) -> Result<Outcome, SocialError> {
        self.change_party(l, ctx, leader, |p| p.link_offer.take().map(drop).ok_or(Refusal::Gone))
    }

    /// A linked party goes its own way again: the leader's own, or `follower`, one that follows it.
    pub fn unlink<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, leader: AccountId, follower: Option<u64>) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (mine, _) = s.led_by(leader)?;
            let id = follower.unwrap_or(mine);
            let p = s.parties.get(&id).ok_or(Refusal::Gone)?;
            let head = p.follows.filter(|head| follower.is_none() || *head == mine).ok_or(Refusal::Gone)?;
            c.parties.insert(id, Some(Party { follows: None, ..p.clone() }));
            c.notices.extend([Notice::PartyChanged { party: id }, Notice::PartyChanged { party: head }]);
            Ok(())
        })
    }

    fn change_party<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, leader: AccountId, f: impl FnOnce(&mut Party) -> Result<(), Refusal>) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (party, p) = s.led_by(leader)?;
            let mut p = p.clone();
            f(&mut p)?;
            c.parties.insert(party, Some(p));
            c.notices.push(Notice::PartyChanged { party });
            Ok(())
        })
    }

    fn led_by(&self, who: AccountId) -> Result<(u64, &Party), Refusal> {
        let (id, p) = self.party_of(who).ok_or(Refusal::Gone)?;
        if p.leader == who { Ok((id, p)) } else { Err(Refusal::NotAllowed) }
    }

    /// Takes someone out of their party. The longest-standing member leads next, and a party of one
    /// with nobody invited ends.
    pub(crate) fn quit(&self, who: AccountId, now: u64, c: &mut Change) -> bool {
        let Some((party, p)) = self.party_of(who) else { return false };
        let mut p = p.clone();
        p.members.retain(|m| m.0 != who);
        c.notices.push(Notice::PersonChanged { who });
        p.markers.remove(&who);
        if p.members.is_empty() || p.over(now) {
            self.end_party(party, c);
        } else {
            if p.leader == who {
                p.leader = p.members[0].0;
            }
            c.parties.insert(party, Some(p));
            c.notices.push(Notice::PartyChanged { party });
        }
        true
    }

    fn end_party(&self, party: u64, c: &mut Change) {
        c.parties.insert(party, None);
        let there = self.parties.get(&party).into_iter().flat_map(|p| p.members.iter().map(|m| &m.0).chain(p.invited.keys()));
        c.notices.extend(there.map(|who| Notice::PersonChanged { who: *who }));
        for (id, q) in self.parties.iter().filter(|(_, q)| q.follows == Some(party)) {
            c.parties.insert(*id, Some(Party { follows: None, ..q.clone() }));
            c.notices.push(Notice::PartyChanged { party: *id });
        }
        if let Some(head) = self.parties.get(&party).and_then(|p| p.follows) {
            c.notices.push(Notice::PartyChanged { party: head });
        }
    }

    /// Takes away invitations and offers that have lapsed, and ends parties of one that nobody can still join.
    pub(crate) fn update_parties<S: Storage>(&mut self, l: &mut Ledger<S>, now: u64) -> Result<(), SocialError> {
        let over: Vec<u64> = self.parties.iter().filter(|(_, p)| p.over(now)).map(|(id, _)| *id).collect();
        for party in over {
            self.act(l, TxId(derive_id("party.end", &[party.into()])), |s, _, c| {
                s.end_party(party, c);
                Ok(())
            })?;
        }
        // Nothing depends on whether these are gone from the save, so it goes with the next change.
        for (id, p) in &mut self.parties {
            let lapsed: Vec<_> = p.invited.iter().filter(|(_, until)| **until <= now).map(|(who, _)| *who).collect();
            p.invited.retain(|_, until| *until > now);
            self.notices.extend(lapsed.into_iter().map(|who| Notice::PersonChanged { who }));
            if p.link_offer.take_if(|o| o.1 <= now).is_some() {
                self.notices.push(Notice::PartyChanged { party: *id });
            }
        }
        for x in self.companies.values_mut() {
            let lapsed: Vec<_> = x.invited.iter().filter(|(_, i)| i.until <= now).map(|(who, _)| *who).collect();
            x.invited.retain(|_, i| i.until > now);
            self.notices.extend(lapsed.into_iter().map(|who| Notice::PersonChanged { who }));
        }
        Ok(())
    }
}
