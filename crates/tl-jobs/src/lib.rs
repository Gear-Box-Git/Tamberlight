//! Jobs, contracts, crates and the port tower.
//!
//! The server owns one [`Jobs`]. It passes on what players ask for (accept, pick up, strap, set
//! down) after checking reach, and reports what it sees happen ([`Fact`]). Each call saves property,
//! job progress and the server's own records in one transaction, then queues [`Notice`]s to send.
//!
//! Players are never believed: a job moves on only when the server reports a fact.

mod content;
mod contracts;
mod cover;
mod job;
mod jobs;
pub mod cases;
pub mod fights;
mod testing;
pub mod marks;
mod prize;
pub mod rush;
mod tower;
mod trade;
mod travel;
pub mod twists;
pub mod outposts;
mod yard;

pub use content::{Area, BeginAs, Client, Content, ContentError, Danger, Goal, Good, Grade, JobDef, Line, Mishap, NewPlayer, Prop, Score, Site, Spot, Step, Verb, Work, BODIES};
pub use contracts::{deal_id, Contract, NewContract, Posting, ShareOwed, LEAST_PAY, MOST_HOURS, MOST_SHARE_BP, SHARE_DAYS};
pub use cover::{Loss, Settled};
pub use job::{Closed, CrewMember, ItemInfo, ItemKind, Job, Player, Standing, Why};
pub use jobs::{Ctx, Fact, JobError, Jobs, Notice, Offer, Purse, KIND_ITEM, KIND_JOB, KIND_LISTING, KIND_ORDER, KIND_PLAYER, KIND_POSTING, KIND_SHARE, MAX_CREW, MOST_IN_HAND, RESTS};
pub use yard::{ship_id, MOST_SHIPS, SHIP_STORE};
pub use prize::finders_keepers;
pub use tower::{Landing, Need, Room, Tower, HOLD_SECONDS};
pub use trade::{bought_id, crate_id, locker, Listing, NewOrder, Order, Side, SwapTable, MOST_ORDERED, MOST_SWAPPED, LOCKER, NEW_ACCOUNT_DAILY, SETTLED_AFTER_JOBS, SOUND};
