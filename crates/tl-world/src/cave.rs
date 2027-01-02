//! Caves. In the world only after [`World::open_caves`], which [`World::current`] calls.
//!
//! A cave is a graph of tunnels turned into one number for every point: below zero in the open, above
//! zero in rock, and roughly metres to the wall. Meshes, collision and tests all come from that field.
//! Everything on [`Cave`] is in the cave's own level frame; `local` and `body` convert.

use crate::cave_mesh::{self, Chunk, Patch};
use crate::noise::{hash, lerp, noise, smoothstep};
use crate::terrain::{PieceId, FINEST};
use crate::{ground, World};
use glam::{DMat3, DQuat, DVec2, DVec3};
use serde::Deserialize;
use std::collections::{HashMap, HashSet};
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Deserialize)]
pub enum CaveKind {
    Sandstone,
    Ice,
    Flooded,
    Lava,
    /// Cut by people: square tunnels with level floors, in the moon's own rock. May be sealed, with no mouth.
    Mine,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct File {
    caves: Vec<CaveData>,
}

type Triple = (f64, f64, f64);

/// Shape of an entry in `data/world/caves.ron`.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CaveData {
    pub name: String,
    pub kind: CaveKind,
    pub body: u16,
    pub lat: f64,
    pub lon: f64,
    pub elevation: f64,
    pub heading: f64,
    pub seed: u32,
    /// Mesh spacing close by.
    pub voxel: f64,
    #[serde(default)]
    pub water: Option<f64>,
    pub nodes: Vec<(String, Triple, f64, f64)>,
    pub tunnels: Vec<Vec<String>>,
    pub mouths: Vec<String>,
    pub lampstones: Vec<(Triple, f64, f64)>,
}

/// How high the floor of a stretch lies here. A road keeps its slope for a while beyond its ends.
fn level(w: &[Stop; 2], p: DVec3) -> f64 {
    let (a, along) = (w[0].at, w[1].at - w[0].at);
    let flat = DVec2::new(along.x, along.z);
    a.y + along.y * (DVec2::new(p.x - a.x, p.z - a.z).dot(flat) / flat.length_squared()).clamp(-1.2, 2.2)
}

/// The floors of the stretches close to a place in a mine, and how much each counts there. Where they meet
/// they run into each other, with no step to stop a cart or a person.
#[derive(Default)]
struct Levels {
    all: [(f64, f64); 24],
    n: usize,
}

impl Levels {
    fn near(part: &Part, p: DVec3) -> Self {
        let mut out = Self::default();
        for w in part.iter().flatten() {
            let (a, along) = (w[0].at, w[1].at - w[0].at);
            let (from, flat) = (DVec2::new(p.x - a.x, p.z - a.z), DVec2::new(along.x, along.z));
            let t = (from.dot(flat) / flat.length_squared()).clamp(0.0, 1.0);
            let counts = 1.0 - (from - flat * t).length() / (lerp(w[0].half, w[1].half, t) + 3.0);
            if counts > 0.0 && out.n < out.all.len() {
                out.all[out.n] = (level(w, p), counts.powi(6));
                out.n += 1;
            }
        }
        out
    }

    /// For a stretch whose own floor is at `own`. Those of another storey do not matter.
    fn at(&self, own: f64) -> f64 {
        let (sum, all) = self.all[..self.n].iter().fold((0.0, 0.0), |(s, a), (y, w)| {
            let w = w * smoothstep(4.0, 2.0, (y - own).abs());
            (s + w * y, a + w)
        });
        if all > 1e-9 { sum / all } else { own }
    }
}


/// A point on the middle of a tunnel floor.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Stop {
    at: DVec3,
    half: f64,
    height: f64,
    /// Metres of tunnel to the nearest mouth. Below zero outside.
    depth: f64,
}

#[derive(Clone, Debug)]
pub struct Mouth {
    pub name: String,
    /// Middle of the floor where it meets the ground.
    pub at: DVec3,
    /// Level, pointing out of the cave.
    pub out: DVec3,
    pub width: f64,
    pub height: f64,
}

/// A seam of lampstone in a wall.
#[derive(Clone, Copy, Debug)]
pub struct Lampstone {
    pub at: DVec3,
    /// Away from the wall.
    pub out: DVec3,
    pub reach: f64,
    /// Across the seam.
    across: DVec3,
}

/// Where the safety line is fixed to the wall. It hangs straight between neighbours.
#[derive(Clone, Copy, Debug)]
pub struct Anchor {
    pub at: DVec3,
    pub out: DVec3,
    /// Carries a green marker.
    pub marker: bool,
}

/// What it is like at a point, for light, sound and suits.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Air {
    /// 0 in the open, close to 1 deep inside.
    pub darkness: f64,
    /// Share of the outside wind that is felt. 0 past the first few metres.
    pub wind: f64,
    pub under_water: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct ChunkId {
    pub cave: u16,
    /// 0 is the finest, and the one to collide with.
    pub level: u8,
    pub x: i16,
    pub y: i16,
    pub z: i16,
}

/// Cells along a chunk at level 0.
pub const CHUNK: i32 = 32;
pub const LEVELS: u8 = 3;
const FAR: f64 = 1e9;

