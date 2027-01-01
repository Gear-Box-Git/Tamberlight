//! Prints what the land round each outpost is painted with, for `art/places/kit/land.json`:
//! `cargo run --release -p tl-world --example site_ground > art/places/kit/land.json`

use glam::{DQuat, DVec3};
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_world::data::{Kind, Place};
use tl_world::terrain::{PieceId, FINEST};
use tl_world::World;

fn main() {
    let w = World::with_sites();
    let mut lines = Vec::new();
    for b in w.bodies().iter().filter(|b| b.kind == Kind::Site) {
        let Place::Ground { body, .. } = b.place else { continue };
        let Some(scene) = &b.scene else { continue };
        let (mut tone, mut salt, mut n) = (0.0, 0.0, 0.0);
        for p in &b.level {
            for k in 0..40 {
                let a = k as f64 / 40.0 * std::f64::consts::TAU;
                let pos = DVec3::new(
                    (p.x.0 + p.x.1) / 2.0 + a.cos() * ((p.x.1 - p.x.0) / 2.0 + 4.0),
                    0.0,
                    (p.z.0 + p.z.1) / 2.0 + a.sin() * ((p.z.1 - p.z.0) / 2.0 + 4.0),
                );
                let spot = Pose { frame: FrameId::Body(b.id), pos, rot: DQuat::IDENTITY };
                let at = w.change_frame(&spot, &Velocity::default(), FrameId::Body(body), Tick(0)).unwrap().0.pos;
                let piece = w.piece(body, PieceId::under(at.normalize(), FINEST)).unwrap();
                let here = at - piece.origin;
                let near = (0..piece.points.len()).min_by(|&i, &j| {
                    let far = |k: usize| piece.points[k].as_dvec3().distance_squared(here);
                    far(i).total_cmp(&far(j))
                });
                let cover = piece.cover[near.unwrap()];
                tone += cover[3] as f64;
                salt += cover[1] as f64;
                n += 1.0;
            }
        }
        lines.push(format!("  \"{}\": {{\"tone\": {:.3}, \"salt\": {:.3}}}", scene, tone / n, salt / n));
    }
    println!("{{\n{}\n}}", lines.join(",\n"));
}
