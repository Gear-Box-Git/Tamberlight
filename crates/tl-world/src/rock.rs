//! One rock of the belt: its shape, its triangles, and what it feels like to touch.
//!
//! The shape is a distance from the middle for each direction, so a rock is one closed lump. A few
//! forms are shared, so distant rocks can be drawn as copies. Large rocks add detail of their own.
//! Places are in the rock's own frame, in metres from its middle, unless said otherwise.

use crate::belt::RockId;
use crate::ground::{crater, scattered};
use crate::noise::{hash, noise, smoothstep};
use crate::terrain::{face_coordinates, face_direction, square, Before, Piece, PieceId};
use glam::{DQuat, DVec3, Vec3};
use std::cell::Cell;
use std::f64::consts::{FRAC_PI_2, TAU};
use std::sync::OnceLock;
use tl_core::{FrameId, Pose};

/// How many shapes there are. The first half are angular, the rest cratered.
pub const FORMS: usize = 12;
/// Squares along one edge of a piece of rock.
pub const ROCK_CELLS: usize = 32;
/// The finest triangles are no longer than this, so boots and landing legs rest on what is drawn.
const FINEST_SPACING: f64 = 1.5;

#[derive(Clone, Copy, Debug)]
pub struct Rock {
    pub id: RockId,
    /// In the system frame. Rocks turn but never travel.
    pub centre: DVec3,
    /// No part is further from the middle than this.
    pub radius: f64,
    /// Ore quality, 0..=1.
    pub grade: f64,
    /// Turns the rock's own +Y to the axis it spins about.
    pub(crate) axis: DQuat,
    pub(crate) phase: f64,
    /// Radians per second.
    pub spin: f64,
    pub form: u8,
    pub(crate) seed: u32,
}

struct Form {
    seed: u32,
    /// Ellipsoid the rock starts from.
    axes: DVec3,
    /// Flat faces left by breaking: direction and distance from the middle.
    cuts: Vec<(DVec3, f64)>,
    angular: bool,
}

fn form(n: u8) -> &'static Form {
    static ALL: OnceLock<Vec<Form>> = OnceLock::new();
    &ALL.get_or_init(|| {
        (0..FORMS as i64).map(|n| {
            let roll = |k: i64| hash(n, k, 0, 4400) as f64 / u32::MAX as f64;
            let angular = n < FORMS as i64 / 2;
            let cuts = (0..if angular { 11 } else { 4 }).map(|k| {
                let (y, a) = (2.0 * roll(10 + 3 * k) - 1.0, TAU * roll(11 + 3 * k));
                let flat = (1.0 - y * y).sqrt();
                (DVec3::new(flat * a.cos(), y, flat * a.sin()), if angular { 0.42 } else { 0.5 } + 0.2 * roll(12 + 3 * k))
            }).collect();
            Form { seed: 5000 + 40 * n as u32, axes: DVec3::new(0.86, 0.5 + 0.24 * roll(1), 0.6 + 0.22 * roll(2)), cuts, angular }
        }).collect()
    })[n as usize]
}

/// Dust, bare rock, tone, and distance from the middle in metres.
type Skin = [f64; 4];

/// Distance from the middle for a direction, as a share of the radius, leaving out detail finer
/// than about twice `spacing` (also a share). `radius` and `seed` add a large rock's own detail.
fn shape(form: &Form, radius: f64, seed: u32, dir: DVec3, spacing: f64) -> (f64, Skin) {
    let keep = |wavelength: f64| smoothstep(1.5, 3.0, wavelength / spacing);
    let mut h = 1.0 / (dir / form.axes).length();
    h *= 1.0 + 0.26 * noise(dir * 1.3 + 7.0, form.seed) + 0.16 * noise(dir * 2.7, form.seed + 1);
    for (n, c) in &form.cuts {
        let s = dir.dot(*n);
        if s > 0.3 {
            // A smooth minimum, so edges are worn and not knife sharp.
            let (flat, k) = (c / s, if form.angular { 0.025 } else { 0.06 });
            let t = (0.5 + 0.5 * (h - flat) / k).clamp(0.0, 1.0);
            h = h + (flat - h) * t - k * t * (1.0 - t);
        }
    }
    let floor = Cell::new(0.0f64);
    let rim = Cell::new(0.0f64);
    let pits = |size: f64, seed: u32, share: f64| {
        let keep = keep(size * 0.5);
        if keep == 0.0 {
            return 0.0;
        }
        keep * scattered(dir, 1.0, size, seed, share, |away, wide, _| {
            floor.set(floor.get().max(keep * (1.0 - smoothstep(0.35, 0.95, away))));
            rim.set(rim.get().max(keep * smoothstep(0.75, 1.0, away) * (1.0 - smoothstep(1.0, 1.35, away))));
            crater(away, wide)
        })
    };
    if form.angular {
        h += 0.6 * pits(0.6, form.seed + 10, 0.4);
    } else {
        h += pits(1.15, form.seed + 10, 0.8) + pits(0.5, form.seed + 16, 0.9) + pits(0.24, form.seed + 22, 1.0);
    }
    let mut wave = 0.42;
    for k in 0..3 {
        if keep(wave) > 0.0 {
            // Creases on broken rock, soft lumps on worn rock.
            let n = noise(dir / wave, form.seed + 30 + k);
            h += keep(wave) * wave * if form.angular { 0.2 * (0.35 - n.abs()) } else { 0.1 * n };
        }
        wave *= 0.5;
    }
    // From here on every rock is its own.
    let mut n = 0;
    while wave * radius > 3.0 && keep(wave) > 0.0 {
        h += keep(wave) * wave * 0.09 * noise(dir / wave, seed.wrapping_add(n));
        if !form.angular || radius > 60.0 {
            h += pits(wave * 2.0, seed.wrapping_add(50 + 8 * n), 0.45);
        }
        wave *= 0.45;
        n += 1;
    }
    let tone = 0.5 + 0.5 * noise(dir * 1.9, form.seed + 38) + 0.3 * noise(dir * 5.0, form.seed + 39);
    let h = h.clamp(0.2, 1.0);
    (h, [floor.get().min(1.0), rim.get().min(1.0), tone.clamp(0.0, 1.0), h * radius])
}

