//! Where the points of a job are, for steps such as flying through gates or scanning rocks.
//! `data/jobs/marks.ron` maps a job's key to its points. A step's points are visited in order, so how
//! many are done also says which is next. The server watches for them and the client shows them.

use crate::{Goal, JobDef, Verb};
use glam::DVec3;
use serde::Deserialize;
use tl_core::{person::ToolHead, FrameId, Pose};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum By {
    /// The ship you fly goes through it.
    Ship,
    /// This head of the hand tool is held on it.
    Tool(ToolHead),
    /// Someone of the crew on foot comes near it.
    Foot,
    /// The same, with a ship of theirs standing at that port. For people who are to come aboard.
    Boarding,
    /// A ship of the crew stands at that port, wherever on it. The point only leads there.
    Landed,
}

/// What there is to see at a point besides its marker, until it is done.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum Look {
    Steam,
    Sparks,
    /// Somebody waiting on their feet, whose floor is at the point.
    Person,
    /// Somebody lying there hurt.
    Hurt,
}

#[derive(Clone, Debug, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Mark {
    /// Index of the step it belongs to.
    pub step: u8,
    pub by: By,
    pub near: Near,
    /// Metres from the middle of that place, in its own axes. In a town, Y is up.
    pub at: (f64, f64, f64),
    /// How near counts, metres.
    pub radius: f64,
    /// How long it takes, inside the radius all the while.
    #[serde(default)]
    pub seconds: f64,
    /// What it adds to the step, such as kilograms.
    #[serde(default = "one")]
    pub counts: u32,
    #[serde(default)]
    pub look: Option<Look>,
    /// On the way here from the point before, a ship higher than this is seen, metres. Each climb above
    /// it is the job's `Seen` mishap once.
    #[serde(default)]
    pub under: Option<f64>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum Near {
    Corrin,
    /// Corrin's wheel, with the arrivals hall. It turns, and up is towards the axle, its Y axis.
    CorrinRing,
    Vantry,
}

impl Near {
    pub fn body(self) -> u16 {
        match self {
            Near::Corrin => 5,
            Near::CorrinRing => 6,
            Near::Vantry => 7,
        }
    }
    /// The port's key.
    pub fn station(self) -> &'static str {
        match self {
            Near::Corrin | Near::CorrinRing => "corrin",
            Near::Vantry => "vantry",
        }
    }
}

/// Chest height above the feet of somebody standing, metres.
const CHEST: f64 = 1.2;

impl Mark {
    /// What to point a tool at.
    pub fn aim(&self) -> Pose {
        let mut p = self.pose();
        if self.look == Some(Look::Person) {
            p.pos += p.rot * DVec3::Y * CHEST;
        }
        p
    }
    pub fn pose(&self) -> Pose {
        let pos = DVec3::from(self.at);
        let up = match self.near {
            Near::CorrinRing => DVec3::new(-pos.x, 0.0, -pos.z).normalize_or(DVec3::Y),
            Near::Corrin | Near::Vantry => DVec3::Y,
        };
        Pose { frame: FrameId::Body(self.near.body()), pos, rot: glam::DQuat::from_rotation_arc(DVec3::Y, up) }
    }
}

/// The point to go to now, its number from 0, and how many the step has. `done` counts what the step
/// counts, which is more than one a point for some.
pub fn next(marks: &[Mark], stage: u8, mut done: u32) -> Option<(&Mark, u32, u32)> {
    let of: Vec<_> = marks.iter().filter(|m| m.step == stage).collect();
    let i = of.iter().position(|m| {
        let here = done < m.counts;
        done = done.saturating_sub(m.counts);
        here
    })?;
    Some((of[i], i as u32, of.len() as u32))
}

fn one() -> u32 {
    1
}

pub(crate) fn check(def: &JobDef, marks: &[Mark]) -> Result<(), String> {
    for m in marks {
        let Some(step) = def.steps.get(usize::from(m.step)) else { return Err(format!("no step {}", m.step)) };
        let have: u32 = marks.iter().filter(|o| o.step == m.step).map(|o| o.counts).sum();
        match step.goal {
            Goal::Do(_, _, n) if n == have => {}
            _ => return Err(format!("step {} does not ask for {have} things", m.step)),
        }
        if m.counts == 0 || m.radius <= 0.0 || m.seconds < 0.0 {
            return Err("impossible numbers".into());
        }
        if m.under.is_some() && !def.mishaps.iter().any(|h| h.when == Verb::Seen) {
            return Err("being seen has no price".into());
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_person_on_the_wheel_stands_towards_the_axle() {
        let (floor, at) = (224.0, 0.5_f64);
        let mark = Mark {
            step: 0,
            by: By::Foot,
            near: Near::CorrinRing,
            at: (floor * at.cos(), -2.5, -floor * at.sin()),
            radius: 2.0,
            seconds: 0.0,
            counts: 1,
            look: Some(Look::Person),
            under: None,
        };
        let chest = mark.aim();
        assert_eq!((chest.frame, mark.near.station()), (FrameId::Body(6), "corrin"));
        assert!((chest.pos.x.hypot(chest.pos.z) - (floor - CHEST)).abs() < 1e-9 && chest.pos.y == -2.5, "{chest:?}");
        assert_eq!(Mark { near: Near::Vantry, at: (1.0, 2.0, 3.0), ..mark }.aim().pos, DVec3::new(1.0, 2.0 + CHEST, 3.0));
    }
}
