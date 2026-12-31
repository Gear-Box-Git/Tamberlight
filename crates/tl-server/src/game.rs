use crate::{
    save::{key, SavedShip, KEY_TICK, KIND_SHIP, KIND_WORLD},
    stations::Station,
};
use glam::{DQuat, DVec3};
use std::{
    collections::{BTreeMap, HashMap, HashSet},
    fmt::Display,
};
use tl_core::{
    msg::{Action, Channel, Control, EntityKind, EntityState, GameEvent, Refusal, Snapshot, ToClient, TowerLine},
    person::{PersonVisible, Stance},
    ship::PilotInput,
    AccountId, EntityId, FrameId, ItemId, Pose, Tick, TxId, Velocity, TICK_HZ,
};
use tl_flight::{ShipSpec, ShipState};
use tl_jobs::{Closed, Content, Ctx, Fact, ItemKind, JobError, Jobs, Landing, Notice};
use tl_ledger::{Batch, Ledger, Outcome, RecordChange, Storage};
use tl_sim::{coasting, step_ship, Own};
use tl_world::{Environment, World};

/// The pilot's seat, as named in ship models.
pub const PILOT: &str = "seat_pilot";

const SECOND: u64 = TICK_HZ as u64;
/// Ships are saved this often. A crash can put a flying ship back this far, never lose it.
const SAVE_EVERY: u64 = 10 * SECOND;
/// Someone who drops out keeps their body and place this long.
const LINGER: u64 = 5 * 60 * SECOND;
/// Metres at which ships and people are first sent to a player, and closer than which ships are
/// sent in every snapshot.
const SEE_SHIP: f64 = 100_000.0;
const SEE_PERSON: f64 = 500.0;
const CLOSE: f64 = 3_000.0;
const HEAR: f64 = 40.0;
/// Each accepted job adds to the save for good, so they are limited: this many a minute.
const JOB_CALLS: usize = 12;

pub struct Game<S> {
    pub world: World,
    jobs: Jobs<S>,
    specs: HashMap<String, ShipSpec>,
    stations: Vec<Station>,
    tick: Tick,
    /// Unix seconds, set by whoever runs the game.
    now: u64,
    next_id: u64,
    people: BTreeMap<AccountId, Person>,
    ships: BTreeMap<EntityId, Ship>,
    out: Vec<(AccountId, ToClient)>,
}

struct Person {
    id: EntityId,
    name: String,
    pose: Pose,
    vel: Velocity,
    seat: Option<Seat>,
    /// When the connection dropped, if it has.
    gone: Option<Tick>,
    /// What this player has been sent a `Spawn` for.
    known: HashSet<EntityId>,
    job_calls: Vec<Tick>,
}

#[derive(Clone, PartialEq)]
struct Seat {
    ship: EntityId,
    name: String,
}

struct Ship {
    item: ItemId,
    owner: AccountId,
    model: String,
    state: ShipState,
    levers: PilotInput,
    /// The station whose pads this ship is among, by place in `stations`.
    at: Option<usize>,
    was: Was,
}

/// Facts already reported, so each is reported once when it starts.
#[derive(Default)]
struct Was {
    down: bool,
    burning: bool,
    in_air: bool,
}

fn log(what: &str, e: impl Display) {
    eprintln!("{what}: {e}");
}

impl<S: Storage> Game<S> {
    pub fn open(storage: S, content: Content, specs: HashMap<String, ShipSpec>, now: u64) -> Result<Self, String> {
        let mut ledger = Ledger::open(storage).map_err(|e| e.to_string())?;
        let mut read = |kind| ledger.records(kind).map_err(|e| e.to_string());
        let saved: HashMap<String, Vec<u8>> = read(KIND_SHIP)?.into_iter().collect();
        let tick = match read(KIND_WORLD)?.into_iter().find(|(k, _)| k == KEY_TICK) {
            Some((_, v)) => Tick(serde_json::from_slice(&v).map_err(|e| format!("saved time: {e}"))?),
            None => Tick(0),
        };
        let jobs = Jobs::open(ledger, content).map_err(|e| e.to_string())?;
        let world = World::tamber();
        let mut game = Self {
            stations: Station::all(&world),
            world,
            jobs,
            specs,
            tick,
            now,
            next_id: 1,
            people: BTreeMap::new(),
            ships: BTreeMap::new(),
            out: Vec::new(),
        };
        let mut items: Vec<ItemId> = game.jobs.ledger().items().map(|(i, _)| i).collect();
        items.sort_unstable(); // so that ids and berths do not change from run to run
        for item in items {
            game.add_ship(item, saved.get(&key(item)).map(Vec::as_slice))?;
        }
        Ok(game)
    }

