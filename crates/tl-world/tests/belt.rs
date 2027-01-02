use glam::{DQuat, DVec3};
use std::collections::{HashMap, HashSet};
use tl_core::{FrameId, Pose, Tick};
use tl_world::belt::{Belt, RockId, LAW_AREA};
use tl_world::rock::{form_mesh, Rock, FORMS, ROCK_CELLS};
use tl_world::terrain::PieceId;
use tl_world::{body, Env, Environment, World};

fn belt() -> Belt {
    Belt::grindstone(&World::tamber())
}

/// A place `across` of the way from the middle of the ring to its outer edge, `round` metres along
/// from the station.
fn place(b: &Belt, across: f64, round: f64) -> DVec3 {
    let d = b.data();
    let (s, c) = (round / d.radius).sin_cos();
    b.centre() + b.turn() * (DVec3::new(c, 0.0, s) * (d.radius + across * d.half_width))
}

/// The first rock near the station with a radius in a range.
fn a_rock(b: &Belt, least: f64, most: f64) -> Rock {
    let reach = if least > 500.0 { 300_000.0 } else { 40.0 * least + 20_000.0 };
    let size = b.data().sizes.iter().position(|s| s.least <= least && s.most >= most).unwrap();
    b.rocks_of_size(size, b.station().0, reach).into_iter().find(|r| (least..most).contains(&r.radius)).unwrap()
}

#[test]
fn rocks_are_the_same_every_time_and_can_be_found_by_id() {
    let (a, b) = (belt(), belt());
    let at = place(&a, 0.05, 90_000.0);
    let rocks = a.rocks_near(at, 9_000.0, 0.0);
    assert!(rocks.len() > 300, "{}", rocks.len());
    let mut sum = 0u64;
    for r in &rocks {
        let again = b.rock(r.id).unwrap();
        assert_eq!((again.centre, again.radius, again.grade, again.form), (r.centre, r.radius, r.grade, r.form));
        assert_eq!(again.pose(1234.5).rot, r.pose(1234.5).rot);
        assert!(r.id.0 <= i64::MAX as u64);
        sum = sum.rotate_left(7) ^ r.id.0 ^ r.radius.to_bits() >> 8;
    }
    // Saved ids go stale if this changes, so change it only on purpose.
    assert_eq!((rocks.len(), sum), (15654, 3991274153862151766), "the rocks have moved");
    assert!(a.rock(RockId(0)).is_none() && a.rock(RockId(u64::MAX)).is_none());
}

#[test]
fn a_search_misses_nothing_repeats_nothing_and_no_two_rocks_touch() {
    let b = belt();
    let middle = place(&b, 0.0, 60_000.0);
    let all = b.rocks_near(middle, 6_000.0, 0.0);
    let ids: HashSet<_> = all.iter().map(|r| r.id).collect();
    assert_eq!(ids.len(), all.len());
    // Many small searches, straddling borders of every grid, must add up to the large one.
    let mut found = HashSet::new();
    for k in 0..13i32.pow(3) {
        let at = middle + DVec3::new((k % 13 - 6) as f64, (k / 13 % 13 - 6) as f64, (k / 169 - 6) as f64) * 1_000.0;
        if at.distance(middle) < 7_000.0 {
            for r in b.rocks_near(at, 900.0, 0.0) {
                let within = r.centre.distance(middle) <= 6_000.0 + r.radius;
                assert_eq!(within, ids.contains(&r.id));
                if within {
                    found.insert(r.id);
                }
            }
        }
    }
    assert_eq!(found, ids);
    for (i, a) in all.iter().enumerate() {
        for c in &all[..i] {
            assert!(a.centre.distance(c.centre) >= a.radius + c.radius, "{:?} touches {:?}", a.id, c.id);
        }
    }
}

