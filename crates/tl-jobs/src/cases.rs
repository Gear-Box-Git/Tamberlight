//! Who did it: the people and clues of an investigation. `data/jobs/cases.ron` maps a job's key to its case.
//! The server picks one of the suspects for each job taken. Each clue then tells one trait of theirs, so
//! that all the clues together fit nobody else, and no clue alone gives anyone away.

use crate::{marks::{By, Look, Mark, Near}, Goal, JobDef, Verb};
use serde::Deserialize;
use tl_core::person::ToolHead;

/// How near to somebody the scanner has to be, metres.
const NEAR: f64 = 4.0;

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Case {
    pub near: Near,
    /// What is found at each point of the job's first step, in order.
    pub clues: Vec<String>,
    pub suspects: Vec<Suspect>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Suspect {
    pub name: String,
    /// Where their feet are, as for a [`Mark`].
    pub at: (f64, f64, f64),
    /// One for each clue.
    pub traits: Vec<String>,
}

impl Case {
    /// Everybody as a point of a step that scans them.
    pub fn people(&self, step: u8, seconds: f64) -> impl Iterator<Item = Mark> + '_ {
        let mark = move |s: &Suspect| Mark { step, by: By::Tool(ToolHead::Scan), near: self.near, at: s.at, radius: NEAR, seconds, counts: 1, look: Some(Look::Person), under: None };
        self.suspects.iter().map(mark)
    }

    /// What clue `i` says when `who` did it.
    pub fn clue(&self, i: usize, who: usize) -> Option<String> {
        Some(format!("{}: {}.", self.clues.get(i)?, self.suspects.get(who)?.traits.get(i)?))
    }

    /// What there is to know about one of them.
    pub fn about(&self, who: usize) -> Option<String> {
        self.suspects.get(who).map(|s| format!("{}: {}.", s.name, s.traits.join(", ")))
    }

    pub(crate) fn check(&self, def: &JobDef, marks: &[Mark]) -> Result<(), String> {
        let asks = |i: usize, verb, n: usize| matches!(def.steps.get(i).map(|s| &s.goal), Some(Goal::Do(v, _, m)) if *v == verb && *m as usize == n);
        if !asks(0, Verb::Scan, self.clues.len()) || !asks(1, Verb::Compare, self.suspects.len()) || !asks(2, Verb::Accuse, 1) || def.steps.len() != 3 {
            return Err("a case is three steps: Scan every clue, Compare every suspect, Accuse one".into());
        }
        if marks.iter().filter(|m| m.step == 0).count() != self.clues.len() {
            return Err("every clue needs a point in marks.ron".into());
        }
        for (i, s) in self.suspects.iter().enumerate() {
            if s.traits.len() != self.clues.len() {
                return Err(format!("{} needs a trait for each clue", s.name));
            }
            if self.suspects[..i].iter().any(|o| o.traits == s.traits) {
                return Err(format!("the clues cannot tell {} from another", s.name));
            }
            for (n, t) in s.traits.iter().enumerate() {
                if self.suspects.iter().filter(|o| o.traits[n..].first() == Some(t)).count() < 2 {
                    return Err(format!("`{t}` alone gives {} away", s.name));
                }
            }
        }
        Ok(())
    }
}
