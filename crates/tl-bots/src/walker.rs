//! Finds the way on foot between the Tern's cockpit, its hold, the hangar and the clinic at Vantry,
//! opening doors as it goes. It steers by what it last saw, as a player does.

use glam::{DQuat, DVec3};
use std::ops::Range;
use tl_core::{msg::FootInput, person::PersonVisible, FrameId, Pose, TICK_HZ};

/// A spot in the axes of the ship or of the town.
type Spot = (f64, f64, f64);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Whose {
    Ship,
    Hangar,
    Town,
}

/// A door that must be open to go on, and the ticks it takes to open.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Door {
    pub of: Whose,
    pub name: &'static str,
    pub ticks: u64,
}

#[derive(Clone, Copy, Debug)]
enum Leg {
    Go(DVec3),
    Open(Door),
}

const fn door(of: Whose, name: &'static str, ticks: u64) -> Door {
    Door { of, name, ticks }
}
const COCKPIT: Door = door(Whose::Ship, "door_cockpit", 40);
const HOLD: Door = door(Whose::Ship, "door_hold", 40);
const AIRLOCK: Door = door(Whose::Ship, "door_airlock", 40);
const RAMP: Door = door(Whose::Ship, "door_cargo", 200);
const CLINIC: Door = door(Whose::Town, "door_clinic", 45);

/// From the pilot's seat to the ground beside the ramp. The door is the one between a spot and the next.
const INSIDE: [(Spot, Option<Door>); 12] = [
    ((0.0, 1.15, -16.4), None),
    ((0.0, 1.15, -15.0), Some(COCKPIT)),
    ((0.0, 0.25, -13.0), None),
    ((0.0, 0.25, -9.6), None),
    ((-1.75, 0.25, -9.6), None),
    ((-1.75, -2.05, -13.6), None),
    ((0.6, -2.05, -13.2), None),
    ((0.6, -2.05, -11.3), Some(HOLD)),
    ((0.6, -2.05, -9.6), None),
    ((-1.2, -2.05, -9.0), Some(RAMP)),
    ((-9.8, -4.0, -9.0), None),
    ((-12.0, -4.0, -9.0), None),
];
/// Beside the ramp, on the deck of the hold.
const DECK: usize = 9;
/// Outside the airlock, and in it. No way leads through there, but somebody lost may be shut in.
const DOCKSIDE: usize = 6;
const LOCK: Spot = (0.6, -2.05, -15.0);
/// Round the outside, clear of the wings and inside the fence of a pad.
const ROUND: [(f64, f64); 7] = [(-12.0, -9.0), (-12.0, 17.0), (0.0, 22.3), (12.8, 16.5), (14.5, -17.0), (0.0, -22.3), (-12.0, -17.0)];
/// From the flat where new players start to the hangar floor, in the hangar's axes.
const FLAT: [(Spot, Option<Door>); 3] = [((26.4, 0.0, 20.0), None), ((24.2, 0.0, 14.6), Some(door(Whose::Hangar, "door_flat", 30))), ((20.5, 0.0, 14.6), None)];
/// The fenced road at Vantry from the far pads to the near end of the street, north and south.
const ROAD: f64 = 23.0;
const NORTH: [f64; 8] = [128.5, 126.0, 95.0, 91.5, 64.5, 61.0, 27.0, 8.0];
const SOUTH: [f64; 4] = [-64.5, -61.0, -27.0, -8.0];
/// From the edge of the port at Vantry to the counter.
const STREET: [(Spot, Option<Door>); 6] = [
    ((29.0, 0.0, 0.0), None),
    ((60.0, 0.3, 0.0), None),
    ((69.0, 0.3, 0.6), Some(CLINIC)),
    ((69.0, 0.3, 2.4), None),
    ((69.0, 0.3, 4.2), None),
    ((71.0, 0.3, 6.0), None),
];

fn at(s: Spot) -> DVec3 {
    DVec3::new(s.0, s.1, s.2)
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Goal {
    Seat,
    /// By the cargo bays.
    Bays,
    /// Within reach of a crate lying here, in the axes of the place.
    Crate { at: DVec3, aboard: bool },
    Counter,
}

impl Goal {
    /// Rounding moves a crate a hair from tick to tick.
    fn same(self, other: Self) -> bool {
        match (self, other) {
            (Goal::Crate { at: a, aboard: x }, Goal::Crate { at: b, aboard: y }) => x == y && a.distance(b) < 0.1,
            _ => self == other,
        }
    }
}

/// What it needs to see. Poses are all in the frame of the place the ship stands in.
pub struct Sight<'a> {
    pub now: u64,
    pub me: Pose,
    pub looks: PersonVisible,
    pub ship: Pose,
    /// The hangar the ship is in, if it is in one.
    pub hangar: Option<Pose>,
    pub aboard: bool,
    /// The tick at which a door was last told to open, if it is open or opening.
    pub opened: &'a dyn Fn(Door) -> Option<u64>,
}

