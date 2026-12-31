//! Ground as triangles. The server collides with the same finest-level pieces the client draws.
//!
//! Each moon is a cube blown up into a ball. Every face splits into four again and again, and a
//! piece at any depth has the same number of triangles.

use crate::ground::{self, Cover};
use crate::World;
use glam::{DVec2, DVec3, Vec3};
use std::f64::consts::FRAC_PI_4;

/// Squares along one edge of a piece.
pub const CELLS: usize = 64;
/// At Oru the finest pieces are about 154 m across, with a point every 2.4 m.
pub const FINEST: u8 = 11;
/// Ground this close to the camera is always at its finest, whatever the graphics settings.
pub const ALWAYS_FINE: f64 = 200.0;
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
    fn point(self, i: f64, j: f64) -> DVec3 {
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
    /// Counter-clockwise from above. The first `solid` entries are ground; the rest are skirts that
    /// hide gaps between pieces of different size, and must not be collided with.
    pub triangles: Vec<u32>,
    pub solid: usize,
    pub props: Vec<Prop>,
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

/// Which corner points make up the two triangles of a square.
pub(crate) fn square(i: usize, j: usize) -> [(usize, usize); 6] {
    [(i, j), (i + 1, j), (i + 1, j + 1), (i, j), (i + 1, j + 1), (i, j + 1)]
}

impl World {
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
            triangles: Vec::with_capacity((CELLS * CELLS + 4 * CELLS) * 6),
            solid: CELLS * CELLS * 6,
            props: Vec::new(),
        };
        for j in 0..ROW {
            for i in 0..ROW {
                let (p, h, c) = g(i, j);
                let at = |di: usize, dj: usize| grid[(j + dj) * wide + i + di].0;
                let normal = (at(2, 1) - at(0, 1)).cross(at(1, 2) - at(1, 0)).normalize();
                piece.points.push((*p - origin).as_vec3());
                piece.normals.push(normal.as_vec3());
                piece.cover.push([c.rock as f32, c.salt as f32, c.scrub as f32, c.tone as f32, *h as f32]);
                piece.texture.push((base + (*p - origin)).as_vec3());
            }
        }
        for j in 0..CELLS {
            for i in 0..CELLS {
                piece.triangles.extend(square(i, j).map(|(a, b)| (b * ROW + a) as u32));
            }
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
            }
            for k in 0..CELLS {
                let (a, b) = (edge(k) as u32, edge(k + 1) as u32);
                let (c, d) = (first + k as u32, first + k as u32 + 1);
                piece.triangles.extend([a, c, d, a, d, b]);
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

/// Stones and scrub, the same on every client because they follow from the piece's own number.
fn scatter(piece: &mut Piece) {
    let id = piece.id;
    let mut seed = (id.x as u64) << 32 | (id.y as u64) << 4 | id.face as u64;
    let mut random = || {
        // splitmix64
        seed = seed.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = seed;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        ((z ^ (z >> 31)) >> 40) as f32 / (1u64 << 24) as f32
    };
    let up = piece.origin.normalize().as_vec3();
    for _ in 0..1_600 {
        let (x, y, pick, size, turn) = (random() * CELLS as f32, random() * CELLS as f32, random(), random(), random());
        let (i, j) = ((x as usize).min(CELLS - 1), (y as usize).min(CELLS - 1));
        let k = j * ROW + i;
        let [rock, salt, scrub, ..] = piece.cover[k];
        let steep = 1.0 - piece.normals[k].dot(up);
        let is_scrub = pick < 0.45;
        let wanted = if is_scrub { scrub * 0.9 } else { (0.4 + rock * 0.5) * (1.0 - salt) };
        if steep > 0.2 || random() > wanted {
            continue;
        }
        let (a, b, c, d) = (piece.points[k], piece.points[k + 1], piece.points[k + ROW], piece.points[k + ROW + 1]);
        let (s, t) = (x - i as f32, y - j as f32);
        // On the same triangle as the ground.
        let at = if s >= t { a + (b - a) * s + (d - b) * t } else { a + (c - a) * t + (d - c) * s };
        let size = if is_scrub { 0.25 + 0.5 * size } else { 0.07 + 0.5 * size.powi(4) };
        piece.props.push(Prop { at, up: piece.normals[k], turn: turn * std::f32::consts::TAU, size, scrub: is_scrub });
    }
}

/// Which pieces to draw for a camera, coarse far away and fine close by, in no special order.
/// `ready` says whether a piece can be drawn now. A piece stands in for its children until all
/// four are ready, so there is never a hole. Pieces still needed are pushed to `wanted`.
pub fn choose(world: &World, body: u16, camera: DVec3, detail: f64, ready: &mut dyn FnMut(PieceId) -> bool, wanted: &mut Vec<PieceId>) -> Vec<PieceId> {
    let Some(b) = world.body(body).filter(|b| b.ground.is_some()) else { return Vec::new() };
    let distance = camera.length();
    let mut draw = Vec::new();
    let mut stack = Vec::new();
    for root in PieceId::ROOTS {
        if ready(root) { stack.push(root) } else { wanted.push(root) }
    }
    while let Some(id) = stack.pop() {
        let edge = id.edge(b.radius);
        let middle = id.middle();
        // Over the horizon, allowing for hills on both sides.
        let half = 0.75 * edge / b.radius;
        let hill = 2_500.0;
        let sight = ((b.radius - hill) / distance.max(b.radius)).clamp(-1.0, 1.0).acos() + ((b.radius - hill) / (b.radius + hill)).acos();
        if middle.dot(camera / distance.max(1.0)).clamp(-1.0, 1.0).acos() - half > sight {
            continue;
        }
        let height = (distance - b.radius).clamp(-1_000.0, 2_500.0);
        let gap = ((middle * (b.radius + height) - camera).length() - edge * 0.71).max(0.0);
        // Ground with a cave mouth in it stays fine for longer, so the hole does not come and go.
        // The same for ground under a site, which would poke through its floors if it were coarse.
        let mouth = || gap < 1_200.0 && (world.caves().is_some_and(|c| c.opens(body, id)) || world.works_near(b, middle, edge * 0.71));
        let split = id.depth < FINEST && (gap < (edge * detail).max(ALWAYS_FINE) || mouth());
        if split {
            let children = id.children();
            let missing: Vec<_> = children.into_iter().filter(|c| !ready(*c)).collect();
            if missing.is_empty() {
                stack.extend(children);
                continue;
            }
            wanted.extend(missing);
        }
        draw.push(id);
    }
    // Biggest gaps in the picture first.
    wanted.sort_by_key(|id| id.depth);
    draw
}
