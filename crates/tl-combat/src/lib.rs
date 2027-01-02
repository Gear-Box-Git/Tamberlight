//! Ships fighting ships: whose hands are on which guns, shots and missiles in flight, what they hit,
//! computer-run raiders, and repair at a dock. No engine, no network and no money in here.
//!
//! The rules of a ship's insides are `tl-systems`; how it flies is `tl-flight`. The server owns one
//! [`Combat`] in every game, and each tick:
//! 1. gives it people's controls with [`Combat::control`];
//! 2. calls [`Combat::before_flight`] and [`Combat::after_flight`] round each player ship's own step;
//! 3. calls [`Combat::step`], which does everything else, computer-run ships included;
//! 4. sends on what [`Combat::take_out`] gives, and acts on [`Combat::take_happened`].
//!
//! What crosses the network is [`Ask`] and [`Tell`], as bytes inside `tl_core`'s two `Combat`
//! messages, so this crate can change them alone.

mod crew;
mod hired;
mod lanterns;
mod police;
mod prize;
mod dock;
mod raiders;
mod shots;
mod space;
pub mod trial;
mod wire;

pub use dock::{resale, Bill};
pub use prize::{goods_carried, Prize};
pub use police::{Patrol, Quarry};
pub use shots::time_to_meet;
pub use raiders::{raider_models, Lair, RaiderData};
pub use wire::{decode, decode_all, encode, Ask, Contact, Docked, Incoming, Look, Mark, Report, Side, Struck, Tell, To};

use crate::{raiders::Raiders, shots::{Flying, Round}, space::{Place, Track}};
use glam::DVec3;
use std::collections::{BTreeMap, BTreeSet, HashMap};
use tl_core::{ship::PilotInput, EntityId, FrameId, Tick, TICK_DT, TICK_HZ};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::AllDoors;
use tl_systems::{bots::Crew, guns, spec::Mount, Damage, Event, Hit, HullJob, Job, Outside, Status, Systems, SystemsSpec};
use tl_world::World;

/// Two ships further apart than this cannot meet within a tick, metres.
const FAR: f64 = 3_000.0;
const SECOND: u64 = TICK_HZ as u64;
/// How often a crew hears about its own ship.
const REPORT: u64 = SECOND / 5;
/// Seconds a ship counts as fighting after it last fired or was hit.
const FRESH: f64 = 20.0;
/// Air density people breathe, kg/m³.
const BREATHABLE: f64 = 1.2;

/// Whether the way between two rooms, by name, stands open.
pub type IsOpen<'a> = &'a dyn Fn(&str, &str) -> bool;

/// The air aboard, which people breathe, as the server's doors left it.
#[derive(Clone, Copy)]
pub struct AirNow<'a> {
    /// In a room, by name, 0 to 1.
    pub room: &'a dyn Fn(&str) -> f64,
    /// Outside the hull, the same way. Hangars in space have some.
    pub beyond: f64,
}

/// What the insides have made of a room's air.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RoomAir<'a> {
    pub room: &'a str,
    pub air: f64,
    pub smoke: f64,
    /// Open to the outside by a hole or a vent.
    pub leaks: bool,
}

/// A player's ship, as the server has it this tick.
pub struct ShipNow<'a> {
    pub id: EntityId,
    pub model: &'a str,
    pub name: &'a str,
    pub state: &'a ShipState,
    /// Standing at a port, where it can be mended.
    pub docked: bool,
    /// Seconds of dark left after a Wick crossing: no guns, no shields.
    pub dark: f64,
    /// Which pairs of rooms have an open door between them. `None` if the server does not know.
    pub open: Option<IsOpen<'a>>,
    /// `None` if the server does not keep any: the insides then work it out alone.
    pub air: Option<AirNow<'a>>,
}

/// Somebody inside a player's ship.
#[derive(Clone, Copy, Debug)]
pub struct Aboard<'a> {
    pub who: EntityId,
    pub ship: EntityId,
    /// In the ship's own axes.
    pub at: DVec3,
    pub seat: Option<&'a str>,
    /// Conscious.
    pub able: bool,
}

