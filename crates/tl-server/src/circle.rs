//! Friends, parties and companies in the running game. Switched on with `--preview social`; without
//! it this does not exist.
//!
//! The rules are in `tl-social`. This turns what players ask into calls to them, and tells each player
//! what they may know: names of the people they deal with, but whether someone is online only to
//! friends, the party and the company, never to someone they blocked, and where they are only to the party.

use std::collections::{BTreeMap, BTreeSet, HashMap};
use tl_core::{msg::Refusal, social::*, AccountId, EntityId, FrameId, Pose, TxId};
use tl_jobs::{CrewMember, JobError, Jobs};
use tl_ledger::{derive_id, Storage};
use tl_social::{company_account, Ctx, Marker, Notice, Rank, Rules, Social, SocialError};

/// Someone away this long leaves their party, in seconds. Their body waits five minutes before that.
const AWAY: u64 = 300;
/// How often one player's questions may pop up on another's screen, in seconds.
const POP_UP: u64 = 180;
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
    /// When someone last had a pop-up about another's question: to, by.
    asked: HashMap<(AccountId, AccountId), u64>,
    /// Who was last told of their company, when, and has heard of no change since.
    reading: BTreeMap<AccountId, u64>,
    /// Who waits for their company's card.
    want_card: BTreeSet<AccountId>,
    /// Companies whose card has changed since the last `step`.
    changed: BTreeSet<u64>,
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
        Ok(Self {
            social,
            known,
            dirty: BTreeSet::new(),
            away: BTreeMap::new(),
            told: BTreeMap::new(),
            asked: HashMap::new(),
            reading: BTreeMap::new(),
            want_card: BTreeSet::new(),
            changed: BTreeSet::new(),
            out: Vec::new(),
        })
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
        // The others hear with the next `step`, all at once when many come back together.
        self.sort_notices(town, ctx.now);
        self.dirty.remove(&me);
        self.show(town, me, ctx.now);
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
        self.changed.extend(self.social.company_of(me).map(|(id, _)| id));
        self.reading.remove(&me);
        self.want_card.remove(&me);
    }

    /// Whether an ask leaves something in the save, and so has to be limited.
    pub fn saves(ask: &SocialAsk) -> bool {
        !matches!(ask, SocialAsk::ShowCompany)
    }

    pub fn ask<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, me: AccountId, ask: SocialAsk) -> Result<(), SocialError> {
        let done = self.carry_out(jobs, town, ctx, me, ask);
        // Whoever asked sees the answer at once; news that a hundred others get too can wait a second.
        self.sort_notices(town, ctx.now);
        if self.social.company_of(me).is_some_and(|(id, _)| self.changed.contains(&id)) && self.reading.remove(&me).is_some() {
            self.out.push((me, SocialNews::CompanyChanged));
        }
        // A refusal can mean that what they were looking at is out of date.
        if self.dirty.remove(&me) || done.is_err() {
            self.show(town, me, ctx.now);
        }
        done
    }

    fn carry_out<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, me: AccountId, ask: SocialAsk) -> Result<(), SocialError> {
        if ask == SocialAsk::ShowCompany {
            // The first in a second is answered at once, any more with the next `step`.
            if self.reading.get(&me) == Some(&ctx.now) {
                self.want_card.insert(me);
            } else {
                self.show_card(jobs, town, me, ctx.now);
            }
            return Ok(());
        }
        // One that already worked must not be answered with what is true now.
        self.social.ready(jobs.ledger_mut())?;
        if jobs.ledger_mut().applied(ctx.tx)?.is_some() {
            return Ok(());
        }
        // The company's bank is filled through the job rules, which limit what new accounts give away.
        if let SocialAsk::PayIn(amount) = ask {
            let company = self.social.may_pay_in(me, ctx.now)?;
            let to = company_account(company);
            jobs.pay_into(tl_jobs::Ctx::new(ctx.tx, ctx.now), me, to, amount).map_err(job_refusal)?;
            self.changed.insert(company);
            return Ok(());
        }
        if matches!(ask, SocialAsk::Found { .. }) && jobs.is_new(me) {
            return Err(Refusal::NotAllowed.into()); // the fee is a gift like any other
        }
        let l = jobs.ledger_mut();
        let known = |w: Who| self.known.get(&w).copied().ok_or(Refusal::Gone);
        let find = |w: Whom| match w {
            Whom::Known(w) => known(w),
            Whom::Near(body) => town.seen(me, body).ok_or(Refusal::Gone),
            // Whether they are online or not, since the answer would tell.
            Whom::Named(name) => {
                let name = name.trim().to_lowercase();
                let mut same = self.social.people().filter(|a| !name.is_empty() && self.social.person(*a).is_some_and(|p| p.name.to_lowercase() == name));
                match (same.next(), same.next()) {
                    (Some(one), None) => Ok(one),
                    (None, _) => Err(Refusal::Gone),
                    _ => Err(Refusal::Invalid),
                }
            }
        };
        // Found first, because the rules cannot be read while they change.
        let whom = match &ask {
            SocialAsk::Befriend(w) | SocialAsk::Block { who: w, .. } | SocialAsk::Invite(w) | SocialAsk::Link(w) | SocialAsk::Recruit(w) => Some(find(w.clone())?),
            _ => None,
        };
        let them = || whom.ok_or(Refusal::Gone);
        let s = &mut self.social;
        match ask {
            SocialAsk::ShowCompany | SocialAsk::PayIn(_) => unreachable!("done above"),
            SocialAsk::Befriend(_) => s.befriend(l, ctx, me, them()?),
            SocialAsk::Unfriend(w) => s.unfriend(l, ctx, me, known(w)?),
            SocialAsk::Block { yes, .. } => s.block(l, ctx, me, them()?, yes),
            SocialAsk::Lend(yes) => s.lend(l, ctx, me, yes),

            SocialAsk::Invite(_) => {
                let them = them()?;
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
            SocialAsk::Link(_) => s.offer_link(l, ctx, me, them()?),
            SocialAsk::AnswerLink(true) => s.accept_link(l, ctx, me),
            SocialAsk::AnswerLink(false) => s.refuse_link(l, ctx, me),
            SocialAsk::Unlink(which) => s.unlink(l, ctx, me, which),

            SocialAsk::Found { name, tag } => s.found(l, ctx, me, &name, &tag),
            SocialAsk::Recruit(_) => s.recruit(l, ctx, me, them()?),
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
        for id in std::mem::take(&mut self.changed) {
            let Some(x) = self.social.company(id) else { continue };
            let told = x.members.keys().filter(|a| self.reading.remove(a).is_some());
            self.out.extend(told.map(|a| (*a, SocialNews::CompanyChanged)));
        }
        for me in std::mem::take(&mut self.want_card) {
            self.show_card(jobs, town, me, now);
        }
        self.asked.retain(|_, at| now < *at + POP_UP);

        let online = town.online();
        let mut crews: HashMap<u64, Vec<AccountId>> = HashMap::new();
        let mut places: HashMap<AccountId, Whereabouts> = HashMap::new();
        for (id, p) in self.social.parties() {
            crews.entry(p.follows.unwrap_or(id)).or_default().extend(p.members.iter().map(|m| m.0));
            places.extend(p.members.iter().map(|m| (m.0, self.whereabouts(town, m.0))));
        }
        for me in online {
            let mut now_at = Vec::new();
            if let Some((id, p)) = self.social.party_of(me) {
                let crew = &crews[&p.follows.unwrap_or(id)];
                now_at = crew.iter().filter(|a| **a != me && !self.social.blocked(me, **a)).map(|a| places[a].clone()).collect();
                let mine = &places[&me];
                now_at.extend(mine.mark.is_some().then(|| Whereabouts { at: None, ..mine.clone() }));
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
                match self.social.leave_party(jobs.ledger_mut(), Ctx::new(TxId(rand::random()), now), a) {
                    // Their party ended when the one before them left.
                    Ok(_) | Err(SocialError::Refused(_)) => {}
                    Err(e) => return Err(e),
                }
                self.away.remove(&a);
            }
        }
        Ok(())
    }

    fn show_card<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, me: AccountId, now: u64) {
        let card = self.card(jobs, town, me).map(Box::new);
        self.reading.insert(me, now);
        self.out.push((me, SocialNews::Company(card)));
    }

    /// Works out from the rules' notices who has to be told afresh.
    fn sort_notices(&mut self, town: &impl Town, now: u64) {
        for n in self.social.take_notices() {
            match n {
                Notice::Asked { to, by, what } => {
                    self.dirty.extend([to, by]);
                    if self.asked.get(&(to, by)).is_none_or(|at| now >= *at + POP_UP) {
                        self.asked.insert((to, by), now);
                        self.out.push((to, SocialNews::Asked { by: self.name(by), what }));
                    }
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
                Notice::CompanyChanged { company } => drop(self.changed.insert(company)),
                Notice::Reloaded => {
                    self.dirty.extend(town.online());
                    self.changed.extend(town.online().into_iter().filter_map(|a| Some(self.social.company_of(a)?.0)));
                }
                // Not joined to the server yet.
                Notice::WarChanged { .. } | Notice::WarOver { .. } | Notice::ItemMoved { .. } | Notice::LookEarned { .. } | Notice::LessonOver { .. } => {}
            }
        }
    }

    /// Sends a new `Circle` to everyone whose old one is out of date.
    pub fn flush(&mut self, town: &impl Town, now: u64) {
        self.sort_notices(town, now);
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
        let contact = |a: &AccountId, body: Option<EntityId>| Contact { who: who(*a), name: self.name(*a), online: body.is_some(), body };
        let mine = s.person(me).cloned().unwrap_or_default();
        let invite = |id: u64, by: AccountId, name: String| Invite { id, by: who(by), name };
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
                members: p.members.iter().map(|(a, share)| self.mate(town, me, *a, *share)).collect(),
            }));
            let from = p.link_offer.filter(|o| p.leader == me && o.1 > now).and_then(|o| Some((o.0, s.party(o.0)?)));
            link = from.map(|(id, q)| invite(id, q.leader, self.name(q.leader)));
        }
        let met = mine.met.worked();
        Circle {
            you: who(me),
            friends: mine.friends.iter().map(|a| contact(a, town.body(*a))).collect(),
            asking: mine.asked_by.iter().map(|a| contact(a, None)).collect(),
            played_with: met.iter().filter(|a| !mine.friends.contains(a) && !s.blocked(me, **a)).take(MOST_MET).map(|a| contact(a, None)).collect(),
            blocked: mine.blocked.iter().map(|a| contact(a, None)).collect(),
            lends: mine.lends,
            parties,
            invites: s.invites(me, now).map(|(id, p)| invite(id, p.leader, self.name(p.leader))).collect(),
            link,
            company: s.company_of(me).map(|(id, x)| CompanyTag { id, name: x.name.clone(), tag: x.tag.clone() }),
            offers: s.company_offers(me, now).map(|(id, x)| invite(id, x.invited[&me].by, x.name.clone())).collect(),
            founding_fee: s.rules().company.founding_fee,
        }
    }

    /// Someone who blocked them, in a party linked with theirs, looks offline.
    fn mate(&self, town: &impl Town, me: AccountId, a: AccountId, share: u16) -> Mate {
        Mate { who: who(a), name: self.name(a), body: town.body(a).filter(|_| !self.social.blocked(me, a)), share, lends: self.social.person(a).is_some_and(|p| p.lends) }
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
