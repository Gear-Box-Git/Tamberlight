//! Faults in the look of caves that can be measured: things that end in the air, loose bits, missing water.
use glam::{DVec3, Vec3};
use std::collections::HashMap;
use std::sync::OnceLock;
use tl_world::cave::Cave;
use tl_world::{Chunk, World};

fn world() -> &'static World {
    static W: OnceLock<World> = OnceLock::new();
    W.get_or_init(|| {
        let w = World::tamber();
        w.open_caves();
        w
    })
}

fn caves() -> &'static [Cave] {
    world().caves().unwrap().all()
}

fn walls(c: &Cave) -> Vec<Chunk> {
    c.chunks_near(DVec3::ZERO, 1e4, 0).filter_map(|id| world().caves().unwrap().chunk(id)).collect()
}

#[test]
fn every_hook_of_the_safety_line_is_in_rock() {
    let mut bad = Vec::new();
    for c in caves() {
        for a in &c.line {
            // The hook is drawn from the line to 0.18 m behind it, see cave.gd.
            let end = c.solid(world(), a.at - a.out * 0.18).0;
            if end < 0.0 {
                bad.push(format!("{} at {:.1}: {:.2} m short, marker {}", c.name, a.at, -end, a.marker));
            }
        }
        println!("{} {}", c.name, c.line.len());
    }
    assert!(bad.is_empty(), "{} hooks end in the air:\n{}", bad.len(), bad.join("\n"));
}

#[test]
fn the_safety_line_is_clear_of_the_drawn_rock() {
    let mut bad = Vec::new();
    for c in caves() {
        for w in c.line.windows(2) {
            let worst = (1..20).map(|k| c.solid(world(), w[0].at.lerp(w[1].at, f64::from(k) / 20.0)).0).fold(-9.0, f64::max);
            if worst > 0.0 {
                bad.push(format!("{} at {:.1}: {worst:.2} m deep, {:.1} long", c.name, w[0].at, w[0].at.distance(w[1].at)));
            }
        }
    }
    assert!(bad.is_empty(), "{} stretches run through rock:\n{}", bad.len(), bad.join("\n"));
}

#[test]
fn no_loose_bits_of_wall_hang_in_the_air() {
    for c in caves() {
        let mut place: HashMap<[u32; 3], usize> = HashMap::new();
        let mut up: Vec<usize> = Vec::new();
        let mut at: Vec<Vec3> = Vec::new();
        fn top(up: &mut [usize], mut k: usize) -> usize {
            while up[k] != k {
                up[k] = up[up[k]];
                k = up[k];
            }
            k
        }
        for w in walls(c) {
            for t in w.triangles[..w.solid].chunks(3) {
                let k = [0, 1, 2].map(|i| {
                    let p = w.points[t[i] as usize];
                    *place.entry(p.to_array().map(f32::to_bits)).or_insert_with(|| {
                        up.push(up.len());
                        at.push(p);
                        up.len() - 1
                    })
                });
                for i in 1..3 {
                    let (a, b) = (top(&mut up, k[0]), top(&mut up, k[i]));
                    up[a] = b;
                }
            }
        }
        let mut parts: HashMap<usize, (usize, Vec3)> = HashMap::new();
        for (k, p) in at.iter().enumerate() {
            let t = top(&mut up, k);
            parts.entry(t).or_insert((0, *p)).0 += 1;
        }
        let mut parts: Vec<_> = parts.into_values().collect();
        parts.sort_by_key(|p| std::cmp::Reverse(p.0));
        assert!(parts.len() == 1, "{}: {parts:.1?}", c.name);
    }
}

#[test]
fn water_covers_every_open_place_at_its_level() {
    for c in caves() {
        let Some(level) = c.water else { continue };
        let (points, triangles) = c.water_mesh();
        // Every two triangles make a square.
        let squares: Vec<(DVec3, DVec3)> = triangles.chunks(6).map(|t| t.iter().map(|k| points[*k as usize]).fold((DVec3::MAX, DVec3::MIN), |(a, b), p| (a.min(p), b.max(p)))).collect();
        let n = (c.reach / 0.2) as i32;
        let mut bare = Vec::new();
        for (x, z) in (-n..n).flat_map(|x| (-n..n).map(move |z| (f64::from(x) * 0.2, f64::from(z) * 0.2))) {
            let p = DVec3::new(x, level, z);
            if c.solid(world(), p).0 < -0.02 && c.inside(world(), p) && !squares.iter().any(|(a, b)| a.x <= x && x <= b.x && a.z <= z && z <= b.z) {
                bare.push(p);
            }
        }
        assert!(bare.is_empty(), "{}: {} places with no water, such as {:.1}", c.name, bare.len(), bare[0]);
    }
}

#[test]
fn nothing_of_a_cave_sticks_out_of_the_hillside() {
    let plain = World::tamber();
    for c in caves() {
        for m in &c.mouths {
            let mut out = Vec::new();
            for id in c.chunks_near(m.at, 25.0, 0) {
                let Some(w) = world().caves().unwrap().chunk(id) else { continue };
                // Walls and the skirts behind them alike.
                for p in &w.points {
                    let pos = c.body(p.as_dvec3());
                    let high = pos.length() - plain.body(c.on).unwrap().radius - plain.surface(c.on, pos).unwrap().0;
                    if high > 0.02 {
                        out.push((*p, high));
                    }
                }
            }
            assert!(out.is_empty(), "{} {}: {} points, such as {:.2?}", c.name, m.name, out.len(), out[0]);
        }
    }
}

#[test]
fn skirts_stay_inside_the_rock() {
    for c in caves() {
        for level in 0..3 {
            let (mut all, mut out) = (0, Vec::new());
            for w in c.chunks_near(DVec3::ZERO, 1e4, level).filter_map(|id| world().caves().unwrap().chunk(id)) {
                let first = w.triangles[..w.solid].iter().max().map_or(0, |k| *k as usize + 1);
                all += w.points.len() - first;
                out.extend(w.points[first..].iter().filter(|p| c.field(p.as_dvec3()) < -0.03 * c.voxel * f64::from(1 << level)).copied());
            }
            println!("{} level {level}: {} of {all}", c.name, out.len());
            assert!(out.len() * 500 < all, "{} level {level}: {} of {all} stick out, such as {:.1?}", c.name, out.len(), out[0]);
        }
    }
}
