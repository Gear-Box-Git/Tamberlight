//! Having a ship brought to the port where its owner stands, from wherever it was left.
//!
//! One that is in the store of that very port comes up in a hangar for nothing. Any other is flown in
//! for a fee: after a short wait it comes into sight a little way off, and the autopilot lands it on a free pad,
//! with its cargo aboard and its tank as it was. One that could not fly is repaired first, for more
//! money. Nobody is ever refused for being poor: like a tow, it then costs what they have, but crates
//! that they cannot pay for stay at the port where the ship stands.
//!
//! Until it comes into sight nothing has changed, so a server that dies loses only the call. From then
//! on it is a ship in flight with a pad kept for it, which is saved together with the fee.

use super::*;
use tl_core::calls::{Call, NoCall, ShipAsk, ShipAt, ShipCard, ShipNews};

/// Credits for a ship that can fly, and for one that has to be repaired first.
pub const FEE: i64 = 120;
pub const MEND_FEE: i64 = 600;
/// More for each crate aboard: what the best early freight job pays for one, or calling a loaded ship
/// would be a way to earn that without flying.
pub const CRATE_FEE: i64 = 300;
/// Seconds until it comes into sight: from the store, from this port, from anywhere else, and more for repairs.
pub const WAIT_STORE: u64 = 4;
pub const WAIT_HERE: u64 = 15;
pub const WAIT_AWAY: u64 = 40;
pub const WAIT_MEND: u64 = 20;
/// In a test world.
pub const WAIT_TEST: u64 = 5;
/// Less of the tank than this counts as dry.
const DRY: f64 = 0.05;
/// How long it waits for a pad once its owner has walked off, and how long it may take to land before it is set down, seconds.
const PATIENCE: u64 = 120;
const LANDS_IN: u64 = 150;
/// Where it comes into sight: metres out from the pad, and up.
const FROM_RING: (f64, f64) = (700.0, 60.0);
const FROM_SKY: (f64, f64) = (1_500.0, 500.0);

#[derive(Default)]
pub(super) struct Calls(BTreeMap<ItemId, Called>);

struct Called {
    who: AccountId,
    station: usize,
    fee: i64,
    mend: bool,
    unload: bool,
    crates: u32,
    /// When it is due in sight. Once it is, when it must be down.
    due: Tick,
    /// The tank it came with, once it is flying in.
    tank: Option<f64>,
    /// Its place in the queue for a hangar.
    queued: Option<u16>,
    /// When its owner was last at the port.
    seen: Tick,
}

impl Calls {
    /// Whether a ship was called and is not in sight yet.
    pub(super) fn waits(&self, ship: ItemId) -> bool {
        self.0.get(&ship).is_some_and(|c| c.tank.is_none())
    }
    /// Whether one is being flown in.
    pub(super) fn coming(&self, ship: ItemId) -> bool {
        self.0.get(&ship).is_some_and(|c| c.tank.is_some())
    }
}

impl<S: Storage> Game<S> {
    pub(super) fn ask_ships(&mut self, who: AccountId, ctx: Ctx, ask: ShipAsk) -> Result<(), Refusal> {
        let mine = |g: &Self, item| g.own_ships(who).find(|id| g.ships[id].item == item).ok_or(Refusal::Gone);
        match ask {
            ShipAsk::List => {}
            ShipAsk::Call { ship, at_most } => {
                let id = mine(self, ship)?;
                match self.may_call(who, id) {
                    Call::Can { fee, .. } if fee > at_most => return Err(Refusal::PriceMoved),
                    Call::Can { fee, seconds, mend, unload } => {
                        let station = self.port_near(who).ok_or(Refusal::TooFar)?;
                        let due = Tick(self.tick.0 + u64::from(seconds) * SECOND);
                        let crates = self.crates_aboard(ship);
                        self.calls.0.insert(ship, Called { who, station, fee, mend, unload, crates, due, tank: None, queued: None, seen: self.tick });
                        self.called_ship(who, ship);
                    }
                    Call::Waiting { .. } | Call::Queued { .. } | Call::Landing => {} // asked twice, it is one call
                    Call::Lost(_) => return Err(Refusal::Busy),
                    Call::Not(why) => return Err(match why {
                        NoCall::NoPort => Refusal::TooFar,
                        NoCall::Full | NoCall::TooLarge => Refusal::NoSpace,
                        NoCall::Here | NoCall::Aboard => Refusal::Busy,
                    }),
                }
            }
            ShipAsk::Settle { ship, whole, at_most } => self.settle(who, ctx, ship, whole, at_most)?,
            ShipAsk::CallOff { ship } => {
                mine(self, ship)?;
                if self.calls.0.get(&ship).is_some_and(|c| c.tank.is_some()) {
                    return Err(Refusal::Busy);
                }
                self.forget_call(ship);
            }
        }
        self.tell_ships(who, false);
        Ok(())
    }

