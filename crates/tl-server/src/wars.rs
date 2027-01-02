//! Wars between companies in the running game: what players ask for, who hears what, and the score. The
//! rules are in `tl-social`; `war_world.rs` sees what happens in the world.
//!
//! Nobody is told what is in another company's bank or who of it is online. The score is saved by the
//! minute, so a crash loses less than a minute and counts nothing twice.

use super::*;
use tl_core::{war::*, ItemId};
use tl_jobs::{MOST_SHIPS, SHIP_STORE};
use tl_social::{Goal, Phase, Stake, Terms, War};

/// More time than this between two looks means that the server stood still, seconds. It counts for nobody.
const GAP: u64 = 5;
/// After a start, people have this long to come back before an empty place is lost, seconds.
const COME_BACK: u64 = 300;
/// How often it is saved that a side still has a place, seconds.
const SEEN_EVERY: u64 = 60;
/// Warnings before the start and before the end, seconds.
const BEFORE_START: u64 = 300;
const BEFORE_END: [u64; 2] = [3600, 600];
/// The most companies in one answer.
const MOST_LISTED: usize = 100;
/// The most ships a company can own.
const MOST_HELD: usize = 40;

pub struct Wars {
    /// Places that can be fought over: their keys and names.
    sites: Vec<WarSite>,
    /// Each war as it was when people last heard of it.
    known: BTreeMap<u64, War>,
    /// Whose board is out of date.
    stale: BTreeSet<AccountId>,
    /// When someone was last sent a list.
    listed: BTreeMap<AccountId, u64>,
    moved: Vec<ItemId>,
    opened: u64,
    last: u64,
    holds: BTreeMap<u64, Hold>,
}

/// A place in a war, since the server started.
#[derive(Default)]
struct Hold {
    /// The side that alone has somebody there.
    alone: Option<usize>,
    /// Seconds held by each side and not scored yet.
    secs: [u64; 2],
    /// For taking a station: when it was last saved that its holder is there, and the seconds that do not
    /// count since.
    saved: u64,
    lost: u64,
}

impl Wars {
    pub(super) fn new(social: &Social, now: u64) -> Self {
        Self { sites: Vec::new(), known: social.wars().map(|(id, w)| (id, w.clone())).collect(), stale: BTreeSet::new(), listed: BTreeMap::new(), moved: Vec::new(), opened: now, last: now, holds: BTreeMap::new() }
    }
    pub(super) fn moved(&mut self, item: ItemId) {
        self.moved.push(item);
    }
}

fn site(goal: &Goal) -> Option<&str> {
    match goal {
        Goal::HoldPlace { site } | Goal::TakeStation { site, .. } => Some(site),
        Goal::SinkCargo => None,
    }
}

/// What a player wrote, for the one on side `mine`.
fn read_terms(t: WarTerms, mine: usize) -> Terms {
    let goal = match t.goal {
        WarGoal::HoldPlace { site } => Goal::HoldPlace { site },
        WarGoal::SinkCargo => Goal::SinkCargo,
        WarGoal::TakeStation { site, hours } => Goal::TakeStation { site, hours: hours.into() },
    };
    let mut stakes = [t.yours, t.theirs].map(|s| Stake { credits: s.credits, items: s.ships });
    if mine == 1 {
        stakes.swap(0, 1);
    }
    Terms { goal, hours: t.hours.into(), allies: t.allies.into(), stakes }
}

fn short(seconds: u64) -> u32 {
    seconds.min(u32::MAX.into()) as u32
}

fn write_terms(t: &Terms, mine: usize) -> WarTerms {
    let goal = match &t.goal {
        Goal::HoldPlace { site } => WarGoal::HoldPlace { site: site.clone() },
        Goal::SinkCargo => WarGoal::SinkCargo,
        Goal::TakeStation { site, hours } => WarGoal::TakeStation { site: site.clone(), hours: short(*hours) },
    };
    let stake = |i: usize| WarStake { credits: t.stakes[i].credits, ships: t.stakes[i].items.clone() };
    WarTerms { goal, hours: short(t.hours), allies: t.allies.min(u16::MAX.into()) as u16, yours: stake(mine), theirs: stake(1 - mine) }
}

