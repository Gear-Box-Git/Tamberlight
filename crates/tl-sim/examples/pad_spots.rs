//! Where crates can wait beside the pads of the outposts, as entries for `data/jobs/spots.ron`:
//! `cargo run -p tl-sim --example pad_spots`.

use glam::{DQuat, DVec3};
use tl_core::{FrameId, Tick, Velocity};
use tl_sim::{ground_under, pads, place::Nearest, scene, Built};
use tl_world::World;

/// Half of the floor the crates take, metres.
const HALF: f64 = 2.0;

/// How high the floor is under a spot, in the place's own axes. `None` in the open.
fn floor(world: &World, b: &Built, at: DVec3) -> Option<f64> {
    let tops = b.place.colliders.iter().filter(|c| c.point.is_none()).filter_map(|c| c.top(at.x, at.z)).filter(|y| (y - at.y).abs() < 0.8);
    let over = ground_under(world, &b.out(at + DVec3::Y * 0.5, DQuat::IDENTITY), Tick(0)).map(|g| at.y + 0.5 - g.height).filter(|y| (y - at.y).abs() < 0.8);
    tops.chain(over).reduce(f64::max)
}

fn main() {
    tl_world::set_outposts(true);
    let world = World::with_sites();
    for b in scene().iter().filter(|b| b.is_outpost()) {
        let FrameId::Body(id) = b.pose.frame else { continue };
        let Some(pad) = pads(id).first().copied() else {
            eprintln!("{}: no pad", b.name);
            continue;
        };
        let (pad, _) = world.change_frame(&pad, &Velocity::default(), b.pose.frame, Tick(0)).unwrap();
        let pad = b.pose.rot.inverse() * (pad.pos - b.pose.pos);
        let Some(room) = b.place.volumes.iter().filter(|v| v.kind == "pad").min_by(|x, y| x.at.distance(pad).total_cmp(&y.at.distance(pad))) else {
            eprintln!("{}: no pad volume", b.name);
            continue;
        };
        let desk = ["term_shop", "term_shop_lantern", "term_repair", "term_fuel", "term_jobs"].iter().find_map(|n| b.place.points.iter().find(|p| p.name.starts_with(n))).map_or(DVec3::ZERO, |p| p.at);
        let mut best: Option<(f64, DVec3)> = None;
        for far in [2.3, 3.0, 4.0, 5.0, 6.0, 8.0, -2.2, -3.5] {
            for turn in 0..96 {
                // Round the edge of the pad.
                let t = f64::from(turn) / 96.0 * std::f64::consts::TAU;
                let (c, s) = (t.cos(), t.sin());
                let (hx, hz) = (room.half.x + far, room.half.z + far);
                let k = (hx / c.abs().max(1e-9)).min(hz / s.abs().max(1e-9));
                let at = DVec3::new(room.at.x + c * k, pad.y, room.at.z + s * k);
                let corners = [(0.0, 0.0), (1.0, 1.0), (1.0, -1.0), (-1.0, 1.0), (-1.0, -1.0)].map(|(x, z)| at + DVec3::new(x, 0.0, z) * HALF);
                let floors: Option<Vec<f64>> = corners.iter().map(|c| floor(&world, b, *c)).collect();
                let Some(floors) = floors else { continue };
                let (low, high) = floors.iter().fold((f64::MAX, f64::MIN), |(l, h), y| (l.min(*y), h.max(*y)));
                if high - low > 0.05 {
                    continue;
                }
                let at = DVec3 { y: high, ..at };
                // Nothing stands in it, over it or in the way of somebody with a crate beside it.
                let near: Vec<_> = b.place.colliders.iter().filter(|c| c.at.distance(at) < c.half.length() + 5.0).collect();
                let steps = [-1.0, -0.5, 0.0, 0.5, 1.0];
                let free = steps.iter().all(|x| steps.iter().all(|z| [0.5, 1.1, 1.8, 2.4].iter().all(|y| {
                    let p = at + DVec3::new(x * HALF, *y, z * HALF);
                    near.iter().all(|c| matches!(c.nearest(p), Nearest::Outside(q) if q.distance(p) > 0.4))
                })));
                // Nor does a crate there keep anybody from a desk or a door.
                if !free || b.place.points.iter().any(|p| p.at.distance(at) < HALF + 1.6) {
                    continue;
                }
                let cost = at.distance(desk) + if far < 0.0 { 200.0 } else { 0.0 } + far * 0.5;
                if best.is_none_or(|b| cost < b.0) {
                    best = Some((cost, at));
                }
            }
        }
        match best {
            Some((cost, at)) => {
                println!("    \"{}.pad\": (\n        place: \"{}\",\n        area: [Volume(\"{}\"), Box(({:.1}, {:.2}, {:.1}), (2.2, 1.6, 2.2))],\n        crates: ({:.1}, {:.2}, {:.1}),\n    ),", b.name, b.name, room.name, at.x, at.y + 1.5, at.z, at.x, at.y, at.z);
                eprintln!("{}: {:.0} m from the desk{}", b.name, at.distance(desk), if cost > 200.0 { ", ON THE PAD" } else { "" });
            }
            None => eprintln!("{}: NOWHERE", b.name),
        }
    }
}