    pub fn tick(&self) -> Tick {
        self.tick
    }
    pub fn jobs(&self) -> &Jobs<S> {
        &self.jobs
    }
    pub fn set_now(&mut self, unix_seconds: u64) {
        self.now = unix_seconds;
    }
    /// Players connected, and bodies waiting for one to come back.
    pub fn people(&self) -> usize {
        self.people.len()
    }
    pub fn has(&self, who: AccountId) -> bool {
        self.people.contains_key(&who)
    }
    /// The ship with this item id, and its state.
    pub fn ship(&self, item: ItemId) -> Option<(EntityId, &ShipState)> {
        self.ships.iter().find(|(_, s)| s.item == item).map(|(id, s)| (*id, &s.state))
    }
    /// For tests and moderators' tools.
    pub fn ship_mut(&mut self, item: ItemId) -> Option<&mut ShipState> {
        self.ships.values_mut().find(|s| s.item == item).map(|s| &mut s.state)
    }
    /// Reliable messages to send, in order.
    pub fn take_out(&mut self) -> Vec<(AccountId, ToClient)> {
        std::mem::take(&mut self.out)
    }

    fn new_id(&mut self) -> EntityId {
        self.next_id += 1;
        EntityId(self.next_id - 1)
    }

    /// Puts an owned ship in the world: where it was saved, or on a pad if it never moved.
    /// Does nothing for things that are not ships, or that are in the world already.
    fn add_ship(&mut self, item: ItemId, saved: Option<&[u8]>) -> Result<(), String> {
        let Some(ItemKind::Ship { model }) = self.jobs.item(item).map(|i| i.kind.clone()) else { return Ok(()) };
        if self.ships.values().any(|s| s.item == item) {
            return Ok(());
        }
        let Some(owner) = self.jobs.ledger().holder(item).map(|h| h.owner) else { return Ok(()) };
        let spec = self.specs.get(&model).ok_or(format!("no ship data for {model}"))?;
        let state = saved.and_then(|b| match serde_json::from_slice::<SavedShip>(b) {
            Ok(s) => s.restore(spec),
            Err(e) => {
                log("saved ship unreadable, putting it back on a pad", e);
                None
            }
        });
        let state = state.unwrap_or_else(|| {
            let station = &self.stations[0];
            let frame = FrameId::Body(station.id);
            let under = |s: &Ship| station.pad_under(&self.world, &s.state.pose, self.tick);
            let taken: HashSet<u16> = self.ships.values().filter_map(under).collect();
            let pad = station.free_pad(|p| taken.contains(&p));
            ShipState::new(Pose { frame, pos: station.pads[usize::from(pad)], rot: DQuat::IDENTITY }, spec)
        });
        let mut at = None;
        for (i, station) in self.stations.iter_mut().enumerate() {
            if let Some(pad) = station.pad_under(&self.world, &state.pose, self.tick) {
                station.park(item, pad);
                at = Some(i);
            }
        }
        let was = Was { down: at.is_some(), ..Was::default() };
        let levers = PilotInput { mode: state.visible.mode, gear_down: state.visible.gear > 0.5, ..PilotInput::default() };
        let id = self.new_id();
        self.ships.insert(id, Ship { item, owner, model, state, levers, at, was });
        Ok(())
    }

    // Players

