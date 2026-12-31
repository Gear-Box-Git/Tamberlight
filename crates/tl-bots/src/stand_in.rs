//! A grey-box server, just real enough to deliver a crate on. It is not the game: flight is a
//! thruster box with no air, and nothing here should be tuned or reused.
//!
//! The Ring hangar and Vantry share one flat layout at two places. Along z: people start at 20,
//! a wall with a sliding door stands at 10, ships are parked at -15, one every 12 m along x.

use crate::{books::{Books, Expected}, link::{Incoming, Info}};
use glam::{DQuat, DVec3};
use std::collections::{BTreeMap, BTreeSet};
use tl_core::{
    msg::*,
    person::{PersonVisible, Stance},
    ship::{FlightMode, ShipVisible},
    AccountId, EntityId, FrameId, ItemId, Pose, Tick, TxId, Velocity, TICK_DT,
};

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
pub const PAY: i64 = 400;
/// The stand-in's own point names. The Tern's come from its model.
pub const DOOR: &str = "door_hall";
pub const SEAT_POINT: &str = "seat_pilot";
const GRID: FrameId = FrameId::Body(0);
const DOOR_TICKS: u64 = 150;
const SHOP: AccountId = AccountId(1);
const ESCROW: AccountId = AccountId(2);
const SHOP_START: i64 = 1_000_000;

pub fn terminal(place: DVec3) -> DVec3 {
    place + DVec3::new(0.0, 0.0, 20.0)
}
pub fn pad(place: DVec3, slot: usize) -> DVec3 {
    place + DVec3::new(12.0 * slot as f64, 0.0, PAD_Z)
}
fn crate_start(slot: usize) -> DVec3 {
    RING + DVec3::new(12.0 * slot as f64 + 4.0, 0.0, 5.0)
}

/// Faults put in on purpose, to prove the checks notice them.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Bug {
    #[default]
    None,
    /// Pays in one save and closes the job in the next.
    PaysBeforeClosing,
    /// Writes a crate's new place in one save and clears the old one in the next.
    CopiesCrate,
    /// The same, the other way round.
    DropsCrate,
    /// Sends the pay message without the money.
    PaysNothing,
    DoorStuck,
}

/// When to kill the server: at the n-th save, before or after it reaches the disk.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CrashAt {
    pub save: u64,
    pub after: bool,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Spot {
    At(DVec3),
    InShip(ItemId, DVec3),
    Held(AccountId),
}

#[derive(Clone, Copy, Debug)]
struct Job {
    crate_item: ItemId,
    done: bool,
}

/// What survives a crash.
#[derive(Clone, Debug, Default)]
struct Saved {
    credits: BTreeMap<AccountId, i64>,
    crates: Vec<(ItemId, Spot)>,
    ships: BTreeMap<ItemId, DVec3>,
    people: BTreeMap<AccountId, Spot>,
    jobs: BTreeMap<(AccountId, u64), Job>,
    paid: BTreeSet<TxId>,
    minted: Vec<ItemId>,
    used_up: Vec<ItemId>,
}

pub struct Disk {
    data: Saved,
    pub saves: u64,
    pub crash_at: Option<CrashAt>,
    pub bug: Bug,
}

/// The server died.
#[derive(Debug)]
pub struct Crashed;

impl Disk {
    pub fn new(players: usize, bug: Bug) -> Self {
        let mut data = Saved::default();
        data.credits.insert(SHOP, SHOP_START);
        for slot in 0..players {
            data.credits.insert(account(slot), 0);
            data.ships.insert(ship_item(slot), pad(RING, slot));
            data.people.insert(account(slot), Spot::At(terminal(RING) + DVec3::X * slot as f64));
        }
        Self { data, saves: 0, crash_at: None, bug }
    }
    /// All of `change` or none of it.
    fn save(&mut self, change: impl FnOnce(&mut Saved)) -> Result<(), Crashed> {
        let now = CrashAt { save: self.saves, after: false };
        self.saves += 1;
        if self.crash_at == Some(now) {
            self.crash_at = None;
            return Err(Crashed);
        }
        change(&mut self.data);
        if self.crash_at == Some(CrashAt { after: true, ..now }) {
            self.crash_at = None;
            return Err(Crashed);
        }
        Ok(())
    }
    pub fn books(&self) -> (Books, Expected) {
        let d = &self.data;
        let live = d.minted.iter().filter(|i| !d.used_up.contains(i));
        (
            Books {
                credits: d.credits.clone(),
                items: d.ships.keys().copied().chain(d.crates.iter().map(|c| c.0)).collect(),
            },
            Expected { credits: SHOP_START, items: d.ships.keys().chain(live).copied().collect() },
        )
    }
    pub fn balance(&self, slot: usize) -> i64 {
        self.data.credits[&account(slot)]
    }
    pub fn jobs_done(&self, slot: usize) -> usize {
        self.data.jobs.iter().filter(|(k, j)| k.0 == account(slot) && j.done).count()
    }
}