#[test]
fn rocks_ore_and_danger_all_grow_towards_the_middle() {
    let b = belt();
    let mut last = (0.0, 0.0, 0.0, 0.0);
    for across in [0.93, 0.7, 0.45, 0.2, 0.0] {
        // Averages over many patches, on both sides of the ring.
        let (mut count, mut grade, mut richness, mut danger, mut mass) = (0.0, 0.0, 0.0, 0.0, 0.0);
        for k in 0..60 {
            let at = place(&b, if k % 2 == 0 { across } else { -across }, 50_000.0 + 60_000.0 * k as f64);
            let zone = b.zone(at);
            richness += zone.richness;
            danger += zone.danger;
            for r in b.rocks_near(at, 5_000.0, 5.0) {
                count += 1.0;
                grade += r.grade;
                mass += r.radius.powi(3);
                assert!((0.0..=1.0).contains(&r.grade));
            }
        }
        println!("{across}: {count} rocks, grade {:.2}, richness {:.2}, danger {:.2}, mass {mass:.2e}", grade / count, richness / 60.0, danger / 60.0);
        let now = (count, grade / count, richness / 60.0, danger / 60.0);
        assert!(now.0 > last.0 && now.1 > last.1 && now.2 > last.2 && now.3 >= last.3, "{now:?} after {last:?}");
        last = now;
    }
    assert!(last.1 > 0.75 && last.3 > 0.9);
    // Patrols keep the outer belt; the middle is nobody's.
    assert_eq!([0.9, 0.0, 1.1].map(|a| b.law_area(place(&b, a, 0.0))), [None, Some(LAW_AREA), None]);
    // The far side of the ring is poorer than the stretch by the station.
    assert!(b.zone(place(&b, 0.0, 9.0e7)).richness < 0.5);
}

#[test]
fn a_ship_can_fly_through_the_thickest_part() {
    let b = belt();
    // A Tern is within 20 m of its middle. Count rocks it would meet flying blind at the core.
    let (mut met, mut flown) = (0.0, 0.0);
    for k in 0..200 {
        let at = place(&b, 0.0, 40_000.0 + 7_000.0 * k as f64);
        let way = b.turn() * DVec3::Y;
        for r in b.rocks_near(at, 3_000.0, 0.0) {
            let off = r.centre - at;
            met += (off.reject_from(way).length() < r.radius + 20.0 && off.dot(way).abs() < 2_500.0) as u32 as f64;
        }
        flown += 5.0;
    }
    println!("{met} rocks met in {flown} km");
    assert!(met / flown < 1.0 / 25.0 && met > 0.0, "{met} rocks in {flown} km");
}

#[test]
fn the_station_pocket_and_the_moons_are_clear() {
    let (w, b) = (World::tamber(), belt());
    let (station, pocket) = b.station();
    assert!(b.zone(station).danger > 0.95 && b.law_area(station) == Some(LAW_AREA));
    let way = (station - b.centre()).normalize();
    assert!(way.dot(DVec3::new(0.4, 0.0, -0.9).normalize()) > 0.99);
    // Nothing reaches in, but rocks begin soon after.
    assert!(b.rocks_near(station, pocket - 0.01, 0.0).is_empty());
    assert!(b.rocks_near(station, pocket + 3_000.0, 0.0).len() > 20);
    for id in [body::ONDRA, body::ORU, body::SILL, body::HALE, body::CORRIN, body::VANTRY] {
        let it = w.body(id).unwrap();
        let reach = it.radius + it.gravity.map_or(0.0, |g| g.zero_at);
        assert!(b.gap(w.body_pose(id, Tick(0)).pos) > reach + 1.0e6, "{}", it.name);
    }
    // A belt moved onto Sill is refused.
    let bad = include_str!("../../../data/world/belt.ron").replace("radius: 3.3e7", "radius: 2.8e7").replace("0.05, 1.0, 0.03", "0.0, 1.0, -0.11");
    assert!(Belt::from_ron(&bad, &w).err().unwrap().contains("Sill"));
}

