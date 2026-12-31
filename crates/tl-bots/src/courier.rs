//! Plays the whole first delivery on the real server: from the flat to the crate, into the ship,
//! to Vantry and over the clinic's counter. Sees only what a client is sent, and decides afresh
//! every tick, so it carries on after a cut line or a restarted server. [`Pilot`] does the flying.

use crate::{
    link::{Incoming, Link},
    pilot::{Pilot, Stage},
};
use glam::{DQuat, DVec3};
use std::collections::{BTreeMap, HashMap, HashSet, VecDeque};
use tl_core::{
    msg::*,
    person::{PersonVisible, Stance},
    EntityId, FrameId, ItemId, Pose, Tick, Velocity, TICK_HZ,
};
use tl_world::{body, World};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
enum Area {
    Ship,
    Hangar,
    Vantry,
}
use Area::*;

struct Spot {
    name: &'static str,
    area: Area,
    at: DVec3,
}

const fn spot(name: &'static str, area: Area, x: f64, y: f64, z: f64) -> Spot {
    Spot { name, area, at: DVec3::new(x, y, z) }
}

/// Places to walk between in straight lines, each in the axes of its ship or building.
const SPOTS: [Spot; 33] = [
    spot("cockpit", Ship, 0.0, 1.15, -16.2),
    spot("cockpit door", Ship, 0.0, 1.15, -15.1),
    spot("lobby", Ship, 0.0, 0.25, -13.0),
    spot("lobby aft", Ship, 0.0, 0.25, -9.6),
    spot("stairs top", Ship, -1.75, 0.25, -9.6),
    spot("stairs foot", Ship, -1.7, -2.05, -13.55),
    spot("dockside", Ship, -0.4, -2.05, -13.45),
    spot("hold door", Ship, 0.6, -2.05, -11.5),
    spot("hold front", Ship, 0.6, -2.05, -9.6),
    spot("cargo door", Ship, -1.2, -2.05, -9.0),
    spot("bays", Ship, 0.0, -2.05, -1.8),
    spot("ramp", Ship, -4.6, -2.0, -9.0),
    spot("ramp foot", Ship, -9.9, -4.0, -9.0),
    spot("flat", Hangar, 26.4, 0.0, 20.0),
    spot("flat door", Hangar, 24.2, 0.0, 14.6),
    spot("hangar", Hangar, 20.5, 0.0, 14.6),
    spot("crates", Hangar, 17.6, 0.0, 5.2),
    spot("tail starboard", Hangar, 16.0, 0.0, 19.0),
    spot("tail port", Hangar, -12.0, 0.0, 19.0),
    spot("port side", Hangar, -13.0, 0.0, -9.0),
    spot("pad 2 road", Vantry, 22.0, 0.0, 63.0),
    spot("pad 3 road", Vantry, 22.0, 0.0, -63.0),
    spot("pad 4 road", Vantry, 22.0, 0.0, 127.0),
    spot("port north", Vantry, 23.0, 0.0, 13.5),
    spot("port south", Vantry, 24.5, 0.0, -12.0),
    spot("gate south", Vantry, 35.5, 0.0, -1.5),
    spot("gate", Vantry, 36.5, 0.0, 0.0),
    spot("street", Vantry, 46.0, 0.3, 0.0),
    spot("street middle", Vantry, 60.0, 0.3, 0.0),
    spot("clinic door", Vantry, 69.0, 0.3, 0.9),
    spot("clinic", Vantry, 69.0, 0.3, 4.3),
    spot("counter", Vantry, 70.5, 0.3, 6.0),
    spot("gate step", Vantry, 39.5, 0.3, -1.0),
];

