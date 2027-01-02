//! The solid parts of a player's base, worked out from its list of modules. `client/bases/base_model.gd`
//! draws the same pieces in the same places, both from `client/assets/bases/bases.json`.

use crate::{
    place::{Block, Place, Point, Volume},
    scene::Built,
};
use glam::{DQuat, DVec2, DVec3};
use serde::Deserialize;
use std::{collections::{HashMap, HashSet}, sync::OnceLock};
use tl_core::{make::ModuleLook, FrameId, Pose};
use tl_world::World;

/// As in `data/bases/rules.ron`.
const PLOT_CELLS: i32 = 16;
/// One tread: along, down.
const STAIR: (f64, f64) = (0.28, 0.2);
/// "Land for me" goes to a base of the pilot's own within this of the ship, over the ground, metres.
pub const HOME_REACH: f64 = 40_000.0;
const PORCH: f64 = 1.4;
const RAMP_SLOPE: f64 = 0.24;
/// Pieces that stand while a module is still being built.
const BONES: [&str; 6] = ["saddle", "drum_floor", "vault_floor", "deck_5", "deck_10", "sun_frame"];
/// How far a door slides, and in how many seconds.
const SLIDE: (f64, f64) = (1.3, 0.8);
/// The same for the shutter of a rover bay, and how high it hangs.
const ROLL: (f64, f64) = (3.4, 2.0);
/// Ground this much above the floor stops a door from being used, metres.
const SILL: f64 = 0.3;

#[derive(Deserialize)]
struct Spec {
    cell: f64,
    modules: HashMap<String, Shape>,
    solid: HashMap<String, Vec<Solid>>,
}
#[derive(Deserialize)]
struct Shape {
    size: (i32, i32),
    height: f64,
    sealed: bool,
    fixed: Vec<Fixed>,
    slots: Vec<Slot>,
    ramp: Option<(f64, f64)>,
}
#[derive(Deserialize)]
struct Fixed {
    piece: String,
    at: (f64, f64, f64),
    turn: f64,
    from: u8,
    to: u8,
}
#[derive(Deserialize)]
struct Slot {
    at: (f64, f64),
    turn: f64,
    place: (f64, f64),
    plain: String,
    door: String,
    front: bool,
}
#[derive(Deserialize)]
struct Solid {
    at: (f64, f64, f64),
    half: (f64, f64, f64),
    rot: (f64, f64, f64, f64),
}

fn spec() -> &'static Spec {
    static SPEC: OnceLock<Spec> = OnceLock::new();
    SPEC.get_or_init(|| serde_json::from_str(include_str!("../../../client/assets/bases/bases.json")).expect("bases.json"))
}

/// A turn about +Y and a move.
#[derive(Clone, Copy)]
struct At {
    pos: DVec3,
    rot: DQuat,
}
impl At {
    fn new(pos: DVec3, degrees: f64) -> Self {
        Self { pos, rot: DQuat::from_rotation_y(degrees.to_radians()) }
    }
    fn then(self, inner: At) -> At {
        At { pos: self.point(inner.pos), rot: self.rot * inner.rot }
    }
    fn point(self, p: DVec3) -> DVec3 {
        self.pos + self.rot * p
    }
}

fn footprint(shape: &Shape, turn: u8) -> (i32, i32) {
    if turn % 2 == 1 { (shape.size.1, shape.size.0) } else { shape.size }
}

/// The middle of a module, in the base's axes, and half its size along x and z.
fn stands(m: &ModuleLook) -> Option<(At, DVec2)> {
    let (s, shape) = (spec(), spec().modules.get(&m.kind)?);
    let (w, d) = footprint(shape, m.turn);
    let half = DVec2::new(f64::from(w), f64::from(d)) * 0.5;
    let c = (DVec2::new(f64::from(m.x), f64::from(m.z)) + half - f64::from(PLOT_CELLS) * 0.5) * s.cell;
    Some((At::new(DVec3::new(c.x, 0.0, c.y), 90.0 * f64::from(m.turn % 4)), half * s.cell))
}

/// The middle of a module's floor, in the base's axes.
pub fn middle(m: &ModuleLook) -> Option<DVec3> {
    stands(m).map(|s| s.0.pos)
}

