//! Cave walls as triangles, and the seam where they meet the ground.
//!
//! Each chunk is meshed on its own by surface nets. Points on a border come from the same sums in both
//! chunks, so chunks of one level fit exactly. At a mouth the wall is cut off along the ground's own
//! triangles, and the ground gets a new patch that shares every point of that cut.

use crate::cave::{Cave, Mouth, Part, ChunkId, CHUNK};
use crate::terrain::{Piece, PieceId, CELLS, FINEST};
use crate::noise::smoothstep;
use crate::World;
use glam::{DVec2, DVec3, Vec3};
use std::collections::{HashMap, HashSet};

/// A block of cave wall in the cave's frame.
#[derive(Clone, Debug)]
pub struct Chunk {
    pub points: Vec<Vec3>,
    /// Into the open.
    pub normals: Vec<Vec3>,
    /// Daylight, strength of lampstone, metres across its seam halved plus a half, and wall (0) to floor (1).
    pub paint: Vec<[f32; 4]>,
    /// Counter-clockwise from inside. The first `solid` entries are wall; the rest are skirts that hide
    /// gaps between levels, and must not be collided with.
    pub triangles: Vec<u32>,
    pub solid: usize,
}

/// New ground round a mouth, replacing a block of squares in one finest piece.
#[derive(Clone, Debug)]
pub(crate) struct Patch {
    pub piece: PieceId,
    /// First and last square replaced, both ways.
    low: (usize, usize),
    high: (usize, usize),
    /// Place in the piece's grid, place in the body's frame, and grid point if it is one.
    points: Vec<(DVec2, DVec3, Option<usize>)>,
    /// For each point, how much of what lies on the cave's floor has been carried out over it.
    spilled: Vec<f32>,
    triangles: Vec<[usize; 3]>,
}

pub(crate) struct Net {
    points: Vec<DVec3>,
    triangles: Vec<[u32; 3]>,
    voxel: f64,
    part: Part,
    /// Points on the ground, once cut.
    rim: Vec<bool>,
}

