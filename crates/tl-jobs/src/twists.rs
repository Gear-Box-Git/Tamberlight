//! What makes one job play differently from the next, besides its steps. `data/jobs/twists/<kind>.ron`
//! maps a job's key to its twist: its points, choices to make, somebody or something to take care of on
//! the way, and eyes to stay out of. The server watches all of it and the client shows it.

use crate::{marks::{By, Look, Mark, Near}, Goal, JobDef, Verb};
use glam::DVec3;
use serde::Deserialize;
use tl_core::{FrameId, Pose};

#[derive(Clone, Debug, Default, Deserialize)]
#[serde(deny_unknown_fields, default)]
pub struct Twist {
    pub marks: Vec<Mark>,
    pub choices: Vec<Choice>,
    pub care: Option<Care>,
    pub watch: Option<Watch>,
}

/// A step that is done at one of several points, all open at once.
///
/// With `clues` one of them is right and the server picks which for each job taken. Every point of step
/// `clue_step` then tells one sign of the right one, in order. Without clues they are all right, and what the
/// crew picks decides what happens.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Choice {
    pub step: u8,
    pub near: Near,
    pub by: By,
    pub radius: f64,
    #[serde(default)]
    pub seconds: f64,
    #[serde(default)]
    pub clue_step: u8,
    /// Each starts a note, such as `The gauge by the door reads`. The sign follows after a colon.
    #[serde(default)]
    pub clues: Vec<String>,
    /// The job's mishap each time a wrong one is picked. It can be picked only once.
    #[serde(default)]
    pub wrong: Option<(Verb, String)>,
    pub options: Vec<Pick>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pick {
    /// On its marker.
    pub name: String,
    pub at: (f64, f64, f64),
    #[serde(default)]
    pub look: Option<Look>,
    /// One for each clue.
    #[serde(default)]
    pub signs: Vec<String>,
    /// What the crew reads after picking it.
    #[serde(default)]
    pub tells: Option<String>,
    /// The job's score from now on.
    #[serde(default)]
    pub score: Option<u32>,
    /// Who thinks better of the crew for it, or worse, and by how much.
    #[serde(default)]
    pub thanks: Vec<(String, i32)>,
}

impl Choice {
    /// Whether only one of them is right.
    pub fn hidden(&self) -> bool {
        !self.clues.is_empty()
    }
    pub fn mark(&self, pick: usize) -> Option<Mark> {
        let p = self.options.get(pick)?;
        Some(Mark { step: self.step, by: self.by, near: self.near, at: p.at, radius: self.radius, seconds: self.seconds, look: p.look, ..Mark::default() })
    }
    /// What clue `i` says when `right` is the right one.
    pub fn clue(&self, i: usize, right: usize) -> Option<String> {
        Some(format!("{}: {}.", self.clues.get(i)?, self.options.get(right)?.signs.get(i)?))
    }

    fn check(&self, def: &JobDef, marks: &[Mark]) -> Result<(), String> {
        let step = def.steps.get(usize::from(self.step)).map(|s| &s.goal);
        if !matches!(step, Some(Goal::Do(_, _, 1))) || marks.iter().any(|m| m.step == self.step) {
            return Err(format!("step {} has to ask for one thing and have no points of its own", self.step));
        }
        if !(2..=6).contains(&self.options.len()) || self.radius <= 0.0 || self.seconds < 0.0 {
            return Err("a choice is between 2 to 6 things".into());
        }
        if !matches!(self.by, By::Ship | By::Tool(_) | By::Foot) {
            return Err("a choice is made by a ship, a tool or on foot".into());
        }
        for (i, p) in self.options.iter().enumerate() {
            if p.signs.len() != self.clues.len() {
                return Err(format!("{} needs a sign for each clue", p.name));
            }
            if self.hidden() && self.options[..i].iter().any(|o| o.signs == p.signs) {
                return Err(format!("the clues cannot tell {} from another", p.name));
            }
            if p.name.is_empty() || p.name.chars().count() > 32 {
                return Err(format!("the name {:?} has to have 1 to 32 characters", p.name));
            }
            if p.score.is_some() != (def.score.is_some() && self.options[0].score.is_some()) {
                return Err("either every option has a score or none, and the job says what it is worth".into());
            }
        }
        if self.hidden() {
            if self.clue_step >= self.step || marks.iter().filter(|m| m.step == self.clue_step).count() != self.clues.len() {
                return Err(format!("step {} needs one point for each clue and has to come first", self.clue_step));
            }
            let priced = self.wrong.as_ref().is_some_and(|(v, t)| def.mishaps.iter().any(|m| m.when == *v && m.what == *t));
            if self.wrong.as_ref().is_some_and(|(v, t)| matches!(v, Verb::Lose | Verb::Shatter) && matches!(step, Some(Goal::Do(_, of, _)) if of == t)) {
                return Err("a wrong pick loses nothing for good, or the right one could not be picked".into());
            }
            if !priced {
                return Err("picking a wrong one has no price".into());
            }
        } else if self.wrong.is_some() {
            return Err("nothing is wrong without clues".into());
        }
        Ok(())
    }
}

