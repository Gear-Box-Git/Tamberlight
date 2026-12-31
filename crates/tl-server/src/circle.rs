//! Friends, parties and companies in the running game. Switched on with `--preview social`; without
//! it this does not exist.
//!
//! The rules are in `tl-social`. This turns what players ask into calls to them, and tells each player
//! what they may know: names of the people they deal with, but whether someone is online only to
//! friends, the party and the company, and where they are only to the party.

use std::collections::{BTreeMap, BTreeSet, HashMap};
use tl_core::{msg::Refusal, social::*, AccountId, EntityId, FrameId, Pose, TxId};
use tl_jobs::{CrewMember, JobError, Jobs};
use tl_ledger::{derive_id, Storage};
use tl_social::{company_account, Ctx, Marker, Notice, Rank, Rules, Social, SocialError};

/// Someone away this long leaves their party, in seconds. Their body waits five minutes before that.
const AWAY: u64 = 300;
/// Names shown under "played with".
const MOST_MET: usize = 20;

/// What this needs to know about the rest of the game.
pub trait Town {
    /// `None` for anyone who is not connected.
    fn body(&self, who: AccountId) -> Option<EntityId>;
    fn name(&self, who: AccountId) -> Option<String>;
    /// Whose body this is, if `by` can see it.
    fn seen(&self, by: AccountId, body: EntityId) -> Option<AccountId>;
    fn online(&self) -> Vec<AccountId>;
    /// Where someone is, measured from outside any ship.
    fn whereabouts(&self, who: AccountId) -> (Option<Pose>, Doing);
}

pub struct Circles {
    social: Social,
    /// Everyone the rules know, by what other players call them.
    known: HashMap<Who, AccountId>,
    /// Whose `Circle` is out of date.
    dirty: BTreeSet<AccountId>,
    /// Members of a party who are away, and since when.
    away: BTreeMap<AccountId, u64>,
    /// What each player was last told about where the others are.
    told: BTreeMap<AccountId, Vec<Whereabouts>>,
    out: Vec<(AccountId, SocialNews)>,
}

fn who(account: AccountId) -> Who {
    // 63 bits, because Godot's whole numbers are signed.
    Who((derive_id("who", &[account.0]) as u64) >> 1)
}

fn job_refusal(e: JobError) -> SocialError {
    match e {
        JobError::Refused(r) => r.into(),
        JobError::Ledger(e) => e.into(),
        other => SocialError::BadRecord(other.to_string()),
    }
}

impl Circles {
    pub fn open<S: Storage>(jobs: &mut Jobs<S>, rules: Rules) -> Result<Self, SocialError> {
        let social = Social::open(jobs.ledger_mut(), rules)?;
        let known = social.people().map(|a| (who(a), a)).collect();
        Ok(Self { social, known, dirty: BTreeSet::new(), away: BTreeMap::new(), told: BTreeMap::new(), out: Vec::new() })
    }

    pub fn social(&self) -> &Social {
        &self.social
    }
    pub fn take_out(&mut self) -> Vec<(AccountId, SocialNews)> {
        std::mem::take(&mut self.out)
    }
    pub fn blocked(&self, a: AccountId, b: AccountId) -> bool {
        self.social.blocked(a, b)
    }
    pub fn crew(&self, of: AccountId) -> Vec<AccountId> {
        self.social.crew_of(of)
    }
    pub fn may_fly(&self, pilot: AccountId, owner: AccountId, now: u64) -> bool {
        self.social.may_fly(pilot, owner, now)
    }

    /// How a job that `leader` signs now is paid: the leader's part, and everyone else in the party
    /// who is here. Those who are away get nothing.
    pub fn split(&self, leader: AccountId, town: &impl Town, now: u64) -> (u16, Vec<CrewMember>) {
        let (own, others) = self.social.pay_split(leader, now);
        (own, others.into_iter().filter(|m| town.body(m.0).is_some()).map(|(who, weight)| CrewMember { who, weight }).collect())
    }