#[test]
fn rock_meshes_are_closed_and_face_outward() {
    let whole = |across| (0..FORMS as u8).map(move |n| form_mesh(n, across));
    let big = a_rock(&belt(), 700.0, 1_500.0);
    let mut deep: Vec<_> = PieceId::ROOTS.iter().flat_map(|r| r.children()).map(|id| big.piece(id)).collect();
    deep.extend(big.solid_near(DVec3::new(0.3, 0.5, -0.8) * 2_000.0, 1_500.0).into_iter().step_by(40).map(|id| big.piece(id)));
    for piece in whole(4).chain(whole(12)).chain(whole(ROCK_CELLS)).chain(deep) {
        let mut bent = 0;
        for t in piece.triangles[..piece.solid].chunks(3) {
            let [a, b, c] = [t[0], t[1], t[2]].map(|i| piece.origin + piece.points[i as usize].as_dvec3());
            let n = (b - a).cross(c - a);
            assert!(n.dot(a + b + c) > 0.0, "a triangle faces inward");
            bent += (piece.normals[t[0] as usize].as_dvec3().dot(n.normalize()) < 0.0) as usize;
        }
        assert!(bent * 100 < piece.solid / 3, "{bent} normals disagree");
    }
    // Every edge of a whole form is shared by two triangles, so there are no holes.
    for mesh in whole(12) {
        let key = |i: u32| mesh.points[i as usize].to_array().map(|v| (v * 1.0e5).round() as i32);
        let mut edges: HashMap<_, i32> = HashMap::new();
        for t in mesh.triangles.chunks(3) {
            for (a, b) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] {
                let (a, b) = (key(a), key(b));
                *edges.entry((a.min(b), a.max(b))).or_default() += if a < b { 1 } else { -1 };
            }
        }
        assert!(edges.values().all(|v| *v == 0));
        assert!(mesh.points.iter().all(|p| (0.19..=1.0001).contains(&p.length())));
        // Irregular, not balls.
        let (low, high) = mesh.points.iter().fold((9.0f32, 0.0f32), |(l, h), p| (l.min(p.length()), h.max(p.length())));
        assert!(high / low > 1.4, "{low} to {high}");
    }
}

#[test]
fn what_is_drawn_is_what_is_hit() {
    let b = belt();
    for rock in [a_rock(&b, 2.0, 5.0), a_rock(&b, 40.0, 100.0), a_rock(&b, 700.0, 1_500.0)] {
        let way = DVec3::new(-0.5, 0.62, 0.6).normalize();
        let eye = way * rock.radius * 1.5;
        let ids = rock.solid_near(way * rock.surface(way).0, rock.radius.min(20.0));
        assert!(!ids.is_empty() && ids.len() <= 20, "{}", ids.len());
        let (mut checked, mut slips) = (0, 0);
        for id in ids {
            let p = rock.piece(id);
            assert_eq!(p.id.depth, rock.finest());
            for t in p.triangles[..p.solid].chunks(3).step_by(11) {
                let [a, b, c] = [t[0], t[1], t[2]].map(|i| p.origin + p.points[i as usize].as_dvec3());
                let at = a * 0.5 + b * 0.3 + c * 0.2;
                assert!((rock.surface(at).0 - at.length()).abs() < 0.001 && rock.distance(at).0.abs() < 0.001);
                assert!(rock.distance(at * 1.01).0 > 0.0 && rock.distance(at * 0.99).0 < 0.0);
                // From the eye, either this triangle or something in front of it is hit.
                let (t, normal) = rock.ray(eye, (at - eye).normalize(), 1.0e5).unwrap();
                // Only a ray that just clips an edge may slip past it.
                let past = t - eye.distance(at);
                slips += (past > 0.001) as usize;
                assert!(past < 0.3, "ray went {past} m into a {} m rock", rock.radius);
                assert!(normal.dot(at - eye) < 0.05 * eye.distance(at));
                checked += 1;
            }
        }
        println!("{checked} rays, {slips} slipped");
        assert!(checked > 200 && slips * 100 < checked);
        assert!(rock.ray(eye, way, 1.0e6).is_none());
        // Copies of a shared form stand in for the coarsest pieces, so the change does not show.
        if rock.finest() > 0 {
            let form = form_mesh(rock.form, ROCK_CELLS);
            let piece = rock.piece(PieceId::ROOTS[0]);
            for (a, b) in piece.points[..(ROCK_CELLS + 1).pow(2)].iter().zip(&form.points) {
                assert!((piece.origin + a.as_dvec3()).distance(b.as_dvec3() * rock.radius) < 1.0e-3 * rock.radius.max(1.0));
            }
        }
    }
}

#[test]
fn collision_pieces_reach_all_round() {
    let rock = a_rock(&belt(), 200.0, 500.0);
    for k in 0..60 {
        let y = 1.0 - (k as f64 + 0.5) / 30.0;
        let a = k as f64 * 2.4;
        let dir = DVec3::new((1.0 - y * y).sqrt() * a.cos(), y, (1.0 - y * y).sqrt() * a.sin());
        let at = dir * rock.surface(dir).0;
        let near: HashSet<_> = rock.solid_near(at, 30.0).into_iter().collect();
        for j in 0..40 {
            let to = at + DVec3::new((j as f64).sin(), (j as f64 * 1.7).cos(), (j as f64 * 2.9).sin()).normalize() * 29.0;
            let on = to.normalize() * rock.surface(to).0;
            if on.distance(at) < 30.0 {
                assert!(near.contains(&PieceId::under(on.normalize(), rock.finest())));
            }
        }
    }
}

