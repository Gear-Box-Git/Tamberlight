//! The ground from close by: what is drawn a little coarser further off must still look like the same
//! ground, or it jumps when it is replaced.

use glam::DVec3;
use tl_world::terrain::{PieceId, CELLS, FINEST};
use tl_world::{body, World};

#[test]
fn coarser_ground_stays_near_the_finest_and_hides_its_seams() {
    let w = World::tamber();
    for moon in [body::ORU, body::SILL, body::HALE] {
        let r = w.body(moon).unwrap().radius;
        // Drawn from 200 m, 390 m and about 800 m away at High.
        for (up, close) in [(1u8, 0.8), (2, 1.5), (3, 6.0)] {
            for k in 0..40 {
                let y = 1.0 - (f64::from(k) + 0.5) / 20.0;
                let (s, c) = (f64::from(k) * 2.399963).sin_cos();
                let fine = PieceId::under(DVec3::new((1.0 - y * y).sqrt() * c, y, (1.0 - y * y).sqrt() * s), FINEST);
                let p = w.piece(moon, PieceId { depth: FINEST - up, x: fine.x >> up, y: fine.y >> up, ..fine }).unwrap();
                let skirt = p.id.edge(r) / CELLS as f64 * 2.0 + 0.5;
                for q in p.points[..(CELLS + 1) * (CELLS + 1)].iter().step_by(61) {
                    let at = p.origin + q.as_dvec3();
                    let gap = (at.length() - r - w.surface(moon, at).unwrap().0).abs();
                    assert!(gap < close && gap < skirt, "moon {moon}: {gap:.2} m off, {up} steps coarser, at {at:.0}");
                }
            }
        }
    }
}

/// Pieces of one size meet to the millimetre, so no light shows between them under someone's feet.
#[test]
fn finest_pieces_meet_exactly() {
    let w = World::tamber();
    for moon in [body::ORU, body::SILL, body::HALE] {
        for dir in [DVec3::X, DVec3::new(0.5, 0.5, 0.7).normalize(), DVec3::new(-0.2, -0.9, 0.3).normalize()] {
            let a = PieceId::under(dir, FINEST);
            let a = PieceId { x: a.x.min((1 << FINEST) - 2), ..a };
            let (p, q) = (w.piece(moon, a).unwrap(), w.piece(moon, PieceId { x: a.x + 1, ..a }).unwrap());
            for j in 0..=CELLS {
                let (left, right) = (j * (CELLS + 1) + CELLS, j * (CELLS + 1));
                let gap = (p.origin + p.points[left].as_dvec3()).distance(q.origin + q.points[right].as_dvec3());
                assert!(gap < 0.001 && p.normals[left].dot(q.normals[right]) > 0.9999, "moon {moon}: {gap} m apart");
            }
        }
    }
}
