//! Flies simulated battles with the real flight model. Used by `tests/battles.rs` and
//! `examples/tournament.rs`; only tests may use tl-flight here, never the crate itself.

use glam::{DVec3, DQuat};
use std::{collections::HashMap, sync::OnceLock};
use tl_core::{
    ship::{Assists, PilotInput},
    FrameId, Pose, TICK_DT,
};
use tl_flight::{Env, ShipSpec, ShipState};
use tl_systems::{arena::*, Condition, SystemsSpec};

fn specs() -> &'static HashMap<String, ShipSpec> {
    static SPECS: OnceLock<HashMap<String, ShipSpec>> = OnceLock::new();
    SPECS.get_or_init(|| {
        let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
        let files = std::fs::read_dir(dir).unwrap().map(|f| f.unwrap().path());
        let ships = files.filter(|p| p.extension().is_some_and(|e| e == "ron"));
        ships
            .map(|p| ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())
            .map(|s| (s.name.clone(), s))
            .collect()
    })
}

/// What each working ship is worth in one-seat Stoats with every seat filled. Our own figures: less
/// than an Ostrell warship of its size, and more for a bigger ship.
#[allow(dead_code)]
pub const FULL_CREW: [(&str, f64); 19] = [
    ("arc_44", 0.4),
    ("linnet", 0.45),
    ("fry", 0.5),
    ("pick", 0.5),
    ("stray", 0.5),
    ("wren", 0.5),
    ("tern", 0.7),
    ("conger", 1.1),
    ("magpie", 1.1),
    ("evensong", 1.2),
    ("relay", 1.2),
    ("drudge", 1.3),
    ("meridian", 1.6),
    ("gannet", 2.0),
    ("commons", 3.0),
    ("nocturne", 3.0),
    ("shoal", 3.5),
    ("slow_lorry", 4.0),
    ("patience", 15.0),
];

/// Open space, no weight, no air.
#[derive(Default)]
pub struct RealFlight(Vec<(&'static ShipSpec, ShipState)>);

impl Flight for RealFlight {
    fn join(&mut self, name: &str, start: Motion) {
        let spec = &specs()[name];
        let mut s = ShipState::new(Pose { frame: FrameId::System, pos: start.pos, rot: start.rot }, spec);
        s.vel.linear = start.vel;
        s.visible.gear = 0.0;
        self.0.push((spec, s));
    }

    fn fly(&mut self, ship: usize, want: Option<Want>, c: &Condition) -> Motion {
        let (spec, s) = &mut self.0[ship];
        s.condition = tl_flight::Condition {
            main: c.main,
            lift: c.lift,
            thrusters: c.thrusters,
            drive_ready: c.drive_ready,
            side_drag: c.side_drag,
            tiles_lost: c.tiles_lost,
            fuel_leak: c.fuel_leak,
            fuel_use: c.fuel_use,
            trim: c.trim,
        };
        s.faults.engines_dead = c.engines_dead;
        s.faults.flap_jam = c.flap_jam;
        let assists = Assists { hold_velocity: false, landing: false, ..Default::default() };
        let input = want.map_or(PilotInput { assists, ..Default::default() }, |w| pilot(s, spec, &w, assists));
        let before = s.vel.linear;
        tl_flight::step(s, &input, &Env::default(), spec, TICK_DT);
        Motion { pos: s.pose.pos, vel: s.vel.linear, rot: s.pose.rot, push: (s.vel.linear - before) / TICK_DT }
    }
}

/// Keeps the nose on the target and moves with main engines and thrusters, like a person holding
/// the trigger. Only uses the controls a player has.
fn pilot(s: &ShipState, spec: &ShipSpec, w: &Want, assists: Assists) -> PilotInput {
    let (inv, mass) = (s.pose.rot.inverse(), s.mass(spec));
    let side = spec.thrusters.push / mass;
    // What six seconds of thrusters can build up, so that every ship can change its mind.
    let fast = (side.x * 6.0).clamp(15.0, 190.0);
    // Half a second to get there, engines permitting.
    let push = inv * (w.vel * fast - s.vel.linear) * 2.0;
    let main = spec.main.thrust / mass;
    let ahead = -push.z - side.z;

    let nose = (inv * w.nose).normalize_or(DVec3::NEG_Z);
    let (axis, angle) = DQuat::from_rotation_arc(DVec3::NEG_Z, nose).to_axis_angle();
    let off = axis * angle;
    // As fast as the ship can still stop in time.
    let brake = spec.thrusters.torque / (spec.gyration * spec.gyration * mass);
    let rate = off.signum() * (off.abs() * brake * 1.4).map(f64::sqrt).min(off.abs() * 4.0);
    PilotInput {
        translate: push / side,
        rotate: rate / spec.limits.turn_rate,
        throttle: ahead / main,
        boost: ahead > main * 1.5,
        assists,
        ..Default::default()
    }
}

/// Splits work over the machine's cores and adds up the answers.
pub fn sum(fights: u64, f: impl Fn(u64) -> f64 + Sync) -> f64 {
    let cores = std::thread::available_parallelism().map_or(2, |n| n.get() as u64);
    std::thread::scope(|s| {
        let f = &f;
        let jobs: Vec<_> =
            (0..cores).map(|c| s.spawn(move || (c..fights).step_by(cores as usize).map(f).sum::<f64>())).collect();
        jobs.into_iter().map(|j| j.join().unwrap()).sum()
    })
}

pub fn fight(ship: &SystemsSpec, crew: usize, worth: f64, seed: u64) -> Outcome {
    static SOLO: OnceLock<SystemsSpec> = OnceLock::new();
    duel(Box::<RealFlight>::default(), ship, crew, SOLO.get_or_init(SystemsSpec::stoat), worth, seed)
}

/// Share of `fights` won against that many one-seaters, a draw counting half.
pub fn wins(ship: &SystemsSpec, crew: usize, worth: f64, fights: u64) -> f64 {
    let score = |i| match fight(ship, crew, worth, 900 + i * 7919).winner {
        Some(0) => 1.0,
        None => 0.5,
        _ => 0.0,
    };
    sum(fights, score) / fights as f64
}

/// How many one-seaters make an even fight with this ship and crew.
#[allow(dead_code)]
pub fn strength(ship: &SystemsSpec, crew: usize, fights: u64) -> f64 {
    let (mut low, mut high) = (0.05, 1.0);
    while high < 40.0 && wins(ship, crew, high, fights) > 0.5 {
        (low, high) = (high, high * 2.0);
    }
    for _ in 0..6 {
        let mid = (low + high) / 2.0;
        if wins(ship, crew, mid, fights) > 0.5 { low = mid } else { high = mid }
    }
    (low + high) / 2.0
}
