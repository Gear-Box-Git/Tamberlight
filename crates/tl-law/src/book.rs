use crate::spec::{LevelSpec, LONGEST_MINUTES, SHORTEST_MINUTES};
use crate::{Crime, LawError, LawSpec, Level, Time, DAY, MINUTE};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::AccountId;
use tl_ledger::{Entry, Holder, MINT};

/// How long a former marshal still answers for the badge.
pub const BADGE_MEMORY: Time = 30 * DAY;
/// A hunter is paid for the same outlaw once in this time.
pub const PAIR_MEMORY: Time = 7 * DAY;

/// What told the police. Jammed ones say nothing.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Witness {
    Person,
    Camera,
    /// A patrol's or marshal's scan.
    Scan,
    DistressCall,
}

/// What offender and victim are to each other, from the social service.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Relation {
    Strangers,
    /// Friends, party, company, mentor and pupil, or the same household address.
    Linked,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Report {
    pub area: String,
    pub crime: Crime,
    pub by: AccountId,
    /// `None` for crimes against no one, such as smuggling.
    pub victim: Option<AccountId>,
    pub relation: Relation,
    /// Each witness, and whether its signal was jammed.
    pub witnesses: Vec<(Witness, bool)>,
    /// Worth of goods taken. The fine always costs more than the loot.
    pub taken: i64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Reported {
    /// Nobody told, or there is no law here.
    Unknown,
    /// On the record under this number. `points` were added to the area's threat.
    Recorded { id: u64, points: i64 },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct Offence {
    id: u64,
    area: String,
    crime: Crime,
    victim: Option<AccountId>,
    at: Time,
    fine: i64,
    /// Already includes the area's level when it happened.
    minutes: i64,
    bounty: i64,
    /// Between friends: a fine to pay, and nothing that guards or hunters come for.
    #[serde(default)]
    private: bool,
}

/// Someone the police are after, for the wanted list.
#[derive(Clone, Debug, PartialEq)]
pub struct Outlaw {
    pub who: AccountId,
    pub bounty: i64,
    /// Their latest crime that made them an outlaw, where and when.
    pub crime: Crime,
    pub area: String,
    pub at: Time,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Area {
    points: i64,
    /// When `points` was last brought up to date.
    at: Time,
    level: Level,
    /// No patrols, no tax, no records: the Grindstone.
    lawless: bool,
}

impl Offence {
    fn hunted(&self) -> bool {
        !self.private && (self.crime.is_serious() || self.crime == Crime::PrisonBreak)
    }
}

/// Everything the police know. Save it with the commits it belongs to.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct LawBook {
    spec: LawSpec,
    areas: BTreeMap<String, Area>,
    records: BTreeMap<AccountId, Vec<Offence>>,
    /// Serious crimes of the last day, as (time, offender, victim): used to spot small groups
    /// feeding the police.
    recent: Vec<(Time, AccountId, AccountId)>,
    /// (hunter, outlaw) pairs already paid.
    paid: BTreeMap<AccountId, BTreeMap<AccountId, Time>>,
    /// When each marshal last held a badge. Set by the marshal office.
    badges: BTreeMap<AccountId, Time>,
    dismissed: BTreeMap<AccountId, Time>,
    next: u64,
}

/// What the police of one world know of an honest person, for when they move to another. Whoever has
/// a record stays where it was made.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Papers {
    paid: BTreeMap<AccountId, Time>,
    badge: Option<Time>,
    dismissed: Option<Time>,
}

/// The result of bringing someone in.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Arrest {
    /// Time to serve, for [`crate::prison::Prison::admit`]. Zero if brought in dead.
    pub sentence: Time,
    pub reward: i64,
    pub entries: Vec<Entry>,
}

impl LawBook {
    pub fn new(spec: LawSpec, areas: &[(&str, bool)], now: Time) -> Self {
        let area = |lawless| Area { points: 0, at: now, level: Level::Calm, lawless };
        Self {
            spec,
            areas: areas.iter().map(|(k, lawless)| (k.to_string(), area(*lawless))).collect(),
            records: BTreeMap::new(),
            recent: vec![],
            paid: BTreeMap::new(),
            badges: BTreeMap::new(),
            dismissed: BTreeMap::new(),
            next: 1,
        }
    }