/// Whether something this far across, at a spot in the base's axes, is where a module would stand.
pub fn in_the_way(m: &ModuleLook, at: DVec3, radius: f64) -> bool {
    let Some((mid, half)) = stands(m) else { return false };
    let high = spec().modules[&m.kind].height;
    let off = (at - mid.pos).abs();
    off.x < half.x + radius && off.z < half.y + radius && at.y < high + radius && at.y > -20.0
}

/// Whether someone with their feet at `at`, in the base's axes, is in none of its rooms.
pub fn outside(at: DVec3, place: &Place) -> bool {
    let at = at + DVec3::Y * 0.3;
    !place.volumes.iter().any(|v| v.kind == "room" && (at - v.at).abs().cmple(v.half).all())
}

/// Doorways between sealed modules that touch: the middle cell of the edge they share, as `meet` in `tl-bases`.
fn links(modules: &[ModuleLook]) -> Vec<DVec2> {
    let s = spec();
    let sealed: Vec<_> = modules.iter().filter(|m| m.level > 0).filter_map(|m| Some((m, s.modules.get(&m.kind).filter(|x| x.sealed)?))).collect();
    let edges = |m: &ModuleLook, x: &Shape| {
        let size = footprint(x, m.turn);
        ([m.x, m.z], [m.x + size.0, m.z + size.1])
    };
    let mut out = Vec::new();
    for (i, a) in sealed.iter().enumerate() {
        for b in &sealed[i + 1..] {
            let ((a0, a1), (b0, b1)) = (edges(a.0, a.1), edges(b.0, b.1));
            for axis in 0..2 {
                let other = 1 - axis;
                let (lo, hi) = (a0[other].max(b0[other]), a1[other].min(b1[other]));
                if (a1[axis] == b0[axis] || b1[axis] == a0[axis]) && hi > lo {
                    let mut p = DVec2::ZERO;
                    p[axis] = f64::from(a0[axis].max(b0[axis]));
                    p[other] = f64::from(lo + (hi - lo - 1) / 2) + 0.5;
                    out.push((p - f64::from(PLOT_CELLS) * 0.5) * s.cell);
                    break;
                }
            }
        }
    }
    out
}

/// The way into a module from outside: the edge of its doorway, facing out along -z, and how far it is to
/// the ground by stairs or ramp. `None` if it leads into another module or something stands in the way.
fn way_in(shape: &Shape, at: At, doors: &[DVec2], taken: &HashSet<(i32, i32)>, ground: &impl Fn(f64, f64) -> f64) -> Option<At> {
    let joined = |p: DVec3| doors.iter().any(|d| d.distance(DVec2::new(p.x, p.z)) < 0.1);
    let (door, tread) = if let Some((x, z)) = shape.ramp {
        let half = 0.5 * spec().cell;
        if joined(at.point(DVec3::new(x - half, 0.0, z))) || joined(at.point(DVec3::new(x + half, 0.0, z))) {
            return None;
        }
        let tilt = RAMP_SLOPE.atan();
        (at.then(At::new(DVec3::new(x, 0.0, z), 0.0)), (0.1, tilt.cos(), tilt.sin()))
    } else {
        let slot = shape.slots.iter().find(|s| s.front)?;
        let door = at.then(At::new(DVec3::new(slot.at.0, 0.0, slot.at.1), slot.turn));
        if joined(door.pos) {
            return None;
        }
        (door, (PORCH, STAIR.0, STAIR.1))
    };
    // A ramp is nearly as wide as its bay.
    let wide = if shape.ramp.is_some() { 3.6 } else { 0.7 };
    let free = |p: DVec3| {
        [-wide, wide].iter().all(|w| {
            let c = (p + door.rot * DVec3::X * *w) / spec().cell + f64::from(PLOT_CELLS) * 0.5;
            !taken.contains(&(c.x.floor() as i32, c.z.floor() as i32))
        })
    };
    let first = door.point(DVec3::new(0.0, 0.0, -PORCH));
    if !free(first) || ground(first.x, first.z) < -SILL {
        return None;
    }
    for i in 0..60 {
        let p = door.point(DVec3::new(0.0, -tread.2 * f64::from(i), -tread.0 - tread.1 * f64::from(i)));
        // Room for someone to step off at the bottom.
        let last = p.y < -ground(p.x, p.z);
        if !free(if last { p + door.rot * DVec3::NEG_Z } else { p }) {
            return None;
        }
        if last {
            break;
        }
    }
    Some(door)
}

