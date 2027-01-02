//! Rovers: who owns them, who sits in them, and where they are kept. How they drive is in `tl_sim::rover`.
//!
//! They are sold at Corrin with the ships. The books say whose each is, and whether it is in store or out in the
//! world. Where it is out there is a record of its own, saved with each move that matters. The crates on its bed
//! are aboard it in the books, as those in a hold are aboard the ship, and go wherever it goes: see `work.rs`.

use super::*;
use crate::work::Bed;
use tl_core::{deal::{OwnRover, ShipRow}, rover::DriveInput};
use tl_ledger::{Holder, Place};
use tl_market::ships::{rovers as on_sale, BACK};
use tl_sim::place::crate_block;
use tl_sim::rover::{overturned, rover_spec, set_right, step_rover, RoverSpec, RoverState, DRIVER, RIGHT};

pub const KIND_ROVER: &str = "rover";
/// Someone in a suit, kg.
const BODY: f64 = 90.0;
/// Seconds that an empty battery takes to fill, in a ship's hold or at a port.
const FILL: f64 = 600.0;
/// This far in front of whoever asks for one, metres.
const AHEAD: f64 = 3.6;
/// Percent of the price that it costs to have one put away that stands somewhere else.
const FETCH: i64 = 5;
/// Nobody may stand nearer than this to where one is brought, metres.
const ROOM: f64 = 2.5;

pub(super) struct Rover {
    item: ItemId,
    owner: AccountId,
    model: String,
    pub(super) state: RoverState,
    /// What whoever is at the wheel holds down. `None` with nobody there.
    input: Option<DriveInput>,
    /// The crates on its bed: weight in kg, size in metres, and which place.
    cargo: Vec<(u32, f64, u8)>,
    /// Lamps, percent of charge and weight of the crates, as last told to those who see it.
    told: (u8, u8, u32),
}

#[derive(serde::Serialize, serde::Deserialize)]
struct Saved {
    owner: AccountId,
    model: String,
    pose: Pose,
    charge: f64,
    /// The ship whose hold it is in, or that it floats beside, as their numbers change from run to run.
    #[serde(default)]
    aboard: Option<ItemId>,
}

#[derive(Default)]
pub(super) struct Rovers {
    all: BTreeMap<EntityId, Rover>,
    /// In the hold of a ship that is not in the world now. Their records stay as they are.
    away: Vec<(ItemId, Saved)>,
    /// Their records can be deleted.
    gone: Vec<ItemId>,
}

impl Rover {
    fn spec(&self) -> &'static RoverSpec {
        rover_spec(&self.model).expect("only known models are made")
    }
    fn news(&self) -> (u8, u8, u32) {
        (self.state.lamps, (self.state.charge * 100.0).ceil() as u8, self.weight())
    }
    fn weight(&self) -> u32 {
        self.cargo.iter().map(|c| c.0).sum()
    }
    fn solid(&self) -> impl Iterator<Item = (FrameId, Block)> + '_ {
        let load = self.cargo.iter().filter_map(|(_, edge, place)| Some((self.state.pose.frame, crate_block(&self.spec().bed(&self.state.pose, *place)?, *edge))));
        self.spec().solid(&self.state.pose).chain(load)
    }
}

impl Rovers {
    /// `known` is every rover in the books.
    pub fn open(records: Vec<(String, Vec<u8>)>, known: &[(ItemId, Holder, String)]) -> Self {
        let mut all = Self::default();
        all.moved_in(records, known);
        all
    }

    /// Takes in those that the books have out in the world. The rest of the records are left over.
    pub fn moved_in(&mut self, records: Vec<(String, Vec<u8>)>, known: &[(ItemId, Holder, String)]) {
        let read = |(key, bytes): (String, Vec<u8>)| {
            let item = ItemId(u128::from_str_radix(&key, 16).ok()?);
            match serde_json::from_slice::<Saved>(&bytes) {
                Ok(s) if rover_spec(&s.model).is_some() && s.pose.pos.is_finite() && s.pose.rot.is_finite() => Some((item, s)),
                Ok(_) => None,
                Err(e) => {
                    log("a saved rover is unreadable", e);
                    None
                }
            }
        };
        for (item, s) in records.into_iter().filter_map(read) {
            self.gone.retain(|i| *i != item);
            match known.iter().find(|k| k.0 == item && k.1.place == Place::Loose) {
                Some((_, at, model)) => self.away.push((item, Saved { owner: at.owner, model: model.clone(), ..s })),
                None => self.gone.push(item),
            }
        }
    }

