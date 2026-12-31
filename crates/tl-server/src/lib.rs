//! The Tamberlight server. [`game::Game`] is the whole world with no network in it, so tests can
//! drive it directly. [`host::Host`] puts it online.

pub mod deals;
pub mod game;
pub mod host;
pub mod marks;
pub mod cases;
pub mod mining;
pub mod preview;
mod save;
pub mod hear;
pub mod sight;
mod stations;
mod walls;
pub mod work;
mod works;
