use crate::{
    deals::{Deals, Town},
    preview::Preview,
    save::{key, SavedPerson, SavedShip, KEY_TICK, KIND_PERSON, KIND_SHIP, KIND_WORLD},
    sight::{self, Kind, Sight},
    stations::Station,
    work::{Hold, Work},
};
use glam::{DQuat, DVec3};
use std::{
    collections::{BTreeMap, HashMap, HashSet},
    fmt::Display,
};
use tl_core::{
    deal::{DealAsk, DealNews},
    msg::{Action, Channel, Control, EntityKind, EntityState, GameEvent, Refusal, Snapshot, ToClient, TowerLine},
    person::{PersonOwn, PersonVisible},
    ship::PilotInput,
    AccountId, EntityId, FrameId, ItemId, Pose, Tick, TxId, Velocity, TICK_DT, TICK_HZ,
};
use tl_flight::{burn::PlotError, state::Load, ShipSpec, ShipState};
use tl_foot::{FootInput, FootState};
use tl_jobs::{Closed, Content, Ctx, Fact, ItemKind, JobError, Jobs, Landing, Notice};
use tl_ledger::{Batch, Ledger, Outcome, RecordChange, Storage};
use tl_sim::{
    bring_in,
    cabin::{cabin, cabin_file, Cabin, CabinDoors},
    clear_burn, coasting,
    place::{Block, Nearest},
    plot_burn, scene, seat_pose, ship_in_way, step_person, step_ship, Aboard, AllDoors, Around, Built, Own,
};
use tl_world::{body, Environment, World};

/// Leaving for another server and arriving. It needs the private parts of `Game`.
#[path = "travel.rs"]
mod travel;

/// The pilot's seat, as named in ship models.
pub const PILOT: &str = "seat_pilot";

const SECOND: u64 = TICK_HZ as u64;
/// Ships are saved this often. A crash can put a flying ship back this far, never lose it.
const SAVE_EVERY: u64 = 10 * SECOND;
/// Someone who drops out keeps their body and place this long.
const LINGER: u64 = 5 * 60 * SECOND;
/// Someone who leaves on purpose keeps them only this long.
const GOODBYE: u64 = 5 * SECOND;
const HEAR: f64 = 40.0;
/// Metres past a door's own reach that still count, since the player may have moved a little.
const SLACK: f64 = 0.5;
/// Metres round the middle of a person that a door must not close on.
const GIRTH: f64 = 0.4;
/// A ship this far from its hangar no longer needs the door, metres.
const CLEAR: f64 = 200.0;
/// How far from a ship's outside door someone on the ground can call it, metres.
const RAMP: f64 = 7.5;
/// The hangar door, by its first leaf.
const MAIN_DOOR: &str = "door_main_1";
/// A person this near a pad is at that port, metres.
const PORT: f64 = 400.0;
/// What a tow costs, or all a player has if that is less.
const TOW_FEE: i64 = 150;
/// A towed ship has at least this much hull and this share of its fuel.
const PATCHED: f64 = 0.5;
const TOW_FUEL: f64 = 0.3;
/// A wreck goes to a port this near rather than home, metres.
const TOW_NEAR: f64 = 100_000.0;
/// A ship that still flies is only towed this near a port, standing still. Metres and m/s.
const TOW_STUCK: f64 = 2_000.0;
const STILL: f64 = 1.0;
/// Typed in chat, for a ship that is stuck.
const TOW_WORD: &str = "/tow";
/// Each accepted job adds to the save for good, so they are limited: this many a minute.
const JOB_CALLS: usize = 12;

/// Where someone starts the first time they join.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Start {
    /// In the flat beside their ship's hangar. The default once the client on main can walk.
    Flat,
    /// At the controls of their ship.
    #[default]
    Seat,
}

pub struct Game<S> {
    pub world: World,
    pub start: Start,
    jobs: Jobs<S>,
    specs: HashMap<String, ShipSpec>,
    stations: Vec<Station>,
    tick: Tick,
    /// Unix seconds, set by whoever runs the game.
    now: u64,
    next_id: u64,
    people: BTreeMap<AccountId, Person>,
    ships: BTreeMap<EntityId, Ship>,
    /// One for each building in `scene()`, and its doors.
    buildings: Vec<EntityId>,
    doors: AllDoors,
    work: Work,
    /// The crates no longer match the books, because storage failed. Nobody may move one until they do.
    crates_lost: bool,
    /// The hardest knock each ship has had since crates last felt one, m/s.
    knocks: BTreeMap<EntityId, f64>,
    /// Cargo room by ship model.
    holds: HashMap<String, Hold>,
    /// Shops, contracts and trade. `None` unless switched on.
    deals: Option<Deals>,
    /// What the shops sell and make, for when trade is switched on.
    pub market: Option<tl_market::MarketSpec>,
    sight: Sight,
    out: Vec<(AccountId, ToClient)>,
    /// Names of the unfinished features that are on.
    previews: Vec<String>,
}

struct Person {
    id: EntityId,
    name: String,
    foot: FootState,
    seat: Option<Seat>,
    /// Not connected: when their body goes.
    gone: Option<Tick>,
    /// What this player has been sent a `Spawn` for.
    /// In order.
    known: Vec<EntityId>,
    job_calls: Vec<Tick>,
    /// The ship they came out of while it was flying, and when.
    fell_from: Option<(EntityId, Tick)>,
}

impl Person {
    fn pose(&self) -> Pose {
        self.foot.pose()
    }
}

/// Someone standing at a pose, whichever way is up there.
fn standing(pose: &Pose) -> FootState {
    let mut foot = FootState::new(pose.frame, pose.pos, DVec3::Y, 0.0);
    foot.basis = pose.rot;
    foot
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
    doors: CabinDoors,
    /// In flight when the server stopped, which forgets clearances: its next landing is free.
    excused: bool,
    /// The pad it stands on, while the tower waits for the hangar door before letting it go.
    waiting: Option<u16>,
}

/// Facts already reported, so each is reported once when it starts.
#[derive(Default)]
struct Was {
    down: bool,
    burning: bool,
    in_air: bool,
}

/// The game as crates need to see it.
struct Near<'a> {
    world: &'a World,
    tick: Tick,
    people: &'a BTreeMap<AccountId, Person>,
    ships: &'a BTreeMap<EntityId, Ship>,
    holds: &'a HashMap<String, Hold>,
    doors: &'a AllDoors,
}

impl Near<'_> {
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
}

impl crate::work::Around for Near<'_> {
    fn ship(&self, item: ItemId) -> Option<EntityId> {
        self.ships.iter().find(|(_, s)| s.item == item).map(|(id, _)| *id)
    }
    fn ship_item(&self, ship: EntityId) -> Option<ItemId> {
        self.ships.get(&ship).map(|s| s.item)
    }
    fn hold(&self, ship: EntityId) -> Option<&Hold> {
        self.holds.get(&self.ships.get(&ship)?.model)
    }
    fn person(&self, who: AccountId) -> Option<Pose> {
        self.people.get(&who).map(|p| p.pose())
    }
    fn hands_free(&self, who: AccountId) -> bool {
        self.people.get(&who).is_some_and(|p| p.seat.is_none() && p.gone.is_none())
    }
    fn open(&self, place: &str, origin: &Pose, point: &str) -> Option<f64> {
        let i = scene().iter().position(|b| b.name == place && b.pose == *origin)?;
        Some(self.doors.0[i].open(point))
    }
    fn apart(&self, a: &Pose, b: &Pose) -> f64 {
        if a.frame == b.frame {
            return a.pos.distance(b.pos);
        }
        let far = self.in_system(a).distance(self.in_system(b));
        if far.is_finite() { far } else { f64::INFINITY }
    }
}

/// The game as trade needs to see it.
struct Streets<'a> {
    near: Near<'a>,
    stations: &'a [Station],
    work: &'a Work,
}