    /// These went to another server.
    pub fn moved_away(&mut self, items: &[ItemId]) {
        self.all.retain(|_, r| !items.contains(&r.item));
        self.away.retain(|(i, _)| !items.contains(i));
    }

    /// What is solid of each of them.
    pub fn solid(&self) -> impl Iterator<Item = (FrameId, Block)> + '_ {
        self.all.values().flat_map(Rover::solid)
    }

    /// The same as balls, for doors that must not shut on them.
    pub fn balls(&self, frame: FrameId) -> impl Iterator<Item = (DVec3, f64)> + '_ {
        self.all.values().filter(move |r| r.state.pose.frame == frame).flat_map(|r| r.spec().balls(&r.state.pose))
    }

    /// What they weigh in each ship's hold. Crates on them are weighed with the others.
    pub fn loads(&self) -> impl Iterator<Item = (EntityId, f64, DVec3)> + '_ {
        self.all.values().filter_map(|r| match r.state.pose.frame {
            FrameId::Interior(ship) => Some((ship, r.spec().drive.mass, r.state.pose.pos)),
            _ => None,
        })
    }

    pub fn has(&self, id: EntityId) -> bool {
        self.all.contains_key(&id)
    }
    pub fn get(&self, id: EntityId) -> Option<&Rover> {
        self.all.get(&id)
    }
    pub fn owner(&self, id: EntityId) -> Option<AccountId> {
        self.all.get(&id).map(|r| r.owner)
    }
    /// Where each crate on one stands.
    pub fn beds(&self, item: ItemId) -> Option<(EntityId, Vec<Pose>)> {
        self.all.iter().find(|(_, r)| r.item == item).map(|(id, r)| (*id, (0..).map_while(|n| r.spec().bed(&r.state.pose, n)).collect()))
    }
    pub fn states(&self) -> impl Iterator<Item = (EntityId, &RoverState)> {
        self.all.iter().map(|(id, r)| (*id, &r.state))
    }

    /// Its kind and what is told of it, for someone who has just come near.
    pub fn intro(&self, id: EntityId) -> Option<(EntityKind, Pose, GameEvent)> {
        let r = self.all.get(&id)?;
        let (lamps, charge, cargo) = r.news();
        Some((EntityKind::Rover { model: r.model.clone() }, r.state.pose, GameEvent::Rover { id, lamps, charge, cargo }))
    }
}

impl<S: Storage> Game<S> {
    /// The rover this player is at the wheel of.
    pub(super) fn driving(&self, who: AccountId) -> Option<EntityId> {
        let seat = self.people.get(&who)?.seat.as_ref().filter(|s| s.name == DRIVER)?;
        self.rovers.as_ref()?.has(seat.ship).then_some(seat.ship)
    }

    pub(super) fn drive(&mut self, rover: EntityId, input: DriveInput) {
        if let Some(r) = self.rovers.as_mut().and_then(|r| r.all.get_mut(&rover)) {
            r.input = Some(input);
        }
    }

    /// For tests and moderators' tools.
    pub fn rover(&self, who: AccountId) -> Option<(EntityId, &RoverState)> {
        self.rovers.as_ref()?.all.iter().find(|(_, r)| r.owner == who).map(|(id, r)| (*id, &r.state))
    }

    pub fn rover_mut(&mut self, who: AccountId) -> Option<&mut RoverState> {
        self.rovers.as_mut()?.all.values_mut().find(|r| r.owner == who).map(|r| &mut r.state)
    }

