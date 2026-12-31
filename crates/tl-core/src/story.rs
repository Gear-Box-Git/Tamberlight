//! Stories: what a player asks of the people in them, and what they hear back. The words of objectives,
//! choices and places are in `data/stories`, which the client has too.

use crate::{EntityId, Tick};
use serde::{Deserialize, Serialize};

/// Goods whose key starts with this belong to a story. They cannot be sold or given away.
pub const STORY_GOOD: &str = "story_";

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum StoryAsk {
    /// Talk to somebody close by, by their key in `data/characters`.
    Talk { who: String },
    /// Pick an answer to what the story asks now.
    Choose { option: String },
    /// Start a story, or go on with one, by its key. The one before it waits.
    Follow { story: String },
    /// Do the thing in front of you that needs only a hand.
    Look,
}

/// One spoken line. `id` names its recording.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Said {
    pub id: String,
    pub who: String,
    pub text: String,
}

/// How far a player is in one story.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct StoryCard {
    pub story: String,
    pub beat: String,
    /// Tasks done in this beat, and crates brought for the one in hand.
    pub step: u32,
    pub brought: u32,
    /// The beat is done and waits for a choice.
    pub asking: bool,
    pub ended: Option<String>,
    /// Things found so far, oldest first.
    pub notes: Vec<String>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum StoryNews {
    /// Sent on joining, and whenever any of it changes.
    Journal { following: Option<String>, stories: Vec<StoryCard>, clock: Option<Tick> },
    /// Which crates of a story belong to you. Others may lie beside them.
    Crates { yours: Vec<EntityId> },
    /// Someone answers you. `offer` is a story they would like to tell.
    Talk { who: String, lines: Vec<Said>, offer: Option<String> },
    /// Heard in passing or over the radio.
    Heard { lines: Vec<Said> },
    Found { text: String },
    /// It went wrong and starts again. `text` says how.
    Again { text: String },
    Ended { story: String, ending: String },
}

/// One of the many residents, standing near you.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Local {
    pub id: u32,
    pub name: String,
    /// Which spot of `data/characters/setting/spots.ron` they stand on.
    pub spot: u16,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum LocalNews {
    /// Everyone about in the building you are nearest to. Sent on coming near and when it changes.
    Here { people: Vec<Local> },
    /// Small talk.
    Says { name: String, line: Said },
}
