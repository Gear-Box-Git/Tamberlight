//! Ships for sale.

use serde::Deserialize;

/// Percent of the price that the seller gives for a ship brought back.
pub const BACK: i64 = 60;

/// One entry of `data/market/ships.ron`.
#[derive(Clone, Debug, PartialEq, Deserialize)]
pub struct ForSale {
    /// File name in `data/ships`, or in `data/vehicles`.
    pub model: String,
    pub price: i64,
    pub about: String,
}

/// The same for rovers, whose models are in `data/vehicles`.
pub fn rovers() -> Vec<ForSale> {
    ron::from_str(include_str!("../../../data/market/rovers.ron")).expect("data/market/rovers.ron")
}

pub fn ships() -> Vec<ForSale> {
    ron::from_str(include_str!("../../../data/market/ships.ron")).expect("data/market/ships.ron")
}
