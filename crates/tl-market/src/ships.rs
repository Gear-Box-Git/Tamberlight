//! Ships for sale.

use serde::Deserialize;

/// Percent of the price that the seller gives for a ship brought back.
pub const BACK: i64 = 60;

/// One entry of `data/market/ships.ron`.
#[derive(Clone, Debug, PartialEq, Deserialize)]
pub struct ForSale {
    /// File name in `data/ships`.
    pub model: String,
    pub price: i64,
    pub about: String,
    /// Sold only where there is ship combat.
    #[serde(default)]
    pub fights: bool,
}

pub fn ships() -> Vec<ForSale> {
    ron::from_str(include_str!("../../../data/market/ships.ron")).expect("data/market/ships.ron")
}