pub struct Cave {
    pub id: u16,
    /// Tells this cave from the same one in another world.
    serial: u64,
    pub name: String,
    pub kind: CaveKind,
    pub on: u16,
    pub voxel: f64,
    /// Height of still water in the cave's frame. The surface is a flat plane.
    pub water: Option<f64>,
    pub mouths: Vec<Mouth>,
    pub lampstones: Vec<Lampstone>,
    pub line: Vec<Anchor>,
    /// Everything lies within this of the origin.
    pub reach: f64,
    origin: DVec3,
    turn: DQuat,
    radius: f64,
    seed: u32,
    tunnels: Vec<Vec<Stop>>,
    /// The same as pairs of neighbouring stops.
    whole: Part,
    chunks: Vec<[i16; 3]>,
    /// Chunks cut off at the ground. `None` where nothing is left.
    trimmed: HashMap<[i16; 3], Option<Chunk>>,
    patches: Vec<Patch>,
}

/// Stretches of each tunnel.
pub(crate) type Part = Vec<Vec<[Stop; 2]>>;

pub struct Caves {
    all: Vec<Cave>,
}

fn smooth_min(a: f64, b: f64, k: f64) -> f64 {
    let h = (k - (a - b).abs()).max(0.0) / k;
    a.min(b) - h * h * k * 0.25
}
fn smooth_max(a: f64, b: f64, k: f64) -> f64 {
    -smooth_min(-a, -b, k)
}

/// About the distance to an ellipse.
fn ellipse(x: f64, y: f64, a: f64, b: f64) -> f64 {
    let near = (x / a).hypot(y / b);
    let slope = (x / (a * a)).hypot(y / (b * b));
    if slope < 1e-9 { -a.min(b) } else { near * (near - 1.0) / slope }
}

/// Bumps hanging on a square grid, 0 to 1.
fn drips(p: DVec3, size: f64, wide: f64, seed: u32) -> f64 {
    let (i, j) = ((p.x / size).floor() as i64, (p.z / size).floor() as i64);
    let mut most: f64 = 0.0;
    for k in 0..9 {
        let (a, b) = (i + k % 3 - 1, j + k / 3 - 1);
        let r = |n: i64| hash(a, n, b, seed) as f64 / u32::MAX as f64;
        if r(0) < 0.45 {
            let away = (p.x - (a as f64 + r(1)) * size).hypot(p.z - (b as f64 + r(2)) * size);
            most = most.max((0.4 + 0.6 * r(3)) * (1.0 - away / wide).max(0.0));
        }
    }
    most
}

impl World {
    /// Opts in to caves: from now on the ground has holes at their mouths and the wind drops inside.
    /// Takes a moment the first time. Call it before asking for any ground.
    pub fn open_caves(&self) -> &Caves {
        self.caves.get_or_init(|| Caves::built_in(self).into())
    }

    /// The caves, if they have been opened.
    pub fn caves(&self) -> Option<&Caves> {
        self.caves.get().map(|c| &**c)
    }

    /// Like [`World::surface`], but as if nothing was cut away at the mouths of caves.
    pub fn surface_over_caves(&self, body: u16, pos: DVec3) -> Option<(f64, DVec3)> {
        self.whole_surface(body, pos)
    }
}

fn read(text: &str) -> Result<File, String> {
    let options = ron::Options::default().with_default_extension(ron::extensions::Extensions::IMPLICIT_SOME);
    options.from_str(text).map_err(|e| e.to_string())
}

/// Body, latitude and longitude of every cave.
pub(crate) fn settled() -> Vec<(u16, f64, f64)> {
    let file = read(include_str!("../../../data/world/caves.ron")).expect("built-in cave data is valid");
    file.caves.iter().map(|c| (c.body, c.lat, c.lon)).collect()
}

/// Where the origin of a cave lies on its moon, and how its level frame is turned, for a building that
/// stands in it. The same as `Cave::body` gives, without building the caves.
pub fn stands(name: &str) -> Option<(u16, DVec3, DQuat)> {
    let file = read(include_str!("../../../data/world/caves.ron")).expect("built-in cave data is valid");
    let d = file.caves.into_iter().find(|c| c.name == name)?;
    let radius = crate::World::tamber().body(d.body)?.radius;
    let (up, turn) = frame(&d);
    Some((d.body, up * (radius + d.elevation), turn))
}

/// Straight up at a cave's origin, and the turn of its frame.
fn frame(d: &CaveData) -> (DVec3, DQuat) {
    let up = ground::direction(d.lat, d.lon);
    let (east, north) = ground::compass(up);
    (up, DQuat::from_mat3(&DMat3::from_cols(east, up, -north)) * DQuat::from_rotation_y(-d.heading.to_radians()))
}

impl Caves {
    pub(crate) fn built_in(world: &World) -> Self {
        Self::from_ron(world, include_str!("../../../data/world/caves.ron")).expect("built-in cave data is valid")
    }

    /// The cave that shapes what is solid at a place in a body's frame: one it is inside of, or whose
    /// mouth is a few steps away. See [`Cave::solid`].
    pub fn round(&self, world: &World, body: u16, pos: DVec3) -> Option<&Cave> {
        self.near(body, pos, 0.0).find(|c| {
            let p = c.local(pos);
            c.by_mouth(p) || c.inside(world, p)
        })
    }

    pub fn from_ron(world: &World, text: &str) -> Result<Self, String> {
        let file = read(text)?;
        let built: Vec<Result<Cave, String>> = std::thread::scope(|s| {
            let work: Vec<_> = file.caves.iter().enumerate().map(|(i, d)| s.spawn(move || Cave::build(world, i as u16, d).map_err(|e| format!("{}: {e}", d.name)))).collect();
            work.into_iter().map(|w| w.join().unwrap_or_else(|_| Err("cave building failed".into()))).collect()
        });
        Ok(Self { all: built.into_iter().collect::<Result<_, _>>()? })
    }

