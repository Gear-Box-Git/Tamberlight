//! Animals in the world, off unless switched on. How they think is in `tl_animals`; this gives them
//! ground to stand on, tells them who is about, and works out what players see, feel and learn.

use glam::{DQuat, DVec3};
use std::collections::{BTreeMap, BTreeSet};
use tl_animals::{Animal, AnimalId, Catalogue, Event, FieldNotes, Ground, Habitat, Kind, Presence, PresenceKind, Region, Site, Wildlife};
use tl_core::{
    animal::{AnimalCard, AnimalNews},
    msg::{EntityKind, EntityState, GameEvent},
    AccountId, EntityId, FrameId, Pose, Tick, Velocity, TICK_DT,
};
use tl_ledger::RecordChange;
use tl_sim::{scene, spots::Berth, Around};
use tl_world::{cave::Cave, ground, Environment, World};

pub const KIND_NOTES: &str = "field_notes";
/// They move once in this many ticks, as often as players are told.
const EVERY: u64 = 2;
/// Where nobody is near, once in this many, only to grow hungry and be born.
const IDLE: u64 = 30;
/// A little further to lose one than to find it. More than `sight` allows, so that it decides.
const LINGER: f64 = 1.15;
/// Nothing wild comes this close to the middle of a town or outpost, or of a player's base, metres.
const TOWN: f64 = 260.0;
const BASE: f64 = 70.0;
/// How upright ground has to be for hooves, for claws and for the giant, as a cosine.
const HOOVES: f64 = 0.88;
const GIANT: f64 = 0.86;
/// Metres of tunnel between a cave's mouth and the nearest crab.
const MOUTH: f64 = 7.0;
/// An eel keeps its middle this far from rock, and its back this deep.
const EEL: (f64, f64) = (1.5, 0.8);
/// Metres over the clouds that drifters keep to.
const CLOUDS: (f64, f64) = (150.0, 9_000.0);
/// Ticks between two looks of a scanner, and what it takes for an animal to be in the middle of it.
const SCAN: u64 = 6;
const AIM: f64 = 0.07;
/// A ship's own scanner looks straight ahead of her.
const NOSE: f64 = 0.16;
/// Ticks between two tellings of the same notes.
const TELL: u64 = 15;

/// Someone or something an animal may notice.
#[derive(Clone, Copy)]
pub struct Visitor {
    pub id: EntityId,
    pub ship: bool,
    pub pose: Pose,
    pub vel: Velocity,
    pub noise: f64,
    /// Someone lying down is left alone.
    pub up: bool,
}

/// A scanner at work.
pub struct Scanner {
    pub who: AccountId,
    pub eyes: Pose,
    /// It is a ship's, looking where she flies.
    pub ship: bool,
}

/// Harm done to someone.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Bite {
    pub who: EntityId,
    pub damage: f64,
    /// Trodden on, not bitten.
    pub crushed: bool,
}

/// An animal that someone near enough could see, as it is now.
pub struct Shown {
    pub state: EntityState,
    pub kind: Kind,
    pub reach: f64,
    of: (usize, AnimalId),
    act: tl_animals::Act,
    act_for: f64,
    heading: DVec3,
}

struct Body {
    id: u16,
    name: String,
    wild: Wildlife,
    /// Towns and bases, and how far off to keep.
    towns: Vec<(DVec3, f64)>,
    bases: Vec<(DVec3, f64)>,
}

pub struct Animals {
    cat: Catalogue,
    bodies: Vec<Body>,
    ids: BTreeMap<(usize, AnimalId), EntityId>,
    shown: Vec<Shown>,
    notes: BTreeMap<AccountId, FieldNotes>,
    told: BTreeMap<AccountId, Tick>,
    unsaved: BTreeSet<AccountId>,
}

impl Shown {
    pub fn alive(&self) -> bool {
        self.act != tl_animals::Act::Dead
    }
}