pub enum Step {
    Walk(FootInput),
    Use(Door),
    Arrived,
}

#[derive(Debug, Default)]
pub struct Walker {
    goal: Option<Goal>,
    legs: Vec<Leg>,
    yaw: f64,
    /// Nearest yet to the next spot, and when.
    best: (f64, u64),
    /// Times in a row that the way was blocked. Each time it makes for the next nearest spot.
    blocked: usize,
    /// Crates are approached from the nearest spot, or from the next ones if that did not do.
    side: usize,
}

impl Walker {
    pub fn step(&mut self, goal: Goal, s: &Sight) -> Step {
        if !matches!(goal, Goal::Crate { .. }) {
            self.side = 0;
        }
        if !self.goal.is_some_and(|g| g.same(goal)) {
            self.plan(goal, s);
        }
        // Near enough. Crates are solid, so it may not get to where it meant to stand.
        let no_door = self.legs.iter().all(|l| matches!(l, Leg::Go(_)));
        if matches!(goal, Goal::Crate { at, .. } if no_door && self.side == 0 && at.distance(s.me.pos) < 1.9) {
            self.goal = None;
            return Step::Arrived;
        }
        loop {
            match self.legs.first() {
                None => {
                    self.goal = None;
                    return Step::Arrived;
                }
                Some(Leg::Open(d)) => match (s.opened)(*d) {
                    None => return Step::Use(*d),
                    Some(t) if s.now < t + d.ticks => return Step::Walk(self.stand()),
                    Some(_) => {}
                },
                Some(Leg::Go(to)) => {
                    let up = s.me.up();
                    let way = *to - s.me.pos;
                    let way = way - up * way.dot(up);
                    let far = way.length();
                    if far >= 0.25 {
                        if far < self.best.0 - 0.1 {
                            self.best = (far, s.now);
                        }
                        // Blocked: look again from here.
                        if s.now > self.best.1 + 10 * u64::from(TICK_HZ) {
                            self.goal = None;
                            self.blocked = (self.blocked + 1) % 3;
                            self.side += usize::from(self.side > 0 || self.legs.len() == 1);
                        }
                        return Step::Walk(self.towards(way, far, s));
                    }
                }
            }
            self.legs.remove(0);
            self.best = (f64::INFINITY, s.now);
        }
    }

    /// Something is between us and what we reach for, such as a fence post beside a dropped crate.
    pub fn try_another_side(&mut self) {
        self.side += 1;
        self.goal = None;
    }

    pub fn start_again(self) -> Self {
        Self { side: self.side, ..Self::default() }
    }

    pub fn stand(&self) -> FootInput {
        FootInput { yaw: self.yaw, ..Default::default() }
    }

    /// Turns to face the way and walks along it. The server turns the view by changes in `yaw`. Slowly,
    /// or on a long line it would still be turning on old news.
    fn towards(&mut self, way: DVec3, far: f64, s: &Sight) -> FootInput {
        let view = s.me.rot * DQuat::from_rotation_y(f64::from(s.looks.look_yaw));
        let way = (view.inverse() * way).with_y(0.0).normalize_or_zero();
        let off = (-way.x).atan2(-way.z);
        self.yaw += off * 0.05;
        // Walking while turning swings wide, and misses doorways.
        if off.abs() > 0.3 {
            return self.stand();
        }
        // Small steps at the end, since what it sees is a moment old.
        FootInput { move_dir: way * (far / 2.5).clamp(0.2, 1.0), run: far > 8.0, ..self.stand() }
    }