    /// Brings a saved book up to date with today's figures and areas. Records stay as they were.
    pub fn refresh(&mut self, spec: LawSpec, areas: &[(&str, bool)], now: Time) {
        let new = Self::new(spec, areas, now);
        self.spec = new.spec;
        for (key, area) in new.areas {
            let lawless = area.lawless;
            self.areas.entry(key).or_insert(area).lawless = lawless;
        }
    }

    pub fn spec(&self) -> &LawSpec {
        &self.spec
    }

    /// Threat level now, or `None` where there is no law.
    pub fn level(&mut self, area: &str, now: Time) -> Result<Option<Level>, LawError> {
        let (forget, margin) = (self.spec.forget, self.spec.margin);
        let a = self.areas.get_mut(area).ok_or(LawError::UnknownArea)?;
        if a.lawless {
            return Ok(None);
        }
        let gone = ((now - a.at) / forget).max(0);
        a.points = (a.points - gone).max(0);
        a.at += gone * forget;
        while a.level != Level::Calm && a.points < self.spec.levels[a.level as usize].from - margin {
            a.level = self.spec.levels[a.level as usize - 1].level;
        }
        while let Some(up) = self.spec.levels.get(a.level as usize + 1).filter(|l| a.points >= l.from) {
            a.level = up.level;
        }
        Ok(Some(a.level))
    }

    pub fn points(&mut self, area: &str, now: Time) -> Result<i64, LawError> {
        self.level(area, now)?;
        Ok(self.areas[area].points)
    }

    /// Sets an area's threat, for test worlds.
    pub fn set_points(&mut self, area: &str, points: i64, now: Time) {
        if let Some(a) = self.areas.get_mut(area).filter(|a| !a.lawless) {
            (a.points, a.at, a.level) = (points.clamp(0, self.spec.most_points), now, Level::Calm);
            let _ = self.level(area, now);
        }
    }

    /// Patrols, response and pay for the area now. `None` where there is no law.
    pub fn policing(&mut self, area: &str, now: Time) -> Result<Option<&LevelSpec>, LawError> {
        Ok(self.level(area, now)?.map(|l| self.spec.level(l)))
    }

    /// What the area does about crime, as it was when last worked out. Calm where there is no law.
    pub fn known(&self, area: &str) -> &LevelSpec {
        self.spec.level(self.areas.get(area).map_or(Level::Calm, |a| a.level))
    }

    /// Trade tax in hundredths of a percent, for `tl-market`.
    pub fn tax_bp(&mut self, area: &str, now: Time) -> Result<i64, LawError> {
        Ok(self.policing(area, now)?.map_or(0, |l| l.tax_bp))
    }

    pub fn report(&mut self, r: &Report, now: Time) -> Result<Reported, LawError> {
        let Some(level) = self.level(&r.area, now)? else { return Ok(Reported::Unknown) };
        if r.taken < 0 {
            return Err(LawError::BadAmount);
        }
        if r.witnesses.iter().all(|(_, jammed)| *jammed) || r.victim == Some(r.by) {
            return Ok(Reported::Unknown);
        }
        let c = self.spec.crime(r.crime).clone();
        // Friends shooting friends is their own affair: on the record as a fine, never an outlaw's bounty.
        let private = r.relation == Relation::Linked && r.victim.is_some();
        let counts = r.crime.is_serious() && !private && self.is_news(r, now);
        let badge = self.badges.get(&r.by).is_some_and(|t| now - t < BADGE_MEMORY);
        let minutes = c.minutes * self.spec.level(level).sentence_percent / 100 * if badge && r.crime.is_serious() { 2 } else { 1 };
        let id = self.next;
        self.next += 1;
        self.records.entry(r.by).or_default().push(Offence {
            id,
            area: r.area.clone(),
            crime: r.crime,
            victim: r.victim,
            at: now,
            fine: c.fine + r.taken.saturating_mul(3) / 2,
            minutes: if private { 0 } else { minutes },
            private,
            bounty: if counts { self.spec.bounty_for(r.crime) } else { 0 },
        });
        let points = if counts { c.points } else { 0 };
        let a = self.areas.get_mut(&r.area).expect("found above");
        a.points = (a.points + points).min(self.spec.most_points);
        self.level(&r.area, now)?;
        Ok(Reported::Recorded { id, points })
    }