/// The parts of an animal that a bullet meets, as rods from end to end with a thickness, feet at the
/// origin and nose along -Z.
pub fn shape(kind: Kind) -> &'static [(DVec3, DVec3, f64)] {
    const fn rod(y: f64, front: f64, back: f64, r: f64) -> (DVec3, DVec3, f64) {
        (DVec3::new(0.0, y, front), DVec3::new(0.0, y, back), r)
    }
    match kind {
        Kind::DuneGrazer => const { &[rod(1.45, -0.7, 0.9, 0.5), rod(1.75, -2.0, -0.9, 0.28), rod(0.5, -0.6, 0.8, 0.4)] },
        Kind::PackHunter => const { &[rod(0.75, -0.5, 0.6, 0.2), rod(0.95, -1.0, -0.6, 0.14), rod(0.35, -0.4, 0.5, 0.18)] },
        Kind::CaveCrab => const { &[rod(0.22, -0.15, 0.15, 0.25)] },
        Kind::IceEel => const { &[rod(0.0, -2.1, 2.6, 0.26)] },
        Kind::GasDrifter => const { &[rod(0.0, -4.5, 5.5, 3.0)] },
        Kind::SillGiant => const { &[rod(20.0, -12.0, 12.0, 8.0), rod(8.0, -9.0, -8.0, 7.0), rod(8.0, 8.0, 9.0, 7.0)] },
    }
}

/// Half way up it, metres from its feet.
fn middle(kind: Kind) -> f64 {
    shape(kind)[0].0.y
}

fn account(who: AccountId) -> String {
    format!("{:032x}", who.0)
}

/// One body as the animals on it find it.
struct Land<'a> {
    world: &'a World,
    body: &'a Body,
}

impl Land<'_> {
    fn cave(&self, pos: DVec3) -> Option<&Cave> {
        self.world.caves()?.near(self.body.id, pos, 0.0).next()
    }
    fn wild(&self, pos: DVec3) -> bool {
        self.body.towns.iter().chain(&self.body.bases).all(|(at, r)| at.distance_squared(pos) > r * r)
    }
    fn surface(&self, pos: DVec3) -> Option<Ground> {
        let (h, normal) = self.world.surface(self.body.id, pos)?;
        Some(Ground { point: pos.normalize() * (self.world.body(self.body.id)?.radius + h), normal })
    }
    /// Where something of this kind would be if it were as near as it can get to a place: rock keeps
    /// eels from the last bit of the way to a diver at the bottom.
    fn nearest(&self, pos: DVec3) -> DVec3 {
        let Some(c) = self.cave(pos) else { return pos };
        let mut p = c.local(pos) + DVec3::Y * 0.9;
        if !c.under_water(p) {
            return pos;
        }
        for _ in 0..4 {
            let short = c.field(p) + EEL.0 + 0.05;
            if short > 0.0 {
                p += c.normal(p) * short;
            }
        }
        c.body(p)
    }
}

impl Habitat for Land<'_> {
    fn up(&self, pos: DVec3) -> DVec3 {
        pos.normalize_or(DVec3::Y)
    }

    fn ground(&self, pos: DVec3) -> Option<Ground> {
        if let Some(c) = self.cave(pos) {
            // From knee height, so that a step up is found as well as a step down.
            let p = c.local(pos) + DVec3::Y * 0.4;
            if c.inside(self.world, p) {
                let (point, normal) = c.floor(p)?;
                return Some(Ground { point: c.body(point), normal: c.turn() * normal });
            }
        }
        self.surface(pos)
    }

    /// Still, so that nothing is pushed faster than its legs or fins go.
    fn flow(&self, _: DVec3) -> DVec3 {
        DVec3::ZERO
    }

    fn allowed(&self, kind: Kind, pos: DVec3) -> bool {
        let slope = |need: f64| self.surface(pos).is_some_and(|g| g.normal.dot(pos.normalize_or(DVec3::Y)) > need);
        match kind {
            Kind::DuneGrazer | Kind::PackHunter => self.wild(pos) && slope(HOOVES),
            Kind::SillGiant => self.wild(pos) && slope(GIANT),
            Kind::CaveCrab => self.cave(pos).is_some_and(|c| {
                let p = c.local(pos);
                // Room for its legs, floor under them, and out of the daylight.
                c.field(p + DVec3::Y * 0.55) < -0.38 && c.field(p - DVec3::Y * 0.3) > -0.25 && !c.under_water(p + DVec3::Y * 0.1) && c.depth(p) > MOUTH
            }),
            Kind::IceEel => self.cave(pos).is_some_and(|c| {
                let p = c.local(pos);
                c.under_water(p + DVec3::Y * EEL.1) && c.field(p) < -EEL.0
            }),
            Kind::GasDrifter => self.world.body(self.body.id).is_some_and(|b| (CLOUDS.0..CLOUDS.1).contains(&(pos.length() - b.radius))),
        }
    }
}

