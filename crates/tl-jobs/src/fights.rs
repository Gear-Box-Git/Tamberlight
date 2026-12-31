//! Ships that a job brings along: raiders to beat and freighters to guard or to rob. `data/jobs/fights.ron`
//! maps a job's key to its fight. Such work is only offered where ship combat is on. The server starts the
//! fight at step `first` and reports what comes of it as deeds on `target`, a tag from the job's setup.

use crate::{marks::Near, Goal, JobDef, Verb};
use glam::DVec3;
use serde::Deserialize;
use tl_core::{FrameId, Pose};

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Fight {
    pub near: Near,
    /// Steps during which these ships are about.
    pub first: u8,
    pub last: u8,
    #[serde(default)]
    pub gang: Option<Gang>,
    #[serde(default)]
    pub freighter: Option<Freighter>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Gang {
    /// What the job calls each of them: counts as `Disable` when the crew beats one, and as `Repel` when
    /// one is beaten or driven off.
    pub target: String,
    /// Kinds in `data/combat/raiders.ron`.
    pub kinds: Vec<String>,
    pub at: (f64, f64, f64),
    pub spread: f64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Freighter {
    /// What the job calls her: `Reach` when the crew's ship comes near, `Arrive` when she gets there,
    /// `Disable` when the crew stops her, `Take` for each second held alongside after that, `Lose` when
    /// she is lost, and `Stray` each time the crew's ship leaves her.
    pub target: String,
    pub name: String,
    pub model: String,
    pub from: (f64, f64, f64),
    pub to: (f64, f64, f64),
    /// Metres a second.
    pub speed: f64,
    /// Never shoots at players.
    pub friendly: bool,
}

impl Fight {
    pub fn pose(&self, at: (f64, f64, f64)) -> Pose {
        Pose { frame: FrameId::Body(self.near.body()), pos: DVec3::from(at), rot: glam::DQuat::IDENTITY }
    }

    /// Whether the server can notice this deed.
    pub fn tells(&self, verb: Verb, target: &str) -> bool {
        let gang = self.gang.as_ref().is_some_and(|g| g.target == target) && matches!(verb, Verb::Disable | Verb::Repel);
        let hers = matches!(verb, Verb::Reach | Verb::Arrive | Verb::Disable | Verb::Take | Verb::Lose | Verb::Stray);
        gang || self.freighter.as_ref().is_some_and(|f| f.target == target) && hers
    }

    pub(crate) fn check(&self, def: &JobDef) -> Result<(), String> {
        if self.first > self.last || usize::from(self.last) >= def.steps.len() || self.gang.is_none() && self.freighter.is_none() {
            return Err("no such steps, or nobody to fight".into());
        }
        let shown = |s: &crate::Step| matches!(&s.goal, Goal::Do(v, t, _) if self.tells(*v, t));
        if !def.steps[usize::from(self.first)..=usize::from(self.last)].iter().any(shown) {
            return Err("nothing asks for this fight".into());
        }
        if self.freighter.as_ref().is_some_and(|f| f.speed <= 0.0) || self.gang.as_ref().is_some_and(|g| g.kinds.is_empty()) {
            return Err("impossible numbers".into());
        }
        if self.freighter.as_ref().is_some_and(|f| !def.mishaps.iter().any(|m| m.when == Verb::Lose && m.what == f.target && m.ends)) {
            return Err("losing the freighter has to end the job".into());
        }
        Ok(())
    }
}
