//! Ships and rovers that are bought, kept in store and brought out. The free first ship can be put away but
//! never sold.

use crate::{jobs::Change, Ctx, ItemInfo, ItemKind, JobError, Jobs, Notice};
use tl_core::{msg::Refusal, AccountId, ItemId};
use tl_ledger::{derive_id, Asset, Entry, Holder, Outcome, Place, Storage, MINT, SCRAP};

/// Where ships are kept that stand nowhere in the world.
pub const SHIP_STORE: &str = "ships";
/// The most ships one player can own.
pub const MOST_SHIPS: usize = 8;

/// Where rovers are kept that stand nowhere in the world.
pub const ROVER_STORE: &str = "rovers";
/// The most rovers one player can own.
pub const MOST_ROVERS: usize = 4;

/// The id a rover gets from the request that bought it.
pub fn rover_id(tx: tl_core::TxId) -> ItemId {
    ItemId(derive_id("bought_rover", &[tx.0]))
}

/// The id a ship gets from the request that bought it.
pub fn ship_id(tx: tl_core::TxId) -> ItemId {
    ItemId(derive_id("bought_ship", &[tx.0]))
}

impl<S: Storage> Jobs<S> {
    /// Everything this player owns that flies, in a fixed order, and its model.
    pub fn ships_of(&self, who: AccountId) -> Vec<(ItemId, String)> {
        let model = |i: ItemId| if let ItemKind::Ship { model } = &self.item(i)?.kind { Some((i, model.clone())) } else { None };
        let mut all: Vec<_> = self.ledger().items().filter(|(_, h)| h.owner == who).filter_map(|(i, _)| model(i)).collect();
        all.sort_unstable();
        all
    }
    pub fn in_store(&self, ship: ItemId) -> bool {
        self.ledger().holder(ship).is_some_and(|h| h.place == Place::Store(SHIP_STORE.into()))
    }

    /// The new ship waits in store.
    pub fn buy_ship(&mut self, ctx: Ctx, who: AccountId, model: &str, price: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        if price <= 0 || self.player(who).is_none() {
            return Err(Refusal::Invalid.into());
        }
        if self.ships_of(who).len() >= MOST_SHIPS {
            return Err(Refusal::NoSpace.into());
        }
        let ship = ship_id(ctx.tx);
        let mut c = Change::with(ctx.records);
        c.pay(who, MINT, price);
        c.entries.extend(Entry::item(Holder::wallet(MINT), Holder::new(who, Place::Store(SHIP_STORE.into())), ship));
        c.items.insert(ship, Some(ItemInfo::new(ItemKind::Ship { model: model.to_owned() })));
        self.save_sale(ctx.tx, c)
    }

    /// One in store goes back to the seller.
    pub fn sell_ship(&mut self, ctx: Ctx, who: AccountId, ship: ItemId, price: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.ship(ship)?;
        let at = self.own(who, ship)?;
        if !self.in_store(ship) || price <= 0 {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        c.pay(MINT, who, price);
        c.entries.extend(Entry::item(at, Holder::wallet(SCRAP), ship));
        c.items.insert(ship, None);
        self.save(ctx.tx, c)
    }

    /// Puts one ship away and brings another out to a site, both or neither.
    pub fn change_ships(&mut self, ctx: Ctx, who: AccountId, away: Option<ItemId>, out: ItemId, site: &str) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        let site = self.at(Some(site))?;
        let mut c = Change::with(ctx.records);
        for (ship, to) in away.map(|s| (s, Place::Store(SHIP_STORE.into()))).into_iter().chain([(out, site)]) {
            self.ship(ship)?;
            let from = self.ledger().holder(ship).filter(|h| h.owner == who).cloned().ok_or(Refusal::Gone)?;
            if self.has_aboard(ship) {
                return Err(Refusal::Busy.into());
            }
            c.entries.extend(Entry::item(from, Holder::new(who, to), ship));
        }
        self.save(ctx.tx, c)
    }