    /// To someone just out of prison or a hospital bed, unless a ship of theirs is there.
    pub(super) fn say_where_ships_are(&mut self, who: AccountId) {
        let locked_up = self.fight.as_ref().is_some_and(|f| f.sentence_left(who, self.now as i64).is_some());
        let here = |id| matches!(self.may_call(who, id), Call::Not(NoCall::Here) | Call::Waiting { .. } | Call::Queued { .. } | Call::Landing);
        let (mut own, any) = (self.own_ships(who), self.own_ships(who).next().is_some());
        if !locked_up && any && !own.any(here) {
            drop(own);
            self.tell_ships(who, true);
        }
    }

    /// Gives up a call, with the place in the queue it had.
    pub(super) fn forget_call(&mut self, ship: ItemId) {
        let Some(c) = self.calls.0.remove(&ship) else { return };
        if self.ship(ship).is_none_or(|(id, _)| self.ships[&id].at != Some(c.station)) {
            self.stations[c.station].tower.left(ship);
        }
    }

    pub(super) fn tell_ships(&mut self, who: AccountId, told: bool) {
        let out = self.own_ships(who).map(|id| {
            let s = &self.ships[&id];
            let tank = self.specs[&s.model].fuel_capacity;
            ShipCard {
                ship: s.item,
                model: s.model.clone(),
                at: self.whereabouts_of(s),
                hull: s.state.hull as f32,
                fuel: (s.state.fuel / tank) as f32,
                crates: self.crates_aboard(s.item),
                cover: self.jobs.cover_of(s.item),
                wait: self.wait_for(&s.model),
                call: self.may_call(who, id),
            }
        });
        // What has to be settled comes first. One of those can be in the seller's store, for another that is out.
        let mut ships: Vec<_> = self.lost_in_store(who).into_iter().chain(out).collect();
        ships.sort_by_key(|s| !matches!(s.call, Call::Lost(_)));
        let news = ShipNews::Yours { port: self.port_near(who).map(|i| self.stations[i].id), ships, told };
        self.send(who, ToClient::Event(GameEvent::Ships(news)));
    }

    /// The station with pads whose pads someone is near.
    fn port_near(&self, who: AccountId) -> Option<usize> {
        let me = self.people.get(&who)?.pose();
        let me = match me.frame {
            FrameId::Interior(ship) | FrameId::Beside(ship) => me.out_of(&self.ships.get(&ship)?.state.pose),
            _ => me,
        };
        self.nearest_port(&me).filter(|(i, far)| *far < PORT && self.stations[*i].target(0).is_some()).map(|n| n.0)
    }

    fn whereabouts_of(&self, s: &Ship) -> ShipAt {
        if let Some(station) = s.stowed {
            return ShipAt::Store { station };
        }
        if let Some(i) = s.at {
            return ShipAt::Pad { station: self.stations[i].id };
        }
        let body = match s.state.pose.frame {
            FrameId::Body(b) => b,
            _ => self.world.nearest_body(self.in_system(&s.state.pose), self.tick).unwrap_or(body::TAMBER),
        };
        let low = s.state.on_ground() || ground_near(&self.world, &s.state.pose, self.tick);
        if low { ShipAt::Near { body } } else { ShipAt::Space { body } }
    }

    fn crates_aboard(&self, ship: ItemId) -> u32 {
        self.jobs.ledger().items_at(&tl_ledger::Place::Ship(ship)).count() as u32
    }

