//! "Land for me" into the hangars on the ground at Vantry, which are entered through their roofs.

use glam::{DQuat, DVec3};
use tl_core::{ship::{FlightMode, PilotInput}, FrameId, Pose, Tick, Velocity};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::{cabin::ship_spec, fits, pad_list, pad_target, room_round, scene, step_ship, AllDoors, Other};
use tl_world::{body, World};

const PORT: u16 = body::VANTRY;
/// Every ship that any of them takes.
const SHIPS: [&str; 14] = ["stray", "pick", "wren", "linnet", "fry", "stoat", "arc_44", "tern", "relay", "conger", "mastiff", "magpie", "drudge", "evensong"];

/// The pads in hangars, by place in the list of all pads, each with its building.
fn bays() -> Vec<(u16, usize)> {
    pad_list(PORT).iter().enumerate().filter_map(|(i, p)| Some((i as u16, p.bay?))).collect()
}

/// A ship at a place in a pad's own axes, turned and about to land on it.
fn coming(world: &World, pad: u16, spec: &ShipSpec, at: DVec3, turn: f64) -> ShipState {
    let to = pad_target(world, PORT, pad).unwrap();
    let frame = world.anchor(PORT).map_or(FrameId::Body(PORT), |a| a.frame);
    let frame = if matches!(frame, FrameId::Body(_)) { frame } else { FrameId::Body(PORT) };
    let rot = to.attitude();
    let mut s = ShipState::new(Pose { frame, pos: to.pos + rot * at, rot: rot * DQuat::from_rotation_y(turn) }, spec);
    s.visible.mode = FlightMode::Air;
    s.landing = Some(to);
    s
}

fn autopilot() -> PilotInput {
    let mut input = PilotInput { mode: FlightMode::Air, lift_engines: true, ..Default::default() };
    input.assists.autoland = true;
    input
}

/// Metres from its pad to its feet, up.
fn feet(s: &ShipState, spec: &ShipSpec) -> f64 {
    let pad = s.landing.unwrap();
    (s.pose.pos - pad.pos).dot(pad.up) - spec.standing_height()
}

fn down(s: &ShipState) -> bool {
    s.on_ground() && s.vel.linear.length() < 0.05
}

fn roof(doors: &mut AllDoors, bay: usize, open: bool) {
    doors.0[bay].put(&scene()[bay].place, "door_main_1", open);
}

/// What is wrong with how it stands, if anything.
fn amiss(s: &ShipState, spec: &ShipSpec) -> Option<String> {
    let pad = s.landing.unwrap();
    let off = (s.pose.pos - pad.pos).reject_from_normalized(pad.up).length();
    let well = down(s) && off < 1.5 && feet(s, spec).abs() < 1.0 && s.hull > 0.999 && s.pose.forward().dot(pad.heading) > 0.99;
    (!well).then(|| format!("down {}, {off:.1} m off, feet {:.1} m up, hull {:.3}", down(s), feet(s, spec), s.hull))
}

