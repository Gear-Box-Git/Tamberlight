//! Ground as triangles. The server collides with the same finest-level pieces the client draws.
//!
//! Each moon is a cube blown up into a ball. Every face splits into four again and again, and a
//! piece at any depth has the same number of triangles.

use crate::boulder::Boulder;
use crate::data::Body;
use crate::ground::{self, Cover};
use crate::World;
use glam::{DVec2, DVec3, DVec4, Vec3, Vec4};
use std::collections::HashMap;
use std::f64::consts::FRAC_PI_4;

/// Tones above this are for the sand that has come out of a cave. To the eye it is pale enough already.
const MOST_TONE: f64 = 0.85;

/// Cover as the shader gets it: rock or dune, salt, scrub, tone.
fn drawn(c: &Cover) -> [f32; 4] {
    [c.rock_or_dune(), c.salt as f32, c.scrub as f32, c.tone.min(MOST_TONE) as f32]
}

/// Squares along one edge of a piece.
pub const CELLS: usize = 64;
/// At Oru the finest pieces are about 154 m across, with a point every 2.4 m.
pub const FINEST: u8 = 11;
/// Ground this close to the camera is always at its finest, whatever the graphics settings.
pub const ALWAYS_FINE: f64 = 200.0;
/// Seconds that ground takes to slide from the shape of a coarse piece into that of its four finer ones, or back.
const SETTLE: f64 = 0.6;
/// The coarsest pieces that carry boulders.
pub const BOULDERS_FROM: u8 = FINEST - 2;
/// The coarsest pieces that carry the big ones, which are solid: see [`crate::boulder`].
pub const BIG_FROM: u8 = FINEST - 3;
/// Nobody bumps into a small boulder, so none stands higher than a knee, however wide it is.
pub const BOULDER_TOP: f32 = 0.6;
/// How high the drawn stone reaches for a size of 1. The shape is made in `world.gd`.
pub const STONE_TOP: f32 = 0.98;
/// Texture coordinates repeat after this many metres. A power of two, so textures tile exactly.
pub const WRAP: f64 = 4096.0;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct PieceId {
    pub face: u8,
    pub depth: u8,
    pub x: u32,
    pub y: u32,
}

/// Right, up and outward for each cube face. Right x up = outward.
const FACES: [[DVec3; 3]; 6] = [
    [DVec3::NEG_Z, DVec3::Y, DVec3::X],
    [DVec3::Z, DVec3::Y, DVec3::NEG_X],
    [DVec3::X, DVec3::NEG_Z, DVec3::Y],
    [DVec3::X, DVec3::Z, DVec3::NEG_Y],
    [DVec3::X, DVec3::Y, DVec3::Z],
    [DVec3::NEG_X, DVec3::Y, DVec3::NEG_Z],
];

/// Face coordinates in -1..=1 to a direction, spread so that pieces are about equal in size.
pub(crate) fn face_direction(face: u8, u: f64, v: f64) -> DVec3 {
    let [right, up, out] = FACES[face as usize];
    (out + right * (u * FRAC_PI_4).tan() + up * (v * FRAC_PI_4).tan()).normalize()
}

/// The direction of a place in a piece's grid.
pub(crate) fn face_direction_of(id: PieceId, i: f64, j: f64) -> DVec3 {
    id.point(i, j)
}

pub(crate) fn face_coordinates(dir: DVec3) -> (u8, f64, f64) {
    let face = (0..6u8).max_by(|a, b| dir.dot(FACES[*a as usize][2]).total_cmp(&dir.dot(FACES[*b as usize][2]))).unwrap_or(0);
    let [right, up, out] = FACES[face as usize];
    let w = dir.dot(out);
    (face, (dir.dot(right) / w).atan() / FRAC_PI_4, (dir.dot(up) / w).atan() / FRAC_PI_4)
}

impl PieceId {
    pub const ROOTS: [PieceId; 6] = [
        PieceId { face: 0, depth: 0, x: 0, y: 0 },
        PieceId { face: 1, depth: 0, x: 0, y: 0 },
        PieceId { face: 2, depth: 0, x: 0, y: 0 },
        PieceId { face: 3, depth: 0, x: 0, y: 0 },
        PieceId { face: 4, depth: 0, x: 0, y: 0 },
        PieceId { face: 5, depth: 0, x: 0, y: 0 },
    ];