fn read((k, v): (String, Vec<u8>)) -> Option<(AccountId, FieldNotes)> {
    match serde_json::from_slice(&v) {
        Ok(n) => Some((AccountId(u128::from_str_radix(&k, 16).ok()?), n)),
        Err(e) => {
            eprintln!("animals: field notes unreadable: {e}");
            None
        }
    }
}

impl Animals {
    pub fn open(data: &std::path::Path, world: &World, saved: Vec<(String, Vec<u8>)>) -> Result<Self, String> {
        let cat = Catalogue::load(&data.join("animals")).map_err(|e| e.to_string())?;
        world.open_caves();
        let mut names: Vec<&str> = cat.plan.sites.iter().map(|s| s.body.as_str()).collect();
        names.sort_unstable();
        names.dedup();
        let mut bodies = Vec::new();
        for (i, name) in names.into_iter().enumerate() {
            let id = world.bodies().iter().find(|b| b.name.eq_ignore_ascii_case(name)).ok_or(format!("animals live on {name}, which is not there"))?.id;
            let here = |p: &Pose| world.change_frame(p, &Velocity::default(), FrameId::Body(id), Tick(0)).map(|(p, _)| p.pos);
            // Only what stands on this body: stations pass by.
            let still = |p: &Pose| p.frame == FrameId::Body(id) || matches!(p.frame, FrameId::Body(b) if world.anchor(b).is_some_and(|a| a.frame == FrameId::Body(id)));
            let towns = scene().iter().filter(|b| still(&b.pose)).filter_map(|b| Some((here(&b.pose)?, TOWN))).collect();
            let mut body = Body { id, name: name.into(), wild: Wildlife::default(), towns, bases: Vec::new() };
            let land = Land { world, body: &body };
            let wild = Wildlife::populate(&cat, name, &land, 0x7a3b_11c5 + i as u64, |s| {
                let home = land.home(s);
                if home.is_none() {
                    eprintln!("animals: no room for {} on {name}", s.kind.file());
                }
                home
            });
            body.wild = wild;
            bodies.push(body);
        }
        Ok(Self { cat, bodies, ids: BTreeMap::new(), shown: Vec::new(), notes: saved.into_iter().filter_map(read).collect(), told: BTreeMap::new(), unsaved: BTreeSet::new() })
    }

    /// They have left for another server, with their notes.
    pub fn moved_away(&mut self, who: AccountId) {
        self.notes.remove(&who);
        self.told.remove(&who);
        self.unsaved.remove(&who);
    }
    pub fn moved_in(&mut self, records: Vec<(String, Vec<u8>)>) {
        self.notes.extend(records.into_iter().filter_map(read));
    }

    /// Whether they move this tick, so that nobody works out who is about for nothing.
    pub fn moves(tick: Tick) -> bool {
        tick.0.is_multiple_of(EVERY)
    }

    /// Where players' bases stand now.
    pub fn bases_are(&mut self, world: &World, bases: &[Pose], tick: Tick) {
        for b in &mut self.bodies {
            let here = |p: &Pose| (p.frame == FrameId::Body(b.id)).then_some(p.pos).or_else(|| Some(world.change_frame(p, &Velocity::default(), FrameId::Body(b.id), tick)?.0.pos));
            b.bases = bases.iter().filter_map(|p| Some((here(p)?, BASE))).collect();
        }
    }

