//! Mentors fly in the spare seat and show new players round. They earn looks and nothing else, and
//! cannot take anything from their student.

use crate::{Change, Ctx, Notice, Social, SocialError};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use tl_core::{msg::Refusal, AccountId};
use tl_ledger::{Ledger, Outcome, Storage};
use tl_match::Contacts;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Lesson {
    pub mentor: AccountId,
    pub started: u64,
}

/// What the student side remembers of one mentor.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Taught {
    /// When the first lesson that was long enough ended.
    pub first: u64,
    pub last: u64,
    /// Long enough to count.
    pub lessons: u32,
    /// 1 to 5. Only ever shown to others as part of an average.
    pub stars: Option<u8>,
    /// The mentor earns rewards for this student.
    pub counted: bool,
    /// On how many days the student has played since `first`.
    pub visits: u32,
    /// The mentor has had the reward for a student who stayed.
    pub stayed: bool,
}

/// What this crate remembers of one player.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Person {
    /// As last seen, to show while they are away.
    pub name: String,
    /// Always both ways round.
    pub friends: BTreeSet<AccountId>,
    /// Who would like to be their friend.
    pub asked_by: BTreeSet<AccountId>,
    pub blocked: BTreeSet<AccountId>,
    pub met: Contacts,
    /// Their party may fly their ships.
    pub lends: bool,
    /// As a student: waiting for a mentor.
    pub asking: bool,
    /// Since when, so that whoever waits longest is shown first.
    pub asked_at: u64,
    /// Offers to teach.
    pub teaches: bool,
    pub lesson: Option<Lesson>,
    pub mentors: BTreeMap<AccountId, Taught>,
    /// The last day seen playing.
    pub seen: u64,
    /// As a mentor: has given a proper lesson, and how many students and stayers counted.
    pub taught: bool,
    pub students: u32,
    pub stayed: u32,
    /// Sum and number of ratings, now and when the average was last made public.
    pub(crate) stars: (u32, u32),
    pub(crate) shown: (u32, u32),
    /// When that was.
    pub(crate) shown_at: u64,
    /// Paint, patches and jackets earned. They cannot be sold or given away.
    pub looks: BTreeSet<String>,
    /// Those of `looks` they have on, at most one of each [`kind`]. For the eye only: no other rule reads this.
    pub wears: BTreeSet<String>,
}

/// `patch`, `paint` or `jacket`: the first word of a look's key.
pub fn kind(look: &str) -> &str {
    look.split('_').next().unwrap_or(look)
}