    /// Moves every rover, and whoever sits in one with it. After ships and their doors, before people.
    pub(super) fn step_rovers(&mut self) {
        let Some(mut rovers) = self.rovers.take() else { return };
        let changed = self.sort_rovers(&mut rovers);
        for r in rovers.all.values_mut() {
            r.cargo.clear();
        }
        for (_, c) in self.work.crates() {
            let Some((id, _, place)) = c.on else { continue };
            let Some(r) = rovers.all.get_mut(&id) else { continue };
            r.cargo.push((self.jobs.content().goods.get(&c.good).map_or(0, |g| g.crate_mass_kg.round() as u32), c.edge, place));
        }
        let solid: Vec<Vec<_>> = rovers.all.values().map(|r| r.solid().collect()).collect();
        let mut knocks = Vec::new();
        {
            let foam = self.fight.iter().flat_map(|f| f.solid()).collect();
            let around = around(&self.world, &self.doors, &self.ships, self.traffic.as_ref(), &self.work, foam, self.tick);
            for (i, (id, r)) in rovers.all.iter_mut().enumerate() {
                let aboard = self.people.values().filter(|p| p.seat.as_ref().is_some_and(|s| s.ship == *id)).count();
                let others: Vec<_> = solid.iter().enumerate().filter(|(j, _)| *j != i).flat_map(|(_, b)| b.iter().cloned()).collect();
                let spec = r.spec();
                let input = r.input.take();
                let load = f64::from(r.weight());
                step_rover(&mut r.state, input.as_ref(), spec, aboard as f64 * BODY + load, &around, &others);
                if r.state.knock > 0.0 {
                    knocks.push((*id, r.state.knock));
                }
                if self.tick.0.is_multiple_of(SECOND) && r.state.charge < 1.0 {
                    let at_port = || self.stations.iter().any(|s| s.nearest(&self.world, &r.state.pose, self.tick).is_some_and(|n| n.1 < PORT));
                    if matches!(r.state.pose.frame, FrameId::Interior(_)) || at_port() {
                        r.state.charge = (r.state.charge + 1.0 / FILL).min(1.0);
                    }
                }
            }
        }
        for p in self.people.values_mut() {
            let Some(seat) = &p.seat else { continue };
            let Some(r) = rovers.all.get(&seat.ship) else { continue };
            let Some(pose) = r.spec().seat_pose(&seat.name, &r.state.pose) else { continue };
            (p.foot.frame, p.foot.pos, p.foot.basis, p.foot.vel) = (pose.frame, pose.pos, pose.rot, r.state.vel.linear);
        }
        let mut told = Vec::new();
        for (id, r) in &mut rovers.all {
            let now = r.news();
            if now != r.told {
                r.told = now;
                told.push(GameEvent::Rover { id: *id, lamps: now.0, charge: now.1, cargo: now.2 });
            }
        }
        for (id, speed) in knocks {
            self.jolt(id, speed);
        }
        self.work.ride(|id, place| rovers.all.get(&id).and_then(|r| r.spec().bed(&r.state.pose, place)));
        self.rovers = Some(rovers);
        // A rover that has come or gone has its crate with it.
        let loads: Vec<ItemId> = changed.into_iter().flat_map(|r| self.jobs.ledger().items_at(&Place::Ship(r)).collect::<Vec<_>>()).collect();
        if !loads.is_empty() {
            if let Err(e) = self.with_crates(|w, jobs, near, next_id| w.take_in(jobs, near, next_id, &loads)) {
                log("crates on rovers", e);
                self.crates_lost = true;
            }
        }
        for event in told {
            if let GameEvent::Rover { id, .. } = event {
                self.send_seen(id, event);
            }
        }
    }