/// Somebody or something that does not travel well, out of 100. It is the job's score, which has to say
/// what that is worth.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Care {
    /// Begins the note, such as `Comfort`.
    pub what: String,
    /// The steps during which it matters.
    pub first: u8,
    pub last: u8,
    /// What they stand without harm, in g as felt aboard.
    pub most_g: f64,
    /// Lost each second for each g over that.
    pub jolt: f64,
    /// Lost for each percent of hull the ship loses.
    #[serde(default)]
    pub knock: f64,
    /// Lost each minute in any case.
    #[serde(default)]
    pub per_minute: f64,
    /// From this step on, that much each minute instead: bleeding that has been stopped.
    #[serde(default)]
    pub then: Vec<(u8, f64)>,
    /// Given back when a step is done: a meal, a blanket.
    #[serde(default)]
    pub gains: Vec<(u8, f64)>,
    /// What happens at 0, which has to be a mishap of the job.
    #[serde(default)]
    pub zero: Option<(Verb, String)>,
    /// How many people sit aboard meanwhile.
    #[serde(default)]
    pub riders: u8,
}

impl Care {
    pub fn on(&self, stage: u8) -> bool {
        (self.first..=self.last).contains(&stage)
    }
    /// What is lost in `dt` seconds at step `stage`, feeling `g`, with `hull` of the ship gone.
    pub fn harm(&self, stage: u8, g: f64, hull: f64, dt: f64) -> f64 {
        let slow = self.then.iter().filter(|t| t.0 <= stage).map(|t| t.1).next_back().unwrap_or(self.per_minute);
        (g - self.most_g).max(0.0) * self.jolt * dt + hull * 100.0 * self.knock + slow * dt / 60.0
    }

    fn check(&self, def: &JobDef) -> Result<(), String> {
        if self.first > self.last || usize::from(self.last) >= def.steps.len() {
            return Err("care: no such steps".into());
        }
        if def.score.as_ref().is_none_or(|s| s.lower_is_better || s.tiers.iter().any(|t| t.0 > 100)) {
            return Err("care: the job needs a score out of 100, where more is better".into());
        }
        let odd = [self.most_g, self.jolt, self.knock, self.per_minute].iter().any(|n| !n.is_finite() || *n < 0.0);
        if odd || self.most_g < 1.05 {
            return Err("care: impossible numbers, or less than standing still on a planet".into());
        }
        if !self.then.is_sorted_by_key(|t| t.0) {
            return Err("care: `then` goes in the order of the steps".into());
        }
        if self.zero.as_ref().is_some_and(|(v, t)| !def.mishaps.iter().any(|m| m.when == *v && m.what == *t)) {
            return Err("care: what happens at 0 has no price".into());
        }
        Ok(())
    }
}