    /// A player connected, or came back. Sends them everything from `Welcome` on.
    pub fn join(&mut self, who: AccountId, name: &str) -> Result<EntityId, Refusal> {
        let first = self.jobs.new_player(who).map_err(|e| refusal("new player", e))?;
        self.add_ship(first, None).map_err(|e| {
            log("new player's ship", e);
            Refusal::Invalid
        })?;
        if let Some(p) = self.people.get_mut(&who) {
            p.gone = None;
            p.known.clear();
            p.name = name.into();
        } else {
            let id = self.new_id();
            // Until there is a flat to wake up in, everyone starts at the controls.
            let ship = self.ship(first).map(|(id, _)| id).ok_or(Refusal::Gone)?;
            let person = Person {
                id,
                name: name.into(),
                pose: seat_pose(ship),
                vel: Velocity::default(),
                seat: None,
                gone: None,
                known: HashSet::new(),
                job_calls: Vec::new(),
            };
            self.people.insert(who, person);
            // Taken by someone else: stay standing beside it.
            let _ = self.sit(who, ship, PILOT);
        }
        let you = self.people[&who].id;
        self.send(who, ToClient::Welcome { you, tick: self.tick });
        self.look_around(who);
        self.send(who, ToClient::Event(self.jobs.screen(who)));
        self.repeat_clearance(who);
        self.pass_on_notices();
        Ok(you)
    }

    /// Someone who dropped out on the way in has to hear again which pad is theirs.
    fn repeat_clearance(&mut self, who: AccountId) {
        let Some(FrameId::Interior(ship)) = self.people.get(&who).map(|p| p.pose.frame) else { return };
        let Some(s) = self.ships.get(&ship) else { return };
        // A ship already standing there has landed; its pad is not news.
        let elsewhere = self.stations.iter().enumerate().filter(|(i, _)| s.at != Some(*i));
        let cleared = elsewhere.map(|(_, st)| st).find_map(|st| Some((st.id, st.tower.pad(s.item)?)));
        if let Some((station, pad)) = cleared {
            self.send(who, ToClient::Event(GameEvent::Tower { station, line: TowerLine::Cleared { pad } }));
        }
    }

    /// The connection dropped. Their body stays where it is for a while.
    pub fn leave(&mut self, who: AccountId) {
        if let Some(p) = self.people.get_mut(&who) {
            p.gone = Some(self.tick);
        }
    }

    fn send(&mut self, to: AccountId, msg: ToClient) {
        if self.people.get(&to).is_some_and(|p| p.gone.is_none()) {
            self.out.push((to, msg));
        }
    }

    /// To everyone who has been told about `about`.
    fn send_seen(&mut self, about: EntityId, event: GameEvent) {
        let to: Vec<_> = self.people.iter().filter(|(_, p)| p.known.contains(&about)).map(|(a, _)| *a).collect();
        for a in to {
            self.send(a, ToClient::Event(event.clone()));
        }
    }

    // Requests

    /// Does what a player asks, or says why not. The same `tx` always names the same request.
    pub fn request(&mut self, who: AccountId, tx: TxId, action: Action) -> Result<(), Refusal> {
        if !self.people.contains_key(&who) {
            return Err(Refusal::Gone);
        }
        let ctx = Ctx::new(tx, self.now);
        let result = match action {
            // Not built yet.
            Action::PlotBurn { .. } => Err(Refusal::Invalid),
            Action::Interact { target, point } if point.starts_with("seat_") => self.take_seat(who, target, &point),
            Action::LeaveSeat => self.leave_seat(who),
            Action::ListJobs => {
                self.send(who, ToClient::Event(self.jobs.screen(who)));
                Ok(())
            }
            Action::AcceptJob { offer } => self.job_call(who).and_then(|()| done("accept", self.jobs.accept(ctx, who, offer, 1, &[]))),
            Action::AbandonJob { job } => self.job_call(who).and_then(|()| done("abandon", self.jobs.abandon(ctx, who, job))),
            Action::HailTower { station } => self.hail(who, station),
            Action::Say { channel, text } => self.say(who, channel, text.trim()),
            // Doors, lifts and carrying need places to do them in.
            Action::Interact { .. } | Action::PickUp { .. } | Action::Place { .. } => Err(Refusal::Invalid),
        };
        self.pass_on_notices();
        result
    }

