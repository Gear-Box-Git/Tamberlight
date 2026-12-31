//! What goes on inside a ship: power, heat, fuses, fire, air, shields, armour, damage, repair,
//! ship guns and crew stations. Pure functions: no clock, no network, no global state.
//!
//! Nothing on `main` uses this crate yet. It is step 2 work, built and tested ahead of time.
//!
//! The server keeps one [`Systems`] per ship next to its flight state and each tick:
//! 1. turns people's requests into [`order`] calls,
//! 2. calls [`step`] with what flight says about the outside,
//! 3. copies [`Systems::condition`] into the flight state, so this crate and tl-flight never meet.
//!
//! Shots go through [`guns::try_fire`], which gives one [`guns::FireEvent`] per burst, and land
//! through [`hit`].

pub mod arena;
pub mod bots;
pub mod crew;
pub mod damage;
pub mod dock;
pub mod guns;
pub mod missiles;
pub mod parts;
mod rng;
pub mod spec;
pub mod state;
mod step;

pub use crew::{order, Job, No, Order, Person};
pub use damage::{hit, Damage, Hit, HitResult};
pub use parts::{Consumer, Grade, Maker, Part, PartKind};
pub use spec::{Preset, Role, SystemsSpec};
pub use state::{Condition, Event, Status, Systems};
pub use step::{step, Outside};
