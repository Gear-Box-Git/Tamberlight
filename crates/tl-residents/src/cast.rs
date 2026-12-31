//! Named characters, as written in `data/characters`.

use crate::Setting;
use serde::{Deserialize, Serialize};

/// Longest line that fits a two-row subtitle and one breath. Same limit as `data/dialogue`.
pub const LINE_LIMIT: usize = 200;

/// One spoken line, in the same shape as `data/dialogue`. The id names the voice recording,
/// so it must not change once recorded.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Line {
    pub id: String,
    pub who: String,
    pub text: String,
}

impl Line {
    pub(crate) fn check(&self, errors: &mut Vec<String>) {
        let length = self.text.chars().count();
        if length == 0 || length > LINE_LIMIT {
            errors.push(format!("line {}: {length} characters, limit {LINE_LIMIT}", self.id));
        }
        if self.text.contains(['\u{2014}', '\n']) {
            errors.push(format!("line {}: holds a long dash or a line break", self.id));
        }
    }
}

/// Things a player can do that somebody would remember.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Deed {
    Rescued,
    Abandoned,
    OnTime,
    Late,
    BrokeCargo,
    Crashed,
    Paid,
    Stole,
    ToldTruth,
    Lied,
    KeptWord,
    BrokeWord,
    WonRace,
    LostRace,
    HelpedRival,
    Arrested,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Pronouns {
    SheHer,
    HeHim,
    TheyThem,
}

/// Working hours in ship time. May run past midnight.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Shift {
    pub start: u32,
    pub hours: u32,
}

impl Shift {
    pub fn covers(&self, hour: u32) -> bool {
        (hour % 24 + 24 - self.start % 24) % 24 < self.hours
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Character {
    pub id: String,
    pub name: String,
    pub pronouns: Pronouns,
    pub age: u32,
    pub home: String,
    pub works_at: String,
    pub group: String,
    pub role: String,
    /// Named in the original artifact, so the name is not ours to change.
    pub from_artifact: bool,
    pub look: String,
    pub voice: String,
    pub wants: String,
    pub fears: String,
    /// For writers. Never send this to a client.
    pub knows: String,
    pub shift: Shift,
    pub likes: Vec<Deed>,
    pub dislikes: Vec<Deed>,
    pub greet: Vec<Line>,
    pub warm: Vec<Line>,
    pub cold: Vec<Line>,
    pub goodbye: Vec<Line>,
    /// What they say when they meet you after you did something they care about.
    pub recall: Vec<(Deed, Line)>,
}

impl Character {
    pub fn lines(&self) -> impl Iterator<Item = &Line> {
        self.greet
            .iter()
            .chain(&self.warm)
            .chain(&self.cold)
            .chain(&self.goodbye)
            .chain(self.recall.iter().map(|(_, line)| line))
    }

    pub fn recall_line(&self, deed: Deed) -> Option<&Line> {
        self.recall.iter().find(|(d, _)| *d == deed).map(|(_, line)| line)
    }

    /// How this person's opinion of you moves when you do this.
    pub fn opinion_of(&self, deed: Deed) -> i32 {
        use Deed::*;
        let usual = match deed {
            Rescued => 3,
            OnTime | ToldTruth | KeptWord | Paid => 1,
            WonRace | LostRace | Arrested => 0,
            Late | Crashed | BrokeCargo | HelpedRival => -1,
            Lied | BrokeWord | Stole => -2,
            Abandoned => -3,
        };
        let taste = self.likes.contains(&deed) as i32 - self.dislikes.contains(&deed) as i32;
        // Tastes can flip a small matter: a smuggler may like you late, a rival hates your win.
        if taste != 0 && usual * taste <= 0 { taste * 2 } else { usual + taste }
    }

    pub(crate) fn check(&self, setting: &Setting, errors: &mut Vec<String>) {
        let mut bad = |what: String| errors.push(format!("character {}: {what}", self.id));
        if setting.home(&self.home).is_none() {
            bad(format!("home {} is not a place people live", self.home));
        }
        if !setting.has_spot(&self.works_at) {
            bad(format!("works at unknown place {}", self.works_at));
        }
        if self.shift.start > 23 || !(1..=16).contains(&self.shift.hours) {
            bad("shift must start 0 to 23 and last 1 to 16 hours".into());
        }
        if self.greet.len() < 2 || self.warm.is_empty() || self.cold.is_empty() || self.goodbye.is_empty() {
            bad("needs two greetings and at least one warm, cold and goodbye line".into());
        }
        if self.recall.len() < 3 {
            bad("must remember at least three kinds of deed".into());
        }
        for (i, (deed, _)) in self.recall.iter().enumerate() {
            if self.recall[..i].iter().any(|(d, _)| d == deed) {
                bad(format!("recalls {deed:?} twice"));
            }
        }
        if self.likes.iter().any(|d| self.dislikes.contains(d)) {
            bad("likes and dislikes the same thing".into());
        }
        for line in self.lines() {
            if line.who != self.id || !line.id.starts_with(&format!("{}_", self.id)) {
                bad(format!("line {} belongs to somebody else", line.id));
            }
        }
    }
}
