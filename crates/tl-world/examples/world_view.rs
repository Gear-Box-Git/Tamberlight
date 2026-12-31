//! Loads the world's Godot classes without the rest of the game.

use godot::prelude::*;
use tl_world as _;

struct WorldView;

#[gdextension]
unsafe impl ExtensionLibrary for WorldView {}