    /// Someone connected, or came back.
    pub fn joined<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, me: AccountId) -> Result<(), SocialError> {
        self.known.insert(who(me), me);
        self.away.remove(&me);
        self.told.remove(&me);
        let named = self.social.named(jobs.ledger_mut(), ctx, me, &town.name(me).unwrap_or_default());
        self.came_or_went(me);
        self.flush(town, ctx.now);
        named
    }

    /// Someone's connection ended.
    pub fn left(&mut self, me: AccountId) {
        self.came_or_went(me);
    }

    fn came_or_went(&mut self, me: AccountId) {
        self.dirty.insert(me);
        self.dirty.extend(self.social.person(me).into_iter().flat_map(|p| &p.friends));
        self.dirty.extend(self.social.crew_of(me));
    }

    /// Whether an ask leaves something in the save, and so has to be limited.
    pub fn saves(ask: &SocialAsk) -> bool {
        !matches!(ask, SocialAsk::ShowCompany)
    }

    pub fn ask<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, me: AccountId, ask: SocialAsk) -> Result<(), SocialError> {
        let done = self.carry_out(jobs, town, ctx, me, ask);
        // Whoever asked sees the answer at once; news that a hundred others get too can wait a second.
        self.sort_notices(town);
        // A refusal can mean that what they were looking at is out of date.
        if self.dirty.remove(&me) || done.is_err() {
            self.show(town, me, ctx.now);
        }
        done
    }

    fn carry_out<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, me: AccountId, ask: SocialAsk) -> Result<(), SocialError> {
        // The company's bank is filled through the job rules, which limit what new accounts give away.
        if let SocialAsk::PayIn(amount) = ask {
            let company = self.social.may_pay_in(me, ctx.now)?;
            let to = company_account(company);
            jobs.pay_into(tl_jobs::Ctx::new(ctx.tx, ctx.now), me, to, amount).map_err(job_refusal)?;
            self.company_changed(company);
            return Ok(());
        }
        let l = jobs.ledger_mut();
        let known = |w: Who| self.known.get(&w).copied().ok_or(Refusal::Gone);
        let find = |w: Whom| match w {
            Whom::Known(w) => known(w),
            Whom::Near(body) => town.seen(me, body).ok_or(Refusal::Gone),
            Whom::Named(name) => {
                let name = name.trim().to_lowercase();
                let mut same = town.online().into_iter().filter(|a| town.name(*a).is_some_and(|n| n.to_lowercase() == name));
                match (same.next(), same.next()) {
                    (Some(one), None) => Ok(one),
                    (None, _) => Err(Refusal::Gone),
                    _ => Err(Refusal::Invalid),
                }
            }
        };
        let s = &mut self.social;
        match ask {
            SocialAsk::ShowCompany => {
                let card = self.card(jobs, town, me).map(Box::new);
                self.out.push((me, SocialNews::Company(card)));
                return Ok(());
            }
            SocialAsk::PayIn(_) => unreachable!("done above"),
            SocialAsk::Befriend(w) => s.befriend(l, ctx, me, find(w)?),
            SocialAsk::Unfriend(w) => s.unfriend(l, ctx, me, known(w)?),
            SocialAsk::Block { who, yes } => s.block(l, ctx, me, find(who)?, yes),
            SocialAsk::Lend(yes) => s.lend(l, ctx, me, yes),

            SocialAsk::Invite(w) => {
                let them = find(w)?;
                // Nobody away could answer in time.
                town.body(them).ok_or(Refusal::Gone)?;
                s.invite(l, ctx, me, them)
            }
            SocialAsk::AnswerParty { party, yes: true } => s.join(l, ctx, me, party),
            SocialAsk::AnswerParty { party, yes: false } => s.refuse_party(l, ctx, me, party),
            SocialAsk::LeaveParty => s.leave_party(l, ctx, me),
            SocialAsk::Kick(w) => s.kick(l, ctx, me, known(w)?),
            SocialAsk::Lead(w) => s.hand_over(l, ctx, me, known(w)?),
            SocialAsk::Split(parts) => {
                let parts = parts.into_iter().map(|(w, n)| Ok((known(w)?, n))).collect::<Result<Vec<_>, Refusal>>()?;
                s.set_split(l, ctx, me, &parts)
            }
            // Others may not know of that ship, and it flies off with the mark.
            SocialAsk::Mark(Some(Marked { at: Pose { frame: FrameId::Interior(_), .. }, .. })) => return Err(Refusal::Invalid.into()),
            SocialAsk::Mark(m) => s.mark(l, ctx, me, m.map(|m| Marker { at: m.at, label: m.label })),
            SocialAsk::Link(w) => s.offer_link(l, ctx, me, find(w)?),
            SocialAsk::AnswerLink(true) => s.accept_link(l, ctx, me),
            SocialAsk::AnswerLink(false) => s.refuse_link(l, ctx, me),
            SocialAsk::Unlink(which) => s.unlink(l, ctx, me, which),

            SocialAsk::Found { name, tag } => s.found(l, ctx, me, &name, &tag),
            SocialAsk::Recruit(w) => s.recruit(l, ctx, me, find(w)?),
            SocialAsk::AnswerCompany { company, yes } => s.join_company(l, ctx, me, company, yes),
            SocialAsk::LeaveCompany => s.leave_company(l, ctx, me),
            SocialAsk::Dismiss(w) => s.dismiss(l, ctx, me, known(w)?),
            SocialAsk::SetRank { who, rank } => s.set_rank(l, ctx, me, known(who)?, rank),
            SocialAsk::EditRank { rank, to } => {
                s.edit_rank(l, ctx, me, rank, Rank { name: to.name, may: to.may.into_iter().collect(), daily: to.daily })
            }
            SocialAsk::PayOut { to, amount } => s.withdraw(l, ctx, me, known(to)?, amount),
            SocialAsk::Disband => s.disband(l, ctx, me),
        }?;
        Ok(())
    }

    /// Once a second: what ran out of time, who has been away too long, and where the party is.
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, now: u64) -> Result<(), SocialError> {
        let done = self.social.update(jobs.ledger_mut(), now).and_then(|()| self.drop_the_absent(jobs, town, now));
        self.flush(town, now);
        for me in town.online() {
            let mut now_at = Vec::new();
            if self.social.party_of(me).is_some() {
                now_at = self.social.crew_of(me).into_iter().filter(|a| *a != me).map(|a| self.whereabouts(town, a)).collect();
                let mine = self.whereabouts(town, me);
                now_at.extend(mine.mark.is_some().then_some(Whereabouts { at: None, ..mine }));
            }
            if self.told.get(&me).is_none_or(Vec::is_empty) && now_at.is_empty() {
                continue;
            }
            if self.told.get(&me) != Some(&now_at) {
                self.out.push((me, SocialNews::Crew(now_at.clone())));
                self.told.insert(me, now_at);
            }
        }
        self.told.retain(|a, _| town.body(*a).is_some());
        done
    }

    fn whereabouts(&self, town: &impl Town, of: AccountId) -> Whereabouts {
        let (at, doing) = town.whereabouts(of);
        let mark = self.social.party_of(of).and_then(|(_, p)| p.markers.get(&of)).map(|m| Marked { at: m.at, label: m.label.clone() });
        Whereabouts { who: who(of), at, doing, mark }
    }

    /// Covers those who left and those who never came back after a restart.
    fn drop_the_absent<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, now: u64) -> Result<(), SocialError> {
        let gone: BTreeSet<AccountId> =
            self.social.parties().flat_map(|(_, p)| &p.members).map(|m| m.0).filter(|a| town.body(*a).is_none()).collect();
        self.away.retain(|a, _| gone.contains(a));
        for a in gone {
            if now >= *self.away.entry(a).or_insert(now) + AWAY {
                self.social.leave_party(jobs.ledger_mut(), Ctx::new(TxId(rand::random()), now), a)?;
                self.away.remove(&a);
            }
        }
        Ok(())
    }

    fn company_changed(&mut self, company: u64) {
        let Some(x) = self.social.company(company) else { return };
        self.out.extend(x.members.keys().map(|a| (*a, SocialNews::CompanyChanged)));
        self.dirty.extend(x.members.keys());
    }

    /// Works out from the rules' notices who has to be told afresh.
    fn sort_notices(&mut self, town: &impl Town) {
        for n in self.social.take_notices() {
            match n {
                Notice::Asked { to, by, what } => {
                    self.dirty.extend([to, by]);
                    self.out.push((to, SocialNews::Asked { by: self.name(by), what }));
                }
                Notice::PersonChanged { who } => drop(self.dirty.insert(who)),
                Notice::PartyChanged { party } => {
                    if let Some(p) = self.social.party(party) {
                        self.dirty.extend(p.invited.keys());
                        if let Some(m) = p.members.first() {
                            self.dirty.extend(self.social.crew_of(m.0));
                        }
                    }
                }
                Notice::CompanyChanged { company } => self.company_changed(company),
                Notice::Reloaded => self.dirty.extend(town.online()),
                // Not joined to the server yet.
                Notice::WarChanged { .. } | Notice::WarOver { .. } | Notice::ItemMoved { .. } | Notice::LookEarned { .. } | Notice::LessonOver { .. } => {}
            }
        }
    }

    /// Sends a new `Circle` to everyone whose old one is out of date.
    pub fn flush(&mut self, town: &impl Town, now: u64) {
        self.sort_notices(town);
        for me in std::mem::take(&mut self.dirty) {
            self.show(town, me, now);
        }
    }

    fn show(&mut self, town: &impl Town, me: AccountId, now: u64) {
        if town.body(me).is_some() {
            let circle = Box::new(self.circle(town, me, now));
            self.out.push((me, SocialNews::Circle(circle)));
        }
    }

    fn name(&self, a: AccountId) -> String {
        self.social.person(a).map(|p| p.name.clone()).filter(|n| !n.is_empty()).unwrap_or_else(|| "Someone".into())
    }

    fn circle(&self, town: &impl Town, me: AccountId, now: u64) -> Circle {
        let s = &self.social;
        let contact = |a: &AccountId, online: bool| Contact { who: who(*a), name: self.name(*a), online };
        let mine = s.person(me).cloned().unwrap_or_default();
        let invite = |id: u64, name: String| Invite { id, name };
        let mut parties = Vec::new();
        let mut link = None;
        if let Some((id, p)) = s.party_of(me) {
            let head = p.follows.unwrap_or(id);
            let mut crew: Vec<_> = s.parties().filter(|(i, q)| *i == head || q.follows == Some(head)).collect();
            crew.sort_by_key(|(i, _)| (*i != id, *i != head, *i));
            parties.extend(crew.into_iter().map(|(id, p)| PartyCard {
                id,
                leader: who(p.leader),
                follows: p.follows.is_some(),
                members: p.members.iter().map(|(a, share)| self.mate(town, *a, *share)).collect(),
            }));
            let from = p.link_offer.filter(|o| p.leader == me && o.1 > now).and_then(|o| Some((o.0, s.party(o.0)?)));
            link = from.map(|(id, q)| invite(id, self.name(q.leader)));
        }
        let met = mine.met.worked();
        Circle {
            you: who(me),
            friends: mine.friends.iter().map(|a| contact(a, town.body(*a).is_some())).collect(),
            asking: mine.asked_by.iter().map(|a| contact(a, false)).collect(),
            played_with: met.iter().filter(|a| !mine.friends.contains(a) && !s.blocked(me, **a)).take(MOST_MET).map(|a| contact(a, false)).collect(),
            blocked: mine.blocked.iter().map(|a| contact(a, false)).collect(),
            lends: mine.lends,
            parties,
            invites: s.invites(me, now).map(|(id, p)| invite(id, self.name(p.leader))).collect(),
            link,
            company: s.company_of(me).map(|(id, x)| CompanyTag { id, name: x.name.clone(), tag: x.tag.clone() }),
            offers: s.company_offers(me, now).map(|(id, x)| invite(id, x.name.clone())).collect(),
            founding_fee: s.rules().company.founding_fee,
        }
    }

    fn mate(&self, town: &impl Town, a: AccountId, share: u16) -> Mate {
        Mate { who: who(a), name: self.name(a), body: town.body(a), share, lends: self.social.person(a).is_some_and(|p| p.lends) }
    }

    fn card<S: Storage>(&self, jobs: &Jobs<S>, town: &impl Town, me: AccountId) -> Option<CompanyCard> {
        let (id, x) = self.social.company_of(me)?;
        Some(CompanyCard {
            company: CompanyTag { id, name: x.name.clone(), tag: x.tag.clone() },
            bank: jobs.ledger().credits(company_account(id)),
            ranks: x.ranks.iter().map(|r| RankCard { name: r.name.clone(), may: r.may.iter().copied().collect(), daily: r.daily }).collect(),
            members: x.members.iter().map(|(a, m)| Colleague { who: who(*a), name: self.name(*a), rank: m.rank, online: town.body(*a).is_some() }).collect(),
        })
    }
}
