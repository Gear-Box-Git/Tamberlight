//! People who are only for show walk from spot to spot. The server says who stands where; how they get there
//! is worked out here, so two players may see someone take another way to the same place.

use crate::view::View;
use glam::{DQuat, DVec3};
use std::{collections::{HashMap, HashSet}, sync::mpsc, thread};
use tl_core::{FrameId, Pose};
use tl_residents::{crowd::Stand, stage::{Near, Spot, Stages}, ways::Ways};

const ACCEL: f64 = 1.6;
/// Radians a second.
const TURN: f64 = 2.6;
/// Seconds to put away what they hold before they set off.
const READY: f64 = 1.3;
/// They wait for somebody this near in front of them, metres.
const ROOM: f64 = 0.95;
/// And after this long they go on all the same, seconds.
const PATIENCE: f64 = 6.0;
/// Nobody turns up in the open nearer than this, metres, unless behind the player.
const OPEN: f64 = 32.0;

/// Somebody who should be standing somewhere.
pub struct Due {
    pub key: String,
    pub spot: Spot,
    /// Where that is now.
    pub at: Pose,
    /// One of the many, who comes from somewhere and goes somewhere. Those with a name are always about.
    pub passing: bool,
}

/// How somebody is drawn: the building they are in, and where in it.
#[derive(Clone, Copy, Debug)]
pub struct Shown {
    pub base: Pose,
    pub at: DVec3,
    pub yaw: f64,
    /// How far the axle is over the floor, on a wheel.
    round: f64,
    pub vel: DVec3,
    /// Standing where they belong, free to do what one does there.
    pub stands: bool,
}

impl Shown {
    /// Which way they stand and face in the building.
    pub fn rot(&self) -> DQuat {
        tl_sim::place::tilt(self.round, self.at) * DQuat::from_rotation_y(self.yaw)
    }
    pub fn pose(&self) -> Pose {
        Pose { pos: self.base.pos + self.base.rot * self.at, rot: self.base.rot * self.rot(), ..self.base }
    }
}

enum Going {
    Stands,
    /// Waits for the way to be worked out.
    Asked,
    Walks { line: Vec<DVec3>, length: f64, gone: f64, speed: f64, ready: f64, waited: f64 },
}

struct Walker {
    place: String,
    spot: Option<Spot>,
    shown: Shown,
    going: Going,
    /// Not seen anywhere until their way in is known.
    hidden: bool,
    /// There is no way to where they are due. They are put there once nobody looks.
    stuck: bool,
    pace: f64,
}

struct Ask {
    key: String,
    place: String,
    from: Vec<DVec3>,
    /// None for the nearest way out.
    to: Option<DVec3>,
}

/// Works out ways in the background: the first in a building takes a second.
struct Guide {
    ask: mpsc::Sender<Ask>,
    found: mpsc::Receiver<(String, Option<Vec<DVec3>>, Option<DVec3>)>,
    exits: mpsc::Receiver<(String, Vec<DVec3>)>,
}

impl Guide {
    fn new(stands: HashMap<String, Vec<DVec3>>) -> Self {
        let (ask, asked) = mpsc::channel::<Ask>();
        let (tell, found) = mpsc::channel();
        let (tell_exits, exits) = mpsc::channel();
        // Ends when the sender goes.
        thread::spawn(move || {
            let mut known: HashMap<String, Option<Ways>> = HashMap::new();
            for a in asked {
                let ways = known.entry(a.place.clone()).or_insert_with(|| {
                    let built = tl_sim::scene().iter().find(|b| b.name == a.place)?;
                    let ways = Ways::new(&built.place, stands.get(&a.place).map_or(&[], Vec::as_slice));
                    let _ = tell_exits.send((a.place.clone(), ways.exits.clone()));
                    Some(ways)
                });
                let way = ways.as_ref().and_then(|w| {
                    let from = a.from.first().copied()?;
                    match a.to {
                        Some(to) => a.from.iter().find_map(|f| w.way(*f, to)),
                        None => {
                            let mut out = w.exits.clone();
                            out.sort_by(|a, b| a.distance(from).total_cmp(&b.distance(from)));
                            out.into_iter().filter(|e| e.distance(from) > 3.0).find_map(|e| w.way(from, e))
                        }
                    }
                });
                if tell.send((a.key, way, a.to)).is_err() {
                    return;
                }
            }
        });
        Self { ask, found, exits }
    }
}

