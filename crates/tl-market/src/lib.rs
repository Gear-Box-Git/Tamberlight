//! Markets: finite stock, moving prices, refining and crafting. Pure rules, no clock, no network.
//!
//! Nothing here owns property. Every function that moves goods or money returns balanced ledger
//! entries, and the caller commits them. Use [`Market::transact`] so that a refused commit
//! leaves the market as it was.
//!
//! In every world the server program opens. Called `trade` in `tl-server/src/preview.rs`.
//!
//! Units: goods in whole kilograms, money in whole credits, prices in credits per tonne, time in
//! whole minutes.

pub mod cover;
pub mod craft;
pub mod market;
pub mod dig;
pub mod paints;
pub mod refine;
pub mod seen;
pub mod ships;
pub mod spec;

pub use market::{Condition, Market, MarketState, Quote, Receipt, Shipment, Shortage};
pub use spec::MarketSpec;

use tl_ledger::{npc_account, Asset, Entry, Holder, Place, MINT};

/// Where goods and money come from and go to: mines, residents' wages, tax, waste.
pub fn world() -> Holder {
    Holder::wallet(MINT)
}

/// A market's money.
pub fn till(place: &str) -> Holder {
    Holder::wallet(npc_account(&format!("market.{place}")))
}

/// A market's goods.
pub fn warehouse(place: &str) -> Holder {
    Holder::new(npc_account(&format!("market.{place}")), Place::Store(format!("{place}.market")))
}

/// Goods aboard computer-run freighters.
pub fn freight() -> Holder {
    Holder::new(npc_account("freight"), Place::Store("freight".into()))
}

pub(crate) fn pay(out: &mut Vec<Entry>, from: Holder, to: Holder, credits: i64) {
    debug_assert!(credits >= 0);
    if credits > 0 {
        out.extend(Entry::credits(from, to, credits));
    }
}

pub(crate) fn carry(out: &mut Vec<Entry>, from: Holder, to: Holder, good: &str, kg: i64) {
    debug_assert!(kg >= 0);
    if kg > 0 {
        out.extend(Entry::transfer(from, to, Asset::Bulk(good.into()), kg));
    }
}

/// Why a market, furnace or workbench said no.
#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum MarketError {
    UnknownPlace,
    /// This place does not deal in that good.
    NotTraded,
    /// Against the law here. Try somewhere with fewer questions.
    Banned,
    BadAmount,
    NotEnoughStock,
    WarehouseFull,
    /// The shop has run out of credits to buy with.
    ShopOutOfMoney,
    /// The price moved past the limit the player agreed to.
    PriceMoved,
    WrongMaterial,
    NotReady,
    NotLearned,
    UnknownShipment,
}
