//! The turning rim of Corrin, for ships flown by hand.

use glam::{DQuat, DVec3};
use tl_core::{ship::{FlightMode, PilotInput}, FrameId, Pose, Tick, Velocity};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::{balls, cabin::ship_spec, place::Nearest, scene, step_ship, AllDoors};
use tl_world::{body, World};

fn at(pos: DVec3, turn: f64) -> Pose {
    Pose { frame: FrameId::Body(body::CORRIN), pos, rot: DQuat::from_rotation_y(turn) }
}

/// Metres between a ship's hull and the wheel, less than 0 inside it.
fn room_round(world: &World, ship: &Pose, spec: &ShipSpec, tick: Tick) -> f64 {
    let wheel = scene().iter().find(|b| b.name == "corrin_rim").unwrap();
    let here = world.change_frame(ship, &Velocity::default(), wheel.pose.frame, tick).unwrap().0;
    let gap = |(at, r): &(DVec3, f64)| {
        let p = here.pos + here.rot * *at;
        let near = wheel.place.colliders.iter().filter(|c| c.at.distance(p) < c.half.length() + r + 50.0);
        near.map(|c| match c.nearest(p) { Nearest::Outside(q) => q.distance(p), Nearest::Inside { depth, .. } => -depth }).fold(50.0, f64::min) - r
    };
    balls(spec).iter().map(gap).fold(f64::INFINITY, f64::min)
}

/// Nobody gets through it, whichever way they come and however fast, or ends up inside it.
#[test]
fn nobody_flies_through_the_rim() {
    let world = World::tamber();
    let doors = AllDoors::default();
    let mut bad = Vec::new();
    for n in 0..48 {
        let model = ["tern", "arc_44", "gannet", "pick"][n % 4];
        let spec = ship_spec(model).unwrap();
        let turn = n as f64 * 0.9;
        let out = DQuat::from_rotation_y(turn) * DVec3::X;
        // From outside it, from above it, and aslant.
        let way = [-out, DVec3::NEG_Y, (out * -0.6 - DVec3::Y * 0.8).normalize()][n % 3];
        let speed = [8.0, 40.0, 150.0, 400.0][n / 3 % 4];
        let middle = out * 217.0;
        let mut s = ShipState::new(at(middle - way * 120.0, turn), spec);
        s.vel.linear = way * speed;
        let mut input = PilotInput { mode: FlightMode::Work, ..Default::default() };
        input.assists.hold_velocity = false;
        let (mut least, mut hit) = (f64::INFINITY, false);
        for t in 1..=(240.0 / speed * 30.0) as u64 {
            let before = s.vel.linear;
            step_ship(&mut s, &input, spec, &world, &doors, Tick(t));
            hit |= before.distance(s.vel.linear) > 1.0;
            least = least.min(room_round(&world, &s.pose, spec, Tick(t)));
        }
        let past = (s.pose.pos - middle).dot(way) > 30.0 && (s.pose.pos.x.hypot(s.pose.pos.z) - 217.0).abs() < 8.0;
        if !hit || past || least < -0.3 {
            bad.push(format!("{model} at {speed} along {way:.1}: hit {hit}, past {past}, {least:.2} m, hull {:.2}", s.hull));
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

/// A ship that turns with the rim feels nothing of its speed; one that hangs still in the way of a
/// spoke is swept along by it.
#[test]
fn the_rim_takes_its_own_speed_along() {
    let world = World::tamber();
    let doors = AllDoors::default();
    let spec = ship_spec("tern").unwrap();
    let mut input = PilotInput { mode: FlightMode::Work, ..Default::default() };
    input.assists.hold_velocity = false;
    let rim = FrameId::Body(body::CORRIN_RIM);
    // Touching it from above at 1 m/s, as seen from the rim.
    let on = Pose { frame: rim, pos: DVec3::new(217.0, 18.0, 0.0), rot: DQuat::IDENTITY };
    let (pose, vel) = world.change_frame(&on, &Velocity { linear: DVec3::NEG_Y, ..Default::default() }, FrameId::Body(body::CORRIN), Tick(0)).unwrap();
    let mut s = ShipState::new(pose, spec);
    s.vel = vel;
    (1..90).for_each(|t| step_ship(&mut s, &input, spec, &world, &doors, Tick(t)));
    assert!(s.hull > 0.999, "hull {}", s.hull);

    let mut s = ShipState::new(at(DVec3::new(110.0, 0.0, 0.0) + DVec3::Z * 40.0, 0.0), spec);
    let (from, mut least) = (s.pose.pos, f64::INFINITY);
    for t in 1..30 * 12 {
        step_ship(&mut s, &input, spec, &world, &doors, Tick(t));
        least = least.min(room_round(&world, &s.pose, spec, Tick(t)));
    }
    assert!(s.pose.pos.distance(from) > 20.0 && s.hull < 0.999 && least > -0.5, "moved {:.0} m, hull {:.2}, {least:.2} m", s.pose.pos.distance(from), s.hull);
}