#[derive(Default)]
pub struct Strolls {
    guide: Option<Guide>,
    /// Ways out of each building, once known.
    exits: HashMap<String, Vec<DVec3>>,
    asked: HashSet<String>,
    who: HashMap<String, Walker>,
    then: f64,
}

fn building(spot: &Spot) -> Option<&str> {
    match &spot.near {
        Near::Place(p) => Some(p),
        Near::Body(_) => None,
    }
}

/// How far the axle is over a building's floor, if it is on a wheel.
fn round(building: Option<&str>) -> f64 {
    let built = building.and_then(|name| tl_sim::scene().iter().find(|b| b.name == name));
    built.map_or(0.0, |b| b.place.round)
}

/// The building a spot is in, from where the spot is.
fn base_of(spot: &Spot, at: &Pose) -> Pose {
    let lean = tl_sim::place::tilt(round(building(spot)), DVec3::from(spot.at));
    let rot = at.rot * DQuat::from_rotation_y(-spot.yaw.to_radians()) * lean.inverse();
    Pose { pos: at.pos - rot * DVec3::from(spot.at), rot, ..*at }
}

fn bend(a: f64) -> f64 {
    (a + std::f64::consts::PI).rem_euclid(std::f64::consts::TAU) - std::f64::consts::PI
}

fn along(line: &[DVec3], mut d: f64) -> DVec3 {
    for w in line.windows(2) {
        let part = w[0].distance(w[1]);
        if d <= part {
            return w[0].lerp(w[1], d.max(0.0) / part.max(1e-9));
        }
        d -= part;
    }
    line[line.len() - 1]
}

impl Strolls {
    pub fn start(stands: &[Stand], stages: &Stages) -> Self {
        let mut all: HashMap<String, Vec<DVec3>> = HashMap::new();
        let named = stages.looks.values().flat_map(|l| l.home.iter().chain(&l.evening));
        for s in stands.iter().map(|s| &s.spot).chain(named) {
            all.entry(building(s).unwrap_or_default().into()).or_default().push(s.at.into());
        }
        Self { guide: Some(Guide::new(all)), ..Self::default() }
    }

    pub fn forget(&mut self) {
        self.who.clear();
    }