    pub fn all(&self) -> &[Cave] {
        &self.all
    }

    /// Caves with any part within `reach` of a place in a body's frame.
    pub fn near(&self, body: u16, pos: DVec3, reach: f64) -> impl Iterator<Item = &Cave> {
        self.all.iter().filter(move |c| c.on == body && c.origin.distance_squared(pos) < (c.reach + reach).powi(2))
    }

    /// The cave a place in a body's frame is inside of, if any.
    pub fn inside(&self, world: &World, body: u16, pos: DVec3) -> Option<&Cave> {
        self.near(body, pos, 0.0).find(|c| c.inside(world, c.local(pos)))
    }

    /// Share of the wind felt at a place in a body's frame.
    pub(crate) fn wind(&self, world: &World, body: u16, pos: DVec3) -> f64 {
        self.inside(world, body, pos).map_or(1.0, |c| c.air(c.local(pos)).wind)
    }

    /// One chunk of cave, or `None` if there is no wall in it.
    pub fn chunk(&self, id: ChunkId) -> Option<Chunk> {
        self.all.get(id.cave as usize)?.chunk(id)
    }

    pub(crate) fn patches(&self, body: u16, id: PieceId) -> impl Iterator<Item = &Patch> {
        self.all.iter().filter(move |c| c.on == body && id.depth == FINEST).flat_map(|c| &c.patches).filter(move |p| p.piece == id)
    }

    /// Whether a piece holds a mouth, and so should be drawn fine from further off.
    pub(crate) fn opens(&self, body: u16, id: PieceId) -> bool {
        let up = |p: &Patch| (p.piece.face, p.piece.x >> (FINEST - id.depth), p.piece.y >> (FINEST - id.depth));
        self.all.iter().filter(|c| c.on == body).flat_map(|c| &c.patches).any(|p| up(p) == (id.face, id.x, id.y))
    }
}

impl Cave {
    fn build(world: &World, id: u16, d: &CaveData) -> Result<Cave, String> {
        let radius = world.body(d.body).filter(|b| b.ground.is_some()).ok_or("no ground there")?.radius;
        let (up, turn) = frame(d);
        let node = |name: &str| d.nodes.iter().position(|n| n.0 == name).ok_or(format!("no node {name}"));
        let tunnels: Vec<Vec<usize>> = d.tunnels.iter().map(|t| t.iter().map(|n| node(n)).collect()).collect::<Result<_, _>>()?;
        let mouths: Vec<usize> = d.mouths.iter().map(|n| node(n)).collect::<Result<_, _>>()?;
        if tunnels.iter().any(|t| t.len() < 2) {
            return Err("a tunnel needs two nodes".into());
        }
        let stop = |i: usize| {
            let (_, (x, y, z), half, height) = d.nodes[i];
            Stop { at: DVec3::new(x, y, z), half, height, depth: FAR }
        };
        static SERIAL: AtomicU64 = AtomicU64::new(1);
        let mut cave = Cave {
            id,
            serial: SERIAL.fetch_add(1, Relaxed),
            name: d.name.clone(),
            kind: d.kind,
            on: d.body,
            voxel: d.voxel,
            water: d.water,
            mouths: Vec::new(),
            lampstones: Vec::new(),
            line: Vec::new(),
            reach: 0.0,
            origin: up * (radius + d.elevation),
            turn,
            radius,
            seed: d.seed,
            tunnels: tunnels.iter().map(|t| curve(&t.iter().map(|i| stop(*i)).collect::<Vec<_>>())).collect(),
            whole: Vec::new(),
            chunks: Vec::new(),
            trimmed: HashMap::new(),
            patches: Vec::new(),
        };
        cave.whole = cave.tunnels.iter().map(|t| t.windows(2).map(|w| [w[0], w[1]]).collect()).collect();
        for (k, m) in mouths.iter().enumerate() {
            let mouth = cave.find_mouth(world, stop(*m), &d.mouths[k]).ok_or(format!("{} does not meet the ground", d.mouths[k]))?;
            cave.mouths.push(mouth);
        }
        cave.measure_depth();
        cave.reach = cave.stops().map(|s| s.at.length() + s.half + s.height).fold(0.0, f64::max);
        cave.chunks = cave.find_chunks();
        for ((x, y, z), look, reach) in &d.lampstones {
            let (s, c) = look.to_radians().sin_cos();
            let at = cave.wall(DVec3::new(*x, *y, *z), DVec3::new(c, 0.0, s), 20.0).ok_or("a lampstone found no wall")?;
            let tilt = hash(at.x as i64, at.y as i64, at.z as i64, d.seed) as f64 / u32::MAX as f64 - 0.5;
            let across = DVec3::new(tilt * 0.8, 1.0, 0.5 - tilt).normalize();
            cave.lampstones.push(Lampstone { at, out: cave.normal(at), reach: *reach, across });
        }
        if d.kind != CaveKind::Mine {
            cave.line = cave.hang_line();
        }
        cave_mesh::join(world, &mut cave)?;
        Ok(cave)
    }

    fn stops(&self) -> impl Iterator<Item = &Stop> {
        self.tunnels.iter().flatten()
    }

