//! Wars that two companies agree to, with a goal, an end date and stakes the game holds. Members can
//! fire freely on each other only. Hitting anyone else is still a crime.

use crate::{company_account, good_key, Change, Ctx, Notice, Right, Social, SocialError};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use tl_core::{msg::Refusal, social::Asking, AccountId, ItemId, TxId};
use tl_ledger::{derive_id, Entry, Holder, Ledger, Outcome, Place, Storage};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Goal {
    /// Most minutes held by the end. The server scores a minute at a time.
    HoldPlace { site: String },
    /// Most kilograms of the other side's cargo sunk by the end.
    SinkCargo,
    /// First to keep the place without a break for this many hours.
    TakeStation { site: String, hours: u64 },
}

/// What one side puts up. A mining claim is an item too, so it can be staked like a ship.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Stake {
    pub credits: i64,
    pub items: Vec<ItemId>,
}

impl Stake {
    fn is_empty(&self) -> bool {
        self.credits == 0 && self.items.is_empty()
    }
}

/// What both sides sign.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Terms {
    pub goal: Goal,
    pub hours: u64,
    /// How many outsiders each side may hire.
    pub allies: usize,
    /// In the order of [`War::sides`].
    pub stakes: [Stake; 2],
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Side {
    pub company: u64,
    /// Hired outsiders, and for those who went home, until when they stay a target.
    pub allies: BTreeMap<AccountId, Option<u64>>,
    pub asked: BTreeSet<AccountId>,
    /// Members who left the company, and until when they stay a target.
    pub quit: BTreeMap<AccountId, u64>,
    pub score: u64,
    /// Where each staked thing stood, so that it goes back there.
    pub held: Vec<(ItemId, String)>,
    /// The same for what came out of a store, such as a ship that nobody had out.
    #[serde(default)]
    pub shelved: Vec<(ItemId, String)>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Phase {
    /// Waiting for this side, 0 or 1, to accept, change or refuse what `by` of the other side proposed.
    Offered { to: u8, by: AccountId, lapses: u64 },
    Signed { starts: u64, ends: u64 },
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct War {
    pub sides: [Side; 2],
    pub terms: Terms,
    pub phase: Phase,
    /// For `TakeStation`: which side has the place, and since when.
    pub holder: Option<(u8, u64)>,
    /// When that side was last seen there, once anyone has looked: it has not won by a time when nobody did.
    #[serde(default)]
    pub seen: Option<u64>,
}

impl War {
    fn side_of(&self, company: u64) -> Option<usize> {
        self.sides.iter().position(|s| s.company == company)
    }
    pub fn runs(&self, now: u64) -> bool {
        matches!(self.phase, Phase::Signed { starts, ends } if (starts..ends).contains(&now))
    }
    /// Signed, and the notice is over. Whoever leaves from now on stays a target.
    fn begun(&self, now: u64) -> bool {
        matches!(self.phase, Phase::Signed { starts, .. } if now >= starts)
    }
    /// The side that has kept the place for long enough.
    fn kept(&self, now: u64) -> Option<usize> {
        let (Goal::TakeStation { hours, .. }, Some((i, since)), Phase::Signed { ends, .. }) = (&self.terms.goal, self.holder, self.phase) else { return None };
        (self.seen.unwrap_or(now).min(now).min(ends) >= since + hours * 3600).then_some(usize::from(i))
    }
    pub fn signed(&self) -> bool {
        matches!(self.phase, Phase::Signed { .. })
    }
}

impl Side {
    /// Allies who can still be fired on, also those who went home. They fill the agreed places.
    fn hired(&self, now: u64) -> usize {
        self.allies.values().filter(|left| left.is_none_or(|until| now < until)).count()
    }
}

fn store(war: u64) -> Place {
    Place::Store(format!("war.{war}"))
}

impl Social {
    pub fn war(&self, id: u64) -> Option<&War> {
        self.wars.get(&id)
    }
    pub fn wars_of(&self, company: u64) -> impl Iterator<Item = (u64, &War)> + '_ {
        self.wars.iter().filter(move |(_, w)| w.side_of(company).is_some()).map(|(id, w)| (*id, w))
    }

    /// True if a running war lets these two fire on each other. Give this to the law as `at_war`.
    /// Someone who left stays a target for a day, but no longer than the war.
    pub fn may_fight(&self, a: AccountId, b: AccountId, now: u64) -> bool {
        self.wars.values().filter(|w| w.runs(now)).any(|w| {
            let on = |who, i: usize| self.stands(w, i, who, now);
            (on(a, 0) && on(b, 1)) || (on(a, 1) && on(b, 0))
        })
    }

    /// True if this person counts on side `i`, as a member, an ally or someone who has just left.
    fn stands(&self, w: &War, i: usize, who: AccountId, now: u64) -> bool {
        let s = &w.sides[i];
        s.allies.get(&who).is_some_and(|left| left.is_none_or(|until| now < until)) || s.quit.get(&who).is_some_and(|until| now < *until) || self.companies.get(&s.company).is_some_and(|c| c.members.contains_key(&who))
    }

    /// The side someone fights for, as a member or an ally. Not those who have left.
    pub fn fights_for(&self, w: &War, who: AccountId) -> Option<usize> {
        (0..2).find(|i| w.sides[*i].allies.get(&who) == Some(&None) || self.companies.get(&w.sides[*i].company).is_some_and(|c| c.members.contains_key(&who)))
    }
    /// The running wars that let these two fire on each other, and the side of the first in each.
    pub fn wars_between(&self, a: AccountId, b: AccountId, now: u64) -> impl Iterator<Item = (u64, &War, usize)> + '_ {
        self.wars.iter().filter(move |(_, w)| w.runs(now)).filter_map(move |(id, w)| {
            (0..2).find(|i| self.stands(w, *i, a, now) && self.stands(w, 1 - i, b, now)).map(|i| (*id, w, i))
        })
    }
    pub fn wars(&self) -> impl Iterator<Item = (u64, &War)> + '_ {
        self.wars.iter().map(|(id, w)| (*id, w))
    }

    pub(crate) fn at_war(&self, company: u64) -> bool {
        self.wars_of(company).any(|(_, w)| w.signed())
    }

    /// True if `who` may put up this stake for their company. Only the head can risk what it owns.
    pub fn may_stake(&self, company: u64, who: AccountId, stake: &Stake) -> bool {
        self.companies.get(&company).is_some_and(|x| x.may(who, Right::War) && (stake.is_empty() || x.head() == Some(who)))
    }

    /// Offers a war to another company. Nothing happens unless they sign. `terms.stakes[0]` is the
    /// offering side's.
    pub fn offer_war<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, against: u64, terms: Terms) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (mine, _) = s.company_of(by).ok_or(Refusal::Gone)?;
            if !s.may_stake(mine, by, &terms.stakes[0]) {
                return Err(Refusal::NotAllowed);
            }
            if against == mine || !s.companies.contains_key(&against) {
                return Err(Refusal::Invalid);
            }
            // One at a time between the same two.
            if s.wars_of(mine).any(|(_, w)| w.side_of(against).is_some()) {
                return Err(Refusal::Busy);
            }
            s.check_terms(&terms)?;
            let side = |company| Side { company, allies: BTreeMap::new(), asked: BTreeSet::new(), quit: BTreeMap::new(), score: 0, held: Vec::new(), shelved: Vec::new() };
            let phase = Phase::Offered { to: 1, by, lapses: ctx.now + s.rules.war.offer_hours * 3600 };
            c.wars.insert(ctx.id(), Some(War { sides: [side(mine), side(against)], terms, phase, holder: None, seen: None }));
            c.notices.push(Notice::WarChanged { war: ctx.id() });
            Ok(())
        })
    }

    fn check_terms(&self, t: &Terms) -> Result<(), Refusal> {
        let r = &self.rules.war;
        if t.stakes.iter().map(|s| s.items.len()).sum::<usize>() > 20 {
            return Err(Refusal::Invalid);
        }
        let items: Vec<_> = t.stakes.iter().flat_map(|s| &s.items).collect();
        let distinct = items.iter().enumerate().all(|(i, x)| !items[..i].contains(x));
        let goal = match &t.goal {
            Goal::TakeStation { site, hours } => good_key(site) && *hours > 0 && *hours < t.hours,
            Goal::HoldPlace { site } => good_key(site),
            Goal::SinkCargo => true,
        };
        let fine = goal && distinct && (r.shortest_hours..=r.longest_hours).contains(&t.hours) && t.allies <= r.most_allies && t.stakes.iter().all(|s| s.credits >= 0);
        if fine { Ok(()) } else { Err(Refusal::Invalid) }
    }

    /// Sends the offer back with other terms.
    pub fn change_terms<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, war: u64, terms: Terms) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (i, mut w) = s.asked(by, war, ctx.now)?;
            if !s.may_stake(w.sides[i].company, by, &terms.stakes[i]) {
                return Err(Refusal::NotAllowed);
            }
            s.check_terms(&terms)?;
            w.terms = terms;
            w.phase = Phase::Offered { to: 1 - i as u8, by, lapses: ctx.now + s.rules.war.offer_hours * 3600 };
            c.wars.insert(war, Some(w));
            c.notices.push(Notice::WarChanged { war });
            Ok(())
        })
    }

    /// Refuses an offer, or takes back one's own.
    pub fn refuse_war<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, war: u64) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (_, w) = s.speaks(by, war)?;
            if w.signed() {
                return Err(Refusal::NotAllowed);
            }
            c.wars.insert(war, None);
            c.notices.push(Notice::WarChanged { war });
            Ok(())
        })
    }

    /// Signs. Both stakes are locked now, or nothing happens. `expected` is what the signer read, so
    /// terms changed at the last moment are not signed by mistake.
    pub fn sign_war<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, war: u64, expected: &Terms) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, l, c| {
            let (mine, mut w) = s.asked(by, war, ctx.now)?;
            if w.terms != *expected {
                return Err(Refusal::Invalid);
            }
            let Phase::Offered { by: proposer, .. } = w.phase else { return Err(Refusal::Gone) };
            let sides = [0, 1].map(|i| &s.companies[&w.sides[i].company].members);
            for i in 0..2 {
                // The proposer may have lost their rank since.
                let (who, no) = if i == mine { (by, Refusal::NotAllowed) } else { (proposer, Refusal::Gone) };
                if !s.may_stake(w.sides[i].company, who, &w.terms.stakes[i]) {
                    return Err(no);
                }
                // A lost war must not carry a student's things to their mentor.
                if !w.terms.stakes[i].is_empty() && !s.may_all_take(|m| sides[1 - i].contains_key(&m), sides[i].keys(), ctx.now) {
                    return Err(Refusal::NotAllowed);
                }
                let account = company_account(w.sides[i].company);
                let stake = &w.terms.stakes[i];
                if l.credits(account) < stake.credits {
                    // What the other side has is theirs to tell.
                    return Err(if i == mine { Refusal::NotEnoughMoney } else { Refusal::Gone });
                }
                c.entries.extend(Entry::credits(Holder::wallet(account), Holder::new(account, Place::Escrow(war)), stake.credits));
                for item in stake.items.clone() {
                    let at = l.holder(item).filter(|h| h.owner == account).ok_or(Refusal::Gone)?;
                    if l.items_at(&Place::Ship(item)).next().is_some() {
                        return Err(Refusal::Busy);
                    }
                    // Parked or put away, and with nothing aboard that would go with it.
                    match &at.place {
                        Place::Site(site) => w.sides[i].held.push((item, site.clone())),
                        Place::Store(s) if !s.starts_with("war.") => w.sides[i].shelved.push((item, s.clone())),
                        _ => return Err(Refusal::Busy),
                    }
                    c.entries.extend(Entry::item(at.clone(), Holder::new(account, store(war)), item));
                    c.notices.push(Notice::ItemMoved { item });
                }
            }
            let starts = ctx.now + s.rules.war.notice_minutes * 60;
            w.phase = Phase::Signed { starts, ends: ctx.now + w.terms.hours * 3600 };
            c.wars.insert(war, Some(w));
            c.notices.push(Notice::WarChanged { war });
            Ok(())
        })
    }

    /// Gives up. The other side wins. Only the head can give a stake away.
    pub fn surrender<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, war: u64) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (i, w) = s.speaks(by, war)?;
            if !w.signed() {
                return Err(Refusal::Invalid);
            }
            if !s.may_stake(w.sides[i].company, by, &w.terms.stakes[i]) {
                return Err(Refusal::NotAllowed);
            }
            settle(war, &w, Some(1 - i), c);
            Ok(())
        })
    }

    /// Asks an outsider to fight for this side. Their pay is an ordinary contract.
    pub fn ask_ally<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, war: u64, who: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (i, mut w) = s.speaks(by, war)?;
            if !w.signed() || s.stands(&w, 0, who, ctx.now) || s.stands(&w, 1, who, ctx.now) {
                return Err(Refusal::Invalid);
            }
            if s.has_blocked(by, who) {
                return Err(Refusal::NotAllowed);
            }
            if w.sides[i].hired(ctx.now) >= w.terms.allies {
                return Err(Refusal::NoSpace);
            }
            w.sides[i].asked.insert(who);
            c.wars.insert(war, Some(w));
            c.notices.push(Notice::WarChanged { war });
            // Whoever blocked the asker hears nothing, and the asker not of that.
            if !s.has_blocked(who, by) {
                c.notices.push(Notice::Asked { to: who, by, what: Asking::War });
            }
            Ok(())
        })
    }

    /// An outsider joins the side of the company that asked.
    pub fn join_war<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, war: u64, company: u64) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let mut w = s.wars.get(&war).cloned().ok_or(Refusal::Gone)?;
            let i = w.side_of(company).ok_or(Refusal::Gone)?;
            if !w.sides[i].asked.remove(&who) {
                return Err(Refusal::Gone);
            }
            if s.stands(&w, 1 - i, who, ctx.now) {
                return Err(Refusal::Busy);
            }
            if w.sides[i].hired(ctx.now) >= w.terms.allies {
                return Err(Refusal::NoSpace);
            }
            w.sides[i].quit.remove(&who);
            w.sides[i].allies.insert(who, None);
            c.wars.insert(war, Some(w));
            c.notices.push(Notice::WarChanged { war });
            Ok(())
        })
    }

    /// An ally goes home, and stays a target for a while if the war has begun. Or someone who was asked says no.
    pub fn leave_war<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, war: u64) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let mut w = s.wars.get(&war).cloned().ok_or(Refusal::Gone)?;
            let begun = w.begun(ctx.now);
            let fights = w.sides.iter().any(|x| x.allies.get(&who).is_some_and(|left| left.is_none_or(|until| ctx.now < until)));
            if !fights && w.sides.iter().any(|x| x.asked.contains(&who)) {
                for x in &mut w.sides {
                    x.asked.remove(&who);
                }
                c.wars.insert(war, Some(w));
                c.notices.push(Notice::WarChanged { war });
                return Ok(());
            }
            let side = w.sides.iter_mut().find(|x| x.allies.get(&who) == Some(&None)).ok_or(Refusal::Gone)?;
            side.allies.remove(&who);
            if begun {
                side.allies.insert(who, Some(ctx.now + s.rules.war.quitter_hours * 3600));
            }
            c.wars.insert(war, Some(w));
            c.notices.push(Notice::WarChanged { war });
            Ok(())
        })
    }

    /// Someone left a company whose war has begun.
    pub(crate) fn quit_wars(&self, company: u64, who: AccountId, now: u64, c: &mut Change) {
        for (id, w) in self.wars_of(company).filter(|(_, w)| w.begun(now)) {
            let mut w = w.clone();
            if let Some(i) = w.side_of(company) {
                w.sides[i].quit.insert(who, now + self.rules.war.quitter_hours * 3600);
            }
            c.wars.insert(id, Some(w));
            c.notices.push(Notice::WarChanged { war: id });
        }
    }

    /// The server saw a side do something that counts: minutes held, or kilograms sunk.
    pub fn score_war<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, war: u64, company: u64, amount: u64) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let mut w = s.wars.get(&war).cloned().filter(|w| w.runs(ctx.now)).ok_or(Refusal::Gone)?;
            let i = w.side_of(company).ok_or(Refusal::Invalid)?;
            if matches!(w.terms.goal, Goal::TakeStation { .. }) {
                return Err(Refusal::Invalid);
            }
            w.sides[i].score = w.sides[i].score.saturating_add(amount);
            c.wars.insert(war, Some(w));
            c.notices.push(Notice::WarChanged { war });
            Ok(())
        })
    }

    /// The server saw the station change hands. `None` when neither side holds it alone. Counts from the
    /// start if it was taken during the notice.
    pub fn station_held<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, war: u64, company: Option<u64>) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let mut w = s.wars.get(&war).cloned().ok_or(Refusal::Gone)?;
            let Phase::Signed { starts, ends } = w.phase else { return Err(Refusal::Gone) };
            if ctx.now >= ends {
                return Err(Refusal::Gone);
            }
            if !matches!(w.terms.goal, Goal::TakeStation { .. }) {
                return Err(Refusal::Invalid);
            }
            // It may have been won since the last update.
            if let Some(i) = w.kept(ctx.now) {
                settle(war, &w, Some(i), c);
                return Ok(());
            }
            let now = match company {
                Some(x) => Some(w.side_of(x).ok_or(Refusal::Invalid)? as u8),
                None => None,
            };
            if w.holder.map(|h| h.0) != now {
                w.holder = now.map(|i| (i, ctx.now.max(starts)));
                w.seen = None;
            }
            c.wars.insert(war, Some(w));
            c.notices.push(Notice::WarChanged { war });
            Ok(())
        })
    }

    /// Whoever has the place is still there. `away` is how many seconds of the time since they were last seen
    /// do not count, because the server stood still.
    pub fn station_seen<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, war: u64, away: u64) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let mut w = s.wars.get(&war).cloned().filter(|w| w.signed()).ok_or(Refusal::Gone)?;
            let (_, since) = w.holder.as_mut().ok_or(Refusal::Gone)?;
            *since = since.saturating_add(away).min(ctx.now.max(*since));
            w.seen = Some(ctx.now);
            c.wars.insert(war, Some(w));
            c.notices.push(Notice::WarChanged { war });
            Ok(())
        })
    }

    pub(crate) fn update_wars<S: Storage>(&mut self, l: &mut Ledger<S>, now: u64) -> Result<(), SocialError> {
        let over: Vec<(u64, Option<Option<usize>>)> = self
            .wars
            .iter()
            .filter_map(|(id, w)| match w.phase {
                Phase::Offered { lapses, .. } => (now >= lapses).then_some((*id, None)),
                Phase::Signed { ends, .. } => {
                    let won = w.kept(now);
                    let [a, b] = [w.sides[0].score, w.sides[1].score];
                    let ahead = if a == b { None } else { Some(usize::from(b > a)) };
                    match won {
                        Some(i) => Some((*id, Some(Some(i)))),
                        None if now >= ends => Some((*id, Some(ahead))),
                        None => None,
                    }
                }
            })
            .collect();
        let mut failed = Ok(());
        for (war, result) in over {
            let done = self.act(l, TxId(derive_id("war.end", &[war.into()])), |s, _, c| {
                match result {
                    Some(winner) => settle(war, s.wars.get(&war).ok_or(Refusal::Gone)?, winner, c),
                    None => {
                        c.wars.insert(war, None);
                        c.notices.push(Notice::WarChanged { war });
                    }
                }
                Ok(())
            });
            // One war that cannot end must not hold up the others.
            failed = failed.and(done.map(drop));
        }
        failed
    }

    /// The war, and the side this person may speak for.
    fn speaks(&self, by: AccountId, war: u64) -> Result<(usize, War), Refusal> {
        let w = self.wars.get(&war).cloned().ok_or(Refusal::Gone)?;
        let (mine, x) = self.company_of(by).ok_or(Refusal::NotAllowed)?;
        let i = w.side_of(mine).filter(|_| x.may(by, Right::War)).ok_or(Refusal::NotAllowed)?;
        Ok((i, w))
    }
    /// As `speaks`, for the side whose answer an open offer waits for.
    fn asked(&self, by: AccountId, war: u64, now: u64) -> Result<(usize, War), Refusal> {
        let (i, w) = self.speaks(by, war)?;
        match w.phase {
            Phase::Offered { to, lapses, .. } if usize::from(to) == i && now < lapses => Ok((i, w)),
            Phase::Offered { .. } => Err(Refusal::NotAllowed),
            Phase::Signed { .. } => Err(Refusal::Gone),
        }
    }
}

/// Hands both stakes to the winner, or back to their owners after a draw.
fn settle(war: u64, w: &War, winner: Option<usize>, c: &mut Change) {
    for (i, side) in w.sides.iter().enumerate() {
        let from = company_account(side.company);
        let to = company_account(w.sides[winner.unwrap_or(i)].company);
        c.entries.extend(Entry::credits(Holder::new(from, Place::Escrow(war)), Holder::wallet(to), w.terms.stakes[i].credits));
        let parked = side.held.iter().map(|(item, site)| (item, Place::Site(site.clone())));
        let put_away = side.shelved.iter().map(|(item, name)| (item, Place::Store(name.clone())));
        for (item, place) in parked.chain(put_away) {
            c.entries.extend(Entry::item(Holder::new(from, store(war)), Holder::new(to, place), *item));
            c.notices.push(Notice::ItemMoved { item: *item });
        }
    }
    c.wars.insert(war, None);
    c.notices.push(Notice::WarOver { war, winner: winner.map(|i| w.sides[i].company) });
}
