//! A fight at once, for working on ship combat with the real client.
//!
//!   cargo run -p tl-server --example skirmish -- [port] [raider ...]
//!   (then) godot --path client -- --join=127.0.0.1:28400
//!
//! Every ship that joins is taken out of port, with the raiders given ahead of it (names from
//! `data/combat/raiders.ron`, one `scrap` if none). New ones come 20 seconds after the last is beaten.
//! With `--beaten` they lie dead in space beside the first ship, to be clamped on to and boarded.
//! The save is thrown away.

use glam::{DQuat, DVec3};
use std::{collections::HashSet, path::Path, time::{Duration, Instant}};
use tl_core::{EntityId, FrameId, Pose, Velocity};
use tl_server::{game::Start, host::{Host, HostOptions}, preview::Preview};

fn main() {
    let mut args = std::env::args().skip(1);
    let port: u16 = args.next().map_or(28400, |a| a.parse().expect("a port"));
    // `--preview NAME` among the kinds turns on something else as well, such as ships to borrow.
    let mut beaten = false;
    let (mut kinds, mut previews) = (Vec::<String>::new(), vec![Preview::Combat]);
    while let Some(a) = args.next() {
        match a.as_str() {
            "--preview" => previews.push(Preview::from_name(&args.next().expect("a name")).unwrap()),
            "--beaten" => beaten = true,
            _ => kinds.push(a),
        }
    }
    if kinds.is_empty() {
        kinds.push("scrap".into());
    }
    let folder = std::env::temp_dir().join(format!("tamberlight-skirmish-{}", std::process::id()));
    let mut host = Host::start(HostOptions {
        history_days: None,
        slow_disk: std::time::Duration::ZERO,
        bind: ([127, 0, 0, 1], port).into(),
        folder: folder.clone(),
        data: Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data"),
        players: 8,
        shards: 1,
        start: Start::Seat,
        previews: previews.into_iter().collect(),
        kind: tl_server::save::Kind::Online,
    })
    .unwrap();
    println!("LISTENING port={port}");
    let world = tl_world::World::tamber();
    let field = Pose { frame: FrameId::Body(tl_world::body::CORRIN), pos: DVec3::new(0.0, 30_000.0, -60_000.0), rot: DQuat::IDENTITY };
    let mut moved = HashSet::new();
    let (mut next, mut quiet) = (5_000_000, 0);
    let start = Instant::now();
    for tick in 0..u32::MAX {
        for (id, s) in host.game().ships_mut() {
            if id.0 < 5_000_000 && moved.insert(id) {
                (s.pose, s.vel) = (Pose { pos: field.pos + DVec3::X * 120.0 * (moved.len() as f64 - 1.0), ..field }, Velocity::default());
                quiet = 20 * 30 - 60; // two seconds from now
            }
        }
        let combat = host.game().combat_mut().unwrap();
        quiet = if combat.npcs().next().is_some() { 0 } else { quiet + 1 };
        if !moved.is_empty() && quiet > 20 * 30 && !(beaten && next > 5_000_000) {
            for (i, kind) in kinds.iter().enumerate() {
                let at = Pose { pos: field.pos + DVec3::new(200.0 * i as f64, 60.0, -1400.0), rot: DQuat::from_rotation_y(std::f64::consts::PI), ..field };
                let at = if beaten { Pose { pos: field.pos + DVec3::new(50.0 + 60.0 * i as f64, 8.0, -20.0), rot: DQuat::from_euler(glam::EulerRot::XYZ, 0.3, 2.0, -0.5), ..field } } else { at };
                let id = combat.raider(&world, kind, &at, Velocity::default(), &mut || { next += 1; EntityId(next) }).unwrap_or_else(|| panic!("no raider called {kind}"));
                while beaten && combat.systems(id).is_some_and(|(s, spec)| s.status(spec) == tl_systems::Status::Working) {
                    combat.harm(EntityId(1), id, 5.0);
                }
            }
        }
        host.tick();
        if tick % 60 == 0 {
            let us: Vec<_> = host.game().ships_mut().map(|(id, s)| (id, s.pose)).collect();
            for (id, pose) in us {
                let combat = host.game().combat_mut().unwrap();
                println!("ship {} hull {:?} in {:?}", id.0, combat.systems(id).map(|c| c.0.hull.round()), pose.frame);
                for (npc, name, s) in combat.npcs() {
                    let far = (s.pose.frame == pose.frame).then(|| s.pose.pos.distance(pose.pos).round());
                    println!("  {name} {far:?} m off at {:.0} m/s, hull {:?}", s.vel.linear.length(), combat.systems(npc).map(|c| c.0.hull.round()));
                }
            }
        }
        if let Some(wait) = (Duration::from_secs(1) * tick / 30).checked_sub(start.elapsed()) {
            std::thread::sleep(wait);
        }
    }
}
