use serde::{Deserialize, Serialize};
use tl_core::EntityId;
use crate::wick::Fitted;
use tl_flight::ShipState;
use tl_foot::FootState;

/// Exact state of what a player controls, for prediction. Travels as `own` in a snapshot.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Own {
    Ship { id: EntityId, state: Box<ShipState>, wick: Option<Box<Fitted>> },
    Person { id: EntityId, state: Box<FootState> },
    Rover { id: EntityId, state: Box<crate::rover::RoverState> },
}

impl Own {
    pub fn to_bytes(&self) -> Vec<u8> {
        postcard::to_stdvec(self).expect("plain data always encodes")
    }
    pub fn from_bytes(bytes: &[u8]) -> Option<Self> {
        postcard::from_bytes(bytes).ok()
    }
}
