//! The law as the server keeps it: where each area is, who saw what, and what is saved.

use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::{
    fight::{CrimeCard, RecordCard, Threat},
    AccountId, FrameId,
};
use tl_law::{
    book::Witness,
    hits::{Damage, HitLog, Standing, Verdict},
    marshal::{active_minutes, MarshalOffice},
    prison::Prison,
    Crime, LawBook, LawSpec, Level, Relation, Report, Reported, Time,
};
use tl_world::body;

/// Area keys, whether they are lawless, and their names on the screen.
pub const AREAS: [(&str, bool, &str); 6] = [
    ("open", true, "Open space"),
    ("oru", false, "Oru"),
    ("vantry", false, "Vantry"),
    ("corrin", false, "Corrin"),
    ("sill", false, "Sill"),
    ("hale", false, "Hale"),
];

pub fn area(outside: FrameId) -> &'static str {
    match outside {
        FrameId::Body(body::ORU) => "oru",
        FrameId::Body(body::VANTRY) => "vantry",
        FrameId::Body(body::CORRIN | body::CORRIN_RIM) => "corrin",
        FrameId::Body(body::SILL) => "sill",
        FrameId::Body(body::HALE) => "hale",
        _ => "open",
    }
}

pub fn area_name(key: &str) -> &'static str {
    AREAS.iter().find(|a| a.0 == key).map_or("Open space", |a| a.2)
}

/// What two people are to each other, from the social side.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Ties {
    /// Friends, one party or crew, one company, or mentor and student.
    pub linked: bool,
    /// Their companies are at war, and both signed for it.
    pub at_war: bool,
}

impl Ties {
    pub fn relation(self) -> Relation {
        if self.linked { Relation::Linked } else { Relation::Strangers }
    }
}

/// One person hurting another, as the law sees it.
pub struct Harm {
    pub by: AccountId,
    pub on: AccountId,
    pub died: bool,
    /// False for what a plate or a shield took whole.
    pub lasting: bool,
    /// The one hurt is one of the computer's outlaws.
    pub outlaw: bool,
    /// A marshal on shift, against someone the law looks for.
    pub on_duty: bool,
    pub ties: Ties,
}

/// What the law knows of one person who has nothing to answer for.
#[derive(Serialize, Deserialize)]
pub struct Papers {
    book: tl_law::book::Papers,
    badge: Option<tl_law::marshal::Badge>,
    paid: BTreeMap<String, Time>,
}

#[derive(Serialize, Deserialize)]
pub struct Law {
    pub book: LawBook,
    pub office: MarshalOffice,
    pub prison: Prison,
    /// When each hunter was last paid for each of the computer's outlaws, by key.
    pub paid: BTreeMap<AccountId, BTreeMap<String, Time>>,
    /// What those on record are called, for the wanted list.
    #[serde(default)]
    pub names: BTreeMap<AccountId, String>,
    #[serde(skip)]
    hits: HitLog,
    /// What marshals on shift have done since they were last paid.
    #[serde(skip)]
    pub acts: BTreeMap<AccountId, Vec<Time>>,
    #[serde(skip)]
    pub unsaved: bool,
}

impl Law {
    pub fn open(saved: Option<&[u8]>, now: Time) -> Result<Self, String> {
        let areas = AREAS.map(|(key, lawless, _)| (key, lawless));
        let Some(saved) = saved else {
            return Ok(Self {
                book: LawBook::new(LawSpec::standard(), &areas, now),
                office: MarshalOffice::default(),
                prison: Prison::default(),
                paid: BTreeMap::new(),
                names: BTreeMap::new(),
                hits: HitLog::default(),
                acts: BTreeMap::new(),
                unsaved: false,
            });
        };
        let mut law: Self = serde_json::from_slice(saved).map_err(|e| format!("saved law: {e}"))?;
        law.book.refresh(LawSpec::standard(), &areas, now);
        Ok(law)
    }

    pub fn tidy(&mut self, now: Time) {
        self.hits.tidy(now);
    }

