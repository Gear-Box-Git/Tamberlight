//! Connects the shared Rust code to Godot. Everything Godot sees goes through the `Game` node.

pub mod combat;
pub mod damping;
pub mod deals;
pub mod doors;
pub mod engineering;
pub mod events;
pub mod facts;
mod fight;
mod game;
pub mod gear;
pub mod homes;
pub mod jobs;
pub mod link;
pub mod map;
pub mod nav;
mod people;
pub mod pilot;
pub mod shell;
pub mod rovers;
pub mod social;
mod strolls;
pub mod tales;
mod trams;
mod variant;
pub mod view;
pub mod walker;
pub mod way;
pub mod wire;

use godot::prelude::*;
// Linked for the Godot classes they register.
use tl_world as _;

struct Tamberlight;

/// Works out where the caves meet the ground, which takes a second or two, while the loading screen is up.
static CAVES: std::sync::Mutex<Option<std::thread::JoinHandle<()>>> = std::sync::Mutex::new(None);

#[gdextension]
unsafe impl ExtensionLibrary for Tamberlight {
    fn on_stage_init(stage: InitStage) {
        if stage == InitStage::Scene {
            *CAVES.lock().unwrap() = Some(std::thread::spawn(|| drop(tl_world::World::current())));
        }
    }

    fn on_stage_deinit(stage: InitStage) {
        // The library is closed next, and code that is still running would go with it.
        if stage == InitStage::Scene {
            if let Some(t) = CAVES.lock().unwrap().take() {
                let _ = t.join();
            }
        }
    }
}