/// Surface nets over one chunk.
pub(crate) fn extract(cave: &Cave, at: [i16; 3], level: u8) -> Option<Net> {
    let voxel = cave.voxel * (1 << level) as f64;
    let n = CHUNK >> level;
    // Grid points run from -1 to n, cells from -1 to n - 1.
    let row = (n + 2) as usize;
    let index = |x: i32, y: i32, z: i32| ((z + 1) as usize * row + (y + 1) as usize) * row + (x + 1) as usize;
    let base = [at[0] as i32 * n, at[1] as i32 * n, at[2] as i32 * n];
    let point = |x: i32, y: i32, z: i32| DVec3::new((base[0] + x) as f64, (base[1] + y) as f64, (base[2] + z) as f64) * voxel;
    let part = cave.part(point(n / 2, n / 2, n / 2), cave.chunk_size() * 0.71 + voxel * 3.0);
    let field = |p: DVec3| cave.field_of(&part, p);
    let mut grid = vec![0.0; row * row * row];
    const BLOCK: i32 = 4;
    let half = BLOCK as f64 * 0.5;
    let mut crossed = false;
    for z in (-1..=n).step_by(BLOCK as usize) {
        for y in (-1..=n).step_by(BLOCK as usize) {
            for x in (-1..=n).step_by(BLOCK as usize) {
                // Skip blocks well inside rock or open space.
                let middle = field(point(x, y, z) + (half - 0.5) * voxel);
                let skip = middle.abs() > half * voxel * 3.2 + 0.8;
                for (a, b, c) in (0..BLOCK * BLOCK * BLOCK).map(|k| (x + k % BLOCK, y + k / BLOCK % BLOCK, z + k / (BLOCK * BLOCK))) {
                    if a <= n && b <= n && c <= n {
                        grid[index(a, b, c)] = if skip { middle } else { field(point(a, b, c)) };
                    }
                }
                crossed |= !skip;
            }
        }
    }
    if !crossed {
        return None;
    }
    let mut net = Net { points: Vec::new(), triangles: Vec::new(), voxel, part: part.clone(), rim: Vec::new() };
    let mut cell = vec![u32::MAX; row * row * row];
    for (z, y, x) in (-1..n).flat_map(|z| (-1..n).flat_map(move |y| (-1..n).map(move |x| (z, y, x)))) {
        let v: [f64; 8] = std::array::from_fn(|k| grid[index(x + (k as i32 & 1), y + (k as i32 >> 1 & 1), z + (k as i32 >> 2))]);
        let open = v.iter().filter(|v| **v < 0.0).count();
        if open == 0 || open == 8 {
            continue;
        }
        let (mut sum, mut count) = (DVec3::ZERO, 0.0);
        for (a, b) in [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)] {
            if (v[a] < 0.0) != (v[b] < 0.0) {
                let corner = |k: usize| DVec3::new((k & 1) as f64, (k >> 1 & 1) as f64, (k >> 2) as f64);
                sum += corner(a).lerp(corner(b), v[a] / (v[a] - v[b]));
                count += 1.0;
            }
        }
        // Pull the point onto the wall, without leaving its cell.
        let low = point(x, y, z);
        let mut p = low + sum / count * voxel;
        for _ in 0..2 {
            let g = cave.slope(&part, p, voxel * 0.1);
            p -= g * (field(p) / g.length_squared().max(0.05)).clamp(-0.4 * voxel, 0.4 * voxel);
            p = p.clamp(low + 0.02 * voxel, low + 0.98 * voxel);
        }
        cell[index(x, y, z)] = net.points.len() as u32;
        net.points.push(p);
    }
    for (z, y, x) in (0..n).flat_map(|z| (0..n).flat_map(move |y| (0..n).map(move |x| (z, y, x)))) {
        let here = grid[index(x, y, z)] < 0.0;
        for axis in 0..3 {
            let step = |a: i32| std::array::from_fn::<i32, 3, _>(|k| (k as i32 == a) as i32);
            let (d, u, v) = (step(axis), step((axis + 1) % 3), step((axis + 2) % 3));
            if here == (grid[index(x + d[0], y + d[1], z + d[2])] < 0.0) {
                continue;
            }
            let c = |i: i32, j: i32| cell[index(x - i * u[0] - j * v[0], y - i * u[1] - j * v[1], z - i * u[2] - j * v[2])];
            let mut q = [c(0, 0), c(1, 0), c(1, 1), c(0, 1)];
            if here {
                q.reverse();
            }
            // Split along the shorter diagonal.
            let far = |a: u32, b: u32| net.points[a as usize].distance_squared(net.points[b as usize]);
            if far(q[0], q[2]) <= far(q[1], q[3]) {
                net.triangles.extend([[q[0], q[1], q[2]], [q[0], q[2], q[3]]]);
            } else {
                net.triangles.extend([[q[1], q[2], q[3]], [q[1], q[3], q[0]]]);
            }
        }
    }
    net.drop_crumbs();
    (!net.triangles.is_empty()).then_some(net)
}

/// A closed bit of wall with fewer points than this is a crumb hanging in the air.
const CRUMB: usize = 60;

