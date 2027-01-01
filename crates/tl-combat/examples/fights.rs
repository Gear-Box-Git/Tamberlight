//! What a step costs with everybody shooting: cargo run --release -p tl-combat --example fights -- SHIPS [quiet]
use glam::{DQuat, DVec3};
use std::{collections::HashMap, time::Instant};
use tl_combat::*;
use tl_core::{ship::PilotInput, EntityId, FrameId, Pose, Tick, TICK_DT};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::AllDoors;
use tl_world::World;

fn main() {
    let n: usize = std::env::args().nth(1).unwrap().parse().unwrap();
    let shoot = std::env::args().nth(2).as_deref() != Some("quiet");
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let specs: HashMap<String, ShipSpec> = std::fs::read_dir(dir).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"))
        .map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect();
    let world = World::tamber();
    let mut c = Combat::new(specs.clone(), RaiderData::builtin(), 1);
    let mut seed = 9u64;
    let mut r = || { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; (seed % 20001) as f64 / 10000.0 - 1.0 };
    let id = |i: usize| EntityId(1 + i as u64);
    let who = |i: usize| EntityId(10_000 + i as u64);
    let mut ships: Vec<ShipState> = (0..n).map(|_| {
        let at = loop { let v = DVec3::new(r(), r(), r()); if v.length() < 1.0 { break v * 5000.0 } };
        let pose = Pose { frame: FrameId::Body(tl_world::body::CORRIN), pos: DVec3::new(0.0, 30_000.0, -60_000.0) + at, rot: DQuat::IDENTITY };
        let mut s = ShipState::new(pose, &specs["tern"]);
        s.vel.linear = DVec3::new(r(), r(), r()) * 100.0;
        s
    }).collect();
    for i in 0..n { assert!(c.add(id(i), "x", "tern", None)); }
    let (mut ms, mut fired, mut hit, mut other, mut bytes) = (vec![], 0, 0, 0, 0);
    let mut kinds: HashMap<String, (usize, usize)> = HashMap::new();
    let ticks = 150; let mut renewed = 0; let mut sum = 0xcbf29ce484222325u64;
    for t in 0..ticks {
        for s in &mut ships { s.pose.pos += s.vel.linear * TICK_DT; }
        let all: Vec<_> = ships.iter().map(|s| (s.pose.pos, s.vel.linear)).collect();
        for (i, s) in ships.iter_mut().enumerate() {
            let near = all.iter().enumerate().filter(|(j, _)| *j != i).min_by(|a, b| a.1.0.distance_squared(s.pose.pos).total_cmp(&b.1.0.distance_squared(s.pose.pos)));
            let (p, v) = *near.unwrap().1;
            let gap = p - s.pose.pos;
            let lead = gap + (v - s.vel.linear) * gap.length() / 1100.0;
            s.pose.rot = DQuat::from_rotation_arc(DVec3::NEG_Z, lead.normalize());
            c.control(id(i), who(i), &PilotInput { aim: DVec3::NEG_Z, trigger: shoot as u8, seen: 4, ..Default::default() });
            c.control(id(i), EntityId(20_000 + i as u64), &PilotInput { aim: DVec3::NEG_Z, trigger: shoot as u8, seen: 6, ..Default::default() });
        }
        let now: Vec<_> = ships.iter().enumerate().map(|(i, s)| ShipNow { id: id(i), model: "tern", name: "x", state: s, docked: false, dark: 0.0, open: Some(&|_, _| true), air: None }).collect();
        let people: Vec<_> = (0..n).flat_map(|i| [(who(i), "seat_pilot"), (EntityId(20_000 + i as u64), "seat_copilot")].map(|(w, seat)| Aboard { who: w, ship: id(i), at: DVec3::new(0.0, 2.0, -17.0), seat: Some(seat), able: true })).collect();
        let mut next = 1_000_000;
        let t0 = Instant::now();
        c.step(&world, &AllDoors::default(), Tick(1000 + t), &now, &people, &mut || { next += 1; EntityId(next) });
        if t == 0 { for i in 0..n { c.ask(id(i), who(i), Ask::Order(tl_systems::Order::Preset(tl_systems::Preset::Fight))).unwrap(); } }
        ms.push(t0.elapsed().as_secs_f64() * 1000.0);
        for (to, tell) in c.take_out() {
            let e = encode(&tell); let b = e.len(); for x in e { sum = (sum ^ x as u64).wrapping_mul(0x100000001b3); }
            match tell { Tell::Fired(_) => fired += 1, Tell::Hit { .. } => hit += 1, _ => other += 1 }
            let name = format!("{:?}", tell).split(|c: char| !c.is_alphanumeric()).next().unwrap().to_string() + match to { To::Crew(_) => " crew", To::Seers(_) => " all" };
            let k = kinds.entry(name).or_default(); k.0 += 1; k.1 += b;
            if matches!(to, To::Seers(_)) { bytes += b; }
        }
        c.take_happened();
        for i in 0..n { let s = c.systems(id(i)).unwrap(); if s.0.status(s.1) != tl_systems::Status::Working { renewed += 1; c.renew(id(i)); } }
    }
    ms.sort_by(f64::total_cmp);
    let secs = ticks as f64 / 30.0;
    println!("{n} ships: mean {:.2} ms middle {:.2} 99% {:.2} worst {:.2}; a second: {:.0} fired {:.0} hit {:.0} other; to everybody {:.0} kbit/s each",
        ms.iter().sum::<f64>() / ms.len() as f64, ms[ms.len()/2], ms[ms.len()*99/100], ms[ms.len()-1], fired as f64 / secs, hit as f64 / secs, other as f64 / secs, bytes as f64 * 8.0 / 1000.0 / secs);
    println!("  renewed {renewed}, everything said {sum:016x}"); for (k, (n, b)) in kinds { println!("  {k}: {:.0}/s, {:.0} bytes each", n as f64 / secs, b as f64 / n as f64); }
}