/// Eyes to stay out of while the job is at these steps. Being seen is the job's `Seen` mishap with `what`.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Watch {
    pub first: u8,
    pub last: u8,
    pub what: String,
    pub eyes: Vec<Eye>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum Sees {
    /// Ships a crew member flies. Quiet is with the engines at rest.
    Ships,
    /// People on foot. Quiet is crouching.
    People,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Eye {
    pub name: String,
    pub near: Near,
    /// It goes along here and back again.
    pub path: Vec<(f64, f64, f64)>,
    /// Metres a second. 0 stays at the first place.
    #[serde(default)]
    pub speed: f64,
    pub sees: Sees,
    /// How near it notices somebody, metres, and how near somebody quiet.
    pub reach: f64,
    pub quiet: f64,
}

/// Seconds inside an eye's reach before it is sure.
pub const SURE: f64 = 3.0;

impl Watch {
    pub fn on(&self, stage: u8) -> bool {
        (self.first..=self.last).contains(&stage)
    }
    fn check(&self, def: &JobDef) -> Result<(), String> {
        if self.first > self.last || usize::from(self.last) >= def.steps.len() || self.eyes.is_empty() {
            return Err("watch: no such steps, or nobody who looks".into());
        }
        if !def.mishaps.iter().any(|m| m.when == Verb::Seen && m.what == self.what) {
            return Err("watch: being seen has no price".into());
        }
        for e in &self.eyes {
            let moves = e.speed > 0.0;
            if e.path.is_empty() || moves != (e.path.len() > 1) || e.reach <= 0.0 || !(0.0..=e.reach).contains(&e.quiet) || e.near.aboard().is_some() {
                return Err(format!("watch: {} has no way to go or impossible numbers", e.name));
            }
        }
        Ok(())
    }
}

impl Eye {
    /// Where it is, and which way it goes, this many seconds after the world began.
    pub fn at(&self, seconds: f64) -> (Pose, DVec3) {
        let points: Vec<DVec3> = self.path.iter().map(|p| DVec3::from(*p)).collect();
        let long: f64 = points.windows(2).map(|w| w[0].distance(w[1])).sum();
        let (mut pos, mut way) = (points[0], DVec3::NEG_Z);
        if long > 0.0 {
            let round = (self.speed * seconds).rem_euclid(2.0 * long);
            let (mut left, back) = if round > long { (2.0 * long - round, true) } else { (round, false) };
            for w in points.windows(2) {
                let leg = w[0].distance(w[1]);
                let dir = (w[1] - w[0]).normalize_or(DVec3::NEG_Z);
                (pos, way) = (w[0] + dir * left.min(leg), if back { -dir } else { dir });
                if left <= leg {
                    break;
                }
                left -= leg;
            }
        }
        let base = Mark { near: self.near, at: pos.into(), ..Mark::default() }.pose();
        debug_assert!(matches!(base.frame, FrameId::Body(_)));
        (base, way)
    }
}

impl Twist {
    pub(crate) fn check(&self, def: &JobDef, marks: &[Mark]) -> Result<(), String> {
        for c in &self.choices {
            c.check(def, marks)?;
            if self.choices.iter().filter(|o| o.step == c.step).count() > 1 {
                return Err(format!("step {} has two choices", c.step));
            }
        }
        if self.care.is_some() && self.choices.iter().any(|c| c.options[0].score.is_some()) {
            return Err("a job has one score: either the care or a choice".into());
        }
        self.care.as_ref().map_or(Ok(()), |c| c.check(def))?;
        self.watch.as_ref().map_or(Ok(()), |w| w.check(def))
    }
    /// Whether the job's score is a time from its first point to its last.
    pub fn timed(&self) -> bool {
        self.care.is_none() && self.choices.iter().all(|c| c.options[0].score.is_none())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_guard_walks_there_and_back() {
        let eye = Eye { name: "Guard".into(), near: Near::Vantry, path: vec![(0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (10.0, 0.0, 10.0)], speed: 1.0, sees: Sees::People, reach: 8.0, quiet: 3.0 };
        let at = |s| eye.at(s).0.pos;
        assert_eq!((at(5.0), at(15.0), at(20.0)), (DVec3::new(5.0, 0.0, 0.0), DVec3::new(10.0, 0.0, 5.0), DVec3::new(10.0, 0.0, 10.0)));
        assert_eq!((at(25.0), at(35.0), at(40.0)), (at(15.0), at(5.0), at(0.0)));
        assert_eq!(eye.at(35.0).1, DVec3::NEG_X);
    }

    #[test]
    fn a_smooth_ride_harms_nobody_and_a_rough_one_does() {
        let care = Care { what: "Comfort".into(), first: 1, last: 4, most_g: 1.5, jolt: 4.0, knock: 2.0, per_minute: 1.0, then: vec![(3, 0.0)], gains: vec![], zero: None, riders: 2 };
        assert_eq!(care.harm(1, 1.0, 0.0, 60.0), 1.0);
        assert_eq!(care.harm(3, 1.0, 0.0, 60.0), 0.0);
        assert_eq!(care.harm(3, 2.5, 0.0, 2.0), 8.0);
        assert_eq!(care.harm(3, 1.0, 0.05, 0.0), 10.0);
    }
}
