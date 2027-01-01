//! Player bases: claims, modules that drones build while you are away, power, water, stores and
//! defence, on the three moons and the big rocks of the Grindstone.
//!
//! [`Bases`] is the service the server calls. [`Base`] is one base, and [`Base::advance`] is the whole
//! simulation: the same sums whether a minute or a month has passed, so bases run while nobody is on.
//! Loose goods, things and credits are only ever in the ledger. [`Survey`] answers for the ground and
//! the weather.
//!
//! The server uses it only when started with `--preview bases`. Nothing here can be bought with
//! real money: no plots, modules, storage, or building time.
//!
//! Units: whole minutes, watts, grams inside a base and kilograms in the ledger.

mod base;
mod bases;
pub mod ground;
pub mod rules;
pub mod view;

pub use base::{Base, Build, Cell, Job, Link, Module, News, Owner, Role, Tally, Trouble, STEP};
pub use bases::{raiders, BaseError, Bases, By, Ctx, Fault, Need, LOST};
pub use ground::{Sky, Spot, Survey, Under, Weather};
pub use rules::{Rules, FUEL};
