//! The Tamberlight server. [`game::Game`] is the whole world with no network in it, so tests can
//! drive it directly. [`host::Host`] puts it online.

pub mod bases;
pub mod deals;
pub mod game;
pub mod host;
pub mod make;
pub mod preview;
mod save;
pub mod sight;
mod stations;
pub mod work;
mod works;
