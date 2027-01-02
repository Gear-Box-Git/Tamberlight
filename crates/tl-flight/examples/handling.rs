//! Measures how every ship handles, as tables: `cargo run --release -p tl-flight --example handling`.
//! `SHIP=tern` measures one. What it prints are figures, not how flying feels.

#[path = "../tests/common/mod.rs"]
mod common;
use common::*;
use glam::{DQuat, DVec3};
use tl_core::{ship::*, FrameId, Pose, Tick, TICK_DT};
use tl_flight::*;
use tl_world::{body, World};

/// Air and weight near the ground of a moon, flat and the same everywhere, without wind.
fn sea(id: u16) -> Env {
    let world = World::tamber();
    let r = world.body(id).unwrap().radius;
    let env = world.calm(&Pose { frame: FrameId::Body(id), pos: DVec3::Y * (r + 200.0), rot: DQuat::IDENTITY }, Tick(0));
    Env { gravity: DVec3::NEG_Y * env.gravity.length(), frame_spin: DVec3::ZERO, rest: DVec3::ZERO, wind: DVec3::ZERO, ..env }
}

fn flying(spec: &ShipSpec, load: Load, speed: f64) -> ShipState {
    let mut s = above(spec, 0.0, speed, 0.0);
    s.pose.pos = DVec3::ZERO;
    s.pose.frame = FrameId::System;
    s.cargo = load;
    s
}

fn go(s: &mut ShipState, spec: &ShipSpec, env: &Env, seconds: f64, mut pilot: impl FnMut(&ShipState) -> PilotInput) {
    for _ in 0..(seconds / TICK_DT) as u32 {
        let i = pilot(s);
        step(s, &i, env, spec, TICK_DT);
    }
}

fn stall(spec: &ShipSpec, env: &Env, load: f64) -> f64 {
    let w = spec.wing.as_ref().unwrap();
    let mass = spec.dry_mass + spec.fuel_capacity * 0.7 + load;
    let cl = w.lift_zero + w.lift_slope * w.stall * 0.88;
    (2.0 * mass * env.gravity.length() / (env.air_density * w.area * cl)).sqrt()
}

fn row(file: &str, spec: &ShipSpec, moons: &[Env; 3]) -> String {
    let full = Load { mass: spec.cargo_capacity, at: DVec3::ZERO };
    let aft = Load { at: DVec3::Z * spec.size.x * 0.05, ..full };
    let m = spec.dry_mass + spec.fuel_capacity;
    let g = |f: f64, mass: f64| f / mass / 9.81;
    let l = spec.lift.as_ref().unwrap();
    let mut out = format!("{file:11} main {:4.1}/{:4.1}g", g(spec.main.thrust, m), g(spec.main.thrust, m + full.mass));
    for e in moons {
        out += &format!(" lift/w {:4.1}", l.engine.thrust / ((m + full.mass) * e.gravity.length()));
    }
    let hover = moons[0].gravity.length() * (m + full.mass) / l.engine.exhaust;
    out += &format!(" hover {:4.0}s", spec.fuel_capacity / hover);
    if spec.wing.is_some() {
        for e in moons {
            out += &format!(" stall {:3.0}/{:3.0}", stall(spec, e, 0.0), stall(spec, e, full.mass));
        }
        let roll = |jam: Option<f64>, load: Load, e: &Env, v: f64, a: Assists| {
            let mut s = flying(spec, load, v);
            s.faults.flap_jam[0] = jam;
            go(&mut s, spec, e, 4.0, |_| PilotInput { assists: a, throttle: 0.15, ..air() });
            (s.vel.angular.dot(s.pose.forward()).to_degrees(), s.telemetry.attack.to_degrees())
        };
        let v = stall(spec, &moons[0], full.mass) * 1.6;
        let (on, off) = (Assists::default(), no_help());
        out += &format!(" jam roll {:5.1}/{:5.1}d/s", roll(Some(0.2), Load::default(), &moons[0], v, on).0, roll(Some(0.2), Load::default(), &moons[0], v, off).0);
        out += &format!(" aoa mid/aft {:4.1}/{:4.1} noassist {:4.1}/{:4.1}", roll(None, full, &moons[0], v, on).1, roll(None, aft, &moons[0], v, on).1, roll(None, full, &moons[0], v, off).1, roll(None, aft, &moons[0], v, off).1);
    }
    let bite = |load: Load| {
        let mut s = flying(spec, load, 0.0);
        s.visible.mode = FlightMode::Work;
        let mut t = 0.0;
        while s.vel.angular.length() < spec.limits.turn_rate.y * 0.9 && t < 30.0 {
            go(&mut s, spec, &Env::default(), TICK_DT * 1.5, |_| PilotInput { rotate: DVec3::Y, ..Default::default() });
            t += TICK_DT;
        }
        t
    };
    out += &format!(" yaw bite {:.2}/{:.2}/{:.2}s", bite(Load::default()), bite(full), bite(aft));
    let gust = |e: &Env| {
        let mut s = flying(spec, Load::default(), 0.0);
        go(&mut s, spec, &Env { wind: DVec3::X * 18.0, ..*e }, 2.0, |_| PilotInput { lift_engines: true, assists: no_help(), ..air() });
        s.vel.linear.x
    };
    out += &format!(" gust {:.2} {:.2} {:.2}", gust(&moons[0]), gust(&moons[1]), gust(&moons[2]));
    let mut s = flying(spec, full, 100.0);
    let mut t = 0.0;
    while s.vel.linear.z < -1.0 && t < 300.0 {
        go(&mut s, spec, &moons[2], 0.5, |_| PilotInput { translate: DVec3::Z, lift_engines: true, ..air() });
        t += 0.5;
    }
    out += &format!(" Hale stop from 100 {t:.0}s");
    out
}

fn main() {
    let moons = [body::ORU, body::SILL, body::HALE].map(sea);
    for (n, e) in ["Oru", "Sill", "Hale"].iter().zip(&moons) {
        println!("{n}: g {:.2} air {:.3} kg/m3, {:.0} K, sound {:.0}", e.gravity.length(), e.air_density, e.temperature, e.sound_speed());
    }
    let only = std::env::var("SHIP").ok();
    let mut files: Vec<_> = std::fs::read_dir(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships")).unwrap()
        .filter_map(|f| { let p = f.unwrap().path(); (p.extension()? == "ron").then_some(p) }).collect();
    files.sort();
    std::thread::scope(|sc| {
        let runs: Vec<_> = files.iter().filter_map(|p| {
            let name = p.file_stem()?.to_str()?;
            if only.as_deref().is_some_and(|o| o != name) { return None; }
            let spec = ShipSpec::from_ron(&std::fs::read_to_string(p).unwrap()).unwrap();
            let moons = &moons;
            Some(sc.spawn(move || row(name, &spec, moons)))
        }).collect();
        for r in runs { println!("{}", r.join().unwrap()); }
    });
}
