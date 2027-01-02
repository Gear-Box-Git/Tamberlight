//! The ship seller at Corrin. One ship of each player stands or flies in the world; the others are in store,
//! where they are only a line in the books and a saved state.

use super::*;
use crate::save::KIND_SYSTEMS;
use crate::stations::building;
use tl_core::deal::{OwnShip, ShipRow};
use tl_jobs::{Goal, Verb, SHIP_STORE};
use tl_ledger::Place;
use tl_market::ships::{ships, BACK};

/// The port of the seller, by its place in `stations`.
pub(super) const HERE: usize = 0;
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
        let insides = self.insides_in_store(who);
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
                let back = self.jobs.ships_of(who).into_iter().find(|s| s.0 == *ship).and_then(|(i, m)| self.back(who, i, &m, &insides)).ok_or(Refusal::NotAllowed)?;
                if back < *at_least {
                    return Err(Refusal::PriceMoved);
                }
                // Her parts and guns are paid for with her, and go with her.
                let ctx = Ctx { records: vec![RecordChange::delete(KIND_SYSTEMS, key(*ship))], ..ctx };
                self.jobs.sell_ship(ctx, who, *ship, back).map(drop).map_err(|e| refusal("selling a ship", e))
            }
            DealAsk::BringShip { ship } => self.bring_out(who, ctx, *ship),
            DealAsk::BuyRover { .. } | DealAsk::BringRover { .. } | DealAsk::StoreRover { .. } | DealAsk::SellRover { .. } => self.rover_deal(who, ctx, &ask),
            _ => Ok(()),
        };
        done?;
        self.pass_on_notices();
        let insides = self.insides_in_store(who);
        let for_sale = self.for_sale().map(|r| ShipRow { model: r.model, price: r.price }).collect();
        let mine = self.jobs.ships_of(who).into_iter().map(|(ship, model)| OwnShip { ship, in_store: self.jobs.in_store(ship), back: self.back(who, ship, &model, &insides), model }).collect();
        self.send(who, ToClient::Event(GameEvent::Deal(DealNews::Ships { for_sale, mine, rovers: self.rovers_for_sale(), my_rovers: self.rovers_of(who) })));
        Ok(())
    }

    /// What the seller has here: nothing that fits no pad of this port.
    fn for_sale(&self) -> impl Iterator<Item = tl_market::ships::ForSale> + '_ {
        let fits = |r: &tl_market::ships::ForSale| self.specs.get(&r.model).is_some_and(|s| self.stations[HERE].takes(s));
        ships().into_iter().filter(move |r| fits(r))
    }

    /// For the hull, and for what was bought for her as much as a dock gives for it.
    fn back(&self, who: AccountId, ship: ItemId, model: &str, insides: &HashMap<String, Vec<u8>>) -> Option<i64> {
        let first = self.jobs.player(who).is_some_and(|p| p.first_ship == ship);
        let hull = ships().iter().find(|r| r.model == model && !first).map(|r| r.price * BACK / 100)?;
        let out = self.ship(ship).and_then(|(id, _)| self.combat.as_ref()?.resale(id));
        Some(hull + out.or_else(|| tl_combat::resale(model, insides.get(&key(ship))?)).unwrap_or(0))
    }

    /// The saved insides of this player's ships in store.
    fn insides_in_store(&mut self, who: AccountId) -> HashMap<String, Vec<u8>> {
        let stored: Vec<_> = self.jobs.ships_of(who).into_iter().filter(|(i, _)| self.jobs.in_store(*i)).map(|(i, _)| key(i)).collect();
        if stored.is_empty() {
            return HashMap::new();
        }
        let all = self.jobs.ledger_mut().records(KIND_SYSTEMS).map_err(|e| log("the insides of ships in store", e)).unwrap_or_default();
        all.into_iter().filter(|(k, _)| stored.contains(k)).collect()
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
        let (minutes, start) = self.hurry_elsewhere(who, job)?;
        let port = self.stations.iter().find(|s| building(s.key) == start)?;
        let name = &self.world.body(port.id)?.name;
        Some(format!("It starts at {name} and has only {minutes} minutes. Take it from a job board there."))
    }

    /// The same for a job that starts at an outpost that is no port. Not each of those has a board, so it can be
    /// taken from here, by somebody who knows about the clock.
    fn clock_runs(&self, who: AccountId, job: &str) -> Option<String> {
        let (minutes, start) = self.hurry_elsewhere(who, job)?;
        let name = tl_jobs::outposts::named(start)?.name;
        Some(format!("It starts at {name}, and its {minutes} minutes run from when you take it."))
    }

    /// The minutes of a job with little time, and where it starts, for someone who is not there.
    fn hurry_elsewhere(&self, who: AccountId, job: &str) -> Option<(u32, &str)> {
        let content = self.jobs.content();
        let def = content.def(job)?;
        let minutes = def.due_minutes.into_iter().chain(def.expires_minutes).min().filter(|m| *m <= HURRY)?;
        let start = building(&content.sites.get(&def.from)?.station);
        (self.streets().port(who) != Some(start)).then_some((minutes, start))
    }

    /// On the job board, so that nobody loses a deposit finding out.
    pub(super) fn add_room_notes(&self, who: AccountId, screen: &mut GameEvent) {
        let GameEvent::Jobs { offers, .. } = screen else { return };
        for c in offers {
            c.notes.extend(self.too_late(who, &c.key).or_else(|| self.too_small(who, &c.key)).or_else(|| self.clock_runs(who, &c.key)));
        }
    }
}