/// What the rest of the server has to act on.
#[derive(Clone, Debug, PartialEq)]
pub enum Happened {
    /// A raider is out of the fight. `by` lists the ships that did it, most damage first.
    Beaten { ship: EntityId, model: String, bounty: i64, by: Vec<EntityId>, tag: Option<u64> },
    /// A beaten raider has nobody left aboard who can help her, and no player is near. She is gone in a second
    /// unless somebody takes her with [`Combat::hand_over`].
    Adrift { ship: EntityId },
    /// A raider left without being beaten. `bounty` is a smaller one for seeing her off, or 0 if she
    /// was not hurt.
    Away { ship: EntityId, model: String, bounty: i64, by: Vec<EntityId>, tag: Option<u64> },
    /// A freighter got where she was going.
    Arrived { ship: EntityId, tag: Option<u64> },
    /// A freighter is dead in space. If a player did most of it, her crew give up and leave her so.
    /// Otherwise they mend her and go on.
    Stopped { ship: EntityId, tag: Option<u64>, by: Vec<EntityId> },
    /// A freighter blew up.
    ConvoyLost { ship: EntityId, tag: Option<u64>, by: Vec<EntityId> },
    /// A player's ship blew up.
    Lost { ship: EntityId },
    /// A player's ship is out of action. `by` lists the ships that hurt her, most damage first. If she
    /// blew up, `Lost` follows.
    Down { ship: EntityId, by: Vec<EntityId> },
    /// Harm to somebody aboard, where 100 is about a life. Fire hurts a little every second.
    Hurt { who: EntityId, damage: f64, burnt: bool },
    /// One ship's fire landed on another, for the law.
    Struck { by: EntityId, victim: EntityId, shield: f64, hull: f64 },
    /// A dock has finished with this ship: legs, panels and all.
    Mended { ship: EntityId },
    /// A raider's Wick went out, or took her away.
    Wick { ship: EntityId, what: tl_flight::wick::Event },
}

/// What a person is doing with their hands at a station.
#[derive(Clone, Copy, Debug, Default)]
struct Hands {
    aim: DVec3,
    trigger: u8,
    seen: u8,
}

/// The id of a part in somebody's hands: far above those the server gives out, which count up from 1.
pub fn carry_id(ship: EntityId, unit: u32) -> EntityId {
    EntityId(1 << 62 | ship.0 << 12 | u64::from(unit) & 0xFFF)
}

struct Hull {
    name: String,
    model: String,
    /// Kilograms of guns on a new one of her model.
    built_guns: f64,
    spec: SystemsSpec,
    sys: Systems,
    hands: BTreeMap<EntityId, Hands>,
    /// Stations taken standing up: who, and where the panel is.
    standing: BTreeMap<EntityId, (usize, DVec3)>,
    /// Where everybody aboard is, ship axes.
    feet: BTreeMap<EntityId, DVec3>,
    track: Track,
    target: Option<EntityId>,
    /// 1 is locked. Below 0 the next missile is still being readied.
    lock: f64,
    /// The pilot has pressed the button.
    launch: bool,
    /// The same two for the torpedo tubes.
    tube_lock: f64,
    launch_tube: bool,
    /// Seconds since it last fired or was hit.
    quiet: f64,
    /// Seconds since it last fired.
    fired: f64,
    /// Damage taken from each ship, for the bounty.
    hurt_by: BTreeMap<EntityId, f64>,
    docked: bool,
    /// Air outside the hull, where the server says.
    beyond: Option<f64>,
    /// Seconds of dock work left, once paid for.
    mending: Option<f64>,
    npc: Option<Box<raiders::Npc>>,
    /// Was run by the computer until players clamped on to her.
    prize: bool,
    /// A freighter that players hold, and the job that sent for her.
    robbed: Option<u64>,
    /// Somebody the police are after is aboard.
    wanted: bool,
    told_lost: bool,
    /// Out of action at the last look.
    down: bool,
    /// Scorch marks, newest last, and what everybody was last told of them.
    /// Multiplies the harm it does and divides what it takes. Always 1 outside [`trial`].
    worth: f64,
    marks: Vec<Mark>,
    shown: Look,
}