/// Ways between spots, and the door in the way if there is one.
const WAYS: [(&str, &str, Option<&str>); 33] = [
    ("cockpit", "cockpit door", None),
    ("cockpit door", "lobby", Some("door_cockpit")),
    ("lobby", "lobby aft", None),
    ("lobby aft", "stairs top", None),
    ("stairs top", "stairs foot", None),
    ("stairs foot", "dockside", None),
    ("dockside", "hold door", None),
    ("hold door", "hold front", Some("door_hold")),
    ("hold front", "cargo door", None),
    ("hold front", "bays", None),
    ("cargo door", "bays", None),
    ("cargo door", "ramp", Some("door_cargo")),
    ("ramp", "ramp foot", Some("door_cargo")),
    ("flat", "flat door", None),
    ("flat door", "hangar", Some("door_flat")),
    ("hangar", "crates", None),
    ("hangar", "tail starboard", None),
    ("tail starboard", "tail port", None),
    ("tail port", "port side", None),
    ("port side", "ramp foot", None),
    ("ramp foot", "street", None),
    ("ramp foot", "pad 2 road", None),
    ("ramp foot", "pad 3 road", None),
    ("ramp foot", "pad 4 road", None),
    ("pad 2 road", "port north", None),
    ("pad 4 road", "port north", None),
    ("pad 3 road", "port south", None),
    ("port south", "gate south", None),
    ("gate south", "gate step", None),
    ("gate step", "street", None),
    ("port north", "gate", None),
    ("gate", "street", None),
    ("street", "street middle", None),
];
const WAYS_IN_TOWN: [(&str, &str, Option<&str>); 3] =
    [("street middle", "clinic door", None), ("clinic door", "clinic", Some("door_clinic")), ("clinic", "counter", None)];

fn find(name: &str) -> usize {
    SPOTS.iter().position(|s| s.name == name).unwrap_or_else(|| panic!("no spot called {name}"))
}

/// How far to walk, counting a spot on another level as much further.
fn apart(a: DVec3, b: DVec3) -> f64 {
    a.distance(b) + if (a.y - b.y).abs() > 1.0 { 50.0 } else { 0.0 }
}

/// The slowest door, the cargo ramp, takes six seconds.
const DOOR_TICKS: u64 = 7 * TICK_HZ as u64;
/// Close enough to a spot, metres.
const THERE: f64 = 0.25;
/// Which step of the first delivery is handing the crate over.
const DELIVER: u8 = 8;
/// Where a crate is strapped, asked for from "bays".
const BAY: DVec3 = DVec3::new(1.5, -1.5, -1.8);
const COUNTER: DVec3 = DVec3::new(71.6, 1.4, 4.95);

pub struct Courier {
    pub pilot: Pilot,
    pub done: bool,
    world: World,
    /// Differs between bots, so that two at one door do not keep opening and shutting it.
    turn: u64,
    /// Our own ship, found as the one beside our flat.
    ship: Option<ItemId>,
    ships: HashMap<EntityId, ItemId>,
    crates: BTreeMap<EntityId, Option<ItemId>>,
    /// The crate of our job: the first one we picked up.
    mine: Option<ItemId>,
    /// Hangars and Vantry.
    places: HashMap<EntityId, (String, Pose)>,
    /// Doors on their way open or open, and since when.
    doors: HashMap<(EntityId, String), u64>,
    me: Option<(Pose, DVec3, PersonVisible)>,
    others_hold: HashSet<EntityId>,
    tick: Tick,
    /// The spot last reached, or nearest after joining.
    last: Option<usize>,
    /// Ticks spent looking for a spot we know.
    lost: usize,
    doing: &'static str,
}

