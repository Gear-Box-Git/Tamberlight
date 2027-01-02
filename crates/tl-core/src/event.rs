//! Events that everyone on a server has a part in, as players hear of them.

use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum EventNews {
    /// Every event that is on, then how those ended that people still talk about. Sent on joining and when
    /// something changes.
    All { events: Vec<EventCard> },
    /// Read out where the player stands.
    Says { who: String, text: String },
    /// What the player just did counted.
    Counted { title: String, counts: Counts, done: u32, goal: u32 },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct EventCard {
    /// A kind in `data/events/events.ron`.
    pub kind: String,
    /// What the place is called.
    pub place: String,
    pub title: String,
    pub about: String,
    /// What a player can do about it.
    pub helps: String,
    pub counts: Counts,
    pub done: u32,
    pub goal: u32,
    /// Seconds to go when this was sent, or since it ended. `u32::MAX` to go is until somebody ends it.
    pub seconds: u32,
    /// How it ended: well, or not.
    pub ended: Option<bool>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Counts {
    Kilograms,
    Raiders,
}