impl Hull {
    fn new(name: &str, model: &str, spec: SystemsSpec, sys: Systems) -> Self {
        Self {
            name: name.into(),
            model: model.into(),
            built_guns: SystemsSpec::named(model).map_or(0.0, |s| s.guns_mass()),
            sys,
            spec,
            hands: BTreeMap::new(),
            standing: BTreeMap::new(),
            feet: BTreeMap::new(),
            track: Track::default(),
            target: None,
            lock: 0.0,
            launch: false,
            tube_lock: 0.0,
            launch_tube: false,
            quiet: FRESH,
            fired: 1e3,
            hurt_by: BTreeMap::new(),
            docked: false,
            beyond: None,
            mending: None,
            npc: None,
            prize: false,
            robbed: None,
            wanted: false,
            told_lost: false,
            down: false,
            worth: 1.0,
            marks: Vec::new(),
            shown: Look { hull: 100, marks: Vec::new(), bare: 0, mend: 0 },
        }
    }
    fn look(&self) -> Look {
        let bare = self.sys.plates.iter().take(64).enumerate().filter(|(_, hp)| **hp <= 0.0).fold(0, |all, (i, _)| all | 1 << i);
        let mend = HullJob::ALL.iter().enumerate().filter(|(_, o)| o.needed(&self.sys)).fold(0, |all, (i, _)| all | 1 << i);
        Look { hull: (self.sys.hull / self.spec.hull * 100.0).clamp(0.0, 100.0).ceil() as u8, marks: self.marks.clone(), bare, mend }
    }
    /// Leaves a mark where something got through, or makes one that is there already bigger.
    fn scorch(&mut self, at: DVec3, damage: f64) {
        /// Most marks on one ship.
        const MOST: usize = 14;
        let to = |a: f64, h: f64| (a / h.max(0.1) * 127.0).clamp(-127.0, 127.0) as i8;
        let spot = [to(at.x, self.spec.half.x), to(at.y, self.spec.half.y), to(at.z, self.spec.half.z)];
        let size = (damage.sqrt() * 2.2).clamp(6.0, 90.0);
        let real = |m: &Mark| DVec3::from(m.at.map(f64::from)) / 127.0 * self.spec.half;
        if let Some(i) = self.marks.iter().position(|m| real(m).distance(at) < f64::from(m.size) * 0.05 + 0.6) {
            let mut m = self.marks.remove(i);
            m.size = (f64::from(m.size).powi(2) + size * size).sqrt().min(120.0) as u8;
            self.marks.push(m);
            return;
        }
        if self.marks.len() == MOST {
            self.marks.remove(0);
        }
        self.marks.push(Mark { at: spot, size: size as u8 });
    }
    /// Her guns, for those who know only her model.
    fn guns(&self) -> Vec<Option<tl_systems::spec::Gun>> {
        let now: Vec<_> = self.spec.hardpoints.iter().map(|h| h.fitted.clone()).collect();
        let stock = SystemsSpec::named(&self.model).is_some_and(|s| s.hardpoints.iter().map(|h| &h.fitted).eq(&now));
        if stock { Vec::new() } else { now }
    }
    fn status(&self) -> Status {
        self.sys.status(&self.spec)
    }
    /// Work that waits while the dock has her: what is in her bays is what it was paid to mend.
    fn is_docks(&self, job: Job) -> bool {
        self.mending.is_some() && matches!(job, Job::PullPart(_) | Job::FitPart(_))
    }
    fn side(&self) -> Side {
        match &self.npc {
            None if self.prize => Side::Prize,
            None if self.wanted => Side::Wanted,
            None => Side::Player,
            // Nobody shoots at her any more, and she is there to be clamped on to.
            Some(n) if n.trip.as_ref().is_some_and(|t| t.may_be_robbed()) => Side::Prize,
            Some(n) if n.beat.is_some() => Side::Patrol,
            Some(n) if n.trip.is_some() || n.guard => Side::Trader,
            Some(_) => Side::Raider,
        }
    }
}

pub struct Combat {
    ships: BTreeMap<EntityId, Hull>,
    flight: HashMap<String, ShipSpec>,
    rounds: Vec<Round>,
    /// Who a round could meet, by its frame and its shooter's delay. Only good for one tick.
    near: HashMap<(FrameId, u8), shots::Near>,
    missiles: BTreeMap<EntityId, Flying>,
    raiders: Raiders,
    out: Vec<(To, Tell)>,
    happened: Vec<Happened>,
    dice: Dice,
    tick: Tick,
    docks_everywhere: bool,
}

impl Combat {
    /// `flight` is every ship's flight data by file name, for the ones run from here.
    pub fn new(flight: HashMap<String, ShipSpec>, raiders: RaiderData, seed: u64) -> Self {
        Self {
            ships: BTreeMap::new(),
            flight,
            rounds: Vec::new(),
            near: HashMap::new(),
            missiles: BTreeMap::new(),
            raiders: Raiders::new(raiders),
            out: Vec::new(),
            happened: Vec::new(),
            dice: Dice(seed),
            tick: Tick(0),
            docks_everywhere: false,
        }
    }