fn cells(modules: &[ModuleLook]) -> HashSet<(i32, i32)> {
    let mut taken = HashSet::new();
    for m in modules {
        let Some(shape) = spec().modules.get(&m.kind) else { continue };
        let (w, d) = footprint(shape, m.turn);
        taken.extend((0..w).flat_map(|x| (0..d).map(move |z| (m.x + x, m.z + z))));
    }
    taken
}

/// The modules with rooms that nobody could get into from outside, once everything here is built.
pub fn shut_in(modules: &[ModuleLook], ground: impl Fn(f64, f64) -> f64) -> Vec<u32> {
    let all: Vec<ModuleLook> = modules.iter().map(|m| ModuleLook { level: m.level.max(1), ..m.clone() }).collect();
    let (doors, taken) = (links(&all), cells(&all));
    let rooms: Vec<_> = all.iter().filter_map(|m| Some((m, spec().modules.get(&m.kind).filter(|s| s.sealed)?, stands(m)?.0))).collect();
    let mut open: Vec<bool> = rooms.iter().map(|(_, s, at)| way_in(s, *at, &doors, &taken, &ground).is_some()).collect();
    // From each room that is open, through the walls it shares.
    let mut todo: Vec<usize> = (0..rooms.len()).filter(|i| open[*i]).collect();
    while let Some(i) = todo.pop() {
        for j in 0..rooms.len() {
            if !open[j] && !links(&[rooms[i].0.clone(), rooms[j].0.clone()]).is_empty() {
                open[j] = true;
                todo.push(j);
            }
        }
    }
    rooms.iter().zip(open).filter(|(_, o)| !o).map(|((m, ..), _)| m.id).collect()
}

struct Builder<G> {
    place: Place,
    ground: G,
}

impl<G: Fn(f64, f64) -> f64> Builder<G> {
    fn add(&mut self, piece: &str, at: At, point: Option<&str>) {
        for b in spec().solid.get(piece).into_iter().flatten() {
            let inner = At { pos: b.at.into(), rot: DQuat::from_xyzw(b.rot.0, b.rot.1, b.rot.2, b.rot.3).normalize() };
            let At { pos, rot } = at.then(inner);
            self.place.colliders.push(Block { at: pos, half: b.half.into(), rot, point: point.map(str::to_owned) });
        }
    }
    fn above_ground(&self, p: DVec3) -> bool {
        p.y >= -(self.ground)(p.x, p.z)
    }

    fn module(&mut self, m: &ModuleLook, doors: &[DVec2], taken: &HashSet<(i32, i32)>) {
        let (Some(shape), Some((at, half))) = (spec().modules.get(&m.kind), stands(m)) else { return };
        for p in &shape.fixed {
            if (p.from..=p.to).contains(&m.level) || (m.level == 0 && BONES.contains(&p.piece.as_str())) {
                self.add(&p.piece, at.then(At::new(p.at.into(), p.turn)), None);
            }
        }
        if m.level == 0 {
            return;
        }
        let way = way_in(shape, at, doors, taken, &self.ground);
        for slot in &shape.slots {
            self.slot(m.id, slot, at, doors, way);
        }
        if let (Some(_), Some(door)) = (shape.ramp, way) {
            self.ramp(door);
            self.door(m.id, "shutter_leaf", door.then(At::new(DVec3::Y * ROLL.0, 0.0)), door.pos, DVec3::Y * ROLL.0, ROLL.1, 2.6);
        }
        if shape.sealed {
            let half = DVec3::new(half.x, shape.height * 0.5, half.y);
            self.place.volumes.push(Volume { name: m.kind.clone(), kind: "room".into(), at: at.pos + DVec3::Y * half.y, half, down: DVec3::ZERO });
        }
    }

