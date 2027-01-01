//! Boulders bigger than a person, lying on the open ground of the moons. They are solid: people, ships
//! and shots all meet the shape in here, which is also the one that is drawn.

use crate::{
    data::{Body, GroundKind},
    noise::noise,
    terrain::{dice, face_direction_of, PieceId, CELLS, FINEST},
    World,
};
use glam::{DQuat, DVec3, Vec3};
use std::{
    collections::HashMap,
    f64::consts::TAU,
    sync::{Arc, OnceLock},
};

/// How many different shapes there are.
pub const SHAPES: usize = 5;
/// Half as wide as this at least and at most, metres. They stand about as high as that.
pub const SIZES: (f64, f64) = (1.0, 3.4);
/// Places tried on 100 m by 100 m. About a third of them get one.
const TRIES: f64 = 4.0;
/// Clear of anything built by at least this, metres, of the mouths of caves, and of the spots in
/// `data/world/places.json`, where people and ships are put down.
const APART: f64 = 25.0;
const FROM_CAVES: f64 = 60.0;
const FROM_SPOTS: f64 = 60.0;
/// The robbers' camp in the gorge beside Vantry's street, and the way in: moon and place. `tl-sim` puts it there.
const CAMP: (i32, DVec3) = (2, DVec3::new(194_660.5, 45_068.2, 84.0));
/// How far the land round a boulder's foot may lie off a flat patch, as a part of its size.
const BENDS: f64 = 0.3;
/// Sand deeper in dunes than this, 0 to 1, has buried them.
const SINKS: f64 = 0.05;
/// Ground steeper than this would not hold them.
const STEEPEST: f64 = 0.88;
/// Pieces of ground whose boulders are kept, for each thread.
const KEEP: usize = 512;

/// One boulder, in the axes of the moon it lies on.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Boulder {
    /// Where it meets the ground.
    pub at: DVec3,
    /// From its own axes, in which up is out of the ground.
    pub rot: DQuat,
    pub size: f64,
    pub shape: u8,
}

/// A shape is a broken block: what is left of a solid when flat cuts have been taken off it. Each cut is the way it
/// faces and how far out it is, for a size of 1. The ground is at a height of 0. The last [`WORN`] of them only take
/// the points off the corners.
///
/// One more than there are shapes: the last is not stretched, and stands in for any of them far off.
fn cuts(shape: u8) -> &'static [(DVec3, f64)] {
    static ALL: OnceLock<[Vec<(DVec3, f64)>; SHAPES + 1]> = OnceLock::new();
    &ALL.get_or_init(|| {
        std::array::from_fn(|k| {
            let mut random = dice(PieceId { face: k as u8, depth: 0, x: 7, y: 3 }, 0xC075);
            let mut r = |low: f64, high: f64| low + (high - low) * f64::from(random());
            let round = |turn: f64, y: f64| DVec3::new(turn.cos(), y, turn.sin()).normalize();
            let wide = stretch(k as u8);
            // A bed it broke away along on top, and sides that lean this way and that. They are few and at very
            // different distances: many alike would only make a ball.
            let mut all = vec![(DVec3::new(r(-0.3, 0.3), 1.0, r(-0.3, 0.3)).normalize(), r(0.66, 0.84))];
            all.extend((0..6).map(|i| (round((f64::from(i) + r(0.0, 0.7)) * TAU / 6.0, r(0.02, 0.4)), r(0.66, 1.0))));
            let from = r(0.0, TAU);
            all.extend((0..4).map(|i| (round(from + (f64::from(i) + r(0.0, 0.6)) * TAU / 4.0, r(0.6, 1.3)), r(0.76, 0.98))));
            all.push((DVec3::NEG_Y, 0.75 / wide.y));
            all.extend((0..WORN).map(|i| {
                // Few of them under the middle, or the block would stand on a point.
                let y = 0.9 - 1.1 * i as f64 / WORN as f64;
                (round(i as f64 * 2.399_963, y / (1.0 - y * y).sqrt()), r(0.97, 1.05))
            }));
            all.into_iter().map(|(way, far)| {
                // The same cut after stretching the whole, which is set into the ground a little.
                let n = way / wide;
                (n.normalize(), far / n.length() + n.normalize().y * 0.22)
            }).collect()
        })
    })[usize::from(shape).min(SHAPES)]
}

/// How many of the cuts only wear the corners. Far off nobody sees those.
const WORN: usize = 12;

/// How much a shape is stretched each way: wide and low, tall, long, a slab, and a lump.
pub fn stretch(shape: u8) -> DVec3 {
    match shape {
        0 => DVec3::new(1.15, 0.72, 1.0),
        1 => DVec3::new(0.85, 1.05, 0.9),
        2 => DVec3::new(1.35, 0.8, 0.8),
        3 => DVec3::new(1.1, 0.55, 1.05),
        4 => DVec3::new(0.95, 0.9, 1.05),
        _ => DVec3::ONE,
    }
}

