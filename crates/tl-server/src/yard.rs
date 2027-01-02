//! The ship seller at Corrin. One ship of each player stands or flies in the world; the others are in store,
//! where they are only a line in the books and a saved state.

use super::*;
use crate::save::KIND_SYSTEMS;
use tl_core::{deal::{OwnShip, ShipRow}, paint::Scheme};
use tl_jobs::{Goal, Verb, SHIP_STORE};
use tl_ledger::Place;
use tl_market::{paints::Paints, ships::{ships, BACK}};

/// The port of the seller, by its place in `stations`.
const HERE: usize = 0;
/// A job with no more minutes than this is taken where it starts: flying there first would use them up.
const HURRY: u32 = 45;

impl<S: Storage> Game<S> {
    /// The ship this player has in the world: the one they brought out, or the one they began with.
    pub(super) fn ship_out(&self, who: AccountId) -> Option<ItemId> {
        let first = self.jobs.player(who)?.first_ship;
        let mut own = self.ships.values().filter(|s| s.owner == who && !s.lent).map(|s| s.item);
        own.clone().find(|i| *i == first).or_else(|| own.next())
    }

    pub(super) fn at_the_yard(&mut self, who: AccountId, ctx: Ctx, ask: DealAsk) -> Result<(), Refusal> {
        let port = self.with_deals(|_, _, town| crate::deals::Town::port(town, who)).flatten();
        if port != Some(self.stations[HERE].key) {
            return Err(Refusal::TooFar);
        }
        let again = self.jobs.ledger_mut().applied(ctx.tx).map_err(|e| refusal("ships", e.into()))?.is_some();
        let done = match &ask {
            _ if again => Ok(()),
            DealAsk::BuyShip { model, at_most } => {
                let row = self.for_sale().find(|r| r.model == *model).ok_or(Refusal::Invalid)?;
                if row.price > *at_most {
                    return Err(Refusal::PriceMoved);
                }
                self.jobs.buy_ship(ctx, who, model, row.price).map(drop).map_err(|e| refusal("buying a ship", e))
            }
            DealAsk::SellShip { ship, at_least } => {
                let back = self.jobs.ships_of(who).into_iter().find(|s| s.0 == *ship).and_then(|(i, m)| self.back(who, i, &m)).ok_or(Refusal::NotAllowed)?;
                if back < *at_least {
                    return Err(Refusal::PriceMoved);
                }
                self.jobs.sell_ship(ctx, who, *ship, back).map(drop).map_err(|e| refusal("selling a ship", e))
            }
            DealAsk::BringShip { ship } => self.bring_out(who, ctx, *ship),
            DealAsk::PaintShip { ship, paint, at_most } => self.paint_ship(who, ctx, *ship, paint, *at_most),
            _ => Ok(()),
        };
        done?;
        self.pass_on_notices();
        let for_sale = self.for_sale().map(|r| ShipRow { model: r.model, price: r.price }).collect();
        let paints = Paints::standard();
        let mine = self.jobs.ships_of(who).into_iter().map(|(ship, model)| OwnShip {
            in_store: self.jobs.in_store(ship),
            back: self.back(who, ship, &model),
            paint: self.jobs.paint_of(ship),
            paint_price: self.paint_price(&paints, &model),
            ship,
            model,
        }).collect();
        let colours = self.colours(&paints, who);
        self.send(who, ToClient::Event(GameEvent::Deal(DealNews::Ships { for_sale, mine, colours })));
        Ok(())
    }