fn account(slot: usize) -> AccountId {
    AccountId(100 + slot as u128)
}
fn ship_item(slot: usize) -> ItemId {
    ItemId(1 + slot as u128)
}

struct Person {
    entity: EntityId,
    spot: Spot,
    seated: bool,
    input: InputFrame,
    heard: u64,
    vel: DVec3,
    yaw: f64,
}

struct Ship {
    entity: EntityId,
    pos: DVec3,
    vel: DVec3,
    landed: bool,
    /// Stays as last set when the pilot's line drops.
    gear: bool,
    cleared: bool,
}

pub struct Server {
    now: u64,
    people: Vec<Person>,
    ships: Vec<Ship>,
    crates: BTreeMap<ItemId, EntityId>,
    /// Door at the Ring, door at Vantry: open until this tick.
    doors: [u64; 2],
    next_entity: u64,
    out: Vec<(usize, Incoming)>,
}

impl Server {
    /// `now` keeps rising over restarts; entity ids do not carry over, as `tl-core` says.
    pub fn start(disk: &Disk, now: u64) -> Self {
        let d = &disk.data;
        let mut s = Self {
            now,
            people: vec![],
            ships: vec![],
            crates: BTreeMap::new(),
            doors: [0; 2],
            next_entity: (now + 1) * 1000,
            out: vec![],
        };
        for pos in d.ships.values() {
            let entity = s.entity();
            let landed = [RING, VANTRY].iter().any(|p| (0..d.ships.len()).any(|i| pad(*p, i).distance(*pos) < 0.5));
            s.ships.push(Ship { entity, pos: *pos, vel: DVec3::ZERO, landed, gear: landed, cleared: false });
        }
        for spot in d.people.values() {
            let entity = s.entity();
            let input = InputFrame { tick: Tick(0), control: Control::None };
            s.people.push(Person { entity, spot: *spot, seated: false, input, heard: 0, vel: DVec3::ZERO, yaw: 0.0 });
        }
        for (item, _) in &d.crates {
            let entity = s.entity();
            s.crates.insert(*item, entity);
        }
        s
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

    fn pose(&self, spot: Spot) -> Pose {
        let (frame, pos) = match spot {
            Spot::At(p) => (GRID, p),
            Spot::InShip(ship, p) => (FrameId::Interior(self.ships[slot_of(ship)].entity), p),
            Spot::Held(who) => return self.pose(self.people[(who.0 - 100) as usize].spot),
        };
        Pose { frame, pos, rot: DQuat::IDENTITY }
    }
    fn world(&self, spot: Spot) -> DVec3 {
        match spot {
            Spot::At(p) => p,
            Spot::InShip(ship, p) => self.ships[slot_of(ship)].pos + p,
            Spot::Held(who) => self.world(self.people[(who.0 - 100) as usize].spot),
        }
    }

    /// Sends everything a returning player has to know.
    pub fn join(&mut self, slot: usize, disk: &Disk) {
        let (you, tick) = (self.people[slot].entity, Tick(self.now));
        self.people[slot].input = InputFrame { tick: Tick(0), control: Control::None };
        self.msg(slot, ToClient::Welcome { you, tick });
        for i in 0..self.people.len() {
            let (id, pose) = (self.people[i].entity, self.pose(self.people[i].spot));
            self.msg(slot, ToClient::Spawn { id, item: None, kind: EntityKind::Person { name: format!("Bot {i}") }, pose });
            let (id, pos) = (self.ships[i].entity, self.ships[i].pos);
            let pose = Pose { frame: GRID, pos, rot: DQuat::IDENTITY };
            self.msg(slot, ToClient::Spawn { id, item: Some(ship_item(i)), kind: EntityKind::Ship { model: "tern".into() }, pose });
        }
        self.out.push((slot, Incoming::Info(Info::YourShip(self.ships[slot].entity))));
        for (item, spot) in &disk.data.crates {
            let m = self.spawn_crate(*item, *spot);
            self.msg(slot, m);
        }
        if self.people[slot].seated {
            let ship = self.ships[slot].entity;
            self.msg(slot, ToClient::Event(GameEvent::Seated { who: you, ship, seat: SEAT_POINT.into() }));
        }
        self.jobs(slot, disk);
    }
    fn spawn_crate(&self, item: ItemId, spot: Spot) -> ToClient {
        ToClient::Spawn { id: self.crates[&item], item: Some(item), kind: EntityKind::Crate { good: "medicine".into() }, pose: self.pose(spot) }
    }
    /// Offers are numbered from 0 for each player, so the open offer also counts the jobs done.
    fn jobs(&mut self, slot: usize, disk: &Disk) {
        let mine = disk.data.jobs.iter().filter(|(k, _)| k.0 == account(slot));
        let card = |id, crates| JobCard { id, key: "first_delivery".into(), stage: 0, pay: PAY, due: None, crates };
        let active: Vec<_> = mine.clone().filter(|(_, j)| !j.done).map(|(k, j)| card(k.1, vec![j.crate_item])).collect();
        let offers = if active.is_empty() { vec![card(mine.count() as u64, vec![])] } else { vec![] };
        self.msg(slot, ToClient::Event(GameEvent::Jobs { offers, active, balance: disk.balance(slot) }));
    }

    pub fn step(&mut self, now: u64, inbox: Vec<(Vec<InputFrame>, Vec<Request>)>, disk: &mut Disk) -> Result<(), Crashed> {
        self.now = now;
        for (slot, (inputs, requests)) in inbox.into_iter().enumerate() {
            for i in inputs {
                if i.tick > self.people[slot].input.tick {
                    self.people[slot].input = i;
                    self.people[slot].heard = now;
                }
            }
            for r in requests {
                let result = self.act(slot, r.action, disk)?;
                self.msg(slot, ToClient::Reply { seq: r.seq, result });
            }
        }
        for slot in 0..self.people.len() {
            if now > self.people[slot].heard + 15 {
                self.people[slot].input.control = Control::None;
            }
            self.walk(slot);
            self.fly(slot);
        }
        for d in 0..2 {
            if self.doors[d] == now {
                let gap = [RING, VANTRY][d] + DVec3::Z * WALL_Z;
                if self.people.iter().any(|p| self.world(p.spot).distance(gap) < 1.5) {
                    self.doors[d] += 1;
                } else {
                    self.door_event(d, 0.0);
                }
            }
        }
        if now.is_multiple_of(150) {
            let people: Vec<_> = self.people.iter().map(|p| p.spot).collect();
            let ships: Vec<_> = self.ships.iter().map(|s| s.pos).collect();
            disk.save(|d| {
                d.people.values_mut().zip(people).for_each(|(a, b)| *a = b);
                d.ships.values_mut().zip(ships).for_each(|(a, b)| *a = b);
            })?;
        }
        if now.is_multiple_of(2) {
            self.snapshots(disk);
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
        for (d, place) in [RING, VANTRY].into_iter().enumerate() {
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
        let new = self.ships.iter().position(|s| inside(to - s.pos));
        let p = &mut self.people[slot];
        p.vel = (to - before) / TICK_DT;
        p.yaw = yaw;
        p.spot = match new {
            Some(i) => Spot::InShip(ship_item(i), to - self.ships[i].pos),
            None => Spot::At(to),
        };
    }

    fn fly(&mut self, slot: usize) {
        let pilot = match &self.people[slot].input.control {
            Control::Pilot(p) if self.people[slot].seated => Some(*p),
            _ => None,
        };
        let players = self.ships.len();
        let s = &mut self.ships[slot];
        s.gear = pilot.map_or(s.gear, |p| p.gear_down);
        // With nobody flying, the ship brings itself to a stop.
        let push = pilot.map_or((-s.vel).clamp_length_max(1.0), |p| p.translate.clamp(DVec3::NEG_ONE, DVec3::ONE));
        if s.landed {
            if !s.cleared || push.y < 0.1 {
                return;
            }
            s.landed = false;
        }
        s.vel += push * 30.0 * TICK_DT;
        s.pos += s.vel * TICK_DT;
        let Some((ground, station)) = [RING, VANTRY].iter().enumerate().find_map(|(n, p)| {
            (0..players).map(|i| pad(*p, i)).find(|p| p.distance(s.pos) < 5.0 && s.pos.y <= p.y).map(|p| (p, n as u16))
        }) else {
            return;
        };
        let (hit, gear) = (s.vel.length(), s.gear);
        *s = Ship { pos: ground, vel: DVec3::ZERO, landed: true, cleared: false, ..*s };
        if hit > 3.0 || !gear {
            for id in self.crates.clone().into_values() {
                self.event(GameEvent::CrateDamaged { id, condition: 0.5 });
            }
        }
        self.msg(slot, ToClient::Event(GameEvent::Tower { station, line: TowerLine::Landed }));
    }

    fn act(&mut self, slot: usize, action: Action, disk: &mut Disk) -> Result<Result<(), Refusal>, Crashed> {
        let me = account(slot);
        let here = self.world(self.people[slot].spot);
        let who = self.people[slot].entity;
        let ship = self.ships[slot].entity;
        let held = disk.data.crates.iter().find(|c| c.1 == Spot::Held(me)).map(|c| c.0);
        Ok(match action {
            Action::Interact { target, point } if point == DOOR => {
                let d = (target.0.clamp(1, 2) - 1) as usize;
                if here.distance([RING, VANTRY][d] + DVec3::Z * WALL_Z) > REACH + 1.0 {
                    return Ok(Err(Refusal::TooFar));
                }
                if disk.bug != Bug::DoorStuck {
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
                self.people[slot].spot = Spot::InShip(ship_item(slot), SEAT);
                self.event(GameEvent::Seated { who, ship, seat: SEAT_POINT.into() });
                Ok(())
            }
            Action::LeaveSeat if self.people[slot].seated => {
                self.people[slot].seated = false;
                self.event(GameEvent::LeftSeat { who, ship, seat: SEAT_POINT.into() });
                Ok(())
            }
            Action::HailTower { .. } if self.ships[slot].landed => {
                self.ships[slot].cleared = true;
                let line = TowerLine::Cleared { pad: slot as u16 };
                self.msg(slot, ToClient::Event(GameEvent::Tower { station: 0, line }));
                Ok(())
            }
            Action::ListJobs => {
                self.jobs(slot, disk);
                Ok(())
            }
            Action::AcceptJob { offer } => {
                let mine = disk.data.jobs.iter().filter(|(k, _)| k.0 == me);
                if offer != mine.clone().count() as u64 || mine.clone().any(|(_, j)| !j.done) {
                    return Ok(Err(Refusal::Gone));
                }
                let item = ItemId(1_000_000 * (slot as u128 + 1) + offer as u128);
                let spot = Spot::At(crate_start(slot));
                disk.save(|d| {
                    d.minted.push(item);
                    d.crates.push((item, spot));
                    d.jobs.insert((me, offer), Job { crate_item: item, done: false });
                    *d.credits.entry(SHOP).or_default() -= PAY;
                    *d.credits.entry(ESCROW).or_default() += PAY;
                })?;
                let id = self.entity();
                self.crates.insert(item, id);
                for to in 0..self.people.len() {
                    let m = self.spawn_crate(item, spot);
                    self.msg(to, m);
                }
                self.jobs(slot, disk);
                Ok(())
            }
            Action::PickUp { item: entity } => {
                let Some((item, spot)) = disk.data.crates.iter().find(|c| self.crates.get(&c.0) == Some(&entity)).copied() else {
                    return Ok(Err(Refusal::Gone));
                };
                if held.is_some() || matches!(spot, Spot::Held(_)) {
                    return Ok(Err(Refusal::Busy));
                }
                if here.distance(self.world(spot)) > REACH {
                    return Ok(Err(Refusal::TooFar));
                }
                self.move_crate(item, Spot::Held(me), disk)?;
                Ok(())
            }
            Action::Place { pose, strap } => {
                let Some(item) = held else { return Ok(Err(Refusal::Gone)) };
                let spot = match pose.frame {
                    FrameId::Interior(e) if e == ship && strap => Spot::InShip(ship_item(slot), pose.pos),
                    GRID => Spot::At(pose.pos),
                    _ => return Ok(Err(Refusal::Invalid)),
                };
                if here.distance(self.world(spot)) > REACH {
                    return Ok(Err(Refusal::TooFar));
                }
                let open = disk.data.jobs.iter().find(|(k, j)| k.0 == me && !j.done && j.crate_item == item);
                let job = open.map(|(k, _)| k.1);
                match job {
                    Some(job) if self.world(spot).distance(terminal(VANTRY)) < REACH => self.deliver(slot, job, item, disk)?,
                    _ => self.move_crate(item, spot, disk)?,
                }
                Ok(())
            }
            _ => Err(Refusal::NotAllowed),
        })
    }

    fn move_crate(&mut self, item: ItemId, spot: Spot, disk: &mut Disk) -> Result<(), Crashed> {
        let old = |c: &(ItemId, Spot)| c.0 == item && c.1 != spot;
        let new = (item, spot);
        match disk.bug {
            Bug::CopiesCrate => {
                disk.save(|d| d.crates.push(new))?;
                disk.save(|d| d.crates.retain(|c| !old(c)))?;
            }
            Bug::DropsCrate => {
                disk.save(|d| d.crates.retain(|c| !old(c)))?;
                disk.save(|d| d.crates.push(new))?;
            }
            _ => disk.save(|d| {
                d.crates.retain(|c| !old(c));
                d.crates.push(new);
            })?,
        }
        Ok(())
    }

    fn deliver(&mut self, slot: usize, job: u64, item: ItemId, disk: &mut Disk) -> Result<(), Crashed> {
        let me = account(slot);
        let bug = disk.bug;
        let pay = |d: &mut Saved| {
            if bug != Bug::PaysNothing {
                *d.credits.entry(ESCROW).or_default() -= PAY;
                *d.credits.entry(me).or_default() += PAY;
            }
        };
        let close = |d: &mut Saved| {
            d.crates.retain(|c| c.0 != item);
            d.used_up.push(item);
            d.jobs.insert((me, job), Job { crate_item: item, done: true });
        };
        if bug == Bug::PaysBeforeClosing {
            disk.save(pay)?;
            disk.save(close)?;
        } else {
            let tx = TxId(me.0 << 64 | job as u128);
            disk.save(|d| {
                if d.paid.insert(tx) {
                    pay(d);
                    close(d);
                }
            })?;
        }
        if let Some(id) = self.crates.remove(&item) {
            for to in 0..self.people.len() {
                self.msg(to, ToClient::Despawn { id });
            }
        }
        self.msg(slot, ToClient::Event(GameEvent::JobChanged { job, stage: 1, done: true }));
        let balance = disk.balance(slot);
        self.msg(slot, ToClient::Event(GameEvent::Paid { amount: PAY, balance }));
        self.jobs(slot, disk);
        Ok(())
    }

    fn snapshots(&mut self, disk: &Disk) {
        let mut entities = Vec::new();
        let still = |id, pose| EntityState { id, pose, vel: Velocity::default(), ship: None, person: None };
        for (slot, p) in self.people.iter().enumerate() {
            let held = disk.data.crates.iter().find(|c| c.1 == Spot::Held(account(slot)));
            let person = PersonVisible {
                stance: if p.seated { Stance::Seated } else { Stance::Stand },
                carrying: held.and_then(|c| self.crates.get(&c.0).copied()),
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
        for (item, spot) in &disk.data.crates {
            entities.push(still(self.crates[item], self.pose(*spot)));
        }
        for slot in 0..self.people.len() {
            let snap = Snapshot { tick: Tick(self.now), acked_input: self.people[slot].input.tick, entities: entities.clone(), own_ship: None };
            self.out.push((slot, Incoming::Snapshot(snap)));
        }
    }
}

fn slot_of(ship: ItemId) -> usize {
    ship.0 as usize - 1
}
fn inside(local: DVec3) -> bool {
    local.x.abs() < SHIP_HALF.x && local.z.abs() < SHIP_HALF.z && local.y.abs() < 3.0
}
