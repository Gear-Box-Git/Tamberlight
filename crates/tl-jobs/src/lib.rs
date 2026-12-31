//! Jobs, contracts, crates and the port tower.
//!
//! The server owns one [`Jobs`]. It passes on what players ask for (accept, pick up, strap, set
//! down) after checking reach, and reports what it sees happen ([`Fact`]). Each call saves property,
//! job progress and the server's own records in one transaction, then queues [`Notice`]s to send.
//!
//! Players are never believed: a job moves on only when the server reports a fact.

mod content;
mod job;
mod jobs;
mod tower;

pub use content::{Client, Content, ContentError, Danger, Goal, Good, JobDef, Line, NewPlayer, Site, Step};
pub use job::{Closed, CrewMember, ItemInfo, ItemKind, Job, Player};
pub use jobs::{Ctx, Fact, JobError, Jobs, Notice, Offer, KIND_ITEM, KIND_JOB, KIND_PLAYER, MAX_CREW};
pub use tower::{Landing, Tower, HOLD_SECONDS};
