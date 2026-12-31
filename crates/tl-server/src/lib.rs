//! The Tamberlight server. [`game::Game`] is the whole world with no network in it, so tests can
//! drive it directly. [`host::Host`] puts it online.

pub mod game;
pub mod host;
mod save;
pub mod sight;
mod stations;
pub mod wicks;
pub mod work;