    pub(super) fn may_call(&self, who: AccountId, id: EntityId) -> Call {
        let s = &self.ships[&id];
        if let Some(c) = self.claim_on(who, s.item) {
            return Call::Lost(c);
        }
        if let Some(c) = self.calls.0.get(&s.item) {
            let seconds = c.due.0.saturating_sub(self.tick.0).div_ceil(SECOND) as u32;
            return match c.queued {
                _ if c.tank.is_some() => Call::Landing,
                Some(place) if seconds == 0 => Call::Queued { place },
                _ => Call::Waiting { seconds },
            };
        }
        let Some(station) = self.port_near(who) else { return Call::Not(NoCall::NoPort) };
        if let Some(no) = self.cannot_come(id, station) {
            return Call::Not(no);
        }
        let spec = &self.specs[&s.model];
        let (st, limp) = (&s.state, s.state.condition);
        let mend = st.hull <= 0.0 || st.fuel < spec.fuel_capacity * DRY || st.faults != Default::default() || limp.lift.min(limp.thrusters) < 0.5;
        let near = self.nearest_port(&st.pose).is_some_and(|(i, far)| i == station && far < TOW_STUCK);
        let below = s.stowed == Some(self.stations[station].id);
        let wait = if below { WAIT_STORE } else if near { WAIT_HERE } else { WAIT_AWAY } + if mend { WAIT_MEND } else { 0 };
        if self.test.is_some() {
            return Call::Can { fee: 0, seconds: WAIT_TEST as u32, mend, unload: false };
        }
        let (alone, has) = (if mend { MEND_FEE } else if below { 0 } else { FEE }, self.jobs.ledger().credits(who));
        let crates = if below { 0 } else { CRATE_FEE * i64::from(self.crates_aboard(s.item)) };
        // Out in the country there is nobody to leave them with.
        let unload = crates > 0 && alone + crates > has && (s.at.is_some() || s.in_store()) && s.was.down;
        let fee = if unload { alone } else { alone + crates };
        Call::Can { fee: fee.min(has), seconds: wait as u32, mend, unload }
    }

    fn cannot_come(&self, id: EntityId, station: usize) -> Option<NoCall> {
        let s = &self.ships[&id];
        let st = &self.stations[station];
        let spec = &self.specs[&s.model];
        if s.at == Some(station) && s.was.down && s.state.hull > 0.0 {
            return Some(NoCall::Here);
        }
        if !tl_sim::pad_fits(st.id, spec) {
            return Some(NoCall::TooLarge);
        }
        if self.people.values().any(|p| p.foot.frame == FrameId::Interior(id)) {
            return Some(NoCall::Aboard);
        }
        None
    }

    /// Once a second.
    pub(super) fn step_calls(&mut self) {
        let all: Vec<_> = self.calls.0.iter().map(|(item, c)| (*item, c.who, c.station, c.due, c.tank)).collect();
        for (item, who, station, due, tank) in all {
            let Some((id, _)) = self.ship(item) else {
                self.forget_call(item);
                continue;
            };
            if self.port_near(who) == Some(station) {
                self.calls.0.get_mut(&item).expect("just listed").seen = self.tick;
            }
            let late = self.tick.0 >= due.0;
            // Loading it now would get freight carried for the price of an empty ship.
            let loaded = tank.is_none() && self.crates_aboard(item) > self.calls.0[&item].crates;
            let done = match tank {
                None if loaded => Some(Err(NoCall::Aboard)),
                None if !late => self.cannot_come(id, station).map(Err),
                None => match self.cannot_come(id, station) {
                    Some(why) => Some(Err(why)),
                    None if self.send_in(id, item) => None,
                    None => (self.tick.0 >= self.calls.0[&item].seen.0 + PATIENCE * SECOND).then_some(Err(NoCall::Full)),
                },
                Some(tank) => {
                    let s = &self.ships[&id];
                    let down = s.at == Some(station) && s.was.down;
                    // Lost its way, was shot at, or somebody parked under it.
                    if !down && (late || s.state.hull <= 0.0) {
                        self.set_down(id, station);
                    }
                    let s = self.ships.get_mut(&id).expect("just seen");
                    if s.at == Some(station) && s.was.down {
                        s.state.fuel = s.state.fuel.max(tank);
                        // Its whole weight on its legs, not half held up by thrusters.
                        let rest = tl_core::ship::Assists { hold_velocity: false, ..Default::default() };
                        s.levers = PilotInput { mode: s.state.visible.mode, gear_down: true, assists: rest, ..PilotInput::default() };
                        Some(Ok(()))
                    } else {
                        None
                    }
                }
            };
            let Some(done) = done else { continue };
            if done.is_ok() { self.calls.0.remove(&item); } else { self.forget_call(item) }
            let s = &self.ships[&id];
            let (model, st) = (s.model.clone(), &self.stations[station]);
            let news = match done {
                Ok(()) => {
                    let pad = st.pad_under(&self.world, &s.state.pose, self.tick).unwrap_or_default();
                    let news = ShipNews::Here { model, station: st.id, pad };
                    self.record_place(id, Some(station));
                    news
                }
                Err(why) => ShipNews::Off { model, why },
            };
            self.send(who, ToClient::Event(GameEvent::Ships(news)));
            self.tell_ships(who, false);
        }
    }

