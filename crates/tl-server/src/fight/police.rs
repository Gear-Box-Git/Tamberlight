//! What the law does between a crime and an arrest: guards who come when an area is tense or an
//! outlaw is about, stops and their outcomes, calls to marshals, and the wanted list.

use super::*;
use data::When;
use npc::Of;
use rand::RngCore;
use std::collections::BTreeSet;
use tl_core::{fight::{StopAnswer, StopEnd, StopWhy, WantedRow}, test::LawScene, Velocity};
use tl_law::{
    chase::LEFT_ALONE,
    marshal::{Cause as StopCause, Rank},
    stop::{answer, scan_chance, Answer, Load, Outcome as Ended},
    Crime, Level, Relation, Report, MINUTE,
};
use tl_ledger::{Holder, MINT};

/// Seconds to answer a stop, and the first of them, in which nobody is taken to be walking off.
const TO_ANSWER: u64 = 20;
const TO_HALT: u64 = 4;
/// Seconds to answer a patrol ship.
const TO_ANSWER_HER: u64 = 30;
/// Going further than this from where they were stopped is running, metres.
const WALKS_OFF: f64 = 12.0;
/// How near a marshal has to be to stop someone, and a guard to look at what they carry, metres.
pub(super) const STOP_REACH: f64 = 15.0;
const GUARD_LOOKS: f64 = 8.0;
/// A scan is good for this long, seconds. Looking again sooner would show the same.
const SCAN_LASTS: i64 = 60;
/// The strength of a scanner, as `tl-law` counts it.
const SCANNER: i64 = 600;
/// A call stays open this long, and is answered within this many metres.
const CALL_LASTS: i64 = 5 * MINUTE;
const CALL_REACH: f64 = 40.0;
/// Guards who were sent for look this far around their post, metres.
const SENT_FOR: f64 = 150.0;
/// Seconds between two calls that tell them where to look.
const BRIEFED: u64 = 15;
/// If somebody always has the place in sight, they come anyway after this much longer, seconds, but
/// never nearer to anyone than this, metres.
const ANYWAY: i64 = 20;
const NOT_ON_TOP: f64 = 10.0;
/// The most names on the wanted list.
const LISTED: usize = 30;

/// Who stops a ship: nobody on foot.
const NOBODY: AccountId = AccountId(0);

/// Someone who has been stopped and not answered yet.
struct Stopped {
    by: AccountId,
    why: StopWhy,
    load: Load,
    at: Pose,
    since: Tick,
    /// Stopped by a patrol ship while flying this one.
    flying: Option<Flying>,
}

/// A ship told to hold still. Whatever her pilot says is acted on once the patrol is alongside.
#[derive(Clone, Copy)]
struct Flying {
    ship: EntityId,
    said: Option<(StopAnswer, TxId)>,
}

/// How a ship's stop stands.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ShipStop {
    /// Nothing said yet.
    Waits,
    /// They have answered, or had their chance to, and the patrol may come alongside.
    Board,
    /// It is over, in this way.
    Over(StopEnd),
}

/// What a look at someone's goods showed.
struct Scan {
    load: Load,
    /// Carried by hand, where a guard can see it.
    in_hands: bool,
    shows: bool,
    until: i64,
}

struct Call {
    id: u64,
    crime: String,
    by: AccountId,
    name: String,
    area: &'static str,
    at: Pose,
    since: i64,
    answered: BTreeSet<AccountId>,
}

/// Safe to lose on a restart.
#[derive(Default)]
pub struct Police {
    stopped: BTreeMap<AccountId, Stopped>,
    /// When each person may be stopped again over what they carry.
    alone: BTreeMap<AccountId, i64>,
    scans: BTreeMap<AccountId, Scan>,
    calls: Vec<Call>,
    last_call: u64,
    /// Outlaws in the world who are free, the area they are in and since when.
    at_large: BTreeMap<AccountId, (&'static str, i64)>,
    locked_down: BTreeSet<&'static str>,
    /// What each marshal was last told of those near them.
    suspects: BTreeMap<AccountId, BTreeMap<EntityId, StopWhy>>,
    list: Vec<WantedRow>,
    /// Ships wrongly fired on, by whom and when.
    blame: BTreeMap<EntityId, (AccountId, Tick)>,
    /// Goes up when the list changes.
    edition: u64,
    /// Whose goods are to be taken from them. The game sees to it.
    seized: Vec<AccountId>,
    /// Stops of ships that are over, by the ship.
    let_go: BTreeMap<EntityId, StopEnd>,
    /// How many officers have gone aboard ships, for their names in the books.
    pub(super) officers: u64,
}

/// How closely a search is made, 0 to 1000.
fn care(level: Level) -> i64 {
    match level {
        Level::Calm => 0,
        Level::Watch => 300,
        Level::Crackdown => 600,
        Level::Lockdown => 1000,
    }
}

impl Fight {
    /// Once a second, after players were told of their area.
    pub(super) fn police(&mut self, h: &mut Here) {
        // Calm returns to places where nobody is, too.
        for (area, ..) in law::AREAS {
            let _ = self.law.book.level(area, h.now);
        }
        self.find_outlaws(h);
        self.brief_again(h);
        self.guards_look(h);
        self.see_stops_through(h);
        self.tend_calls(h);
        self.call_up();
        self.brief_marshals(h);
        self.post_the_list(h);
        self.police.alone.retain(|_, t| *t > h.now);
        self.police.scans.retain(|_, s| s.until > h.now);
        let tick = h.tick().0;
        self.police.blame.retain(|_, b| tick < b.1.0 + 3600 * SECOND);
    }