    /// Moves them all. Gives what they did to people, and what everyone who sees one hears.
    pub fn step(&mut self, world: &World, tick: Tick, visitors: &[Visitor], ids: &mut u64) -> (Vec<Bite>, Vec<(EntityId, GameEvent)>) {
        let (mut bites, mut news) = (Vec::new(), Vec::new());
        let before = std::mem::take(&mut self.shown);
        for i in 0..self.bodies.len() {
            let mut wild = std::mem::take(&mut self.bodies[i].wild);
            let land = Land { world, body: &self.bodies[i] };
            let id = land.body.id;
            let reach = world.body(id).map_or(0.0, |b| b.radius + 40_000.0);
            let about: Vec<Presence> = visitors.iter().filter_map(|v| {
                let (p, vel) = world.change_frame(&v.pose, &v.vel, FrameId::Body(id), tick)?;
                (p.pos.length_squared() < reach * reach).then(|| {
                    let cave = land.cave(p.pos).filter(|c| c.inside(world, c.local(p.pos) + DVec3::Y * 0.8));
                    Presence {
                        entity: v.id,
                        kind: if v.ship { PresenceKind::Ship } else { PresenceKind::Person },
                        pos: if v.ship || cave.is_none() { p.pos } else { land.nearest(p.pos) },
                        vel: vel.linear,
                        noise: v.noise,
                        // It is dark in there, so everyone has a lamp on.
                        light: cave.is_some(),
                    }
                })
            }).collect();
            let down: Vec<EntityId> = visitors.iter().filter(|v| !v.up).map(|v| v.id).collect();
            let minds: Vec<Presence> = about.iter().filter(|p| !down.contains(&p.entity)).copied().collect();
            let dt = if about.is_empty() { IDLE } else { EVERY } as f64 * TICK_DT;
            if about.is_empty() && !(tick.0 / EVERY).is_multiple_of(IDLE / EVERY) {
                self.bodies[i].wild = wild;
                continue;
            }
            let was: Vec<(AnimalId, DVec3)> = wild.animals.iter().map(|a| (a.id, a.pos)).collect();
            let mut events = Vec::new();
            wild.step(&self.cat, &land, &minds, dt, &mut events);
            for e in events {
                match e {
                    Event::Struck { target, damage, .. } => bites.push(Bite { who: target, damage, crushed: false }),
                    Event::Footfall { at, radius, damage, .. } => {
                        let under = minds.iter().filter(|p| p.kind == PresenceKind::Person && p.pos.distance(at) < radius);
                        bites.extend(under.map(|p| Bite { who: p.entity, damage, crushed: true }));
                    }
                    // The client sees these in what the animal does.
                    Event::Gas { .. } | Event::IceFell { .. } | Event::Voice { .. } | Event::Died { .. } => {}
                }
            }
            for a in &wild.animals {
                let reach = self.cat.get(a.kind).seen;
                if !about.iter().any(|p| p.pos.distance_squared(a.pos) < (reach * LINGER).powi(2)) {
                    continue;
                }
                let of = (i, a.id);
                let old = before.iter().find(|s| s.of == of);
                let from = was.binary_search_by_key(&a.id, |w| w.0).map_or(a.pos, |w| was[w].1);
                let id = *self.ids.entry(of).or_insert_with(|| {
                    *ids += 1;
                    EntityId(*ids - 1)
                });
                let shown = Shown { state: state(id, a, &land, from, dt, old), kind: a.kind, reach, of, act: a.act, act_for: a.act_for, heading: a.heading };
                if old.is_none_or(|o| o.act != a.act || o.act_for > a.act_for) {
                    news.push((shown.state.id, act(&shown)));
                }
                self.shown.push(shown);
            }
            if wild.animals.len() != was.len() {
                self.ids.retain(|(body, id), _| *body != i || wild.animals.iter().any(|a| a.id == *id));
            }
            self.bodies[i].wild = wild;
        }
        (bites, news)
    }

    pub fn shown(&self) -> &[Shown] {
        &self.shown
    }

    /// For someone who has just come within sight of one.
    pub fn intro(&self, id: EntityId) -> Option<(EntityKind, Pose, GameEvent)> {
        let s = self.shown.iter().find(|s| s.state.id == id)?;
        Some((EntityKind::Animal { kind: s.kind.file().into() }, s.state.pose, act(s)))
    }

