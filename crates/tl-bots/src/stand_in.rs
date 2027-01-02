//! A grey-box server, just real enough to do jobs on. Jobs, money and crates are the game's own
//! (`tl-jobs`, `tl-ledger`). The rest is not: flight is a thruster box with no air, and nothing
//! here should be tuned or reused.
//!
//! The Ring hangar and Vantry share one flat layout at two places. Along z: people start at 20,
//! a wall with a sliding door stands at 10, ships are parked at -15, one every 12 m along x.

use crate::link::{Incoming, Info};
use glam::{DQuat, DVec3};
use std::collections::BTreeMap;
use tl_core::{
    msg::*,
    person::{PersonVisible, Stance},
    ship::{FlightMode, ShipVisible},
    AccountId, EntityId, FrameId, ItemId, Pose, Tick, TxId, Velocity, TICK_DT, TICK_HZ,
};
use tl_jobs::{Content, Ctx, Fact, ItemKind, JobError, Jobs, Notice};
use tl_ledger::{derive_id, Batch, Entry, Holder, Ledger, MemoryStorage, Place, RecordChange, MINT};

pub const RING: DVec3 = DVec3::new(0.0, 20_000.0, 0.0);
pub const VANTRY: DVec3 = DVec3::new(0.0, 0.0, -60_000.0);
pub const WALL_Z: f64 = 10.0;
pub const DOOR_HALF: f64 = 1.0;
pub const PAD_Z: f64 = -15.0;
pub const SHIP_HALF: DVec3 = DVec3::new(3.0, 0.0, 8.0);
/// The ramp, in the back wall of a ship.
pub const RAMP_HALF: f64 = 1.0;
pub const SEAT: DVec3 = DVec3::new(0.0, 0.0, -6.0);
pub const REACH: f64 = 2.0;
/// The stand-in's own point names. The Tern's come from its model.
pub const DOOR: &str = "door_hall";
pub const SEAT_POINT: &str = "seat_pilot";
const GRID: FrameId = FrameId::Body(0);
const DOOR_TICKS: u64 = 150;
const HOLD_CAPACITY: usize = 24;
const STATIONS: [(DVec3, &str, &str); 2] = [(RING, "corrin", "corrin.hangar"), (VANTRY, "vantry", "vantry.pad")];
// Kinds of the stand-in's own records.
const PERSON: &str = "stand_in.person";
const SHIP: &str = "stand_in.ship";
const CRATE: &str = "stand_in.crate";

pub fn hall(place: DVec3) -> DVec3 {
    place + DVec3::new(0.0, 0.0, 20.0)
}
pub fn pad(place: DVec3, slot: usize) -> DVec3 {
    place + DVec3::new(12.0 * slot as f64, 0.0, PAD_Z)
}

/// The places the stand-in has built. The open jobs use no others.
const SITES: [&str; 4] = ["corrin.hangar", "corrin.freight", "vantry.pad", "vantry.clinic"];

/// Where one of `SITES` is.
pub fn site_at(site: &str) -> DVec3 {
    match site {
        "corrin.hangar" => RING + DVec3::new(6.0, 0.0, 5.0),
        "corrin.freight" => RING + DVec3::new(-6.0, 0.0, 5.0),
        "vantry.pad" => VANTRY + DVec3::new(-6.0, 0.0, 5.0),
        "vantry.clinic" => hall(VANTRY),
        _ => panic!("the stand-in has no place for {site}"),
    }
}

/// Faults put in on purpose, to prove the checks notice them.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Bug {
    #[default]
    None,
    PaysTwice,
    /// Moves the money but does not tell the player.
    SilentPay,
    /// Puts every crate into the world twice after a restart.
    CopiesCrates,
    /// Does not put crates back after a restart.
    ForgetsCrates,
    DoorStuck,
}

/// The server cannot go on.
#[derive(Debug)]
pub struct Crashed;

type Act = Result<Result<(), Refusal>, Crashed>;