    /// From the body's frame to the cave's.
    pub fn local(&self, pos: DVec3) -> DVec3 {
        self.turn.inverse() * (pos - self.origin)
    }
    /// From the cave's frame to the body's.
    pub fn body(&self, p: DVec3) -> DVec3 {
        self.origin + self.turn * p
    }
    pub fn turn(&self) -> DQuat {
        self.turn
    }

    /// Metres straight up from the ground as drawn, before any hole was cut in it.
    pub(crate) fn above(&self, world: &World, p: DVec3) -> f64 {
        let pos = self.body(p);
        world.whole_surface(self.on, pos).map_or(-1.0, |(h, _)| pos.length() - self.radius - h)
    }

    /// Below zero in the open, above zero in rock, and roughly the distance to the wall. It carries on
    /// for a few metres outside each mouth; `inside` stops at the ground.
    pub fn field(&self, p: DVec3) -> f64 {
        self.field_of(&self.whole, p)
    }

    /// The stretches of tunnel that matter close to walls within `reach` of a point. The field taken from
    /// them is exactly the full one wherever that is under a metre, and is above zero elsewhere.
    pub(crate) fn part(&self, middle: DVec3, reach: f64) -> Part {
        let flat = |p: DVec3| DVec2::new(p.x, p.z);
        self.whole.iter().map(|t| t.iter().filter(|w| {
            let (a, along) = (flat(w[0].at), flat(w[1].at - w[0].at));
            let t = ((flat(middle) - a).dot(along) / along.length_squared()).clamp(0.0, 1.0);
            // Lean moves a wall by up to 2 m, bumps by up to 2 m, and joins reach half a metre.
            (a + along * t).distance(flat(middle)) - reach - w[0].half.max(w[1].half) < 6.5
        }).copied().collect()).collect()
    }

    pub(crate) fn field_of(&self, part: &Part, p: DVec3) -> f64 {
        let n = |scale: DVec3, k: u32| noise(p * scale, self.seed + k);
        let s = DVec3::splat;
        // Sideways lean, bumps on the walls, bumps on the floor, and what hangs from the roof.
        let (lean, wall, floor, hang) = match self.kind {
            CaveKind::Sandstone => (
                DVec2::new(n(DVec3::new(0.10, 0.36, 0.10), 0), n(DVec3::new(0.10, 0.36, 0.10), 1)) * 0.75,
                0.34 * n(s(0.2), 2) + 0.24 * n(DVec3::new(0.12, 1.05, 0.12), 3) + 0.07 * n(DVec3::new(0.3, 2.3, 0.3), 4),
                0.14 * n(s(0.33), 5),
                0.0,
            ),
            CaveKind::Ice => {
                // Clean breaks: folded noise makes flat faces that meet in sharp creases.
                let fold = |v: f64| (v * 2.0).abs().min(1.0);
                let crack = (1.0 - (n(DVec3::new(0.2, 0.05, 0.2), 3) * 6.0).abs()).max(0.0);
                (
                    DVec2::new(n(DVec3::new(0.07, 0.13, 0.07), 0), n(DVec3::new(0.07, 0.13, 0.07), 1)) * 1.5,
                    0.55 * fold(n(DVec3::new(0.27, 0.13, 0.27), 2)) - 0.2 - 0.6 * crack + 0.14 * fold(n(DVec3::new(0.6, 0.3, 0.6), 4)),
                    0.16 * n(s(0.4), 5) + 0.08 * fold(n(s(1.1), 6)),
                    0.0,
                )
            }
            CaveKind::Flooded => (
                DVec2::ZERO,
                0.55 * n(s(0.3), 2) + 0.24 * n(s(0.85), 3),
                0.3 * n(s(0.4), 5) + 0.12 * n(s(1.2), 6),
                1.1 * drips(p, 1.5, 0.42, self.seed + 9),
            ),
            CaveKind::Lava => (
                DVec2::ZERO,
                0.35 * n(s(0.15), 2) + 0.13 * n(DVec3::new(0.09, 1.5, 0.09), 3) + 0.1 * n(s(0.6), 4),
                0.13 * n(s(0.22), 5),
                0.9 * drips(p, 1.9, 0.6, self.seed + 9),
            ),
            CaveKind::Mine => {
                // Blasted: flat breaks of a metre or two with smaller ones on them. The floor was levelled for the rails.
                let fold = |v: f64| (v * 2.0).abs().min(1.0);
                (
                    DVec2::ZERO,
                    0.5 * fold(n(s(0.33), 2)) - 0.12 + 0.18 * fold(n(s(0.95), 3)),
                    0.012 * n(s(0.8), 5),
                    0.0,
                )
            }
        };
        // Quieter near a mouth, so that it opens as one clean hole.
        let calm = self.mouths.iter().map(|m| smoothstep(5.0, 14.0, m.at.distance(p))).fold(1.0, f64::min);
        let (wall, floor, hang) = (wall * lerp(0.35, 1.0, calm), floor * lerp(0.3, 1.0, calm), hang * calm);
        let q = DVec3::new(p.x + lean.x, p.y, p.z + lean.y);
        let mine = self.kind == CaveKind::Mine;
        let levels = if mine { Levels::near(part, q) } else { Levels::default() };
        let (mut all, mut near, mut foot) = (FAR, FAR, f64::NEG_INFINITY);
        for t in part {
            let mut one = FAR;
            for w in t {
                let d = self.section(w, q, &levels, (wall, floor, hang), one);
                one = one.min(d);
                if mine && d < near {
                    (near, foot) = (d, levels.at(level(w, q)));
                }
            }
            all = smooth_min(all, one, 0.5);
        }
        // Walls run into each other where tunnels meet. Their floors must not: each one more would sink it, and
        // whatever stands there would hang in the air.
        all.max(floor + foot - q.y)
    }