impl Net {
    /// Takes out small lumps that touch nothing, left where bumps from two sides nearly meet.
    fn drop_crumbs(&mut self) {
        let mut up: Vec<u32> = (0..self.points.len() as u32).collect();
        fn top(up: &mut [u32], mut k: u32) -> usize {
            while up[k as usize] != k {
                up[k as usize] = up[up[k as usize] as usize];
                k = up[k as usize];
            }
            k as usize
        }
        for t in &self.triangles {
            for k in [t[1], t[2]] {
                let (a, b) = (top(&mut up, t[0]), top(&mut up, k));
                up[a] = b as u32;
            }
        }
        let mut count = vec![0; up.len()];
        for k in 0..up.len() as u32 {
            count[top(&mut up, k)] += 1;
        }
        let small = |up: &mut [u32], k: u32| count[top(up, k)] < CRUMB;
        if !(0..up.len() as u32).any(|k| small(&mut up, k)) {
            return;
        }
        // Small and open at the side is the corner of something in the next chunk.
        let edges: HashSet<(u32, u32)> = self.triangles.iter().flat_map(|t| [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])]).collect();
        let open: HashSet<usize> = edges.iter().filter(|(a, b)| !edges.contains(&(*b, *a))).map(|e| top(&mut up, e.0)).collect();
        self.triangles.retain(|t| !small(&mut up, t[0]) || open.contains(&top(&mut up, t[0])));
    }

    /// `shows` says whether a point would stand out of the ground.
    pub(crate) fn finish(self, cave: &Cave, shows: impl Fn(DVec3) -> bool) -> Chunk {
        // Only points that are used.
        let mut place = vec![u32::MAX; self.points.len()];
        let mut used = Vec::new();
        let mut triangles: Vec<u32> = self.triangles.iter().flatten().map(|k| {
            if place[*k as usize] == u32::MAX {
                place[*k as usize] = used.len() as u32;
                used.push(self.points[*k as usize]);
            }
            place[*k as usize]
        }).collect();
        let solid = triangles.len();
        let mut points: Vec<Vec3> = used.iter().map(|p| p.as_vec3()).collect();
        let mut normals: Vec<Vec3> = used.iter().map(|p| -cave.slope(&self.part, *p, self.voxel * 0.25).normalize_or(DVec3::NEG_Y).as_vec3()).collect();
        let mut paint: Vec<[f32; 4]> = used.iter().zip(&normals).map(|(p, n)| {
            let (seam, across) = cave.seam(*p);
            [(1.0 - cave.air(*p).darkness) as f32, seam as f32, (across * 0.5 + 0.5).clamp(0.0, 1.0) as f32, n.y.max(0.0)]
        }).collect();
        // Skirts: every open edge again, pushed into the rock. Not at the ground, where they would show.
        let mut rim = vec![false; points.len()];
        for (k, on) in self.rim.iter().enumerate().filter(|(k, _)| place[*k] != u32::MAX) {
            rim[place[k] as usize] = *on;
        }
        let edges: HashSet<(u32, u32)> = triangles.chunks(3).flat_map(|t| [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])]).collect();
        let mut open: Vec<_> = edges.iter().filter(|(a, b)| !edges.contains(&(*b, *a)) && !(rim[*a as usize] && rim[*b as usize])).copied().collect();
        open.sort_unstable();
        // And not close to a mouth, where they would stick out of the hillside.
        let far = (self.voxel * 1.2 + 0.2) as f32;
        // Only as deep as there is rock: behind the face of a stalactite is its other face.
        let depth = |k: u32| {
            let (p, n) = (points[k as usize].as_dvec3(), normals[k as usize].as_dvec3());
            let in_rock = (1..=8).take_while(|s| {
                let d = far as f64 * *s as f64 / 8.0;
                cave.field_of(&self.part, p - n * d) > 0.3 * d
            }).count();
            far * in_rock.max(1) as f32 / 8.0
        };
        let behind = |k: u32| points[k as usize] - normals[k as usize] * depth(k);
        open.retain(|(a, b)| ![*a, *b].into_iter().any(|k| shows(behind(k).as_dvec3())));
        let back: HashMap<u32, Vec3> = open.iter().flat_map(|e| [e.0, e.1]).map(|k| (k, behind(k))).collect();
        let mut pushed = HashMap::new();
        for (a, b) in open {
            let [c, d] = [a, b].map(|k| *pushed.entry(k).or_insert_with(|| {
                points.push(back[&k]);
                let k = k as usize;
                normals.push(normals[k]);
                paint.push(paint[k]);
                points.len() as u32 - 1
            }));
            triangles.extend([b, a, c, b, c, d]);
        }
        Chunk { points, normals, paint, triangles, solid }
    }
}

/// The same point in any chunk.
fn key(p: DVec3) -> [u32; 3] {
    p.as_vec3().to_array().map(f32::to_bits)
}

