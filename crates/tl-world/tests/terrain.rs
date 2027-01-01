use glam::DVec3;
use std::collections::HashSet;
use tl_world::terrain::{choose, PieceId, CELLS, FINEST};
use tl_world::{body, ground, Environment, World};

#[test]
fn neighbouring_pieces_share_their_edges_exactly_even_across_cube_corners() {
    let w = World::tamber();
    // Edges are the same physical points, so every edge point must appear in a neighbour.
    for depth in [1u8, 2] {
        let n = 1 << depth;
        let mut counts = std::collections::HashMap::new();
        for root in PieceId::ROOTS {
            for k in 0..n * n {
                let p = w.piece(body::ORU, PieceId { face: root.face, depth, x: k % n, y: k / n }).unwrap();
                for (i, q) in p.points[..(CELLS + 1) * (CELLS + 1)].iter().enumerate() {
                    let (x, y) = (i % (CELLS + 1), i / (CELLS + 1));
                    if x == 0 || y == 0 || x == CELLS || y == CELLS {
                        let at = (p.origin + q.as_dvec3()) / 4.0;
                        *counts.entry([at.x, at.y, at.z].map(|c| c.round() as i64)).or_insert(0) += 1;
                    }
                }
            }
        }
        let lonely = counts.values().filter(|c| **c < 2).count();
        // Rounding splits a few pairs that straddle a boundary.
        assert!((lonely as f64) < 0.02 * counts.len() as f64, "{lonely} of {} edge points unmatched", counts.len());
    }
}

#[test]
fn triangles_face_up_and_normals_agree() {
    let w = World::tamber();
    for dir in [DVec3::X, DVec3::Y, DVec3::NEG_Z, DVec3::new(-0.4, -0.7, 0.5).normalize(), ground::direction(ground::vantry::LAT, 0.0)] {
        let p = w.piece(body::ORU, PieceId::under(dir, FINEST)).unwrap();
        let up = p.origin.normalize().as_vec3();
        for t in p.triangles[..p.solid].chunks(3) {
            let [a, b, c] = [t[0], t[1], t[2]].map(|i| p.points[i as usize]);
            assert!((b - a).cross(c - a).dot(up) > 0.0, "a triangle at {dir} faces down");
        }
        assert!(p.normals.iter().all(|n| n.dot(up) > 0.0));
    }
}

#[test]
fn feet_rest_on_the_triangles_that_are_drawn() {
    let w = World::tamber();
    for dir in [ground::direction(22.02, 0.1), ground::direction(-40.0, 77.0), ground::direction(3.0, 200.0)] {
        let p = w.piece(body::ORU, PieceId::under(dir, FINEST)).unwrap();
        for t in p.triangles[..p.solid].chunks(3).step_by(37) {
            let [a, b, c] = [t[0], t[1], t[2]].map(|i| p.origin + p.points[i as usize].as_dvec3());
            let inside = a * 0.5 + b * 0.3 + c * 0.2;
            let (h, _) = w.surface(body::ORU, inside).unwrap();
            assert!((200_000.0 + h - inside.length()).abs() < 0.001, "off by {}", 200_000.0 + h - inside.length());
        }
    }
}

#[test]
fn the_drawn_ground_stays_close_to_the_height_function() {
    let w = World::tamber();
    // On the exact shelf at Vantry, where people walk between buildings.
    let up = ground::direction(ground::vantry::LAT, 0.0);
    let (_, north) = ground::compass(up);
    for k in -20..=20 {
        let at = up * 199_810.0 + north * (k as f64 * 5.0);
        let (h, _) = w.surface(body::ORU, at).unwrap();
        let exact = tl_world::Environment::height(&w, body::ORU, at.normalize());
        assert!((h - exact).abs() < 0.3, "{h} {exact}");
    }
}