    /// The field of one stretch of tunnel. Gives up early when it cannot beat `best`.
    fn section(&self, w: &[Stop; 2], p: DVec3, levels: &Levels, (wall, floor, hang): (f64, f64, f64), best: f64) -> f64 {
        let (a, b) = (&w[0], &w[1]);
        let along = DVec2::new(b.at.x - a.at.x, b.at.z - a.at.z);
        let from = DVec2::new(p.x - a.at.x, p.z - a.at.z);
        let t = (from.dot(along) / along.length_squared()).clamp(0.0, 1.0);
        let r = (from - along * t).length();
        let (half, height) = (lerp(a.half, b.half, t), lerp(a.height, b.height, t));
        if r - half - 2.0 > best {
            return FAR;
        }
        let y = p.y - if self.kind == CaveKind::Mine { levels.at(level(w, p)) } else { lerp(a.at.y, b.at.y, t) };
        let shape = match self.kind {
            CaveKind::Sandstone => ellipse(r, y - 0.42 * height, half, 0.58 * height),
            CaveKind::Flooded => ellipse(r, y - 0.36 * height, half, 0.64 * height),
            CaveKind::Ice => smooth_max(r - half * (1.0 - 0.8 * (y / height).clamp(0.0, 1.0)), y - height, 0.4),
            // A flattened arch over a channel, with a bench left on each side.
            CaveKind::Lava => smooth_max(ellipse(r, y, half, height), smooth_min(r - 0.68 * half, 0.1 * height - y, 0.4), 0.3),
            // Upright walls under a low arch.
            CaveKind::Mine => smooth_max(r - half, y - height * (1.0 - 0.2 * (r / half).min(1.2).powi(2)), 1.0),
        };
        let roof = hang * smoothstep(0.55, 0.85, y / height);
        // The foot of a cut wall is close to square, so that things can stand against it.
        smooth_max(shape + wall + roof, floor - y, if self.kind == CaveKind::Mine { 0.2 } else { 0.5 })
    }

    /// Unit direction into the open at a wall.
    pub fn normal(&self, p: DVec3) -> DVec3 {
        -self.slope(&self.whole, p, 0.05).normalize_or(DVec3::NEG_Y)
    }

    pub(crate) fn slope(&self, part: &Part, p: DVec3, e: f64) -> DVec3 {
        let d = |v: DVec3| self.field_of(part, p + v * e) - self.field_of(part, p - v * e);
        DVec3::new(d(DVec3::X), d(DVec3::Y), d(DVec3::Z)) / (2.0 * e)
    }

    /// Whether a point is in the cave and not out in front of a mouth.
    pub fn inside(&self, world: &World, p: DVec3) -> bool {
        p.length_squared() < self.reach * self.reach && self.field(p) < 0.0 && (!self.at_mouth(p) || self.above(world, p) < 0.0)
    }

    fn by_mouth(&self, p: DVec3) -> bool {
        self.mouths.iter().any(|m| m.at.distance_squared(p) < (m.width + m.height + 4.0).powi(2))
    }

    /// Below zero in the open and above zero in the rock, with the open air outside counted as open.
    /// Read between the same points as the drawn walls are, a voxel apart, so boots meet what is seen.
    /// Also the slope, which is about 1 metre for a metre.
    pub fn solid(&self, world: &World, p: DVec3) -> (f64, DVec3) {
        let q = p / self.voxel;
        let low = q.floor();
        let f = q - low;
        let c = [0, 1, 2, 3, 4, 5, 6, 7].map(|i| self.corner(world, [low.x as i32 + (i & 1), low.y as i32 + (i >> 1 & 1), low.z as i32 + (i >> 2)]));
        let x = [0, 2, 4, 6].map(|i| (lerp(c[i], c[i + 1], f.x), c[i + 1] - c[i]));
        let y = [0, 2].map(|i| (lerp(x[i].0, x[i + 1].0, f.y), lerp(x[i].1, x[i + 1].1, f.y), x[i + 1].0 - x[i].0));
        let slope = DVec3::new(lerp(y[0].1, y[1].1, f.z), lerp(y[0].2, y[1].2, f.z), y[1].0 - y[0].0) / self.voxel;
        (lerp(y[0].0, y[1].0, f.z), slope)
    }

    /// `solid` at one of the points. Someone walking asks for the same few hundred tick after tick.
    fn corner(&self, world: &World, at: [i32; 3]) -> f64 {
        type Known = HashMap<(u64, [i32; 3]), f32>;
        thread_local!(static KNOWN: std::cell::RefCell<Known> = std::cell::RefCell::default());
        let key = (self.serial, at);
        if let Some(v) = KNOWN.with_borrow(|k| k.get(&key).copied()) {
            return v.into();
        }
        let p = DVec3::new(at[0].into(), at[1].into(), at[2].into()) * self.voxel;
        let mut v = self.field(p);
        if self.at_mouth(p) {
            let out = -self.above(world, p);
            v = v.min(out);
        }
        KNOWN.with_borrow_mut(|k| {
            // A few megabytes.
            if k.len() > 100_000 {
                k.clear();
            }
            k.insert(key, v as f32);
        });
        v as f32 as f64
    }