/// A square of points on one cube face, with one extra all round for the normals.
struct Sheet {
    points: Vec<DVec3>,
    normals: Vec<Vec3>,
    skins: Vec<Skin>,
}

fn sheet(at: impl Fn(DVec3, f64) -> (f64, Skin), face: u8, across: usize, (x, y): (usize, usize), cells: usize) -> Sheet {
    let wide = cells + 3;
    let grid: Vec<(DVec3, Skin)> = (0..wide * wide).map(|k| {
        let edge = |from: usize, k: usize| -1.0 + 2.0 * ((from + k) as f64 - 1.0) / across as f64;
        let dir = face_direction(face, edge(x, k % wide), edge(y, k / wide));
        let (h, skin) = at(dir, FRAC_PI_2 / across as f64);
        (dir * h, skin)
    }).collect();
    let mut out = Sheet { points: Vec::new(), normals: Vec::new(), skins: Vec::new() };
    for j in 1..=cells + 1 {
        for i in 1..=cells + 1 {
            let g = |i: usize, j: usize| grid[j * wide + i].0;
            out.points.push(g(i, j));
            out.normals.push((g(i + 1, j) - g(i - 1, j)).cross(g(i, j + 1) - g(i, j - 1)).normalize().as_vec3());
            out.skins.push(grid[j * wide + i].1);
        }
    }
    out
}

fn squares(cells: usize, first: u32) -> impl Iterator<Item = u32> {
    (0..cells * cells).flat_map(move |k| square(k % cells, k / cells).map(|(a, b)| first + (b * (cells + 1) + a) as u32))
}

/// A whole shared form as one mesh of radius 1, for drawing many copies. `across` is squares along
/// a cube edge; with [`ROCK_CELLS`] it matches a rock's coarsest pieces exactly.
pub fn form_mesh(n: u8, across: usize) -> Piece {
    let f = form(n);
    let mut piece = empty(PieceId::ROOTS[0], DVec3::ZERO);
    for face in 0..6 {
        let s = sheet(|dir, spacing| shape(f, 1.0, 0, dir, spacing), face, across, (0, 0), across);
        piece.triangles.extend(squares(across, piece.points.len() as u32));
        piece.points.extend(s.points.iter().map(|p| p.as_vec3()));
        piece.normals.extend(s.normals);
        piece.cover.extend(s.skins.iter().map(cover));
    }
    piece.solid = piece.triangles.len();
    piece
}

fn empty(id: PieceId, origin: DVec3) -> Piece {
    Piece { id, origin, points: Vec::new(), normals: Vec::new(), cover: Vec::new(), texture: Vec::new(), before: Vec::new(), triangles: Vec::new(), solid: 0, props: Vec::new(), boulders: Vec::new(), big: Vec::new() }
}

fn cover(s: &Skin) -> [f32; 5] {
    [s[0] as f32, s[1] as f32, s[2] as f32, 1.0, s[3] as f32]
}

impl Rock {
    /// Where it is and how it is turned, in the system frame.
    pub fn pose(&self, seconds: f64) -> Pose {
        Pose { frame: FrameId::System, pos: self.centre, rot: self.axis * DQuat::from_rotation_y(self.angle(seconds)) }
    }