    /// Brings everyone up to date with who is due where. `me` is the player, in the open. `seen` are the keys
    /// of those in the player's sight, who may not vanish or jump. `fresh` when the player has only just come.
    /// Gives the keys of all there are to draw.
    pub fn sync(&mut self, view: &View, me: &Pose, due: &[Due], seen: &[String], fresh: bool) -> Vec<String> {
        while let Some((place, out)) = self.guide.as_ref().and_then(|g| g.exits.try_recv().ok()) {
            self.exits.insert(place, out);
        }
        let apart = |p: DVec3, base: &Pose| {
            let here = view.seen_from(*me, base.frame)?;
            let to = base.pos + base.rot * p - here.pos;
            Some((to.length(), to.normalize_or_zero().dot(here.forward())))
        };
        let unseen = |p: DVec3, base: &Pose| apart(p, base).is_none_or(|(far, ahead)| far > OPEN || (ahead < -0.1 && far > 3.0));
        for d in due {
            let base = base_of(&d.spot, &d.at);
            let place = building(&d.spot).unwrap_or_default();
            let (goal, yaw) = (DVec3::from(d.spot.at), d.spot.yaw.to_radians());
            let shown = Shown { base, at: goal, yaw, round: round(building(&d.spot)), vel: DVec3::ZERO, stands: true };
            let new = |hidden, going| Walker { place: place.into(), spot: Some(d.spot.clone()), shown, going, hidden, stuck: false, pace: 1.1 + f64::from(d.key.bytes().map(u32::from).sum::<u32>() % 10) * 0.035 };
            if !place.is_empty() && self.asked.insert(place.into()) {
                // So that the ways are ready before somebody sets off.
                self.ask("", place, vec![goal], None);
            }
            let Some(w) = self.who.get_mut(&d.key) else {
                if fresh || !d.passing || unseen(goal, &base) {
                    self.who.insert(d.key.clone(), new(false, Going::Stands));
                    continue;
                }
                let mut from: Vec<DVec3> = self.exits.get(place).into_iter().flatten().copied().filter(|e| e.distance(goal) > 2.0 && unseen(*e, &base)).collect();
                from.sort_by(|a, b| a.distance(goal).total_cmp(&b.distance(goal)));
                if !from.is_empty() {
                    self.who.insert(d.key.clone(), new(true, Going::Asked));
                    self.ask(&d.key, place, from, Some(goal));
                }
                continue;
            };
            let moved = w.shown.base.frame != base.frame || w.shown.base.pos.distance(base.pos) > 1.0;
            if moved && !seen.contains(&d.key) {
                *w = new(false, Going::Stands);
                continue;
            }
            if w.stuck {
                if !seen.contains(&d.key) {
                    *w = new(false, Going::Stands);
                }
                continue;
            }
            if w.spot.as_ref() == Some(&d.spot) || moved {
                w.hidden &= matches!(w.going, Going::Asked) || !unseen(goal, &base);
                continue;
            }
            // Somewhere else than before.
            let (same, from, hidden) = (w.place == place, w.shown.at, w.hidden);
            if hidden || !same || fresh {
                if hidden || fresh || !seen.contains(&d.key) {
                    *w = new(false, Going::Stands);
                    w.hidden = hidden && !unseen(goal, &base);
                }
                continue;
            }
            w.spot = Some(d.spot.clone());
            w.going = Going::Asked;
            (w.shown.vel, w.shown.stands) = (DVec3::ZERO, false);
            self.ask(&d.key, place, vec![from], Some(goal));
        }
        // Those who are due nowhere walk out, and go once nobody looks.
        let wanted: HashSet<&str> = due.iter().map(|d| d.key.as_str()).collect();
        let gone: Vec<String> = self.who.iter().filter(|(k, _)| !wanted.contains(k.as_str())).map(|(k, _)| k.clone()).collect();
        for key in gone {
            let w = &self.who[&key];
            if w.hidden || fresh || !seen.contains(&key) {
                self.who.remove(&key);
            } else if w.spot.is_some() {
                let (place, from) = (w.place.clone(), w.shown.at);
                let w = self.who.get_mut(&key).expect("just read");
                (w.spot, w.going, w.shown.vel, w.shown.stands) = (None, Going::Asked, DVec3::ZERO, false);
                self.ask(&key, &place, vec![from], None);
            }
        }
        self.who.iter().filter(|(_, w)| !w.hidden).map(|(k, _)| k.clone()).collect()
    }

    fn ask(&self, key: &str, place: &str, from: Vec<DVec3>, to: Option<DVec3>) {
        if let Some(g) = &self.guide {
            let _ = g.ask.send(Ask { key: key.into(), place: place.into(), from, to });
        }
    }

    /// Somebody a story has put somewhere, who is no longer ours to move.
    pub fn leave_be(&mut self, key: &str) {
        self.who.remove(key);
    }

    pub fn shown(&self, key: &str) -> Option<Shown> {
        self.who.get(key).map(|w| w.shown)
    }
    /// Standing where the server has them, so that they can be talked to.
    pub fn is_there(&self, key: &str) -> bool {
        self.who.get(key).is_none_or(|w| w.shown.stands && w.spot.is_some())
    }

