//! How Tamberlight talks over the internet: QUIC, one encrypted connection per player.
//!
//! Datagrams carry inputs and snapshots, where only the newest matters. One ordered stream
//! carries requests, replies and events, which must all arrive exactly once even if the
//! connection drops and comes back.
//!
//! Voice goes in datagrams of its own, straight from one player to those who may hear them.
//!
//! * Client half: [`Client`], [`InputClock`], [`Predictor`], [`RemoteView`],
//!   [`voice::Microphone`], [`voice::Voices`].
//! * Server half: [`Server`], [`InputBuffer`].
//! * Testing: [`badlink::BadLink`], a UDP relay that delays, drops, repeats and reorders.
//!
//! Both halves run their own threads. Everything here is called from ordinary blocking code
//! such as a Godot `_process` or a server tick, and none of it waits on the network.

pub mod badlink;
mod client;
mod clock;
mod congestion;
mod identity;
mod input;
mod predict;
mod server;
mod view;
pub mod voice;
pub mod wire;

pub use client::{Client, ClientEvent, ConnectOptions, EndReason, LinkStats};
pub use clock::{InputClock, ViewClock};
pub use identity::{Fingerprint, Identity, KnownServers, Trust};
pub use input::{check_action, clean_control, InputBuffer};
pub use predict::{Correction, Predictor, Smoother};
pub use server::{RefuseReason, RequestId, Server, ServerEvent, ServerOptions};
pub use wire::{packed_size, PackedEntity};
pub use view::{RemoteView, Sample};

/// UDP port used when none is given.
pub const DEFAULT_PORT: u16 = 28250;

#[derive(Debug)]
pub enum NetError {
    Io(std::io::Error),
    Identity(String),
    Setup(String),
}

impl std::fmt::Display for NetError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            NetError::Io(e) => write!(f, "{e}"),
            NetError::Identity(e) => write!(f, "identity file: {e}"),
            NetError::Setup(e) => write!(f, "network setup: {e}"),
        }
    }
}

impl std::error::Error for NetError {}

impl From<std::io::Error> for NetError {
    fn from(e: std::io::Error) -> Self {
        NetError::Io(e)
    }
}