    fn job_call(&mut self, who: AccountId) -> Result<(), Refusal> {
        let tick = self.tick;
        let calls = &mut self.people.get_mut(&who).ok_or(Refusal::Gone)?.job_calls;
        calls.retain(|t| t.0 + 60 * SECOND > tick.0);
        if calls.len() >= JOB_CALLS {
            return Err(Refusal::Busy);
        }
        calls.push(tick);
        Ok(())
    }

    fn take_seat(&mut self, who: AccountId, ship: EntityId, name: &str) -> Result<(), Refusal> {
        let person = &self.people[&who];
        if person.pose.frame != FrameId::Interior(ship) {
            return Err(Refusal::TooFar);
        }
        // A list of real seats comes with the ship models.
        if name != PILOT {
            return Err(Refusal::Invalid);
        }
        self.sit(who, ship, name)
    }

    fn sit(&mut self, who: AccountId, ship: EntityId, name: &str) -> Result<(), Refusal> {
        let seat = Seat { ship, name: name.into() };
        let Some(s) = self.ships.get(&ship) else { return Err(Refusal::Gone) };
        let item = s.item;
        // Lending a ship to friends comes with parties.
        if name == PILOT && s.owner != who {
            return Err(Refusal::NotAllowed);
        }
        if self.people.iter().any(|(a, p)| *a != who && p.seat.as_ref() == Some(&seat)) {
            return Err(Refusal::Busy);
        }
        let p = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        if p.seat.as_ref() == Some(&seat) {
            return Ok(());
        }
        if p.seat.is_some() {
            return Err(Refusal::Busy);
        }
        p.pose = seat_pose(ship);
        p.vel = Velocity::default();
        p.seat = Some(seat);
        let id = p.id;
        self.send_seen(id, GameEvent::Seated { who: id, ship, seat: name.into() });
        if name == PILOT {
            self.report(Fact::Sat { who, ship: item });
        }
        Ok(())
    }

    fn leave_seat(&mut self, who: AccountId) -> Result<(), Refusal> {
        let p = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        let id = p.id;
        let seat = p.seat.take().ok_or(Refusal::Invalid)?;
        if seat.name == PILOT {
            if let Some(s) = self.ships.get_mut(&seat.ship) {
                s.levers = coasting(&s.levers);
            }
        }
        self.send_seen(id, GameEvent::LeftSeat { who: id, ship: seat.ship, seat: seat.name });
        Ok(())
    }

    /// The ship this player is flying.
    fn flying(&self, who: AccountId) -> Option<EntityId> {
        self.people.get(&who)?.seat.as_ref().filter(|s| s.name == PILOT).map(|s| s.ship)
    }

    fn hail(&mut self, who: AccountId, station: u16) -> Result<(), Refusal> {
        let ship = self.flying(who).ok_or(Refusal::NotAllowed)?;
        let item = self.ships[&ship].item;
        let i = self.stations.iter().position(|s| s.id == station).ok_or(Refusal::Invalid)?;
        let line = self.stations[i].tower.hail(item, self.now);
        self.tower_says(i, ship, line);
        Ok(())
    }

    fn tower_says(&mut self, station: usize, ship: EntityId, line: TowerLine) {
        let (id, key) = (self.stations[station].id, self.stations[station].key);
        let Some(s) = self.ships.get_mut(&ship) else { return };
        let item = s.item;
        if let TowerLine::Cleared { pad } = line {
            // A ship already standing here is cleared to go, not to land.
            if s.at != Some(station) {
                // Far away in another frame there is no use for it yet: hail again when closer.
                let target = self.stations[station].target(pad);
                s.state.landing = target.filter(|_| s.state.pose.frame == self.stations[station].target_frame());
            }
            self.report(Fact::Cleared { ship: item, station: key });
        }
        let crew: Vec<_> = self.people.iter().filter(|(_, p)| p.pose.frame == FrameId::Interior(ship)).map(|(a, _)| *a).collect();
        for who in crew {
            self.send(who, ToClient::Event(GameEvent::Tower { station: id, line }));
        }
    }

