//! What players are told about animals.

use crate::EntityId;
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum AnimalNews {
    /// To everyone who sees it, when it turns to something else and after its `Spawn`. `act` is the
    /// name of a `tl_animals::Act`, and `act_for` the seconds since it began.
    Act { id: EntityId, act: String, act_for: f32 },
    /// To whoever holds a scanner on one, about twice a second.
    Notes(AnimalCard),
}

/// What one player knows of one kind of animal.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct AnimalCard {
    /// Key into `data/animals`.
    pub kind: String,
    pub name: String,
    /// 0 to 1.
    pub scanned: f32,
    /// Lines learned so far, and how many there are.
    pub lines: Vec<String>,
    pub of: u8,
}