    pub fn children(self) -> [PieceId; 4] {
        std::array::from_fn(|i| PieceId {
            depth: self.depth + 1,
            x: self.x * 2 + (i as u32 & 1),
            y: self.y * 2 + (i as u32 >> 1),
            ..self
        })
    }

    /// The piece of a given depth under a direction.
    pub fn under(dir: DVec3, depth: u8) -> PieceId {
        let (face, u, v) = face_coordinates(dir);
        let n = 1u32 << depth;
        let cell = |t: f64| (((t + 1.0) * 0.5 * n as f64).max(0.0) as u32).min(n - 1);
        PieceId { face, depth, x: cell(u), y: cell(v) }
    }

    /// Direction of a grid point. Points outside 0..=CELLS belong to the neighbours.
    pub fn point(self, i: f64, j: f64) -> DVec3 {
        let step = 2.0 / (1u64 << self.depth) as f64;
        face_direction(self.face, -1.0 + step * (self.x as f64 + i / CELLS as f64), -1.0 + step * (self.y as f64 + j / CELLS as f64))
    }

    /// Where a direction falls in this piece's grid. Outside 0..=CELLS if it is over another piece.
    pub(crate) fn locate(self, dir: DVec3) -> DVec2 {
        let (_, u, v) = face_coordinates(dir);
        let n = (1u64 << self.depth) as f64;
        let local = |t: f64, at: u32| (((t + 1.0) * 0.5) * n - at as f64) * CELLS as f64;
        DVec2::new(local(u, self.x), local(v, self.y))
    }

    pub fn middle(self) -> DVec3 {
        self.point(CELLS as f64 / 2.0, CELLS as f64 / 2.0)
    }

    /// The piece this one is a quarter of.
    pub fn parent(self) -> Option<Self> {
        (self.depth > 0).then(|| Self { depth: self.depth - 1, x: self.x / 2, y: self.y / 2, ..self })
    }

    /// About how long one edge is on the ground.
    pub fn edge(self, radius: f64) -> f64 {
        radius * std::f64::consts::FRAC_PI_2 / (1u64 << self.depth) as f64
    }
}

/// One piece of ground. Points are measured from `origin`, in the body's own axes.
#[derive(Clone, Debug)]
pub struct Piece {
    pub id: PieceId,
    pub origin: DVec3,
    pub points: Vec<Vec3>,
    pub normals: Vec<Vec3>,
    /// Rock, salt, scrub, tone, and height above datum.
    pub cover: Vec<[f32; 5]>,
    /// Position modulo [`WRAP`], unbroken within the piece.
    pub texture: Vec<Vec3>,
    /// The ground that this piece takes the place of, at each point. A piece is drawn in that shape when it comes, and
    /// slides into its own, so nothing jumps: see [`Settling`].
    /// May be shorter than `points`: what is missing stays where it is.
    pub before: Vec<Before>,
    /// Counter-clockwise from above. The first `solid` entries are ground; the rest are skirts that
    /// hide gaps between pieces of different size, and must not be collided with.
    pub triangles: Vec<u32>,
    pub solid: usize,
    pub props: Vec<Prop>,
    /// Wide low stones, the same ones on the pieces from [`BOULDERS_FROM`] on, so that they can be
    /// drawn far off and stay where they are when a piece splits.
    pub boulders: Vec<Prop>,
    /// The ones too big to walk through, and where each stands on this piece as it is drawn.
    pub big: Vec<(Boulder, Vec3)>,
}

/// Coarse ground under or over a point of the finer piece that follows it.
#[derive(Clone, Copy, Debug)]
pub struct Before {
    pub normal: Vec3,
    /// How much higher it is, metres.
    pub up: f32,
    /// For a rock of the belt, which has no up: the whole way there.
    pub by: Vec3,
    /// As in [`Piece::cover`], without the height.
    pub cover: [f32; 4],
}

