//! The six animals: what they are, how they decide, and what the server has to know about them.
//!
//! The server owns every animal. It calls [`Wildlife::step`] with a [`Habitat`] (ground, water,
//! wind) and the people and ships nearby, then sends [`Visible`] to clients. There is no clock,
//! no global state and no outside randomness, so the same inputs give the same animals.
//!
//! Nothing here is switched on yet: `data/animals/wildlife.ron` says `enabled: false`, and
//! [`Wildlife::populate`] places nothing until that changes (build step 7).

mod act;
mod drive;
mod habitat;
mod mind;
mod rng;
mod scan;
mod spec;
mod wildlife;

pub use act::Act;
pub use habitat::{Ground, Habitat, Presence, PresenceKind};
pub use rng::Rng;
pub use scan::{FieldNotes, ScanError, SpeciesNotes};
pub use spec::{Catalogue, Footstep, Gait, Kind, Mind, Note, Region, Site, Spec, SpecError, WildlifePlan};
pub use wildlife::{Animal, AnimalId, Event, Group, GroupId, Mode, Visible, Wildlife};