/// Cuts the cave off at the ground and works out the ground patch round each mouth.
pub(crate) fn join(world: &World, cave: &mut Cave) -> Result<(), String> {
    let mut trimmed = HashMap::new();
    let mut patches = Vec::new();
    for m in &cave.mouths {
        let mut near: Vec<ChunkId> = cave.chunks_near(m.at, m.width * 0.5 + m.height + 5.0, 0).collect();
        near.sort_unstable();
        // Ground heights are slow, and chunks share points.
        let mut heights: HashMap<[u32; 3], (DVec3, f64)> = HashMap::new();
        let mut next: HashMap<[u32; 3], [u32; 3]> = HashMap::new();
        let mut edges: HashMap<([u32; 3], [u32; 3]), DVec3> = HashMap::new();
        for id in near {
            let at = [id.x, id.y, id.z];
            let Some(net) = extract(cave, at, 0) else { continue };
            let mut points = Vec::with_capacity(net.points.len());
            let mut height = Vec::with_capacity(net.points.len());
            for p in &net.points {
                let (q, h) = *heights.entry(key(*p)).or_insert_with(|| {
                    let h = cave.above(world, *p);
                    // Too close to call: put it exactly on the ground, so the cut leaves no slivers.
                    if h.abs() < 0.12 * net.voxel { (*p - DVec3::Y * h, 0.0) } else { (*p, h) }
                });
                points.push(q);
                height.push(h);
            }
            // Ones only just under the ground count too, for their skirts.
            if height.iter().all(|h| *h < -0.7) {
                continue;
            }
            let mut cut = Net { points, triangles: Vec::new(), voxel: net.voxel, part: net.part, rim: Vec::new() };
            let mut crossing: HashMap<(u32, u32), u32> = HashMap::new();
            for t in &net.triangles {
                if t.iter().all(|k| height[*k as usize] >= 0.0) {
                    continue;
                }
                let mut shape: Vec<u32> = Vec::new();
                for k in 0..3 {
                    let (a, b) = (t[k], t[(k + 1) % 3]);
                    let (ha, hb) = (height[a as usize], height[b as usize]);
                    if ha <= 0.0 {
                        shape.push(a);
                    }
                    if ha * hb < 0.0 {
                        shape.push(*crossing.entry((a.min(b), a.max(b))).or_insert_with(|| {
                            // Always worked out from the buried end, so every chunk agrees.
                            let (mut lo, mut hi) = if ha < 0.0 { (cut.points[a as usize], cut.points[b as usize]) } else { (cut.points[b as usize], cut.points[a as usize]) };
                            for _ in 0..26 {
                                let mid = (lo + hi) * 0.5;
                                if cave.above(world, mid) < 0.0 { lo = mid } else { hi = mid }
                            }
                            cut.points.push(lo);
                            height.push(0.0);
                            cut.points.len() as u32 - 1
                        }));
                    }
                }
                for k in 1..shape.len().saturating_sub(1) {
                    cut.triangles.push([shape[0], shape[k], shape[k + 1]]);
                }
            }
            for t in &cut.triangles {
                for k in 0..3 {
                    let (a, b) = (t[k] as usize, t[(k + 1) % 3] as usize);
                    if height[a] == 0.0 && height[b] == 0.0 {
                        let (ka, kb) = (key(cut.points[a]), key(cut.points[b]));
                        if edges.remove(&(kb, ka)).is_none() {
                            edges.insert((ka, kb), cut.points[a]);
                        }
                    }
                }
            }
            cut.rim = height.iter().map(|h| *h == 0.0).collect();
            trimmed.insert(at, (!cut.triangles.is_empty()).then(|| cut.finish(cave, |p| cave.above(world, p) > -0.05)));
        }
        let mut place = HashMap::new();
        for ((a, b), p) in edges {
            if a != b && next.insert(a, b).is_some() {
                return Err(format!("the cave pinches at the ground at {} near {p:.1}", m.name));
            }
            place.insert(a, p);
        }
        let first = *next.keys().min().ok_or(format!("{} does not reach the ground", m.name))?;
        let (mut ring, mut at) = (Vec::new(), first);
        loop {
            ring.push(place[&at]);
            at = *next.get(&at).ok_or(format!("the edge of {} is broken near {:.1}", m.name, place[&at]))?;
            if at == first {
                break;
            }
        }
        if ring.len() != next.len() {
            let other = next.keys().find(|k| !ring.iter().any(|r| key(*r) == **k)).map(|k| place[k]);
            return Err(format!("{} has more than one hole, {} of {} edges, another near {other:.1?}", m.name, ring.len(), next.len()));
        }
        patches.push(patch(world, cave, m, &ring).map_err(|e| format!("{}: {e}", m.name))?);
    }
    cave.set_join(trimmed, patches);
    Ok(())
}

