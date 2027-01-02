//! The Tamberlight server. [`game::Game`] is the whole world with no network in it, so tests can
//! drive it directly. [`host::Host`] puts it online.

pub mod animals;
pub mod circle;
pub mod bases;
pub mod cluster;
pub mod fight;
pub mod deals;
pub mod events;
pub mod fleet;
pub mod game;
pub mod host;
pub mod make;
pub mod marks;
pub mod twists;
pub mod cases;
pub mod mining;
pub mod old_power;
pub mod preview;
pub mod residents;
pub mod save;
pub mod hear;
pub mod sight;
pub mod stations;
pub mod tales;
pub mod traffic;
mod walls;
pub mod wicks;
pub mod work;
mod works;