#[test]
fn collision_pieces_cover_everything_within_reach() {
    let w = World::tamber();
    let at = ground::direction(44.9, 44.0) * 200_000.0;
    let near: HashSet<_> = w.solid_near(body::ORU, at, 150.0).into_iter().collect();
    let (east, north) = ground::compass(at.normalize());
    for k in 0..400 {
        let (s, c) = (k as f64).sin_cos();
        let p = at + (east * c + north * s) * 150.0 * ((k % 20) as f64 / 20.0);
        assert!(near.contains(&PieceId::under(p.normalize(), FINEST)));
    }
    assert!(near.len() < 20, "{}", near.len());
    assert!(w.solid_near(body::CORRIN, at, 100.0).is_empty());
}

#[test]
fn drawing_has_no_holes_overlaps_or_runaway_counts() {
    let w = World::tamber();
    for (dir, altitude) in [(ground::direction(ground::vantry::LAT, 0.0), -180.0), (ground::direction(45.0, 45.0), 3_000.0), (DVec3::Y, 60_000.0), (DVec3::X, 1_500_000.0)] {
        let camera = dir * (200_000.0 + altitude);
        // Load a few at a time, as the game does.
        let mut loaded: HashSet<PieceId> = HashSet::new();
        let mut steps = 0;
        let draw = loop {
            let mut wanted = Vec::new();
            let draw = choose(&w, body::ORU, camera, 1.6, &mut |id| loaded.contains(&id), &mut wanted);
            let set: HashSet<_> = draw.iter().copied().collect();
            for id in &draw {
                for up in 1..=id.depth {
                    let parent = PieceId { depth: id.depth - up, x: id.x >> up, y: id.y >> up, ..*id };
                    assert!(!set.contains(&parent), "{id:?} drawn on top of {parent:?}");
                }
            }
            if steps > 60 {
                // Straight down is always covered once the first six are in.
                assert!((0..=FINEST).any(|d| set.contains(&PieceId::under(dir, d))));
            }
            if wanted.is_empty() {
                break draw;
            }
            loaded.extend(wanted.into_iter().take(8));
            steps += 1;
            assert!(steps < 500);
        };
        assert!(draw.len() < 700, "{} pieces at {altitude}", draw.len());
        println!("{altitude} m: {} drawn, {} loaded", draw.len(), loaded.len());
    }
}

#[test]
fn every_moon_has_sound_ground() {
    let w = World::tamber();
    for (id, radius) in [(body::ORU, 200_000.0), (body::SILL, 125_000.0), (body::HALE, 90_000.0)] {
        let (mut low, mut high) = (f64::MAX, f64::MIN);
        for k in 0..60 {
            // Spread evenly over the ball.
            let y = 1.0 - (k as f64 + 0.5) / 30.0;
            let turn = k as f64 * 2.399963;
            let dir = DVec3::new((1.0 - y * y).sqrt() * turn.cos(), y, (1.0 - y * y).sqrt() * turn.sin());
            let p = w.piece(id, PieceId::under(dir, FINEST)).unwrap();
            let up = p.origin.normalize().as_vec3();
            assert!(p.normals.iter().all(|n| n.dot(up) > 0.0), "moon {id} at {dir}");
            let middle = p.origin + p.points[p.triangles[300] as usize].as_dvec3();
            let (h, _) = w.surface(id, middle).unwrap();
            assert!((radius + h - middle.length()).abs() < 0.001);
            for c in &p.cover {
                (low, high) = (low.min(c[4] as f64), high.max(c[4] as f64));
                assert!(c[..4].iter().all(|v| (-0.001..=1.001).contains(v)), "{c:?}");
            }
        }
        // The horizon and stand-in ground sums assume these limits.
        assert!(low > -3_000.0 && high < 2_600.0 && high - low > 300.0, "moon {id}: {low} to {high}");
    }
}