    pub(super) fn area_of(&self, h: &Here, who: AccountId) -> &'static str {
        self.fighters.get(&who).map_or("open", |f| self.area_at(h, &f.foot.pose()))
    }

    /// Whose law holds here.
    pub(super) fn area_at(&self, h: &Here, pose: &Pose) -> &'static str {
        let out = outside(h.around, pose);
        let near = law::area(h.around.outside_frame(&out));
        if near != "open" {
            return near;
        }
        let there = h.around.world.change_frame(&out, &Velocity::default(), FrameId::System, h.tick());
        there.map_or("open", |(p, _)| law::beyond(h.around.world, p.pos, h.tick(), &self.law.book))
    }

    /// Outlaws in the world who are free, the area they are in and since when.
    pub(super) fn police_at_large(&self) -> impl Iterator<Item = (AccountId, &'static str, i64)> + '_ {
        self.police.at_large.iter().map(|(w, (area, since))| (*w, *area, *since))
    }
    pub(super) fn police_blame(&mut self, ship: EntityId, by: AccountId, tick: Tick) {
        self.police.blame.insert(ship, (by, tick));
    }
    pub(super) fn police_blamed(&self, ship: EntityId) -> Option<(AccountId, Tick)> {
        self.police.blame.get(&ship).copied()
    }

    /// The Kind of roll `tl-law` asks for.
    fn roll(&mut self) -> i64 {
        i64::from(self.rng.next_u32() % 1000)
    }

    // Guards

    fn find_outlaws(&mut self, h: &Here) {
        let mut now = BTreeMap::new();
        for (who, f) in self.fighters.iter().filter(|(_, f)| !f.is_npc() && f.online && !f.body.is_dead()) {
            if !self.law.book.is_outlaw(*who) || self.law.prison.block(*who).is_some() {
                continue;
            }
            let area = self.area_at(h, &f.foot.pose());
            let since = self.police.at_large.get(who).filter(|a| a.0 == area).map_or(h.now, |a| a.1);
            now.insert(*who, (area, since));
        }
        self.police.at_large = now;
    }

    /// The outlaw that guards of this post would be sent for, and for how long they could have come.
    fn sent_for(&self, h: &Here, post: &npc::Post) -> Option<(AccountId, i64)> {
        let pose = &post.pose;
        let area = law::area(pose.frame);
        let arrive = self.law.book.known(area).arrive;
        // Of the four hangars, those come who are in the same one or the nearest.
        let nearest = |at: &Pose| {
            let far = |p: &npc::Post| apart(h.around, at, &p.place);
            self.posts.iter().filter(|p| p.when == When::SentFor).all(|p| far(p) > far(post) - 1.0)
        };
        let here = |w: &AccountId| self.fighters.get(w).map(|f| f.foot.pose()).is_some_and(|at| apart(h.around, &at, pose) < SENT_FOR && nearest(&at));
        let late = |(w, (a, since)): (&AccountId, &(&str, i64))| (*a == area && here(w)).then_some((*w, h.now - since - arrive));
        self.police.at_large.iter().filter_map(late).filter(|l| l.1 >= 0).max_by_key(|l| l.1)
    }

    /// Whether someone should stand at this post now.
    fn wants_guard(&self, h: &Here, post: &npc::Post) -> bool {
        match post.when {
            When::Always => true,
            When::From(level) => self.law.book.known(law::area(post.pose.frame)).level >= level,
            When::SentFor => self.sent_for(h, post).is_some(),
        }
    }

    /// Whether no player would see somebody come or go there.
    fn unseen(&self, h: &Here, pose: &Pose) -> bool {
        let there = FootState { frame: pose.frame, pos: pose.pos, basis: pose.rot, ..FootState::new(pose.frame, pose.pos, DVec3::Y, 0.0) };
        self.fighters.values().filter(|f| !f.is_npc() && f.online).all(|f| {
            let far = apart(h.around, &f.foot.pose(), pose);
            far > 120.0 || (far > 8.0 && !in_view(h.around, &f.foot, &there))
        })
    }

    /// Whether the next one may step up to this post, which is empty.
    pub(super) fn may_come(&self, h: &Here, post: &npc::Post) -> bool {
        if post.when == When::Always {
            return true;
        }
        if !self.wants_guard(h, post) {
            return false;
        }
        let clear = |metres: f64| self.fighters.values().filter(|f| !f.is_npc()).all(|f| apart(h.around, &f.foot.pose(), &post.pose) > metres);
        self.unseen(h, &post.pose) || (self.sent_for(h, post).is_some_and(|s| s.1 > ANYWAY) && clear(NOT_ON_TOP))
    }

    /// A guard who was sent for knows whom to look for.
    pub(super) fn briefed(&mut self, h: &Here, guard: AccountId, post: usize) {
        let busy = self.fighters.get(&guard).and_then(|f| f.mind.as_ref()).is_none_or(|m| m.foe.is_some());
        if self.posts[post].when != When::SentFor || busy {
            return;
        }
        let Some((foe, _)) = self.sent_for(h, &self.posts[post]) else { return };
        let at = self.fighters[&foe].foot.pose();
        if let Some(m) = self.fighters.get_mut(&guard).and_then(|f| f.mind.as_mut()) {
            (m.foe, m.last, m.seen) = (Some(foe), Some(at), h.tick());
        }
    }

    /// Guards who were sent for and have lost sight of them hear now and then where they were last seen.
    fn brief_again(&mut self, h: &Here) {
        if (h.tick().0 / SECOND).is_multiple_of(BRIEFED) {
            let all: Vec<_> = self.fighters.iter().filter_map(|(w, f)| if let Of::Post(i) = f.mind.as_ref()?.of { Some((*w, i)) } else { None }).collect();
            all.into_iter().for_each(|(w, i)| self.briefed(h, w, i));
        }
    }

    /// Guards whom nobody needs any more go off when nobody is looking.
    pub(super) fn stand_down(&mut self, h: &Here) {
        let idle = |f: &Fighter| f.mind.as_ref().is_some_and(|m| m.foe.is_none()) && f.body.is_up();
        let spare = |(who, f): (&AccountId, &Fighter)| {
            let Of::Post(i) = f.mind.as_ref()?.of else { return None };
            (self.posts[i].when != When::Always && idle(f) && !self.wants_guard(h, &self.posts[i]) && self.unseen(h, &f.foot.pose())).then_some(*who)
        };
        let gone: Vec<_> = self.fighters.iter().filter_map(spare).collect();
        gone.iter().for_each(|w| drop(self.fighters.remove(w)));
    }

    /// Seconds until another takes this guard's place.
    pub(super) fn guard_back(&self, post: &npc::Post, usual: i64) -> i64 {
        if self.data.kinds[&post.kind].side == Side::Law { self.law.book.known(law::area(post.pose.frame)).arrive.min(usual) } else { usual }
    }

    // Goods

    /// Players near enough to the law that what they carry matters, and who were not looked at lately.
    pub fn to_scan(&self, h: &Here) -> Vec<AccountId> {
        let law: Vec<_> = self.fighters.iter().filter(|(a, f)| f.able(h.tick()) && (self.side(**a) == Some(Side::Law) || self.law.office.on_shift(**a))).collect();
        let near = |who: AccountId, f: &Fighter| law.iter().any(|(a, l)| **a != who && l.foot.frame == f.foot.frame && l.foot.pos.distance(f.foot.pos) < STOP_REACH);
        let fresh = |who: &AccountId| !self.police.scans.contains_key(who) && self.law.prison.block(*who).is_none();
        self.fighters.iter().filter(|(w, f)| !f.is_npc() && f.online && fresh(w) && near(**w, f)).map(|(w, _)| *w).collect()
    }

    /// What the game found on one of them.
    pub fn scanned(&mut self, h: &Here, who: AccountId, load: Load, in_hands: bool) {
        if load.kg <= 0 {
            return;
        }
        let level = self.law.book.known(self.area_of(h, who)).level;
        let shows = self.scan_shows(&load, level);
        self.police.scans.insert(who, Scan { load, in_hands, shows, until: h.now + SCAN_LASTS });
    }

    pub(super) fn scan_shows(&mut self, load: &Load, level: Level) -> bool {
        load.kg > 0 && self.roll() < scan_chance(load, SCANNER + care(level) * 4 / 10)
    }

    pub(super) fn police_busy(&self, who: AccountId) -> bool {
        self.police.alone.contains_key(&who) || self.police.stopped.contains_key(&who)
    }

    pub fn take_seized(&mut self) -> Vec<AccountId> {
        std::mem::take(&mut self.police.seized)
    }

    // Stops

    /// Why this person may be stopped, as far as anyone can see.
    fn why(&self, by: AccountId, on: AccountId, area: &str) -> Option<StopWhy> {
        if self.law.prison.block(on).is_some() {
            return None;
        }
        if self.law.book.is_outlaw(on) {
            return Some(StopWhy::Wanted);
        }
        if self.law.book.sentence(on) > 0 || self.alarm.contains_key(&on) {
            return Some(StopWhy::Report);
        }
        if self.police.alone.contains_key(&on) {
            return None;
        }
        if self.police.scans.get(&on).is_some_and(|s| s.shows) {
            return Some(StopWhy::Goods);
        }
        let tense = self.law.book.known(area).level >= Level::Crackdown;
        (tense && self.law.office.rank(by) >= Some(Rank::Captain)).then_some(StopWhy::Checkpoint)
    }

    /// A marshal stops someone. Without a cause it is refused, and counts against the marshal.
    pub(super) fn stop(&mut self, h: &mut Here, who: AccountId, on: EntityId, hot: Option<Load>) -> Result<(), Refusal> {
        let on = self.beside(who, on)?;
        let (me, them) = (&self.fighters[&who], &self.fighters[&on]);
        if on == who || them.is_npc() || apart(h.around, &me.foot.pose(), &them.foot.pose()) > STOP_REACH {
            return Err(Refusal::TooFar);
        }
        // Whoever flies answers to the patrols outside, and has no hand free for this.
        if them.seated || self.police.stopped.contains_key(&on) {
            return Err(Refusal::Busy);
        }
        let area = self.area_of(h, on);
        let alone = self.police.alone.contains_key(&on);
        let why = self.why(who, on, area).or((hot.is_some() && !alone).then_some(StopWhy::Goods));
        if why.is_none() && alone {
            return Err(Refusal::Busy); // they were searched a moment ago, which the marshal could not know
        }
        let cause = why.map(|w| match w {
            StopWhy::Wanted => StopCause::Wanted,
            StopWhy::Report => StopCause::FitsReport,
            StopWhy::Goods => StopCause::ScanHit,
            StopWhy::Checkpoint => StopCause::Checkpoint,
        });
        self.law.unsaved = true;
        self.law.office.stop(who, on, cause, area, &mut self.law.book, h.now).map_err(|_| Refusal::NotAllowed)?;
        self.law.acts.entry(who).or_default().push(h.now);
        let load = hot.or(self.police.scans.get(&on).map(|s| s.load)).unwrap_or_default();
        self.halt(h, who, on, why.expect("allowed"), load);
        Ok(())
    }

    fn halt(&mut self, h: &Here, by: AccountId, on: AccountId, why: StopWhy, load: Load) {
        let fine = match why {
            StopWhy::Wanted | StopWhy::Report => self.law.book.owed(on),
            // A search that finds nothing costs nothing.
            _ if load.kg <= 0 => 0,
            StopWhy::Goods | StopWhy::Checkpoint => self.law.book.spec().crime(Crime::Smuggling).fine,
        };
        let (id, at) = (self.fighters[&by].id, self.fighters[&on].foot.pose());
        self.police.stopped.insert(on, Stopped { by, why, load, at, since: h.tick(), flying: None });
        self.me(on, FightEvent::Stopped { by: id, why, seconds: TO_ANSWER as f32, fine });
    }

    /// Whom this guard or marshal has stopped.
    pub(super) fn stopped_by(&self, by: AccountId) -> Option<AccountId> {
        self.police.stopped.iter().find(|(_, s)| s.by == by).map(|(on, _)| *on)
    }

    /// Guards stop whoever walks past them with goods that are not theirs to have.
    fn guards_look(&mut self, h: &Here) {
        let guards: Vec<_> = self.fighters.iter().filter(|(a, f)| self.side(**a) == Some(Side::Law) && f.able(h.tick()) && f.mind.as_ref().is_some_and(|m| m.foe.is_none() && m.kind != warder::KIND)).collect();
        let mut caught = Vec::new();
        for (who, s) in self.police.scans.iter().filter(|(w, s)| s.shows && s.in_hands && !self.police.alone.contains_key(w) && !self.police.stopped.contains_key(w)) {
            let Some(f) = self.fighters.get(who).filter(|f| f.able(h.tick()) && !f.seated) else { continue };
            let sees = |g: &&(&AccountId, &Fighter)| apart(h.around, &g.1.foot.pose(), &f.foot.pose()) < GUARD_LOOKS && in_view(h.around, &g.1.foot, &f.foot);
            if let Some((guard, _)) = guards.iter().find(sees) {
                caught.push((**guard, *who, s.load));
            }
        }
        for (guard, who, load) in caught {
            self.halt(h, guard, who, StopWhy::Goods, load);
        }
    }

    /// The player says what they do about being stopped.
    pub(super) fn answer(&mut self, h: &mut Here, who: AccountId, tx: TxId, how: StopAnswer) -> Result<(), Refusal> {
        let s = self.police.stopped.get_mut(&who).ok_or(Refusal::Gone)?;
        if let Some(f) = s.flying.as_mut().filter(|_| how != StopAnswer::Run) {
            f.said = Some((how, tx));
            return Ok(());
        }
        self.answer_now(h, who, tx, how)
    }

    fn answer_now(&mut self, h: &mut Here, who: AccountId, tx: TxId, how: StopAnswer) -> Result<(), Refusal> {
        let s = self.police.stopped.get(&who).ok_or(Refusal::Gone)?;
        if matches!(s.why, StopWhy::Wanted | StopWhy::Report) {
            return match how {
                StopAnswer::Pay => {
                    self.pay_fines(h, who, tx)?;
                    self.stop_over(h, who, StopEnd::Fined);
                    Ok(())
                }
                StopAnswer::Run => {
                    self.runs(h, who);
                    Ok(())
                }
                // There is nothing to talk about. They can give up.
                StopAnswer::Talk | StopAnswer::Hide => Err(Refusal::NotAllowed),
            };
        }
        let load = s.load;
        let care = care(self.law.book.known(self.area_of(h, who)).level);
        let roll = self.roll();
        let how = match how {
            StopAnswer::Pay => Answer::Pay,
            StopAnswer::Talk => Answer::Talk,
            StopAnswer::Hide => Answer::Hide,
            StopAnswer::Run => Answer::Run,
        };
        match answer(how, &load, care, roll) {
            Ended::Waved => self.stop_over(h, who, StopEnd::Waved),
            Ended::Fined => {
                let fine = self.law.book.spec().crime(Crime::Smuggling).fine;
                self.settle(h, who, tx, |_, _| Some((Entry::credits(Holder::wallet(who), Holder::wallet(MINT), fine).to_vec(), ())))?;
                self.police.seized.push(who);
                self.stop_over(h, who, StopEnd::Fined);
            }
            Ended::Caught => {
                let area = self.area_of(h, who);
                self.law.report(Crime::Smuggling, who, None, area, false, vec![(Witness::Scan, false)], h.now);
                self.police.seized.push(who);
                self.stop_over(h, who, StopEnd::Caught);
            }
            Ended::Chase => self.runs(h, who),
        }
        Ok(())
    }

    fn stop_over(&mut self, h: &Here, who: AccountId, how: StopEnd) {
        let Some(stop) = self.police.stopped.remove(&who) else { return };
        if let Some(f) = stop.flying {
            self.police.let_go.insert(f.ship, how);
        }
        if matches!(how, StopEnd::Waved | StopEnd::Fined | StopEnd::Caught) {
            self.police.alone.insert(who, h.now + LEFT_ALONE);
            self.police.scans.remove(&who);
        }
        self.me(who, FightEvent::StopOver { how });
    }

    fn runs(&mut self, h: &Here, who: AccountId) {
        let area = self.area_of(h, who);
        let crime = self.law.report(Crime::FleeingAStop, who, None, area, false, vec![(Witness::Scan, false)], h.now);
        self.stop_over(h, who, StopEnd::Ran);
        if let Some((_, crime)) = crime {
            self.alarm.insert(who, Tick(h.tick().0 + ALARM));
            let Some(at) = self.fighters.get(&who).map(|f| outside(h.around, &f.foot.pose())) else { return };
            self.raise(h, crime, who, at, area);
        }
    }

    /// A patrol ship tells a pilot to hold still.
    pub fn stop_ship(&mut self, h: &Here, ship: EntityId, who: AccountId, by: EntityId, why: StopWhy, load: Load) {
        let Some(f) = self.fighters.get(&who) else { return };
        let fine = if load.kg > 0 { self.law.book.spec().crime(Crime::Smuggling).fine } else { 0 };
        self.police.let_go.remove(&ship);
        let flying = Some(Flying { ship, said: None });
        self.police.stopped.insert(who, Stopped { by: NOBODY, why, load, at: f.foot.pose(), since: h.tick(), flying });
        self.me(who, FightEvent::Stopped { by, why, seconds: TO_ANSWER_HER as f32, fine });
    }

    pub fn ship_stop(&self, ship: EntityId, tick: Tick) -> ShipStop {
        let Some(s) = self.police.stopped.values().find(|s| s.flying.is_some_and(|f| f.ship == ship)) else {
            return ShipStop::Over(self.police.let_go.get(&ship).copied().unwrap_or(StopEnd::Off));
        };
        let answered = s.flying.is_some_and(|f| f.said.is_some()) || tick.0 > s.since.0 + TO_ANSWER_HER * SECOND;
        if answered { ShipStop::Board } else { ShipStop::Waits }
    }

    /// The patrol is alongside, and what the pilot said is acted on. Silence is a search.
    pub fn board_ship(&mut self, h: &mut Here, ship: EntityId) {
        let Some((who, said)) = self.ship_stopped_who(ship) else { return };
        let (how, tx) = said.unwrap_or((StopAnswer::Hide, TxId(rand::random())));
        if self.answer_now(h, who, tx, how).is_err() {
            // They cannot pay after all.
            let _ = self.answer_now(h, who, TxId(rand::random()), StopAnswer::Hide);
        }
    }

    /// She did not stop.
    pub fn ship_runs(&mut self, h: &Here, ship: EntityId) {
        if let Some((who, _)) = self.ship_stopped_who(ship) {
            self.runs(h, who);
        }
    }

    /// The patrol went away, or somebody else has her now.
    pub fn let_ship_go(&mut self, h: &Here, ship: EntityId) {
        if let Some((who, _)) = self.ship_stopped_who(ship) {
            self.stop_over(h, who, StopEnd::Off);
        }
        self.police.let_go.remove(&ship);
    }

    /// Whether a patrol ship waits for their answer, which they give over the radio.
    pub(super) fn flying_stopped(&self, who: AccountId) -> bool {
        self.police.stopped.get(&who).is_some_and(|s| s.flying.is_some())
    }

    /// Whether a patrol has told this ship to hold still, and is not done with her.
    pub(super) fn ship_is_stopped(&self, ship: EntityId) -> bool {
        self.ship_stopped_who(ship).is_some()
    }

    pub(super) fn stopped_pilot(&self, ship: EntityId) -> Option<AccountId> {
        self.ship_stopped_who(ship).map(|s| s.0)
    }

    fn ship_stopped_who(&self, ship: EntityId) -> Option<(AccountId, Option<(StopAnswer, TxId)>)> {
        self.police.stopped.iter().find_map(|(w, s)| s.flying.filter(|f| f.ship == ship).map(|f| (*w, f.said)))
    }

    /// Somebody who ran was caught with this aboard.
    pub fn caught_running(&mut self, h: &Here, who: AccountId, load: &Load) {
        if load.kg > 0 {
            let area = self.area_of(h, who);
            self.law.report(Crime::Smuggling, who, None, area, false, vec![(Witness::Scan, false)], h.now);
            self.police.seized.push(who);
            self.me(who, FightEvent::StopOver { how: StopEnd::Caught });
        }
        self.police.alone.insert(who, h.now + LEFT_ALONE);
    }

    /// Ends stops that somebody walked away from, gave up in, or never answered.
    fn see_stops_through(&mut self, h: &mut Here) {
        let now = h.tick().0;
        let all: Vec<_> = self.police.stopped.keys().copied().collect();
        for who in all {
            let s = &self.police.stopped[&who];
            let Some(f) = self.fighters.get(&who).filter(|f| f.online && f.body.is_up() && !f.given_up) else {
                self.stop_over(h, who, StopEnd::Off);
                continue;
            };
            if s.flying.is_some() {
                continue; // the patrol ship sees to it
            }
            let on_it = self.fighters.get(&s.by).is_some_and(|b| b.able(h.tick()) && apart(h.around, &b.foot.pose(), &f.foot.pose()) < 4.0 * STOP_REACH);
            let (here, went) = (f.foot.pose(), now - s.since.0);
            if apart(h.around, &here, &s.at) > WALKS_OFF {
                self.runs(h, who);
            } else if !on_it {
                self.stop_over(h, who, StopEnd::Off);
            } else if went < TO_HALT * SECOND {
                self.police.stopped.get_mut(&who).expect("listed").at = here;
            } else if went > TO_ANSWER * SECOND {
                // Saying nothing is an answer too. Whoever is wanted and just stands there has refused.
                let silent = if matches!(s.why, StopWhy::Wanted | StopWhy::Report) { StopAnswer::Run } else { StopAnswer::Hide };
                let _ = self.answer(h, who, TxId(rand::random()), silent);
            }
        }
    }

    // Marshals

    pub fn on_shift(&self, who: AccountId) -> bool {
        self.law.office.on_shift(who)
    }

    /// Whether this marshal may take out a patrol ship of this kind now.
    pub fn may_borrow(&self, who: AccountId, model: &str) -> bool {
        let free = self.law.prison.block(who).is_none() && !self.law.book.is_outlaw(who);
        free && self.on_shift(who) && self.law.office.rank(who).is_some_and(|r| r.ships().contains(&model))
    }

    /// Everyone on shift and able to do something.
    fn on_duty(&self, tick: Tick) -> Vec<AccountId> {
        self.law.office.marshals().filter(|m| self.law.office.on_shift(*m) && self.fighters.get(m).is_some_and(|f| f.able(tick))).collect()
    }

    /// A crime has gone on record. Marshals on shift hear where.
    pub(super) fn raise(&mut self, h: &Here, crime: Crime, by: AccountId, pose: Pose, area: &'static str) {
        let name = self.law.names.get(&by).cloned().unwrap_or_default();
        self.police.last_call += 1;
        let call = Call { id: self.police.last_call, crime: format!("{crime:?}"), by, name, area, at: pose, since: h.now, answered: BTreeSet::new() };
        for m in self.on_duty(h.tick()).into_iter().filter(|m| *m != by) {
            self.me(m, call.news(h.now));
        }
        self.police.calls.push(call);
    }

    /// Someone goes on shift: what is going on right now.
    pub(super) fn open_calls(&mut self, h: &Here, who: AccountId) {
        let news: Vec<_> = self.police.calls.iter().filter(|c| c.by != who).map(|c| c.news(h.now)).collect();
        news.into_iter().for_each(|n| self.me(who, n));
    }

    fn tend_calls(&mut self, h: &Here) {
        self.police.calls.retain(|c| h.now - c.since < CALL_LASTS);
        let duty = if self.police.calls.is_empty() { Vec::new() } else { self.on_duty(h.tick()) };
        let mut came = Vec::new();
        for c in &mut self.police.calls {
            for m in duty.iter().filter(|m| **m != c.by) {
                if !c.answered.contains(m) && apart(h.around, &outside(h.around, &self.fighters[m].foot.pose()), &c.at) < CALL_REACH {
                    c.answered.insert(*m);
                    came.push((*m, c.id));
                }
            }
        }
        for (m, id) in came {
            self.law.office.answered_call(m);
            self.law.acts.entry(m).or_default().push(h.now);
            self.law.unsaved = true;
            self.me(m, FightEvent::Answered { id });
        }
    }

    fn call_up(&mut self) {
        for (area, _, name) in law::AREAS {
            let level = self.law.book.known(area).level;
            if level < Level::Lockdown {
                self.police.locked_down.remove(area);
            } else if self.police.locked_down.insert(area) {
                let online: Vec<_> = self.fighters.iter().filter(|(_, f)| !f.is_npc() && f.online).map(|(a, _)| *a).collect();
                for m in self.law.office.call_up(&online, level) {
                    self.me(m, FightEvent::CalledUp { area: name.into() });
                }
            }
        }
    }

    /// Tells marshals on shift whom near them they may stop, and why.
    fn brief_marshals(&mut self, h: &Here) {
        let duty = self.on_duty(h.tick());
        self.police.suspects.retain(|m, _| duty.contains(m));
        for m in duty {
            let me = &self.fighters[&m];
            let near = self.fighters.iter().filter(|(w, f)| **w != m && !f.is_npc() && f.online && !f.seated && !parted(f.copy, me.copy) && apart(h.around, &me.foot.pose(), &f.foot.pose()) < STOP_REACH && in_view(h.around, &me.foot, &f.foot));
            let now: BTreeMap<_, _> = near.filter_map(|(w, f)| Some((f.id, self.why(m, *w, self.area_of(h, *w))?))).collect();
            let was = self.police.suspects.insert(m, now.clone()).unwrap_or_default();
            for (id, why) in now.iter().filter(|(id, why)| was.get(id) != Some(why)) {
                self.me(m, FightEvent::Suspect { who: *id, why: Some(*why) });
            }
            for id in was.keys().filter(|id| !now.contains_key(id)) {
                self.me(m, FightEvent::Suspect { who: *id, why: None });
            }
        }
    }

    /// The wanted list, for everyone: outlaws who are in the world.
    fn post_the_list(&mut self, h: &Here) {
        self.law.forget_names();
        let row = |o: tl_law::Outlaw| {
            self.fighters.get(&o.who).filter(|f| f.online)?;
            Some(WantedRow {
                name: self.law.names.get(&o.who).cloned().unwrap_or_default(),
                bounty: o.bounty,
                crime: format!("{:?}", o.crime),
                area: law::area_name(&o.area).into(),
                minutes: ((h.now - o.at).max(0) / MINUTE) as u32,
            })
        };
        let list: Vec<_> = self.law.book.outlaws().into_iter().filter_map(row).take(LISTED).collect();
        let same = list.len() == self.police.list.len() && list.iter().zip(&self.police.list).all(|(a, b)| WantedRow { minutes: 0, ..a.clone() } == WantedRow { minutes: 0, ..b.clone() });
        if !same {
            self.police.edition += 1;
        }
        self.police.list = list;
        let edition = self.police.edition;
        let late: Vec<_> = self.fighters.iter_mut().filter(|(_, f)| !f.is_npc() && f.online && f.told.list != edition).map(|(w, f)| {
            f.told.list = edition;
            *w
        }).collect();
        for who in late {
            self.me(who, FightEvent::WantedList(self.police.list.clone()));
        }
    }
}