    /// Turn about its own +Y, in radians.
    pub(crate) fn angle(&self, seconds: f64) -> f64 {
        // Whole turns are dropped first, so long uptimes stay exact.
        let turn = if self.spin > 0.0 { (seconds % (TAU / self.spin)) * self.spin } else { 0.0 };
        (turn + self.phase) % TAU
    }

    /// Velocity of a point of the rock, given from its middle in system axes.
    pub fn velocity(&self, arm: DVec3) -> DVec3 {
        (self.axis * DVec3::Y * self.spin).cross(arm)
    }

    /// Depth of the pieces that are collided with.
    pub fn finest(&self) -> u8 {
        (self.radius * FRAC_PI_2 / ROCK_CELLS as f64 / FINEST_SPACING).log2().ceil().max(0.0) as u8
    }

    fn shape(&self, dir: DVec3, spacing: f64) -> (f64, Skin) {
        let (h, skin) = shape(form(self.form), self.radius, self.seed, dir, spacing);
        (h * self.radius, skin)
    }

    /// One piece, as for a moon's ground. `cover` is dust, bare rock, tone, ore, and distance from
    /// the middle. `texture` is not wrapped.
    pub fn piece(&self, id: PieceId) -> Piece {
        let n = ROCK_CELLS;
        let s = sheet(|dir, spacing| self.shape(dir, spacing), id.face, n << id.depth, (id.x as usize * n, id.y as usize * n), n);
        let origin = s.points[(n + 1) * (n / 2) + n / 2];
        let mut piece = empty(id, origin);
        piece.points = s.points.iter().map(|p| (*p - origin).as_vec3()).collect();
        piece.texture = s.points.iter().map(|p| p.as_vec3()).collect();
        piece.normals = s.normals;
        piece.cover = s.skins.iter().map(cover).collect();
        piece.cover.iter_mut().for_each(|c| c[3] = self.grade as f32);
        self.shape_before(&mut piece);
        piece.triangles.extend(squares(n, 0));
        piece.solid = piece.triangles.len();
        // Skirts hide the cracks between pieces of different depth.
        let drop = -origin.normalize().as_vec3() * (id.edge(self.radius) / n as f64 * 1.5) as f32;
        let edges: [fn(usize) -> usize; 4] = [
            |k| k,
            |k| k * (ROCK_CELLS + 1) + ROCK_CELLS,
            |k| (ROCK_CELLS + 1) * (ROCK_CELLS + 1) - 1 - k,
            |k| (ROCK_CELLS - k) * (ROCK_CELLS + 1),
        ];
        for edge in edges {
            let first = piece.points.len() as u32;
            for k in 0..=n {
                let from = edge(k);
                piece.points.push(piece.points[from] + drop);
                piece.texture.push(piece.texture[from] + drop);
                piece.normals.push(piece.normals[from]);
                piece.cover.push(piece.cover[from]);
                if let Some(was) = piece.before.get(from).copied() {
                    piece.before.push(was);
                }
            }
            for k in 0..n {
                let (a, b, c) = (edge(k) as u32, edge(k + 1) as u32, first + k as u32);
                piece.triangles.extend([a, c, c + 1, a, c + 1, b]);
            }
        }
        piece
    }

    /// Fills in `before`: the same points on the coarser piece that this is a quarter of.
    fn shape_before(&self, piece: &mut Piece) {
        let (id, n) = (piece.id, ROCK_CELLS);
        let Some(whole) = id.parent() else { return };
        let (half, x0, y0) = (n / 2, id.x as usize * n / 2, id.y as usize * n / 2);
        let s = sheet(|dir, spacing| self.shape(dir, spacing), id.face, n << whole.depth, (x0, y0), half);
        for (k, own) in piece.points.iter().enumerate() {
            let (x, y) = (k % (n + 1), k / (n + 1));
            // Halfway along an edge, or along the line a square is cut by, or on a corner, which is both.
            let (a, b) = ((y / 2) * (half + 1) + x / 2, y.div_ceil(2) * (half + 1) + x.div_ceil(2));
            let (c, d) = (cover(&s.skins[a]), cover(&s.skins[b]));
            piece.before.push(Before {
                normal: (s.normals[a] + s.normals[b]).normalize(),
                up: 0.0,
                by: ((s.points[a] + s.points[b]) * 0.5 - piece.origin).as_vec3() - *own,
                cover: [(c[0] + d[0]) * 0.5, (c[1] + d[1]) * 0.5, (c[2] + d[2]) * 0.5, self.grade as f32],
            });
        }
    }