    fn at_mouth(&self, p: DVec3) -> bool {
        self.mouths.iter().any(|m| m.at.distance_squared(p) < (m.width + m.height + 8.0).powi(2))
    }

    /// The floor straight below a point in the open, and its normal. For footing use the mesh, which is
    /// within a few centimetres of this.
    pub fn floor(&self, p: DVec3) -> Option<(DVec3, DVec3)> {
        self.wall(p, DVec3::NEG_Y, 40.0).map(|at| (at, self.normal(at)))
    }

    /// The first wall met from a point in the open.
    pub fn wall(&self, p: DVec3, dir: DVec3, reach: f64) -> Option<DVec3> {
        let mut far = 0.0;
        let mut here = self.field(p);
        if here >= 0.0 {
            return None;
        }
        while far < reach {
            let step = (-here * 0.4).clamp(0.02, 1.0);
            here = self.field(p + dir * (far + step));
            if here >= 0.0 {
                let (mut lo, mut hi) = (far, far + step);
                for _ in 0..24 {
                    let mid = (lo + hi) * 0.5;
                    if self.field(p + dir * mid) < 0.0 { lo = mid } else { hi = mid }
                }
                return Some(p + dir * lo);
            }
            far += step;
        }
        None
    }

    pub fn under_water(&self, p: DVec3) -> bool {
        self.water.is_some_and(|w| p.y < w)
    }

    /// Light, wind and water at a point inside the cave.
    pub fn air(&self, p: DVec3) -> Air {
        let depth = self.depth(p).max(0.0);
        let high = self.mouths.iter().map(|m| m.height).fold(0.0, f64::max);
        // The mouth shrinks with the square of the distance, and bends cut off what is left.
        let light = (-depth / (4.0 * high)).exp() / (1.0 + (depth / (0.8 * high)).powi(2));
        Air { darkness: 1.0 - light, wind: 1.0 - smoothstep(0.0, 1.5 * high, depth), under_water: self.under_water(p) }
    }