    /// Brings a ship into sight of the port with a pad kept for it, or up into its hangar, and takes the
    /// fee. False if there is no pad for it yet.
    fn send_in(&mut self, id: EntityId, item: ItemId) -> bool {
        let Some(c) = self.calls.0.get(&item) else { return false };
        let (who, station, fee, mend, unload, queued) = (c.who, c.station, c.fee, c.mend, c.unload, c.queued);
        let spec = self.specs[&self.ships[&id].model].clone();
        let port = self.stations[station].id;
        let below = self.ships[&id].stowed == Some(port);
        let was_at = self.ships[&id].at;
        if was_at == Some(station) {
            self.stations[station].tower.left(item); // it comes back in, perhaps to where it stood
        }
        let need = self.stations[station].need(&spec, below);
        let line = self.stations[station].tower.hail_for(item, need, self.now);
        let place = match line {
            TowerLine::Queue { place } => Some(place),
            _ => None,
        };
        self.calls.0.get_mut(&item).expect("just seen").queued = place;
        if place != queued && place.is_some() {
            self.tell_ships(who, false);
        }
        let TowerLine::Cleared { pad } = line else {
            if was_at == Some(station) {
                // It is still standing there.
                let on = self.stations[station].pad_under(&self.world, &self.ships[&id].state.pose, self.tick);
                on.into_iter().for_each(|p| self.stations[station].park(item, p));
            }
            return false;
        };
        let rises = below && self.stations[station].target(pad).is_some();
        let Some(on) = self.on_pad(station, pad, &spec) else { return false };
        if rises && !self.may_come_up(station, pad, who) {
            return false;
        }
        if unload {
            self.leave_crates(who, id);
        }
        for (i, st) in self.stations.iter_mut().enumerate() {
            if i != station {
                st.tower.left(item);
            }
        }
        let pose = if rises {
            on
        } else {
            let (out, up) = if port == body::CORRIN { FROM_RING } else { FROM_SKY };
            let pos = on.pos + on.forward() * (out + fleet::reach(&spec)) + on.up() * up;
            Pose { pos, rot: tl_flight::state::level(-on.forward(), on.up()), ..on }
        };

        let s = self.ships.get_mut(&id).expect("just seen");
        let before = (s.state.clone(), s.levers, s.at, std::mem::take(&mut s.was), s.stowed);
        let mut state = ShipState::new(pose, &spec);
        if !mend {
            (state.hull, state.fuel, state.reserve) = (s.state.hull, s.state.fuel, s.state.reserve);
            (state.condition, state.faults) = (s.state.condition, s.state.faults);
        }
        state.cargo = s.state.cargo;
        let tank = if mend { s.state.fuel.max(spec.fuel_capacity * TRIP_FUEL) } else { s.state.fuel };
        state.fuel = tank;
        let mode = state.visible.mode;
        if rises {
            s.levers = PilotInput { mode, gear_down: true, ..PilotInput::default() };
            (s.at, s.was.down) = (Some(station), true);
        } else {
            state.visible.gear = 0.0;
            s.levers = PilotInput { mode, assists: tl_core::ship::Assists { autoland: true, ..Default::default() }, ..PilotInput::default() };
            (s.at, s.excused) = (None, true);
        }
        s.state = state;
        (s.waiting, s.stowed) = (None, None);
        s.doors = CabinDoors::default();

        // Paid and on its way in one save.
        let mut ctx = Ctx::new(TxId(rand::random()), self.now);
        ctx.records.push(self.ship_record(&self.ships[&id]));
        let paid = match self.jobs.fine(ctx, who, fee) {
            Ok(paid) => paid,
            Err(e) => {
                log("fee for a ship that was called", e);
                let s = self.ships.get_mut(&id).expect("just seen");
                (s.state, s.levers, s.at, s.was, s.stowed) = before;
                self.stations[station].tower.left(item);
                if let Some((i, pad)) = s.at.and_then(|i| Some((i, self.stations[i].pad_under(&self.world, &s.state.pose, self.tick)?))) {
                    self.stations[i].park(item, pad);
                }
                return false;
            }
        };
        if let Some(c) = self.combat.as_mut().filter(|_| mend) {
            c.renew(id);
        }
        if let Some(w) = &mut self.wicks {
            w.clear(id);
        }
        // From a store elsewhere it has left that port only now.
        let left = was_at.or_else(|| before.4.filter(|_| !rises).and_then(|p| self.stations.iter().position(|s| s.id == p)));
        if let Some(i) = left {
            self.report(Fact::Left { ship: item, station: self.stations[i].key });
        }
        let model = self.ships[&id].model.clone();
        if rises {
            self.stations[station].park(item, pad);
            self.record_place(id, Some(station));
            self.calls.0.remove(&item);
            self.send(who, ToClient::Event(GameEvent::Ships(ShipNews::Here { model, station: port, pad })));
            self.tell_ships(who, false);
            return true;
        }
        self.record_place(id, None);
        self.tower_says(station, id, TowerLine::Cleared { pad });
        let c = self.calls.0.get_mut(&item).expect("just seen");
        (c.tank, c.due) = (Some(tank), Tick(self.tick.0 + LANDS_IN * SECOND));
        self.send(who, ToClient::Event(GameEvent::Ships(ShipNews::Incoming { model, station: port, fee: paid })));
        self.tell_ships(who, false);
        true
    }