/// A loose stone or a tuft of scrub. Scenery only: too small to stop a foot or a wheel.
#[derive(Clone, Copy, Debug)]
pub struct Prop {
    pub at: Vec3,
    pub up: Vec3,
    pub turn: f32,
    pub size: f32,
    pub scrub: bool,
}

const ROW: usize = CELLS + 1;
/// Places tried for a boulder on 100 m by 100 m.
const BOULDERS: f64 = 45.0;

/// A number in 16 bits. Good to one part in two thousand; nothing here is near the ends of its range.
pub(crate) fn half(v: f32) -> u16 {
    let bits = v.to_bits();
    let sign = (bits >> 16 & 0x8000) as u16;
    let size = bits & 0x7fff_ffff;
    // Too small to matter, and too large to hold.
    if size < 0x3880_0000 {
        return sign;
    }
    sign | (((size - 0x3800_0000 + 0x1000) >> 13).min(0x7bff)) as u16
}

impl Piece {
    /// What ground.gdshader slides this point away from, as four numbers of 16 bits: x and z of the normal folded out on a
    /// square with y as the pole, how much higher it is, and 1. All are 0 where nothing is known, and the point stays.
    pub fn packed(&self, point: usize) -> [u8; 8] {
        let Some(was) = self.before.get(point) else { return [0; 8] };
        let n = was.normal / was.normal.abs().element_sum();
        let (x, z) = if n.y >= 0.0 { (n.x, n.z) } else { ((1.0 - n.z.abs()) * 1f32.copysign(n.x), (1.0 - n.x.abs()) * 1f32.copysign(n.z)) };
        let mut out = [0; 8];
        for (to, v) in out.chunks_mut(2).zip([x, z, was.up, 1.0]) {
            to.copy_from_slice(&half(v).to_le_bytes());
        }
        out
    }

    /// The point of the drawn ground at a place in the grid, on the same triangle as the ground.
    fn height_at(&self, grid: DVec2) -> Option<Vec3> {
        let cells = CELLS as f64;
        // A hair outside is rounding, not another piece.
        if grid.min_element() < -0.01 || grid.max_element() > cells + 0.01 {
            return None;
        }
        let (x, y) = (grid.x.clamp(0.0, cells), grid.y.clamp(0.0, cells));
        let (i, j) = ((x as usize).min(CELLS - 1), (y as usize).min(CELLS - 1));
        let k = j * ROW + i;
        let (a, b, c, d) = (self.points[k], self.points[k + 1], self.points[k + ROW], self.points[k + ROW + 1]);
        let (s, t) = ((x - i as f64) as f32, (y - j as f64) as f32);
        Some(if s >= t { a + (b - a) * s + (d - b) * t } else { a + (c - a) * t + (d - c) * s })
    }
}

/// Which corner points make up the two triangles of a square.
pub(crate) fn square(i: usize, j: usize) -> [(usize, usize); 6] {
    [(i, j), (i + 1, j), (i + 1, j + 1), (i, j), (i + 1, j + 1), (i, j + 1)]
}