    /// Harm from someone's gun, blade or bomb, from a place in the animal's own frame.
    pub fn hurt(&mut self, id: EntityId, damage: f64, from: DVec3, by: EntityId) {
        let Some(of) = self.shown.iter().find(|s| s.state.id == id).map(|s| s.of) else { return };
        self.bodies[of.0].wild.hurt(&self.cat, of.1, damage, from, Some(by), &mut Vec::new());
    }

    // Field notes

    /// Lets every scanner see what it points at. Gives what to tell whom.
    pub fn scan(&mut self, around: &Around, scanners: &[Scanner]) -> Vec<(AccountId, GameEvent)> {
        let tick = around.tick;
        let mut out = Vec::new();
        if !tick.0.is_multiple_of(SCAN) {
            return out;
        }
        for s in scanners {
            let ahead = |far: f64, eyes: &Pose, at: DVec3| (at - eyes.pos).dot(eyes.rot * DVec3::NEG_Z) / far;
            let met = self.shown.iter().filter_map(|a| {
                let eyes = around.pose_in(&s.eyes, a.state.pose.frame)?;
                let at = a.state.pose.pos + a.state.pose.up() * middle(a.kind);
                let far = at.distance(eyes.pos).max(0.1);
                let spec = self.cat.get(a.kind);
                // A big one near by fills the view.
                let wide = if s.ship { NOSE } else { AIM }.max(spec.radius / far);
                let off = ahead(far, &eyes, at).clamp(-1.0, 1.0).acos();
                (far < spec.scan_range && off < wide).then_some((off / wide, a, eyes, at, far))
            });
            let Some((_, a, eyes, at, far)) = met.min_by(|a, b| a.0.total_cmp(&b.0)) else { continue };
            // Its own hull is not in the way of a ship's scanner.
            let clear = in_view(around, eyes.pos, at, far, a, s.ship);
            let body = &self.bodies[a.of.0].wild;
            let Some(animal) = body.get(a.of.1) else { continue };
            let notes = self.notes.entry(s.who).or_default();
            let had = notes.species.get(&a.kind).map_or(0.0, |n| n.scanned);
            let Ok(new) = notes.scan(&self.cat, &animal.visible(), far, clear, SCAN as f64 * TICK_DT) else { continue };
            let now = notes.species[&a.kind].scanned;
            let due = self.told.get(&s.who).is_none_or(|t| t.0 + TELL <= tick.0 || t.0 > tick.0);
            if now > had {
                self.unsaved.insert(s.who);
            }
            if due || !new.is_empty() || (now >= 1.0 && had < 1.0) {
                self.told.insert(s.who, tick);
                let spec = self.cat.get(a.kind);
                let lines: Vec<String> = spec.notes.iter().filter(|n| n.at <= now).map(|n| n.text.clone()).collect();
                let card = AnimalCard { kind: a.kind.file().into(), name: spec.name.clone(), scanned: now as f32, lines, of: spec.notes.len() as u8 };
                out.push((s.who, GameEvent::Animal(AnimalNews::Notes(card))));
            }
        }
        out
    }

    pub fn notes(&self, who: AccountId) -> Option<&FieldNotes> {
        self.notes.get(&who)
    }

    pub fn records(&mut self) -> Vec<RecordChange> {
        let changed = std::mem::take(&mut self.unsaved);
        changed.into_iter().filter_map(|who| Some(RecordChange::put(KIND_NOTES, account(who), serde_json::to_vec(self.notes.get(&who)?).expect("finite numbers")))).collect()
    }

    // Test worlds

