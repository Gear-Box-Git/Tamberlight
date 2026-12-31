//! Making things: guns, armour, tools and ship parts out of refined goods.
//!
//! Plans, knowledge and taking things apart come from [`tl_market::craft`]. This crate adds what
//! they need to be a game: a plan for everything in `data/gear` and every ship part, benches with
//! queues, the quality of every heap of goods, and what quality does to the finished thing.
//!
//! All property moves through the ledger. Each call saves its orders, knowledge and entries in one
//! commit, so a crash at any moment loses and copies nothing, and repeating a `TxId` does nothing.
//!
//! The server uses it only when started with `--preview craft` or `--preview bases`. Nothing here can be bought with
//! real money, and there is no way to pay to finish sooner.
//!
//! Units: goods in whole kilograms, money in whole credits, time in whole minutes, quality 0 to 1000.

pub mod design;
pub mod effect;
pub mod grades;
pub mod rules;
mod shop;

pub use design::{Blueprint, Class, Design};
pub use grades::{Grades, STANDARD};
pub use rules::{Process, Rules};
pub use shop::{Bench, CraftError, Crafts, Ctx, Fault, Maker, Order, Packed, Work};
