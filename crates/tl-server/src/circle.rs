//! Friends, parties, companies and mentors in the running game. On in every world that is shared: see
//! `Preview::open_in`. Played alone, this does not exist.
//!
//! The rules are in `tl-social`. This turns what players ask into calls to them, and tells each player
//! what they may know: names of the people they deal with, but whether someone is online only to
//! friends, the party and the company, never to someone they blocked, and where they are only to the party.

/// Wars between companies. It needs the private parts of `Circles`.
#[path = "wars.rs"]
pub mod wars;

use std::collections::{BTreeMap, BTreeSet, HashMap};
use crate::fight::law::Ties;
use tl_core::{msg::Refusal, social::*, war::WarAsk, AccountId, EntityId, FrameId, Pose, TxId};
use tl_jobs::{CrewMember, JobError, Jobs};
use tl_ledger::{derive_id, Storage};
use tl_social::{company_account, Ctx, Marker, Notice, Rank, Rules, Social, SocialError};

/// Someone away this long leaves their party, in seconds. Their body waits five minutes before that.
const AWAY: u64 = 300;
/// How often one player's questions may pop up on another's screen, in seconds.
const POP_UP: u64 = 180;
/// Mentor and student this far apart, or one of them away, for this long, have parted. Metres and seconds.
const TOGETHER: f64 = 300.0;
const PARTED: u64 = 120;
/// Someone here this long has played today, seconds.
const A_VISIT: u64 = 600;
/// Students shown to someone who teaches.
const MOST_WAITING: usize = 20;
/// Names shown under "played with".
const MOST_MET: usize = 20;

/// What this needs to know about the rest of the game.
pub trait Town {
    /// `None` for anyone who is not connected to this copy of the world.
    fn body(&self, who: AccountId) -> Option<EntityId>;
    /// Connected, to this copy or another.
    fn is_on(&self, who: AccountId) -> bool;
    /// Both connected, to different copies.
    fn worlds_apart(&self, a: AccountId, b: AccountId) -> bool;
    /// What another copy knows of someone who is there.
    fn abroad(&self, who: AccountId) -> Option<&Abroad>;
    fn name(&self, who: AccountId) -> Option<String>;
    /// Whose body this is, if `by` can see it.
    fn seen(&self, by: AccountId, body: EntityId) -> Option<AccountId>;
    fn online(&self) -> Vec<AccountId>;
    /// Where someone is, measured from outside any ship.
    fn whereabouts(&self, who: AccountId) -> (Option<Pose>, Doing);
    /// Whose ship this person sits in, if not at the controls and the owner is aboard too.
    fn rides_with(&self, who: AccountId) -> Option<AccountId>;
    /// Metres between two people, infinite if either is away.
    fn apart(&self, a: AccountId, b: AccountId) -> f64;
}

/// Someone connected to another copy of the world, as the one that keeps friends and companies needs to
/// know them. Brought up to date every second.
#[derive(Clone, Debug)]
pub struct Abroad {
    pub copy: u32,
    pub name: String,
    pub body: EntityId,
    pub at: Option<Pose>,
    pub doing: Doing,
    /// As [`Town::rides_with`], and whether those two still have work to settle.
    pub rides_with: Option<(AccountId, bool)>,
    /// Too new to give things away.
    pub new: bool,
    /// The place they stand at, alive, that a war is fought over.
    pub holds: Option<String>,
}

/// Whether someone is new, wherever their property is.
fn is_new<S: Storage>(jobs: &Jobs<S>, town: &impl Town, who: AccountId) -> bool {
    town.abroad(who).map_or_else(|| jobs.is_new(who), |a| a.new)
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
    /// By student: since when they and their mentor are apart.
    parted: BTreeMap<AccountId, u64>,
    /// By student: how many seconds of the lesson the two were near each other, and when that was last seen.
    together: BTreeMap<AccountId, (u64, u64)>,
    /// By mentor: whom they were last told they cannot teach yet.
    not_yet: BTreeMap<AccountId, AccountId>,
    /// Students whose lesson is long enough, and both know.
    counts: BTreeSet<AccountId>,
    /// Since when everyone is here, and the day they were last noted as playing.
    here: BTreeMap<AccountId, (u64, u64)>,
    /// Those who finished enough jobs to teach.
    settled: BTreeSet<AccountId>,
    /// Companies whose card has changed since the last `step`.
    changed: BTreeSet<u64>,
    out: Vec<(AccountId, SocialNews)>,
    /// For everyone who can see this person.
    seen: Vec<(EntityId, SocialNews)>,
    wars: wars::Wars,
}