fn patch(world: &World, cave: &Cave, mouth: &Mouth, ring: &[DVec3]) -> Result<Patch, String> {
    let bodies: Vec<DVec3> = ring.iter().map(|p| cave.body(*p)).collect();
    let piece = PieceId::under(bodies[0].normalize(), FINEST);
    let flat: Vec<DVec2> = bodies.iter().map(|p| piece.locate(p.normalize())).collect();
    let (low, high) = flat.iter().fold((flat[0], flat[0]), |(a, b), p| (a.min(*p), b.max(*p)));
    let (i0, j0, i1, j1) = (low.x.floor() - 1.0, low.y.floor() - 1.0, high.x.ceil() + 1.0, high.y.ceil() + 1.0);
    if i0 < 1.0 || j0 < 1.0 || i1 > CELLS as f64 - 1.0 || j1 > CELLS as f64 - 1.0 {
        return Err(format!("the hole crosses two pieces of ground, {low:.0} to {high:.0} of {CELLS}; move the mouth"));
    }
    let (i0, j0, i1, j1) = (i0 as usize, j0 as usize, i1 as usize, j1 as usize);
    let area: f64 = (0..flat.len()).map(|k| flat[k].perp_dot(flat[(k + 1) % flat.len()])).sum();
    // Holes run clockwise.
    let order: Vec<usize> = if area > 0.0 { (0..flat.len()).rev().collect() } else { (0..flat.len()).collect() };
    let mut points: Vec<(DVec2, DVec3, Option<usize>)> = order.iter().map(|k| (flat[*k], bodies[*k], None)).collect();
    let hole: Vec<usize> = (0..points.len()).collect();
    let land = |i: usize, j: usize| (DVec2::new(i as f64, j as f64), world.grid_point(cave.on, piece, i, j), Some(j * (CELLS + 1) + i));
    let border = (i0..i1).map(|i| (i, j0)).chain((j0..j1).map(|j| (i1, j))).chain((i0 + 1..=i1).rev().map(|i| (i, j1))).chain((j0 + 1..=j1).rev().map(|j| (i0, j)));
    let outer: Vec<usize> = border.map(|(i, j)| { points.push(land(i, j)); points.len() - 1 }).collect();
    let mut inner = Vec::new();
    for (i, j) in (i0 + 1..i1).flat_map(|i| (j0 + 1..j1).map(move |j| (i, j))) {
        let p = DVec2::new(i as f64, j as f64);
        let edges = || hole.iter().map(|k| (points[*k].0, points[(*k + 1) % hole.len()].0));
        let within = edges().filter(|(a, b)| (a.y > p.y) != (b.y > p.y) && p.x < a.x + (p.y - a.y) / (b.y - a.y) * (b.x - a.x)).count() % 2 == 1;
        if !within && edges().all(|(a, b)| p.distance((a + b) * 0.5) > 0.3 + a.distance(b) * 0.5) {
            inner.push(land(i, j));
        }
    }
    let first = points.len();
    points.extend(inner);
    let mut spread: Vec<DVec2> = points.iter().map(|p| p.0).collect();
    // Grid points in a dead straight line upset the triangle sums.
    for (k, p) in spread.iter_mut().enumerate().skip(first) {
        *p += DVec2::new((k as f64 * 2.4).sin(), (k as f64 * 1.7).cos()) * 0.01;
    }
    let triangles = triangulate(&spread, &outer, &hole, first).ok_or("the ground round the hole could not be filled")?;
    // Or the floor would stop at a line as if cut with a knife.
    let spilled = points.iter().map(|(f, pos, _)| {
        let p = cave.local(*pos) - mouth.at;
        // Gone by the edge of the patch: the ground beyond it may be another piece, which knows nothing of this.
        let edge = (f.x - i0 as f64).min(i1 as f64 - f.x).min(f.y - j0 as f64).min(j1 as f64 - f.y);
        (smoothstep(2.0, 0.8, p.y) * smoothstep(5.0, 1.0, p.x.hypot(p.z) - 0.5 * mouth.width) * smoothstep(0.0, 1.0, edge)) as f32
    }).collect();
    Ok(Patch { piece, low: (i0, j0), high: (i1, j1), points, spilled, triangles })
}