impl World {
    /// Fills in `before`: the quarter of `whole` that `piece` stands on, on the same triangles as it is drawn with.
    fn shape_before(&self, b: &Body, whole: PieceId, piece: &mut Piece) {
        const HALF: usize = CELLS / 2;
        const WIDE: usize = HALF + 3;
        let spacing = whole.edge(b.radius) / CELLS as f64;
        let (x0, y0) = ((piece.id.x % 2) as usize * HALF, (piece.id.y % 2) as usize * HALF);
        // One extra point all round, for the normals.
        let (grid, covers): (Vec<DVec3>, Vec<DVec4>) = (0..WIDE * WIDE).map(|k| {
            let dir = whole.point((x0 + k % WIDE) as f64 - 1.0, (y0 + k / WIDE) as f64 - 1.0);
            let (h, c) = self.land(b, dir, spacing).unwrap_or_default();
            (dir * (b.radius + h), Vec4::from(drawn(&c)).as_dvec4())
        }).unzip();
        let at = |i: usize, j: usize| grid[(j + 1) * WIDE + i + 1];
        let cover = |i: usize, j: usize| covers[(j + 1) * WIDE + i + 1];
        let normal = |i: usize, j: usize| {
            let g = |di: usize, dj: usize| grid[(j + dj) * WIDE + i + di];
            (g(2, 1) - g(0, 1)).cross(g(1, 2) - g(1, 0)).normalize()
        };
        for y in 0..ROW {
            for x in 0..ROW {
                let (i, j) = ((x / 2).min(HALF - 1), (y / 2).min(HALF - 1));
                let (s, t) = ((x - i * 2) as f64 * 0.5, (y - j * 2) as f64 * 0.5);
                // The three corners it lies between, and how much of each.
                let (m, of_m) = if s >= t { ((i + 1, j), s - t) } else { ((i, j + 1), t - s) };
                let (of_a, of_d) = (1.0 - s.max(t), s.min(t));
                let own = (piece.origin + piece.points[y * ROW + x].as_dvec3()).length();
                let flat = at(i, j) * of_a + at(m.0, m.1) * of_m + at(i + 1, j + 1) * of_d;
                let leans = normal(i, j) * of_a + normal(m.0, m.1) * of_m + normal(i + 1, j + 1) * of_d;
                let cover = cover(i, j) * of_a + cover(m.0, m.1) * of_m + cover(i + 1, j + 1) * of_d;
                piece.before.push(Before { normal: leans.normalize().as_vec3(), up: (flat.length() - own) as f32, by: Vec3::ZERO, cover: cover.as_vec4().to_array() });
            }
        }
    }

    /// Builds one piece, or `None` if the body has no ground of its own.
    pub fn piece(&self, body: u16, id: PieceId) -> Option<Piece> {
        let b = self.body(body)?;
        b.ground?;
        let spacing = id.edge(b.radius) / CELLS as f64;
        let land = |i: f64, j: f64| {
            let dir = id.point(i, j);
            let (h, cover) = self.land(b, dir, spacing).unwrap_or_default();
            (dir * (b.radius + h), h, cover)
        };
        // One extra point all round, so that normals agree across edges.
        let wide = CELLS + 3;
        let grid: Vec<(DVec3, f64, Cover)> =
            (0..wide * wide).map(|k| land((k % wide) as f64 - 1.0, (k / wide) as f64 - 1.0)).collect();
        let g = |i: usize, j: usize| &grid[(j + 1) * wide + i + 1];
        let origin = g(CELLS / 2, CELLS / 2).0;
        let base = origin.map(|c| c.rem_euclid(WRAP));

        let total = ROW * ROW + 4 * ROW;
        let mut piece = Piece {
            id,
            origin,
            points: Vec::with_capacity(total),
            normals: Vec::with_capacity(total),
            cover: Vec::with_capacity(total),
            texture: Vec::with_capacity(total),
            before: Vec::with_capacity(total),
            triangles: Vec::with_capacity((CELLS * CELLS + 4 * CELLS) * 6),
            solid: CELLS * CELLS * 6,
            props: Vec::new(),
            boulders: Vec::new(),
            big: Vec::new(),
        };
        for j in 0..ROW {
            for i in 0..ROW {
                let (p, h, c) = g(i, j);
                let at = |di: usize, dj: usize| grid[(j + dj) * wide + i + di].0;
                let normal = (at(2, 1) - at(0, 1)).cross(at(1, 2) - at(1, 0)).normalize();
                piece.points.push((*p - origin).as_vec3());
                piece.normals.push(normal.as_vec3());
                let [r, g, b, a] = drawn(c);
                piece.cover.push([r, g, b, a, *h as f32]);
                piece.texture.push((base + (*p - origin)).as_vec3());
            }
        }
        for j in 0..CELLS {
            for i in 0..CELLS {
                piece.triangles.extend(square(i, j).map(|(a, b)| (b * ROW + a) as u32));
            }
        }
        if let Some(whole) = id.parent() {
            self.shape_before(b, whole, &mut piece);
        }
        // Skirts: each edge again, dropped, facing outward.
        let drop = origin.normalize().as_vec3() * -(spacing * 2.0 + 0.5) as f32;
        let edges: [fn(usize) -> usize; 4] =
            [|k| k, |k| k * ROW + CELLS, |k| CELLS * ROW + CELLS - k, |k| (CELLS - k) * ROW];
        for edge in edges {
            let first = piece.points.len() as u32;
            for k in 0..ROW {
                let from = edge(k);
                piece.points.push(piece.points[from] + drop);
                piece.normals.push(piece.normals[from]);
                piece.cover.push(piece.cover[from]);
                piece.texture.push(piece.texture[from] + drop);
                if let Some(was) = piece.before.get(from).copied() {
                    piece.before.push(was);
                }
            }
            for k in 0..CELLS {
                let (a, b) = (edge(k) as u32, edge(k + 1) as u32);
                let (c, d) = (first + k as u32, first + k as u32 + 1);
                piece.triangles.extend([a, c, d, a, d, b]);
            }
        }
        if id.depth >= BIG_FROM {
            let split = 1u32 << (FINEST - id.depth);
            for n in 0..split * split {
                let small = PieceId { depth: FINEST, x: id.x * split + n % split, y: id.y * split + n / split, ..id };
                for big in self.boulders_on(body, small).iter() {
                    let at = if split == 1 { Some((big.at - origin).as_vec3()) } else { piece.height_at(id.locate(big.at.normalize())) };
                    piece.big.extend(at.map(|at| (*big, at)));
                }
            }
        }
        if id.depth >= BOULDERS_FROM {
            self.boulders(b, &mut piece);
            if self.works_near(b, id.middle(), id.edge(b.radius)) {
                piece.boulders.retain(|p| !self.cleared(b, (origin + p.at.as_dvec3()).normalize()));
            }
        }
        if id.depth == FINEST {
            scatter(&mut piece);
            if self.works_near(b, id.middle(), id.edge(b.radius)) {
                piece.props.retain(|p| !self.cleared(b, (origin + p.at.as_dvec3()).normalize()));
            }
            for patch in self.caves().into_iter().flat_map(|c| c.patches(body, id)) {
                patch.apply(&mut piece);
            }
        }
        Some(piece)
    }