fn who(account: AccountId) -> Who {
    // 63 bits, because Godot's whole numbers are signed.
    Who((derive_id("who", &[account.0]) as u64) >> 1)
}

/// Somebody's body, for someone else in the same copy of the world.
fn body_for(town: &impl Town, me: AccountId, who: AccountId) -> Option<EntityId> {
    if town.worlds_apart(me, who) { None } else { town.body(who).or_else(|| town.abroad(who).map(|a| a.body)) }
}

fn job_refusal(e: JobError) -> SocialError {
    match e {
        JobError::Refused(r) => r.into(),
        JobError::Ledger(e) => e.into(),
        other => SocialError::BadRecord(other.to_string()),
    }
}

/// Someone in another copy of the world is nowhere to be found in this one.
fn elsewhere(w: &Whereabouts) -> Whereabouts {
    Whereabouts { at: None, doing: Doing::Elsewhere, ..w.clone() }
}

impl Circles {
    pub fn open<S: Storage>(jobs: &mut Jobs<S>, rules: Rules, now: u64) -> Result<Self, SocialError> {
        let mut social = Social::open(jobs.ledger_mut(), rules)?;
        social.cut_lessons(jobs.ledger_mut(), Ctx::new(TxId(rand::random()), now))?;
        social.take_notices();
        let known = social.people().map(|a| (who(a), a)).collect();
        Ok(Self {
            wars: wars::Wars::new(&social, now),
            social,
            known,
            dirty: BTreeSet::new(),
            away: BTreeMap::new(),
            told: BTreeMap::new(),
            asked: HashMap::new(),
            reading: BTreeMap::new(),
            want_card: BTreeSet::new(),
            parted: BTreeMap::new(),
            together: BTreeMap::new(),
            not_yet: BTreeMap::new(),
            counts: BTreeSet::new(),
            here: BTreeMap::new(),
            settled: BTreeSet::new(),
            changed: BTreeSet::new(),
            out: Vec::new(),
            seen: Vec::new(),
        })
    }

    pub fn social(&self) -> &Social {
        &self.social
    }
    /// For a cluster, which has one copy keep this and the others follow it.
    pub fn social_mut(&mut self) -> &mut Social {
        &mut self.social
    }
    /// What others call this player.
    pub fn who(&self, account: AccountId) -> Who {
        who(account)
    }
    pub fn take_out(&mut self) -> Vec<(AccountId, SocialNews)> {
        std::mem::take(&mut self.out)
    }
    pub fn take_seen(&mut self) -> Vec<(EntityId, SocialNews)> {
        std::mem::take(&mut self.seen)
    }
    /// What to tell someone who comes to see this person, if there is anything.
    pub fn intro(&self, them: AccountId, body: EntityId) -> Option<SocialNews> {
        let on = &self.social.person(them)?.wears;
        (!on.is_empty()).then(|| SocialNews::Wears { who: body, looks: on.iter().cloned().collect() })
    }
    pub fn blocked(&self, a: AccountId, b: AccountId) -> bool {
        self.social.blocked(a, b)
    }
    /// What someone who asks to be called `name` is called, so that no two can be taken for each other.
    pub fn name_for(&self, me: AccountId, name: &str) -> String {
        self.social.called(me, name)
    }
    pub fn crew(&self, of: AccountId) -> Vec<AccountId> {
        self.social.crew_of(of)
    }
    /// What the law makes of these two.
    pub fn ties(&self, a: AccountId, b: AccountId, now: u64) -> Ties {
        let s = &self.social;
        let firm = |who| s.company_of(who).map(|c| c.0);
        let taught = |x, y| s.lesson_with(x).is_some_and(|l| l.0 == y);
        Ties {
            linked: s.friends(a, b) || s.crew_of(a).contains(&b) || (firm(a).is_some() && firm(a) == firm(b)) || taught(a, b) || taught(b, a),
            at_war: s.may_fight(a, b, now),
        }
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

    /// Something on the page of this person's company is different now.
    pub fn card_changed(&mut self, member: AccountId) {
        self.changed.extend(self.social.company_of(member).map(|c| c.0));
    }

    /// Someone connected, or came back.
    pub fn joined<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, me: AccountId) -> Result<(), SocialError> {
        self.known.insert(who(me), me);
        self.away.remove(&me);
        self.told.remove(&me);
        self.here.entry(me).or_insert((ctx.now, 0));
        if !is_new(jobs, town, me) {
            self.settled.insert(me);
        }
        let named = self.social.named(jobs.ledger_mut(), ctx, me, &town.name(me).unwrap_or_default());
        self.came_or_went(me);
        // The others hear with the next `step`, all at once when many come back together.
        self.sort_notices(town, ctx.now);
        self.dirty.remove(&me);
        self.show(town, me, ctx.now);
        self.war_greeting(jobs, town, me, ctx.now);
        named
    }