    /// Somewhere to meet one of this kind: a spot on foot, or a berth for a ship, looking at it.
    pub fn meet(&self, world: &World, tick: Tick, name: &str) -> Option<(Option<Pose>, Option<Berth>)> {
        let kind = Kind::ALL.into_iter().find(|k| k.file() == name)?;
        for b in &self.bodies {
            let land = Land { world, body: b };
            let turned = world.body_pose(b.id, tick);
            // Where the sun stands highest, to see something. The star is the origin.
            let sun = |g: &tl_animals::Group| (turned.rot * land.up(g.home)).dot(-turned.pos.normalize_or(DVec3::Y));
            let mut groups: Vec<_> = b.wild.groups.iter().filter(|g| g.kind == kind).collect();
            groups.sort_by(|x, y| sun(y).total_cmp(&sun(x)));
            for g in groups {
                let living = b.wild.animals.iter().filter(|a| a.group == g.id && a.alive());
                let Some(a) = living.min_by(|a, b| a.pos.distance(g.home).total_cmp(&b.pos.distance(g.home))) else { continue };
                if let Some(found) = land.meet(a) {
                    return Some(found);
                }
            }
        }
        None
    }

    /// Where every animal is, for tests.
    #[doc(hidden)]
    pub fn wild(&self) -> impl Iterator<Item = (u16, &str, &Wildlife)> {
        self.bodies.iter().map(|b| (b.id, b.name.as_str(), &b.wild))
    }
    #[doc(hidden)]
    pub fn fits(&self, world: &World, body: u16, a: &Animal) -> bool {
        self.bodies.iter().find(|b| b.id == body).is_some_and(|b| Land { world, body: b }.allowed(a.kind, a.pos))
    }
}

fn state(id: EntityId, a: &Animal, land: &Land, from: DVec3, dt: f64, old: Option<&Shown>) -> EntityState {
    // Finding the floor again takes time, and most of them stand still.
    let same = old.filter(|o| o.state.pose.pos == a.pos && o.heading == a.heading);
    let pose = same.map_or_else(|| a.pose(land.body.id, land), |o| o.state.pose);
    // What it really did, which is less than it tried where something was in the way.
    let vel = Velocity { linear: (a.pos - from) / dt, angular: land.up(a.pos) * a.turn };
    EntityState { id, pose, vel, ship: None, person: None }
}

fn act(s: &Shown) -> GameEvent {
    GameEvent::Animal(AnimalNews::Act { id: s.state.id, act: format!("{:?}", s.act), act_for: s.act_for as f32 })
}

/// Whether nothing stands between a scanner and an animal. Close by that is every wall and crate;
/// further off only the lie of the land.
fn in_view(around: &Around, eyes: DVec3, at: DVec3, far: f64, a: &Shown, ship: bool) -> bool {
    const CLOSE: f64 = 30.0;
    let frame = a.state.pose.frame;
    let way = (at - eyes) / far;
    if !ship && !around.clear(frame, eyes, eyes + way * (far - middle(a.kind).min(1.0)).clamp(0.1, CLOSE)) {
        return false;
    }
    let FrameId::Body(id) = frame else { return true };
    far < CLOSE || above_ground(around.world, id, eyes, at)
}

/// Whether the land lies below the line between two places, looked at here and there.
fn above_ground(world: &World, id: u16, from: DVec3, to: DVec3) -> bool {
    const LOOKS: u32 = 24;
    let Some(b) = world.body(id).filter(|b| b.ground.is_some()) else { return true };
    (1..LOOKS).all(|i| {
        let p = from.lerp(to, f64::from(i) / f64::from(LOOKS));
        world.surface(id, p).is_none_or(|(h, _)| p.length() > b.radius + h)
    })
}

