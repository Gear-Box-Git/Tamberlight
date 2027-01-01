//! How long the ground round every spot of `data/world/places.json` takes to build, on one thread, and which pieces are slow.
//! `cargo run --example ground_speed -p tl-world`
use std::{collections::{HashMap, HashSet}, time::Instant};
use tl_world::{terrain::{choose, PieceId}, World};

fn main() {
    let world = World::current();
    world.open_caves();
    let all: serde_json::Value = serde_json::from_str(include_str!("../../../data/world/places.json")).unwrap();
    for s in all.as_array().unwrap() {
        let Ok(body) = u16::try_from(s["body"].as_i64().unwrap()) else { continue };
        let at: Vec<f64> = s["foot"].as_array().unwrap().iter().map(|v| v.as_f64().unwrap()).collect();
        let eye = glam::DVec3::new(at[0], at[1], at[2]) * (1.0 + 1.7 / 2e5);
        let mut have: HashSet<PieceId> = HashSet::new();
        let (mut by_depth, mut slowest): (HashMap<u8, (u32, f64)>, f64) = (HashMap::new(), 0.0);
        let (began, mut choosing, mut rounds) = (Instant::now(), 0.0, 0);
        loop {
            let (t, mut wanted) = (Instant::now(), Vec::new());
            let drawn = choose(&world, body, eye, 1.3, &mut |id| have.contains(&id), &mut wanted).len();
            choosing += t.elapsed().as_secs_f64();
            rounds += 1;
            if wanted.is_empty() {
                let mut d: Vec<_> = by_depth.into_iter().collect();
                d.sort_by_key(|d| d.0);
                let d: Vec<String> = d.iter().map(|(k, (n, t))| format!("{k}:{n}x{:.0}ms", t / f64::from(*n) * 1e3)).collect();
                println!("{:32} {:5.1} s, {drawn} drawn, choose {:.1} ms, slowest {:.0} ms, {}", s["id"].as_str().unwrap(), began.elapsed().as_secs_f64(), choosing / f64::from(rounds) * 1e3, slowest * 1e3, d.join(" "));
                break;
            }
            for id in wanted {
                let t = Instant::now();
                let p = world.piece(body, id).unwrap();
                let c = tl_world::coarser::coarser(&p);
                std::hint::black_box((p, c));
                let t = t.elapsed().as_secs_f64();
                let e = by_depth.entry(id.depth).or_default();
                *e = (e.0 + 1, e.1 + t);
                slowest = slowest.max(t);
                have.insert(id);
            }
        }
    }
}