    fn say(&mut self, who: AccountId, channel: Channel, text: &str) -> Result<(), Refusal> {
        let me = &self.people[&who];
        let (id, here) = (me.id, self.in_system(&me.pose));
        let to: Vec<_> = match channel {
            Channel::Nearby => self.people.iter().filter(|(_, p)| self.in_system(&p.pose).distance(here) < HEAR).map(|(a, _)| *a).collect(),
            Channel::Radio(_) => self.people.keys().copied().collect(),
            Channel::Party => return Err(Refusal::Invalid),
        };
        for a in to {
            self.send(a, ToClient::Event(GameEvent::Said { who: id, channel, text: text.into() }));
        }
        Ok(())
    }

    // Jobs

    fn report(&mut self, fact: Fact<'_>) {
        if let Err(e) = self.jobs.report(fact) {
            log("job progress", e);
        }
    }

    fn pass_on_notices(&mut self) {
        for n in self.jobs.take_notices() {
            let (to, event) = match n {
                Notice::JobChanged { to, job, stage } => (to, GameEvent::JobChanged { job, stage, done: false }),
                Notice::JobClosed { to, job, stage, how } => {
                    self.send(to, ToClient::Event(GameEvent::JobChanged { job, stage, done: how == Closed::Paid }));
                    (to, self.jobs.screen(to))
                }
                Notice::Paid { to, amount, balance } => (to, GameEvent::Paid { amount, balance }),
                Notice::Say { to, line } => (to, GameEvent::Guide { line }),
                Notice::Reloaded => {
                    let all: Vec<_> = self.people.keys().copied().collect();
                    for a in all {
                        self.send(a, ToClient::Event(self.jobs.screen(a)));
                    }
                    continue;
                }
                // Crates get bodies with the first floor to stand on.
                // Props are for jobs that are still switched off.
                Notice::Setup { .. } | Notice::CrateAppeared { .. } | Notice::CrateGone { .. } | Notice::CrateMoved { .. } | Notice::CrateDamaged { .. } => continue,
            };
            self.send(to, ToClient::Event(event));
        }
    }

    // Time

