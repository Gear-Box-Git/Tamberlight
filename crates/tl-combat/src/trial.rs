//! Whole fights between computer-run crews of equal skill, under the rules of the game itself, to see
//! what a ship is worth with so many people aboard. Only tests and tools use this.

use crate::{raiders::Kind, Combat, RaiderData};
use glam::{DQuat, DVec3};
use std::collections::HashMap;
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::ShipSpec;
use tl_sim::AllDoors;
use tl_world::World;

/// Open space, a long way from anything.
const FIELD: DVec3 = DVec3::new(1.0e8, 2.0e7, 5.0e7);
const LONGEST: f64 = 420.0;

/// `model` with `crew` aboard against `worth` of the `yardstick` with one each: 2.4 is two of them
/// and one with four tenths of a ship's guns and hull. `Some(true)` if it wins, `None` for a draw.
pub fn duel(flights: &HashMap<String, ShipSpec>, model: &str, crew: usize, yardstick: &str, worth: f64, seed: u64) -> Option<bool> {
    let world = World::tamber();
    let mut c = Combat::new(flights.clone(), RaiderData::builtin(), seed);
    let mut next = 0;
    let mut id = || {
        next += 1;
        EntityId(next)
    };
    let mut place = |c: &mut Combat, model: &str, crew: usize, at: DVec3, turned: bool| {
        let scatter = c.dice.way() * 60.0;
        let rot = if turned { DQuat::from_rotation_y(std::f64::consts::PI) } else { DQuat::IDENTITY };
        let at = Pose { frame: FrameId::System, pos: FIELD + at + scatter, rot };
        c.npc_ship(&world, Kind::trial(model, crew), "Trial", &at, Velocity::default(), &mut id).expect("a ship by that name")
    };
    let us = place(&mut c, model, crew, DVec3::Z * 1_200.0, false);
    c.ships.get_mut(&us).and_then(|h| h.npc.as_mut()).expect("just made").guard = true;
    let (mut them, mut left) = (Vec::new(), worth);
    while left > 0.02 {
        let foe = place(&mut c, yardstick, 1, DVec3::new((them.len() as f64 - 1.0) * 120.0, 0.0, -1_200.0), true);
        c.ships.get_mut(&foe).expect("just made").worth = left.min(1.0);
        them.push(foe);
        left -= 1.0;
    }
    for tick in 1..(LONGEST / TICK_DT) as u64 {
        c.step(&world, &AllDoors::default(), Tick(tick), &[], &[], &mut id);
        c.take_out();
        c.take_happened();
        let out = |c: &Combat, i: &EntityId| c.ships.get(i).and_then(|h| h.npc.as_ref()).is_none_or(|n| n.beaten);
        match (out(&c, &us), them.iter().all(|i| out(&c, i))) {
            (false, false) => {}
            (true, true) => return None,
            (lost, _) => return Some(!lost),
        }
    }
    None
}

/// The share of `fights` won, a draw counting half, on every core.
pub fn wins(flights: &HashMap<String, ShipSpec>, model: &str, crew: usize, yardstick: &str, worth: f64, fights: u64) -> f64 {
    let cores = std::thread::available_parallelism().map_or(2, |n| n.get() as u64);
    let score = |i: u64| duel(flights, model, crew, yardstick, worth, 900 + i * 7919).map_or(0.5, f64::from);
    std::thread::scope(|s| {
        let score = &score;
        let jobs: Vec<_> = (0..cores).map(|c| s.spawn(move || (c..fights).step_by(cores as usize).map(score).sum::<f64>())).collect();
        jobs.into_iter().map(|j| j.join().expect("a fight")).sum::<f64>() / fights as f64
    })
}

/// How many of the yardstick make an even fight.
pub fn strength(flights: &HashMap<String, ShipSpec>, model: &str, crew: usize, yardstick: &str, fights: u64) -> f64 {
    let (mut low, mut high) = (0.05, 1.0);
    while high < 40.0 && wins(flights, model, crew, yardstick, high, fights) > 0.5 {
        (low, high) = (high, high * 2.0);
    }
    for _ in 0..6 {
        let mid = (low + high) / 2.0;
        if wins(flights, model, crew, yardstick, mid, fights) > 0.5 { low = mid } else { high = mid }
    }
    (low + high) / 2.0
}