    /// Has the dock hands take everything out of a ship on a pad, to where freight stands at that port.
    fn leave_crates(&mut self, who: AccountId, id: EntityId) {
        let s = &self.ships[&id];
        let Some(st) = s.at.map(|i| &self.stations[i]).or_else(|| self.stations.iter().find(|p| Some(p.id) == s.stowed)) else { return };
        let site = crate::deals::port_named(st.key).map_or(st.site, |p| p.freight);
        let aboard: Vec<ItemId> = self.jobs.ledger().items_at(&tl_ledger::Place::Ship(s.item)).collect();
        for item in aboard {
            if let Err(e) = self.jobs.shift(Ctx::new(TxId(rand::random()), self.now), who, item, None, site) {
                log("leaving a crate at the port", e);
            }
        }
        self.pass_on_notices();
    }

    /// Straight on to its pad, when flying there did not work out. Without one it goes on trying.
    fn set_down(&mut self, id: EntityId, station: usize) {
        let s = &self.ships[&id];
        let (item, spec) = (s.item, self.specs[&s.model].clone());
        let Some(pose) = self.stand_on(station, item, &spec) else { return };
        let Some(pad) = self.stations[station].pad_under(&self.world, &pose, self.tick) else { return };
        let s = self.ships.get_mut(&id).expect("just seen");
        let mut state = ShipState::new(pose, &spec);
        (state.hull, state.fuel, state.reserve, state.cargo) = (s.state.hull.max(PATCHED), s.state.fuel, s.state.reserve, s.state.cargo);
        state.condition = s.state.condition;
        s.state = state;
        s.levers = PilotInput { mode: s.state.visible.mode, gear_down: true, ..PilotInput::default() };
        s.was.down = true;
        self.touch_down(id, station, pad);
    }
}

/// Low enough that it was left at this place rather than above it.
fn ground_near(world: &World, pose: &Pose, tick: Tick) -> bool {
    tl_sim::ground_under(world, pose, tick).is_some_and(|g| g.height < 500.0)
}
