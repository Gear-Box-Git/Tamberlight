use glam::DVec3;
use tl_core::{
    msg::{Action, InputFrame, Snapshot, ToClient},
    EntityId,
};

/// Everything a bot can do to a server, and all it can learn from one.
pub trait Link {
    fn connected(&self) -> bool;
    fn connect(&mut self);
    /// May be lost.
    fn send_input(&mut self, input: InputFrame);
    /// Arrives once and in order while the line holds. If it is cut, nobody knows.
    fn request(&mut self, action: Action) -> u32;
    fn poll(&mut self) -> Vec<Incoming>;
}

#[derive(Clone, Debug)]
pub enum Incoming {
    Msg(ToClient),
    Snapshot(Snapshot),
    Info(Info),
}

/// Facts a player needs that `tl_core::msg` cannot carry yet (issue #2). Goes away once it can.
#[derive(Clone, Debug)]
pub enum Info {
    YourShip(EntityId),
    /// Offers are numbered from 0 for each player, so this also counts the jobs done.
    Offer { offer: u64 },
    Job { job: u64, crate_id: EntityId, deliver_to: DVec3 },
    Balance(i64),
}