    /// Someone's connection ended.
    pub fn left(&mut self, me: AccountId) {
        self.came_or_went(me);
    }

    fn came_or_went(&mut self, me: AccountId) {
        self.dirty.insert(me);
        self.student_changed(me);
        self.dirty.extend(self.social.person(me).into_iter().flat_map(|p| &p.friends));
        self.dirty.extend(self.social.crew_of(me));
        self.changed.extend(self.social.company_of(me).map(|(id, _)| id));
        self.reading.remove(&me);
        self.want_card.remove(&me);
    }

    /// Whoever teaches sees who waits.
    fn student_changed(&mut self, student: AccountId) {
        if self.social.person(student).is_some_and(|p| p.asking) {
            self.tell_teachers();
        }
    }
    fn tell_teachers(&mut self) {
        self.dirty.extend(self.here.keys().filter(|a| self.social.person(**a).is_some_and(|p| p.teaches)));
    }

    /// Everyone who comes when this leader calls: the party, and those linked with it if it heads them.
    pub fn called(&self, leader: AccountId) -> Result<Vec<(AccountId, String)>, Refusal> {
        let (_, p) = self.social.party_of(leader).ok_or(Refusal::Gone)?;
        if p.leader != leader || p.follows.is_some() {
            return Err(Refusal::NotAllowed);
        }
        Ok(self.social.crew_of(leader).into_iter().filter(|a| !self.social.blocked(leader, *a)).map(|a| (a, self.name(a))).collect())
    }