    /// No module has more than one way in from outside.
    #[allow(clippy::too_many_arguments)]
    fn door(&mut self, module: u32, piece: &str, leaf: At, at: DVec3, travel: DVec3, seconds: f64, radius: f64) {
        let name = format!("door_{module}");
        self.add(piece, leaf, Some(&name));
        self.place.points.push(Point { name, kind: "door".into(), at, radius, yaw: 0.0, origin: leaf.pos, travel, turn: 0.0, seconds, stops: vec![], panels: vec![] });
    }

    fn slot(&mut self, module: u32, slot: &Slot, at: At, doors: &[DVec2], way: Option<At>) {
        let edge = at.point(DVec3::new(slot.at.0, 0.0, slot.at.1));
        let open = doors.iter().any(|d| d.distance(DVec2::new(edge.x, edge.z)) < 0.1);
        let piece = if open || slot.front { &slot.door } else { &slot.plain };
        // With no way for anything to drive out, a plain wall in place of the shutter.
        let piece = if way.is_none() { &piece.replace("shutter", "plain") } else { piece };
        self.add(piece, at.then(At::new(DVec3::new(slot.place.0, 0.0, slot.place.1), slot.turn)), None);
        if !slot.front || open {
            return;
        }
        let door = at.then(At::new(DVec3::new(slot.at.0, 0.0, slot.at.1), slot.turn));
        self.door(module, "door_leaf", door, door.pos, door.rot * DVec3::X * SLIDE.0, SLIDE.1, 1.8);
        if way.is_none() {
            return; // A ladder, which nothing solid belongs to.
        }
        self.add("porch", door, None);
        for i in 0..60 {
            let i = f64::from(i);
            let p = door.point(DVec3::new(0.0, -STAIR.1 * (i + 1.0), -PORCH - STAIR.0 * (i + 0.5)));
            if !self.above_ground(p) {
                break;
            }
            self.add("step", At { pos: p, rot: door.rot }, None);
        }
    }

    fn ramp(&mut self, door: At) {
        let tilt = RAMP_SLOPE.atan();
        for i in 0..40 {
            let i = f64::from(i);
            let p = door.point(DVec3::new(0.0, -tilt.sin() * i, -tilt.cos() * i));
            self.add("ramp", At { pos: p, rot: door.rot * DQuat::from_rotation_x(-tilt) }, None);
            if !self.above_ground(p) {
                break;
            }
        }
    }
}

/// The walls, floors and doors of a base. `ground` gives the metres from its floor down to the ground at x, z.
fn solid(modules: &[ModuleLook], ground: impl Fn(f64, f64) -> f64) -> Place {
    let doors = links(modules);
    let taken = cells(modules);
    let place = Place { name: "base".into(), colliders: vec![], points: vec![], spawns: vec![], volumes: vec![], opaque: vec![], round: 0.0 };
    let mut b = Builder { place, ground };
    for m in modules {
        b.module(m, &doors, &taken);
    }
    b.place
}

/// Metres from a base's floor down to the ground at `x`, `z`. Less than 0 where the ground is higher.
pub fn depth(world: &World, pose: &Pose, x: f64, z: f64) -> Option<f64> {
    let FrameId::Body(body) = pose.frame else { return None };
    let p = pose.pos + pose.rot * DVec3::new(x, 0.0, z);
    Some(p.length() - world.body(body)?.radius - world.surface(body, p)?.0)
}

/// A base standing in the world, with its first plot's middle at `pose`.
pub fn put_up(world: &World, pose: Pose, modules: &[ModuleLook]) -> Built {
    Built::new("base", pose, solid(modules, |x, z| depth(world, &pose, x, z).unwrap_or(1.5)))
}

/// Whether two looks have the same walls. Lights and soot do not count.
pub fn same_walls(a: &[ModuleLook], b: &[ModuleLook]) -> bool {
    let walls = |m: &ModuleLook| (m.id, m.x, m.z, m.turn, m.level);
    a.len() == b.len() && a.iter().zip(b).all(|(a, b)| walls(a) == walls(b) && a.kind == b.kind)
}