/// Where people and ships are put down in the open: moon and place.
fn spots() -> &'static [(i32, DVec3)] {
    #[derive(serde::Deserialize)]
    struct Spot {
        /// -1 in open space.
        body: i32,
        foot: DVec3,
        ship: DVec3,
    }
    static ALL: OnceLock<Vec<(i32, DVec3)>> = OnceLock::new();
    ALL.get_or_init(|| {
        let all: Vec<Spot> = serde_json::from_str(include_str!("../../../data/world/places.json")).expect("built-in places are valid");
        all.into_iter().flat_map(|s| [(s.body, s.foot), (s.body, s.ship)]).chain([CAMP]).collect()
    })
}

impl Boulder {
    /// Nothing of it is further from `at` than this.
    pub fn reach(&self) -> f64 {
        self.size * 1.9
    }

    /// Metres from a point to its surface, less than 0 inside it, and the way out. Never more than the
    /// true distance.
    pub fn gap(&self, p: DVec3) -> (f64, DVec3) {
        let (gap, n) = self.distance(self.rot.inverse() * (p - self.at));
        (gap, self.rot * n)
    }

    /// The same in its own axes, still in metres.
    pub fn distance(&self, p: DVec3) -> (f64, DVec3) {
        let q = p / self.size;
        let (gap, n) = cuts(self.shape).iter().map(|(n, far)| (n.dot(q) - far, *n)).max_by(|a, b| a.0.total_cmp(&b.0)).unwrap_or((f64::MAX, DVec3::Y));
        (gap * self.size, n)
    }

    /// Where a straight line first goes into it: how far along, 0 to 1, and the way out there.
    pub fn struck(&self, from: DVec3, along: DVec3) -> Option<(f64, DVec3)> {
        self.struck_here(self.rot.inverse() * (from - self.at), self.rot.inverse() * along).map(|(part, n)| (part, self.rot * n))
    }

    /// The same in its own axes, still in metres.
    pub fn struck_here(&self, from: DVec3, along: DVec3) -> Option<(f64, DVec3)> {
        let (q, way) = (from / self.size, along / self.size);
        let (mut enter, mut leave, mut normal) = (0.0, 1.0, -along.normalize_or(DVec3::Y));
        for (n, far) in cuts(self.shape) {
            let (off, speed) = (far - n.dot(q), n.dot(way));
            if speed.abs() < 1e-12 {
                if off < 0.0 {
                    return None;
                }
            } else if speed > 0.0 {
                leave = f64::min(leave, off / speed);
            } else if off / speed > enter {
                (enter, normal) = (off / speed, *n);
            }
        }
        (enter <= leave).then_some((enter, normal))
    }
}

/// Triangles for a shape of size 1: points, normals, counter-clockwise from outside, three to a triangle.
/// Each cut is one flat face, just as it is solid. With `fine` under 10 the corners are not worn.
pub fn mesh(shape: u8, fine: usize) -> (Vec<Vec3>, Vec<Vec3>) {
    let all = cuts(shape);
    let all = if fine < 10 { &all[..all.len() - WORN] } else { all };
    let (mut points, mut normals) = (Vec::new(), Vec::new());
    for (k, (n, far)) in all.iter().enumerate() {
        // Nobody sees the one it lies on.
        if n.y < -0.99 {
            continue;
        }
        // A wide square on the face, less what every other cut takes off it.
        let side = n.any_orthonormal_vector() * 9.0;
        let up = n.cross(side);
        let mut face = vec![*n * *far - side - up, *n * *far + side - up, *n * *far + side + up, *n * *far - side + up];
        for (other, _) in all.iter().zip(0..).filter(|(_, i)| *i != k) {
            let over = |p: DVec3| other.0.dot(p) - other.1;
            let ends = face.iter().zip(face.iter().cycle().skip(1));
            face = ends.flat_map(|(a, b)| {
                let (x, y) = (over(*a), over(*b));
                let cross = (x * y < 0.0).then(|| a.lerp(*b, x / (x - y)));
                (x <= 0.0).then_some(*a).into_iter().chain(cross)
            }).collect();
        }
        // Broken faces with worn edges: the light turns a little towards the corners.
        let lit = |p: DVec3| (*n * 0.82 + (p - DVec3::Y * 0.22).normalize() * 0.18).normalize().as_vec3();
        for i in 2..face.len() {
            let t = [face[0], face[i - 1], face[i]];
            points.extend(t.map(|p| p.as_vec3()));
            normals.extend(t.map(lit));
        }
    }
    (points, normals)
}

/// Boulders by world, moon and piece, kept to save working them out for everyone in every tick.
type Kept = HashMap<(u64, bool, u16, PieceId), Arc<[Boulder]>>;