    /// Whether an ask leaves something in the save, and so has to be limited.
    pub fn saves(ask: &SocialAsk) -> bool {
        !matches!(ask, SocialAsk::ShowCompany | SocialAsk::Reunite | SocialAsk::War(WarAsk::List { .. }))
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
        if ask == SocialAsk::Reunite {
            // With a single copy of the world they are together already. A cluster answers for more.
            self.called(me)?;
            self.out.push((me, SocialNews::Called { waiting: Vec::new() }));
            return Ok(());
        }
        if let SocialAsk::War(WarAsk::List { find }) = &ask {
            return self.list_wars(jobs, town, me, ctx.now, find);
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
        if matches!(ask, SocialAsk::Found { .. }) && is_new(jobs, town, me) {
            return Err(Refusal::NotAllowed.into()); // the fee is a gift like any other
        }
        // Only new players are taught, and only the others teach.
        if (ask == SocialAsk::Teach(true) && is_new(jobs, town, me)) || (ask == SocialAsk::AskMentor(true) && !is_new(jobs, town, me)) {
            return Err(Refusal::NotAllowed.into());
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
            SocialAsk::Befriend(w) | SocialAsk::Block { who: w, .. } | SocialAsk::Invite(w) | SocialAsk::Link(w) | SocialAsk::Recruit(w) | SocialAsk::War(WarAsk::AskAlly { whom: w, .. }) => Some(find(w.clone())?),
            _ => None,
        };
        if let SocialAsk::War(ask) = ask {
            return self.war_ask(jobs, town, ctx, me, whom, ask);
        }
        let them = || whom.ok_or(Refusal::Gone);
        // Whether they can see if this one is online: friends, the party, and a company whose list shows it.
        let friends: BTreeSet<AccountId> = whom.iter().copied().filter(|a| {
            let company = self.social.company_of(me).is_some_and(|(_, c)| c.members.contains_key(a));
            !self.social.has_blocked(*a, me) && (company || self.social.friends(me, *a) || self.social.crew_of(me).contains(a))
        }).collect();
        let sees = |a: AccountId| friends.contains(&a);
        // What the rules send no notice of.
        let (waits, shows) = match &ask {
            SocialAsk::AskMentor(_) => (true, vec![me]),
            SocialAsk::Teach(_) => (false, vec![me]),
            // The mentor is not sent anything, or the moment would tell who rated them.
            SocialAsk::Rate { .. } => (false, vec![me]),
            _ => (false, vec![]),
        };
        let s = &mut self.social;
        match ask {
            SocialAsk::ShowCompany | SocialAsk::PayIn(_) | SocialAsk::Reunite | SocialAsk::War(_) => unreachable!("done above"),
            SocialAsk::Befriend(_) => s.befriend(l, ctx, me, them()?),
            SocialAsk::Unfriend(w) => s.unfriend(l, ctx, me, known(w)?),
            SocialAsk::Block { yes, .. } => s.block(l, ctx, me, them()?, yes),
            SocialAsk::Lend(yes) => s.lend(l, ctx, me, yes),

            SocialAsk::Invite(_) => {
                let them = them()?;
                // Nobody away could answer in time. Only those who see that anyway are told.
                if !town.is_on(them) && sees(them) {
                    return Err(Refusal::Gone.into());
                }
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
            SocialAsk::Link(w) => {
                let them = them()?;
                let hide = !matches!(w, Whom::Near(_)) && !sees(them);
                match s.offer_link(l, ctx, me, them) {
                    // That they are in no party, or lead several, is theirs to tell. Our own side of it still counts.
                    Err(SocialError::Refused(Refusal::Gone | Refusal::Invalid)) if hide && s.party_of(me).is_some_and(|(_, p)| p.leader == me && p.follows.is_none()) => return Ok(()),
                    done => done,
                }
            }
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
            SocialAsk::SetPaint(paint) => s.set_paint(l, ctx, me, paint),
            SocialAsk::SetStation(base) => s.set_station(l, ctx, me, base.map(|b| b.to_string())),

            SocialAsk::AskMentor(yes) => s.ask_for_mentor(l, ctx, me, yes),
            SocialAsk::Teach(yes) => s.offer_to_teach(l, ctx, me, yes),
            SocialAsk::EndLesson => {
                let student = s.lesson_with(me).ok_or(Refusal::Gone)?.0;
                s.end_lesson(l, ctx, me, self.together.get(&student).map_or(0, |t| t.0))
            }
            SocialAsk::Rate { who, stars } => s.rate(l, ctx, me, known(who)?, stars),
            SocialAsk::WearLook { look, on } => s.wear_look(l, ctx, me, &look, on),
        }?;
        self.dirty.extend(shows);
        if waits {
            self.tell_teachers();
        }
        Ok(())
    }

    /// Once a second: what ran out of time, who has been away too long, and where the party is.
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, now: u64) -> Result<(), SocialError> {
        let done = self.social.update(jobs.ledger_mut(), now).and_then(|()| self.drop_the_absent(jobs, town, now)).and_then(|()| self.teach(jobs, town, now));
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
                now_at = crew.iter().filter(|a| **a != me && !self.social.blocked(me, **a)).map(|a| if town.worlds_apart(me, *a) { elsewhere(&places[a]) } else { places[a].clone() }).collect();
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
        self.told.retain(|a, _| town.is_on(*a));
        done
    }

    fn whereabouts(&self, town: &impl Town, of: AccountId) -> Whereabouts {
        let (at, doing) = town.whereabouts(of);
        let mark = self.social.party_of(of).and_then(|(_, p)| p.markers.get(&of)).map(|m| Marked { at: m.at, label: m.label.clone() });
        Whereabouts { who: who(of), at, doing, mark }
    }

    /// Lessons begin when someone who teaches takes a seat beside a student who asked, and end when
    /// the two part.
    fn teach<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, now: u64) -> Result<(), SocialError> {
        let fresh = |now| Ctx::new(TxId(rand::random()), now);
        let online = town.online();
        self.here.retain(|a, _| town.is_on(*a));
        for me in &online {
            let (since, day) = self.here.entry(*me).or_insert((now, 0));
            if now >= *since + A_VISIT && *day != now / 86_400 {
                self.social.played(jobs.ledger_mut(), fresh(now), *me)?;
                *day = now / 86_400;
            }
            // The tenth job makes someone a teacher.
            if !self.settled.contains(me) && !is_new(jobs, town, *me) {
                self.settled.insert(*me);
                self.dirty.insert(*me);
            }
            let Some(student) = town.rides_with(*me).filter(|s| self.social.person(*s).is_some_and(|p| p.asking)) else {
                self.not_yet.remove(me);
                continue;
            };
            if !self.may_teach(*me, now) || !self.social.person(*me).is_some_and(|p| p.teaches) {
                continue;
            }
            // What they signed before is still paid, so it has to be done first.
            let owing = town.abroad(*me).and_then(|a| a.rides_with).map_or_else(|| jobs.owe_each_other(*me, student), |r| r.1);
            if owing {
                if self.not_yet.insert(*me, student) != Some(student) {
                    self.tell_both(*me, student, |with, teaching| LessonNews::NotYet { with, teaching });
                }
                continue;
            }
            match self.social.start_lesson(jobs.ledger_mut(), fresh(now), *me, student) {
                Ok(_) => {
                    let minutes = self.social.rules().mentor.lesson_minutes as u32;
                    self.tell_both(*me, student, |with, teaching| LessonNews::Began { with, teaching, minutes });
                    self.tell_teachers();
                }
                Err(SocialError::Refused(_)) => {}
                Err(e) => return Err(e),
            }
        }
        let all: Vec<_> = self.social.lessons().collect();
        self.parted.retain(|s, _| all.iter().any(|l| l.0 == *s));
        self.counts.retain(|s| all.iter().any(|l| l.0 == *s));
        self.together.retain(|s, _| all.iter().any(|l| l.0 == *s));
        self.not_yet.retain(|m, _| town.is_on(*m));
        let enough = self.social.rules().mentor.lesson_minutes * 60;
        for (student, lesson) in all {
            let near = town.apart(lesson.mentor, student) <= TOGETHER;
            let (sum, last) = self.together.entry(student).or_insert((0, now));
            *sum += if near && !self.parted.contains_key(&student) { now.saturating_sub(*last) } else { 0 };
            *last = now;
            let sum = *sum;
            if !near {
                let since = *self.parted.entry(student).or_insert(now);
                if now >= since + PARTED {
                    self.social.end_lesson(jobs.ledger_mut(), fresh(now), student, sum)?;
                }
                continue;
            }
            self.parted.remove(&student);
            if sum >= enough && self.counts.insert(student) {
                self.tell_both(lesson.mentor, student, |with, teaching| LessonNews::Counts { with, teaching });
            }
        }
        Ok(())
    }

