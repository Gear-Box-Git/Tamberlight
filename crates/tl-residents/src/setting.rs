//! Places people live, work and meet, and the rules residents follow.

use crate::{Character, Line};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

/// The brief asks for about this many simulated residents.
pub const RESIDENTS: u32 = 5000;

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Place {
    pub id: String,
    pub name: String,
    pub spots: Vec<String>,
    #[serde(default)]
    pub home: Option<Home>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Home {
    /// How many simulated residents start here.
    pub residents: u32,
    /// The most that fit.
    pub room: u32,
    pub beds: String,
    pub evenings: Vec<String>,
    pub jobs: Vec<Job>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Job {
    /// Unique across all places.
    pub id: String,
    pub name: String,
    pub at: String,
    /// Weight against the other jobs in the same place.
    pub share: u32,
    pub start: u32,
    pub hours: u32,
    /// Worked round the clock in three turns.
    #[serde(default)]
    pub rounds: bool,
    /// A named character. Everybody has either a boss or a ship.
    #[serde(default)]
    pub boss: Option<String>,
    #[serde(default)]
    pub ships: Vec<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Need {
    pub good: String,
    pub kg_per_day: f64,
    /// Missed, but nobody leaves home over it.
    #[serde(default)]
    pub luxury: bool,
}

#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct MoodRules {
    pub well_supplied: i32,
    pub short: i32,
    pub very_short: i32,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum When {
    Any,
    Content,
    Unhappy,
    /// This good is running out where they live.
    Short(String),
    /// They have this job, by its id in `places.ron`.
    Job(String),
    /// They stand here now: a place, or "place/spot".
    At(String),
    /// From this hour of the town's clock until that one. May run past midnight.
    Hours(u32, u32),
    /// An event of this kind is on where they live, or has just ended there: `convoy`, or `convoy_over`.
    Event(String),
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SmallTalk {
    pub when: When,
    pub lines: Vec<Line>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rules {
    pub stands_for: u32,
    pub shop_share: f64,
    pub needs: Vec<Need>,
    pub mood: MoodRules,
    pub patience_days: u32,
    pub leave_chance: f64,
    pub small_talk: Vec<SmallTalk>,
    pub first_names: Vec<String>,
    /// Those of them that belong to women, so that bodies suit names.
    pub women: Vec<String>,
    pub last_names: Vec<String>,
}

#[derive(Clone, Debug)]
pub struct Setting {
    pub places: Vec<Place>,
    pub rules: Rules,
    /// Where residents can stand, from `spots.ron`. Both ends call each by its position here.
    pub stands: Vec<crate::crowd::Stand>,
}

impl Setting {
    pub fn place(&self, id: &str) -> Option<&Place> {
        self.places.iter().find(|p| p.id == id)
    }

    pub fn home(&self, id: &str) -> Option<&Home> {
        self.place(id)?.home.as_ref()
    }

    /// Accepts "place" or "place/spot".
    pub fn has_address(&self, address: &str) -> bool {
        self.place(address).is_some() || self.has_spot(address)
    }

    pub fn has_spot(&self, address: &str) -> bool {
        address
            .split_once('/')
            .is_some_and(|(place, spot)| self.place(place).is_some_and(|p| p.spots.iter().any(|s| s == spot)))
    }

    pub(crate) fn check(&self, characters: &BTreeMap<String, Character>, errors: &mut Vec<String>) {
        let mut bad = |what: String| errors.push(format!("setting: {what}"));
        let mut ids = BTreeSet::new();
        let mut total = 0;
        for place in &self.places {
            if !ids.insert(&place.id) {
                bad(format!("{} is listed twice", place.id));
            }
            let Some(home) = &place.home else { continue };
            total += home.residents;
            if home.room < home.residents {
                bad(format!("{} has more people than room", place.id));
            }
            if home.evenings.is_empty() || home.jobs.iter().all(|j| j.share == 0) {
                bad(format!("{} needs work and somewhere to spend the evening", place.id));
            }
            for spot in home.evenings.iter().chain([&home.beds]).chain(home.jobs.iter().map(|j| &j.at)) {
                if !place.spots.contains(spot) {
                    bad(format!("{} has no spot called {spot}", place.id));
                }
            }
            for job in &home.jobs {
                if !ids.insert(&job.id) {
                    bad(format!("{} is listed twice", job.id));
                }
                if job.boss.is_some() != job.ships.is_empty() {
                    bad(format!("{} needs either a boss or ships", job.id));
                }
                if job.boss.as_ref().is_some_and(|b| !characters.contains_key(b)) {
                    bad(format!("{} has an unknown boss", job.id));
                }
                if job.start > 23 || !(1..=12).contains(&job.hours) {
                    bad(format!("{} has impossible hours", job.id));
                }
            }
        }
        if total != RESIDENTS {
            bad(format!("{total} residents, expected {RESIDENTS}"));
        }
        for s in &self.stands {
            if !self.has_spot(&s.address) {
                bad(format!("spots.ron: there is no {}", s.address));
            }
        }
        let rules = &self.rules;
        if let Some(w) = rules.women.iter().find(|w| !rules.first_names.contains(w)) {
            bad(format!("{w} is not a first name"));
        }
        if rules.needs.is_empty() || rules.first_names.is_empty() || rules.last_names.is_empty() {
            bad("needs and names must not be empty".into());
        }
        if !rules.small_talk.iter().any(|t| t.when == When::Any && !t.lines.is_empty()) {
            bad("small talk needs lines for any time".into());
        }
        for talk in &rules.small_talk {
            let unknown = match &talk.when {
                When::Short(good) => !rules.needs.iter().any(|n| &n.good == good),
                When::Job(id) => !self.places.iter().filter_map(|p| p.home.as_ref()).any(|h| h.jobs.iter().any(|j| &j.id == id)),
                When::At(address) => !self.has_address(address),
                When::Hours(from, to) => *from > 23 || *to > 23 || from == to,
                When::Event(kind) => kind.is_empty(),
                When::Any | When::Content | When::Unhappy => false,
            };
            if unknown {
                bad(format!("small talk is for {:?}, which there is not", talk.when));
            }
            if talk.lines.iter().any(|l| l.who != "resident") {
                bad("small talk must be spoken by 'resident'".into());
            }
        }
    }
}
