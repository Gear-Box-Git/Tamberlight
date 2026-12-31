//! Ground with fewer triangles, for when the difference is less than a pixel.
//!
//! A piece is halved into right-angled triangles again and again, but only where the ground asks for
//! it, so a cliff keeps its shape while the flat ground beside it costs next to nothing. Two triangles
//! that share a long side are always halved together, so there is never a crack inside a piece.

use crate::terrain::{Piece, CELLS};

const ROW: usize = CELLS + 1;
/// How far off the finest version may be, as a share of the distance between two points of the piece,
/// and the coarsest: that is as much as the skirts can hide between a piece and its finer neighbour.
const ALLOWED: [f32; 2] = [0.015, 2.0];
/// A version is only worth its memory if it has less than this share of the triangles of the one before. The next is
/// looked for in small steps, so there is always one that is little finer than it needs to be.
const WORTH: f32 = 0.65;
const STEP: f32 = 1.2;
/// How much a wrong shade counts against a wrong height.
const SHADE: f32 = 0.35;

/// The same piece with fewer triangles, and how far off that is at worst, in metres.
pub type Coarser = (f32, Vec<u32>);

type At = (usize, usize);
/// The ends of the long side, then the corner across from it.
type Triangle = [At; 3];

const WHOLE: [Triangle; 2] = [[(CELLS, CELLS), (0, 0), (CELLS, 0)], [(0, 0), (CELLS, CELLS), (0, CELLS)]];

fn index((i, j): At) -> usize {
    j * ROW + i
}

/// The middle of the long side, unless the triangle is as small as they get.
fn middle([a, b, _]: Triangle) -> Option<At> {
    let (i, j) = (a.0 + b.0, a.1 + b.1);
    (i % 2 == 0 && j % 2 == 0).then_some((i / 2, j / 2))
}

fn halves(t: Triangle, m: At) -> [Triangle; 2] {
    let [a, b, c] = t;
    [[c, a, m], [b, c, m]]
}

/// What counts at a point: height, the way it faces, and its paint.
type Point = [f32; 8];

/// How far off a flat triangle is from the points of the piece that it covers.
fn off(points: &[Point], spacing: f32, t: Triangle) -> f32 {
    let [a, b, c] = t.map(|(i, j)| (i as i32, j as i32));
    let cross = |p: (i32, i32), q: (i32, i32), r: (i32, i32)| (q.0 - p.0) * (r.1 - p.1) - (q.1 - p.1) * (r.0 - p.0);
    let area = cross(a, b, c);
    let size = spacing * (area as f32).sqrt() * SHADE;
    let [pa, pb, pc] = t.map(|p| points[index(p)]);
    let mut worst = 0.0_f32;
    for j in a.1.min(b.1).min(c.1)..=a.1.max(b.1).max(c.1) {
        for i in a.0.min(b.0).min(c.0)..=a.0.max(b.0).max(c.0) {
            let w = [cross(b, c, (i, j)), cross(c, a, (i, j)), cross(a, b, (i, j))];
            if w.iter().any(|w| *w < 0) {
                continue;
            }
            let [wa, wb, wc] = w.map(|w| w as f32 / area as f32);
            let p = &points[index((i as usize, j as usize))];
            let gap: Point = std::array::from_fn(|n| (p[n] - (pa[n] * wa + pb[n] * wb + pc[n] * wc)).abs());
            let light = (gap[1] * gap[1] + gap[2] * gap[2] + gap[3] * gap[3]).sqrt();
            let paint = gap[4].max(gap[5]).max(gap[6]).max(gap[7]);
            // A patch of the wrong shade counts as much as a smaller step in the ground.
            worst = worst.max(gap[0]).max((light * 3.0 + paint) * size);
        }
    }
    worst
}

/// Coarser versions of a piece, finest first. Godot picks one by its distance.
pub fn coarser(piece: &Piece) -> Vec<Coarser> {
    // One with a cave mouth cut into it has points of its own.
    if piece.points.len() != ROW * ROW + 4 * ROW || piece.solid != CELLS * CELLS * 6 {
        return Vec::new();
    }
    let up = piece.origin.normalize().as_vec3();
    let spacing = piece.points[0].distance(piece.points[CELLS]) / CELLS as f32;
    let points: Vec<Point> = (0..ROW * ROW)
        .map(|k| {
            let (n, c) = (piece.normals[k], piece.cover[k]);
            [piece.points[k].dot(up), n.x, n.y, n.z, c[0], c[1], c[2], c[3]]
        })
        .collect();

    // All triangles that can be halved, from the largest size to the smallest.
    let mut sizes = vec![WHOLE.to_vec()];
    while let Some(next) = sizes.last().map(|all| all.iter().filter_map(|t| middle(*t).map(|m| halves(*t, m))).flatten().collect::<Vec<_>>()) {
        if next.is_empty() {
            break;
        }
        sizes.push(next);
    }
    // For the middle of each long side: how far off the ground is if the triangles there stay whole.
    // Never less than for the triangles inside them, so whoever halves a small one halves the large ones too.
    let mut need = vec![0.0_f32; ROW * ROW];
    for t in sizes.iter().rev().flatten() {
        if let Some(m) = middle(*t) {
            let inside = halves(*t, m).into_iter().filter_map(middle).map(|m| need[index(m)]).fold(0.0, f32::max);
            let known = need[index(m)].max(inside);
            // Beyond the most that is ever allowed it does not matter by how much.
            need[index(m)] = if known > ALLOWED[1] * spacing { known } else { known.max(off(&points, spacing, *t)) };
        }
    }

    let mut all: Vec<Coarser> = Vec::new();
    let mut before = piece.triangles.len();
    let steps = std::iter::successors(Some(ALLOWED[0]), |a| Some(a * STEP)).take_while(|a| *a <= ALLOWED[1]);
    for allowed in steps.map(|a| a * spacing) {
        let (mut worst, mut order) = (0.001_f32, Vec::new());
        let mut left = WHOLE.to_vec();
        while let Some(t) = left.pop() {
            match middle(t) {
                Some(m) if need[index(m)] > allowed => left.extend(halves(t, m)),
                m => {
                    worst = worst.max(m.map_or(0.0, |m| need[index(m)]));
                    order.extend(t.map(|p| index(p) as u32));
                }
            }
        }
        skirts(&mut order);
        if (order.len() as f32) < before as f32 * WORTH {
            before = order.len();
            all.push((worst.max(all.last().map_or(0.0, |l| l.0 * 1.01)), order));
        }
    }
    all
}

/// Hangs a skirt from every point used along the edges, in the order `World::piece` adds them.
fn skirts(order: &mut Vec<u32>) {
    let mut used = vec![false; ROW * ROW];
    for k in order.iter() {
        used[*k as usize] = true;
    }
    let edges: [fn(usize) -> usize; 4] = [|k| k, |k| k * ROW + CELLS, |k| CELLS * ROW + CELLS - k, |k| (CELLS - k) * ROW];
    for (n, edge) in edges.into_iter().enumerate() {
        let first = ROW * ROW + n * ROW;
        let mut from = 0;
        for k in (1..ROW).filter(|k| used[edge(*k)]) {
            let (a, b, c, d) = (edge(from), edge(k), first + from, first + k);
            order.extend([a, c, d, a, d, b].map(|v| v as u32));
            from = k;
        }
    }
}