    /// Those whose ship has gone leave the world with her, and those whose ship is back come back. Gives which did.
    fn sort_rovers(&mut self, rovers: &mut Rovers) -> Vec<ItemId> {
        let mut changed = Vec::new();
        // Players can trade them.
        if self.tick.0.is_multiple_of(SECOND) {
            for r in rovers.all.values_mut() {
                r.owner = self.jobs.ledger().holder(r.item).map_or(r.owner, |h| h.owner);
            }
        }
        let here = |ship: EntityId| self.ships.get(&ship).is_some_and(|s| !s.in_store());
        let gone: Vec<_> = rovers.all.iter().filter(|(_, r)| matches!(r.state.pose.frame, FrameId::Interior(s) | FrameId::Beside(s) if !here(s))).map(|(id, _)| *id).collect();
        for id in gone {
            let r = rovers.all.remove(&id).expect("just listed");
            let saved = self.saved_rover(&r);
            let riders: Vec<_> = self.people.iter().filter(|(_, p)| p.seat.as_ref().is_some_and(|s| s.ship == id)).map(|(w, _)| *w).collect();
            riders.into_iter().for_each(|w| self.empty_seat(w));
            changed.push(r.item);
            rovers.away.push((r.item, saved));
        }
        if rovers.away.is_empty() {
            return changed;
        }
        for (item, s) in std::mem::take(&mut rovers.away) {
            let frame = match (s.aboard, s.pose.frame) {
                (Some(ship), _) => self.ships.iter().find(|(_, o)| o.item == ship && !o.in_store()).map(|(id, _)| if matches!(s.pose.frame, FrameId::Beside(_)) { FrameId::Beside(*id) } else { FrameId::Interior(*id) }),
                (None, FrameId::Interior(_) | FrameId::Beside(_)) => None,
                (None, frame) => self.is_there(frame).then_some(frame),
            };
            let Some(frame) = frame else {
                rovers.away.push((item, s));
                continue;
            };
            let mut state = RoverState::new(Pose { frame, rot: s.pose.rot.normalize(), ..s.pose });
            state.charge = s.charge.clamp(0.0, 1.0);
            let id = self.new_id();
            changed.push(item);
            rovers.all.insert(id, Rover { item, owner: s.owner, model: s.model, state, input: None, cargo: Vec::new(), told: (0, 0, 0) });
        }
        changed
    }

    fn saved_rover(&self, r: &Rover) -> Saved {
        let aboard = match r.state.pose.frame {
            FrameId::Interior(ship) | FrameId::Beside(ship) => self.ships.get(&ship).map(|s| s.item),
            _ => None,
        };
        Saved { owner: r.owner, model: r.model.clone(), pose: r.state.pose, charge: r.state.charge, aboard }
    }

    pub(super) fn rover_records(&self) -> Vec<RecordChange> {
        let Some(rovers) = &self.rovers else { return Vec::new() };
        let put = |item: ItemId, s: &Saved| RecordChange::put(KIND_ROVER, key(item), serde_json::to_vec(s).expect("finite numbers"));
        let all = rovers.all.values().map(|r| put(r.item, &self.saved_rover(r)));
        let gone = rovers.gone.iter().map(|i| RecordChange::delete(KIND_ROVER, key(*i)));
        all.chain(rovers.away.iter().map(|(item, s)| put(*item, s))).chain(gone).collect()
    }

    /// Something asked of a rover: a seat, or to be put back on its wheels.
    pub(super) fn use_rover(&mut self, who: AccountId, id: EntityId, point: &str) -> Result<(), Refusal> {
        let r = self.rovers.as_ref().and_then(|r| r.get(id)).ok_or(Refusal::Gone)?;
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        if me.seat.is_some() || self.work.carried_by(who).is_some() {
            return Err(Refusal::Busy);
        }
        let feet = me.foot.pose();
        if point == RIGHT {
            if feet.frame != r.state.pose.frame || feet.pos.distance(r.state.pose.pos) > 3.5 {
                return Err(Refusal::TooFar);
            }
            let mut state = r.state;
            if !overturned(&state, &self.around()) {
                return Err(Refusal::Invalid);
            }
            set_right(&mut state, &self.around());
            if let Some(r) = self.rovers.as_mut().and_then(|r| r.all.get_mut(&id)) {
                r.state = state;
            }
            return Ok(());
        }
        let pose = r.spec().seat_pose(point, &r.state.pose).ok_or(Refusal::Invalid)?;
        if !r.spec().in_reach(point, &r.state.pose, &feet) {
            return Err(Refusal::TooFar);
        }
        if point == DRIVER && !self.may_fly(who, r.owner) {
            return Err(Refusal::NotAllowed);
        }
        let seat = Seat { ship: id, name: point.into() };
        if self.people.values().any(|p| p.seat.as_ref() == Some(&seat)) {
            return Err(Refusal::Busy);
        }
        let me = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        tl_foot::sit(&mut me.foot, pose);
        me.seat = Some(seat);
        let person = me.id;
        self.send_seen(person, GameEvent::Seated { who: person, ship: id, seat: point.into() });
        Ok(())
    }

