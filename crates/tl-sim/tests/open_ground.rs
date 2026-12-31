//! People and ships on natural ground, away from every building.

use glam::{DQuat, DVec3};
use std::f64::consts::TAU;
use tl_core::msg::FootInput;
use tl_core::ship::{FlightMode, PilotInput};
use tl_core::{FrameId, Pose, Tick, TICK_DT};
use tl_flight::{ShipSpec, ShipState};
use tl_foot::FootState;
use tl_sim::{step_person, step_ship, AllDoors, Around};
use tl_world::{body, World};

/// The same numbers every run.
struct Dice(u64);
impl Dice {
    fn roll(&mut self) -> f64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 33) as f64 / (1u64 << 31) as f64
    }
    fn way(&mut self) -> DVec3 {
        let (y, a) = (self.roll() * 2.0 - 1.0, self.roll() * TAU);
        let r = (1.0 - y * y).sqrt();
        DVec3::new(r * a.cos(), y, r * a.sin())
    }
}

/// How far feet are above the ground, and how level that is.
fn above(world: &World, moon: u16, pos: DVec3) -> (f64, f64) {
    let (h, n) = world.surface(moon, pos).unwrap();
    (pos.length() - world.body(moon).unwrap().radius - h, n.dot(pos.normalize()))
}

/// A spot at least this steep (cosine at most `level`), or anywhere.
fn spot(world: &World, moon: u16, dice: &mut Dice, level: f64) -> DVec3 {
    let r = world.body(moon).unwrap().radius;
    loop {
        let dir = dice.way();
        let (h, n) = world.surface(moon, dir).unwrap();
        if n.dot(dir) <= level {
            return dir * (r + h + 0.02);
        }
    }
}

/// Wanders about for a minute and a half, now and then jumping.
fn walk(world: &World, moon: u16, seed: u64, level: f64) -> Result<(), String> {
    let mut dice = Dice(seed * 7919 + 13);
    let doors = AllDoors::default();
    let start = spot(world, moon, &mut dice, level);
    let mut me = FootState::new(FrameId::Body(moon), start, start.normalize(), 0.0);
    let mut input = FootInput::default();
    let (mut still, mut from) = (0, start);
    for t in 0..(90.0 / TICK_DT) as u64 {
        if t % 120 == 0 {
            input = FootInput { move_dir: DVec3::NEG_Z, yaw: dice.roll() * TAU, run: dice.roll() < 0.6, ..Default::default() };
        }
        input.jump = t % 120 > 60 && dice.roll() < 0.02;
        step_person(&mut me, &input, &Around { world, doors: &doors, ships: Vec::new(), crates: vec![], tick: Tick(t) });
        let (h, level) = above(world, moon, me.pos);
        let up = me.vel.dot(me.pos.normalize());
        // Feet may dip for one tick where flat meets steep.
        if !(h > -0.25 && up < 7.0) {
            return Err(format!("feet {h:.2} m over ground of slope {level:.2}, rising at {up:.1} m/s, at tick {t} from {start:.0}"));
        }
        if t % 120 == 119 {
            still = if me.pos.distance(from) < 1.0 { still + 1 } else { 0 };
            from = me.pos;
            if still > 3 {
                return Err(format!("stuck on slope {level:.2} at tick {t} from {start:.0}"));
            }
        }
    }
    Ok(())
}

#[test]
fn people_walk_anywhere_without_sinking_sticking_or_flying_off() {
    let world = World::tamber();
    std::thread::scope(|s| {
        for moon in [body::ORU, body::SILL, body::HALE] {
            let world = &world;
            s.spawn(move || {
                // Anywhere, and starting on slopes and on cliffs.
                for (level, k) in [1.0, 0.8, 0.55].into_iter().flat_map(|l| (1..=8).map(move |k| (l, k))) {
                    walk(world, moon, k, level).unwrap_or_else(|e| panic!("moon {moon}: {e}"));
                }
            });
        }
    });
}

/// How a ship stands: her lowest and highest foot over the ground, metres.
#[derive(Debug)]
#[allow(dead_code)]
struct Stand {
    lean: f64,
    lowest: f64,
    highest: f64,
    hull: f64,
    speed: f64,
    down: bool,
}

/// Lowers a Tern on to wild ground and tells how she stands.
fn set_down(world: &World, moon: u16, seed: u64, low: f64, high: f64) -> Stand {
    let mut dice = Dice(seed * 104_729 + 5);
    let spec = ShipSpec::tern();
    let r = world.body(moon).unwrap().radius;
    let (dir, lean) = (0..100_000).find_map(|_| {
        let dir = dice.way();
        let lean = |dir: DVec3| world.surface(moon, dir).unwrap().1.dot(dir).min(1.0).acos().to_degrees();
        // No pilot sets down with a foot over the edge of a cliff, so look at the land all round.
        let side = dir.any_orthonormal_vector();
        let clear = |k: u32| {
            let way = DQuat::from_axis_angle(dir, f64::from(k % 12) / 12.0 * TAU) * side;
            lean((dir * r + way * f64::from(k / 12 + 1) * 6.0).normalize()) < high + 17.0
        };
        let middle = lean(dir);
        (middle >= low && middle < high && (0..36).all(clear)).then_some((dir, middle))
    }).unwrap();
    let h = world.surface(moon, dir).unwrap().0;
    let rot = DQuat::from_rotation_arc(DVec3::Y, dir) * DQuat::from_rotation_y(dice.roll() * TAU);
    let mut s = ShipState::new(Pose { frame: FrameId::Body(moon), pos: dir * (r + h + 12.0), rot }, &spec);
    s.vel.linear = -dir * 1.5;
    s.visible.gear = 1.0;
    let mut input = PilotInput { gear_down: true, mode: FlightMode::Air, lift_engines: true, translate: DVec3::NEG_Y * 0.15, ..Default::default() };
    s.visible.mode = input.mode;
    let doors = AllDoors::default();
    for t in 0..30 * 40 {
        // The pilot shuts the lift engines off once a foot is down.
        input.lift_engines &= s.telemetry.feet_down == 0;
        step_ship(&mut s, &input, &spec, world, &doors, Tick(t));
    }
    let gaps: Vec<f64> = spec.gear.feet.iter().map(|f| above(world, moon, s.pose.pos + s.pose.rot * *f).0).collect();
    let (lo, hi) = gaps.iter().fold((f64::MAX, f64::MIN), |(a, b), g| (a.min(*g), b.max(*g)));
    Stand { lean, lowest: lo, highest: hi, hull: s.hull, speed: s.vel.linear.length(), down: s.on_ground() }
}

/// The land under each foot counts, not only the triangle under her middle, which left feet up to
/// two metres deep or three in the air.
#[test]
fn ships_stand_with_every_foot_on_uneven_ground() {
    let world = World::tamber();
    for moon in [body::ORU, body::SILL, body::HALE] {
        for k in 0..16 {
            let s = set_down(&world, moon, k, if k < 6 { 0.0 } else { 3.0 }, 8.0);
            assert!(s.down && s.speed < 0.01 && s.hull > 0.9 && s.lowest > -0.6 && s.highest < 0.3, "moon {moon}, {k}: {s:?}");
        }
    }
}