    fn plan(&mut self, goal: Goal, s: &Sight) {
        self.goal = Some(goal);
        self.best = (f64::INFINITY, s.now);
        let out = |p: DVec3| s.ship.pos + s.ship.rot * p;
        let mut map = Map::default();
        let inside = map.chain(INSIDE.iter().map(|(p, d)| (out(at(*p)), *d)));
        let aisle = map.chain([-8.0, -5.0, -1.8, 1.0].map(|z| (out(DVec3::new(0.0, -2.05, z)), None)));
        map.link(inside.start + DECK, aisle.start, None);
        map.spots.push(out(at(LOCK)));
        map.link(map.spots.len() - 1, inside.start + DOCKSIDE, Some(AIRLOCK));
        let ring = map.chain(ROUND.iter().map(|(x, z)| (out(DVec3::new(*x, -4.0, *z)), None)));
        map.link(ring.start, ring.end - 1, None);
        map.link(ring.start, inside.end - 1, None);
        let mut flat = 0..0;
        if let Some(h) = s.hangar {
            flat = map.chain(FLAT.iter().map(|(p, d)| (h.pos + h.rot * at(*p), *d)));
            map.link(flat.end - 1, map.nearest(ring.clone(), map.spots[flat.end - 1], 0), None);
        }
        let mut ground = ring.clone();
        let mut counter = 0;
        if s.ship.frame == FrameId::Body(tl_world::body::VANTRY) {
            let street = map.chain(STREET.iter().map(|(p, d)| (at(*p), *d)));
            for road in [&NORTH[..], &SOUTH[..]] {
                let road = map.chain(road.iter().map(|z| (DVec3::new(ROAD, 0.0, *z), None)));
                map.link(road.end - 1, street.start, None);
                ground.end = road.end;
            }
            // The way off this pad.
            let apart = |i: usize| map.spots[map.nearest(ring.clone(), map.spots[i], 0)].distance(map.spots[i]);
            let off = (ring.end..ground.end).min_by(|a, b| apart(*a).total_cmp(&apart(*b))).expect("some spots");
            map.link(map.nearest(ring.clone(), map.spots[off], 0), off, None);
            counter = street.end - 1;
        }
        let end = match goal {
            Goal::Seat => inside.start,
            Goal::Bays => aisle.start + 2,
            Goal::Counter => counter,
            // Lying in the doorway of the ramp, which may have shut on it.
            Goal::Crate { at, aboard: true } if (s.ship.rot.inverse() * (at - s.ship.pos)).x < -2.3 => {
                map.spots.push(map.spots[inside.start + DECK]);
                map.link(inside.start + DECK, map.spots.len() - 1, Some(RAMP));
                map.spots.len() - 1
            }
            Goal::Crate { at, aboard } => {
                let beside = if aboard { map.nearest(aisle, at, self.side % 3) } else {
                    // Left lying in the flat or its doorway. The spot outside it is clear of the things round the ship.
                    let indoors = flat.clone().filter(|i| *i + 1 == flat.end || map.spots[*i].distance(at) < 6.0);
                    map.nearest(ground.clone().chain(indoors), at, self.side % 3)
                };
                let to = map.spots[beside] - at;
                // The aisle passes within reach of every bay.
                let here = if aboard { map.spots[beside] } else { at + to.clamp_length_max(1.3) };
                map.spots.push(here);
                map.link(beside, map.spots.len() - 1, None);
                map.spots.len() - 1
            }
        };
        let start = if s.aboard { map.nearest(0..ground.start, s.me.pos, self.blocked) } else { map.nearest((inside.end - 2..inside.end).chain(ground).chain(flat), s.me.pos, self.blocked) };
        self.legs = map.way(start, end);
        // Part of the way along already: no going back to where it starts.
        if let (0, [Leg::Go(a), Leg::Go(b), ..]) = (self.blocked, &self.legs[..]) {
            let along = *b - *a;
            let t = (s.me.pos - *a).dot(along) / along.length_squared().max(1e-6);
            // It may be standing on its crate, but not on the deck above.
            let off = s.me.pos - (*a + along * t);
            let high = off.dot(s.me.up());
            if t > 0.0 && t < 1.0 && high.abs() < 1.0 && (off - s.me.up() * high).length() < 0.5 {
                self.legs.remove(0);
            }
        }
    }
}

/// Spots, and which can be walked between.
#[derive(Default)]
struct Map {
    spots: Vec<DVec3>,
    links: Vec<(usize, usize, Option<Door>)>,
}

impl Map {
    fn link(&mut self, a: usize, b: usize, door: Option<Door>) {
        self.links.push((a, b, door));
    }
    /// Spots in a row, each with the door between it and the next.
    fn chain(&mut self, row: impl IntoIterator<Item = (DVec3, Option<Door>)>) -> Range<usize> {
        let first = self.spots.len();
        let mut before = None;
        for (p, door) in row {
            let i = self.spots.len();
            self.spots.push(p);
            if let Some(d) = before.replace(door) {
                self.link(i - 1, i, d);
            }
        }
        first..self.spots.len()
    }
    /// Everything here stands upright in the place's axes. A floor up or down is a long way off.
    /// `not` passes over that many nearer ones.
    fn nearest(&self, among: impl IntoIterator<Item = usize>, to: DVec3, not: usize) -> usize {
        let far = |i: &usize| ((self.spots[*i] - to) * DVec3::new(1.0, 4.0, 1.0)).length();
        let mut all: Vec<usize> = among.into_iter().collect();
        all.sort_by(|a, b| far(a).total_cmp(&far(b)));
        all[not.min(all.len() - 1)]
    }
    fn way(&self, from: usize, to: usize) -> Vec<Leg> {
        // Distance to the goal from every spot, and the link to take there.
        let mut left = vec![(f64::INFINITY, None); self.spots.len()];
        left[to].0 = 0.0;
        for _ in 0..self.spots.len() {
            for (a, b, door) in &self.links {
                let far = self.spots[*a].distance(self.spots[*b]);
                for (a, b) in [(*a, *b), (*b, *a)] {
                    if left[b].0 + far < left[a].0 {
                        left[a] = (left[b].0 + far, Some((b, *door)));
                    }
                }
            }
        }
        let mut legs = vec![Leg::Go(self.spots[from])];
        let mut i = from;
        while let Some((next, door)) = left[i].1 {
            legs.extend(door.map(Leg::Open));
            legs.push(Leg::Go(self.spots[next]));
            i = next;
        }
        legs
    }
}
