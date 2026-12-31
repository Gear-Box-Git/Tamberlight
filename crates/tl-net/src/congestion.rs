use quinn::congestion::{Controller, ControllerFactory};
use std::{any::Any, sync::Arc, time::Instant};

/// Game traffic is small and paced by the tick, so a lost packet usually means bad Wi-Fi and
/// not a full pipe. The standard controllers cut their rate on every loss, which at 5% loss
/// would starve snapshots. This one only backs off when nothing gets through.
#[derive(Clone)]
pub(crate) struct GameWindow {
    window: u64,
}

const FULL: u64 = 512 * 1024;
const LEAST: u64 = 16 * 1024;

impl Controller for GameWindow {
    fn on_end_acks(&mut self, _: Instant, _: u64, _: bool, _: Option<u64>) {
        self.window = (self.window + 2 * 1200).min(FULL);
    }
    fn on_congestion_event(&mut self, _: Instant, _: Instant, persistent: bool, _: u64) {
        if persistent {
            self.window = (self.window / 2).max(LEAST);
        }
    }
    fn on_mtu_update(&mut self, _: u16) {}
    fn window(&self) -> u64 {
        self.window
    }
    fn clone_box(&self) -> Box<dyn Controller> {
        Box::new(self.clone())
    }
    fn initial_window(&self) -> u64 {
        FULL / 4
    }
    fn into_any(self: Box<Self>) -> Box<dyn Any> {
        self
    }
}

pub(crate) struct GameWindowFactory;

impl ControllerFactory for GameWindowFactory {
    fn build(self: Arc<Self>, _: Instant, _: u16) -> Box<dyn Controller> {
        Box::new(GameWindow { window: FULL / 4 })
    }
}