    /// Every rover there is, where it is and its model, in a fixed order.
    pub fn rovers(&self) -> Vec<(ItemId, Holder, String)> {
        let model = |i: ItemId| if let ItemKind::Rover { model } = &self.item(i)?.kind { Some(model.clone()) } else { None };
        let mut all: Vec<_> = self.ledger().items().filter_map(|(i, h)| Some((i, h.clone(), model(i)?))).collect();
        all.sort_unstable_by_key(|r| r.0);
        all
    }

    /// The new rover waits in store.
    pub fn buy_rover(&mut self, ctx: Ctx, who: AccountId, model: &str, price: i64) -> Result<Outcome, JobError> {
        if price <= 0 {
            return Err(Refusal::Invalid.into());
        }
        self.new_rover(ctx, who, model, price, Place::Store(ROVER_STORE.into()))
    }

    pub(crate) fn new_rover(&mut self, ctx: Ctx, who: AccountId, model: &str, price: i64, to: Place) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        if self.player(who).is_none() {
            return Err(Refusal::Invalid.into());
        }
        if self.rovers().iter().filter(|r| r.1.owner == who).count() >= MOST_ROVERS {
            return Err(Refusal::NoSpace.into());
        }
        let rover = rover_id(ctx.tx);
        let mut c = Change::with(ctx.records);
        if price > 0 {
            c.pay(who, MINT, price);
        }
        c.entries.extend(Entry::item(Holder::wallet(MINT), Holder::new(who, to), rover));
        c.items.insert(rover, Some(ItemInfo::new(ItemKind::Rover { model: model.to_owned() })));
        self.save_sale(ctx.tx, c)
    }

    /// One in store goes back to the seller.
    pub fn sell_rover(&mut self, ctx: Ctx, who: AccountId, rover: ItemId, price: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.rover(rover)?;
        let at = self.own(who, rover)?;
        if at.place != Place::Store(ROVER_STORE.into()) || price <= 0 {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        c.pay(MINT, who, price);
        c.entries.extend(Entry::item(at, Holder::wallet(SCRAP), rover));
        c.items.insert(rover, None);
        self.save(ctx.tx, c)
    }

    /// Takes a rover out of store into the world, or puts it away for a fee. Where it stands in the world is
    /// the server's own record.
    pub fn move_rover(&mut self, ctx: Ctx, who: AccountId, rover: ItemId, out: bool, fee: i64, ashore: Option<&str>) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.rover(rover)?;
        let at = self.own(who, rover)?;
        let store = Place::Store(ROVER_STORE.into());
        let (from, to) = if out { (store, Place::Loose) } else { (Place::Loose, store) };
        if at.place != from || fee < 0 {
            return Err(Refusal::Invalid.into());
        }
        if ashore.is_none() && self.has_aboard(rover) {
            return Err(Refusal::Busy.into());
        }
        let mut c = Change::with(ctx.records);
        if let Some(site) = ashore {
            for item in self.ledger().items_at(&Place::Ship(rover)) {
                let at = self.ledger().holder(item).cloned().ok_or(Refusal::Gone)?;
                let to = Holder::new(at.owner, self.at(Some(site))?);
                c.entries.extend(Entry::item(at, to, item));
                c.notices.push(Notice::CrateMoved { item });
            }
        }
        if fee > 0 {
            c.pay(who, MINT, fee);
        }
        c.entries.extend(Entry::item(at, Holder::new(who, to), rover));
        self.save_sale(ctx.tx, c)
    }

    /// Whether any crate or loose cargo is in her.
    pub fn has_aboard(&self, ship: ItemId) -> bool {
        let aboard = Place::Ship(ship);
        self.ledger().holdings().any(|(h, a, n)| h.place == aboard && n != 0 && matches!(a, Asset::Item(_) | Asset::Bulk(_)))
    }
}