impl Land<'_> {
    /// The middle of a site's home and the places they visit, if they can live there.
    fn home(&self, s: &Site) -> Option<(DVec3, Vec<DVec3>)> {
        let b = self.world.body(self.body.id)?;
        let at = |lat: f64, lon: f64| self.surface(ground::direction(lat, lon) * b.radius).map(|g| g.point);
        let home = match &s.at {
            Region::Surface { lat, lon } => self.level(s.kind, at(*lat, *lon)?)?,
            Region::Volume { lat, lon, height } => ground::direction(*lat, *lon) * (b.radius + height),
            Region::Cave { name, along } => {
                let c = self.world.caves()?.all().iter().find(|c| c.name == *name)?;
                let way: Vec<DVec3> = c.way_through().collect();
                let p = way[((way.len() - 1) as f64 * along.clamp(0.0, 1.0)).round() as usize];
                let p = if s.kind == Kind::IceEel { p + DVec3::Y * 1.8 } else { c.floor(p + DVec3::Y * 0.5)?.0 };
                c.body(p)
            }
        };
        let stops: Option<Vec<DVec3>> = s.stops.iter().map(|(lat, lon)| at(*lat, *lon)).collect();
        self.allowed(s.kind, home).then_some((home, stops?))
    }

    /// The nearest place with room all round it, within a few hundred metres.
    fn level(&self, kind: Kind, home: DVec3) -> Option<DVec3> {
        const STEP: f64 = 60.0;
        let (east, north) = ground::compass(home.normalize());
        let near = |p: DVec3, x: f64, y: f64| self.surface(p + east * x + north * y).map(|g| g.point);
        let mut spots: Vec<(i32, i32)> = (-6..=6).flat_map(|x| (-6..=6).map(move |y| (x, y))).collect();
        spots.sort_by_key(|(x, y)| x * x + y * y);
        let round = |p: DVec3| {
            let all = (0..16).map(|i| (f64::from(i % 8) * std::f64::consts::FRAC_PI_4, if i < 8 { 12.0 } else { 40.0 }));
            all.filter(|(a, r)| near(p, a.cos() * r, a.sin() * r).is_some_and(|q| self.allowed(kind, q))).count()
        };
        let open = spots.into_iter().filter_map(|(x, y)| near(home, f64::from(x) * STEP, f64::from(y) * STEP)).filter(|p| self.allowed(kind, *p));
        let mut best = None;
        for p in open {
            let n = round(p);
            if n == 16 {
                return Some(p);
            }
            if best.is_none_or(|(b, _)| n > b) {
                best = Some((n, p));
            }
        }
        best.map(|b| b.1)
    }

    fn overlooks(&self, from: DVec3, to: DVec3) -> bool {
        above_ground(self.world, self.body.id, from, to)
    }

    fn meet(&self, a: &Animal) -> Option<(Option<Pose>, Option<Berth>)> {
        let frame = FrameId::Body(self.body.id);
        let up = self.up(a.pos);
        let look = |from: DVec3| Pose { frame, pos: from, rot: tl_flight::state::level(a.pos - from, self.up(from)) };
        let round = |far: f64| {
            let side = up.any_orthonormal_vector();
            (0..24).map(move |i| a.pos + DQuat::from_axis_angle(up, f64::from(i) * 0.262) * side * far)
        };
        let far = match a.kind {
            Kind::GasDrifter => {
                let (east, _) = ground::compass(up);
                return Some((None, Some(Berth::Wild { body: self.body.id, at: a.pos - east * 420.0, heading: 90.0, air: true })));
            }
            Kind::CaveCrab | Kind::IceEel => {
                let c = self.cave(a.pos)?;
                let p = c.local(a.pos);
                let dry = c.way_through().filter_map(|w| c.floor(w + DVec3::Y * 0.5)).map(|f| f.0).filter(|w| !c.under_water(*w + DVec3::Y * 0.3));
                // Not so close that it is gone before they have looked up, and wherever it has got to.
                let spots = dry.filter(|w| w.distance(p) > 6.0 && c.depth(*w) > 2.0);
                let at = spots.min_by(|x, y| x.distance(p).total_cmp(&y.distance(p)))?;
                return Some((Some(look(c.body(at))), None));
            }
            Kind::DuneGrazer => 45.0,
            Kind::PackHunter => 45.0,
            Kind::SillGiant => 110.0,
        };
        let stand = round(far).filter_map(|p| self.surface(p).map(|g| g.point)).filter(|p| self.allowed(Kind::DuneGrazer, *p));
        // Rather where no dune is between them.
        let (seen, hidden): (Vec<_>, Vec<_>) = stand.partition(|p| self.overlooks(*p + self.up(*p) * 1.7, a.pos + up * middle(a.kind)));
        Some((Some(look(*seen.first().or(hidden.first())?)), None))
    }
}