    /// Finest pieces that may come within `reach` of a place, for collision.
    pub fn solid_near(&self, pos: DVec3, reach: f64) -> Vec<PieceId> {
        let (depth, mut found) = (self.finest(), Vec::new());
        let mut stack = PieceId::ROOTS.to_vec();
        while let Some(id) = stack.pop() {
            // A cone round the piece, a little too wide, holds all of it.
            let middle = id.middle();
            let half = 0.8 * id.edge(1.0);
            let near = if half > 0.9 { DVec3::ZERO } else { closest_on_cone(pos, middle, half, self.radius) };
            if half <= 0.9 && near.distance(pos) > reach || pos.length() > reach + self.radius {
                continue;
            }
            if id.depth == depth { found.push(id) } else { stack.extend(id.children()) }
        }
        found.sort_unstable();
        found
    }

    /// Distance from the middle, and normal, of the drawn rock in the direction of a place.
    /// This is the flat triangle itself at the finest level.
    pub fn surface(&self, pos: DVec3) -> (f64, DVec3) {
        let dir = pos.normalize_or(DVec3::Y);
        let (face, u, v) = face_coordinates(dir);
        let n = (ROCK_CELLS << self.finest()) as f64;
        let local = |t: f64| ((t + 1.0) * 0.5 * n).clamp(0.0, n - 1e-9);
        let (fi, fj) = (local(u), local(v));
        let corners = square(fi as usize, fj as usize);
        let tri = if fi.fract() >= fj.fract() { &corners[..3] } else { &corners[3..] };
        let p = [0, 1, 2].map(|k| {
            let edge = |i: usize| -1.0 + 2.0 * i as f64 / n;
            let d = face_direction(face, edge(tri[k].0), edge(tri[k].1));
            d * self.shape(d, FRAC_PI_2 / n).0
        });
        let normal = (p[1] - p[0]).cross(p[2] - p[0]).normalize();
        (p[0].dot(normal) / dir.dot(normal), normal)
    }

    /// Metres outside the rock, less than 0 inside, and the outward normal. The sign is exact; the
    /// size is exact close to the rock and only a guide further off.
    pub fn distance(&self, pos: DVec3) -> (f64, DVec3) {
        let (surface, normal) = self.surface(pos);
        ((pos.length() - surface) * normal.dot(pos.normalize_or(DVec3::Y)), normal)
    }

    /// Where a ray from `from` along the unit vector `dir` meets the finest triangles, if within
    /// `reach`, and the normal there. Starting inside counts as a hit at 0. A ray that only grazes an
    /// edge can slip past it, by centimetres.
    pub fn ray(&self, from: DVec3, dir: DVec3, reach: f64) -> Option<(f64, DVec3)> {
        let along = -from.dot(dir);
        let half = self.radius * self.radius - (from + dir * along).length_squared();
        if half <= 0.0 {
            return None;
        }
        let (mut t, end) = ((along - half.sqrt()).max(0.0), (along + half.sqrt()).min(reach));
        let above = |t: f64| {
            let p = from + dir * t;
            p.length() - self.surface(p).0
        };
        let least = FRAC_PI_2 / (ROCK_CELLS << self.finest()) as f64 * self.radius * 0.25;
        // The last two steps: distance and gap.
        let mut past = [(t, f64::INFINITY); 2];
        while t <= end {
            let gap = above(t);
            let mut inside = (gap <= 0.0).then_some(t);
            if inside.is_none() && past[1].1 < past[0].1 && past[1].1 <= gap {
                // It came close and drew away again, so look between the steps for a clipped edge.
                let (mut a, mut b) = (past[0].0, t);
                for _ in 0..16 {
                    let (c, d) = (a + (b - a) * 0.382, a + (b - a) * 0.618);
                    if above(c) < above(d) { b = d } else { a = c }
                }
                inside = (above(a) <= 0.0).then_some(a);
            }
            if let Some(mut into) = inside {
                let mut out = if into > past[1].0 { past[1].0 } else { past[0].0 };
                for _ in 0..40 {
                    let mid = 0.5 * (out + into);
                    if above(mid) > 0.0 { out = mid } else { into = mid }
                }
                return Some((into, self.surface(from + dir * into).1));
            }
            past = [past[1], (t, gap)];
            // Slopes are gentle enough that a third of the gap does not jump through.
            t = if t < end { (t + (gap * 0.33).max(least)).min(end) } else { f64::INFINITY };
        }
        None
    }
}

/// Closest point to `pos` of the part of a ball within `half` radians of `axis`.
fn closest_on_cone(pos: DVec3, axis: DVec3, half: f64, radius: f64) -> DVec3 {
    let r = pos.length().min(radius);
    let dir = pos.normalize_or(axis);
    if dir.angle_between(axis) <= half {
        return dir * r;
    }
    let side = dir.reject_from_normalized(axis).normalize_or(axis.any_orthonormal_vector());
    let edge = axis * half.cos() + side * half.sin();
    edge * pos.dot(edge).clamp(0.0, radius)
}
