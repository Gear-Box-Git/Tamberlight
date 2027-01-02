//! Ships that are bought, kept in store and brought out. The free first ship can be put away but never sold.

use crate::{jobs::Change, Ctx, ItemInfo, ItemKind, JobError, Jobs};
use tl_core::{msg::Refusal, paint::Scheme, AccountId, ItemId};
use tl_ledger::{derive_id, Asset, Entry, Holder, Outcome, Place, Storage, MINT, SCRAP};

/// Where ships are kept that stand nowhere in the world.
pub const SHIP_STORE: &str = "ships";
/// The most ships one player can own.
pub const MOST_SHIPS: usize = 8;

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
        if self.loss_of(ship).is_some() {
            return Err(Refusal::Busy.into());
        }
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
        if self.loss_of(out).is_some() {
            return Err(Refusal::Busy.into());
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

    /// How she is painted. As the maker delivers her, if nobody has.
    pub fn paint_of(&self, ship: ItemId) -> Scheme {
        self.item(ship).map(|i| i.paint.clone()).unwrap_or_default()
    }

    /// Pays for paint and puts it on, both or neither. Whether the colours are theirs to use is for the seller.
    pub fn paint_ship(&mut self, ctx: Ctx, who: AccountId, ship: ItemId, paint: Scheme, price: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.ship(ship)?;
        // The first ship too, which cannot be sold.
        if self.ledger().holder(ship).is_none_or(|h| h.owner != who) {
            return Err(Refusal::Gone.into());
        }
        if price <= 0 || !paint.is_sound() || paint == self.paint_of(ship) {
            return Err(Refusal::Invalid.into());
        }
        let mut c = Change::with(ctx.records);
        c.pay(who, MINT, price);
        c.items.insert(ship, self.item(ship).map(|i| ItemInfo { paint, ..i.clone() }));
        self.save_sale(ctx.tx, c)
    }

    /// She becomes another model, for a price or with money back, both or neither. The same item, in the same paint.
    /// Whether the yard makes that of her is for the seller.
    pub fn refit_ship(&mut self, ctx: Ctx, who: AccountId, ship: ItemId, model: &str, price: i64) -> Result<Outcome, JobError> {
        if self.repeated(ctx.tx)? {
            return Ok(Outcome::AlreadyApplied);
        }
        self.ship(ship)?;
        if self.ledger().holder(ship).is_none_or(|h| h.owner != who) {
            return Err(Refusal::Gone.into());
        }
        if self.has_aboard(ship) || self.loss_of(ship).is_some() {
            return Err(Refusal::Busy.into());
        }
        let mut c = Change::with(ctx.records);
        match price {
            0 => {}
            1.. => c.pay(who, MINT, price),
            _ => c.pay(MINT, who, -price),
        }
        c.items.insert(ship, self.item(ship).map(|i| ItemInfo { kind: ItemKind::Ship { model: model.to_owned() }, ..i.clone() }));
        self.save_sale(ctx.tx, c)
    }

    /// Whether any crate or loose cargo is in her.
    pub fn has_aboard(&self, ship: ItemId) -> bool {
        let aboard = Place::Ship(ship);
        self.ledger().holdings().any(|(h, a, n)| h.place == aboard && n != 0 && matches!(a, Asset::Item(_) | Asset::Bulk(_)))
    }
}