    /// Whether a boulder lies somewhere, and its size, are asked of the finest ground under it, so
    /// that every piece over the same spot agrees. Its height is that of the piece it is drawn on.
    fn boulders(&self, b: &crate::data::Body, piece: &mut Piece) {
        let id = piece.id;
        let split = 1u32 << (FINEST - id.depth);
        let up = piece.origin.normalize().as_vec3();
        for small in (0..split * split).map(|n| PieceId { depth: FINEST, x: id.x * split + n % split, y: id.y * split + n / split, ..id }) {
            let mut random = dice(small, 0x5EED);
            let spacing = small.edge(b.radius) / CELLS as f64;
            // By area, since the pieces of a small moon are smaller.
            let tries = (BOULDERS * (small.edge(b.radius) / 100.0).powi(2)).round() as usize;
            for _ in 0..tries {
                let (x, y, pick, size, turn) = (random(), random(), random(), random(), random());
                // They lie in fields, below rock and seldom on salt. Most places are ruled out before the
                // ground is worked out, which costs far more.
                let level = small.point(x as f64 * CELLS as f64, y as f64 * CELLS as f64) * b.radius;
                let field = 0.25 + 0.75 * crate::noise::noise(level / 170.0, 71) + 0.4 * crate::noise::noise(level / 45.0, 72);
                let wanted = |rock: f64, salt: f64| (field + 0.55 * rock).clamp(0.05, 1.0) * (1.0 - 0.95 * salt);
                if pick as f64 > wanted(1.0, 0.0) {
                    continue;
                }
                let ground = |dx: f64, dy: f64| {
                    let dir = small.point(x as f64 * CELLS as f64 + dx, y as f64 * CELLS as f64 + dy);
                    let (h, cover) = self.land(b, dir, spacing).unwrap_or_default();
                    (dir * (b.radius + h), cover)
                };
                let (at, cover) = ground(0.0, 0.0);
                if pick as f64 > wanted(cover.rock, cover.salt.max(cover.dune)) {
                    continue;
                }
                let lean = (ground(1.0, 0.0).0 - at).cross(ground(0.0, 1.0).0 - at).normalize().as_vec3();
                // Nor does one lie on a ledge or in a crack, where it would hang in the air or be buried.
                let behind = (at - ground(-1.0, 0.0).0).cross(at - ground(0.0, -1.0).0).normalize().as_vec3();
                if lean.dot(up) < 0.85 || lean.dot(behind) < 0.95 {
                    continue;
                }
                let size = 0.45 + 1.35 * size.powi(2);
                let Some(on) = piece.height_at(id.locate(at.normalize())) else { continue };
                let sunk = (size * STONE_TOP - BOULDER_TOP).max(0.0);
                piece.boulders.push(Prop { at: on - lean * sunk, up: lean, turn: turn * std::f32::consts::TAU, size, scrub: false });
            }
        }
    }

