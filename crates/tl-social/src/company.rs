//! Companies of players: ranks with real permissions, a shared bank, hangar, paint and station.
//!
//! A company owns things under its own ledger account, so its bank is that account's wallet and its
//! hangar is whatever that account holds.

use crate::{alike, good_key, good_name, Change, Ctx, Notice, Social, SocialError};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use tl_core::{msg::Refusal, social::{Asking, Right}, AccountId, ItemId};
use tl_ledger::{npc_account, Asset, Entry, Holder, Ledger, Outcome, Place, Storage};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Rank {
    pub name: String,
    pub may: BTreeSet<Right>,
    /// The most credits one person of this rank can take out in a day.
    pub daily: i64,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Member {
    /// Index into the ranks. 0 is the head.
    pub rank: u8,
    pub joined: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Invitation {
    pub by: AccountId,
    /// They can answer until then.
    pub until: u64,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Company {
    pub name: String,
    /// Shown beside a member's name.
    pub tag: String,
    /// Highest first. The first is the head's and may do everything.
    pub ranks: Vec<Rank>,
    pub members: BTreeMap<AccountId, Member>,
    /// Who left, and when. What they paid in is still here, so their mentors must not get at it.
    #[serde(default)]
    pub left: BTreeMap<AccountId, u64>,
    pub invited: BTreeMap<AccountId, Invitation>,
    /// The day, and how much each person took from the bank on it, also if they left since.
    pub spent: (u64, BTreeMap<AccountId, i64>),
    /// Key of the paint scheme all company ships can wear. Looks only.
    pub paint: Option<String>,
    /// The number of the base that is the company's own station.
    pub station: Option<String>,
}

/// The ledger account that holds a company's money and things.
pub fn company_account(company: u64) -> AccountId {
    npc_account(&format!("company.{company}"))
}

impl Company {
    /// Whose money may be in the bank: members, and those who left lately.
    pub fn givers(&self) -> impl Iterator<Item = &AccountId> {
        self.members.keys().chain(self.left.keys())
    }
    pub fn head(&self) -> Option<AccountId> {
        self.members.iter().find(|(_, m)| m.rank == 0).map(|(who, _)| *who)
    }
    pub fn may(&self, who: AccountId, right: Right) -> bool {
        self.members.get(&who).is_some_and(|m| m.rank == 0 || self.ranks.get(usize::from(m.rank)).is_some_and(|r| r.may.contains(&right)))
    }
    fn needs(&self, who: AccountId, right: Right) -> Result<(), Refusal> {
        if self.may(who, right) { Ok(()) } else { Err(Refusal::NotAllowed) }
    }
    /// True if this rank has no right, and no higher daily limit, than `who` has. The head may do all.
    fn within(&self, who: AccountId, rank: &Rank) -> bool {
        let mine = self.members.get(&who).map_or(usize::MAX, |m| usize::from(m.rank));
        mine == 0 || (rank.may.iter().all(|r| self.may(who, *r)) && self.ranks.get(mine).is_some_and(|r| rank.daily <= r.daily))
    }
    /// True if `who` stands above `other`.
    fn above(&self, who: AccountId, other: AccountId) -> bool {
        matches!((self.members.get(&who), self.members.get(&other)), (Some(a), Some(b)) if a.rank < b.rank)
    }
}

impl Social {
    pub fn company(&self, id: u64) -> Option<&Company> {
        self.companies.get(&id)
    }
    /// Companies that wait for this person's answer.
    pub fn company_offers(&self, who: AccountId, now: u64) -> impl Iterator<Item = (u64, &Company)> + '_ {
        self.companies.iter().filter(move |(_, x)| x.invited.get(&who).is_some_and(|i| i.until > now)).map(|(id, x)| (*id, x))
    }
    /// The company that this ledger account belongs to, if it is one's.
    pub fn company_with(&self, account: AccountId) -> Option<(u64, &Company)> {
        let id = *self.accounts.get(&account)?;
        Some((id, self.companies.get(&id)?))
    }
    /// As [`Social::may_take`], where either can also be a company's account. A company gives what its people
    /// gave it, and takes for all of them.
    pub fn may_pass(&self, taker: AccountId, owner: AccountId, now: u64) -> bool {
        match (self.company_with(taker), self.company_with(owner)) {
            (Some(_), Some(_)) => true,
            (Some((_, x)), None) => self.no_mentor(x, &[owner], now).is_ok(),
            (None, Some((_, x))) => self.no_student(x, &[taker], now).is_ok(),
            (None, None) => self.may_take(taker, owner, now),
        }
    }
    pub fn company_of(&self, who: AccountId) -> Option<(u64, &Company)> {
        self.companies.iter().find(|(_, c)| c.members.contains_key(&who)).map(|(id, c)| (*id, c))
    }

    /// Starts a company. The fee becomes its first money. The caller must refuse new accounts, which
    /// cannot give freely yet.
    pub fn found<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, name: &str, tag: &str) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            if s.company_of(who).is_some() {
                return Err(Refusal::Busy);
            }
            let tag_fine = (2..=5).contains(&tag.len()) && tag.chars().all(|c| c.is_ascii_uppercase() || c.is_ascii_digit());
            if !good_name(name, 3, 32) || !tag_fine || s.companies.values().any(|x| alike(&x.name, name) || x.tag == tag) {
                return Err(Refusal::Invalid);
            }
            let id = ctx.id();
            let company = Company {
                name: name.into(),
                tag: tag.into(),
                ranks: vec![
                    Rank { name: "Head".into(), may: Right::ALL.into(), daily: 0 },
                    Rank { name: "Member".into(), may: [Right::Use].into(), daily: 0 },
                ],
                members: BTreeMap::from([(who, Member { rank: 0, joined: ctx.now })]),
                left: BTreeMap::new(),
                invited: BTreeMap::new(),
                spent: (0, BTreeMap::new()),
                paint: None,
                station: None,
            };
            c.entries.extend(Entry::credits(Holder::wallet(who), Holder::wallet(company_account(id)), s.rules.company.founding_fee));
            c.companies.insert(id, Some(company));
            c.notices.extend([Notice::PersonChanged { who }, Notice::CompanyChanged { company: id }]);
            Ok(())
        })
    }

    pub fn recruit<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, who: AccountId) -> Result<Outcome, SocialError> {
        self.change_company(l, ctx, by, |s, _, x, c| {
            x.needs(by, Right::Invite)?;
            if s.has_blocked(by, who) {
                return Err(Refusal::NotAllowed);
            }
            if s.has_blocked(who, by) {
                return Ok(()); // as if they never answered
            }
            if x.members.contains_key(&who) {
                return Err(Refusal::Invalid);
            }
            x.invited.retain(|_, i| i.until > ctx.now);
            if x.members.len() + x.invited.len() >= s.rules.company.most && !x.invited.contains_key(&who) {
                return Err(Refusal::NoSpace);
            }
            let until = ctx.now + s.rules.company.invite_days * 86_400;
            if x.invited.insert(who, Invitation { by, until }).is_none() {
                c.notices.push(Notice::Asked { to: who, by, what: Asking::Company });
            }
            Ok(())
        })
    }

    /// Answers an invitation. New members start at the lowest rank.
    pub fn join_company<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, company: u64, yes: bool) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let mut x = s.companies.get(&company).cloned().ok_or(Refusal::Gone)?;
            if x.invited.remove(&who).is_none_or(|i| i.until <= ctx.now) {
                return Err(Refusal::Gone);
            }
            c.notices.push(Notice::PersonChanged { who });
            if yes {
                // A war is fought by those who were there when it was signed, and hired allies.
                if s.company_of(who).is_some() || s.at_war(company) {
                    return Err(Refusal::Busy);
                }
                if !s.may_all_take(|m| m == who, x.givers(), ctx.now) || !s.may_all_take(|m| x.members.contains_key(&m), [&who], ctx.now) {
                    return Err(Refusal::NotAllowed);
                }
                let rank = (x.ranks.len() - 1) as u8;
                x.left.remove(&who);
                x.members.insert(who, Member { rank, joined: ctx.now });
            }
            c.companies.insert(company, Some(x));
            c.notices.push(Notice::CompanyChanged { company });
            Ok(())
        })
    }

    /// Leaves by choice. The head must hand over first, or disband.
    pub fn leave_company<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (id, x) = s.company_of(who).ok_or(Refusal::Gone)?;
            if x.head() == Some(who) {
                return Err(Refusal::NotAllowed);
            }
            s.part(id, x, who, ctx.now, c);
            Ok(())
        })
    }

    pub fn dismiss<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, who: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (id, x) = s.company_of(by).ok_or(Refusal::Gone)?;
            x.needs(by, Right::Dismiss)?;
            if !x.above(by, who) {
                return Err(Refusal::NotAllowed);
            }
            s.part(id, x, who, ctx.now, c);
            Ok(())
        })
    }

    fn part(&self, company: u64, x: &Company, who: AccountId, now: u64, c: &mut Change) {
        let mut x = x.clone();
        x.members.remove(&who);
        // Remembered for as long as a mentor's hands are tied, and longer while any still are.
        x.left.retain(|a, at| now < *at + self.rules.mentor.hands_off_days * 86_400 || !self.may_all_take(|_| true, [a], now));
        x.left.insert(who, now);
        c.notices.push(Notice::PersonChanged { who });
        c.companies.insert(company, Some(x));
        c.notices.push(Notice::CompanyChanged { company });
        self.quit_wars(company, who, now, c);
    }

    /// Moves someone to another rank. Nobody can act on their equals, raise anyone to their own rank or
    /// to one with more rights, except the head, who hands over the company by raising someone to rank 0.
    pub fn set_rank<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, who: AccountId, rank: u8) -> Result<Outcome, SocialError> {
        self.change_company(l, ctx, by, |s, _, x, _| {
            x.needs(by, Right::Ranks)?;
            let mine = x.members[&by].rank;
            let to = x.ranks.get(usize::from(rank)).ok_or(Refusal::Invalid)?;
            // The head gets the money if the company ends, so a mentor cannot be handed a student's.
            let fair = rank != 0 || s.may_all_take(|m| m == who, x.givers(), ctx.now);
            if !x.above(by, who) || (rank <= mine && mine != 0) || !x.within(by, to) || !fair {
                return Err(Refusal::NotAllowed);
            }
            if rank == 0 {
                x.members.get_mut(&by).ok_or(Refusal::Gone)?.rank = 1;
            }
            x.members.get_mut(&who).ok_or(Refusal::Gone)?.rank = rank;
            Ok(())
        })
    }

    /// Adds a rank, or changes one. New ranks go in just above the lowest. Nobody can hand out a right,
    /// or a daily limit, beyond their own.
    pub fn edit_rank<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, rank: Option<u8>, to: Rank) -> Result<Outcome, SocialError> {
        self.change_company(l, ctx, by, |s, _, x, _| {
            x.needs(by, Right::Ranks)?;
            let mine = x.members[&by].rank;
            if !good_name(&to.name, 2, 24) || to.daily < 0 {
                return Err(Refusal::Invalid);
            }
            let at = rank.map_or(x.ranks.len() - 1, usize::from);
            if !x.within(by, &to) || (at <= usize::from(mine) && (mine != 0 || rank == Some(0))) {
                return Err(Refusal::NotAllowed);
            }
            match rank {
                Some(_) => *x.ranks.get_mut(at).ok_or(Refusal::Invalid)? = to,
                None if x.ranks.len() >= s.rules.company.ranks => return Err(Refusal::NoSpace),
                None => {
                    x.ranks.insert(at, to);
                    x.members.values_mut().filter(|m| usize::from(m.rank) >= at).for_each(|m| m.rank += 1);
                }
            }
            Ok(())
        })
    }

    /// The company whose bank this person may fill. The server pays with `tl_jobs::Jobs::pay_into`.
    pub fn may_pay_in(&self, who: AccountId, now: u64) -> Result<u64, Refusal> {
        let (id, x) = self.company_of(who).ok_or(Refusal::Gone)?;
        self.no_mentor(x, &[who], now).map(|()| id)
    }
    /// Puts money in the bank. The caller must refuse new accounts, or count it as a gift.
    pub fn deposit<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, amount: i64) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let id = s.may_pay_in(who, ctx.now)?;
            if amount <= 0 {
                return Err(Refusal::Invalid);
            }
            c.entries.extend(Entry::credits(Holder::wallet(who), Holder::wallet(company_account(id)), amount));
            Ok(())
        })
    }

    /// Takes money out, to any player.
    pub fn withdraw<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, to: AccountId, amount: i64) -> Result<Outcome, SocialError> {
        self.change_company(l, ctx, by, |s, id, x, c| {
            x.needs(by, Right::Spend)?;
            s.no_student(x, &[by, to], ctx.now)?;
            if amount <= 0 {
                return Err(Refusal::Invalid);
            }
            let today = ctx.now / 86_400;
            if x.spent.0 != today {
                x.spent = (today, BTreeMap::new());
            }
            let rank = x.members[&by].rank;
            let total = x.spent.1.entry(by).or_default();
            *total = total.saturating_add(amount);
            if rank != 0 && *total > x.ranks[usize::from(rank)].daily {
                return Err(Refusal::NotAllowed);
            }
            c.entries.extend(Entry::credits(Holder::wallet(company_account(id)), Holder::wallet(to), amount));
            Ok(())
        })
    }

    /// Gives a ship or crate to the company. It stays where it stands. The caller must first check that
    /// the player is free to give it (`tl_jobs::Jobs::may_give`).
    pub fn donate<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, item: ItemId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, l, c| {
            let (id, x) = s.company_of(who).ok_or(Refusal::Gone)?;
            s.no_mentor(x, &[who], ctx.now)?;
            pass(l, item, who, company_account(id), c)
        })
    }

    /// Takes a ship or crate out of the company for good.
    pub fn take_out<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, item: ItemId, to: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, l, c| {
            let (id, x) = s.company_of(by).ok_or(Refusal::Gone)?;
            x.needs(by, Right::Remove)?;
            s.no_student(x, &[by, to], ctx.now)?;
            pass(l, item, company_account(id), to, c)
        })
    }

    /// A company must not be a way round the rule that mentors take nothing from their students: none
    /// of `givers` has a mentor in it.
    pub(crate) fn no_mentor(&self, x: &Company, givers: &[AccountId], now: u64) -> Result<(), Refusal> {
        if self.may_all_take(|m| x.members.contains_key(&m), givers, now) { Ok(()) } else { Err(Refusal::NotAllowed) }
    }
    /// The other way round: none of `takers` teaches anyone in it.
    pub(crate) fn no_student(&self, x: &Company, takers: &[AccountId], now: u64) -> Result<(), Refusal> {
        if self.may_all_take(|m| takers.contains(&m), x.givers(), now) { Ok(()) } else { Err(Refusal::NotAllowed) }
    }

    pub fn set_paint<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, paint: Option<String>) -> Result<Outcome, SocialError> {
        self.change_company(l, ctx, by, |_, _, x, _| {
            x.needs(by, Right::Paint)?;
            if paint.as_ref().is_some_and(|p| !good_key(p)) {
                return Err(Refusal::Invalid);
            }
            x.paint = paint;
            Ok(())
        })
    }

    /// Names the company's station, one of its bases. The caller must first check that it owns that one.
    pub fn set_station<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, site: Option<String>) -> Result<Outcome, SocialError> {
        self.change_company(l, ctx, by, |s, id, x, _| {
            x.needs(by, Right::Station)?;
            if site.as_ref().is_some_and(|p| !good_key(p)) {
                return Err(Refusal::Invalid);
            }
            if site.is_some() && s.companies.iter().any(|(other, y)| *other != id && y.station == site) {
                return Err(Refusal::Busy);
            }
            x.station = site;
            Ok(())
        })
    }

    /// Ends the company. Its money goes to the head, who must first take out its ships and goods.
    /// The caller must first check that it has no base.
    pub fn disband<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, head: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, l, c| {
            let (id, x) = s.company_of(head).ok_or(Refusal::Gone)?;
            if x.head() != Some(head) {
                return Err(Refusal::NotAllowed);
            }
            s.no_student(x, &[head], ctx.now)?;
            let account = company_account(id);
            if s.at_war(id) || l.holdings().any(|(h, a, n)| h.owner == account && a != Asset::Credits && n != 0) {
                return Err(Refusal::Busy);
            }
            c.entries.extend(Entry::credits(Holder::wallet(account), Holder::wallet(head), l.credits(account)));
            c.companies.insert(id, None);
            c.notices.extend(x.members.keys().chain(x.invited.keys()).map(|who| Notice::PersonChanged { who: *who }));
            for (war, _) in s.wars.iter().filter(|(_, w)| w.sides.iter().any(|x| x.company == id)) {
                c.wars.insert(*war, None);
            }
            c.notices.push(Notice::CompanyChanged { company: id });
            Ok(())
        })
    }

    pub(crate) fn change_company<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, f: impl FnOnce(&Self, u64, &mut Company, &mut Change) -> Result<(), Refusal>) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (id, x) = s.company_of(by).ok_or(Refusal::Gone)?;
            let mut x = x.clone();
            f(s, id, &mut x, c)?;
            c.companies.insert(id, Some(x));
            c.notices.push(Notice::CompanyChanged { company: id });
            Ok(())
        })
    }
}

/// Changes who owns a thing without moving it. Not things carried, staked or behind a counter.
fn pass<S: Storage>(l: &Ledger<S>, item: ItemId, from: AccountId, to: AccountId, c: &mut Change) -> Result<(), Refusal> {
    let at = l.holder(item).filter(|h| h.owner == from).ok_or(Refusal::NotAllowed)?;
    if !matches!(at.place, Place::Site(_) | Place::Ship(_) | Place::Loose) || from == to {
        return Err(Refusal::Busy);
    }
    c.entries.extend(Entry::item(at.clone(), Holder::new(to, at.place.clone()), item));
    c.notices.push(Notice::ItemMoved { item });
    Ok(())
}
