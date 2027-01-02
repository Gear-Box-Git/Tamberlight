//! What players are told about the hand tool, apart from rocks, animals and the points of jobs.

use crate::{msg::SeamState, person::Limb, EntityId};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum ToolNews {
    /// To whoever has it in hand, when it changes. `charge` is 0 to 1, `filler` in cartridges.
    Cell { charge: f32, filler: u32 },
    /// What the head in front would work on now, and why it cannot. `None` for nothing in reach.
    Aim { on: Option<ToolAt>, no: Option<ToolNo> },
    /// How far a patch or a scan is, 0 to 1. `None` once it is over or broken off.
    Working { done: Option<f32> },
    /// The same for a point of a job or a story that takes a while, with a tool, on foot or in a ship.
    Job { done: Option<f32> },
    /// The trigger is held and it does not work.
    Refused { why: ToolNo },
    /// A suit or a hull is sealed.
    Sealed { on: ToolAt },
    /// What a scan found.
    Read(Reading),
    /// To everyone who sees them: whose beam has hold of which crate. `None` when it lets go.
    Beam { who: EntityId, on: Option<EntityId> },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum ToolAt {
    Crate(EntityId),
    /// Somebody, who may be the one holding the tool.
    Person(EntityId),
    /// A hole in the wall of the room, in this ship.
    Hole(EntityId),
    Ship(EntityId),
    /// A name of `tl_systems::PartKind`.
    Part(String),
    Rock,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum ToolNo {
    TooFar,
    TooHeavy,
    Strapped,
    /// Somebody else's crate, or one of a job they are not in.
    NotYours,
    /// Somebody has it in their hands or beam.
    InUse,
    NoCharge,
    NoFiller,
    NotOpen,
    /// The med head has done what it can. The rest takes a bed.
    NeedsBed,
}

/// Only what the scanner can see and its holder may know.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Reading {
    /// `good` is a key into `data/goods`, the same as in its `Spawn`. `condition` is 0 to 1.
    Crate { good: String, kg: f32, condition: f32, strapped: bool, whose: Whose },
    /// The worst hurt part and how well it still is, 0 to 1. `None` when nothing is hurt.
    Person { name: String, you: bool, worst: Option<(Limb, f32)>, bleeding: bool, torn: bool, life: LifeSeen },
    /// A whole ship, from outside or from a wall inside. `hull` is 0 to 1.
    Ship { name: String, hull: f32, holes: u8, flaps_jammed: bool, tiles_gone: bool },
    /// A part inside a ship, by the name of its `PartKind`. `spent` ones only a dock can mend.
    Part { name: String, health: f32, dead_fuses: u8, patched: bool, spent: bool },
    Rock(SeamState),
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Whose {
    Yours,
    /// A job of the one who scans, by its title.
    YourJob(String),
    /// Some other job. The scanner says the same of every one, so it gives no smuggler away.
    AJob,
    Player(String),
    Somebody,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum LifeSeen {
    Up,
    Down,
    Dead,
}