type Ask = Option<(&'static str, Action)>;

impl Courier {
    pub fn new(turn: u64) -> Self {
        Self {
            pilot: Pilot::default(),
            done: false,
            world: World::tamber(),
            turn,
            ship: None,
            ships: HashMap::new(),
            crates: BTreeMap::new(),
            mine: None,
            places: HashMap::new(),
            doors: HashMap::new(),
            me: None,
            others_hold: HashSet::new(),
            tick: Tick(0),
            last: None,
            lost: 0,
            doing: "joining",
        }
    }

    /// For a report when it gets stuck.
    pub fn state(&self) -> String {
        let me = self.me.map(|(p, _, v)| format!("{:?} at {:.2}, {:?}", p.frame, p.pos, v.stance));
        let crates: Vec<_> = self.crates.iter().filter(|(_, item)| self.mine.is_none() || **item == self.mine).collect();
        let crates: Vec<_> = crates.iter().filter_map(|(id, _)| self.pilot.seen.get(id)).map(|(p, _)| format!("{:?} {:.2}", p.frame, p.pos)).collect();
        format!("{} after {:?}, flight {:?}, job step {:?}, {me:?}, crates {crates:?}", self.doing, self.last.map(|i| SPOTS[i].name), self.pilot.stage, self.pilot.job_stage)
    }

    pub fn step(&mut self, now: u64, link: &mut impl Link) {
        if !link.connected() {
            let old = std::mem::replace(self, Self::new(self.turn));
            (self.pilot, self.done, self.ship, self.mine) = (old.pilot, old.done, old.ship, old.mine);
            self.pilot.step(now, link);
            return;
        }
        for m in link.poll() {
            self.learn(now, &m);
            self.pilot.hear(now, m);
        }
        let (control, ask) = self.decide(now);
        self.pilot.act(now, link, control, ask);
    }

    fn learn(&mut self, now: u64, m: &Incoming) {
        match m {
            Incoming::Msg(ToClient::Spawn { id, item, kind, pose }) => match kind {
                EntityKind::Ship { .. } => drop(item.map(|item| self.ships.insert(*id, item))),
                EntityKind::Crate { .. } => drop(self.crates.insert(*id, *item)),
                EntityKind::Place { name } => drop(self.places.insert(*id, (name.clone(), *pose))),
                EntityKind::Person { .. } => {}
            },
            Incoming::Msg(ToClient::Despawn { id }) => {
                self.ships.remove(id);
                self.crates.remove(id);
                self.places.remove(id);
                self.doors.retain(|(of, _), _| of != id);
            }
            Incoming::Msg(ToClient::Event(GameEvent::PointChanged { target, point, open })) => {
                let door = (*target, point.clone());
                if *open > 0.5 {
                    self.doors.entry(door).or_insert(now);
                } else {
                    self.doors.remove(&door);
                }
            }
            Incoming::Msg(ToClient::Event(GameEvent::JobChanged { done: true, .. })) => self.done = true,
            Incoming::Snapshot(s) if s.tick > self.tick => {
                self.tick = s.tick;
                for e in &s.entities {
                    let Some(p) = e.person else { continue };
                    if Some(e.id) == self.pilot.me {
                        self.me = Some((e.pose, e.vel.linear, p));
                        self.mine = self.mine.or_else(|| *self.crates.get(&p.carrying?)?);
                    } else {
                        self.others_hold.extend(p.carrying);
                    }
                }
            }
            _ => {}
        }
    }

    fn decide(&mut self, now: u64) -> (Control, Ask) {
        let Some((me, _, look)) = self.me else { return (Control::None, None) };
        if self.done {
            self.doing = "done";
            return (Control::None, None);
        }
        let Some((ship, ship_pose)) = self.my_ship(&me) else { return (Control::None, None) };
        if self.pilot.job.is_none() {
            self.doing = "taking the job";
            let offer = self.pilot.offers.first().map(|o| o.id);
            return (Control::None, offer.map(|offer| ("accepting the job", Action::AcceptJob { offer })));
        }
        let seated = look.stance == Stance::Seated;
        let aboard = |id: &EntityId| self.pilot.seen.get(id).is_some_and(|(p, _)| p.frame == FrameId::Interior(ship));
        let ours = |c: &(&EntityId, &Option<ItemId>)| self.mine.is_none() || *c.1 == self.mine;
        let loaded = self.crates.iter().filter(ours).map(|(id, _)| *id).find(|id| Some(*id) != look.carrying && aboard(id));
        let arrived = self.pilot.stage == Stage::Landed || self.pilot.job_stage == Some(DELIVER);

        if let Some(id) = look.carrying {
            if arrived {
                self.doing = "carrying the crate to the clinic";
                let there = Pose { frame: FrameId::Body(body::VANTRY), pos: COUNTER, rot: DQuat::IDENTITY };
                return self.go(now, "counter", ("handing over the crate", Action::Place { pose: there, strap: false }));
            }
            self.doing = "carrying the crate aboard";
            let _ = id;
            let bay = Pose { frame: FrameId::Interior(ship), pos: BAY, rot: DQuat::IDENTITY };
            return self.go(now, "bays", ("strapping the crate in", Action::Place { pose: bay, strap: true }));
        }
        let on_ground = ship_pose.frame == FrameId::Body(body::CORRIN) || arrived;
        let Some(id) = loaded else {
            self.doing = "fetching the crate";
            // Dropped on the way, perhaps, when the server was killed.
            let free = |id: &&EntityId| !self.others_hold.contains(id);
            let at = |id: &EntityId| self.axes(Ship, &self.pilot.seen.get(id)?.0);
            let near = self.crates.iter().filter(ours).map(|(id, _)| id).filter(free).filter_map(|id| Some((*id, at(id)?))).filter(|(_, p)| self.mine.is_some() || p.length() < 60.0);
            let mine = self.axes(Ship, &me).unwrap_or_default();
            let Some((id, _)) = near.min_by(|a, b| a.1.distance(mine).total_cmp(&b.1.distance(mine))) else {
                // A crate in a shut ship is not shown to people outside it.
                if self.mine.is_none() || !arrived || seated || self.last == Some(find("bays")) {
                    return (Control::None, None);
                }
                return self.go(now, "bays", ("looking in the hold", Action::PickUp { item: EntityId(0) }));
            };
            if seated {
                return (Control::None, Some(("getting up", Action::LeaveSeat)));
            }
            return self.go_to_crate(now, id);
        };
        if arrived {
            self.doing = "fetching the crate from the hold";
            if seated {
                return (Control::None, Some(("getting up", Action::LeaveSeat)));
            }
            // Not always in its bay: the server may have been killed while we carried it through the ship.
            return self.go_to_crate(now, id);
        }
        if seated && self.pilot.ship == Some(ship) {
            self.doing = "flying";
            let (input, ask) = self.pilot.decide();
            self.last = None;
            return (input.map_or(Control::None, Control::Pilot), ask);
        }
        self.doing = if on_ground { "going to the cockpit" } else { "going back to the cockpit in flight" };
        self.go(now, "cockpit", ("taking the seat", Action::Interact { target: ship, point: "seat_pilot".into() }))
    }

    /// Our ship: the one we are in when we first see it, or the nearest when we wake beside it.
    fn my_ship(&mut self, me: &Pose) -> Option<(EntityId, Pose)> {
        if self.ship.is_none() {
            let inside = if let FrameId::Interior(id) = me.frame { self.ships.get(&id).copied() } else { None };
            let far = |id: &EntityId| self.pilot.seen.get(id).filter(|(p, _)| p.frame == me.frame).map_or(f64::MAX, |(p, _)| p.pos.distance(me.pos));
            self.ship = inside.or_else(|| self.ships.iter().min_by(|a, b| far(a.0).total_cmp(&far(b.0))).map(|(_, item)| *item));
        }
        let id = self.ships.iter().find(|(_, item)| Some(**item) == self.ship).map(|(id, _)| *id)?;
        Some((id, self.pilot.seen.get(&id)?.0))
    }

    fn ship_id(&self) -> Option<EntityId> {
        self.ships.iter().find(|(_, item)| Some(**item) == self.ship).map(|(id, _)| *id)
    }

    /// The entity and pose of an area's axes, near us.
    fn area(&self, area: Area) -> Option<(EntityId, Pose)> {
        let ship = self.ship_id()?;
        let (ship_pose, _) = *self.pilot.seen.get(&ship)?;
        match area {
            Ship => Some((ship, ship_pose)),
            Hangar => {
                let homes = self.places.iter().filter(|(_, (name, p))| name == "corrin_hangar" && p.frame == ship_pose.frame);
                homes.map(|(id, (_, p))| (*id, *p)).min_by(|a, b| a.1.pos.distance(ship_pose.pos).total_cmp(&b.1.pos.distance(ship_pose.pos)))
            }
            Vantry => self.places.iter().find(|(_, (name, _))| name == "vantry").map(|(id, (_, p))| (*id, *p)),
        }
    }

    /// Where a pose is in an area's axes.
    fn axes(&self, area: Area, pose: &Pose) -> Option<DVec3> {
        let (id, of) = self.area(area)?;
        let pose = match pose.frame {
            FrameId::Interior(ship) if area == Ship && ship == id => return Some(pose.pos),
            FrameId::Interior(ship) => pose.out_of(&self.pilot.seen.get(&ship)?.0),
            _ => *pose,
        };
        let (p, _) = self.world.change_frame(&pose, &Velocity::default(), of.frame, self.tick)?;
        Some(of.rot.inverse() * (p.pos - of.pos))
    }

    fn go_to_crate(&mut self, now: u64, id: EntityId) -> (Control, Ask) {
        let take = ("taking the crate", Action::PickUp { item: id });
        let Some((me, ..)) = self.me else { return (Control::None, None) };
        let at = self.pilot.seen.get(&id).map(|(p, _)| *p);
        if at.is_some_and(|p| p.frame == me.frame && p.pos.distance(me.pos) < 1.6) {
            return (Control::None, Some(take));
        }
        let spots = |area| at.and_then(|p| self.axes(area, &p)).map(|p| (area, p));
        // The spot nearest to it that we know how to reach.
        let near = [Ship, Hangar, Vantry].into_iter().filter_map(spots).flat_map(|(area, p)| {
            SPOTS.iter().filter(move |s| s.area == area).map(move |s| (s.name, apart(s.at, p)))
        });
        let Some((name, far)) = near.min_by(|a, b| a.1.total_cmp(&b.1)) else { return (Control::None, None) };
        if self.last == Some(find(name)) && far > 2.0 {
            // The last few steps have no spot of their own.
            let area = SPOTS[find(name)].area;
            if let (Some(to), Some(here)) = (at.and_then(|p| self.axes(area, &p)), self.axes(area, &me)) {
                if to.distance(here) < 1.6 {
                    return (Control::None, Some(take));
                }
                return (self.walk(area, to), None);
            }
        }
        self.go(now, name, take)
    }

    /// Walks to a spot by the known ways, opening doors, then asks for something there.
    fn go(&mut self, now: u64, to: &str, then: (&'static str, Action)) -> (Control, Ask) {
        let Some((me, ..)) = self.me else { return (Control::None, None) };
        let far = |s: &Self, i: usize| s.axes(SPOTS[i].area, &me).map_or(f64::MAX, |p| apart(p, SPOTS[i].at));
        let last = match self.last {
            Some(last) => last,
            None if self.midway(&me, find(to)).is_some() => {
                self.last = self.midway(&me, find(to));
                self.last.expect("just found")
            }
            None => {
                let mut near: Vec<_> = (0..SPOTS.len()).collect();
                near.sort_by(|a, b| far(self, *a).total_cmp(&far(self, *b)));
                // Something may stand in the way of the nearest, such as a leg of the ship.
                self.lost += 1;
                let near = near[self.lost / (10 * TICK_HZ as usize) % 4];
                if far(self, near) > THERE * 2.0 {
                    return (self.walk(SPOTS[near].area, SPOTS[near].at), None);
                }
                self.last = Some(near);
                self.lost = 0;
                near
            }
        };
        let to = find(to);
        if last == to {
            let near = far(self, to) < THERE * 2.0;
            return if near { (self.walk(SPOTS[to].area, SPOTS[to].at), Some(then)) } else { (self.walk(SPOTS[to].area, SPOTS[to].at), None) };
        }
        let Some((next, door)) = self.next(last, to) else {
            self.last = None;
            return (Control::None, None);
        };
        if let Some(door) = door {
            let area = if door == "door_flat" { Hangar } else if door == "door_clinic" { Vantry } else { Ship };
            let Some((target, _)) = self.area(area) else { return (Control::None, None) };
            match self.doors.get(&(target, door.to_owned())) {
                Some(since) if now > since + DOOR_TICKS => {}
                Some(_) => return (self.walk(SPOTS[last].area, SPOTS[last].at), None),
                None => {
                    let ours = (now / 30 + self.turn).is_multiple_of(4);
                    let press = ours.then(|| ("opening a door", Action::Interact { target, point: door.into() }));
                    return (self.walk(SPOTS[last].area, SPOTS[last].at), press);
                }
            }
        }
        if far(self, next) < THERE {
            self.last = Some(next);
        }
        (self.walk(SPOTS[next].area, SPOTS[next].at), None)
    }

    /// Where a spot is in the axes of any area.
    fn spot_in(&self, i: usize, area: Area) -> Option<DVec3> {
        let s = &SPOTS[i];
        if s.area == area {
            return Some(s.at);
        }
        let (_, of) = self.area(s.area)?;
        self.axes(area, &Pose { frame: of.frame, pos: of.pos + of.rot * s.at, rot: DQuat::IDENTITY })
    }

    /// The spot we have come from, when we find ourselves between two of them. Going back to the
    /// nearest one first can take longer than the server stays up.
    fn midway(&self, me: &Pose, to: usize) -> Option<usize> {
        WAYS.iter().chain(&WAYS_IN_TOWN).filter(|(_, _, door)| door.is_none()).map(|(a, b, _)| (find(a), find(b))).find_map(|(a, b)| {
            let here = self.axes(SPOTS[a].area, me)?;
            let (from, line) = (SPOTS[a].at, self.spot_in(b, SPOTS[a].area)? - SPOTS[a].at);
            let on = from + line * ((here - from).dot(line) / line.length_squared()).clamp(0.0, 1.0);
            if apart(here, on) > THERE * 2.0 {
                return None;
            }
            let next = |from: usize| (from != to).then(|| self.next(from, to)).flatten().map(|n| n.0);
            // Neither, when it is another pad's road.
            if next(a) == Some(b) { Some(a) } else { (next(b) == Some(a)).then_some(b) }
        })
    }

    /// The next spot on the shortest way, and the door before it.
    fn next(&self, from: usize, to: usize) -> Option<(usize, Option<&'static str>)> {
        let ways = || WAYS.iter().chain(&WAYS_IN_TOWN).flat_map(|(a, b, door)| [(find(a), find(b), *door), (find(b), find(a), *door)]);
        // Each pad has its own way into town, so only the one that starts beside the ship is real.
        let real = |a: usize, b: usize| {
            let at = |i: usize| -> Option<DVec3> {
                let (_, of) = self.area(SPOTS[i].area)?;
                let p = Pose { frame: of.frame, pos: of.pos + of.rot * SPOTS[i].at, rot: DQuat::IDENTITY };
                self.world.change_frame(&p, &Velocity::default(), FrameId::System, self.tick).map(|(p, _)| p.pos)
            };
            let foot = find("ramp foot");
            if a != foot && b != foot || SPOTS[a].area == SPOTS[b].area {
                return at(a).is_some() && at(b).is_some();
            }
            let other = if a == foot { b } else { a };
            let Some(from) = at(foot) else { return false };
            let far = |i: usize| at(i).map_or(f64::MAX, |p| p.distance(from));
            let rivals = ["street", "pad 2 road", "pad 3 road", "pad 4 road"].map(find);
            far(other) < 1_000.0 && (!rivals.contains(&other) || rivals.into_iter().all(|r| far(r) >= far(other) || (r != other && other == find("street") && far(r) > 45.0)))
        };
        let mut came = HashMap::from([(from, (from, None))]);
        let mut queue = VecDeque::from([from]);
        while let Some(at) = queue.pop_front() {
            if at == to {
                break;
            }
            for (a, b, door) in ways().filter(|w| w.0 == at) {
                if !came.contains_key(&b) && real(a, b) {
                    came.insert(b, (at, door));
                    queue.push_back(b);
                }
            }
        }
        let mut step = to;
        loop {
            let (before, door) = *came.get(&step)?;
            if before == from {
                return Some((step, door));
            }
            step = before;
        }
    }

    /// Heads for a point in an area's axes, slowing down for it.
    fn walk(&self, area: Area, to: DVec3) -> Control {
        let Some((me, vel, look)) = self.me else { return Control::None };
        let Some((_, of)) = self.area(area) else { return Control::None };
        let Some(here) = self.axes(area, &me) else { return Control::None };
        // Turns the area's axes into those of the frame we are in.
        let turn = match me.frame {
            FrameId::Interior(ship) => {
                let Some((ship, _)) = self.pilot.seen.get(&ship) else { return Control::None };
                let Some((p, _)) = self.world.change_frame(&of, &Velocity::default(), ship.frame, self.tick) else { return Control::None };
                ship.rot.inverse() * p.rot
            }
            frame => {
                let Some((p, _)) = self.world.change_frame(&of, &Velocity::default(), frame, self.tick) else { return Control::None };
                p.rot
            }
        };
        // What we see is old: allow for how far we have gone since.
        let way = turn * (to - here) - vel * 0.25;
        let view = me.rot * DQuat::from_rotation_y(look.look_yaw.into());
        let way = (view.inverse() * way).with_y(0.0);
        let far = way.length();
        let run = far > 4.0 && look.carrying.is_none() && !matches!(me.frame, FrameId::Interior(_));
        // The view stays where it was, so walking is sideways or backwards as needed.
        Control::Foot(FootInput { move_dir: way.normalize_or_zero() * (far * 1.5).min(1.0), run, ..Default::default() })
    }
}