/// Twice the area of a triangle, above zero when it runs counter-clockwise.
fn twice(a: DVec2, b: DVec2, c: DVec2) -> f64 {
    (b - a).perp_dot(c - a)
}

/// Fills between a rectangle and a hole in it, using every point from `first` on as well.
fn triangulate(p: &[DVec2], outer: &[usize], hole: &[usize], first: usize) -> Option<Vec<[usize; 3]>> {
    // Join the hole to the right-hand side, then clip ears.
    let h = (0..hole.len()).max_by(|a, b| p[hole[*a]].x.total_cmp(&p[hole[*b]].x))?;
    let right = outer.iter().map(|k| p[*k].x).fold(f64::MIN, f64::max);
    let o = (0..outer.len()).filter(|k| p[outer[*k]].x == right).min_by(|a, b| (p[outer[*a]].y - p[hole[h]].y).abs().total_cmp(&(p[outer[*b]].y - p[hole[h]].y).abs()))?;
    let mut ring: Vec<usize> = (0..=outer.len()).map(|k| outer[(o + k) % outer.len()]).chain((0..=hole.len()).map(|k| hole[(h + k) % hole.len()])).collect();
    let mut out: Vec<[usize; 3]> = Vec::new();
    while ring.len() > 3 {
        let n = ring.len();
        let ear = (0..n).find(|k| {
            let (a, b, c) = (ring[(k + n - 1) % n], ring[*k], ring[(k + 1) % n]);
            twice(p[a], p[b], p[c]) > 1e-9
                && ring.iter().filter(|q| p[**q] != p[a] && p[**q] != p[b] && p[**q] != p[c]).all(|q| {
                    twice(p[a], p[b], p[*q]) < 0.0 || twice(p[b], p[c], p[*q]) < 0.0 || twice(p[c], p[a], p[*q]) < 0.0
                })
        })?;
        out.push([ring[(ear + n - 1) % n], ring[ear], ring[(ear + 1) % n]]);
        ring.remove(ear);
    }
    out.push([ring[0], ring[1], ring[2]]);
    for q in first..p.len() {
        let k = out.iter().position(|t| (0..3).all(|e| twice(p[t[e]], p[t[(e + 1) % 3]], p[q]) > 0.0))?;
        let [a, b, c] = out.swap_remove(k);
        out.extend([[a, b, q], [b, c, q], [c, a, q]]);
    }
    // Swap diagonals until no triangle has another's point inside its circle.
    for _ in 0..200 {
        let mut edges: HashMap<(usize, usize), usize> = HashMap::new();
        for (k, t) in out.iter().enumerate() {
            for e in 0..3 {
                edges.insert((t[e], t[(e + 1) % 3]), k);
            }
        }
        let mut order: Vec<_> = edges.iter().filter(|((a, b), _)| a < b).map(|(e, k)| (*e, *k)).collect();
        order.sort_unstable();
        let mut touched = HashSet::new();
        for ((a, b), k) in order {
            let Some(j) = edges.get(&(b, a)).copied() else { continue };
            if touched.contains(&k) || touched.contains(&j) {
                continue;
            }
            let other = |t: [usize; 3]| t.into_iter().find(|v| *v != a && *v != b);
            let (c, d) = (other(out[k])?, other(out[j])?);
            let (u, v, w) = (p[a] - p[d], p[b] - p[d], p[c] - p[d]);
            let inside = u.length_squared() * v.perp_dot(w) - v.length_squared() * u.perp_dot(w) + w.length_squared() * u.perp_dot(v);
            if inside > 1e-9 && twice(p[a], p[d], p[c]) > 1e-9 && twice(p[d], p[b], p[c]) > 1e-9 {
                out[k] = [a, d, c];
                out[j] = [d, b, c];
                touched.extend([k, j]);
            }
        }
        if touched.is_empty() {
            break;
        }
    }
    Some(out)
}

