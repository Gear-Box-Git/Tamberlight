//! Connects the shared Rust code to Godot. Everything Godot sees goes through the `Game` node.

pub mod combat;
pub mod deals;
pub mod doors;
mod game;
pub mod jobs;
pub mod link;
pub mod nav;
mod people;
pub mod pilot;
pub mod social;
pub mod tales;
mod variant;
pub mod view;
pub mod walker;
pub mod wire;

use godot::prelude::*;
// Linked for the Godot classes they register.
use tl_world as _;

struct Tamberlight;

#[gdextension]
unsafe impl ExtensionLibrary for Tamberlight {}