    /// Everyone walks on. `now` is in seconds.
    pub fn step(&mut self, view: &View, me: Option<&Pose>, now: f64) {
        let dt = (now - std::mem::replace(&mut self.then, now)).clamp(0.0, 0.1);
        while let Some((key, way, to)) = self.guide.as_ref().and_then(|g| g.found.try_recv().ok()) {
            let Some(w) = self.who.get_mut(&key).filter(|w| matches!(w.going, Going::Asked)) else { continue };
            // An answer to what was asked before they changed their mind.
            if w.spot.as_ref().map(|s| DVec3::from(s.at)) != to {
                continue;
            }
            match way {
                Some(line) => {
                    let length = line.windows(2).map(|p| p[0].distance(p[1])).sum();
                    if w.hidden {
                        w.shown.at = line[0];
                        let way = along(&line, 0.6) - line[0];
                        w.shown.yaw = f64::atan2(-way.x, -way.z);
                    }
                    let ready = if w.hidden { 0.0 } else { READY };
                    (w.hidden, w.shown.stands) = (false, false);
                    w.going = Going::Walks { line, length, gone: 0.0, speed: 0.0, ready, waited: 0.0 };
                }
                // No way there: they stay until nobody looks, and are then put where they belong.
                None if w.hidden => w.going = Going::Stands,
                None => (w.stuck, w.spot, w.going) = (w.spot.is_some(), None, Going::Stands),
            }
        }
        let mut all: Vec<(String, FrameId, DVec3)> = self.who.iter().filter(|(_, w)| !w.hidden).map(|(k, w)| (k.clone(), w.shown.base.frame, w.shown.base.pos + w.shown.base.rot * w.shown.at)).collect();
        all.sort_by(|a, b| a.0.cmp(&b.0));
        for (key, w) in &mut self.who {
            let Going::Walks { line, length, gone, speed, ready, waited } = &mut w.going else { continue };
            if *ready > 0.0 {
                *ready -= dt;
                continue;
            }
            let s = &mut w.shown;
            let left = *length - *gone;
            let ahead = along(line, *gone + 0.5) - along(line, *gone - 0.05);
            let arrived = left < 0.02;
            let to = if arrived { w.spot.as_ref().map_or(s.yaw, |p| p.yaw.to_radians()) } else { f64::atan2(-ahead.x, -ahead.z) };
            let off = bend(to - s.yaw);
            s.yaw = bend(s.yaw + off.clamp(-TURN * dt, TURN * dt));
            if arrived {
                s.at = line[line.len() - 1];
                (s.vel, *speed) = (DVec3::ZERO, 0.0);
                if off.abs() < 0.02 {
                    s.stands = w.spot.is_some();
                    w.going = Going::Stands;
                }
                continue;
            }
            // Somebody in the way: the player first, then whoever's name comes first.
            let here = s.base.pos + s.base.rot * s.at;
            let nose = s.base.rot * ahead.with_y(0.0).normalize_or_zero();
            let blocks = |p: DVec3| {
                let to = p - here;
                let d = to.length();
                d < ROOM && d > 1e-6 && to.dot(nose) > 0.55 * d
            };
            let player = me.and_then(|m| view.seen_from(*m, s.base.frame)).is_some_and(|m| blocks(m.pos));
            let other = all.iter().any(|(k, f, p)| k < key && *f == s.base.frame && blocks(*p));
            let held = (player || other) && *waited < PATIENCE;
            *waited = if held { *waited + dt } else if player || other { *waited } else { 0.0 };
            let top = if held || off.abs() > 0.9 { 0.0 } else { w.pace.min((2.0 * ACCEL * left).sqrt().max(0.08)) };
            *speed += (top - *speed).clamp(-ACCEL * 2.0 * dt, ACCEL * dt);
            let before = s.at;
            *gone = (*gone + *speed * dt).min(*length);
            s.at = along(line, *gone);
            s.vel = if dt > 0.0 { (s.at - before).normalize_or_zero() * *speed } else { s.vel };
        }
    }
}