    fn may_teach(&self, who: AccountId, now: u64) -> bool {
        self.settled.contains(&who) && !self.social.paused(who, now)
    }

    fn tell_both(&mut self, mentor: AccountId, student: AccountId, news: impl Fn(String, bool) -> LessonNews) {
        self.dirty.extend([mentor, student]);
        for (to, with, teaching) in [(mentor, student, true), (student, mentor, false)] {
            let news = news(self.name(with), teaching);
            self.out.push((to, SocialNews::Lesson(news)));
        }
    }

    /// Covers those who left and those who never came back after a restart.
    fn drop_the_absent<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, now: u64) -> Result<(), SocialError> {
        let gone: BTreeSet<AccountId> =
            self.social.parties().flat_map(|(_, p)| &p.members).map(|m| m.0).filter(|a| !town.is_on(*a)).collect();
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
                        self.dirty.extend(p.invited.keys().filter(|a| !self.social.has_blocked(**a, p.leader)));
                        if let Some(m) = p.members.first() {
                            self.dirty.extend(self.social.crew_of(m.0));
                        }
                    }
                }
                Notice::CompanyChanged { company } => self.company_changed(company),
                Notice::Reloaded => {
                    self.wars_reloaded();
                    self.dirty.extend(town.online());
                    town.online().into_iter().for_each(|a| self.show_looks(town, a));
                    self.changed.extend(town.online().into_iter().filter_map(|a| Some(self.social.company_of(a)?.0)));
                }
                Notice::WarChanged { war } => self.war_changed(war),
                Notice::WarOver { war, winner } => self.war_over(war, winner),
                Notice::ItemMoved { item } => self.wars.moved(item),
                Notice::LookEarned { to, look } => {
                    self.dirty.insert(to);
                    self.out.push((to, SocialNews::Lesson(LessonNews::Earned { look })));
                }
                Notice::LooksChanged { who } => {
                    self.dirty.insert(who);
                    self.show_looks(town, who);
                }
                Notice::LessonOver { mentor, student, counted } => {
                    self.parted.remove(&student);
                    self.counts.remove(&student);
                    self.together.remove(&student);
                    self.tell_both(mentor, student, |with, teaching| LessonNews::Over { with, teaching, counted });
                }
            }
        }
    }

    fn show_looks(&mut self, town: &impl Town, who: AccountId) {
        if let Some(body) = town.body(who) {
            let looks = self.social.person(who).map_or(Vec::new(), |p| p.wears.iter().cloned().collect());
            self.seen.push((body, SocialNews::Wears { who: body, looks }));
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
        if town.is_on(me) {
            let circle = Box::new(self.circle(town, me, now));
            self.out.push((me, SocialNews::Circle(circle)));
        }
    }

    fn name(&self, a: AccountId) -> String {
        self.social.person(a).map(|p| p.name.clone()).filter(|n| !n.is_empty()).unwrap_or_else(|| "Someone".into())
    }

    fn circle(&self, town: &impl Town, me: AccountId, now: u64) -> Circle {
        let s = &self.social;
        let contact = |a: &AccountId, online: bool| Contact { who: who(*a), name: self.name(*a), online, body: body_for(town, me, *a).filter(|_| online) };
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
            friends: mine.friends.iter().map(|a| contact(a, town.is_on(*a))).collect(),
            asking: mine.asked_by.iter().map(|a| contact(a, false)).collect(),
            played_with: met.iter().filter(|a| !mine.friends.contains(a) && !s.blocked(me, **a)).take(MOST_MET).map(|a| contact(a, false)).collect(),
            blocked: mine.blocked.iter().map(|a| contact(a, false)).collect(),
            lends: mine.lends,
            parties,
            invites: s.invites(me, now).map(|(id, p)| invite(id, p.leader, self.name(p.leader))).collect(),
            link,
            company: s.company_of(me).map(|(id, x)| CompanyTag { id, name: x.name.clone(), tag: x.tag.clone() }),
            offers: s.company_offers(me, now).map(|(id, x)| invite(id, x.invited[&me].by, x.name.clone())).collect(),
            founding_fee: s.rules().company.founding_fee,
            lessons: self.lessons(town, me, &mine, now),
        }
    }

    fn lessons(&self, town: &impl Town, me: AccountId, mine: &tl_social::Person, now: u64) -> Lessons {
        let s = &self.social;
        // Whether someone is online is only for friends, but whoever asks for a mentor waits here.
        let contact = |a: AccountId| Contact { who: who(a), name: self.name(a), online: false, body: None };
        let waits = |a: &AccountId| *a != me && town.is_on(*a) && !s.blocked(me, *a);
        let teaches = mine.teaches && self.may_teach(me, now);
        Lessons {
            asking: mine.asking,
            teaches: mine.teaches,
            may_teach: self.settled.contains(&me),
            paused: s.paused(me, now),
            now: s.lesson_with(me).map(|(student, l)| {
                let teaching = l.mentor == me;
                LessonCard { with: contact(if teaching { student } else { l.mentor }), teaching, counts: self.counts.contains(&student) }
            }),
            waiting: if teaches { s.asking().into_iter().filter(waits).take(MOST_WAITING).map(contact).collect() } else { Vec::new() },
            mentors: mine.mentors.iter().filter(|(_, t)| t.lessons > 0).map(|(a, t)| Taught { who: who(*a), name: self.name(*a), stars: t.stars }).collect(),
            students: mine.students,
            stayed: mine.stayed,
            // To the half, so that friends of the mentor cannot work out what one other student said.
            stars: s.stars(me).map(|x| (x * 2.0).round() as f32 / 2.0),
            looks: mine.looks.iter().cloned().collect(),
            wears: mine.wears.iter().cloned().collect(),
        }
    }

    /// Someone who blocked them, in a party linked with theirs, looks offline.
    fn mate(&self, town: &impl Town, me: AccountId, a: AccountId, share: u16) -> Mate {
        Mate { who: who(a), name: self.name(a), body: body_for(town, me, a).filter(|_| !self.social.blocked(me, a)), share, lends: self.social.person(a).is_some_and(|p| p.lends) }
    }

    fn card<S: Storage>(&self, jobs: &Jobs<S>, town: &impl Town, me: AccountId) -> Option<CompanyCard> {
        let (id, x) = self.social.company_of(me)?;
        Some(CompanyCard {
            company: CompanyTag { id, name: x.name.clone(), tag: x.tag.clone() },
            bank: jobs.ledger().credits(company_account(id)),
            ranks: x.ranks.iter().map(|r| RankCard { name: r.name.clone(), may: r.may.iter().copied().collect(), daily: r.daily }).collect(),
            members: x.members.iter().map(|(a, m)| Colleague { who: who(*a), name: self.name(*a), rank: m.rank, online: town.is_on(*a) && !self.social.blocked(me, *a) }).collect(),
            // The game adds these, which stand in the world.
            ships: Vec::new(),
            bases: Vec::new(),
            paint: x.paint.clone(),
            here: true,
        })
    }
}