    /// Finest pieces that reach within `reach` metres of a position, for collision.
    pub fn solid_near(&self, body: u16, pos: DVec3, reach: f64) -> Vec<PieceId> {
        let Some(b) = self.body(body).filter(|b| b.ground.is_some()) else { return Vec::new() };
        let Some(up) = pos.try_normalize() else { return Vec::new() };
        let (east, north) = ground::compass(up);
        let edge = PieceId { face: 0, depth: FINEST, x: 0, y: 0 }.edge(b.radius);
        // Step by less than the narrowest piece, so none is missed.
        let n = (reach / (edge * 0.6)).ceil().max(1.0) as i32;
        let mut found: Vec<PieceId> = (-n..=n)
            .flat_map(|i| (-n..=n).map(move |j| (i as f64 / n as f64 * reach, j as f64 / n as f64 * reach)))
            .map(|(e, s)| PieceId::under((up * b.radius + east * e + north * s).normalize(), FINEST))
            .collect();
        found.sort_unstable();
        found.dedup();
        found
    }

    /// Height above datum and normal of the drawn ground straight below or above a position.
    /// This is the flat triangle itself, so feet placed here touch what the player sees.
    /// With caves open there is no ground over a mouth, and this gives `None` there.
    pub fn surface(&self, body: u16, pos: DVec3) -> Option<(f64, DVec3)> {
        if let Some(caves) = self.caves() {
            let (b, dir) = (self.body(body)?, pos.try_normalize()?);
            let id = PieceId::under(dir, FINEST);
            if let Some(cut) = caves.patches(body, id).find_map(|p| p.surface(id.locate(dir), dir)) {
                return cut.map(|(r, normal)| (r - b.radius, normal));
            }
        }
        self.whole_surface(body, pos)
    }

    /// A finest-level grid point in the body's frame.
    pub(crate) fn grid_point(&self, body: u16, id: PieceId, i: usize, j: usize) -> DVec3 {
        let dir = id.point(i as f64, j as f64);
        let Some(b) = self.body(body) else { return dir };
        dir * (b.radius + self.land(b, dir, id.edge(b.radius) / CELLS as f64).unwrap_or_default().0)
    }

    /// The ground as it is without caves.
    pub(crate) fn whole_surface(&self, body: u16, pos: DVec3) -> Option<(f64, DVec3)> {
        let b = self.body(body)?;
        b.ground?;
        let dir = pos.try_normalize()?;
        let id = PieceId::under(dir, FINEST);
        let (_, u, v) = face_coordinates(dir);
        let n = (1u64 << FINEST) as f64;
        let local = |t: f64, at: u32| ((((t + 1.0) * 0.5) * n - at as f64) * CELLS as f64).clamp(0.0, CELLS as f64 - 1e-9);
        let (fi, fj) = (local(u, id.x), local(v, id.y));
        let (i, j) = (fi.floor() as usize, fj.floor() as usize);
        let corners = square(i, j);
        let tri = if fi - i as f64 >= fj - j as f64 { &corners[..3] } else { &corners[3..] };
        let spacing = id.edge(b.radius) / CELLS as f64;
        let p = [0, 1, 2].map(|k| {
            let d = id.point(tri[k].0 as f64, tri[k].1 as f64);
            d * (b.radius + self.land(b, d, spacing).unwrap_or_default().0)
        });
        let normal = (p[1] - p[0]).cross(p[2] - p[0]).normalize();
        Some((p[0].dot(normal) / dir.dot(normal) - b.radius, normal))
    }
}

