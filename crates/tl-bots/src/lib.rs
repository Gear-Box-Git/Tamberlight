//! Computer-run players that test the game by playing it.
//!
//! Every bot sees only what a client sees and decides afresh every tick, so it can carry on after a
//! cut line or a server restart. It talks through [`link::Link`].
//!
//! [`pilot::Pilot`] plays the first delivery on the real server, on foot and in flight.
//! [`bot::Bot`] plays many jobs against [`stand_in`], a grey-box server around the game's real job
//! and money rules, where faults can be planted and storage made to fail. Results against the
//! stand-in say nothing about the real server, flight or places.

pub mod bot;
pub mod decks;
pub mod link;
pub mod maker;
pub mod net_link;
pub mod pilot;
pub mod run;
pub mod sim_link;
pub mod stand_in;
pub mod trader;
pub mod walker;
