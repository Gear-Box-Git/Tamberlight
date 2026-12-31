//! Connects the shared Rust code to Godot. Everything Godot sees goes through the `Game` node.

mod game;
pub mod link;
mod variant;
pub mod view;
pub mod wire;

use godot::prelude::*;

struct Tamberlight;

#[gdextension]
unsafe impl ExtensionLibrary for Tamberlight {}