/// Random numbers from 0 to 1, always the same for one piece.
pub(crate) fn dice(id: PieceId, salt: u64) -> impl FnMut() -> f32 {
    let mut seed = ((id.x as u64) << 32 | (id.y as u64) << 4 | id.face as u64) ^ salt << 48;
    move || {
        // splitmix64
        seed = seed.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = seed;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        ((z ^ (z >> 31)) >> 40) as f32 / (1u64 << 24) as f32
    }
}

/// Stones and scrub, the same on every client because they follow from the piece's own number.
fn scatter(piece: &mut Piece) {
    let mut random = dice(piece.id, 0);
    let up = piece.origin.normalize().as_vec3();
    for _ in 0..1_600 {
        let (x, y, pick, size, turn) = (random() * CELLS as f32, random() * CELLS as f32, random(), random(), random());
        let (i, j) = ((x as usize).min(CELLS - 1), (y as usize).min(CELLS - 1));
        let k = j * ROW + i;
        let [shown, salt, scrub, ..] = piece.cover[k];
        let rock = Cover::rock_of(shown);
        // Stones sink in dunes.
        let salt = salt.max(1.0 - shown * 10.0);
        let steep = 1.0 - piece.normals[k].dot(up);
        let is_scrub = pick < 0.45;
        let wanted = if is_scrub { scrub * 0.9 } else { (0.4 + rock * 0.5) * (1.0 - salt) };
        if steep > 0.2 || random() > wanted {
            continue;
        }
        let Some(at) = piece.height_at(DVec2::new(x as f64, y as f64)) else { continue };
        let size = if is_scrub { 0.25 + 0.5 * size } else { 0.07 + 0.5 * size.powi(4) };
        piece.props.push(Prop { at, up: piece.normals[k], turn: turn * std::f32::consts::TAU, size, scrub: is_scrub });
    }
}

/// Which pieces to draw for a camera, coarse far away and fine close by, in no special order.
/// `ready` says whether a piece can be drawn now. A piece stands in for its children until all
/// four are ready, so there is never a hole. Pieces still needed are pushed to `wanted`.
pub fn choose(world: &World, body: u16, camera: DVec3, detail: f64, ready: &mut dyn FnMut(PieceId) -> bool, wanted: &mut Vec<PieceId>) -> Vec<PieceId> {
    Settling::default().choose(world, body, camera, detail, None, ready, wanted).into_iter().map(|(id, _)| id).collect()
}

/// Which pieces have given way to finer ones, and how far those still have to slide into their own shape. Without it the
/// edge of a canyon jumps by up to 48 pixels ahead of a ship that flies in.
#[derive(Default)]
pub struct Settling {
    /// 1 when the finer ones have just come and lie as the coarse one did, 0 when they have settled.
    pub(crate) split: HashMap<PieceId, f32>,
    /// How many are on the move, or wait for the coarser ground round them to settle.
    pub moving: usize,
}

/// Slides start and end gently.
pub(crate) fn eased(still: f32) -> f32 {
    still * still * (3.0 - 2.0 * still)
}

/// When things slide and when they are in their place at once: after a jump, and until the first of them are there.
#[cfg(feature = "godot")]
pub(crate) struct Pace {
    camera: DVec3,
    fresh: bool,
}

#[cfg(feature = "godot")]
impl Default for Pace {
    fn default() -> Self {
        Self { camera: DVec3::ZERO, fresh: true }
    }
}

#[cfg(feature = "godot")]
impl Pace {
    /// `step` for [`Settling::choose`].
    pub(crate) fn step(&mut self, camera: DVec3, seconds: f64) -> Option<(f64, f64)> {
        let (seconds, moved) = (seconds.clamp(0.001, 0.1), (camera - self.camera).length());
        self.camera = camera;
        self.fresh |= moved > 1_000.0;
        (!self.fresh).then_some((seconds, moved / seconds))
    }