impl Patch {
    fn covers(&self, i: usize, j: usize) -> bool {
        (self.low.0..self.high.0).contains(&i) && (self.low.1..self.high.1).contains(&j)
    }

    /// Height and normal at a place in the piece's grid. The outer `None` means this patch does not
    /// reach there, the inner one that it is the hole.
    #[allow(clippy::option_option)]
    pub(crate) fn surface(&self, at: DVec2, dir: DVec3) -> Option<Option<(f64, DVec3)>> {
        if !self.covers(at.x as usize, at.y as usize) {
            return None;
        }
        Some(self.triangles.iter().find_map(|t| {
            let f = t.map(|k| self.points[k].0);
            (0..3).all(|e| twice(f[e], f[(e + 1) % 3], at) >= -1e-9).then(|| {
                let q = t.map(|k| self.points[k].1);
                let normal = (q[1] - q[0]).cross(q[2] - q[0]).normalize();
                (q[0].dot(normal) / dir.dot(normal), normal)
            })
        }))
    }

    /// Puts the patch into its piece.
    pub(crate) fn apply(&self, piece: &mut Piece) {
        let shift = piece.texture[0] - piece.points[0];
        let row = CELLS + 1;
        let place: Vec<u32> = self.points.iter().map(|(f, pos, grid)| {
            grid.map_or_else(|| {
                let (i, j) = (f.x as usize, f.y as usize);
                let (s, t) = (f.x.fract() as f32, f.y.fract() as f32);
                let k = [j * row + i, j * row + i + 1, (j + 1) * row + i, (j + 1) * row + i + 1];
                let w = [(1.0 - s) * (1.0 - t), s * (1.0 - t), (1.0 - s) * t, s * t];
                let p = (*pos - piece.origin).as_vec3();
                piece.points.push(p);
                piece.texture.push(p + shift);
                piece.normals.push((0..4).map(|n| piece.normals[k[n]] * w[n]).sum::<Vec3>().normalize());
                piece.cover.push(std::array::from_fn(|c| (0..4).map(|n| piece.cover[k[n]][c] * w[n]).sum()));
                piece.points.len() as u32 - 1
            }, |k| k as u32)
        }).collect();
        for (k, spilled) in place.iter().zip(&self.spilled) {
            // No rock, salt or scrub, and the pale sand that caves have.
            let cover = &mut piece.cover[*k as usize];
            for (c, bare) in cover.iter_mut().zip([0.0, 0.0, 0.0, 1.0]) {
                *c += (bare - *c) * spilled;
            }
            // It lies as level as the floor does. Steep ground is painted as rock.
            let up = (piece.origin + piece.points[*k as usize].as_dvec3()).normalize().as_vec3();
            let normal = &mut piece.normals[*k as usize];
            *normal = normal.lerp(up, *spilled).normalize();
        }
        // Drawn and hit triangles keep their order; the patch goes in just before the skirts.
        let old = std::mem::take(&mut piece.triangles);
        let (solid, skirts) = old.split_at(piece.solid);
        for t in solid.chunks(3) {
            // Every square's triangles start at its low corner. Ones already patched may not.
            let k = t[0] as usize;
            let square = k < row * row && t[1..].iter().all(|v| [1, row, row + 1].contains(&(*v as usize).wrapping_sub(k)));
            if !(square && self.covers(k % row, k / row)) {
                piece.triangles.extend(t);
            }
        }
        piece.triangles.extend(self.triangles.iter().flatten().map(|k| place[*k]));
        piece.solid = piece.triangles.len();
        piece.triangles.extend(skirts);
        // Loose stones near the edge would hang over it.
        let origin = piece.origin;
        let id = piece.id;
        let stays = |p: &crate::terrain::Prop| {
            let dir = (origin + p.at.as_dvec3()).normalize();
            let at = id.locate(dir);
            let clear = self.points.iter().filter(|q| q.2.is_none()).all(|q| q.0.distance_squared(at) > 0.3);
            clear && !matches!(self.surface(at, dir), Some(None))
        };
        piece.props.retain(stays);
        piece.boulders.retain(stays);
    }
}