    /// Along the middle of the floor of the main way through, from the first mouth to the last.
    pub fn way_through(&self) -> impl Iterator<Item = DVec3> + '_ {
        self.tunnels[0].iter().map(|s| s.at)
    }

    /// Metres of tunnel to the nearest mouth.
    pub fn depth(&self, p: DVec3) -> f64 {
        let mut best = (FAR, 0.0);
        for w in self.tunnels.iter().flat_map(|t| t.windows(2)) {
            let along = w[1].at - w[0].at;
            let t = ((p - w[0].at).dot(along) / along.length_squared()).clamp(0.0, 1.0);
            let away = (w[0].at + along * t).distance(p) - lerp(w[0].half, w[1].half, t);
            if away < best.0 {
                best = (away, lerp(w[0].depth, w[1].depth, t));
            }
        }
        best.1
    }

    /// How strongly lampstone shows at a wall, 0 to 1, and metres across the seam.
    pub(crate) fn seam(&self, p: DVec3) -> (f64, f64) {
        let share = |l: &Lampstone| p.distance(l.at) / l.reach;
        self.lampstones.iter().min_by(|a, b| share(a).total_cmp(&share(b))).map_or((0.0, 1.0), |l| {
            let across = l.across.dot(p - l.at) + 0.35 * noise(p * 0.7, self.seed + 20) + 0.12 * noise(p * 2.0, self.seed + 21);
            (1.0 - smoothstep(0.45, 1.0, share(l)), across)
        })
    }

    /// Chunks that may hold wall within `reach` of a point, at one level.
    pub fn chunks_near(&self, p: DVec3, reach: f64, level: u8) -> impl Iterator<Item = ChunkId> + '_ {
        let size = self.chunk_size();
        self.chunks.iter().filter_map(move |c| {
            let low = DVec3::new(c[0] as f64, c[1] as f64, c[2] as f64) * size;
            let away = (p - p.clamp(low, low + size)).length();
            (away <= reach).then_some(ChunkId { cave: self.id, level, x: c[0], y: c[1], z: c[2] })
        })
    }

    pub fn chunk_size(&self) -> f64 {
        self.voxel * CHUNK as f64
    }

    pub fn chunk(&self, id: ChunkId) -> Option<Chunk> {
        let at = [id.x, id.y, id.z];
        match self.trimmed.get(&at) {
            // Kept at the finest level, so they always meet the ground exactly.
            Some(c) => c.clone(),
            None => Some(cave_mesh::extract(self, at, id.level.min(LEVELS - 1))?.finish(self, |_| false)),
        }
    }

    pub(crate) fn set_join(&mut self, trimmed: HashMap<[i16; 3], Option<Chunk>>, patches: Vec<Patch>) {
        (self.trimmed, self.patches) = (trimmed, patches);
    }

    /// The still water as flat triangles, reaching a little way into the rock.
    pub fn water_mesh(&self) -> (Vec<DVec3>, Vec<u32>) {
        let (mut points, mut triangles, mut seen) = (Vec::new(), Vec::new(), HashMap::new());
        let Some(level) = self.water else { return (points, triangles) };
        let step = self.voxel * 2.0;
        let cells: HashSet<(i64, i64)> = self.stops().filter(|s| s.at.y < level + 1.0).flat_map(|s| {
            let n = ((s.half + 4.0) / step).ceil() as i64;
            let (i, j) = ((s.at.x / step).round() as i64, (s.at.z / step).round() as i64);
            (-n..=n).flat_map(move |a| (-n..=n).map(move |b| (i + a, j + b)))
        }).collect();
        let mut cells: Vec<_> = cells.into_iter().collect();
        cells.sort_unstable();
        let at = |i: i64, j: i64| DVec3::new(i as f64 * step, level, j as f64 * step);
        for (i, j) in cells {
            let corners = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)];
            if corners.iter().all(|c| self.field(at(c.0, c.1)) > 0.0) {
                continue;
            }
            let k = corners.map(|c| *seen.entry(c).or_insert_with(|| {
                points.push(at(c.0, c.1));
                points.len() as u32 - 1
            }));
            triangles.extend([k[0], k[1], k[2], k[0], k[2], k[3]]);
        }
        (points, triangles)
    }

    fn find_mouth(&self, world: &World, node: Stop, name: &str) -> Option<Mouth> {
        let mut path = self.tunnels.iter().find_map(|t| {
            let (a, b) = (t.first()?, t.last()?);
            if a.at.distance(node.at) < 1e-6 { Some(t.clone()) } else if b.at.distance(node.at) < 1e-6 { Some(t.iter().rev().copied().collect()) } else { None }
        })?;
        path.dedup_by(|a, b| a.at == b.at);
        for w in path.windows(2) {
            let buried = |t: f64| self.above(world, w[0].at.lerp(w[1].at, t) + DVec3::Y * 0.3) < 0.0;
            if buried(1.0) {
                let (mut lo, mut hi) = (0.0, 1.0);
                for _ in 0..20 {
                    let mid = (lo + hi) * 0.5;
                    if buried(mid) { hi = mid } else { lo = mid }
                }
                let (t, at) = (hi, w[0].at.lerp(w[1].at, hi));
                let out = (w[0].at - w[1].at).with_y(0.0).normalize();
                return Some(Mouth { name: name.into(), at, out, width: 2.0 * lerp(w[0].half, w[1].half, t), height: lerp(w[0].height, w[1].height, t) });
            }
        }
        None
    }

    /// Shortest way out from every stop.
    fn measure_depth(&mut self) {
        let mouths: Vec<(DVec3, DVec3)> = self.mouths.iter().map(|m| (m.at, m.out)).collect();
        for s in self.tunnels.iter_mut().flatten() {
            for (at, out) in &mouths {
                if s.at.distance(*at) < 30.0 && (s.at - *at).dot(*out) > -2.0 {
                    s.depth = s.depth.min(-(s.at - *at).dot(*out));
                }
            }
        }
        for _ in 0..20 {
            let known: Vec<(DVec3, f64)> = self.tunnels.iter().flat_map(|t| [t[0], t[t.len() - 1]].into_iter().chain(t.iter().copied())).filter(|s| s.depth < FAR).map(|s| (s.at, s.depth)).collect();
            for t in &mut self.tunnels {
                for s in t.iter_mut() {
                    if let Some(k) = known.iter().filter(|k| k.0.distance(s.at) < 1e-6).map(|k| k.1).min_by(f64::total_cmp) {
                        s.depth = s.depth.min(k);
                    }
                }
                for i in 1..t.len() {
                    t[i].depth = t[i].depth.min(t[i - 1].depth + t[i].at.distance(t[i - 1].at));
                }
                for i in (0..t.len() - 1).rev() {
                    t[i].depth = t[i].depth.min(t[i + 1].depth + t[i].at.distance(t[i + 1].at));
                }
            }
        }
    }

    fn find_chunks(&self) -> Vec<[i16; 3]> {
        let size = self.chunk_size();
        let mut found = HashSet::new();
        for s in self.stops() {
            let wide = s.half + 6.0;
            let (low, high) = (((s.at - DVec3::new(wide, 3.0, wide)) / size).floor(), ((s.at + DVec3::new(wide, s.height + 3.0, wide)) / size).floor());
            for x in low.x as i16..=high.x as i16 {
                for y in low.y as i16..=high.y as i16 {
                    found.extend((low.z as i16..=high.z as i16).map(|z| [x, y, z]));
                }
            }
        }
        let quarter = size / 4.0;
        let mut found: Vec<_> = found.into_iter().filter(|c| {
            let low = DVec3::new(c[0] as f64, c[1] as f64, c[2] as f64) * size;
            (0..64).any(|k| self.field(low + (DVec3::new((k % 4) as f64, (k / 4 % 4) as f64, (k / 16) as f64) + 0.5) * quarter).abs() < quarter * 1.8 + 0.6)
        }).collect();
        found.sort_unstable();
        found
    }

    /// The field as the finest mesh shows it: even between points a voxel apart.
    fn drawn(&self, p: DVec3) -> f64 {
        let q = p / self.voxel;
        let f = q - q.floor();
        (0..8).map(|k| {
            let at = DVec3::new((k & 1) as f64, (k >> 1 & 1) as f64, (k >> 2) as f64);
            let share = DVec3::ONE - (at - f).abs();
            share.x * share.y * share.z * self.field((q.floor() + at) * self.voxel)
        }).sum()
    }

    /// Fixes the safety line at hand height along one wall of the main tunnel.
    fn hang_line(&self) -> Vec<Anchor> {
        let path: Vec<Stop> = self.tunnels[0].iter().filter(|s| s.depth > 1.5).copied().collect();
        let fix = |t: f64| -> Option<Anchor> {
            let i = (t as usize).min(path.len() - 2);
            let (a, b) = (path[i], path[i + 1]);
            let middle = self.floor(a.at.lerp(b.at, t - i as f64) + DVec3::Y * 1.2)?.0;
            let side = DVec3::Y.cross(b.at - a.at).with_y(0.0).normalize();
            let at = self.wall(middle + DVec3::Y * 1.15, side, 14.0)?;
            let out = self.normal(at);
            let proud = (0..20).map(|k| 0.06 + k as f64 * 0.01).find(|d| self.drawn(at + out * *d) < -0.05).unwrap_or(0.06);
            Some(Anchor { at: at + out * proud, out, marker: false })
        };
        // Drawn walls are flat between points a voxel apart, and can stand out of the true ones.
        let between = |a: DVec3, b: DVec3| {
            let n = (a.distance(b) / 0.08).ceil().max(12.0) as usize;
            (1..n).map(move |k| a.lerp(b, k as f64 / n as f64))
        };
        let clear = |a: &Anchor, b: &Anchor| between(a.at, b.at).all(|p| self.field(p) < -0.015 && self.drawn(p) < -0.015);
        // Leads the line round a corner by fixing it to the corner.
        let round = |line: &mut Vec<Anchor>, to: Anchor, t: f64| {
            let i = (t as usize).min(path.len() - 2);
            let middle = path[i].at.lerp(path[i + 1].at, t - i as f64);
            let mut todo = vec![(to, 0)];
            while let Some((to, tries)) = todo.pop() {
                let from = line[line.len() - 1];
                if tries < 8 && !clear(&from, &to) {
                    // Where the straight line goes deepest into the rock is the corner it has to go round.
                    let rock = |p: &DVec3| self.field(*p).max(self.drawn(*p));
                    let half = between(from.at, to.at).max_by(|a, b| rock(a).total_cmp(&rock(b))).unwrap_or(to.at);
                    let open = DVec3::new(middle.x, half.y, middle.z);
                    // Straight out of the rock if that is near, or else towards the middle of the way.
                    let out = self.normal(half);
                    let near = (0..40).map(|k| half + out * (k as f64 * 0.015));
                    let at = near.chain((0..200).map(|k| half.lerp(open, k as f64 / 200.0))).find(|p| self.field(*p) < -0.09 && self.drawn(*p) < -0.09).unwrap_or(open);
                    todo.extend([(to, tries + 1), (Anchor { at, out: self.normal(at), marker: false }, tries + 1)]);
                } else {
                    line.push(to);
                }
            }
        };
        let end = path.len() as f64 - 1.0;
        let mut line: Vec<Anchor> = Vec::new();
        let mut t = 0.0;
        while t < end {
            // Longest hop that stays off the rock.
            let next = [2.0, 1.4, 1.0, 0.7, 0.45, 0.3, 0.2].into_iter().filter_map(|hop| Some((t + hop, fix((t + hop).min(end))?)));
            let Some(last) = line.last() else {
                line.extend(fix(0.0));
                t += if line.is_empty() { 0.2 } else { 0.0 };
                continue;
            };
            let mut options: Vec<(f64, Anchor)> = next.collect();
            if options.is_empty() {
                t += 0.2;
                continue;
            }
            let pick = options.iter().position(|(_, a)| clear(last, a)).unwrap_or(options.len() - 1);
            let (to, anchor) = options.swap_remove(pick);
            round(&mut line, anchor, t);
            t = to;
        }
        // No knots of hooks where fewer will do.
        let mut i = 1;
        while i + 1 < line.len() {
            if line[i].at.distance(line[i - 1].at) < 0.3 && clear(&line[i - 1], &line[i + 1]) { line.remove(i); } else { i += 1; }
        }
        let mut since = FAR;
        for i in 0..line.len() {
            since += if i > 0 { line[i].at.distance(line[i - 1].at) } else { 0.0 };
            if since > 5.0 {
                line[i].marker = true;
                since = 0.0;
            }
        }
        line
    }
}