    /// Does this crime count towards threat and bounty? Each victim counts once a day, and not if
    /// they did serious crimes themselves that day. So a group of five strangers attacking each
    /// other as often as they like counts four times at most.
    fn is_news(&mut self, r: &Report, now: Time) -> bool {
        self.recent.retain(|(t, ..)| now - t < DAY);
        let Some(victim) = r.victim else { return false };
        let stale = self.recent.iter().any(|(_, by, on)| *on == victim || *by == victim);
        self.recent.push((now, r.by, victim));
        !stale
    }

    /// The victim lets it go. Only for harm short of killing, and it cannot lower the area's threat.
    pub fn forgive(&mut self, victim: AccountId, by: AccountId, id: u64) -> bool {
        let Some(list) = self.records.get_mut(&by) else { return false };
        let before = list.len();
        list.retain(|o| !(o.id == id && o.victim == Some(victim) && o.crime == Crime::Assault));
        list.len() < before
    }

    /// Wanted for a serious crime: anyone may fire on them, and they may not change shard.
    pub fn is_outlaw(&self, who: AccountId) -> bool {
        self.offences(who).any(Offence::hunted)
    }

    /// Everyone the police are after, the dearest first.
    pub fn outlaws(&self) -> Vec<Outlaw> {
        let last = |who: &AccountId, list: &[Offence]| {
            let o = list.iter().rev().find(|o| o.hunted())?;
            Some(Outlaw { who: *who, bounty: self.bounty(*who), crime: o.crime, area: o.area.clone(), at: o.at })
        };
        let mut all: Vec<_> = self.records.iter().filter_map(|(who, list)| last(who, list)).collect();
        all.sort_by_key(|o| (-o.bounty, o.who));
        all
    }

    pub fn may_switch_shard(&self, who: AccountId) -> bool {
        !self.is_outlaw(who)
    }

    /// Crimes on record in one place, newest last.
    pub fn record(&self, who: AccountId, area: &str) -> Vec<(u64, Crime)> {
        self.offences(who).filter(|o| o.area == area).map(|o| (o.id, o.crime)).collect()
    }

    /// Everything on record: number, crime, where, and the fine.
    pub fn all_on(&self, who: AccountId) -> impl Iterator<Item = (u64, Crime, &str, i64)> {
        self.offences(who).map(|o| (o.id, o.crime, o.area.as_str(), o.fine))
    }

    pub fn owed(&self, who: AccountId) -> i64 {
        self.offences(who).map(|o| o.fine).sum()
    }

    pub fn bounty(&self, who: AccountId) -> i64 {
        self.offences(who).map(|o| o.bounty).sum::<i64>().min(self.spec.bounty.most)
    }

    /// Seconds in the Hale mine if caught now: 5 to 40 minutes whatever the record.
    pub fn sentence(&self, who: AccountId) -> Time {
        let minutes: i64 = self.offences(who).map(|o| o.minutes).sum();
        if minutes == 0 {
            return 0;
        }
        minutes.clamp(SHORTEST_MINUTES, LONGEST_MINUTES) * MINUTE
    }

    /// Pay everything owed and walk away clean. A prison breaker must go back instead.
    pub fn pay(&mut self, who: AccountId) -> Result<Vec<Entry>, LawError> {
        let owed = self.owed(who);
        if owed == 0 || self.offences(who).any(|o| o.crime == Crime::PrisonBreak) {
            return Err(LawError::NotWanted);
        }
        self.records.remove(&who);
        Ok(Entry::credits(Holder::wallet(who), Holder::wallet(MINT), owed).to_vec())
    }

    /// Anything at all on record, however small.
    pub fn has_record(&self, who: AccountId) -> bool {
        self.offences(who).next().is_some()
    }

    pub fn papers(&self, who: AccountId) -> Papers {
        Papers { paid: self.paid.get(&who).cloned().unwrap_or_default(), badge: self.badges.get(&who).copied(), dismissed: self.dismissed.get(&who).copied() }
    }

    /// Someone has left for another world.
    pub fn moved_away(&mut self, who: AccountId) {
        self.paid.remove(&who);
        self.badges.remove(&who);
        self.dismissed.remove(&who);
    }

    /// Someone came from another world. Taking the same papers twice changes nothing.
    pub fn moved_in(&mut self, who: AccountId, p: Papers) {
        let later = |mine: &mut BTreeMap<AccountId, Time>, key: AccountId, t: Time| {
            let had = mine.entry(key).or_insert(t);
            *had = t.max(*had);
        };
        for (outlaw, t) in p.paid {
            later(self.paid.entry(who).or_default(), outlaw, t);
        }
        p.badge.into_iter().for_each(|t| later(&mut self.badges, who, t));
        p.dismissed.into_iter().for_each(|t| later(&mut self.dismissed, who, t));
    }

