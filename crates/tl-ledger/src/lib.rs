//! Who owns what, and where it is. Every credit, ship and crate in the game is here exactly once.
//!
//! All property moves through [`Ledger::apply`] or [`Ledger::commit`]. A change is a list of
//! [`Entry`] values that must sum to zero for each asset, so nothing appears or vanishes: new money
//! and new things come out of [`MINT`], and destroyed things go to [`SCRAP`].
//!
//! Money here is in-game credits only. Nothing in this crate touches real payments.

mod behind;
pub mod conformance;
mod ledger;
pub mod parcel;
mod storage;
mod types;

pub use behind::Behind;
pub use ledger::{Audit, Ledger, LedgerError};
pub use storage::{digest, Applied, Batch, DayTotal, DayTotals, Fault, MemoryStorage, Outcome, RecordChange, Storage, StorageError, TxRecord};
pub use types::{derive_id, npc_account, Asset, Entry, Holder, ParseError, Place, AWAY, MINT, SCRAP};