impl World {
    /// The big boulders on one of the finest pieces of ground.
    pub fn boulders_on(&self, body: u16, id: PieceId) -> Arc<[Boulder]> {
        thread_local!(static SEEN: std::cell::RefCell<Kept> = std::cell::RefCell::default());
        let key = (self.key(), self.caves().is_some(), body, id);
        if let Some(found) = SEEN.with_borrow(|s| s.get(&key).cloned()) {
            return found;
        }
        let made: Arc<[Boulder]> = self.body(body).filter(|b| b.ground.is_some()).map(|b| self.find_boulders(b, id)).unwrap_or_default().into();
        SEEN.with_borrow_mut(|s| {
            if s.len() >= KEEP {
                s.clear();
            }
            s.insert(key, made.clone());
        });
        made
    }

    fn find_boulders(&self, b: &Body, id: PieceId) -> Vec<Boulder> {
        let edge = id.edge(b.radius);
        if id.depth != FINEST {
            return Vec::new();
        }
        let mut random = dice(id, 0xB16);
        let tries = TRIES * (edge / 100.0).powi(2);
        // On a small moon a piece has room for less than one, so some have none.
        let tries = tries.floor() as usize + usize::from(f64::from(random()) < tries.fract());
        let mut out = Vec::new();
        for _ in 0..tries {
            let [x, y, pick, size, turn, shape] = std::array::from_fn(|_| f64::from(random()));
            let dir = face_direction_of(id, x * CELLS as f64, y * CELLS as f64);
            let level = dir * b.radius;
            // In loose fields, like the small ones, and more where the rock is bare.
            let field = 0.30 + 0.8 * noise(level / 420.0, 81);
            // Hale has little level ground to land on, so there they keep to rock and to slopes.
            let field = if b.ground == Some(GroundKind::Hale) { field - 0.25 } else { field };
            if pick > field + 0.5 {
                continue;
            }
            let Some((height, up)) = self.whole_surface(b.id, level) else { continue };
            let Some((_, cover)) = self.land(b, dir, edge / CELLS as f64) else { continue };
            let size = SIZES.0 + (SIZES.1 - SIZES.0) * size.powi(2);
            if pick > field + 0.5 * cover.rock || cover.salt > 0.5 || cover.dune > SINKS || up.dot(dir) < STEEPEST {
                continue;
            }
            let at = dir * (b.radius + height);
            // Nor on a ledge or in a crack, where one side would hang in the air or be buried.
            let side = up.any_orthonormal_vector();
            let foot = |k: usize| at + DQuat::from_axis_angle(up, k as f64 * TAU / 6.0) * side * size;
            let off = |p: DVec3| self.whole_surface(b.id, p).map_or(f64::MAX, |(h, _)| (p.length() - b.radius - h) * up.dot(dir));
            if (0..6).any(|k| off(foot(k)).abs() > size * BENDS) {
                continue;
            }
            let caves = self.caves().is_some_and(|c| c.near(b.id, at, FROM_CAVES).next().is_some());
            let spot = spots().iter().any(|(on, p)| *on == i32::from(b.id) && p.distance(at) < FROM_SPOTS);
            if caves || spot || self.works_near(b, dir, APART) {
                continue;
            }
            let rot = DQuat::from_rotation_arc(DVec3::Y, up.lerp(dir, 0.5).normalize()) * DQuat::from_rotation_y(turn * TAU);
            out.push(Boulder { at, rot, size, shape: (shape * SHAPES as f64) as u8 });
        }
        out
    }

    /// Big boulders that reach within `reach` metres of a place in a moon's own axes.
    #[must_use]
    pub fn boulders_near(&self, body: u16, pos: DVec3, reach: f64) -> Vec<Boulder> {
        let Some(b) = self.body(body).filter(|b| b.ground.is_some()) else { return Vec::new() };
        // Far too high or too deep for any.
        if (pos.length() - b.radius).abs() > 20_000.0 {
            return Vec::new();
        }
        let widest = reach + SIZES.1 * 1.9;
        let pieces = self.solid_near(body, pos, widest);
        let all = pieces.into_iter().map(|id| self.boulders_on(body, id));
        all.flat_map(|on| on.iter().filter(|b| b.at.distance(pos) < reach + b.reach()).copied().collect::<Vec<_>>()).collect()
    }
}

/// Bases standing in view, by moon, place and reach: nothing big is drawn there, as it was cleared away when
/// they were built. `tl-sim` leaves the same ones out of what is solid.
pub type Cleared = Vec<(u16, DVec3, f64)>;
static CLEARED: std::sync::Mutex<Cleared> = std::sync::Mutex::new(Vec::new());

/// For the client, whenever a base comes into view, changes or goes.
pub fn set_cleared(all: Cleared) {
    if let Ok(mut c) = CLEARED.lock() {
        *c = all;
    }
}

pub fn cleared() -> Cleared {
    CLEARED.lock().map(|c| c.clone()).unwrap_or_default()
}

impl Boulder {
    /// Whether this one was cleared away for a base that reaches `reach` metres from `base`.
    pub fn gone(&self, base: DVec3, reach: f64) -> bool {
        self.at.distance(base) <= reach + self.reach()
    }
}