/// A smooth curve through nodes, with a stop every two or three metres.
fn curve(n: &[Stop]) -> Vec<Stop> {
    let mut out = Vec::new();
    for i in 0..n.len() - 1 {
        let (a, b) = (&n[i], &n[i + 1]);
        let (before, after) = (n[i.saturating_sub(1)], n[(i + 2).min(n.len() - 1)]);
        let steps = (a.at.distance(b.at) / 2.5).ceil().max(1.0) as usize;
        let bend = |p: f64, a: f64, b: f64, q: f64, t: f64| {
            let (m, k) = ((b - p) * 0.5, (q - a) * 0.5);
            let (t2, t3) = (t * t, t * t * t);
            a * (2.0 * t3 - 3.0 * t2 + 1.0) + m * (t3 - 2.0 * t2 + t) + b * (3.0 * t2 - 2.0 * t3) + k * (t3 - t2)
        };
        for k in 0..steps {
            let t = k as f64 / steps as f64;
            let s = t * t * (3.0 - 2.0 * t);
            let f = |g: fn(&Stop) -> f64| bend(g(&before), g(a), g(b), g(&after), t);
            out.push(Stop {
                at: DVec3::new(f(|s| s.at.x), lerp(a.at.y, b.at.y, s), f(|s| s.at.z)),
                half: lerp(a.half, b.half, s),
                height: lerp(a.height, b.height, s),
                depth: FAR,
            });
        }
    }
    out.extend(n.last());
    out
}