#[test]
fn low_settings_keep_the_ground_near_the_camera_fine() {
    let w = World::tamber();
    let up = tl_world::ground::direction(12.0, 24.0);
    let r = w.body(body::ORU).unwrap().radius;
    let eye = up * (r + w.height(body::ORU, up) + 1.8);
    let (east, north) = tl_world::ground::compass(up);
    let draw = |detail: f64| choose(&w, body::ORU, eye, detail, &mut |_| true, &mut Vec::new());
    let (low, high) = (draw(0.7), draw(1.3));
    assert!(low.len() * 10 < high.len() * 8, "Low draws {} pieces, High {}", low.len(), high.len());
    for k in 0..72 {
        let (s, c) = (k as f64 * 5.0).to_radians().sin_cos();
        let under = PieceId::under((eye + (east * s + north * c) * 180.0).normalize(), FINEST);
        assert!(low.contains(&under), "coarse ground 180 m away");
    }
}

#[test]
fn boulders_stay_where_they_are_when_ground_splits() {
    use tl_world::terrain::{BOULDERS_FROM, BOULDER_TOP, STONE_TOP};
    let w = World::tamber();
    for moon in [body::ORU, body::SILL, body::HALE] {
        let mut seen = 0;
        for k in 0..6 {
            let dir = ground::direction(20.0 + 7.0 * k as f64, 40.0 + 11.0 * k as f64);
            let far = w.piece(moon, PieceId::under(dir, BOULDERS_FROM)).unwrap();
            let near: Vec<_> = far.id.children().into_iter().flat_map(PieceId::children).map(|id| w.piece(moon, id).unwrap()).collect();
            assert_eq!(far.id.depth + 2, FINEST);
            let fine: Vec<_> = near.iter().flat_map(|p| p.boulders.iter().map(|b| (p.origin + b.at.as_dvec3(), b))).collect();
            assert_eq!(fine.len(), far.boulders.len());
            for b in &far.boulders {
                let at = far.origin + b.at.as_dvec3();
                let same = fine.iter().find(|(p, q)| p.normalize().distance(at.normalize()) * at.length() < 0.6 && q.size == b.size);
                assert!(same.is_some(), "a boulder goes when the ground under it splits");
            }
            for (at, b) in &fine {
                // The top stands on the finest ground, no higher than a knee.
                let (h, _) = w.surface(moon, *at).unwrap();
                let over = (*at + b.up.as_dvec3() * (b.size * STONE_TOP) as f64).length() - (w.body(moon).unwrap().radius + h);
                assert!((0.05..BOULDER_TOP as f64 + 0.35).contains(&over), "{over}");
            }
            seen += fine.len();
        }
        assert!(seen > 60, "{seen} on {moon}");
        println!("moon {moon}: {} boulders on six pieces of 600 m", seen);
    }
}

#[test]
fn big_boulders_are_drawn_where_they_are_solid() {
    use tl_world::{boulder, terrain::BIG_FROM};
    let w = World::tamber();
    let far = w.piece(body::ORU, PieceId::under(ground::direction(33.0, 50.0), BIG_FROM)).unwrap();
    assert!(far.big.len() > 30, "{}", far.big.len());
    for (b, at) in &far.big {
        // The coarse ground may be metres off, but it is the same spot.
        let drawn = far.origin + at.as_dvec3();
        assert!(drawn.normalize().distance(b.at.normalize()) * 200_000.0 < 0.5);
        let near = w.piece(body::ORU, PieceId::under(b.at.normalize(), FINEST)).unwrap();
        let (_, at) = near.big.iter().find(|(n, _)| n == b).expect("on the finest piece too");
        let (h, _) = w.surface(body::ORU, b.at).unwrap();
        assert!(((near.origin + at.as_dvec3()).length() - 200_000.0 - h).abs() < 0.05);
    }
    // What is drawn is the shape that is solid: no point stands out of it, or is far inside.
    for shape in 0..boulder::SHAPES as u8 {
        let (points, normals) = boulder::mesh(shape, 20);
        let b = boulder::Boulder { at: DVec3::ZERO, rot: glam::DQuat::IDENTITY, size: 1.0, shape };
        for (p, n) in points.iter().zip(&normals) {
            let (gap, _) = b.gap(p.as_dvec3());
            assert!((-0.02..0.001).contains(&gap), "{gap}");
            assert!(n.is_normalized() && n.dot(*p - glam::Vec3::Y * 0.22) > 0.0, "lit from inside");
        }
    }
}