    /// Out of a rover, beside it.
    pub(super) fn get_out(&mut self, who: AccountId, seat: &Seat) -> Result<(), Refusal> {
        let r = self.rovers.as_ref().and_then(|r| r.get(seat.ship)).ok_or(Refusal::Gone)?;
        // Nobody jumps off at speed.
        if r.state.vel.linear.length() > 2.5 {
            return Err(Refusal::Busy);
        }
        let mut foot = self.people.get(&who).ok_or(Refusal::Gone)?.foot;
        if !r.spec().get_out(&mut foot, &seat.name, &r.state.pose, &self.around()) {
            return Err(Refusal::NoSpace);
        }
        if let Some(p) = self.people.get_mut(&who) {
            p.foot = foot;
        }
        self.empty_seat(who);
        Ok(())
    }

    /// A rover of their own right in front of someone in a test world. The one they have is brought.
    pub(super) fn bring_rover(&mut self, who: AccountId, ctx: Ctx, model: &str) -> Result<(), Refusal> {
        rover_spec(model).ok_or(Refusal::Invalid)?;
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        let (up, turn) = (me.foot.up(), me.foot.body_rot());
        let pose = Pose { frame: me.foot.frame, pos: me.foot.pos + turn * DVec3::NEG_Z * AHEAD + up * 0.4, rot: turn * DQuat::from_rotation_y(std::f64::consts::FRAC_PI_2) };
        let rovers = self.rovers.as_ref().ok_or(Refusal::Invalid)?;
        let mine: Vec<_> = rovers.all.iter().filter(|(_, r)| r.owner == who).map(|(id, r)| (*id, r.model == model)).collect();
        if let Some((id, _)) = mine.iter().find(|m| m.1) {
            if self.people.values().any(|p| p.seat.as_ref().is_some_and(|s| s.ship == *id)) {
                return Err(Refusal::Busy);
            }
            let r = self.rovers.as_mut().and_then(|r| r.all.get_mut(id)).ok_or(Refusal::Gone)?;
            r.state = RoverState::new(pose);
            return Ok(());
        }
        let item = tl_jobs::rover_id(ctx.tx);
        self.set_down_rover(ctx, item, who, model, pose, |jobs, ctx| jobs.give_rover(ctx, who, model))
    }

    /// New crates on half the places of their rover in a test world, unless there is one on it.
    pub(super) fn load_rover(&mut self, who: AccountId, model: &str, good: &str) -> Result<(), Refusal> {
        let edge = self.jobs.content().goods.get(good).ok_or(Refusal::Invalid)?.crate_edge_m;
        let r = self.rovers.iter().flat_map(|r| r.all.values()).find(|r| r.owner == who && r.model == model).ok_or(Refusal::Gone)?;
        let (item, beds) = (r.item, &r.spec().shape.beds);
        let fits = beds.iter().filter(|b| edge <= b.size).count();
        if fits == 0 || self.jobs.has_aboard(item) {
            return if fits == 0 { Err(Refusal::NoSpace) } else { Ok(()) };
        }
        self.jobs.stock(Ctx::new(TxId(rand::random()), self.now), who, good, fits.div_ceil(2) as u8, item, beds.len()).map(drop).map_err(|e| refusal("a loaded rover", e))
    }