    /// What the seller has here: nothing that fits no pad of this port.
    fn for_sale(&self) -> impl Iterator<Item = tl_market::ships::ForSale> + '_ {
        let fits = |r: &tl_market::ships::ForSale| self.specs.get(&r.model).is_some_and(|s| self.stations[HERE].takes(s));
        ships().into_iter().filter(move |r| fits(r))
    }

    fn back(&self, who: AccountId, ship: ItemId, model: &str) -> Option<i64> {
        let first = self.jobs.player(who).is_some_and(|p| p.first_ship == ship);
        ships().iter().find(|r| r.model == model && !first).map(|r| r.price * BACK / 100)
    }

    /// The colours this player was given or has earned.
    fn colours(&self, paints: &Paints, who: AccountId) -> Vec<String> {
        let done = self.jobs.player(who).map_or(0, |p| p.done.values().sum());
        let looks = self.circles.as_ref().and_then(|c| c.social().person(who)).map(|p| &p.looks);
        paints.colours.iter().filter(|c| c.is_open(done, |key| looks.is_some_and(|l| l.contains(key)))).map(|c| c.key.clone()).collect()
    }

    fn paint_price(&self, paints: &Paints, model: &str) -> i64 {
        paints.price(self.specs.get(model).map_or(0.0, |s| s.size.x))
    }

    fn paint_ship(&mut self, who: AccountId, ctx: Ctx, item: ItemId, paint: &Scheme, at_most: i64) -> Result<(), Refusal> {
        let (_, model) = self.jobs.ships_of(who).into_iter().find(|s| s.0 == item).ok_or(Refusal::Gone)?;
        let paints = Paints::standard();
        if !paint.is_sound() || paint.colours.iter().any(|k| !k.is_empty() && paints.get(k).is_none()) {
            return Err(Refusal::Invalid);
        }
        let (open, now) = (self.colours(&paints, who), self.jobs.paint_of(item));
        // What she wears already stays hers to wear.
        if paint.colours.iter().any(|k| !k.is_empty() && !open.contains(k) && !now.colours.contains(k)) {
            return Err(Refusal::NotAllowed);
        }
        let id = self.ships.iter().find(|(_, s)| s.item == item).map(|(id, _)| *id);
        if id.is_some_and(|id| !self.is_at_the_yard(id)) {
            return Err(Refusal::NotAllowed);
        }
        let price = self.paint_price(&paints, &model);
        if price > at_most {
            return Err(Refusal::PriceMoved);
        }
        self.jobs.paint_ship(ctx, who, item, paint.clone(), price).map_err(|e| refusal("painting a ship", e))?;
        if let Some(id) = id {
            self.send_seen(id, GameEvent::Painted { ship: id, paint: paint.clone() });
        }
        Ok(())
    }

    /// Whether this ship stands in a hangar of the seller's port, or in that port's store.
    fn is_at_the_yard(&self, id: EntityId) -> bool {
        let (s, yard) = (&self.ships[&id], &self.stations[HERE]);
        s.stowed == Some(yard.id) || (s.at == Some(HERE) && s.was.down && yard.pad_under(&self.world, &s.state.pose, self.tick).is_some())
    }

    /// Changes the ship in this player's hangar for one in store.
    fn bring_out(&mut self, who: AccountId, ctx: Ctx, item: ItemId) -> Result<(), Refusal> {
        let (_, model) = self.jobs.ships_of(who).into_iter().find(|s| s.0 == item).ok_or(Refusal::Gone)?;
        let spec = self.specs.get(&model).filter(|_| self.jobs.in_store(item)).cloned().ok_or(Refusal::Invalid)?;
        // One in the world at a time. The one that is out has to be here, empty.
        let old = self.ships.iter().find(|(_, s)| s.owner == who && !s.lent).map(|(id, s)| (*id, s.item));
        let mut pad = None;
        let here = self.stations[HERE].id;
        if let Some((id, _)) = old {
            let s = &self.ships[&id];
            pad = self.stations[HERE].pad_under(&self.world, &s.state.pose, self.tick).filter(|_| s.at == Some(HERE) && s.was.down);
            if pad.is_none() && s.stowed != Some(here) {
                return Err(Refusal::NotAllowed);
            }
            if self.people.values().any(|p| p.foot.frame == FrameId::Interior(id)) {
                return Err(Refusal::Busy);
            }
        }
        // Where the old one stands, if she fits there, or any other hangar. With none free she waits below,
        // to be called at a ship desk.
        let pad = pad.filter(|p| tl_sim::fits(here, *p, &spec));
        let spot = pad.map(|p| self.stations[HERE].pads[usize::from(p)]).or_else(|| self.stand_on(HERE, item, &spec));
        let under = |p: &Person| spot.is_some_and(|spot| p.foot.frame == spot.frame && {
            let at = spot.rot.inverse() * (p.foot.pos - spot.pos);
            at.x.abs() < spec.size.z / 2.0 && at.z.abs() < spec.size.x / 2.0 && (-1.0..spec.size.y + 1.0).contains(&at.y)
        });
        if !self.stations[HERE].takes(&spec) || self.people.values().any(under) {
            return Err(Refusal::NoSpace);
        }
        let mut ctx = ctx;
        if let Some((id, _)) = old {
            ctx.records.push(self.ship_record(&self.ships[&id]));
            ctx.records.extend(self.combat.as_ref().and_then(|c| Some(RecordChange::put(KIND_SYSTEMS, key(self.ships[&id].item), c.record(id)?))));
            ctx.records.extend(self.wicks.iter().flat_map(Wicks::records));
        }
        let site = self.stations[HERE].site;
        self.jobs.change_ships(ctx, who, old.map(|o| o.1), item, site).map_err(|e| refusal("changing ships", e))?;

        // The books have changed. From here on nothing may fail.
        if let Some((id, item)) = old {
            self.end_loan(id);
            debug_assert!(self.jobs.in_store(item));
        }
        if let Some(pad) = pad {
            self.stations[HERE].park(item, pad);
        }
        if let Err(e) = self.add_ship(item, None) {
            log("bringing out a ship", e);
        }
        self.as_it_was(item, &spec);
        if let Some(spot) = spot {
            self.with_crates(|w, _, near, _| w.make_way(near, spot.frame, spot.up(), &spec.gear.feet.iter().map(|f| spot.pos + spot.rot * *f).collect::<Vec<_>>()));
        }
        Ok(())
    }

    /// Being in store mends nothing and fills no tank.
    fn as_it_was(&mut self, item: ItemId, spec: &ShipSpec) {
        let mut saved = |kind| match self.jobs.ledger_mut().records(kind) {
            Ok(all) => all.into_iter().find(|(k, _)| *k == key(item)).map(|r| r.1),
            Err(e) => {
                log("a ship from store", e);
                None
            }
        };
        let (state, systems) = (saved(KIND_SHIP), saved(KIND_SYSTEMS));
        let before = state.and_then(|b| serde_json::from_slice::<SavedShip>(&b).ok()).and_then(|s| s.restore(spec));
        let Some((id, s)) = self.ships.iter_mut().find(|(_, s)| s.item == item) else { return };
        if let Some(b) = before {
            (s.state.fuel, s.state.hull, s.state.reserve) = (b.fuel, b.hull, b.reserve);
        }
        let id = *id;
        if let Some(mut c) = self.combat.take() {
            let s = &self.ships[&id];
            c.add(id, &self.ship_name(s), &s.model, systems.as_deref());
            self.combat = Some(c);
        }
        debug_assert!(!self.jobs.ledger().holder(item).is_some_and(|h| h.place == Place::Store(SHIP_STORE.into())));
    }

    /// Why the load of this job can never go into the ship this player has out. `None` if it can.
    pub(super) fn too_small(&self, who: AccountId, job: &str) -> Option<String> {
        let content = self.jobs.content();
        let def = content.def(job)?;
        // Goods to buy for it come as crates too, by the tonne where there is freight of them.
        let (good, wanted) = if def.crates > 0 {
            (def.good.as_str(), usize::from(def.crates))
        } else {
            let bought = def.steps.iter().filter_map(|s| if let Goal::Do(Verb::Buy, good, kg) = &s.goal { Some((content.freight(good), *kg)) } else { None });
            let loads: Vec<_> = bought.filter_map(|(good, kg)| Some((good, (f64::from(kg) / content.goods.get(good)?.crate_mass_kg).ceil() as usize))).collect();
            (loads.first()?.0, loads.iter().map(|l| l.1).sum())
        };
        let edge = content.goods.get(good)?.crate_edge_m;
        let out = self.ship_out(who)?;
        let ship = self.ships.values().find(|s| s.item == out)?;
        let room = self.holds.get(&ship.model).map_or(0, |h| h.bays.iter().filter(|b| b.size + 1e-6 >= edge).count());
        let crates = |n: usize| if n == 1 { "1 crate".into() } else { format!("{n} crates") };
        (room < wanted).then(|| format!("Your {} has places for {} of this size. This job has {}.", self.specs[&ship.model].name, crates(room), wanted))
    }

    /// Why a job with little time cannot be taken from here: it starts at another port, and the flight there
    /// would use the time up. `None` if it can.
    pub(super) fn too_late(&self, who: AccountId, job: &str) -> Option<String> {
        let content = self.jobs.content();
        let def = content.def(job)?;
        let minutes = def.due_minutes.into_iter().chain(def.expires_minutes).min().filter(|m| *m <= HURRY)?;
        let start = &content.sites.get(&def.from)?.station;
        let near = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, specs: &self.specs, doors: &self.doors };
        let name = &self.world.body(self.stations.iter().find(|s| s.key == start)?.id)?.name;
        (near.port(&self.stations, who) != Some(start.as_str())).then(|| format!("It starts at {name} and has only {minutes} minutes. Take it from a job board there."))
    }

    /// On the job board, so that nobody loses a deposit finding out.
    pub(super) fn add_room_notes(&self, who: AccountId, screen: &mut GameEvent) {
        let GameEvent::Jobs { offers, .. } = screen else { return };
        for c in offers {
            c.notes.extend(self.too_late(who, &c.key).or_else(|| self.too_small(who, &c.key)));
        }
    }
}