    /// Names of those who have settled with the law are not kept.
    pub fn forget_names(&mut self) {
        let book = &self.book;
        self.names.retain(|who, _| book.owed(*who) > 0 || book.is_outlaw(*who));
    }

    /// One person hurt another. Returns whether to warn the attacker, and the crime if one went on record.
    pub fn harmed(&mut self, harm: &Harm, area: &str, witnesses: impl FnOnce() -> Vec<(Witness, bool)>, now: Time) -> (bool, Option<(u64, Crime)>) {
        let Harm { by, on, died, lasting, outlaw, on_duty, ties } = *harm;
        let damage = if died { Damage::Kill } else if lasting { Damage::Hull } else { Damage::Shield };
        let standing = Standing { victim_is_outlaw: outlaw || self.book.is_outlaw(on), at_war: ties.at_war, on_duty, ..Standing::default() };
        match self.hits.hit(by, on, damage, standing, now) {
            Verdict::Crime(crime) => (false, self.report(crime, by, Some(on), area, ties.linked, witnesses(), now)),
            Verdict::Warning => (true, None),
            _ => (false, None),
        }
    }

    #[allow(clippy::too_many_arguments)]
    pub fn report(&mut self, crime: Crime, by: AccountId, victim: Option<AccountId>, area: &str, linked: bool, witnesses: Vec<(Witness, bool)>, now: Time) -> Option<(u64, Crime)> {
        let relation = Ties { linked, at_war: false }.relation();
        let report = Report { area: area.into(), crime, by, victim, relation, witnesses, taken: 0 };
        self.unsaved = true;
        match self.book.report(&report, now) {
            Ok(Reported::Recorded { id, .. }) => Some((id, crime)),
            _ => None,
        }
    }

    /// Whether the police of this world still have something to settle with them.
    pub fn holds(&self, who: AccountId, now: Time) -> bool {
        self.book.has_record(who) || self.prison.left(who, now).is_some()
    }

    /// What goes along when someone moves to another server.
    pub fn papers(&self, who: AccountId) -> Papers {
        Papers { book: self.book.papers(who), badge: self.office.badge_of(who).cloned(), paid: self.paid.get(&who).cloned().unwrap_or_default() }
    }
    pub fn moved_away(&mut self, who: AccountId) {
        self.book.moved_away(who);
        self.office.moved_away(who);
        self.paid.remove(&who);
        self.acts.remove(&who);
        self.unsaved = true;
    }
    pub fn moved_in(&mut self, who: AccountId, p: Papers) {
        self.book.moved_in(who, p.book);
        p.badge.into_iter().for_each(|b| self.office.moved_in(who, b));
        let paid = self.paid.entry(who).or_default();
        for (outlaw, t) in p.paid {
            let had = paid.entry(outlaw).or_insert(t);
            *had = t.max(*had);
        }
    }

    pub fn card(&self, who: AccountId) -> RecordCard {
        RecordCard {
            wanted: self.book.is_outlaw(who),
            crimes: self.book.all_on(who).map(|(id, c, area, fine)| CrimeCard { id, crime: format!("{c:?}"), area: area_name(area).into(), fine }).collect(),
            fines: self.book.owed(who),
            bounty: self.book.bounty(who),
            sentence: self.book.sentence(who),
            rank: self.office.rank(who).map(|r| format!("{r:?}")),
            on_shift: self.office.on_shift(who),
        }
    }

    pub fn threat(&mut self, area: &str, now: Time) -> (Option<Threat>, i64) {
        let level = self.book.level(area, now).ok().flatten().map(|l| match l {
            Level::Calm => Threat::Calm,
            Level::Watch => Threat::Watch,
            Level::Crackdown => Threat::Crackdown,
            Level::Lockdown => Threat::Lockdown,
        });
        (level, self.book.tax_bp(area, now).unwrap_or(0))
    }

    /// The minutes in which this marshal did something, taken out to be paid.
    pub fn take_minutes(&mut self, who: AccountId) -> i64 {
        active_minutes(&self.acts.remove(&who).unwrap_or_default())
    }
}