    /// Moves the world on by one tick. `input` gives each connected player's controls.
    pub fn step(&mut self, mut input: impl FnMut(AccountId, Tick) -> Control) {
        self.tick.0 += 1;
        let tick = self.tick;
        let expired: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_some_and(|g| g.0 + LINGER < tick.0)).map(|(a, _)| *a).collect();
        for who in expired {
            let _ = self.leave_seat(who);
            self.people.remove(&who);
        }
        let online: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| *a).collect();
        let mut flown = HashSet::new();
        for who in online {
            // Always taken, so that late inputs are cleared whatever the player is doing.
            let control = input(who, tick);
            if let (Some(ship), Control::Pilot(p)) = (self.flying(who), control) {
                if let Some(s) = self.ships.get_mut(&ship) {
                    s.levers = p;
                    flown.insert(ship);
                }
            }
        }
        for (id, s) in &mut self.ships {
            if !flown.contains(id) {
                s.levers = coasting(&s.levers);
            }
            step_ship(&mut s.state, &s.levers, &self.specs[&s.model], &self.world, tick);
        }
        let ids: Vec<_> = self.ships.keys().copied().collect();
        for id in ids {
            self.watch_ship(id);
        }
        if tick.0.is_multiple_of(SECOND) {
            for i in 0..self.stations.len() {
                for (item, line) in self.stations[i].tower.update(self.now) {
                    if let Some((ship, _)) = self.ship(item) {
                        self.tower_says(i, ship, line);
                    }
                }
            }
            if let Err(e) = self.jobs.update(self.now) {
                log("jobs", e);
            }
        }
        // Spread out, so that players do not all look round on the same tick.
        let looking: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none() && (p.id.0 + tick.0).is_multiple_of(5)).map(|(a, _)| *a).collect();
        for who in looking {
            self.look_around(who);
        }
        self.pass_on_notices();
        if tick.0.is_multiple_of(SAVE_EVERY) && !self.people.is_empty() {
            self.save();
        }
    }

    /// Notices what a ship has just done: left, burned, met air, landed.
    fn watch_ship(&mut self, id: EntityId) {
        let Some(s) = self.ships.get_mut(&id) else { return };
        let (item, pose) = (s.item, s.state.pose);
        let burning = s.state.burn.as_ref().is_some_and(|b| b.elapsed.is_some());
        let started_burn = burning && !s.was.burning;
        s.was.burning = burning;
        // Only a ship on its legs or berthed is down.
        let down = s.state.on_ground();
        let touched = down && !s.was.down;
        s.was.down = down;
        let at = s.at;
        let env = self.world.sample(&pose, self.tick);
        let in_air = env.air_density > 0.0;
        let entered = in_air && !s.was.in_air;
        s.was.in_air = in_air;

        if started_burn {
            self.report(Fact::Burning { ship: item });
        }
        if entered {
            let sys = self.in_system(&pose);
            if let Some(b) = self.world.nearest_body(sys, self.tick).and_then(|b| self.world.body(b)) {
                let name = b.name.to_lowercase();
                self.report(Fact::InAir { ship: item, body: &name });
            }
        }
        if let Some(i) = at {
            if self.stations[i].is_away(&self.world, &pose, self.tick) {
                self.ships.get_mut(&id).expect("just seen").at = None;
                self.stations[i].tower.left(item);
                self.report(Fact::Left { ship: item, station: self.stations[i].key });
                self.record_place(id, None);
            }
        }
        if touched {
            let on = |s: &Station| s.pad_under(&self.world, &pose, self.tick);
            if let Some((i, pad)) = self.stations.iter().enumerate().find_map(|(i, s)| Some((i, on(s)?))) {
                self.touch_down(id, i, pad);
            }
        }
    }

    fn touch_down(&mut self, id: EntityId, station: usize, pad: u16) {
        let s = self.ships.get_mut(&id).expect("caller has just seen it");
        let (item, owner, back) = (s.item, s.owner, s.at == Some(station));
        s.at = Some(station);
        s.state.landing = None;
        let verdict = self.stations[station].tower.landed(item, pad);
        if back {
            return; // a hop on the same pad
        }
        if verdict == Landing::Unauthorised {
            let fine = self.jobs.content().new_player.landing_fine;
            let tx = TxId(rand::random());
            if let Err(e) = self.jobs.fine(Ctx::new(tx, self.now), owner, fine) {
                log("landing fine", e);
            }
        }
        self.tower_says(station, id, TowerLine::Landed);
        self.record_place(id, Some(station));
        self.report(Fact::Landed { ship: item, station: self.stations[station].key });
    }

    /// Saves where a ship now stands together with who owns it.
    fn record_place(&mut self, id: EntityId, station: Option<usize>) {
        let s = &self.ships[&id];
        let mut ctx = Ctx::new(TxId(rand::random()), self.now);
        ctx.records.push(ship_record(s));
        let site = station.map(|i| self.stations[i].site);
        if let Err(e) = self.jobs.move_ship(ctx, s.item, site) {
            log("saving a ship's place", e);
        }
    }

    /// Saves the time and every ship. Called every few seconds and before stopping.
    pub fn save(&mut self) {
        let mut records: Vec<_> = self.ships.values().map(ship_record).collect();
        records.push(RecordChange::put(KIND_WORLD, KEY_TICK, serde_json::to_vec(&self.tick.0).expect("a number")));
        let batch = Batch { tx: TxId(rand::random()), entries: Vec::new(), records };
        if let Err(e) = self.jobs.ledger_mut().commit(batch) {
            log("saving", e);
        }
    }

    // Seeing

    fn in_system(&self, pose: &Pose) -> DVec3 {
        let outside = match pose.frame {
            FrameId::Interior(ship) => match self.ships.get(&ship) {
                Some(s) => pose.out_of(&s.state.pose),
                None => return DVec3::INFINITY,
            },
            _ => *pose,
        };
        self.world.change_frame(&outside, &Velocity::default(), FrameId::System, self.tick).map_or(DVec3::INFINITY, |(p, _)| p.pos)
    }

    /// Tells a player what has come into view and what has gone. Whatever is not in `known` is
    /// never sent, so this is the one place that decides what a player may know.
    fn look_around(&mut self, who: AccountId) {
        let Some(me) = self.people.get(&who) else { return };
        let here = self.in_system(&me.pose);
        let my_ship = match me.pose.frame {
            FrameId::Interior(s) => Some(s),
            _ => None,
        };
        // A little further to lose sight than to gain it, so nothing flickers at the edge.
        let near = |id: &EntityId, pose: &Pose, reach: f64| {
            let reach = if me.known.contains(id) { reach * 1.1 } else { reach };
            self.in_system(pose).distance(here) < reach
        };
        let ships = self.ships.iter().filter(|(id, s)| my_ship == Some(**id) || near(id, &s.state.pose, SEE_SHIP)).map(|(id, _)| *id);
        let people = self.people.iter().filter(|(a, p)| **a == who || near(&p.id, &p.pose, SEE_PERSON)).map(|(_, p)| p.id);
        // Ships first, since people stand in them.
        let seen: Vec<EntityId> = ships.chain(people).collect();
        let gone: Vec<_> = me.known.iter().copied().filter(|id| !seen.contains(id)).collect();
        let new: Vec<_> = seen.iter().copied().filter(|id| !me.known.contains(id)).collect();
        self.people.get_mut(&who).expect("found above").known = seen.into_iter().collect();
        for id in gone {
            self.send(who, ToClient::Despawn { id });
        }
        for id in new {
            if let Some(s) = self.ships.get(&id) {
                let kind = EntityKind::Ship { model: s.model.clone() };
                self.send(who, ToClient::Spawn { id, item: Some(s.item), kind, pose: s.state.pose });
            } else if let Some(p) = self.people.values().find(|p| p.id == id) {
                let spawn = ToClient::Spawn { id, item: None, kind: EntityKind::Person { name: p.name.clone() }, pose: p.pose };
                let seat = p.seat.clone();
                self.send(who, spawn);
                if let Some(s) = seat {
                    self.send(who, ToClient::Event(GameEvent::Seated { who: id, ship: s.ship, seat: s.name }));
                }
            }
        }
    }

    /// What one player sees now, and the exact state of whatever they control.
    pub fn snapshot(&self, who: AccountId) -> Option<(Snapshot, Option<Own>)> {
        let me = self.people.get(&who)?;
        let here = self.in_system(&me.pose);
        let mut entities = Vec::new();
        for id in &me.known {
            if let Some(s) = self.ships.get(id) {
                // Far ships move slowly across the view, so once a second or so will do.
                let turn = (id.0 + self.tick.0 / 2).is_multiple_of(8);
                if turn || self.in_system(&s.state.pose).distance(here) < CLOSE {
                    entities.push(EntityState { id: *id, pose: s.state.pose, vel: s.state.vel, ship: Some(s.state.visible), person: None });
                }
            }
        }
        for p in self.people.values().filter(|p| me.known.contains(&p.id)) {
            let stance = if p.seat.is_some() { Stance::Seated } else { Stance::Stand };
            entities.push(EntityState { id: p.id, pose: p.pose, vel: p.vel, ship: None, person: Some(PersonVisible { stance, ..Default::default() }) });
        }
        let aboard = me.seat.as_ref().and_then(|s| self.ships.get(&s.ship));
        let own_ship = aboard.map(|s| s.state.own(&self.specs[&s.model]));
        let own = self.flying(who).map(|id| Own::Ship { id, state: Box::new(self.ships[&id].state.clone()) });
        Some((Snapshot { tick: self.tick, acked_input: Tick(0), entities, own_ship, own_person: None }, own))
    }
}

fn seat_pose(ship: EntityId) -> Pose {
    Pose { frame: FrameId::Interior(ship), pos: DVec3::ZERO, rot: DQuat::IDENTITY }
}

fn ship_record(s: &Ship) -> RecordChange {
    RecordChange::put(KIND_SHIP, key(s.item), serde_json::to_vec(&SavedShip::of(&s.state)).expect("finite numbers"))
}

fn done(what: &str, r: Result<Outcome, JobError>) -> Result<(), Refusal> {
    r.map(|_| ()).map_err(|e| refusal(what, e))
}

fn refusal(what: &str, e: JobError) -> Refusal {
    match e {
        JobError::Refused(r) => r,
        // Our fault, not the player's. They may try again.
        e => {
            log(what, e);
            Refusal::Busy
        }
    }
}
