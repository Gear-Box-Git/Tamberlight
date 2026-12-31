//! Computer-run players that test the game by playing it.
//!
//! [`bot::Bot`] sees only what a client sees and decides afresh every tick, so it can carry on
//! after a cut line or a server restart. It talks through [`link::Link`]. Until the real server
//! can run a delivery, [`stand_in`] plays the server's part; results against it say that the bot
//! and the checks work, and nothing about the real server.

pub mod bot;
pub mod books;
pub mod link;
pub mod run;
pub mod sim_link;
pub mod stand_in;