impl Social {
    pub fn person(&self, who: AccountId) -> Option<&Person> {
        self.people.get(&who)
    }
    /// Whether nothing here ties this person to anybody, so that they can go to another server and leave
    /// only their name behind.
    pub fn untied(&self, who: AccountId) -> bool {
        let plain = |p: &Person| Person { name: String::new(), seen: 0, ..p.clone() } == Person::default();
        self.people.get(&who).is_none_or(plain) && self.party_of(who).is_none() && self.company_of(who).is_none() && !self.pupils.contains_key(&who)
    }
    pub(crate) fn person_in<'c>(&self, c: &'c mut Change, who: AccountId) -> &'c mut Person {
        c.people.entry(who).or_default().get_or_insert_with(|| self.people.get(&who).cloned().unwrap_or_default())
    }

    /// Works out from `people` what is asked every second or by every trade.
    pub(crate) fn sort_mentors(&mut self) {
        (self.pupils, self.waiting, self.taught_now) = Default::default();
        let all: Vec<_> = self.people.keys().copied().collect();
        self.note_mentors(&all);
    }
    /// The same after these people changed.
    pub(crate) fn note_mentors(&mut self, changed: &[AccountId]) {
        for who in changed {
            let p = self.people.get(who);
            for m in p.into_iter().flat_map(|p| p.mentors.keys()) {
                self.pupils.entry(*m).or_default().insert(*who);
            }
            for (set, is) in [(&mut self.waiting, p.is_some_and(|p| p.asking)), (&mut self.taught_now, p.is_some_and(|p| p.lesson.is_some()))] {
                if is { set.insert(*who) } else { set.remove(who) };
            }
        }
    }

    /// Students waiting for a mentor, the first to ask first.
    pub fn asking(&self) -> Vec<AccountId> {
        let mut all: Vec<_> = self.waiting.iter().copied().collect();
        all.sort_by_key(|who| (self.people[who].asked_at, *who));
        all
    }
    pub fn ask_for_mentor<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, yes: bool) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let p = s.person_in(c, who);
            if yes && !p.asking {
                p.asked_at = ctx.now;
            }
            p.asking = yes;
            Ok(())
        })
    }

    pub fn offer_to_teach<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, yes: bool) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            s.person_in(c, who).teaches = yes;
            Ok(())
        })
    }

    /// Puts on a look they earned, instead of any other of its kind, or takes it off.
    pub fn wear_look<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, look: &str, on: bool) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let mine = s.people.get(&who).filter(|p| p.looks.contains(look)).ok_or(Refusal::NotAllowed)?;
            if mine.wears.contains(look) != on {
                let p = s.person_in(c, who);
                p.wears.retain(|w| kind(w) != kind(look));
                if on {
                    p.wears.insert(look.to_owned());
                }
                c.notices.push(Notice::LooksChanged { who });
            }
            Ok(())
        })
    }

    /// Students were not happy, so no new lessons for a while. After that the next few can judge again.
    pub fn paused(&self, mentor: AccountId, now: u64) -> bool {
        let until = self.people.get(&mentor).map_or(0, |p| p.shown_at + self.rules.mentor.pause_days * 86_400);
        now < until && self.stars(mentor).is_some_and(|a| a < self.rules.mentor.lowest_average)
    }

    /// Out of 5, once enough students have rated, and moving only when as many more have.
    pub fn stars(&self, mentor: AccountId) -> Option<f64> {
        let (sum, n) = self.people.get(&mentor)?.shown;
        (n > 0).then(|| f64::from(sum) / f64::from(n))
    }

    /// Starts a lesson. The server calls this when the mentor takes the spare seat in the ship of a
    /// student who asked, and checks that the mentor knows the game well enough.
    pub fn start_lesson<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, mentor: AccountId, student: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            if mentor == student || s.paused(mentor, ctx.now) || s.blocked(mentor, student) {
                return Err(Refusal::NotAllowed);
            }
            if s.lesson_with(mentor).is_some() || s.lesson_with(student).is_some() {
                return Err(Refusal::Busy);
            }
            let p = s.person_in(c, student);
            if !p.asking {
                return Err(Refusal::Gone);
            }
            p.asking = false;
            p.lesson = Some(Lesson { mentor, started: ctx.now });
            p.mentors.entry(mentor).or_default().last = ctx.now;
            Ok(())
        })
    }

    /// The lesson this person gives or takes, and its student.
    pub fn lesson_with(&self, who: AccountId) -> Option<(AccountId, Lesson)> {
        self.lessons().find(|(student, x)| *student == who || x.mentor == who)
    }

    /// Either of them ends the lesson, by leaving the seat or saying goodbye. `together` is how many
    /// seconds of it they spent near each other.
    pub fn end_lesson<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, together: u64) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let (student, lesson) = s.lesson_with(who).ok_or(Refusal::Gone)?;
            let p = s.person_in(c, student);
            p.lesson = None;
            // So that friends who all teach each other gain little by it.
            let counts = !p.taught && p.mentors.values().filter(|t| t.counted).count() < s.rules.mentor.mentors_counted;
            let t = p.mentors.entry(lesson.mentor).or_default();
            t.last = ctx.now;
            let counted = together >= s.rules.mentor.lesson_minutes * 60;
            if counted {
                t.lessons += 1;
                // Each student counts once, so two friends cannot earn a jacket between them.
                if t.lessons == 1 {
                    (t.first, t.counted) = (ctx.now, counts);
                    let m = s.person_in(c, lesson.mentor);
                    m.taught = true;
                    if counts {
                        m.students += 1;
                        earn(lesson.mentor, m.students, &s.rules.mentor.lessons, c);
                    }
                }
            }
            c.notices.push(Notice::LessonOver { mentor: lesson.mentor, student, counted });
            Ok(())
        })
    }

    /// Everyone's lesson, by student.
    pub fn lessons(&self) -> impl Iterator<Item = (AccountId, Lesson)> + '_ {
        self.taught_now.iter().filter_map(|id| Some((*id, self.people.get(id)?.lesson?)))
    }
    /// The server was stopped, so nobody knows how long the lessons lasted. They earn nothing, and the
    /// students wait for a mentor again.
    pub fn cut_lessons<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx) -> Result<(), SocialError> {
        if self.lessons().next().is_none() {
            return Ok(());
        }
        self.act(l, ctx.tx, |s, _, c| {
            for (student, lesson) in s.lessons() {
                let p = s.person_in(c, student);
                (p.lesson, p.asking, p.asked_at) = (None, true, ctx.now);
                p.mentors.entry(lesson.mentor).or_default().last = ctx.now;
            }
            Ok(())
        })
        .map(|_| ())
    }

    /// The student rates a mentor, once they have had a proper lesson. A new rating replaces the old.
    pub fn rate<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, student: AccountId, mentor: AccountId, stars: u8) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            if !(1..=5).contains(&stars) {
                return Err(Refusal::Invalid);
            }
            let t = s.person_in(c, student).mentors.get_mut(&mentor).filter(|t| t.lessons > 0).ok_or(Refusal::NotAllowed)?;
            let old = t.stars.replace(stars);
            let m = s.person_in(c, mentor);
            m.stars.0 = m.stars.0 + u32::from(stars) - u32::from(old.unwrap_or(0));
            m.stars.1 += u32::from(old.is_none());
            if old.is_none() && m.stars.1 >= m.shown.1 + s.rules.mentor.ratings_shown_from.max(1) {
                (m.shown, m.shown_at) = (m.stars, ctx.now);
            }
            Ok(())
        })
    }

    /// Call when someone has played for a while today. Mentors of students who are still here after a
    /// month get their bigger reward.
    pub fn played<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, _, c| {
            let today = ctx.now / 86_400;
            let Some(p) = s.people.get(&who).filter(|p| p.mentors.values().any(|t| t.counted) && p.seen != today) else { return Ok(()) };
            let r = &s.rules.mentor;
            let mut me = p.clone();
            me.seen = today;
            me.mentors.values_mut().filter(|t| t.counted).for_each(|t| t.visits = t.visits.saturating_add(1));
            let stayed = |t: &Taught| !t.stayed && t.counted && t.visits >= r.stays_visits && ctx.now >= t.first + r.stays_days * 86_400;
            let thanks: Vec<AccountId> = me.mentors.iter().filter(|(_, t)| stayed(t)).map(|(m, _)| *m).collect();
            thanks.iter().for_each(|m| me.mentors.entry(*m).or_default().stayed = true);
            c.people.insert(who, Some(me));
            for mentor in thanks {
                let m = s.person_in(c, mentor);
                m.stayed += 1;
                earn(mentor, m.stayed, &r.stayed, c);
            }
            Ok(())
        })
    }

    /// One of them blocked the other, so their lesson is over and counts for nothing.
    pub(crate) fn break_off(&self, a: AccountId, b: AccountId, now: u64, c: &mut Change) {
        let Some((student, x)) = self.lesson_with(a).filter(|(s, x)| (*s, x.mentor) == (a, b) || (*s, x.mentor) == (b, a)) else { return };
        let p = self.person_in(c, student);
        p.lesson = None;
        p.mentors.entry(x.mentor).or_default().last = now;
        c.notices.push(Notice::LessonOver { mentor: x.mentor, student, counted: false });
    }

    /// False if `taker` is teaching `owner`, or did so lately. The server must ask this before money,
    /// cargo or ships pass from `owner` to `taker` in any way: gifts, swaps, sales, contracts, shared
    /// pay, picking up crates and flying ships away.
    pub fn may_take(&self, taker: AccountId, owner: AccountId, now: u64) -> bool {
        let Some(t) = self.people.get(&owner).and_then(|p| Some((p, p.mentors.get(&taker)?))) else { return true };
        let teaching = t.0.lesson.is_some_and(|x| x.mentor == taker);
        !teaching && now >= t.1.last + self.rules.mentor.hands_off_days * 86_400
    }
    /// Everyone who may not take from this person now, and everyone they may not take from.
    pub fn hands_off(&self, who: AccountId, now: u64) -> (Vec<AccountId>, Vec<AccountId>) {
        let from_me = self.people.get(&who).into_iter().flat_map(|p| p.mentors.keys()).filter(|m| !self.may_take(**m, who, now)).copied().collect();
        let from_them = self.pupils.get(&who).into_iter().flatten().filter(|s| !self.may_take(who, **s, now)).copied().collect();
        (from_me, from_them)
    }
    /// True if everyone `takers` holds for may take from everyone in `owners`.
    pub(crate) fn may_all_take<'a>(&self, takers: impl Fn(AccountId) -> bool, owners: impl IntoIterator<Item = &'a AccountId>, now: u64) -> bool {
        let mentors = |owner| self.people.get(owner).into_iter().flat_map(|p| p.mentors.keys());
        owners.into_iter().all(|o| mentors(o).all(|m| !takers(*m) || self.may_take(*m, *o, now)))
    }
}

fn earn(who: AccountId, count: u32, rewards: &[(u32, String)], c: &mut Change) {
    for (_, look) in rewards.iter().filter(|r| r.0 == count) {
        let Some(Some(p)) = c.people.get_mut(&who) else { return };
        if p.looks.insert(look.clone()) {
            c.notices.push(Notice::LookEarned { to: who, look: look.clone() });
        }
    }
}