    /// Adds a player's ship, as it was saved if it was. Unreadable or outdated saves give a whole
    /// ship: a refit is a better mistake than a wreck. `false` for a hull with no systems layout.
    pub fn add(&mut self, id: EntityId, name: &str, model: &str, saved: Option<&[u8]>) -> bool {
        let Some(mut spec) = SystemsSpec::named(model) else { return false };
        let sys = saved.and_then(|b| crew::restore(b, &spec)).unwrap_or_else(|| Systems::new(&spec, self.dice.next()));
        spec.wear(&sys.mounts);
        let mut h = Hull::new(name, model, spec, sys);
        // Where she was hit is not saved, only how badly she is hurt.
        for _ in 0..((1.0 - h.sys.hull / h.spec.hull) * 10.0) as usize {
            let way = self.dice.way();
            let at = way / (way / h.spec.half).abs().max_element();
            h.scorch(at, 60.0);
        }
        self.ships.insert(id, h);
        true
    }
    pub fn remove(&mut self, id: EntityId) {
        self.ships.remove(&id);
    }
    /// What to save about a player's ship. Dock work that is paid for counts as done, so a server
    /// that dies half way through it never takes money for nothing.
    pub fn record(&self, id: EntityId) -> Option<Vec<u8>> {
        let h = self.ships.get(&id)?;
        if h.mending.is_some() { self.record_mended(id) } else { crew::record(&h.sys) }
    }
    /// What to save once a bill for this ship is paid.
    pub fn record_mended(&self, id: EntityId) -> Option<Vec<u8>> {
        let h = self.ships.get(&id)?;
        crew::record(&dock::mended(&h.sys, &h.spec))
    }
    /// Kilograms her parts and guns weigh beyond those her model was built with. Below 0 if they are lighter.
    pub fn extra_mass(&self, id: EntityId) -> f64 {
        self.ships.get(&id).map_or(0.0, |h| h.sys.extra_mass(&h.spec) + h.spec.guns_mass() - h.built_guns)
    }
    /// What somebody carries out of a ship's bays: an id for it that no other thing has, and its weight.
    pub fn carries(&self, ship: EntityId, who: EntityId) -> Option<(EntityId, f64)> {
        let u = self.ships.get(&ship)?.sys.carried_by(who)?;
        Some((carry_id(ship, u.id), u.state.part.mass(u.kind)))
    }
    /// Whatever part of a ship they carry stays where they are.
    pub fn drop_part(&mut self, ship: EntityId, who: EntityId) {
        if let Some(h) = self.ships.get_mut(&ship) {
            h.sys.let_go(who);
        }
    }
    /// What a dock gives for the parts and guns that were bought for this ship.
    pub fn resale(&self, id: EntityId) -> Option<i64> {
        self.ships.get(&id).map(|h| h.sys.resale())
    }
    pub fn systems(&self, id: EntityId) -> Option<(&Systems, &SystemsSpec)> {
        self.ships.get(&id).map(|h| (&h.sys, &h.spec))
    }
    /// For tests and moderators' tools.
    pub fn systems_mut(&mut self, id: EntityId) -> Option<&mut Systems> {
        self.ships.get_mut(&id).map(|h| &mut h.sys)
    }

    /// Every player's ship counts as standing at a port, wherever she is. For tests.
    pub fn dock_everywhere(&mut self, on: bool) {
        self.docks_everywhere = on;
    }

