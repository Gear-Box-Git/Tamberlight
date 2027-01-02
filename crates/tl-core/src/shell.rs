//! Flying a long burn beside a friend, inside one shell. The rules are in `crates/tl-server/src/shell.rs`.

use crate::EntityId;
use serde::{Deserialize, Serialize};

/// A ship and who it is known by.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Mate {
    pub ship: EntityId,
    pub name: String,
    /// The body or town their burn goes to.
    pub to: Option<u16>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum ShellNews {
    /// How things are now, whenever they change. To whoever flies the ship.
    Now {
        /// Who shares the burn: the one that leads, or all that go along.
        with: Vec<Mate>,
        /// This ship leads: its drive lights for all of them.
        leads: bool,
        /// Ships of friends near by, with a course set, that this one could go along with.
        offers: Vec<Mate>,
    },
    /// A ship does not go along after all. `who` is its pilot, or nothing when it is the ship you fly.
    Left { who: Option<String>, why: ShellEnd },
}

/// Why a ship does not go along, or no longer does.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum ShellEnd {
    /// Too little fuel for the whole way.
    Fuel,
    /// Not in travel mode with the heat panels open when the other drive lit.
    NotReady,
    /// The drive, engines or panels are damaged.
    Broken,
    /// Too far off when the other drive lit, or moving too fast beside it.
    Apart,
    /// A station, a moon, air or another ship is in the way of this one.
    Blocked,
    /// The one that led gave up their course.
    CalledOff,
    /// The one that led dropped out on the way, and this ship goes on by itself.
    OnAlone,
}