#[test]
fn every_ship_that_fits_lands_in_every_bay_by_itself() {
    let world = World::tamber();
    let bays = bays();
    assert_eq!(bays.len(), 18);
    let starts = [DVec3::new(0.0, 400.0, -1_500.0), DVec3::new(150.0, 300.0, 900.0), DVec3::new(-15.0, 60.0, 10.0), DVec3::new(2.0, 2_500.0, 0.0), DVec3::new(-4_000.0, 900.0, 3_000.0)];
    let runs: Vec<_> = bays.iter().flat_map(|b| SHIPS.iter().map(move |m| (*b, *m))).filter(|((pad, _), m)| fits(PORT, *pad, ship_spec(m).unwrap())).collect();
    assert!(runs.len() > 12 * 7 + 6 * 7);
    let bad: Vec<String> = std::thread::scope(|all| {
        let (world, runs) = (&world, &runs);
        let parts: Vec<_> = (0..4).map(|part| all.spawn(move || {
            let mut bad = Vec::new();
            for (n, ((pad, bay), model)) in runs.iter().enumerate().skip(part).step_by(4) {
                let spec = ship_spec(model).unwrap();
                let mut doors = AllDoors::default();
                roof(&mut doors, *bay, true);
                let mut s = coming(world, *pad, spec, starts[n % starts.len()], n as f64 * 1.3);
                let (mut t, mut least) = (0, f64::INFINITY);
                while !down(&s) && t < 30 * 400 {
                    t += 1;
                    step_ship(&mut s, &autopilot(), spec, world, &doors, Tick(t));
                    // On the way down between the walls, before it is near the floor.
                    if t % 5 == 0 && feet(&s, spec) > 3.0 {
                        least = least.min(room_round(world, &doors, &s.pose, spec, 20.0, Tick(t)));
                    }
                }
                if let Some(what) = amiss(&s, spec).or_else(|| (least < 0.5).then(|| format!("{least:.1} m from a wall"))) {
                    bad.push(format!("{model} into {} from {}: {what}, after {} s", pad + 1, starts[n % starts.len()], t / 30));
                }
            }
            bad
        })).collect();
        parts.into_iter().flat_map(|p| p.join().unwrap()).collect()
    });
    assert!(bad.is_empty(), "{} of {}\n{}", bad.len(), runs.len(), bad.join("\n"));
}

/// It hangs over the bay while the roof is shut, or while another ship is in there, and comes down after.
#[test]
fn a_shut_roof_and_a_taken_bay_are_waited_for() {
    let world = World::tamber();
    let bays = bays();
    let small = *bays.iter().rfind(|b| !fits(PORT, b.0, ship_spec("tern").unwrap())).unwrap();
    for ((pad, bay), model, other) in [(bays[0], "tern", "wren"), (small, "wren", "stray")] {
        let (spec, parked) = (ship_spec(model).unwrap(), ship_spec(other).unwrap());
        for taken in [false, true] {
            for from in [DVec3::new(0.0, 300.0, -700.0), DVec3::new(1.0, 1_800.0, 0.0)] {
                let what = format!("{model}, bay {}, {} from {from}", pad + 1, if taken { "taken" } else { "shut" });
                let mut doors = AllDoors::default();
                roof(&mut doors, bay, taken);
                let mut s = coming(&world, pad, spec, from, 1.0);
                // Not in the middle of its pad.
                let there = coming(&world, pad, parked, DVec3::new(2.0, parked.standing_height(), 3.0), 0.0);
                let other = Other { pose: there.pose, vel: Velocity::default(), spec: parked };
                let top = doors.get(bay).unwrap().0.place.colliders.iter().map(|c| c.at.y + c.half.y).fold(0.0, f64::max).min(17.0);
                let mut t = 0;
                let mut fly = |s: &mut ShipState, doors: &AllDoors| {
                    t += 1;
                    step_ship(s, &autopilot(), spec, &world, doors, Tick(t));
                };
                for _ in 0..30 * 150 {
                    doors.2 = if taken { vec![other.clone(), Other { pose: s.pose, vel: s.vel, spec }] } else { Vec::new() };
                    fly(&mut s, &doors);
                    assert!(feet(&s, spec) > top, "{what}: feet {:.1} m up, the roof is at {top:.1}", feet(&s, spec));
                }
                assert!(feet(&s, spec) < 80.0 && s.vel.linear.length() < 2.0, "{what}: waits {:.0} m up at {:.1} m/s", feet(&s, spec), s.vel.linear.length());
                doors.2.clear();
                roof(&mut doors, bay, true);
                (0..30 * 90).any(|_| {
                    fly(&mut s, &doors);
                    down(&s)
                });
                assert_eq!(amiss(&s, spec), None, "{what}: after that");
            }
        }
    }
}
