//! Law: crimes and who saw them, area threat and tax, bounties, marshals, patrol stops and prison.
//! Pure rules, no clock, no network. The caller passes the time, in seconds since any fixed moment
//! that keeps counting while the server is off, so prison time runs while a player is away.
//!
//! Money moves only as ledger entries that the caller commits.
//!
//! The server's side is in `crates/tl-server/src/fight`: `law.rs`, `police.rs` and `prison.rs`.

pub mod book;
pub mod chase;
pub mod hits;
pub mod marshal;
pub mod prison;
pub mod spec;
pub mod stop;

pub use book::{Area, Arrest, LawBook, Outlaw, Relation, Reported, Report, Witness};
pub use spec::{Crime, LawSpec, Level};

/// Seconds. See the crate notes.
pub type Time = i64;

pub const MINUTE: Time = 60;
pub const DAY: Time = 24 * 60 * MINUTE;

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum LawError {
    UnknownArea,
    /// Nothing to pay or serve.
    NotWanted,
    /// Wanted players and recent serious offenders cannot join.
    BadRecord,
    NotAMarshal,
    /// The game sees no reason for this stop. It goes on the marshal's record.
    NoCause,
    RankTooLow,
    OffDuty,
    NotAPrisoner,
    BadAmount,
    OutOfReach,
    /// This person was held and let go a few minutes ago.
    HeldLately,
}