pub fn account(slot: usize) -> AccountId {
    AccountId(1000 + slot as u128)
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Spot {
    At(DVec3),
    InShip(ItemId, DVec3),
    Held(AccountId),
}

fn put(kind: &str, key: String, p: DVec3) -> RecordChange {
    RecordChange::put(kind, key, format!("{} {} {}", p.x, p.y, p.z).into_bytes())
}
fn read(bytes: &[u8]) -> DVec3 {
    let n: Vec<f64> = std::str::from_utf8(bytes).unwrap().split(' ').map(|n| n.parse().unwrap()).collect();
    DVec3::from_slice(&n)
}

struct Person {
    entity: EntityId,
    spot: Spot,
    seated: bool,
    in_hangar: bool,
    input: InputFrame,
    heard: u64,
    vel: DVec3,
    yaw: f64,
}

struct Ship {
    entity: EntityId,
    item: ItemId,
    pos: DVec3,
    vel: DVec3,
    landed: bool,
    /// Stays as last set when the pilot's line drops.
    gear: bool,
    cleared: bool,
    /// Said to be on a long burn, or in the air, since it last took off.
    burning: bool,
    in_air: bool,
}

pub struct Server {
    now: u64,
    pub jobs: Jobs<MemoryStorage>,
    people: Vec<Person>,
    ships: Vec<Ship>,
    crates: BTreeMap<ItemId, (EntityId, Spot)>,
    /// Where crates were put down: in the world, or inside the ship they are in.
    put_down: BTreeMap<ItemId, DVec3>,
    /// Door at the Ring, door at Vantry: open until this tick.
    doors: [u64; 2],
    next_entity: u64,
    out: Vec<(usize, Incoming)>,
    bug: Bug,
    restarted: bool,
}

fn crashed(_: impl std::fmt::Debug) -> Crashed {
    Crashed
}

impl Server {
    /// `now` keeps rising over restarts; entity ids do not carry over, as `tl-core` says.
    pub fn start(disk: &MemoryStorage, content: &Content, players: usize, bug: Bug, now: u64) -> Result<Self, Crashed> {
        let ledger = Ledger::open(disk.clone()).map_err(crashed)?;
        let mut jobs = Jobs::open(ledger, content.clone()).map_err(crashed)?;
        let items: Vec<ItemId> = (0..players).map(|i| jobs.new_player(account(i)).map_err(crashed)).collect::<Result<_, _>>()?;
        let mut saved = |kind| -> Result<BTreeMap<String, DVec3>, Crashed> {
            Ok(jobs.ledger_mut().records(kind).map_err(crashed)?.into_iter().map(|(k, v)| (k, read(&v))).collect())
        };
        let (people, ships, crates) = (saved(PERSON)?, saved(SHIP)?, saved(CRATE)?);
        let mut s = Self {
            now,
            jobs,
            people: vec![],
            ships: vec![],
            crates: BTreeMap::new(),
            put_down: crates.into_iter().map(|(k, v)| (ItemId(k.parse().unwrap()), v)).collect(),
            doors: [0; 2],
            next_entity: (now + 1) * 1000,
            out: vec![],
            bug,
            restarted: now > 1,
        };
        for (slot, item) in items.into_iter().enumerate() {
            let pos = ships.get(&item.0.to_string()).copied().unwrap_or(pad(RING, slot));
            let landed = STATIONS.iter().any(|p| pad(p.0, slot).distance(pos) < 0.01);
            let entity = s.entity();
            s.ships.push(Ship { entity, item, pos, vel: DVec3::ZERO, landed, gear: landed, cleared: false, burning: false, in_air: false });
        }
        for slot in 0..players {
            let at = people.get(&slot.to_string()).copied().unwrap_or(hall(RING) + DVec3::X * (slot % 3) as f64);
            let input = InputFrame { tick: Tick(0), control: Control::None };
            let (entity, spot) = (s.entity(), s.spot(at));
            s.people.push(Person { entity, spot, seated: false, in_hangar: false, input, heard: 0, vel: DVec3::ZERO, yaw: 0.0 });
        }
        s.sync();
        Ok(s)
    }

    fn entity(&mut self) -> EntityId {
        self.next_entity += 1;
        EntityId(self.next_entity)
    }
    fn msg(&mut self, to: usize, m: ToClient) {
        self.out.push((to, Incoming::Msg(m)));
    }
    fn event(&mut self, e: GameEvent) {
        for to in 0..self.people.len() {
            self.msg(to, ToClient::Event(e.clone()));
        }
    }
    pub fn take_output(&mut self) -> Vec<(usize, Incoming)> {
        std::mem::take(&mut self.out)
    }

    /// Standing in the world, or inside whichever ship is there.
    fn spot(&self, p: DVec3) -> Spot {
        match self.ships.iter().find(|s| inside(p - s.pos)) {
            Some(s) => Spot::InShip(s.item, p - s.pos),
            None => Spot::At(p),
        }
    }
    fn ship(&self, item: ItemId) -> &Ship {
        self.ships.iter().find(|s| s.item == item).expect("every ship belongs to a player here")
    }
    fn pose(&self, spot: Spot) -> Pose {
        let (frame, pos) = match spot {
            Spot::At(p) => (GRID, p),
            Spot::InShip(ship, p) => (FrameId::Interior(self.ship(ship).entity), p),
            Spot::Held(who) => return self.pose(self.people[slot_of(who)].spot),
        };
        Pose { frame, pos, rot: DQuat::IDENTITY }
    }
    fn world(&self, spot: Spot) -> DVec3 {
        match spot {
            Spot::At(p) => p,
            Spot::InShip(ship, p) => self.ship(ship).pos + p,
            Spot::Held(who) => self.world(self.people[slot_of(who)].spot),
        }
    }
    fn places(&self) -> Vec<RecordChange> {
        let ships = self.ships.iter().map(|s| put(SHIP, s.item.0.to_string(), s.pos));
        ships.chain(self.people.iter().enumerate().map(|(i, p)| put(PERSON, i.to_string(), self.world(p.spot)))).collect()
    }

    /// Makes the crates in the world agree with the ledger.
    fn sync(&mut self) {
        if self.bug == Bug::ForgetsCrates && self.restarted {
            return;
        }
        let mut want = BTreeMap::new();
        for (item, holder) in self.jobs.ledger().items() {
            if !matches!(self.jobs.item(item), Some(i) if matches!(i.kind, ItemKind::Crate { .. })) {
                continue;
            }
            let put_down = self.put_down.get(&item).copied();
            want.insert(item, match &holder.place {
                Place::Hands(who) => Spot::Held(*who),
                Place::Ship(ship) => Spot::InShip(*ship, put_down.expect("saved with the move")),
                Place::Site(site) => Spot::At(put_down.unwrap_or(site_at(site))),
                Place::Loose => Spot::At(put_down.expect("saved with the move")),
                _ => continue,
            });
        }
        let gone: Vec<_> = self.crates.iter().filter(|(i, _)| !want.contains_key(i)).map(|(i, c)| (*i, c.0)).collect();
        for (item, id) in gone {
            self.crates.remove(&item);
            (0..self.people.len()).for_each(|to| self.msg(to, ToClient::Despawn { id }));
        }
        for (item, spot) in want {
            if let Some(c) = self.crates.get_mut(&item) {
                c.1 = spot;
                continue;
            }
            let id = self.entity();
            self.crates.insert(item, (id, spot));
            let m = self.spawn_crate(item);
            (0..self.people.len()).for_each(|to| self.msg(to, m.clone()));
        }
    }
    fn spawn_crate(&self, item: ItemId) -> ToClient {
        let (id, spot) = self.crates[&item];
        let good = match self.jobs.item(item).map(|i| &i.kind) {
            Some(ItemKind::Crate { good, .. }) => good.clone(),
            _ => unreachable!("only crates are kept here"),
        };
        ToClient::Spawn { id, item: Some(item), kind: EntityKind::Crate { good }, pose: self.pose(spot) }
    }

    /// Calls the job rules. A storage failure is tried once more with the same id, as they ask.
    fn property<T>(&mut self, f: impl Fn(&mut Jobs<MemoryStorage>) -> Result<T, JobError>) -> Result<Result<T, Refusal>, Crashed> {
        let first = match f(&mut self.jobs) {
            Err(JobError::Ledger(_)) => f(&mut self.jobs),
            r => r,
        };
        let result = match first {
            Ok(v) => Ok(v),
            Err(JobError::Refused(why)) => Err(why),
            Err(e) => return Err(crashed(e)),
        };
        self.sync();
        let mut screens = vec![false; self.people.len()];
        for n in self.jobs.take_notices() {
            match n {
                Notice::JobChanged { to, job, stage } => {
                    self.msg(slot_of(to), ToClient::Event(GameEvent::JobChanged { job, stage, done: false }));
                    screens[slot_of(to)] = true;
                }
                Notice::JobClosed { to, job, stage, how } => {
                    let done = how == tl_jobs::Closed::Paid;
                    self.msg(slot_of(to), ToClient::Event(GameEvent::JobChanged { job, stage, done }));
                    screens[slot_of(to)] = true;
                }
                Notice::Paid { to, .. } if self.bug == Bug::SilentPay => screens[slot_of(to)] = false,
                Notice::Paid { to, amount, balance } => {
                    self.msg(slot_of(to), ToClient::Event(GameEvent::Paid { amount, balance }));
                    if self.bug == Bug::PaysTwice && amount > 0 {
                        let again = Entry::credits(Holder::wallet(MINT), Holder::wallet(to), amount);
                        self.jobs.ledger_mut().apply(TxId(derive_id("again", &[self.now.into()])), &again).map_err(crashed)?;
                    }
                }
                Notice::JobCount { to, job, stage, done } => self.msg(slot_of(to), ToClient::Event(GameEvent::JobCount { job, stage, done })),
                Notice::Say { to, line } => self.msg(slot_of(to), ToClient::Event(GameEvent::Guide { line })),
                Notice::CrateDamaged { item, condition } => {
                    let id = self.crates[&item].0;
                    self.event(GameEvent::CrateDamaged { id, condition: f32::from(condition) / 1000.0 });
                }
                Notice::Reloaded => screens.fill(true),
                Notice::CrateAppeared { .. } | Notice::CrateGone { .. } | Notice::CrateMoved { .. } | Notice::Setup { .. } => {}
            }
        }
        for (slot, wanted) in screens.into_iter().enumerate() {
            if wanted {
                self.screen(slot);
            }
        }
        Ok(result)
    }
    fn screen(&mut self, slot: usize) {
        let e = self.jobs.screen(account(slot), self.now);
        self.msg(slot, ToClient::Event(e));
    }
    fn report(&mut self, fact: Fact<'_>) -> Result<(), Crashed> {
        self.property(|j| j.report(fact))?.map_err(crashed)
    }
    fn unix(&self) -> u64 {
        1_800_000_000 + self.now / u64::from(TICK_HZ)
    }

    /// Sends everything a returning player has to know.
    pub fn join(&mut self, slot: usize) {
        let (you, tick) = (self.people[slot].entity, Tick(self.now));
        self.people[slot].input = InputFrame { tick: Tick(0), control: Control::None };
        self.msg(slot, ToClient::Welcome { you, tick, previews: Vec::new() });
        for i in 0..self.people.len() {
            let (id, pose) = (self.people[i].entity, self.pose(self.people[i].spot));
            self.msg(slot, ToClient::Spawn { id, item: None, kind: EntityKind::Person { name: format!("Bot {i}"), player: true, look: None, outfit: None }, pose });
            let s = &self.ships[i];
            let pose = Pose { frame: GRID, pos: s.pos, rot: DQuat::IDENTITY };
            let m = ToClient::Spawn { id: s.entity, item: Some(s.item), kind: EntityKind::Ship { model: "tern".into(), paint: Default::default() }, pose };
            self.msg(slot, m);
        }
        self.out.push((slot, Incoming::Info(Info::YourShip(self.ships[slot].entity))));
        for item in self.crates.keys().copied().collect::<Vec<_>>() {
            let mut m = self.spawn_crate(item);
            self.msg(slot, m.clone());
            if self.bug == Bug::CopiesCrates {
                if let ToClient::Spawn { id, .. } = &mut m {
                    id.0 += 500;
                }
                self.msg(slot, m);
            }
        }
        for d in 0..2 {
            let (target, open) = (EntityId(d + 1), (self.doors[d as usize] > self.now) as u8 as f32);
            self.msg(slot, ToClient::Event(GameEvent::PointChanged { target, point: DOOR.into(), open }));
        }
        self.screen(slot);
    }

    pub fn step(&mut self, now: u64, inbox: Vec<(Vec<InputFrame>, Vec<Request>)>) -> Result<(), Crashed> {
        self.now = now;
        for (slot, (inputs, requests)) in inbox.into_iter().enumerate() {
            for i in inputs {
                if i.tick > self.people[slot].input.tick {
                    self.people[slot].input = i;
                    self.people[slot].heard = now;
                }
            }
            for r in requests {
                let tx = TxId(derive_id("request", &[account(slot).0, r.seq.into()]));
                let result = self.act(slot, r.action, tx)?;
                self.msg(slot, ToClient::Reply { seq: r.seq, result });
            }
        }
        for slot in 0..self.people.len() {
            if now > self.people[slot].heard + 15 {
                self.people[slot].input.control = Control::None;
            }
            self.walk(slot);
            let at = self.world(self.people[slot].spot) - RING;
            let in_hangar = at.length() < 1000.0 && at.z < WALL_Z;
            if in_hangar && !self.people[slot].in_hangar {
                self.report(Fact::Entered { who: account(slot), site: "corrin.hangar" })?;
            }
            self.people[slot].in_hangar = in_hangar;
            self.fly(slot)?;
        }
        for d in 0..2 {
            if self.doors[d] == now {
                let gap = STATIONS[d].0 + DVec3::Z * WALL_Z;
                if self.people.iter().any(|p| self.world(p.spot).distance(gap) < 1.5) {
                    self.doors[d] += 15;
                } else {
                    self.door_event(d, 0.0);
                }
            }
        }
        if now.is_multiple_of(150) {
            let unix = self.unix();
            self.property(|j| j.update(unix))?.map_err(crashed)?;
            let batch = Batch { tx: TxId(derive_id("places", &[now.into()])), entries: vec![], records: self.places() };
            if self.jobs.ledger_mut().commit(batch.clone()).is_err() {
                // Goes through the job rules, so that they notice the reload too.
                self.property(|j| j.ledger_mut().reload().map_err(JobError::from))?.map_err(crashed)?;
                self.jobs.ledger_mut().commit(batch).map_err(crashed)?;
            }
        }
        if now.is_multiple_of(2) {
            self.snapshots();
        }
        Ok(())
    }

    fn door_event(&mut self, door: usize, open: f32) {
        // The stand-in has no door entities: target 1 is the Ring's, 2 is Vantry's.
        self.event(GameEvent::PointChanged { target: EntityId(door as u64 + 1), point: DOOR.into(), open });
    }

    fn walk(&mut self, slot: usize) {
        let before = self.world(self.people[slot].spot);
        let p = &self.people[slot];
        let Control::Foot(f) = &p.input.control else {
            self.people[slot].vel = DVec3::ZERO;
            return;
        };
        if p.seated {
            return;
        }
        let speed = if f.run { 4.0 } else { 1.5 };
        let flat = DVec3::new(f.move_dir.x, 0.0, f.move_dir.z).clamp_length_max(1.0);
        let step = DQuat::from_rotation_y(f.yaw) * flat * speed * TICK_DT;
        let yaw = f.yaw;
        let mut to = before + step;
        // Walls: the hall door, then the sides of parked ships.
        for (d, (place, ..)) in STATIONS.into_iter().enumerate() {
            let (a, b) = (before - place, to - place);
            let through = (a.z > WALL_Z) != (b.z > WALL_Z) && a.length() < 1000.0;
            if through && (b.x.abs() > DOOR_HALF || self.doors[d] <= self.now) {
                to.z = before.z;
            }
        }
        for s in &self.ships {
            let (a, b) = (before - s.pos, to - s.pos);
            if a.length() > 100.0 || inside(a) == inside(b) {
                continue;
            }
            let ramp = a.x.abs() < RAMP_HALF && b.x.abs() < RAMP_HALF && a.z > 0.0;
            if !(ramp && s.landed) {
                to = before;
            }
        }
        let spot = self.spot(to);
        let p = &mut self.people[slot];
        p.vel = (to - before) / TICK_DT;
        p.yaw = yaw;
        p.spot = spot;
    }

    fn fly(&mut self, slot: usize) -> Result<(), Crashed> {
        let pilot = match &self.people[slot].input.control {
            Control::Pilot(p) if self.people[slot].seated => Some(*p),
            _ => None,
        };
        let s = &mut self.ships[slot];
        let ship = s.item;
        s.gear = pilot.map_or(s.gear, |p| p.gear_down);
        // With nobody flying, the ship brings itself to a stop.
        let push = pilot.map_or((-s.vel).clamp_length_max(1.0), |p| p.translate.clamp(DVec3::NEG_ONE, DVec3::ONE));
        let took_off = s.landed && s.cleared && push.y >= 0.1;
        if s.landed && !took_off {
            return Ok(());
        }
        s.landed = false;
        s.vel += push * 30.0 * TICK_DT;
        s.pos += s.vel * TICK_DT;
        let (pos, vel) = (s.pos, s.vel);
        if took_off {
            let station = nearest(pos).1;
            self.move_ship(ship, None)?;
            self.report(Fact::Left { ship, station })?;
        }
        if vel.length() > 300.0 && !self.ships[slot].burning {
            self.ships[slot].burning = true;
            self.report(Fact::Burning { ship })?;
        }
        if pos.distance(VANTRY) < 5000.0 && !self.ships[slot].in_air {
            self.ships[slot].in_air = true;
            self.report(Fact::InAir { ship, body: "oru" })?;
        }
        let (place, station, site) = nearest(pos);
        let ground = pad(place, slot);
        if ground.distance(pos) > 5.0 || pos.y > ground.y {
            return Ok(());
        }
        let s = &mut self.ships[slot];
        // Landing on the belly shakes the hold as much as a hard landing.
        let hit = if s.gear { vel.length() } else { vel.length() + 5.0 };
        *s = Ship { pos: ground, vel: DVec3::ZERO, landed: true, cleared: false, burning: false, in_air: false, ..*s };
        self.move_ship(ship, Some(site))?;
        self.report(Fact::Landed { ship, station })?;
        if hit > 3.0 {
            let aboard: Vec<ItemId> = self.jobs.ledger().items_at(&Place::Ship(ship)).collect();
            for item in aboard {
                self.property(|j| j.knock(item, hit))?.map_err(crashed)?;
            }
        }
        let station = (place != RING) as u16;
        self.msg(slot, ToClient::Event(GameEvent::Tower { station, line: TowerLine::Landed }));
        Ok(())
    }
    fn move_ship(&mut self, ship: ItemId, site: Option<&str>) -> Result<(), Crashed> {
        let ctx = Ctx { tx: TxId(derive_id("ship", &[ship.0, self.now.into()])), now: self.unix(), records: self.places() };
        self.property(|j| j.move_ship(ctx.clone(), ship, site))?.map(|_| ()).map_err(crashed)
    }

    fn act(&mut self, slot: usize, action: Action, tx: TxId) -> Act {
        let me = account(slot);
        let here = self.world(self.people[slot].spot);
        let who = self.people[slot].entity;
        let (ship, ship_item) = (self.ships[slot].entity, self.ships[slot].item);
        let held = self.crates.iter().find(|c| c.1 .1 == Spot::Held(me)).map(|c| *c.0);
        let ctx = Ctx::new(tx, self.unix());
        Ok(match action {
            Action::Interact { target, point } if point == DOOR => {
                let d = (target.0.clamp(1, 2) - 1) as usize;
                if here.distance(STATIONS[d].0 + DVec3::Z * WALL_Z) > REACH + 1.0 {
                    return Ok(Err(Refusal::TooFar));
                }
                if self.bug != Bug::DoorStuck {
                    self.doors[d] = self.now + DOOR_TICKS;
                    self.door_event(d, 1.0);
                }
                Ok(())
            }
            Action::Interact { target, point } if point == SEAT_POINT => {
                if target != ship || here.distance(self.ships[slot].pos + SEAT) > REACH {
                    return Ok(Err(Refusal::TooFar));
                }
                if held.is_some() {
                    return Ok(Err(Refusal::Busy));
                }
                self.people[slot].seated = true;
                self.people[slot].spot = Spot::InShip(ship_item, SEAT);
                self.event(GameEvent::Seated { who, ship, seat: SEAT_POINT.into() });
                self.report(Fact::Sat { who: me, ship: ship_item })?;
                Ok(())
            }
            Action::LeaveSeat if self.people[slot].seated => {
                self.people[slot].seated = false;
                self.event(GameEvent::LeftSeat { who, ship, seat: SEAT_POINT.into() });
                Ok(())
            }
            Action::HailTower { station } if self.ships[slot].landed => {
                self.ships[slot].cleared = true;
                let line = TowerLine::Cleared { pad: slot as u16 };
                self.msg(slot, ToClient::Event(GameEvent::Tower { station, line }));
                self.report(Fact::Cleared { ship: ship_item, station: nearest(here).1 })?;
                Ok(())
            }
            Action::ListJobs => {
                self.screen(slot);
                Ok(())
            }
            Action::AcceptJob { offer } => self.property(|j| j.accept(ctx.clone(), me, offer, 1, &[]))?.map(|_| ()),
            Action::AbandonJob { job } => self.property(|j| j.abandon(ctx.clone(), me, job))?.map(|_| ()),
            Action::PickUp { item: entity } => {
                let Some((item, spot)) = self.crates.iter().find(|c| c.1 .0 == entity).map(|c| (*c.0, c.1 .1)) else {
                    return Ok(Err(Refusal::Gone));
                };
                if here.distance(self.world(spot)) > REACH {
                    return Ok(Err(Refusal::TooFar));
                }
                self.property(|j| j.pick_up(ctx.clone(), me, item))?.map(|_| ())
            }
            Action::Place { pose, strap } => {
                let Some(item) = held else { return Ok(Err(Refusal::Gone)) };
                let aboard = match pose.frame {
                    FrameId::Interior(e) if e == ship && strap => true,
                    GRID => false,
                    _ => return Ok(Err(Refusal::Invalid)),
                };
                let at = if aboard { self.ships[slot].pos + pose.pos } else { pose.pos };
                if here.distance(at) > REACH {
                    return Ok(Err(Refusal::TooFar));
                }
                let ctx = Ctx { records: vec![put(CRATE, item.0.to_string(), pose.pos)], ..ctx };
                let site = SITES.into_iter().find(|s| site_at(s).distance(at) < REACH).map(str::to_owned);
                let old = self.put_down.insert(item, pose.pos);
                let r = self.property(|j| match aboard {
                    true => j.load(ctx.clone(), me, item, ship_item, HOLD_CAPACITY),
                    false => j.set_down(ctx.clone(), me, item, site.as_deref()),
                })?;
                if r.is_err() {
                    old.map(|p| self.put_down.insert(item, p));
                }
                r.map(|_| ())
            }
            _ => Err(Refusal::NotAllowed),
        })
    }

    fn snapshots(&mut self) {
        let mut entities = Vec::new();
        let still = |id, pose| EntityState { id, pose, vel: Velocity::default(), ship: None, person: None };
        for (slot, p) in self.people.iter().enumerate() {
            let held = self.crates.values().find(|c| c.1 == Spot::Held(account(slot)));
            let person = PersonVisible {
                stance: if p.seated { Stance::Seated } else { Stance::Stand },
                carrying: held.map(|c| c.0),
                ..Default::default()
            };
            let mut pose = self.pose(p.spot);
            pose.rot = DQuat::from_rotation_y(p.yaw);
            let vel = Velocity { linear: p.vel, ..Default::default() };
            entities.push(EntityState { vel, person: Some(person), ..still(p.entity, pose) });
        }
        for s in &self.ships {
            let ship = ShipVisible { mode: FlightMode::Work, gear: s.landed as u8 as f32, ..Default::default() };
            let vel = Velocity { linear: s.vel, ..Default::default() };
            let pose = Pose { frame: GRID, pos: s.pos, rot: DQuat::IDENTITY };
            entities.push(EntityState { vel, ship: Some(ship), ..still(s.entity, pose) });
        }
        entities.extend(self.crates.values().map(|(id, spot)| still(*id, self.pose(*spot))));
        for slot in 0..self.people.len() {
            let snap = Snapshot { tick: Tick(self.now), acked_input: self.people[slot].input.tick, entities: entities.clone(), own_ship: None, own_person: None };
            self.out.push((slot, Incoming::Snapshot(snap)));
        }
    }
}

fn nearest(p: DVec3) -> (DVec3, &'static str, &'static str) {
    STATIONS[(p.distance(VANTRY) < p.distance(RING)) as usize]
}
fn slot_of(who: AccountId) -> usize {
    (who.0 - account(0).0) as usize
}
fn inside(local: DVec3) -> bool {
    local.x.abs() < SHIP_HALF.x && local.z.abs() < SHIP_HALF.z && local.y.abs() < 3.0
}