    pub(crate) fn all_here(&mut self, yes: bool) {
        self.fresh &= !yes;
    }
}

impl Settling {
    /// Whether a piece is drawn as its finer ones now, and how much they still have of its shape. `near` is whether it
    /// should be, `still` how much it has itself of the one before it, and `step` also has how far off it gives way.
    pub(crate) fn give_way(&mut self, old: &HashMap<PieceId, f32>, id: PieceId, near: bool, still: f32, step: Option<((f64, f64), f64)>) -> Option<f32> {
        let Some(((seconds, speed), from)) = step else { return near.then_some(0.0) };
        // Faster than usual where the camera would otherwise be there first.
        let by = (seconds / SETTLE.min(0.25 * from / speed.max(1.0))) as f32;
        match old.get(&id) {
            None if !near => None,
            // One step at a time: the finer ones start from the settled shape of this one.
            None if still > 0.0 => {
                self.moving += 1;
                None
            }
            None => Some(1.0),
            // Back again, once the finer ones have gone back themselves.
            Some(was) if !near && !id.children().iter().any(|c| old.contains_key(c)) => Some(was + by).filter(|w| *w < 1.0),
            Some(was) => Some((was - by).max(0.0)),
        }
    }

    /// As [`choose`], with how much each piece still has of the shape of the one before it. `step` is the seconds since the
    /// last time and the speed of the camera; with `None` everything is in its place at once.
    #[allow(clippy::too_many_arguments)]
    pub fn choose(&mut self, world: &World, body: u16, camera: DVec3, detail: f64, step: Option<(f64, f64)>, ready: &mut dyn FnMut(PieceId) -> bool, wanted: &mut Vec<PieceId>) -> Vec<(PieceId, f32)> {
        self.moving = 0;
        let old = std::mem::take(&mut self.split);
        let Some(b) = world.body(body).filter(|b| b.ground.is_some()) else { return Vec::new() };
        let distance = camera.length();
        let mut draw = Vec::new();
        let mut stack = Vec::new();
        for root in PieceId::ROOTS {
            if ready(root) { stack.push((root, 0.0)) } else { wanted.push(root) }
        }
        while let Some((id, still)) = stack.pop() {
            let edge = id.edge(b.radius);
            let middle = id.middle();
            // Over the horizon, allowing for hills on both sides.
            let half = 0.75 * edge / b.radius;
            let hill = 2_500.0;
            let sight = ((b.radius - hill) / distance.max(b.radius)).clamp(-1.0, 1.0).acos() + ((b.radius - hill) / (b.radius + hill)).acos();
            if middle.dot(camera / distance.max(1.0)).clamp(-1.0, 1.0).acos() - half > sight {
                continue;
            }
            let height = (distance - b.radius).min(2_500.0);
            let gap = ((middle * (b.radius + height) - camera).length() - edge * 0.71).max(0.0);
            // Ground with a cave mouth in it stays fine for longer, so the hole does not come and go.
            // The same for ground under a site, which would poke through its floors if it were coarse.
            let mouth = || gap < 1_200.0 && (world.caves().is_some_and(|c| c.opens(body, id)) || world.works_near(b, middle, edge * 0.71));
            let from = (edge * detail).max(ALWAYS_FINE);
            let near = id.depth < FINEST && (gap < from || mouth());
            if near || old.contains_key(&id) {
                let children = id.children();
                let missing: Vec<_> = children.into_iter().filter(|c| !ready(*c)).collect();
                if let Some(now) = self.give_way(&old, id, near, still, step.map(|s| (s, from))).filter(|_| missing.is_empty()) {
                    self.moving += usize::from(now > 0.0);
                    self.split.insert(id, now);
                    stack.extend(children.map(|c| (c, now)));
                    continue;
                }
                if near {
                    wanted.extend(missing);
                }
            }
            draw.push((id, eased(still)));
        }
        // Biggest gaps in the picture first.
        wanted.sort_by_key(|id| id.depth);
        draw
    }
}