impl Streets<'_> {
    fn here(&self, who: AccountId) -> Option<&Person> {
        self.near.people.get(&who).filter(|p| p.gone.is_none())
    }
}

impl Town for Streets<'_> {
    fn port(&self, who: AccountId) -> Option<&'static str> {
        let pose = self.here(who)?.pose();
        let (pose, tick) = match pose.frame {
            FrameId::Interior(ship) => {
                let s = self.near.ships.get(&ship).filter(|s| s.state.on_ground())?;
                (pose.out_of(&s.state.pose), self.near.tick)
            }
            _ => (pose, self.near.tick),
        };
        let near = |s: &&Station| s.nearest(self.near.world, &pose, tick).is_some_and(|n| n.1 < PORT);
        self.stations.iter().find(near).map(|s| s.key)
    }
    fn docked(&self, ship: ItemId) -> Option<(&'static str, Vec<f64>)> {
        let s = self.near.ships.values().find(|s| s.item == ship).filter(|s| s.state.on_ground())?;
        let bays = self.near.holds.get(&s.model).map(|h| h.bays.iter().map(|b| b.size).collect());
        Some((self.stations[s.at?].key, bays.unwrap_or_default()))
    }
    fn account(&self, id: EntityId) -> Option<AccountId> {
        self.near.people.iter().find(|(_, p)| p.id == id && p.gone.is_none()).map(|(a, _)| *a)
    }
    fn body(&self, who: AccountId) -> Option<EntityId> {
        self.here(who).map(|p| p.id)
    }
    fn name(&self, who: AccountId) -> Option<String> {
        self.here(who).map(|p| p.name.clone())
    }
    fn apart(&self, a: AccountId, b: AccountId) -> f64 {
        let (Some(a), Some(b)) = (self.here(a), self.here(b)) else { return f64::INFINITY };
        crate::work::Around::apart(&self.near, &a.pose(), &b.pose())
    }
    fn crate_away(&self, who: AccountId, item: ItemId) -> f64 {
        let at = self.work.crates().find(|(_, c)| c.item == item).and_then(|(id, _)| self.work.pose(id, &self.near));
        let (Some(me), Some(at)) = (self.here(who), at) else { return f64::INFINITY };
        crate::work::Around::apart(&self.near, &me.pose(), &at)
    }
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
        let world = World::current();
        let places = scene().iter().map(|b| (b.place.clone(), b.pose)).collect();
        let work = Work::new(jobs.content(), places)?;
        let holds = specs.keys().filter_map(|m| Some((m.clone(), Hold::from_json(cabin_file(m)?).unwrap_or_else(|e| panic!("{m}.json: {e}"))))).collect();
        let mut game = Self {
            stations: Station::all(&world),
            world,
            start: Start::default(),
            jobs,
            specs,
            tick,
            now,
            next_id: 1,
            people: BTreeMap::new(),
            ships: BTreeMap::new(),
            buildings: Vec::new(),
            doors: AllDoors::default(),
            work,
            crates_lost: false,
            knocks: BTreeMap::new(),
            holds,
            deals: None,
            market: None,
            sight: Sight::default(),
            out: Vec::new(),
            previews: Vec::new(),
        };
        game.buildings = scene().iter().map(|_| game.new_id()).collect();
        let mut items: Vec<ItemId> = game.jobs.ledger().items().map(|(i, _)| i).collect();
        items.sort_unstable(); // so that ids and berths do not change from run to run
        for item in items {
            game.add_ship(item, saved.get(&key(item)).map(Vec::as_slice))?;
        }
        game.free_caught_ships();
        game.with_crates(|work, jobs, near, next_id| {
            work.reload(jobs, near, next_id)?;
            work.drop_all(jobs, near, now)
        })
        .map_err(|e| e.to_string())?;
        // A kill can come between a landing and its being told to the job. Telling it twice does
        // no harm.
        let parked: Vec<_> = game.ships.values().filter(|s| s.was.down).filter_map(|s| Some((s.item, s.at?))).collect();
        for (ship, i) in parked {
            game.report(Fact::Landed { ship, station: game.stations[i].key });
        }
        game.pass_on_notices();
        Ok(game)
    }

    /// Switches on an unfinished feature. Call right after `open`, before anyone joins.
    pub fn turn_on(&mut self, preview: Preview) -> Result<(), String> {
        match preview {
            Preview::Trade => {
                let spec = self.market.take().ok_or("the market's data is missing")?;
                self.deals = Some(Deals::open(&mut self.jobs, spec).map_err(|e| e.to_string())?);
                self.jobs.offer_trials(true);
            }
            // `Host::start` put them in the world, which has to be done before `open`.
            Preview::Outposts if tl_world::outposts_open() => {}
            Preview::Combat | Preview::Fight | Preview::Outposts => return Err(format!("{} is not in this version yet", preview.name())),
        }
        self.previews.push(preview.name().into());
        Ok(())
    }

    fn near(&self) -> Near<'_> {
        Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, doors: &self.doors }
    }
    fn around(&self) -> Around<'_> {
        let ships = self.ships.iter().map(|(id, s)| Aboard { id: *id, model: &s.model, pose: s.state.pose, vel: s.state.vel, doors: &s.doors }).collect();
        Around { world: &self.world, doors: &self.doors, ships, crates: self.work.solid().collect(), tick: self.tick }
    }
    fn with_crates<R>(&mut self, f: impl FnOnce(&mut Work, &mut Jobs<S>, &Near, &mut u64) -> R) -> R {
        let near = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, doors: &self.doors };
        f(&mut self.work, &mut self.jobs, &near, &mut self.next_id)
    }

    pub fn deals(&self) -> Option<&Deals> {
        self.deals.as_ref()
    }
    /// Offers every job, open or not. For tests.
    pub fn offer_all_work(&mut self, yes: bool) {
        self.jobs.offer_all(yes);
    }
    /// Moves property by hand. For tests and moderators' tools.
    pub fn give(&mut self, tx: TxId, entries: &[tl_ledger::Entry]) {
        self.jobs.ledger_mut().apply(tx, entries).expect("balanced entries");
    }
    fn with_deals<R>(&mut self, f: impl FnOnce(&mut Deals, &mut Jobs<S>, &Streets) -> R) -> Option<R> {
        let near = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, doors: &self.doors };
        let town = Streets { near, stations: &self.stations, work: &self.work };
        let deals = self.deals.as_mut()?;
        let r = f(deals, &mut self.jobs, &town);
        for (to, news) in deals.take_out() {
            self.send(to, ToClient::Event(GameEvent::Deal(news)));
        }
        Some(r)
    }
    fn deal(&mut self, who: AccountId, ctx: Ctx, ask: DealAsk) -> Result<(), Refusal> {
        if self.deals.is_none() {
            return Err(Refusal::Invalid);
        }
        // Money moves only while crates and books agree.
        if self.crates_lost {
            return Err(Refusal::Busy);
        }
        if Deals::saves(&ask) {
            self.job_call(who)?;
        }
        let done = self.with_deals(|d, jobs, town| d.ask(jobs, town, ctx, who, ask)).unwrap_or(Err(Refusal::Invalid.into()));
        done.map_err(|e| refusal("deal", e))
    }

    pub fn tick(&self) -> Tick {
        self.tick
    }
    pub fn crates(&self) -> &Work {
        &self.work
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
        let saved = saved.and_then(|b| match serde_json::from_slice::<SavedShip>(b) {
            // One left at an outpost, in a world without them, goes back to a pad.
            Ok(s) => s.restore(spec).filter(|state| self.is_there(state.pose.frame)).map(|state| (s, state)),
            Err(e) => {
                log("saved ship unreadable, putting it back on a pad", e);
                None
            }
        });
        let (saved, state) = saved.map_or((None, None), |(s, state)| (Some(s), Some(state)));
        let mut state = state.unwrap_or_else(|| {
            let spot = self.stand_on(0, item, spec).unwrap_or_else(|| self.outside(self.ships.len()));
            ShipState::new(spot, spec)
        });
        // The books say which port a ship belongs to, so that one killed on its way out still
        // counts as leaving, and one killed on its way down as landing.
        let site = self.jobs.ledger().holder(item).map(|h| h.place.clone());
        let mut at = self.stations.iter().position(|s| site == Some(tl_ledger::Place::Site(s.site.into())));
        let pad = self.stations.iter().enumerate().find_map(|(i, s)| Some((i, s.pad_under(&self.world, &state.pose, self.tick)?)));
        if saved.is_none() {
            at = at.or(pad.map(|p| p.0));
        }
        let parked = pad.filter(|p| at == Some(p.0));
        if let Some((i, pad)) = parked {
            self.stations[i].park(item, pad);
        }
        // Still cleared, and the autopilot still knows where to put it.
        if let Some((station, pad)) = saved.as_ref().and_then(|s| s.pad).filter(|_| parked.is_none()) {
            let frame = state.pose.frame;
            if let Some(st) = self.stations.iter_mut().find(|s| s.id == station) {
                if st.tower.keep(item, pad, self.now) && frame == st.target_frame() {
                    state.landing = st.target(pad);
                }
            }
        }
        let was = Was { down: parked.is_some(), ..Was::default() };
        let set = PilotInput { mode: state.visible.mode, gear_down: state.visible.gear > 0.5, ..PilotInput::default() };
        let levers = saved.as_ref().and_then(SavedShip::levers).unwrap_or(set);
        let id = self.new_id();
        self.ships.insert(
            id,
            Ship { item, owner, model, state, levers, at, was, doors: CabinDoors::default(), excused: saved.is_some(), waiting: None },
        );
        Ok(())
    }

    /// Standing on a pad of a station that no other ship is on or has been promised.
    fn stand_on(&self, station: usize, item: ItemId, spec: &ShipSpec) -> Option<Pose> {
        let st = &self.stations[station];
        let others = || self.ships.values().filter(|s| s.item != item);
        let mut taken: HashSet<u16> = others().filter_map(|s| st.pad_under(&self.world, &s.state.pose, self.tick)).collect();
        taken.extend(others().filter_map(|s| st.tower.pad(s.item)));
        let own = st.tower.pad(item).filter(|p| !taken.contains(p));
        let p = own.map(|p| st.pads[usize::from(p)]).or_else(|| st.free_pad(|p| taken.contains(&p)))?;
        Some(Pose { pos: p.pos + p.up() * spec.standing_height(), ..p })
    }

    /// Every hangar at home is full: wait outside, out of each other's way.
    fn outside(&self, n: usize) -> Pose {
        let n = n as f64;
        let pos = DVec3::new(60.0 * (n % 8.0) - 210.0, 60.0 * (n / 8.0).floor(), 700.0);
        Pose { frame: FrameId::Body(self.stations[0].id), pos, rot: DQuat::IDENTITY }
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
            let (foot, seat) = match self.remembered(who) {
                Some(found) => found,
                None if self.start == Start::Flat && self.home(first).is_some() => (self.home(first).ok_or(Refusal::Gone)?, None),
                None => {
                    let ship = self.ship(first).map(|(id, _)| id).ok_or(Refusal::Gone)?;
                    let middle = Pose { frame: FrameId::Interior(ship), pos: DVec3::ZERO, rot: DQuat::IDENTITY };
                    (standing(&middle), Some(Seat { ship, name: PILOT.into() }))
                }
            };
            let person = Person { id, name: name.into(), foot, seat: None, gone: None, known: Vec::new(), job_calls: Vec::new(), fell_from: None };
            self.people.insert(who, person);
            if let Some(seat) = seat {
                // Taken by someone else: stay standing beside it.
                let _ = self.sit(who, seat.ship, &seat.name);
            }
        }
        let you = self.people[&who].id;
        self.send(who, ToClient::Welcome { you, tick: self.tick, previews: self.previews.clone() });
        self.sight = self.list();
        self.look_around(who);
        self.send(who, ToClient::Event(self.jobs.screen(who)));
        if self.deals.is_some() {
            self.send(who, ToClient::Event(GameEvent::Deal(DealNews::Open)));
        }
        self.repeat_clearance(who);
        self.pass_on_notices();
        Ok(you)
    }

    /// Standing in a free spot of the flat beside a ship's hangar, if that is where the ship is.
    fn home(&self, ship: ItemId) -> Option<FootState> {
        let (_, s) = self.ship(ship)?;
        let pad = self.stations[0].pad_under(&self.world, &s.pose, self.tick)?;
        let built = scene().get(usize::from(pad)).filter(|b| b.pose.frame == s.pose.frame)?;
        let free = |at: &Pose| !self.people.values().any(|p| p.foot.frame == at.frame && p.foot.pos.distance(at.pos) < 1.0);
        let spots = (1..=4).filter_map(|i| built.place.spawn(&format!("flat_{i}"))).map(|p| built.out(p.at, p.rot()));
        spots.clone().find(free).or_else(|| spots.clone().next()).map(|p| standing(&p))
    }

    /// Whether a saved place is still in the world. Outposts can be switched off again.
    fn is_there(&self, frame: FrameId) -> bool {
        !matches!(frame, FrameId::Body(id) if self.world.body(id).is_none())
    }

    /// Where someone was when they left or the server stopped, if that place is still there.
    fn remembered(&mut self, who: AccountId) -> Option<(FootState, Option<Seat>)> {
        let rows = self.jobs.ledger_mut().records(KIND_PERSON).map_err(|e| log("reading where people were", e)).ok()?;
        let (_, row) = rows.into_iter().find(|(k, _)| *k == person_key(who))?;
        let saved: SavedPerson = serde_json::from_slice(&row).map_err(|e| log("saved person unreadable", e)).ok()?;
        let sound = saved.pose.pos.is_finite() && saved.pose.rot.is_finite() && saved.pose.rot.length_squared() > 0.5;
        let ship = saved.aboard.and_then(|item| self.ship(item)).map(|(id, _)| id);
        let frame = match (saved.pose.frame, ship) {
            (FrameId::Interior(_), ship) => FrameId::Interior(ship?),
            (frame, _) => frame,
        };
        let pose = Pose { frame, pos: saved.pose.pos, rot: saved.pose.rot.normalize() };
        (sound && self.is_there(frame)).then(|| (standing(&pose), ship.zip(saved.seat).map(|(ship, name)| Seat { ship, name })))
    }

    fn person_record(&self, who: AccountId) -> Option<RecordChange> {
        let p = self.people.get(&who)?;
        let aboard = if let FrameId::Interior(ship) = p.foot.frame { self.ships.get(&ship).map(|s| s.item) } else { None };
        let saved = SavedPerson { pose: p.pose(), aboard, seat: p.seat.as_ref().map(|s| s.name.clone()) };
        Some(RecordChange::put(KIND_PERSON, person_key(who), serde_json::to_vec(&saved).expect("finite numbers")))
    }

    /// Someone who dropped out on the way in has to hear again which pad is theirs.
    fn repeat_clearance(&mut self, who: AccountId) {
        let Some(FrameId::Interior(ship)) = self.people.get(&who).map(|p| p.foot.frame) else { return };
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
            p.gone = Some(Tick(self.tick.0 + LINGER));
        }
    }

    /// They chose to go, so their place is free for a friend after a few seconds.
    pub fn quit(&mut self, who: AccountId) {
        if let Some(p) = self.people.get_mut(&who) {
            p.gone = Some(Tick(self.tick.0 + GOODBYE));
        }
    }

    fn send(&mut self, to: AccountId, msg: ToClient) {
        if self.people.get(&to).is_some_and(|p| p.gone.is_none()) {
            self.out.push((to, msg));
        }
    }

    /// To everyone who has been told about `about`.
    fn send_seen(&mut self, about: EntityId, event: GameEvent) {
        let to: Vec<_> = self.people.iter().filter(|(_, p)| p.known.binary_search(&about).is_ok()).map(|(a, _)| *a).collect();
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
            Action::PlotBurn { to } => self.plot(who, to),
            Action::Interact { target, point } if point.starts_with("seat_") => self.take_seat(who, target, &point),
            Action::LeaveSeat => self.leave_seat(who),
            Action::ListJobs => {
                self.send(who, ToClient::Event(self.jobs.screen(who)));
                Ok(())
            }
            Action::AcceptJob { offer } => self.job_call(who).and_then(|()| done("accept", self.jobs.accept(ctx, who, offer, 1, &[]))),
            Action::AbandonJob { job } => self.job_call(who).and_then(|()| done("abandon", self.jobs.abandon(ctx, who, job))),
            Action::HailTower { station } => self.hail(who, station),
            Action::Deal(ask) => self.deal(who, ctx, ask),
            Action::Say { channel, text } => self.say(who, channel, text.trim()),
            Action::Interact { target, point } if self.ships.contains_key(&target) => {
                self.use_ship_door(who, target, &point)
            }
            Action::Interact { target, point } => self.use_point(who, target, &point),
            Action::PickUp { .. } | Action::Place { .. } if self.crates_lost => Err(Refusal::Busy),
            Action::PickUp { item } => self.with_crates(|w, jobs, near, _| w.pick_up(jobs, near, ctx, who, item)).map_err(|e| refusal("pick up", e)),
            Action::Place { pose, strap } => {
                self.with_crates(|w, jobs, near, _| w.place(jobs, near, ctx, who, pose, strap)).map_err(|e| refusal("place", e))
            }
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
        if person.foot.frame != FrameId::Interior(ship) {
            return Err(Refusal::TooFar);
        }
        let place = self.cabin(ship).and_then(|c| c.seat(name)).ok_or(Refusal::Invalid)?.pos;
        if !Cabin::in_reach(person.foot.pos, place) {
            return Err(Refusal::TooFar);
        }
        if self.work.carried_by(who).is_some() {
            return Err(Refusal::Busy);
        }
        self.sit(who, ship, name)
    }

    fn sit(&mut self, who: AccountId, ship: EntityId, name: &str) -> Result<(), Refusal> {
        let seat = Seat { ship, name: name.into() };
        let Some(s) = self.ships.get(&ship) else { return Err(Refusal::Gone) };
        let item = s.item;
        let pose = cabin(&s.model).and_then(|c| seat_pose(c, name, ship)).ok_or(Refusal::Invalid)?;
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
        tl_foot::sit(&mut p.foot, pose);
        p.seat = Some(seat);
        let id = p.id;
        self.send_seen(id, GameEvent::Seated { who: id, ship, seat: name.into() });
        if name == PILOT {
            self.report(Fact::Sat { who, ship: item });
        }
        Ok(())
    }

    fn leave_seat(&mut self, who: AccountId) -> Result<(), Refusal> {
        let p = self.people.get(&who).ok_or(Refusal::Gone)?;
        let id = p.id;
        let seat = p.seat.clone().ok_or(Refusal::Invalid)?;
        let mut foot = p.foot;
        if !tl_sim::leave_seat(&mut foot, &self.around()) {
            return Err(Refusal::NoSpace);
        }
        let p = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        (p.foot, p.seat) = (foot, None);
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

    fn plot(&mut self, who: AccountId, to: Option<u16>) -> Result<(), Refusal> {
        let ship = self.flying(who).ok_or(Refusal::NotAllowed)?;
        let s = self.ships.get_mut(&ship).ok_or(Refusal::Gone)?;
        let Some(to) = to else {
            clear_burn(&mut s.state);
            return Ok(());
        };
        if s.state.burn.is_some_and(|b| b.elapsed.is_some()) {
            return Err(Refusal::Busy); // drop out first
        }
        // Oru has one port, so that is where people going there want to be.
        let to = if to == body::ORU { body::VANTRY } else { to };
        plot_burn(&self.world, &mut s.state, &self.specs[&s.model], to, self.tick).map_err(|e| match e {
            PlotError::TooClose => Refusal::Invalid,
            PlotError::Blocked(_) => Refusal::NoSpace,
            PlotError::NotEnoughFuel => Refusal::NotAllowed,
        })
    }
    fn hail(&mut self, who: AccountId, station: u16) -> Result<(), Refusal> {
        let i = self.stations.iter().position(|s| s.id == station).ok_or(Refusal::Invalid)?;
        let flying = self.flying(who);
        // A wreck needs a tow, wherever it is and whichever port is asked.
        let wreck = |id: &EntityId| self.ships[id].state.hull <= 0.0;
        if let Some(id) = flying.filter(wreck).or_else(|| self.own_ships(who).find(|id| flying.is_none() && wreck(id))) {
            return self.tow(who, id);
        }
        let ship = flying.ok_or(Refusal::NotAllowed)?;
        let item = self.ships[&ship].item;
        let line = self.stations[i].tower.hail(item, self.now);
        self.tower_says(i, ship, line);
        Ok(())
    }

    fn own_ships(&self, who: AccountId) -> impl Iterator<Item = EntityId> + '_ {
        self.ships.iter().filter(move |(_, s)| s.owner == who).map(|(id, _)| *id)
    }

    /// The port nearest to a ship, and how far.
    fn nearest_port(&self, pose: &Pose) -> Option<(usize, f64)> {
        let far = self.stations.iter().enumerate().filter_map(|(i, s)| Some((i, s.nearest(&self.world, pose, self.tick)?.1)));
        far.min_by(|a, b| a.1.total_cmp(&b.1))
    }

    /// Whether a ship may be towed: it is wrecked, has no fuel, or stands still by a port, where it
    /// could be stuck.
    fn needs_tow(&self, id: EntityId) -> bool {
        let s = &self.ships[&id].state;
        if s.hull <= 0.0 || s.fuel <= 0.0 {
            return true;
        }
        let Some((i, far)) = self.nearest_port(&s.pose) else { return false };
        let slow = self.world.change_frame(&s.pose, &s.vel, FrameId::Body(self.stations[i].id), self.tick).is_some_and(|(_, v)| v.linear.length() < STILL);
        far < TOW_STUCK && slow && s.burn.is_none_or(|b| b.elapsed.is_none())
    }

    fn ask_for_tow(&mut self, who: AccountId) -> Result<(), Refusal> {
        let mut own: Vec<_> = self.flying(who).into_iter().chain(self.own_ships(who)).collect();
        own.sort_by_key(|id| self.ships[id].state.hull > 0.0);
        let id = own.iter().copied().find(|id| self.needs_tow(*id)).ok_or(if own.is_empty() { Refusal::Gone } else { Refusal::NotAllowed })?;
        self.tow(who, id)
    }

    /// Puts a ship on a pad at the nearest port, or at home, patched up enough to fly. Everyone and
    /// everything aboard comes along.
    fn tow(&mut self, who: AccountId, id: EntityId) -> Result<(), Refusal> {
        let s = self.ships.get(&id).ok_or(Refusal::Gone)?;
        let (item, model, was_at) = (s.item, s.model.clone(), s.at);
        let spec = &self.specs[&model];
        let near = self.nearest_port(&s.state.pose).filter(|n| n.1 < TOW_NEAR).map(|n| n.0);
        let spot = near.into_iter().chain([0]).find_map(|i| Some((i, self.stand_on(i, item, spec)?)));
        let (station, pose) = spot.unwrap_or_else(|| (0, self.outside(self.ships.keys().position(|k| *k == id).unwrap_or(0))));
        let mut state = ShipState::new(pose, spec);
        // Weight on its legs: only just touching, a light ship would hang there on its thrusters.
        state.pose.pos -= pose.up() * 0.05;
        state.hull = s.state.hull.max(PATCHED);
        state.fuel = s.state.fuel.max(spec.fuel_capacity * TOW_FUEL);
        state.cargo = s.state.cargo;
        let pad = self.stations[station].pad_under(&self.world, &pose, self.tick);

        for st in &mut self.stations {
            st.tower.left(item);
        }
        if let Some(i) = was_at.filter(|i| pad.is_none() || *i != station) {
            self.report(Fact::Left { ship: item, station: self.stations[i].key });
        }
        let s = self.ships.get_mut(&id).expect("just seen");
        s.levers = PilotInput { mode: state.visible.mode, gear_down: true, ..PilotInput::default() };
        s.state = state;
        s.at = pad.map(|_| station);
        s.was.down = pad.is_some();
        (s.excused, s.waiting) = (false, None);
        // Moved first and paid for after: a server that dies between the two costs nobody anything.
        self.record_place(id, pad.map(|_| station));
        if let Err(e) = self.jobs.fine(Ctx::new(TxId(rand::random()), self.now), who, TOW_FEE) {
            log("tow fee", e);
        }
        if let Some(pad) = pad {
            self.stations[station].park(item, pad);
            self.main_door(station, pad, false);
            self.tower_says(station, id, TowerLine::Landed);
            if was_at != Some(station) {
                self.report(Fact::Landed { ship: item, station: self.stations[station].key });
            }
        }
        Ok(())
    }

    /// Ships whose hangar door is now fully open are told to go.
    fn let_out(&mut self) {
        let ready: Vec<_> = self.ships.iter().filter_map(|(id, s)| Some((*id, s.at?, s.waiting?))).filter(|(_, i, pad)| self.door_open(*i, *pad)).collect();
        for (id, station, pad) in ready {
            self.tower_says(station, id, TowerLine::Cleared { pad });
        }
    }

    /// Whether a pad has no hangar door, or one that is fully open.
    fn door_open(&self, station: usize, pad: u16) -> bool {
        let i = usize::from(pad);
        let built = scene().get(i).filter(|b| b.pose.frame == FrameId::Body(self.stations[station].id));
        built.is_none_or(|b| b.place.point(MAIN_DOOR).is_none_or(|p| b.place.leaves(p).all(|l| self.doors.0[i].open(&l.name) >= 1.0)))
    }

    fn tower_says(&mut self, station: usize, ship: EntityId, line: TowerLine) {
        let (id, key) = (self.stations[station].id, self.stations[station].key);
        let Some(s) = self.ships.get_mut(&ship) else { return };
        let item = s.item;
        if let TowerLine::Cleared { pad } = line {
            self.main_door(station, pad, true);
            let shut = !self.door_open(station, pad);
            let Some(s) = self.ships.get_mut(&ship) else { return };
            s.waiting = (shut && s.at == Some(station)).then_some(pad);
            if s.waiting.is_some() {
                return; // `let_out` tells them when the way is clear
            }
            // A ship already standing here is cleared to go, not to land.
            if s.at != Some(station) {
                // Far away in another frame there is no use for it yet: hail again when closer.
                let target = self.stations[station].target(pad);
                s.state.landing = target.filter(|_| s.state.pose.frame == self.stations[station].target_frame());
            }
            self.report(Fact::Cleared { ship: item, station: key });
        }
        let crew: Vec<_> = self.people.iter().filter(|(_, p)| p.foot.frame == FrameId::Interior(ship)).map(|(a, _)| *a).collect();
        for who in crew {
            self.send(who, ToClient::Event(GameEvent::Tower { station: id, line }));
        }
    }

    fn say(&mut self, who: AccountId, channel: Channel, text: &str) -> Result<(), Refusal> {
        if text.trim().eq_ignore_ascii_case(TOW_WORD) {
            return self.ask_for_tow(who);
        }
        let me = &self.people[&who];
        let (id, here) = (me.id, self.in_system(&me.pose()));
        let to: Vec<_> = match channel {
            Channel::Nearby => self.people.iter().filter(|(_, p)| self.in_system(&p.pose()).distance(here) < HEAR).map(|(a, _)| *a).collect(),
            Channel::Radio(_) => self.people.keys().copied().collect(),
            Channel::Party => return Err(Refusal::Invalid),
        };
        for a in to {
            self.send(a, ToClient::Event(GameEvent::Said { who: id, channel, text: text.into() }));
        }
        Ok(())
    }

    // Ship doors

    fn cabin(&self, ship: EntityId) -> Option<&'static Cabin> {
        cabin(&self.ships.get(&ship)?.model)
    }

    /// Where a person is in a ship's own axes, inside it or out.
    fn aboard(&self, pose: &Pose, id: EntityId, ship: &Ship) -> Option<DVec3> {
        if pose.frame == FrameId::Interior(id) {
            return Some(pose.pos);
        }
        let to = ship.state.pose;
        let (p, _) = self.world.change_frame(pose, &Velocity::default(), to.frame, self.tick)?;
        Some(to.rot.inverse() * (p.pos - to.pos))
    }

    fn use_ship_door(&mut self, who: AccountId, id: EntityId, name: &str) -> Result<(), Refusal> {
        let me = &self.people[&who];
        let ship = &self.ships[&id];
        let door = cabin(&ship.model).and_then(|c| c.door(name)).ok_or(Refusal::Invalid)?;
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        let at = self.aboard(&me.pose(), id, ship).ok_or(Refusal::TooFar)?;
        // From the ground, the foot of the ramp is well below and beyond the sill.
        let outside = door.is_outer() && at.y < door.pos.y && DVec3 { y: door.pos.y, ..at }.distance(door.pos) < RAMP;
        if !outside && !Cabin::in_reach(at, door.pos) {
            return Err(Refusal::TooFar);
        }
        let open = ship.doors.heading(name) == 0.0;
        if open && door.is_outer() && !ship.state.on_ground() {
            return Err(Refusal::NotAllowed);
        }
        self.ships.get_mut(&id).ok_or(Refusal::Gone)?.doors.set(name, open);
        self.tell_ship_doors(id, vec![name.to_owned()]);
        Ok(())
    }

    fn tell_ship_doors(&mut self, target: EntityId, names: Vec<String>) {
        for point in names {
            let open = self.ships[&target].doors.heading(&point) as f32;
            self.send_seen(target, GameEvent::PointChanged { target, point, open });
        }
    }

    fn move_ship_doors(&mut self) {
        let ids: Vec<_> =
            self.ships.iter().filter(|(_, s)| s.doors.not_shut().next().is_some()).map(|(id, _)| *id).collect();
        for id in ids {
            let s = &self.ships[&id];
            let Some(cabin) = cabin(&s.model) else {
                continue;
            };
            let mut doors = s.doors.clone();
            let mut told = Vec::new();
            if !s.state.on_ground() {
                // Taking off shuts whatever leads outside.
                for d in cabin.doors.iter().filter(|d| d.is_outer() && s.doors.heading(&d.name) > 0.0) {
                    doors.set(&d.name, false);
                    told.push(d.name.clone());
                }
            }
            let people: Vec<DVec3> = self.people.values().filter_map(|p| self.aboard(&p.pose(), id, s)).collect();
            told.extend(doors.step(cabin, TICK_DT, |b| people.iter().any(|p| person_in_way(b, *p))));
            self.ships.get_mut(&id).expect("just seen").doors = doors;
            self.tell_ship_doors(id, told);
        }
    }

    // Buildings

    fn use_point(&mut self, who: AccountId, target: EntityId, name: &str) -> Result<(), Refusal> {
        let i = self.buildings.iter().position(|b| *b == target).ok_or(Refusal::Invalid)?;
        let (built, me) = (&scene()[i], &self.people[&who]);
        let point = built.place.point(name).filter(|p| p.moves()).ok_or(Refusal::Invalid)?;
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        let here = self.inside(built, &me.pose()).ok_or(Refusal::TooFar)?;
        // Riders reach the lift's own controls wherever it is.
        let riding = point.kind == "lift"
            && self.doors.0[i].parts(&built.place, point).any(|b| b.top(here.x, here.z).is_some_and(|y| (-SLACK..2.0).contains(&(here.y - y))));
        if !riding && here.distance(point.at) > point.radius + SLACK {
            return Err(Refusal::TooFar);
        }
        let told = self.doors.0[i].use_point(&built.place, name);
        self.tell_points(i, told);
        Ok(())
    }

    /// Where a pose is in a building's own axes.
    fn inside(&self, built: &Built, pose: &Pose) -> Option<DVec3> {
        let (p, _) = self.world.change_frame(pose, &Velocity::default(), built.pose.frame, self.tick)?;
        Some(built.pose.rot.inverse() * (p.pos - built.pose.pos))
    }

    fn tell_points(&mut self, building: usize, names: Vec<String>) {
        let target = self.buildings[building];
        for point in names {
            let open = self.doors.0[building].heading(&point) as f32;
            self.send_seen(target, GameEvent::PointChanged { target, point, open });
        }
    }

    fn move_doors(&mut self) {
        for (i, built) in scene().iter().enumerate() {
            if self.doors.0[i].at_rest() {
                continue;
            }
            let people: Vec<DVec3> = self.people.values().filter_map(|p| self.inside(built, &p.pose())).collect();
            let blocked = |b: &Block| self.in_way(built, b, &people);
            let mut doors = self.doors.0[i].clone();
            let told = doors.step(&built.place, TICK_DT, blocked);
            self.doors.0[i] = doors;
            self.tell_points(i, told);
        }
    }

    fn in_way(&self, built: &Built, b: &Block, people: &[DVec3]) -> bool {
        people.iter().any(|p| person_in_way(b, *p))
            || self.ships.values().any(|s| ship_in_way(&self.world, built, b, &s.state.pose, &self.specs[&s.model], self.tick))
    }

    /// Doors are not saved and load shut. Any that would shut on a ship load open, and so does the
    /// main door of a hangar with a ship in the air in or near it.
    fn free_caught_ships(&mut self) {
        for (i, built) in scene().iter().enumerate() {
            let caught: Vec<_> = built.place.points.iter().filter(|p| p.moves() && self.doors.0[i].parts(&built.place, p).any(|b| self.in_way(built, &b, &[]))).collect();
            for p in caught {
                self.doors.0[i].put(&built.place, &p.name, true);
            }
            let Some(st) = self.stations.iter().find(|s| built.pose.frame == FrameId::Body(s.id)) else { continue };
            let in_air = self.ships.values().any(|s| {
                let Some((pad, far)) = st.nearest(&self.world, &s.state.pose, self.tick) else { return false };
                let Some((here, _)) = self.world.change_frame(&s.state.pose, &Velocity::default(), built.pose.frame, self.tick) else { return false };
                let floor = st.pads[usize::from(pad)];
                let height = (here.pos - floor.pos).dot(floor.up()) - self.specs[&s.model].standing_height();
                usize::from(pad) == i && far < CLEAR && height > 0.3
            });
            if in_air && built.place.point(MAIN_DOOR).is_some() {
                self.doors.0[i].put(&built.place, MAIN_DOOR, true);
            }
        }
    }

    /// The tower works the main door of a home hangar, whose pads are the first buildings in
    /// `scene()`, in order.
    fn main_door(&mut self, station: usize, pad: u16, open: bool) {
        let i = usize::from(pad);
        let Some(built) = scene().get(i).filter(|b| b.pose.frame == FrameId::Body(self.stations[station].id)) else { return };
        let told = self.doors.0[i].set(&built.place, MAIN_DOOR, open);
        self.tell_points(i, told);
    }

    /// Once a hangar's ship is well clear and no other is on its way in.
    fn shut_empty_hangars(&mut self) {
        for i in 0..self.stations.len() {
            for pad in 0..self.stations[i].pads.len() as u16 {
                let st = &self.stations[i];
                let near = |s: &Ship| st.nearest(&self.world, &s.state.pose, self.tick).is_some_and(|(p, far)| p == pad && far < CLEAR);
                if !self.ships.values().any(|s| near(s) || st.tower.pad(s.item) == Some(pad)) {
                    self.main_door(i, pad, false);
                }
            }
        }
    }

    /// Insurance: nothing should push anyone out through the hull, but in flight nobody could get
    /// back in by themselves.
    fn bring_in_the_lost(&mut self) {
        let around = self.around();
        let mut back = Vec::new();
        for (who, p) in &self.people {
            let Some((ship, since)) = p.fell_from.filter(|(_, since)| since.0 + 2 * SECOND <= self.tick.0) else { continue };
            let mut foot = p.foot;
            if bring_in(&mut foot, ship, &around) {
                log("brought back someone who left a ship in flight at tick", since.0);
                back.push((*who, foot));
            }
        }
        for (who, foot) in back {
            let Some(p) = self.people.get_mut(&who) else { continue };
            (p.foot, p.fell_from) = (foot, None);
        }
    }

    /// Puts someone somewhere, on their feet. For tests and moderators' tools.
    pub fn move_person(&mut self, who: AccountId, pose: Pose) {
        let _ = self.leave_seat(who);
        if let Some(p) = self.people.get_mut(&who) {
            p.seat = None;
            p.foot = standing(&pose);
        }
    }

    // Jobs

    fn report(&mut self, fact: Fact<'_>) {
        if let Err(e) = self.jobs.report(fact) {
            log("job progress", e);
        }
    }

    fn pass_on_notices(&mut self) {
        // These hold the new balance, so they go after the news of what was paid.
        let mut screens = std::collections::BTreeSet::new();
        for n in self.jobs.take_notices() {
            match self.with_crates(|w, jobs, near, next_id| w.notice(&n, jobs, near, next_id)) {
                Ok(Some((about, event))) => self.send_seen(about, event),
                Ok(None) => {}
                Err(e) => {
                    log("crates", e);
                    self.crates_lost = true;
                    self.find_crates();
                }
            }
            let (to, event) = match n {
                Notice::JobChanged { to, job, stage } => (to, GameEvent::JobChanged { job, stage, done: false }),
                Notice::JobClosed { to, job, stage, how } => {
                    screens.insert(to);
                    (to, GameEvent::JobChanged { job, stage, done: how == Closed::Paid })
                }
                Notice::Paid { to, amount, balance } => (to, GameEvent::Paid { amount, balance }),
                Notice::Say { to, line } => (to, GameEvent::Guide { line }),
                Notice::Reloaded => {
                    screens.extend(self.people.keys());
                    continue;
                }
                // Props are for jobs that are still switched off.
                Notice::Setup { .. } | Notice::CrateAppeared { .. } | Notice::CrateGone { .. } | Notice::CrateMoved { .. } | Notice::CrateDamaged { .. } => continue,
            };
            self.send(to, ToClient::Event(event));
        }
        for who in screens {
            self.send(who, ToClient::Event(self.jobs.screen(who)));
        }
    }

    fn find_crates(&mut self) {
        if self.crates_lost {
            match self.with_crates(|w, jobs, near, next_id| w.reload(jobs, near, next_id)) {
                Ok(()) => self.crates_lost = false,
                Err(e) => log("reading crates again", e),
            }
        }
    }

    // Time

    /// Moves the world on by one tick. `input` gives each connected player's controls.
    pub fn step(&mut self, mut input: impl FnMut(AccountId, Tick) -> Control) {
        self.tick.0 += 1;
        let tick = self.tick;
        let expired: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_some_and(|until| until < tick)).map(|(a, _)| *a).collect();
        for who in expired {
            let records = self.person_record(who).into_iter().collect();
            if let Err(e) = self.jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records }) {
                log("saving where someone was", e);
            }
            let _ = self.leave_seat(who);
            let ctx = Ctx::new(TxId(rand::random()), self.now);
            // Their body waits if the crate they hold cannot be saved yet.
            match self.with_crates(|w, jobs, near, _| w.let_go(jobs, near, ctx, who)) {
                Ok(()) => {
                    self.with_deals(|d, _, _| d.left(who));
                    self.people.remove(&who);
                }
                Err(e) => log("letting go of a crate", e),
            }
        }
        let online: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| *a).collect();
        let mut flown = HashSet::new();
        let mut walks = HashMap::new();
        for who in online {
            // Always taken, so that late inputs are cleared whatever the player is doing.
            let control = input(who, tick);
            match (self.flying(who), control) {
                (Some(ship), Control::Pilot(p)) => {
                    if let Some(s) = self.ships.get_mut(&ship) {
                        s.levers = p;
                        flown.insert(ship);
                    }
                }
                (None, Control::Foot(f)) => drop(walks.insert(who, f)),
                _ => {}
            }
        }
        let mut knocks = Vec::new();
        for (id, s) in &mut self.ships {
            if !flown.contains(id) {
                s.levers = coasting(&s.levers);
            }
            let (vel, hull) = (s.state.vel.linear, s.state.hull);
            step_ship(&mut s.state, &s.levers, &self.specs[&s.model], &self.world, &self.doors, tick);
            // Landings are felt on touching down.
            if s.state.hull < hull && !s.state.on_ground() {
                knocks.push((*id, vel.distance(s.state.vel.linear)));
            }
        }
        for (id, speed) in knocks {
            self.jolt(id, speed);
        }
        self.move_doors();
        self.move_ship_doors();
        self.move_people(&walks);
        let ids: Vec<_> = self.ships.keys().copied().collect();
        for id in ids {
            self.watch_ship(id);
        }
        self.let_out();
        if tick.0.is_multiple_of(SECOND) {
            for i in 0..self.stations.len() {
                for (item, line) in self.stations[i].tower.update(self.now) {
                    if let Some((ship, _)) = self.ship(item) {
                        self.tower_says(i, ship, line);
                    }
                }
            }
            self.shut_empty_hangars();
            self.bring_in_the_lost();
            if let Err(e) = self.jobs.update(self.now) {
                log("jobs", e);
            }
            if let Some(Err(e)) = self.with_deals(|d, jobs, town| d.step(jobs, town)) {
                log("the market", e);
            }
        }
        if tick.0.is_multiple_of(SECOND / 2) {
            self.find_crates();
            self.feel_knocks();
            self.weigh_cargo();
            let online: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| *a).collect();
            if let Err(e) = self.with_crates(|w, jobs, near, _| w.watch(jobs, near, online)) {
                log("reaching a place", e);
            }
        }
        self.sight = self.list();
        // Spread out, so that players do not all look round on the same tick.
        let looking: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none() && (p.id.0 + tick.0).is_multiple_of(sight::LOOK)).map(|(a, _)| *a).collect();
        for who in looking {
            self.look_around(who);
        }
        self.pass_on_notices();
        if tick.0.is_multiple_of(SAVE_EVERY) && !self.people.is_empty() {
            self.save();
        }
    }

    fn move_people(&mut self, walks: &HashMap<AccountId, FootInput>) {
        let around = self.around();
        let moved: Vec<_> = self
            .people
            .iter()
            .map(|(who, p)| {
                let mut foot = p.foot;
                // The view turns by the change in these, so someone who is not there keeps theirs.
                let still = FootInput { yaw: foot.last_input_yaw, pitch: foot.last_input_pitch, ..Default::default() };
                step_person(&mut foot, walks.get(who).unwrap_or(&still), &around);
                (*who, foot)
            })
            .collect();
        for (who, foot) in moved {
            let held = self.work.carried_by(who).and_then(|id| Some((id, self.work.get(id)?)));
            let mass = held.and_then(|(_, c)| self.jobs.content().goods.get(&c.good)).map_or(0.0, |g| g.crate_mass_kg);
            let held = held.map(|(id, _)| id);
            let Some(p) = self.people.get_mut(&who) else { continue };
            match (p.foot.frame, foot.frame) {
                (_, FrameId::Interior(_)) => p.fell_from = None,
                (FrameId::Interior(ship), _) if self.ships.get(&ship).is_some_and(|s| !s.state.on_ground()) => p.fell_from = Some((ship, self.tick)),
                _ => {}
            }
            p.foot = foot;
            if p.foot.carrying != held {
                match held {
                    Some(id) => tl_foot::pick_up(&mut p.foot, id, mass),
                    None => drop(tl_foot::put_down(&mut p.foot)),
                }
            }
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
        let (at, speed) = (s.at, s.state.telemetry.touchdown);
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
                let s = self.ships.get_mut(&id).expect("just seen");
                s.at = None;
                // Gone before the door was fully open: it was still given leave.
                if s.waiting.take().is_some() {
                    self.report(Fact::Cleared { ship: item, station: self.stations[i].key });
                }
                self.stations[i].tower.left(item);
                self.report(Fact::Left { ship: item, station: self.stations[i].key });
                self.record_place(id, None);
            }
        }
        if touched {
            self.jolt(id, speed);
            let on = |s: &Station| s.pad_under(&self.world, &pose, self.tick);
            if let Some((i, pad)) = self.stations.iter().enumerate().find_map(|(i, s)| Some((i, on(s)?))) {
                self.touch_down(id, i, pad);
            }
        }
    }

    fn jolt(&mut self, ship: EntityId, speed: f64) {
        let hardest = self.knocks.entry(ship).or_default();
        *hardest = hardest.max(speed);
    }

    /// Each knock that hurts a crate is a save, so they are gathered up.
    fn feel_knocks(&mut self) {
        for (ship, speed) in std::mem::take(&mut self.knocks) {
            if let Err(e) = self.with_crates(|w, jobs, _, _| w.jolt(jobs, ship, speed)) {
                log("damage to crates", e);
            }
        }
    }

    /// Ships fly heavier with crates in the hold.
    fn weigh_cargo(&mut self) {
        let mut loads: BTreeMap<EntityId, Load> = BTreeMap::new();
        for (_, c) in self.work.crates().filter(|(_, c)| c.held.is_none()) {
            let FrameId::Interior(ship) = c.pose.frame else { continue };
            let Some(good) = self.jobs.content().goods.get(&c.good) else { continue };
            let load = loads.entry(ship).or_default();
            load.mass += good.crate_mass_kg;
            load.at += c.pose.pos * good.crate_mass_kg;
        }
        for (id, s) in &mut self.ships {
            let load = loads.get(id).copied().unwrap_or_default();
            s.state.cargo = Load { mass: load.mass, at: load.at / load.mass.max(1.0) };
        }
    }

    fn touch_down(&mut self, id: EntityId, station: usize, pad: u16) {
        let s = self.ships.get_mut(&id).expect("caller has just seen it");
        let (item, owner, back) = (s.item, s.owner, s.at == Some(station));
        let excused = std::mem::take(&mut s.excused);
        s.at = Some(station);
        s.state.landing = None;
        let verdict = self.stations[station].tower.landed(item, pad);
        if back {
            return; // a hop on the same pad, perhaps on its way out: the door stays as it is
        }
        self.main_door(station, pad, false);
        if verdict == Landing::Unauthorised && !excused {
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
        ctx.records.push(self.ship_record(s));
        let site = station.map(|i| self.stations[i].site);
        if let Err(e) = self.jobs.move_ship(ctx, s.item, site) {
            log("saving a ship's place", e);
        }
    }

    fn ship_record(&self, s: &Ship) -> RecordChange {
        let elsewhere = self.stations.iter().enumerate().filter(|(i, _)| s.at != Some(*i));
        let pad = elsewhere.map(|(_, st)| st).find_map(|st| Some((st.id, st.tower.pad(s.item)?)));
        let saved = SavedShip::of(&s.state, &s.levers, pad);
        RecordChange::put(KIND_SHIP, key(s.item), serde_json::to_vec(&saved).expect("finite numbers"))
    }

    /// Saves the time and every ship. Called every few seconds and before stopping.
    pub fn save(&mut self) {
        let mut records: Vec<_> = self.ships.values().map(|s| self.ship_record(s)).collect();
        records.extend(self.people.keys().filter_map(|who| self.person_record(*who)));
        records.extend(self.with_crates(|w, _, near, _| w.records(near)));
        records.push(RecordChange::put(KIND_WORLD, KEY_TICK, serde_json::to_vec(&self.tick.0).expect("a number")));
        let batch = Batch { tx: TxId(rand::random()), entries: Vec::new(), records };
        if let Err(e) = self.jobs.ledger_mut().commit(batch) {
            log("saving", e);
        }
    }

    // Seeing

    fn in_system(&self, pose: &Pose) -> DVec3 {
        self.near().in_system(pose)
    }

    /// Lists everything there is to see, as it is now. A new kind of thing is added here, with
    /// its `Spawn` in `look_around`; [`Sight`] does the rest.
    fn list(&self) -> Sight {
        let mut all = Sight::default();
        for (id, b) in self.buildings.iter().zip(scene()) {
            all.add(Kind::Place, sight::still(*id, b.pose));
        }
        for (id, s) in &self.ships {
            let mut ajar = s.doors.not_shut().peekable();
            let open = ajar.peek().is_some() && cabin(&s.model).is_none_or(|c| ajar.any(|(n, _)| c.door(n).is_some_and(|d| d.is_outer())));
            all.add(Kind::Ship { open }, EntityState { id: *id, pose: s.state.pose, vel: s.state.vel, ship: Some(s.state.visible), person: None });
        }
        let held: HashMap<AccountId, EntityId> = self.work.crates().filter_map(|(id, c)| Some((c.held?, id))).collect();
        for (who, p) in &self.people {
            let person = PersonVisible { carrying: held.get(who).copied(), ..p.foot.visible(false) };
            let at_glass = p.seat.as_ref().is_some_and(|s| s.name == PILOT);
            all.add(Kind::Person { at_glass }, EntityState { id: p.id, pose: p.pose(), vel: p.foot.velocity(), ship: None, person: Some(person) });
        }
        for (id, _) in self.work.crates() {
            if let Some(pose) = self.work.pose(id, &self.near()) {
                all.add(Kind::Crate, sight::still(id, pose));
            }
        }
        all.finish(&self.world, &self.doors, self.tick);
        all
    }

    /// Tells a player what has come into view and what has gone. Whatever is not in `known` is
    /// never sent, so [`Sight::look`] is the one place that decides what a player may know.
    fn look_around(&mut self, who: AccountId) {
        let Some(me) = self.people.get_mut(&who) else { return };
        let seen = self.sight.look(me.id, &me.known);
        if seen == me.known {
            return;
        }
        let was = std::mem::replace(&mut me.known, seen);
        let now = &me.known;
        let gone: Vec<_> = was.iter().copied().filter(|id| now.binary_search(id).is_err()).collect();
        let mut new: Vec<_> = now.iter().copied().filter(|id| was.binary_search(id).is_err()).collect();
        self.sight.in_order(&mut new);
        for id in gone {
            self.send(who, ToClient::Despawn { id });
        }
        for id in new {
            if let Some(i) = self.buildings.iter().position(|b| *b == id) {
                let b = &scene()[i];
                self.send(who, ToClient::Spawn { id, item: None, kind: EntityKind::Place { name: b.name.into() }, pose: b.pose });
                let open: Vec<_> = self.doors.0[i].not_shut().map(|(n, h)| (n.to_owned(), h as f32)).collect();
                for (point, open) in open {
                    self.send(who, ToClient::Event(GameEvent::PointChanged { target: id, point, open }));
                }
            } else if let Some(s) = self.ships.get(&id) {
                let kind = EntityKind::Ship { model: s.model.clone() };
                self.send(who, ToClient::Spawn { id, item: Some(s.item), kind, pose: s.state.pose });
                let open: Vec<_> = self.ships[&id].doors.not_shut().map(|(n, h)| (n.to_owned(), h as f32)).collect();
                for (point, open) in open {
                    self.send(who, ToClient::Event(GameEvent::PointChanged { target: id, point, open }));
                }
            } else if let Some(p) = self.people.values().find(|p| p.id == id) {
                let spawn = ToClient::Spawn { id, item: None, kind: EntityKind::Person { name: p.name.clone() }, pose: p.pose() };
                let seat = p.seat.clone();
                self.send(who, spawn);
                if let Some(s) = seat {
                    self.send(who, ToClient::Event(GameEvent::Seated { who: id, ship: s.ship, seat: s.name }));
                }
            } else if let (Some(c), Some(pose)) = (self.work.get(id), self.work.pose(id, &self.near())) {
                let (item, good) = (c.item, c.good.clone());
                self.send(who, ToClient::Spawn { id, item: Some(item), kind: EntityKind::Crate { good }, pose });
            }
        }
    }

    /// What one player sees now, and the exact state of whatever they control. Lists everything
    /// afresh, so with many players [`Host`](crate::host::Host) shares one list instead.
    pub fn snapshot(&self, who: AccountId) -> Option<(Snapshot, Option<Own>)> {
        let (mut snap, own) = self.own_view(who)?;
        let (me, sight) = (self.people.get(&who)?, self.list());
        snap.entities = sight.states(&sight.pick(me.id, &me.known, self.tick)).cloned().collect();
        Some((snap, own))
    }

    /// Everything there is to see as of the last tick.
    pub fn sight(&self) -> &Sight {
        &self.sight
    }

    /// Which of those things go in this player's snapshot, as places in [`Sight::encode`].
    pub fn picked(&self, who: AccountId) -> Vec<usize> {
        self.people.get(&who).map_or(Vec::new(), |me| self.sight.pick(me.id, &me.known, self.tick))
    }

    /// A player's snapshot without the things round them.
    pub fn own_view(&self, who: AccountId) -> Option<(Snapshot, Option<Own>)> {
        let me = self.people.get(&who)?;
        let aboard = me.seat.as_ref().and_then(|s| self.ships.get(&s.ship));
        let own_ship = aboard.map(|s| s.state.own(&self.specs[&s.model]));
        let own = match self.flying(who) {
            Some(id) => Own::Ship { id, state: Box::new(self.ships[&id].state.clone()) },
            None => Own::Person { id: me.id, state: Box::new(me.foot) },
        };
        Some((Snapshot { tick: self.tick, acked_input: Tick(0), entities: Vec::new(), own_ship, own_person: Some(PersonOwn::default()) }, Some(own)))
    }
}

/// Whether someone standing at `feet` is where a box is.
fn person_in_way(b: &Block, feet: DVec3) -> bool {
    [GIRTH + 0.05, 1.3].into_iter().any(|up| match b.nearest(feet + DVec3::Y * up) {
        Nearest::Outside(p) => p.distance(feet + DVec3::Y * up) < GIRTH,
        Nearest::Inside { .. } => true,
    })
}

fn person_key(who: AccountId) -> String {
    format!("{:016x}", who.0)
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
