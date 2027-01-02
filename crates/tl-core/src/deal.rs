//! Shops, furnaces, stalls, standing orders, player contracts and face-to-face trade, as they cross
//! the network. The server program has it on in every world. In a `Game` without it, every ask is
//! refused as `Invalid` and no news is ever sent.
//!
//! Goods, places, sites and contract kinds are keys into `data/`, so the words stay with the client.
//! Prices in a shop are for whole crates, since that is what people carry.

use crate::{calls::{Claim, Cover}, paint::Scheme, EntityId, ItemId};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum DealAsk {
    /// What the shop at this port has and pays. Answered with [`DealNews::Shop`].
    Shop,
    /// Refused if it would cost more than `at_most`. The crates come out at the port's freight spot,
    /// or go straight into your ship on its pad.
    Buy { good: String, crates: u32, at_most: i64, aboard: bool },
    /// Sells crates of yours that stand at this port, or are aboard your ship on its pad.
    /// All or none. Refused if it would bring less than `at_least`.
    Sell { items: Vec<ItemId>, at_least: i64 },
    /// Has the dock hands bring freight here into your ship on its pad, or out of it. Only for goods too
    /// heavy to carry. At the end of a job this hands it over.
    Shift { items: Vec<ItemId>, aboard: bool },
    /// Stalls and standing orders at this port. Answered with [`DealNews::Stalls`].
    Stalls,
    /// A crate that stands here, or something you made or bought from its maker that is in your locker.
    List { item: ItemId, price: i64 },
    BuyListed { id: u64 },
    Unlist { id: u64 },
    /// Brings out something of yours that waits behind the counter here.
    Fetch { item: ItemId },
    Order { good: String, price: i64, crates: u32, hours: u32 },
    Fill { id: u64, item: ItemId },
    CancelOrder { id: u64 },
    /// Contracts anyone can sign, and yours. Answered with [`DealNews::Contracts`].
    Contracts,
    Post(ContractForm),
    Unpost { id: u64 },
    Sign { id: u64 },
    /// Gives money to someone standing near.
    Pay { to: EntityId, amount: i64 },
    /// Asks someone near to trade, or says yes to someone who asked. Answered with [`DealNews::Swap`].
    Swap { with: EntityId },
    /// Everything you put on the table now. Clears both agreements.
    Offer { credits: i64, items: Vec<ItemId> },
    /// Agrees to the table as it was at `rev`.
    Agree { rev: u32 },
    EndSwap,
    /// What the furnace here takes, and your batches in it. Answered with [`DealNews::Works`].
    Works,
    /// Puts crates of one good in the furnace. `method` is a key in `data/market/refining.ron`.
    Melt { method: String, items: Vec<ItemId> },
    /// More fuel for a batch that runs cold, or air for one that runs hot. Either way it is seen to until it
    /// drifts again.
    Tend { id: u64, hotter: bool },
    /// The ships for sale here, and yours. Answered with [`DealNews::Ships`].
    Ships,
    /// The new ship waits in store.
    BuyShip { model: String, at_most: i64 },
    /// Brings one of yours out of store to your hangar. The one that stands there is put away.
    BringShip { ship: ItemId },
    /// One in store, back to the seller.
    SellShip { ship: ItemId, at_least: i64 },
    /// Paints one of yours that is in store or stands here. Refused if it would cost more than `at_most`.
    PaintShip { ship: ItemId, paint: Scheme, at_most: i64 },
    /// Has the yard fit one of yours out for other work: `model` is one of her `fits`. She has to stand here, empty, whole
    /// and with nobody aboard. Refused if it would cost more than `at_most`, which is below 0 when money comes back.
    Refit { ship: ItemId, model: String, at_most: i64 },
    /// Insures one of yours that is in store or stands here, for more than she is now. It lasts until a claim.
    /// Refused if it would cost more than `at_most`.
    Insure { ship: ItemId, cover: Cover, at_most: i64 },
    /// Empties a batch that is ready. Whole crates come out at the port's freight spot or go into your
    /// ship; what does not fill a crate is kept for next time.
    Pour { id: u64, aboard: bool },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum DealNews {
    /// Trade is switched on here. Sent on joining.
    Open,
    Shop(Shop),
    Stalls { place: String, listings: Vec<ListingCard>, orders: Vec<OrderCard>, stored: Vec<OwnCrate>, gear: Vec<GearCard> },
    /// `sites` are where crates can be sent from this port, and `wanted` whom a bounty can name.
    Contracts { open: Vec<ContractCard>, sites: Vec<String>, wanted: Vec<WantedCard> },
    /// Someone near would like to trade.
    SwapAsked { by: EntityId },
    Swap(SwapView),
    /// The table is gone. `done` if the trade was made.
    SwapOver { done: bool },
    Works(Works),
    /// `colours` are those this player may paint with, keys in `data/market/paints.ron`.
    Ships { for_sale: Vec<ShipRow>, mine: Vec<OwnShip>, colours: Vec<String> },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ShipRow {
    /// File name in `data/ships`.
    pub model: String,
    pub price: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct OwnShip {
    pub ship: ItemId,
    pub model: String,
    /// Put away. Otherwise it is somewhere in the world.
    pub in_store: bool,
    /// What the seller gives for it. `None` for the ship you began with.
    pub back: Option<i64>,
    pub paint: Scheme,
    /// What painting it costs.
    pub paint_price: i64,
    /// What the yard could make of her, and what each change costs now. Below 0, money comes back.
    pub fits: Vec<ShipRow>,
    pub cover: Cover,
    /// Seconds to wait for another if she is destroyed.
    pub wait: u32,
    /// The better levels she can have, and what each costs now.
    pub covers: Vec<(Cover, i64)>,
    /// She was destroyed, and her owner has still to settle it.
    pub lost: Option<Claim>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Works {
    /// Key in `data/market/places.ron`.
    pub place: String,
    pub melts: Vec<MeltRow>,
    /// Yours that the furnace takes, here or aboard your ship on its pad.
    pub crates: Vec<OwnCrate>,
    pub batches: Vec<BatchCard>,
    /// Kilograms kept for you that do not fill a crate yet.
    pub kept: Vec<(String, i64)>,
}

/// One way to melt one good. The lists are for your first crate of it in [`Works::crates`], the first
/// two and so on. Zero kilograms means that the furnace will not take so little.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct MeltRow {
    pub method: String,
    pub good: String,
    pub gives: String,
    /// Credits for a tonne of it, here.
    pub per_tonne: i64,
    pub fee: Vec<i64>,
    pub kg: Vec<i64>,
    pub minutes: Vec<i64>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct BatchCard {
    pub id: u64,
    pub method: String,
    pub gives: String,
    /// With what tending has added so far, and what it could still add.
    pub kg: i64,
    pub more_kg: i64,
    /// `Some(true)` runs cold and wants fuel, `Some(false)` runs hot and wants air.
    pub wants: Option<bool>,
    /// Minutes until it is ready, and how long it takes in all.
    pub left: i64,
    pub takes: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Shop {
    /// Key in `data/market/places.ron`.
    pub place: String,
    /// The outpost this desk is at, where that only has what `place` sends it.
    pub outpost: Option<String>,
    /// Market minutes. Ages of prices count from here.
    pub minute: i64,
    /// Taken from what you sell, in hundredths of a percent.
    pub tax_bp: i64,
    /// There is a furnace here.
    pub furnace: bool,
    pub shelves: Vec<ShelfRow>,
    /// Yours, here or aboard your ship on its pad.
    pub crates: Vec<OwnCrate>,
    /// Freight of the jobs you are on, here or aboard your ship, for the dock hands to shift.
    pub cargo: Vec<OwnCrate>,
    /// What you have seen elsewhere, newest first.
    pub seen: Vec<SeenPrice>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ShelfRow {
    /// As shops know it, and what the crates it comes in are called.
    pub good: String,
    pub sold_as: String,
    pub crate_kg: i64,
    pub stock_kg: i64,
    pub room_kg: i64,
    /// Credits per tonne, for comparing.
    pub price: i64,
    /// What one crate costs, two crates, three and so on, as far as the stock and one purchase go.
    pub buy: Vec<i64>,
    /// What the next sound crate brings, after tax. `None` when the shop is full or out of money.
    pub sell: Option<i64>,
    /// What the first of your crates of this good brings after tax, the first two and so on, in the
    /// order of [`Shop::crates`].
    pub bring: Vec<i64>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct OwnCrate {
    pub item: ItemId,
    /// What the crate is called. The shop's name for the good can differ, as with freight.
    pub good: String,
    /// 0 to 1000.
    pub condition: u16,
    pub aboard: bool,
    /// What it alone would bring here now, after tax.
    pub worth: Option<i64>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct SeenPrice {
    pub place: String,
    pub good: String,
    /// Credits per tonne.
    pub price: i64,
    pub stock_kg: i64,
    /// Market minutes since you saw it.
    pub age: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ListingCard {
    pub id: u64,
    pub good: String,
    pub condition: u16,
    pub price: i64,
    pub seller: String,
    pub mine: bool,
    /// For something a player made. `good` is its design then, not a kind of crate.
    pub gear: Option<GearCard>,
}

/// A gun, a piece of armour or a part that a player made, as a buyer sees it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct GearCard {
    pub item: ItemId,
    /// As in `tl-craft`, such as `gun.ostrell_p9`.
    pub design: String,
    /// 500 is as good as from a shop, 1000 the best there is.
    pub quality: i64,
    pub maker: String,
    pub condition: u16,
    /// What is fitted to a gun, which is sold with it.
    pub parts: Vec<String>,
    /// About what it should bring.
    pub worth: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct OrderCard {
    pub id: u64,
    pub good: String,
    pub price: i64,
    pub left: u32,
    pub buyer: String,
    pub mine: bool,
    /// Unix seconds.
    pub ends: u64,
}

/// What a player fills in to hire others. The pay is locked when it is posted.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ContractForm {
    /// Key in `data/jobs/contracts.ron`.
    pub kind: String,
    pub about: String,
    /// How many, how many minutes or how many kilograms, for kinds that need a number.
    pub count: u32,
    /// May be left empty when there are crates: it is where they stand.
    pub from: String,
    pub to: String,
    /// Yours, standing at `from`.
    pub crates: Vec<ItemId>,
    pub flat: i64,
    /// Hundredths of a percent of the profit.
    pub share_bp: u16,
    pub least_share: i64,
    pub costs: i64,
    /// Held from whoever signs, for cargo that is lost.
    pub bond: i64,
    pub hours: u32,
}

/// Someone the law wants, whom a contract can name.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct WantedCard {
    /// Goes into [`ContractForm::about`].
    pub key: String,
    pub name: String,
    /// What the law pays by itself.
    pub bounty: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ContractCard {
    pub id: u64,
    pub poster: String,
    pub mine: bool,
    /// Unix seconds.
    pub ends: u64,
    pub form: ContractForm,
    /// The good in each crate.
    pub goods: Vec<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct SwapSide {
    pub credits: i64,
    pub crates: Vec<OwnCrate>,
    pub agreed: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct SwapView {
    pub with: EntityId,
    /// Send this back to agree. It goes up with every change.
    pub rev: u32,
    pub mine: SwapSide,
    pub theirs: SwapSide,
    /// Crates of yours close enough to offer.
    pub can_offer: Vec<OwnCrate>,
}