// For test worlds

/// Nobody: whom the tests blame for what nobody did.
const STRANGER: AccountId = AccountId(7);

impl Fight {
    pub fn law_scene(&mut self, h: &mut Here, who: AccountId, scene: LawScene) -> Result<(), Refusal> {
        let area = self.area_of(h, who);
        let at = self.fighters.get(&who).ok_or(Refusal::Gone)?.foot.pose();
        match scene {
            LawScene::Stopped => {
                let guards = self.fighters.iter().filter(|(a, f)| self.side(**a) == Some(Side::Law) && f.able(h.tick()) && f.foot.frame == at.frame);
                let guard = guards.min_by(|a, b| a.1.foot.pos.distance(at.pos).total_cmp(&b.1.foot.pos.distance(at.pos))).map(|g| *g.0).ok_or(Refusal::Gone)?;
                self.police.stopped.remove(&who);
                self.halt(h, guard, who, StopWhy::Goods, Load { kg: 40, hidden_kg: 40, papers: 400, ..Load::default() });
            }
            LawScene::Wanted => {
                let report = Report { area: area.into(), crime: Crime::Murder, by: who, victim: Some(AccountId(u128::from(h.tick().0) + 8)), relation: Relation::Strangers, witnesses: vec![(Witness::Camera, false)], taken: 0 };
                self.law.book.report(&report, h.now).map_err(|_| Refusal::Invalid)?;
                self.law.names.insert(who, self.fighters[&who].name.clone());
                let soon = h.now - self.law.book.known(area).arrive + 15;
                self.police.at_large.insert(who, (area, soon));
            }
            LawScene::Marshal => {
                let Law { book, office, .. } = &mut self.law;
                book.wipe(who);
                office.join(who, book, h.now).and_then(|()| office.set_shift(who, true, book, h.now)).map_err(|_| Refusal::NotAllowed)?;
                while office.rank(who) < Some(Rank::Captain) {
                    office.answered_call(who);
                }
                let away = Pose { pos: at.pos + at.rot * DVec3::new(0.0, 0.0, -60.0), ..at };
                self.police.last_call += 1;
                let call = Call { id: self.police.last_call, crime: "Murder".into(), by: STRANGER, name: "Somebody".into(), area, at: outside(h.around, &away), since: h.now, answered: BTreeSet::new() };
                self.me(who, call.news(h.now));
                self.police.calls.push(call);
            }
            LawScene::Lockdown => {
                self.law.book.set_points(area, i64::MAX, h.now);
                self.police.alone.remove(&who);
            }
            LawScene::Checkpoint => {
                let from = self.law.book.spec().level(Level::Crackdown).from;
                self.law.book.set_points(area, from + 20, h.now);
                self.police.alone.remove(&who);
            }
        }
        self.law.unsaved = true;
        Ok(())
    }
}

impl Call {
    fn news(&self, now: i64) -> FightEvent {
        FightEvent::Call { id: self.id, crime: self.crime.clone(), by: self.name.clone(), area: law::area_name(self.area).into(), at: self.at, seconds: (CALL_LASTS - (now - self.since)) as f32 }
    }
}