    /// Puts one into the world with its record, if the books agree.
    fn set_down_rover(&mut self, mut ctx: Ctx, item: ItemId, owner: AccountId, model: &str, pose: Pose, books: impl FnOnce(&mut Jobs<S>, Ctx) -> Result<Outcome, JobError>) -> Result<(), Refusal> {
        let rover = Rover { item, owner, model: model.into(), state: RoverState::new(pose), input: None, cargo: Vec::new(), told: (0, 0, 0) };
        ctx.records.push(RecordChange::put(KIND_ROVER, key(item), serde_json::to_vec(&self.saved_rover(&rover)).expect("finite numbers")));
        if books(&mut self.jobs, ctx).map_err(|e| refusal("a rover", e))? == Outcome::Applied {
            let id = self.new_id();
            let rovers = self.rovers.as_mut().ok_or(Refusal::Invalid)?;
            rovers.gone.retain(|i| *i != item);
            rovers.all.insert(id, rover);
        }
        Ok(())
    }

    /// The places this player may put a crate on: of their own rovers, and of those they may drive.
    pub(super) fn beds_for(&self, who: AccountId) -> Vec<Bed> {
        let all = self.rovers.iter().flat_map(|r| r.all.iter()).filter(|(_, r)| self.may_fly(who, r.owner));
        all.flat_map(|(id, r)| {
            let beds = &r.spec().shape.beds;
            let pose = |n| r.spec().bed(&r.state.pose, n).expect("counted");
            (0u8..).zip(beds).map(move |(n, b)| Bed { rover: *id, item: r.item, place: n, of: beds.len(), pose: pose(n), size: b.size })
        }).collect()
    }

    // The seller

    pub(super) fn rovers_for_sale(&self) -> Vec<ShipRow> {
        let all = self.rovers.iter().flat_map(|_| on_sale());
        all.map(|r| ShipRow { model: r.model, price: r.price }).collect()
    }

    pub(super) fn rovers_of(&self, who: AccountId) -> Vec<OwnRover> {
        if self.rovers.is_none() {
            return Vec::new();
        }
        let mine = self.jobs.rovers().into_iter().filter(|r| r.1.owner == who);
        mine.map(|(rover, at, model)| {
            let price = on_sale().iter().find(|r| r.model == model).map_or(0, |r| r.price);
            let in_store = at.place != Place::Loose;
            let fetch = if in_store || self.is_at_the_yard(rover) { 0 } else { price * FETCH / 100 };
            OwnRover { rover, model, in_store, back: price * BACK / 100, fetch, loaded: self.rovers.as_ref().is_some_and(|r| r.all.values().any(|r| r.item == rover)) && self.jobs.has_aboard(rover) }
        }).collect()
    }

    /// Whether this one stands at the seller's port, or in a ship that does.
    fn is_at_the_yard(&self, item: ItemId) -> bool {
        let Some(r) = self.rovers.as_ref().and_then(|r| r.all.values().find(|r| r.item == item)) else { return false };
        let pose = match r.state.pose.frame {
            FrameId::Interior(ship) | FrameId::Beside(ship) => match self.ships.get(&ship) {
                Some(s) if s.state.is_down() => r.state.pose.out_of(&s.state.pose),
                _ => return false,
            },
            _ => r.state.pose,
        };
        self.stations[yard::HERE].nearest(&self.world, &pose, self.tick).is_some_and(|n| n.1 < PORT)
    }