    /// The air in each room after [`Combat::step`], for the server to pass on to whoever breathes it.
    pub fn airs(&self, id: EntityId) -> impl Iterator<Item = RoomAir<'_>> {
        let h = self.ships.get(&id);
        h.into_iter().flat_map(|h| h.spec.rooms.iter().zip(&h.sys.rooms)).map(|(r, now)| RoomAir { room: &r.name, air: now.air, smoke: now.smoke, leaks: now.breach > 0.0 || now.venting })
    }

    /// The ship this one has marked.
    pub fn target_of(&self, id: EntityId) -> Option<EntityId> {
        self.ships.get(&id)?.target
    }
    /// Damage as if one ship had shot another in the side. For tests and moderators' tools.
    pub fn harm(&mut self, by: EntityId, id: EntityId, damage: f64) {
        let Some(at) = self.ships.get(&id).map(|h| DVec3::X * h.spec.half.x) else { return };
        self.strike(by, id, &Hit { at, dir: DVec3::NEG_X, damage, kind: Damage::Blast, weak_spots: false });
    }

    /// One hit just there, for tests that aim at a room.
    pub fn harm_at(&mut self, by: EntityId, id: EntityId, hit: &Hit) {
        self.strike(by, id, hit);
    }

    pub fn take_out(&mut self) -> Vec<(To, Tell)> {
        std::mem::take(&mut self.out)
    }
    pub fn take_happened(&mut self) -> Vec<Happened> {
        std::mem::take(&mut self.happened)
    }

    /// Computer-run ships, to be shown to players like any other.
    pub fn npcs(&self) -> impl Iterator<Item = (EntityId, &str, &ShipState)> {
        self.ships.iter().filter_map(|(id, h)| Some((*id, h.model.as_str(), &h.npc.as_ref()?.state)))
    }
    pub fn npc(&self, id: EntityId) -> Option<(&str, &ShipState)> {
        let h = self.ships.get(&id)?;
        Some((h.model.as_str(), &h.npc.as_ref()?.state))
    }
    /// Missiles in flight: id, name, where and how fast.
    pub fn missiles(&self) -> impl Iterator<Item = (EntityId, &str, Place)> {
        self.missiles.iter().map(|(id, f)| (*id, f.fly.model.as_str(), f.place()))
    }

    /// Whether a crew knows a computer-run ship is there. `far` is the metres between them.
    pub fn spots(&self, watcher: Option<EntityId>, npc: EntityId, far: f64) -> bool {
        self.spotting(npc).is_some_and(|seen| seen(watcher, far))
    }

    /// The same for many crews, with what does not depend on them worked out once.
    pub fn spotting(&self, npc: EntityId) -> Option<impl Fn(Option<EntityId>, f64) -> bool + '_> {
        // A ship this near is seen from a window.
        const PLAIN: f64 = 2_500.0;
        let them = self.ships.get(&npc)?;
        let sig = them.sys.signature(&them.spec, them.track.throttle, them.track.panels);
        // One that is shooting gives itself away.
        let loud = if them.quiet < 5.0 { 1.5 } else { 1.0 };
        Some(move |watcher: Option<EntityId>, far: f64| {
            // Near enough for a window, but not out of the thick of a storm.
            far < PLAIN * (1.0 - 0.6 * them.track.dust)
                || watcher.and_then(|w| self.ships.get(&w)).is_some_and(|me| far < me.sys.sight(&me.spec, &sig) * loud * me.track.clear_to(&them.track))
        })
    }

    /// First words about a ship to somebody who has just been shown it.
    pub fn introduce(&self, ship: EntityId) -> Option<Tell> {
        let h = self.ships.get(&ship)?;
        Some(Tell::Contact(Contact { ship, name: h.name.clone(), model: h.model.clone(), side: h.side(), status: h.status(), running: h.npc.as_ref().is_some_and(|n| n.running()), look: h.look(), guns: h.guns() }))
    }

    /// Somebody's controls this tick, whatever seat they are in. Not calling it lets go.
    pub fn control(&mut self, ship: EntityId, who: EntityId, p: &PilotInput) {
        if let Some(h) = self.ships.get_mut(&ship) {
            h.hands.insert(who, Hands { aim: p.aim, trigger: p.trigger, seen: p.seen });
        }
    }

    /// Call just before a player's ship is flown.
    pub fn before_flight(&self, id: EntityId, state: &mut ShipState) {
        if let Some(h) = self.ships.get(&id) {
            before_flight(&h.sys, &h.spec, state);
        }
    }
    /// Call just after. Scrapes and hard landings become damage inside.
    pub fn after_flight(&mut self, id: EntityId, state: &mut ShipState) {
        if let Some(h) = self.ships.get_mut(&id) {
            after_flight(&mut h.sys, &h.spec, state);
        }
    }

    /// Everything else, once a tick, after every player's ship has moved. `next_id` makes ids for
    /// new ships and missiles.
    pub fn step(&mut self, world: &World, doors: &AllDoors, tick: Tick, ships: &[ShipNow], people: &[Aboard], next_id: &mut impl FnMut() -> EntityId) {
        self.tick = tick;
        self.near.clear();
        let here: BTreeSet<EntityId> = ships.iter().map(|s| s.id).collect();
        self.ships.retain(|id, h| h.npc.is_some() || here.contains(id));
        let mut renamed = Vec::new();
        for s in ships {
            if !self.ships.contains_key(&s.id) && !self.add(s.id, s.name, s.model, None) {
                continue;
            }
            let h = self.ships.get_mut(&s.id).expect("just added");
            h.docked = s.docked || self.docks_everywhere;
            h.sys.docked = h.docked;
            if h.name != s.name {
                h.name = s.name.into(); // the owner has joined
                renamed.push(s.id);
            }
            h.track.dark = s.dark;
            h.track.push(tick, s.state, space::held(world, &s.state.pose, tick));
            if let Some(open) = s.open {
                crew::set_doors(h, open);
            }
            h.beyond = s.air.map(|a| a.beyond);
            if let Some(a) = s.air {
                for (i, r) in h.spec.rooms.iter().enumerate() {
                    h.sys.take_air(i, (a.room)(&r.name));
                }
            }
        }
        for id in renamed {
            self.out.extend(self.introduce(id).map(|t| (To::Seers(id), t)));
        }
        self.sync_people(people);
        self.run_raiders(world, doors, next_id);
        for h in self.ships.values_mut() {
            h.track.dust = h.track.now().map_or(0.0, |p| world.weather_at(&p.pose, tick).dust);
        }
        self.work_insides(world);
        self.shake_hands();
        // What flies already comes up to where the ships are now. What is fired now starts from there, and
        // moves from the next tick on. Moved at once it would be a tick ahead of every ship, which is a
        // hundred metres for two that fly side by side at 3 km/s.
        self.count_fire();
        self.move_rounds(world);
        self.move_missiles(world);
        self.shoot(world);
        self.launch_missiles(world, next_id);
        self.count_losses(world);
        self.report(world);
    }

    /// The ships run from here, for others to keep clear of.
    pub fn about(&self) -> impl Iterator<Item = tl_sim::Other> + '_ {
        self.ships.values().filter_map(|h| {
            let s = &h.npc.as_ref()?.state;
            Some(tl_sim::Other { pose: s.pose, vel: s.vel, spec: tl_sim::cabin::ship_spec(&h.model)? })
        })
    }

    /// Keeps raiders and freighters out of each other and of the players' ships. Call after [`Combat::step`],
    /// when everything has moved. Gives the players' ships that were hurt, and how hard they were thrown.
    pub fn part_ships(&mut self, world: &World, doors: &AllDoors, players: &mut [(EntityId, &ShipSpec, &mut ShipState)]) -> Vec<(EntityId, f64)> {
        let mut knocks = Vec::new();
        // Taken out, so that two of them can be held at once.
        let mut npcs: Vec<_> = self.ships.iter_mut().filter_map(|(id, h)| Some((*id, h.npc.take()?))).collect();
        for i in 0..npcs.len() {
            let (before, rest) = npcs.split_at_mut(i);
            let (id, npc) = &mut rest[0];
            let was = npc.state.hull;
            for (other, o) in before {
                let theirs = o.state.hull;
                tl_sim::keep_apart(world, doors, (&mut o.state, &o.flight), (&mut npc.state, &npc.flight), self.tick);
                self.bumped(*other, theirs, &mut o.state);
            }
            for (player, spec, state) in players.iter_mut() {
                let (a, b) = (&state.pose, &npc.state.pose);
                if a.frame == b.frame && a.pos.distance_squared(b.pos) > FAR * FAR {
                    continue;
                }
                let (theirs, vel) = (state.hull, state.vel.linear);
                tl_sim::keep_apart(world, doors, (state, spec), (&mut npc.state, &npc.flight), self.tick);
                if self.bumped(*player, theirs, state) {
                    knocks.push((*player, vel.distance(state.vel.linear)));
                }
            }
            self.bumped(*id, was, &mut npc.state);
        }
        for (id, npc) in npcs {
            self.ships.get_mut(&id).expect("just taken from it").npc = Some(npc);
        }
        knocks
    }

    /// A dent becomes damage inside. `was` is the hull before. Whether there was one.
    fn bumped(&mut self, id: EntityId, was: f64, state: &mut ShipState) -> bool {
        let lost = was - state.hull;
        let Some(h) = self.ships.get_mut(&id).filter(|_| lost > 0.0) else { return false };
        tl_systems::damage::wound(&mut h.sys, &h.spec, lost * h.spec.hull);
        state.hull = (h.sys.hull / h.spec.hull).clamp(0.0, 1.0);
        true
    }

    fn work_insides(&mut self, world: &World) {
        for (id, h) in &mut self.ships {
            h.quiet += TICK_DT;
            let mut events = Vec::new();
            let air = h.track.now().map_or(0.0, |p| tl_world::Environment::sample(world, &p.pose, self.tick).air_density);
            let out = Outside {
                panels: h.track.panels,
                throttle: h.track.throttle,
                air: h.beyond.unwrap_or((air / BREATHABLE).min(1.0)),
                skin_temp: h.track.skin_temp,
                dark: h.track.dark,
            };
            tl_systems::step(&mut h.sys, &h.spec, &out, TICK_DT, &mut events);
            if let Some(npc) = &mut h.npc {
                npc.crew.hurt(&events);
                // Beaten, they lie low for a while: whoever beat them has time to come over and clamp on.
                if npc.beaten && npc.out_for < raiders::LIE_LOW {
                    npc.crew.lie_low(&mut h.sys, &h.spec, TICK_DT);
                } else if !npc.trip.as_ref().is_some_and(|t| t.yielded) {
                    npc.crew.step(&mut h.sys, &h.spec, TICK_DT);
                }
            } else {
                for p in &h.sys.people {
                    let fire = h.sys.hazard(p.room).fire;
                    if fire > 0.0 && self.tick.0.is_multiple_of(SECOND) {
                        self.happened.push(Happened::Hurt { who: p.id, damage: fire * 5.0, burnt: true });
                    }
                }
                dock::work(*id, h, &mut self.happened);
            }
            tell_events(*id, h, events, &mut self.out, &mut self.happened);
        }
    }

    fn count_losses(&mut self, world: &World) {
        let (mut gone, mut stopped, from) = (Vec::new(), Vec::new(), self.happened.len());
        let players: BTreeSet<EntityId> = self.ships.iter().filter(|(_, h)| h.npc.is_none()).map(|(id, _)| *id).collect();
        for (id, h) in &mut self.ships {
            let status = h.status();
            if h.npc.is_none() && status != Status::Working && !h.down && !h.hurt_by.is_empty() {
                stopped.push(*id);
                self.happened.push(Happened::Down { ship: *id, by: raiders::culprits(h) });
            }
            h.down = status != Status::Working;
            if h.npc.is_some() {
                if h.raider() || h.guard() {
                    raiders::judge(*id, h, &mut self.happened);
                } else {
                    hired::judge(*id, h, &|b| players.contains(&b), &mut self.happened);
                }
                if status == Status::Destroyed {
                    gone.push(*id);
                }
            } else if status == Status::Destroyed {
                if !h.told_lost {
                    h.told_lost = true;
                    self.happened.push(Happened::Lost { ship: *id });
                }
            } else {
                h.told_lost = false;
            }
        }
        for id in stopped {
            self.stopped(id);
        }
        // A freighter that gave up is another kind of ship from now on.
        let yielded: Vec<_> = self.happened[from..].iter().filter_map(|h| if let Happened::Stopped { ship, .. } = h { Some(*ship) } else { None }).collect();
        for id in yielded {
            self.out.extend(self.introduce(id).map(|t| (To::Seers(id), t)));
        }
        self.keep_score(world, from);
        for id in gone {
            self.ships.remove(&id);
        }
    }

    /// The insurer's or tow's work: the ship is whole again. People aboard stay aboard.
    pub fn renew(&mut self, id: EntityId) {
        if let Some(h) = self.ships.get_mut(&id) {
            dock::renew(h);
        }
        self.missiles.retain(|_, m| m.fly.target != Some(id));
    }

    /// Whole and stocked, in the middle of a fight if need be: for test worlds.
    pub fn keep_whole(&mut self, id: EntityId) {
        if let Some(h) = self.ships.get_mut(&id) {
            let was = h.sys.clone();
            h.sys = dock::mended(&was, &h.spec);
            // But not tidied up: what is open or taken out is somebody's doing.
            h.sys.loose = was.loose;
            for (now, old) in h.sys.parts.iter_mut().zip(was.parts) {
                if old.out { *now = old } else { now.open = old.open }
            }
        }
    }

    fn report(&mut self, world: &World) {
        if self.tick.0.is_multiple_of(SECOND) {
            for (id, h) in &mut self.ships {
                let now = h.look();
                if now.marks != h.shown.marks || now.bare != h.shown.bare || now.mend != h.shown.mend || now.hull.abs_diff(h.shown.hull) >= 4 || (now.hull == 100) != (h.shown.hull == 100) {
                    h.shown = now.clone();
                    self.out.push((To::Seers(*id), Tell::Look { ship: *id, look: now }));
                }
            }
        }
        let mut made = Vec::new();
        // Ships take turns, so that a crowd's reports do not all come in one tick.
        for (id, h) in self.ships.iter().filter(|(id, _)| (id.0 + self.tick.0).is_multiple_of(REPORT)) {
            let manned = |(i, p): (usize, &tl_systems::spec::Hardpoint)| match p.mount {
                Mount::Crewed(seat) => h.sys.seat_manned(seat),
                Mount::Remote => h.sys.people.iter().any(|p| p.turret() == Some(i)),
                Mount::PointDefence => guns::point_defence_awake(&h.sys, &h.spec),
                Mount::Fixed | Mount::Swivel => false,
            };
            let manned: Vec<_> = h.spec.hardpoints.iter().enumerate().map(manned).collect();
            if manned.contains(&true) {
                let aims = h.sys.guns.iter().zip(manned).map(|(g, on)| if on { g.aim.as_vec3().to_array() } else { [0.0; 3] }).collect();
                made.push((To::Seers(*id), Tell::Aims { ship: *id, aims }));
            }
            if h.npc.is_some() || h.sys.people.is_empty() {
                continue;
            }
            let incoming = self.missiles.iter().filter(|(_, m)| m.fly.target == Some(*id));
            let incoming = incoming.filter_map(|(m, f)| Some(Incoming { id: *m, model: f.fly.model.clone(), far: f.distance(world, &h.track, self.tick)? as f32 })).collect();
            let report = Report {
                ship: *id,
                systems: crew::shown(&h.sys),
                target: h.target,
                lock: h.lock.clamp(0.0, 1.0) as f32,
                tube_lock: h.tube_lock.clamp(0.0, 1.0) as f32,
                incoming,
                held: h.track.held,
                docked: h.docked.then(|| dock::docked(h)),
            };
            made.push((To::Crew(*id), Tell::Report(Box::new(report))));
        }
        self.out.append(&mut made);
    }
}

