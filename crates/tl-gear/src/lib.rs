//! Things people carry and wear: the hand tool, guns, gun parts and armour.
//!
//! Pure rules with no clock, network or global state. The server runs them and decides;
//! the client runs the same code to predict. Randomness always comes in as a seed.
//!
//! Only [`tool`] is used by milestone 1. Everything else waits for step 4.

pub mod tool;