impl Circles {
    /// Which places can be fought over.
    pub fn contest(&mut self, sites: Vec<WarSite>) {
        self.wars.sites = sites;
    }
    /// The places that running wars are fought over now.
    pub fn contested(&self, now: u64) -> BTreeSet<String> {
        self.social.wars().filter(|(_, w)| w.runs(now)).filter_map(|(_, w)| site(&w.terms.goal)).map(str::to_owned).collect()
    }
    /// Things that changed hands since the last call.
    pub fn take_moved(&mut self) -> Vec<ItemId> {
        std::mem::take(&mut self.wars.moved)
    }

    /// One that cannot be dealt with yet.
    pub fn moved_later(&mut self, item: ItemId) {
        self.wars.moved(item);
    }

    pub(super) fn list_wars<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, me: AccountId, now: u64, find: &str) -> Result<(), SocialError> {
        if self.wars.listed.insert(me, now) == Some(now) {
            return Err(Refusal::Busy.into());
        }
        self.show_wars(jobs, town, me, now);
        if let Some((mine, _)) = self.social.company_of(me).filter(|(_, x)| x.may(me, Right::War)) {
            let find = find.trim().to_lowercase();
            let fights = |id: u64| self.social.wars_of(mine).any(|(_, w)| w.sides.iter().any(|s| s.company == id));
            let mut all: Vec<_> = self.social.company_ids().filter(|id| *id != mine && !fights(*id)).filter_map(|id| self.tag(id)).collect();
            all.retain(|t| t.name.to_lowercase().contains(&find) || t.tag.to_lowercase().contains(&find));
            all.sort_by(|a, b| a.name.cmp(&b.name));
            all.truncate(MOST_LISTED);
            self.out.push((me, SocialNews::War(WarNews::Companies(all))));
        }
        Ok(())
    }

    fn tag(&self, id: u64) -> Option<CompanyTag> {
        self.social.company(id).map(|x| CompanyTag { id, name: x.name.clone(), tag: x.tag.clone() })
    }

    pub(super) fn war_ask<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, me: AccountId, whom: Option<AccountId>, ask: WarAsk) -> Result<(), SocialError> {
        let done = self.carry_out_war(jobs, town, ctx, me, whom, ask);
        self.sort_notices(town, ctx.now);
        // After a refusal too: what they were looking at may be out of date.
        self.wars.stale.remove(&me);
        self.show_wars(jobs, town, me, ctx.now);
        done
    }

    fn carry_out_war<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, me: AccountId, whom: Option<AccountId>, ask: WarAsk) -> Result<(), SocialError> {
        let my_side = |s: &Self, war: u64| {
            let w = s.social.war(war).ok_or(Refusal::Gone)?;
            let mine = s.social.company_of(me).ok_or(Refusal::NotAllowed)?.0;
            let i = w.sides.iter().position(|x| x.company == mine).ok_or(Refusal::NotAllowed)?;
            Ok::<_, Refusal>((i, w.sides[1 - i].company))
        };
        let place = |s: &Self, t: &Terms| match site(&t.goal) {
            Some(key) if !s.wars.sites.iter().any(|x| x.key == key) => Err(Refusal::Invalid),
            _ => Ok(()),
        };
        match ask {
            WarAsk::List { .. } => {}
            WarAsk::Offer { against, terms } => {
                let terms = read_terms(terms, 0);
                place(self, &terms)?;
                let mine = self.social.company_of(me).ok_or(Refusal::Gone)?.0;
                self.social.offer_war(jobs.ledger_mut(), ctx, me, against, terms)?;
                let war = self.social.wars_of(mine).find(|(_, w)| w.sides[1].company == against).map_or(0, |(id, _)| id);
                self.tell_speakers(war, against, mine, WarTold::Offered);
            }
            WarAsk::Change { war, terms } => {
                let (i, them) = my_side(self, war)?;
                let terms = read_terms(terms, i);
                place(self, &terms)?;
                self.social.change_terms(jobs.ledger_mut(), ctx, me, war, terms)?;
                self.tell_speakers(war, them, self.my_company(me), WarTold::Changed);
            }
            WarAsk::Refuse { war } => {
                let (_, them) = my_side(self, war)?;
                self.social.refuse_war(jobs.ledger_mut(), ctx, me, war)?;
                self.tell_speakers(war, them, self.my_company(me), WarTold::Refused);
            }
            WarAsk::Sign { war, terms } => {
                let (i, _) = my_side(self, war)?;
                self.social.sign_war(jobs.ledger_mut(), ctx, me, war, &read_terms(terms, i))?;
                let starts_in = short(self.social.rules().war.notice_minutes * 60);
                self.tell_war(war, |_| Some(WarTold::Signed { starts_in }));
                // The stakes came out of both banks.
                self.changed.extend(self.social.war(war).into_iter().flat_map(|w| w.sides.iter().map(|s| s.company)));
            }
            WarAsk::GiveUp { war } => drop(self.social.surrender(jobs.ledger_mut(), ctx, me, war)?),
            WarAsk::AskAlly { war, .. } => {
                let them = whom.ok_or(Refusal::Gone)?;
                self.social.ask_ally(jobs.ledger_mut(), ctx, me, war, them)?;
            }
            WarAsk::Join { war, company } => {
                self.social.join_war(jobs.ledger_mut(), ctx, me, war, company)?;
                let side = self.social.war(war).and_then(|w| w.sides.iter().position(|s| s.company == company));
                let who = self.name(me);
                self.tell_war(war, |i| Some(WarTold::Joined { who: who.clone(), yours: Some(i) == side }));
            }
            WarAsk::Leave { war } => drop(self.social.leave_war(jobs.ledger_mut(), ctx, me, war)?),
            WarAsk::GiveShip(ship) => {
                // Ships of someone in another copy of the world are in that copy's books.
                if town.abroad(me).is_some() {
                    return Err(Refusal::TooFar.into());
                }
                let first = jobs.player(me).is_some_and(|p| p.first_ship == ship);
                if is_new(jobs, town, me) || first || !jobs.ships_of(me).iter().any(|s| s.0 == ship) {
                    return Err(Refusal::NotAllowed.into());
                }
                let held = self.social.company_of(me).map_or(0, |(id, _)| jobs.ships_of(company_account(id)).len());
                if held >= MOST_HELD {
                    return Err(Refusal::NoSpace.into());
                }
                self.social.give_from_store(jobs.ledger_mut(), ctx, me, ship, SHIP_STORE)?;
            }
            WarAsk::TakeShip(ship) => {
                if town.abroad(me).is_some() {
                    return Err(Refusal::TooFar.into());
                }
                let mine = self.social.company_of(me).ok_or(Refusal::Gone)?.0;
                if !jobs.ships_of(company_account(mine)).iter().any(|s| s.0 == ship) {
                    return Err(Refusal::Gone.into());
                }
                if jobs.ships_of(me).len() >= MOST_SHIPS {
                    return Err(Refusal::NoSpace.into());
                }
                self.social.take_to_store(jobs.ledger_mut(), ctx, me, ship, SHIP_STORE)?;
            }
        }
        Ok(())
    }

    fn my_company(&self, me: AccountId) -> u64 {
        self.social.company_of(me).map_or(0, |c| c.0)
    }

    // Who hears what

    fn tell_speakers(&mut self, war: u64, company: u64, them: u64, what: WarTold) {
        let (Some(x), Some(them)) = (self.social.company(company), self.tag(them)) else { return };
        let to: Vec<_> = x.members.keys().filter(|a| x.may(**a, Right::War)).copied().collect();
        self.out.extend(to.into_iter().map(|a| (a, SocialNews::War(WarNews::Told { war, them: them.name.clone(), what: what.clone() }))));
    }

    /// Something for everyone who fights on either side, by the side.
    fn tell_war(&mut self, war: u64, what: impl Fn(usize) -> Option<WarTold>) {
        let Some(w) = self.social.war(war).or_else(|| self.wars.known.get(&war)) else { return };
        for i in 0..2 {
            let (Some(what), Some(them)) = (what(i), self.tag(w.sides[1 - i].company)) else { continue };
            let to: Vec<_> = self.fighters(w, i);
            self.out.extend(to.into_iter().map(|a| (a, SocialNews::War(WarNews::Told { war, them: them.name.clone(), what: what.clone() }))));
        }
    }
    fn fighters(&self, w: &War, i: usize) -> Vec<AccountId> {
        let s = &w.sides[i];
        let members = self.social.company(s.company).into_iter().flat_map(|x| x.members.keys().copied());
        members.chain(s.allies.iter().filter(|a| a.1.is_none()).map(|a| *a.0)).collect()
    }
    /// Everyone with this war on their board.
    fn concerned(&self, w: &War) -> Vec<AccountId> {
        let more = w.sides.iter().flat_map(|s| s.allies.keys().chain(&s.asked).chain(s.quit.keys()).copied());
        self.fighters(w, 0).into_iter().chain(self.fighters(w, 1)).chain(more).collect()
    }

    pub(super) fn war_changed(&mut self, war: u64) {
        let (was, now) = (self.wars.known.get(&war), self.social.war(war));
        let all: Vec<_> = was.into_iter().chain(now).flat_map(|w| self.concerned(w)).collect();
        self.wars.stale.extend(all);
        match now.cloned() {
            Some(w) => drop(self.wars.known.insert(war, w)),
            None => drop(self.wars.known.remove(&war)),
        }
    }

    /// Whoever joins a company takes on its wars.
    pub(super) fn company_changed(&mut self, company: u64) {
        let wars: Vec<u64> = self.social.wars_of(company).map(|w| w.0).collect();
        wars.into_iter().for_each(|w| self.war_changed(w));
        self.changed.insert(company);
    }

    pub(super) fn war_over(&mut self, war: u64, winner: Option<u64>) {
        let Some(sides) = self.wars.known.get(&war).map(|w| [w.sides[0].company, w.sides[1].company]) else { return };
        self.tell_war(war, |i| Some(winner.map_or(WarTold::Draw, |x| if x == sides[i] { WarTold::Won } else { WarTold::Lost })));
        self.war_changed(war);
        self.changed.extend(sides);
    }

    pub(super) fn wars_reloaded(&mut self) {
        let old = std::mem::take(&mut self.wars.known);
        self.wars.known = self.social.wars().map(|(id, w)| (id, w.clone())).collect();
        let all: Vec<_> = old.values().chain(self.wars.known.values()).flat_map(|w| self.concerned(w)).collect();
        self.wars.stale.extend(all);
    }

    /// For someone who has just joined the game.
    pub(super) fn war_greeting<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, me: AccountId, now: u64) {
        let board = self.war_board(jobs, town, me, now);
        if board.wars.is_empty() {
            return;
        }
        let runs = board.wars.iter().filter(|c| matches!((c.phase, c.part), (WarPhase::On { .. }, WarPart::Member | WarPart::Ally)));
        self.out.extend(runs.map(|c| (me, SocialNews::War(WarNews::Told { war: c.id, them: c.them.name.clone(), what: WarTold::Runs }))));
        self.out.push((me, SocialNews::War(WarNews::Board(Box::new(board)))));
    }

    fn show_wars<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, me: AccountId, now: u64) {
        let board = self.war_board(jobs, town, me, now);
        self.out.push((me, SocialNews::War(WarNews::Board(Box::new(board)))));
    }

    fn war_board<S: Storage>(&self, jobs: &Jobs<S>, town: &impl Town, me: AccountId, now: u64) -> WarBoard {
        let (s, r) = (&self.social, &self.social.rules().war);
        let firm = s.company_of(me);
        let may = |right| firm.is_some_and(|(_, x)| x.may(me, right));
        let ships = |of: AccountId, not: Option<ItemId>| {
            // A company's can also be staked where they stand at a port.
            let parked = |ship| firm.is_some_and(|f| company_account(f.0) == of) && jobs.ledger().holder(ship).is_some_and(|h| matches!(h.place, tl_ledger::Place::Site(_)));
            let all = jobs.ships_of(of).into_iter().filter(|x| (jobs.in_store(x.0) || parked(x.0)) && Some(x.0) != not);
            all.map(|(ship, model)| WarShip { ship, model }).collect::<Vec<_>>()
        };
        WarBoard {
            wars: s.wars().filter_map(|(id, w)| self.war_card(jobs, id, w, me, now)).collect(),
            sites: self.wars.sites.clone(),
            limits: WarLimits { notice_minutes: short(r.notice_minutes), shortest_hours: short(r.shortest_hours), longest_hours: short(r.longest_hours), most_allies: r.most_allies.min(u16::MAX.into()) as u16, quitter_hours: short(r.quitter_hours) },
            may: may(Right::War),
            stakes: firm.is_some_and(|(_, x)| x.head() == Some(me)),
            may_take: may(Right::Remove),
            hold: firm.map_or(Vec::new(), |(id, _)| ships(company_account(id), None)),
            own: if firm.is_some() && !is_new(jobs, town, me) { ships(me, jobs.player(me).map(|p| p.first_ship)) } else { Vec::new() },
        }
    }

    fn war_card<S: Storage>(&self, jobs: &Jobs<S>, id: u64, w: &War, me: AccountId, now: u64) -> Option<WarCard> {
        let s = &self.social;
        let until = |i: usize| w.sides[i].quit.get(&me).copied().into_iter().chain(w.sides[i].allies.get(&me).copied().flatten()).max().filter(|t| *t > now);
        // Nobody hears from someone they blocked.
        let asks = |i: &usize| w.sides[*i].asked.contains(&me) && s.company(w.sides[*i].company).is_some_and(|x| !x.members.keys().any(|a| x.may(*a, Right::War) && s.has_blocked(me, *a)));
        let (i, part) = if let Some(i) = s.fights_for(w, me) {
            (i, if self.my_company(me) == w.sides[i].company { WarPart::Member } else { WarPart::Ally })
        } else if let Some((i, t)) = (0..2).find_map(|i| Some((i, until(i)?))) {
            let ends = if let Phase::Signed { ends, .. } = w.phase { ends } else { t };
            (i, WarPart::Left { seconds: short(t.min(ends).saturating_sub(now)) })
        } else {
            ((0..2).find(asks)?, WarPart::Asked)
        };
        let (you, them) = (self.tag(w.sides[i].company)?, self.tag(w.sides[1 - i].company)?);
        let speaks = part == WarPart::Member && s.company(you.id).is_some_and(|x| x.may(me, Right::War));
        let left = |t: u64| short(t.saturating_sub(now));
        let person = |a: AccountId, left: Option<u32>| WarPerson { who: who(a), name: self.name(a), left };
        let others = |i: usize| {
            let side = &w.sides[i];
            let hired = side.allies.iter().filter(|(_, t)| t.is_none_or(|t| t > now)).map(|(a, t)| person(*a, t.map(left)));
            hired.chain(side.quit.iter().filter(|(_, t)| **t > now).map(|(a, t)| person(*a, Some(left(*t))))).collect()
        };
        let model = |ship: &ItemId| jobs.item(*ship).and_then(|x| if let tl_jobs::ItemKind::Ship { model } = &x.kind { Some(WarShip { ship: *ship, model: model.clone() }) } else { None });
        let held = self.wars.holds.get(&id);
        let holder = match (&w.terms.goal, w.holder) {
            (Goal::TakeStation { .. }, Some((x, since))) => Some((usize::from(x), now.saturating_sub(since))),
            (Goal::HoldPlace { .. }, _) => held.and_then(|h| h.alone.map(|x| (x, h.secs[x]))),
            _ => None,
        };
        Some(WarCard {
            id,
            you,
            them,
            part,
            speaks,
            may_risk: speaks && s.may_stake(w.sides[i].company, me, &w.terms.stakes[i]),
            terms: write_terms(&w.terms, i),
            ships: w.terms.stakes.iter().flat_map(|x| &x.items).filter_map(model).collect(),
            phase: match w.phase {
                Phase::Offered { to, lapses, .. } => WarPhase::Offered { yours: usize::from(to) == i, lapses_in: left(lapses) },
                Phase::Signed { starts, ends } if now < starts => WarPhase::Notice { starts_in: left(starts), ends_in: left(ends) },
                Phase::Signed { ends, .. } => WarPhase::On { ends_in: left(ends) },
            },
            score: [w.sides[i].score, w.sides[1 - i].score],
            holder: holder.map(|(x, secs)| WarHolder { yours: x == i, seconds: short(secs) }),
            others: [others(i), others(1 - i)],
            asked: if matches!(part, WarPart::Member) { w.sides[i].asked.iter().map(|a| person(*a, None)).collect() } else { Vec::new() },
        })
    }

    // The score

    /// Once a second, after `step`. `standing` is everyone alive at a place that is fought over.
    pub fn step_wars<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, now: u64, standing: &BTreeMap<AccountId, String>) -> Result<(), SocialError> {
        let last = std::mem::replace(&mut self.wars.last, now);
        self.war_warnings(last, now);
        let running: Vec<u64> = self.social.wars().filter(|(_, w)| w.runs(now) && site(&w.terms.goal).is_some()).map(|w| w.0).collect();
        self.wars.holds.retain(|id, _| running.contains(id));
        let mut done = Ok(());
        for id in running {
            // One that cannot be saved must not hold up the others.
            done = done.and(self.look_at_place(jobs, id, now, now.saturating_sub(last), standing));
        }
        self.sort_notices(town, now);
        for me in std::mem::take(&mut self.wars.stale).into_iter().filter(|a| town.is_on(*a)) {
            self.show_wars(jobs, town, me, now);
        }
        self.wars.listed.retain(|_, at| *at >= now);
        done
    }

    fn look_at_place<S: Storage>(&mut self, jobs: &mut Jobs<S>, id: u64, now: u64, gap: u64, standing: &BTreeMap<AccountId, String>) -> Result<(), SocialError> {
        let fresh = || Ctx::new(TxId(rand::random()), now);
        let Some(w) = self.social.war(id) else { return Ok(()) };
        let Some(key) = site(&w.terms.goal) else { return Ok(()) };
        let mut there = [false; 2];
        for (who, _) in standing.iter().filter(|s| s.1 == key) {
            self.social.fights_for(w, *who).into_iter().for_each(|i| there[i] = true);
        }
        let alone = (there[0] != there[1]).then_some(usize::from(there[1]));
        let companies = [w.sides[0].company, w.sides[1].company];
        let scores = [w.sides[0].score, w.sides[1].score];
        let (holder, seen, take) = (w.holder, w.seen, if let Goal::TakeStation { hours, .. } = w.terms.goal { Some(hours * 3600) } else { None });
        // What had been saved before this start; the time since then counts for nobody.
        let before = holder.map_or(now, |h| seen.unwrap_or(h.1).max(h.1).min(now));
        let h = self.wars.holds.entry(id).or_insert_with(|| Hold { saved: before, lost: (now - before).saturating_sub(gap), ..Hold::default() });
        let changed = std::mem::replace(&mut h.alone, alone) != alone;
        let Some(hours) = take else {
            if let Some(i) = alone {
                h.secs[i] += if changed || gap > GAP { 0 } else { gap };
                let minutes = h.secs[i] / 60;
                if minutes > 0 {
                    // The id comes from the score before it, so that the same minute is never saved twice.
                    let tx = TxId(derive_id("war.minute", &[id.into(), i as u128, scores[i].into()]));
                    self.social.score_war(jobs.ledger_mut(), Ctx::new(tx, now), id, companies[i], minutes)?;
                    self.wars.holds.get_mut(&id).into_iter().for_each(|h| h.secs[i] %= 60);
                }
            }
            if changed {
                self.war_changed(id);
            }
            return Ok(());
        };
        if let Some((_, since)) = holder.filter(|x| Some(usize::from(x.0)) == alone) {
            h.lost += if gap > GAP { gap } else { 0 };
            let wins = now >= since + h.lost + hours;
            if now >= h.saved + SEEN_EVERY || h.lost > 0 || wins {
                let lost = h.lost;
                self.social.station_seen(jobs.ledger_mut(), fresh(), id, lost)?;
                self.wars.holds.get_mut(&id).into_iter().for_each(|h| (h.saved, h.lost) = (now, 0));
            }
            return Ok(());
        }
        // Everyone was thrown out by a restart: they get a moment to come back.
        if holder.is_some() && !there[0] && !there[1] && now < self.wars.opened + COME_BACK {
            h.lost += gap;
            return Ok(());
        }
        if holder.is_none() && alone.is_none() {
            return Ok(());
        }
        (h.saved, h.lost) = (now, 0);
        self.social.station_held(jobs.ledger_mut(), fresh(), id, alone.map(|i| companies[i]))?;
        if alone.is_some() && self.social.war(id).is_some_and(|w| w.holder.is_some()) {
            self.social.station_seen(jobs.ledger_mut(), fresh(), id, 0)?;
        }
        Ok(())
    }

    fn war_warnings(&mut self, last: u64, now: u64) {
        let passed = |t: u64| last < t && t <= now;
        let mut say = Vec::new();
        for (id, w) in self.social.wars() {
            let Phase::Signed { starts, ends } = w.phase else { continue };
            if passed(starts) {
                say.push((id, WarTold::Begun));
            } else if passed(starts.saturating_sub(BEFORE_START)) {
                say.push((id, WarTold::StartsIn { seconds: short(starts - now.min(starts)) }));
            }
            if let Some(t) = BEFORE_END.iter().rev().find(|t| passed(ends.saturating_sub(**t)) && ends - *t > starts) {
                say.push((id, WarTold::EndsIn { seconds: short(*t) }));
            }
        }
        for (id, what) in say {
            self.tell_war(id, |_| Some(what.clone()));
            self.war_changed(id);
        }
    }

    /// `by` destroyed a ship of `on` with this many kilograms aboard.
    pub fn cargo_sunk<S: Storage>(&mut self, jobs: &mut Jobs<S>, now: u64, by: AccountId, on: AccountId, kg: u64) -> Result<(), SocialError> {
        let wars: Vec<_> = self.social.wars_between(by, on, now).filter(|(_, w, _)| w.terms.goal == Goal::SinkCargo).map(|(id, w, i)| (id, w.sides[i].company)).collect();
        for (war, company) in wars.into_iter().filter(|_| kg > 0) {
            self.social.score_war(jobs.ledger_mut(), Ctx::new(TxId(rand::random()), now), war, company, kg)?;
        }
        Ok(())
    }
}