/// Copies what the insides allow into the flight state. The same for players and raiders.
fn before_flight(sys: &Systems, spec: &SystemsSpec, state: &mut ShipState) {
    let c = sys.condition(spec);
    state.condition = tl_flight::Condition {
        main: c.main,
        lift: c.lift,
        thrusters: c.thrusters,
        drive_ready: c.drive_ready,
        side_drag: c.side_drag,
        tiles_lost: c.tiles_lost,
        fuel_leak: c.fuel_leak,
        fuel_use: c.fuel_use,
        trim: c.trim,
    };
    // Flight sets this for good when the hull is gone; here a crew may bring her back.
    state.faults.engines_dead = c.engines_dead;
    state.faults.flap_jam = c.flap_jam;
    state.hull = 1.0;
}

fn after_flight(sys: &mut Systems, spec: &SystemsSpec, state: &mut ShipState) {
    let lost = 1.0 - state.hull;
    if lost > 0.0 {
        tl_systems::damage::wound(sys, spec, lost * spec.hull);
    }
    state.hull = (sys.hull / spec.hull).clamp(0.0, 1.0);
}

/// Splits what happened inside a ship between those who should hear of it.
fn tell_events(ship: EntityId, h: &Hull, events: Vec<Event>, out: &mut Vec<(To, Tell)>, happened: &mut Vec<Happened>) {
    for what in events {
        if let Event::PersonHit { who, damage } = what {
            if h.npc.is_none() {
                happened.push(Happened::Hurt { who, damage, burnt: false });
            }
            continue;
        }
        let public = matches!(
            what,
            Event::ShieldDown { .. } | Event::PlateLost { .. } | Event::Disabled | Event::Revived | Event::Exploded | Event::ReactorRunaway
        );
        let to = if public { To::Seers(ship) } else { To::Crew(ship) };
        if public || h.npc.is_none() {
            out.push((to, Tell::Happened { ship, what }));
        }
    }
}

/// Seats a computer-run crew, handing out ids.
fn man(sys: &mut Systems, spec: &SystemsSpec, next_id: &mut impl FnMut() -> EntityId, count: usize) -> Crew {
    let ids: Vec<_> = (0..count.clamp(1, spec.seats.len())).map(|_| next_id()).collect();
    Crew::board(sys, spec, ids)
}

/// Fastest shell or 0 for a beam, by hardpoint. For the sights.
pub fn shell_speed(spec: &SystemsSpec, hardpoint: usize) -> Option<f64> {
    guns::stats(spec.hardpoints.get(hardpoint)?).map(|g| g.speed)
}

/// Small repeatable random numbers.
struct Dice(u64);

impl Dice {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    /// 0..1.
    fn unit(&mut self) -> f64 {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }
    fn chance(&mut self, p: f64) -> bool {
        self.unit() < p
    }
    /// Any way, evenly.
    fn way(&mut self) -> DVec3 {
        let z = self.unit() * 2.0 - 1.0;
        let a = self.unit() * std::f64::consts::TAU;
        let r = (1.0 - z * z).sqrt();
        DVec3::new(r * a.cos(), r * a.sin(), z)
    }
}
