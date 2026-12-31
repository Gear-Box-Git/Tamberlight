//! Ground drawn with fewer triangles: whole, near the real ground, and cheap beside a cliff.

use glam::DVec3;
use std::collections::HashMap;
use tl_world::coarser::coarser;
use tl_world::terrain::{Piece, PieceId, CELLS, FINEST};
use tl_world::{body, World};

const ROW: usize = CELLS + 1;

fn pieces(w: &World, moon: u16) -> impl Iterator<Item = Piece> + '_ {
    (0..24).filter_map(move |k| {
        let y = 1.0 - (f64::from(k) + 0.5) / 12.0;
        let (s, c) = (f64::from(k) * 2.399963).sin_cos();
        let fine = PieceId::under(DVec3::new((1.0 - y * y).sqrt() * c, y, (1.0 - y * y).sqrt() * s), FINEST);
        let up = (k % 4) as u8;
        w.piece(moon, PieceId { depth: FINEST - up, x: fine.x >> up, y: fine.y >> up, ..fine })
    })
}

#[test]
fn coarser_ground_has_no_cracks_and_covers_the_whole_piece() {
    let w = World::tamber();
    for moon in [body::ORU, body::SILL, body::HALE] {
        let mut versions = 0;
        for piece in pieces(&w, moon) {
            for (_, order) in coarser(&piece) {
                versions += 1;
                let mut sides: HashMap<(u32, u32), i32> = HashMap::new();
                let mut area = 0;
                for t in order.chunks(3) {
                    for (a, b) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] {
                        *sides.entry((a.min(b), a.max(b))).or_default() += if a < b { 1 } else { -1 };
                    }
                    if t.iter().all(|k| (*k as usize) < ROW * ROW) {
                        let [a, b, c] = [t[0], t[1], t[2]].map(|k| ((k as usize % ROW) as i32, (k as usize / ROW) as i32));
                        let twice = (b.0 - a.0) * (c.1 - a.1) - (b.1 - a.1) * (c.0 - a.0);
                        assert!(twice > 0, "a triangle faces down");
                        area += twice;
                    }
                }
                assert_eq!(area as usize, 2 * CELLS * CELLS);
                // Every side has a triangle on both sides of it, apart from the ends and the hem of the skirts.
                for ((a, b), n) in sides {
                    assert!(n == 0 || b as usize >= ROW * ROW, "moon {moon}: a crack between {a} and {b}");
                }
            }
        }
        assert!(versions > 48, "moon {moon}: only {versions} coarser versions");
    }
}

#[test]
fn coarser_ground_is_no_further_off_than_it_says() {
    let w = World::tamber();
    for moon in [body::ORU, body::SILL, body::HALE] {
        for piece in pieces(&w, moon) {
            let up = piece.origin.normalize().as_vec3();
            for (says, order) in coarser(&piece) {
                for t in order.chunks(3).filter(|t| t.iter().all(|k| (*k as usize) < ROW * ROW)) {
                    let at = |k: u32| (k as usize % ROW, k as usize / ROW);
                    let (a, b) = (at(t[0]), at(t[1]));
                    // The middle of a side is a point of the piece whenever both are whole numbers.
                    if (a.0 + b.0) % 2 == 0 && (a.1 + b.1) % 2 == 0 {
                        let m = (a.1 + b.1) / 2 * ROW + (a.0 + b.0) / 2;
                        let flat = (piece.points[t[0] as usize] + piece.points[t[1] as usize]) / 2.0;
                        let gap = (piece.points[m] - flat).dot(up).abs();
                        assert!(gap <= says + 0.001, "moon {moon}: {gap} m off, said {says}");
                    }
                }
            }
        }
    }
}

/// One cliff used to keep its whole piece at the finest, flat ground and all.
#[test]
fn a_cliff_costs_triangles_only_where_it_stands() {
    let w = World::tamber();
    let mut piece = w.piece(body::ORU, PieceId::under(DVec3::new(0.3, 0.8, 0.5).normalize(), FINEST)).unwrap();
    let up = piece.origin.normalize().as_vec3();
    let spacing = piece.points[0].distance(piece.points[CELLS]) / CELLS as f32;
    let corner = |k: usize| piece.points[k];
    let (o, x, y) = (corner(0), (corner(CELLS) - corner(0)) / CELLS as f32, (corner(CELLS * ROW) - corner(0)) / CELLS as f32);
    for k in 0..ROW * ROW {
        let (i, j) = (k % ROW, k / ROW);
        piece.points[k] = o + x * i as f32 + y * j as f32 + up * if i > 21 { 10.0 } else { 0.0 };
        piece.normals[k] = up;
        piece.cover[k] = [0.0; 5];
    }
    let (off, order) = coarser(&piece).remove(0);
    assert!(off < 0.1 * spacing);
    assert!(order.len() < piece.triangles.len() / 5, "{} of {} left", order.len(), piece.triangles.len());
}
