//! Having a ship of yours flown to the port you are at, as it crosses the network.

use crate::ItemId;
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum ShipAsk {
    /// Where your ships are. Answered with [`ShipNews::Yours`].
    List,
    /// Has it brought to the port where you are. Refused if it would cost more than `at_most`.
    Call { ship: ItemId, at_most: i64 },
    /// Never mind. Only until it has set off, and then nothing is paid.
    CallOff { ship: ItemId },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum ShipNews {
    /// `port` is the station whose pads are near you. `told` when nobody asked: you have just come out
    /// of prison or woken somewhere, and none of them is here.
    Yours { port: Option<u16>, ships: Vec<ShipCard>, told: bool },
    /// It is on its way in to land, and `fee` has been paid.
    Incoming { model: String, station: u16, fee: i64 },
    /// It stands on this pad, counted from 0.
    Here { model: String, station: u16, pad: u16 },
    /// The dock hands have taken it below, because others needed the hangar and nobody was with it.
    /// It can be called from the store for nothing.
    Stored { model: String, station: u16 },
    /// It will not come after all, and nothing was paid.
    Off { model: String, why: NoCall },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ShipCard {
    pub ship: ItemId,
    /// Key into `data/ships`.
    pub model: String,
    pub at: ShipAt,
    /// 0 to 1.
    pub hull: f32,
    pub fuel: f32,
    pub crates: u32,
    pub call: Call,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum ShipAt {
    /// On a pad of this station.
    Pad { station: u16 },
    /// In the store under this station, out of everyone's way and reach.
    Store { station: u16 },
    /// Down, or flying low, near this place.
    Near { body: u16 },
    /// In open space, and this is the nearest body.
    Space { body: u16 },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Call {
    /// It can be brought here. `mend` if it is in no state to fly and will be repaired first. `unload`
    /// if its crates have to stay at the port where it stands, because bringing them would cost
    /// more than you have.
    Can { fee: i64, seconds: u32, mend: bool, unload: bool },
    /// Asked for: seconds until it is seen coming in.
    Waiting { seconds: u32 },
    /// Every hangar that would do is taken: how many are before it, counting itself.
    Queued { place: u16 },
    /// Flying in to land.
    Landing,
    Not(NoCall),
}

/// Why a ship cannot be brought.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum NoCall {
    /// It stands at this port already.
    Here,
    /// You are not at a port with pads.
    NoPort,
    /// The pads here are too small for it.
    TooLarge,
    /// Someone is aboard.
    Aboard,
    /// Every pad here is taken.
    Full,
}