    /// Forgets everything someone has done, a lost badge too, for nothing.
    pub fn wipe(&mut self, who: AccountId) {
        self.records.remove(&who);
        self.dismissed.remove(&who);
    }

    /// A town's own guards take in anyone who is down or has given up and has a sentence to serve,
    /// outlaw or not. It settles the record and pays nobody. Returns the seconds to serve.
    pub fn detain(&mut self, who: AccountId, area: &str, now: Time) -> Result<Time, LawError> {
        self.level(area, now)?;
        let sentence = self.sentence(who);
        if sentence == 0 {
            return Err(LawError::NotWanted);
        }
        if self.bounty(who) > 0 {
            let a = self.areas.get_mut(area).expect("checked above");
            a.points = (a.points - self.spec.arrest_relief).max(0);
        }
        self.records.remove(&who);
        self.level(area, now)?;
        Ok(sentence)
    }

    /// Bring in an outlaw. Alive, they serve their time and the record is settled. Dead, the bounty
    /// is spent but they stay wanted, so a friend's bullet is no way out, nor a way to shed the bounty.
    ///
    /// The bounty is paid only if hunter and outlaw are strangers and this hunter has not been paid
    /// for this outlaw in a week, so trading arrests earns nothing.
    pub fn arrest(&mut self, hunter: AccountId, outlaw: AccountId, alive: bool, relation: Relation, area: &str, now: Time) -> Result<Arrest, LawError> {
        self.level(area, now)?;
        if !self.is_outlaw(outlaw) || hunter == outlaw {
            return Err(LawError::NotWanted);
        }
        let known = self.paid.get(&hunter).and_then(|p| p.get(&outlaw)).is_some_and(|t| now - t < PAIR_MEMORY);
        let honest = relation == Relation::Strangers && !known && !self.is_outlaw(hunter);
        let share = if alive { 100 } else { self.spec.bounty.dead_percent };
        let full = self.bounty(outlaw);
        let reward = if honest { full * share / 100 } else { 0 };
        let sentence = if alive { self.sentence(outlaw) } else { 0 };
        if reward > 0 || (alive && full > 0) {
            let a = self.areas.get_mut(area).expect("checked above");
            a.points = (a.points - self.spec.arrest_relief).max(0);
        }
        if alive {
            self.records.remove(&outlaw);
        } else if reward > 0 {
            self.records.get_mut(&outlaw).into_iter().flatten().for_each(|o| o.bounty = 0);
        }
        let mut entries = vec![];
        if reward > 0 {
            self.paid.entry(hunter).or_default().insert(outlaw, now);
            entries.extend(Entry::credits(Holder::wallet(MINT), Holder::wallet(hunter), reward));
        }
        self.level(area, now)?;
        Ok(Arrest { sentence, reward, entries })
    }

    /// Someone got out of Hale early. They are an outlaw until brought back.
    pub fn broke_out(&mut self, who: AccountId, left: Time, area: &str, now: Time) {
        let id = self.next;
        self.next += 1;
        let minutes = self.spec.crime(Crime::PrisonBreak).minutes + (left + MINUTE - 1) / MINUTE;
        let o = Offence { id, area: area.into(), crime: Crime::PrisonBreak, victim: None, at: now, fine: 0, minutes, bounty: self.spec.bounty.prison_break, private: false };
        self.records.entry(who).or_default().push(o);
    }

    /// Note that `who` holds a badge today.
    pub(crate) fn badge(&mut self, who: AccountId, now: Time) {
        self.badges.insert(who, now);
    }

    pub(crate) fn badge_if(&mut self, held: bool, who: AccountId, now: Time) {
        if held {
            self.badge(who, now);
        }
    }

    pub(crate) fn dismiss(&mut self, who: AccountId, now: Time) {
        self.badge(who, now);
        self.dismissed.insert(who, now);
    }

    /// Lost a badge for breaking the rules. There is no second one for 30 days.
    pub(crate) fn dismissed(&self, who: AccountId, now: Time) -> bool {
        self.dismissed.get(&who).is_some_and(|t| now - t < BADGE_MEMORY)
    }

    fn offences(&self, who: AccountId) -> impl Iterator<Item = &Offence> {
        self.records.get(&who).into_iter().flatten()
    }
}
