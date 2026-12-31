//! Computer-run players that test the game by playing it.
//!
//! [`bot::Bot`] sees only what a client sees and decides afresh every tick, so it can carry on
//! after a cut line or a server restart. It talks through [`link::Link`]. Until the real server
//! can run a delivery, [`stand_in`] plays the server's part around the game's real job and money
//! rules. Results against it say nothing about the real server, flight or places.

pub mod bot;
pub mod courier;
pub mod decks;
pub mod link;
pub mod pilot;
pub mod run;
pub mod sim_link;
pub mod stand_in;
pub mod trader;