#[test]
fn a_ray_through_the_belt_meets_the_nearest_rock() {
    let b = belt();
    let from = place(&b, 0.0, 70_000.0);
    let rocks = b.rocks_near(from, 9_000.0, 0.0);
    let seconds = 5_000.0;
    let mut hits = 0;
    for r in rocks.iter().step_by(7) {
        let dir = (r.centre - from).normalize();
        let hit = b.ray(from, dir, 9_000.0, seconds).unwrap();
        // The slow way: every rock in turn.
        let near = rocks.iter().filter_map(|r| {
            let pose = r.pose(seconds);
            let inv = pose.rot.inverse();
            r.ray(inv * (from - pose.pos), inv * dir, 9_000.0).map(|h| (h.0, r.id))
        }).min_by(|a, b| a.0.total_cmp(&b.0)).unwrap();
        assert_eq!((hit.distance, hit.rock.id), near);
        assert!(hit.normal.dot(dir) < 0.0);
        hits += 1;
    }
    assert!(hits > 20);
}

#[test]
fn small_rocks_turn_in_place_and_large_ones_hold_still() {
    let b = belt();
    let (small, large) = (a_rock(&b, 5.0, 20.0), a_rock(&b, 700.0, 1_500.0));
    let arm = DVec3::new(3.0, 1.0, -2.0);
    let at = |t: f64| small.pose(t).pos + small.pose(t).rot * arm;
    let (a, c) = (at(1.0e6), at(1.0e6 + 0.01));
    assert_eq!(small.pose(0.0).pos, small.pose(1.0e6).pos);
    assert!(a.distance(c) > 0.0 && ((c - a) / 0.01).distance(small.velocity(a - small.centre)) < 0.01);
    assert_eq!(large.pose(0.0), large.pose(1.0e6));
}

#[test]
fn the_shipped_world_has_no_belt() {
    let (w, b) = (World::tamber(), belt());
    assert_eq!(w.bodies().len(), 8);
    let pose = Pose { frame: FrameId::System, pos: b.station().0, rot: DQuat::IDENTITY };
    assert_eq!(w.sample(&pose, Tick(77)), Env::default());
    for text in [
        include_str!("../../../client/world/world.tscn"),
        include_str!("../../../client/world/world.gd"),
        include_str!("../../../data/world/system.ron"),
    ] {
        assert!(!text.to_lowercase().contains("belt"));
    }
}

#[test]
fn finer_pieces_of_a_rock_come_in_the_shape_of_the_one_before() {
    // Without this every piece of a rock jumped by 4 pixels or more as a ship came near.
    let b = belt();
    for (least, most) in [(600.0, 1_400.0), (130.0, 480.0)] {
        let rock = a_rock(&b, least, most);
        for depth in 1..=rock.finest() {
            let id = PieceId::under(DVec3::new(0.3, 0.5, 0.81).normalize(), depth);
            let (near, far) = (rock.piece(id), rock.piece(id.parent().unwrap()));
            assert_eq!(near.before.len(), near.points.len(), "the skirts slide too");
            let row = ROCK_CELLS + 1;
            let (x0, y0) = ((id.x % 2) as usize * ROCK_CELLS, (id.y % 2) as usize * ROCK_CELLS);
            for k in 0..row * row {
                let (x, y) = (x0 + k % row, y0 + k / row);
                let (a, c) = ((y / 2) * row + x / 2, y.div_ceil(2) * row + x.div_ceil(2));
                let there = near.origin + (near.points[k] + near.before[k].by).as_dvec3();
                let drawn = far.origin + (far.points[a] + far.points[c]).as_dvec3() * 0.5;
                assert!(there.distance(drawn) < 0.002, "depth {depth}, {k}: {} m off", there.distance(drawn));
                assert!(near.before[k].normal.dot((far.normals[a] + far.normals[c]).normalize()) > 0.9999);
                assert!((0..4).all(|i| (near.before[k].cover[i] - (far.cover[a][i] + far.cover[c][i]) * 0.5).abs() < 1e-4));
            }
        }
    }
}