    pub(super) fn rover_deal(&mut self, who: AccountId, ctx: Ctx, ask: &DealAsk) -> Result<(), Refusal> {
        if self.rovers.is_none() {
            return Err(Refusal::Invalid);
        }
        let mine = |g: &Self, item: ItemId| g.rovers_of(who).into_iter().find(|r| r.rover == item).ok_or(Refusal::Gone);
        match ask {
            DealAsk::BuyRover { model, at_most } => {
                let row = on_sale().into_iter().find(|r| r.model == *model).ok_or(Refusal::Invalid)?;
                if row.price > *at_most {
                    return Err(Refusal::PriceMoved);
                }
                self.jobs.buy_rover(ctx, who, model, row.price).map(drop).map_err(|e| refusal("buying a rover", e))
            }
            DealAsk::SellRover { rover, at_least } => {
                let back = mine(self, *rover)?.back;
                if back < *at_least {
                    return Err(Refusal::PriceMoved);
                }
                self.jobs.sell_rover(ctx, who, *rover, back).map(drop).map_err(|e| refusal("selling a rover", e))
            }
            DealAsk::BringRover { rover } => {
                let r = mine(self, *rover)?;
                if !r.in_store {
                    return Err(Refusal::Invalid);
                }
                let pose = self.beside_ship(who, &r.model)?;
                self.set_down_rover(ctx, *rover, who, &r.model, pose, |jobs, ctx| jobs.move_rover(ctx, who, *rover, true, 0, None))
            }
            DealAsk::StoreRover { rover, at_most } => {
                let r = mine(self, *rover)?;
                if r.fetch > *at_most {
                    return Err(Refusal::PriceMoved);
                }
                let id = self.rovers.iter().flat_map(|r| r.all.iter()).find(|(_, r)| r.item == *rover).map(|(id, _)| *id);
                if self.people.values().any(|p| p.seat.as_ref().is_some_and(|s| Some(s.ship) == id)) {
                    return Err(Refusal::Busy);
                }
                // One that left the world with a ship can't be emptied by hand, and she may never be back.
                let ashore = id.is_none().then(|| crate::deals::freight_site(Some(self.stations[yard::HERE].key)));
                let mut ctx = ctx;
                ctx.records.push(RecordChange::delete(KIND_ROVER, key(*rover)));
                self.jobs.move_rover(ctx, who, *rover, false, r.fetch, ashore).map_err(|e| refusal("putting a rover away", e))?;
                if let Some(rovers) = &mut self.rovers {
                    rovers.moved_away(&[*rover]);
                }
                Ok(())
            }
            _ => Err(Refusal::Invalid),
        }
    }

    /// A free place on the floor beside this player's ship in the hangar here.
    fn beside_ship(&self, who: AccountId, model: &str) -> Result<Pose, Refusal> {
        let spec = rover_spec(model).ok_or(Refusal::Invalid)?;
        let out = self.ship_out(who).ok_or(Refusal::NotAllowed)?;
        let ship = self.ships.values().find(|s| s.item == out && s.at == Some(yard::HERE) && s.was.down && !s.in_store()).ok_or(Refusal::NotAllowed)?;
        let station = &self.stations[yard::HERE];
        let pad = station.pads[usize::from(station.pad_under(&self.world, &ship.state.pose, self.tick).ok_or(Refusal::NotAllowed)?)];
        let size = self.specs[&ship.model].size;
        let (wide, long) = (size.z / 2.0 + 1.6, size.x / 2.0 + 2.4);
        let sides = (0..24).flat_map(|n| [1.0, -1.0].into_iter().flat_map(move |s| [(s * (wide + f64::from(n / 8)), f64::from(n % 8) * 1.5), (s * (wide + f64::from(n / 8)), f64::from(n % 8) * -1.5), (s * f64::from(n % 4) * 1.5, long + f64::from(n / 4)), (s * f64::from(n % 4) * 1.5, -long - f64::from(n / 4))]));
        let foam = self.fight.iter().flat_map(|f| f.solid()).collect();
        let around = around(&self.world, &self.doors, &self.ships, self.traffic.as_ref(), &self.work, foam, self.tick);
        let others: Vec<_> = self.rovers.iter().flat_map(|r| r.solid()).collect();
        let mut spots = sides.filter_map(|(x, z)| {
            let at = Pose { pos: pad.pos + pad.rot * DVec3::new(x, 0.1, z), ..pad };
            self.work.same_hall(&pad, &at).then(|| spec.stand_at(&at, &around, &others)).flatten()
        });
        let free = |p: &Pose| self.people.values().all(|q| q.foot.frame != p.frame || q.foot.pos.distance(p.pos) > ROOM);
        spots.find(free).ok_or(Refusal::NoSpace)
    }
}
