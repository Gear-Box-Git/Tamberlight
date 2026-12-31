//! Ships at stations' docking ports, with outposts open.

use glam::{DQuat, DVec3};
use tl_core::{msg::FootInput, person::Stance, ship::{FlightMode, PilotInput}, EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{Dock, ShipSpec, ShipState};
use tl_foot::FootState;
use tl_sim::cabin::{cabin, CabinDoors};
use tl_sim::{coasting, dock_target, leave_seat, mated, ports, scene, seat_pose, ship_docks, step_person, step_ship, Aboard, AllDoors, Around, Port};
use tl_world::World;

const SHIP: EntityId = EntityId(1);

fn open() -> (World, &'static Port) {
    static ONCE: std::sync::Once = std::sync::Once::new();
    ONCE.call_once(|| tl_world::set_outposts(true));
    let port = ports().iter().find(|p| scene()[p.built].name == "ostrell_picket").unwrap();
    (World::current(), port)
}

/// Every flight file whose model has a door for a port.
fn ships() -> Vec<(String, ShipSpec)> {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let files = std::fs::read_dir(dir).unwrap().filter_map(|f| Some(f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron")));
    let all = files.map(|p| (p.file_stem().unwrap().to_str().unwrap().to_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap()));
    let fit: Vec<_> = all.filter(|(model, _)| !ship_docks(model).is_empty()).collect();
    assert!(!fit.is_empty());
    fit
}

fn autopilot() -> PilotInput {
    let mut input = PilotInput { mode: FlightMode::Air, gear_down: true, lift_engines: true, ..Default::default() };
    input.assists.autoland = true;
    input
}

fn at(frame: FrameId, pos: DVec3, rot: DQuat, dock: Dock, spec: &ShipSpec) -> ShipState {
    let mut s = ShipState::new(Pose { frame, pos, rot }, spec);
    s.docking = Some(dock);
    s
}

/// A ship at the port, brought in over the last three metres.
fn docked(world: &World, port: &Port, model: &str, spec: &ShipSpec) -> ShipState {
    let d = dock_target(port, spec).unwrap();
    let mut s = at(port.pose.frame, d.berth() + d.out * 3.0, d.attitude(), d, spec);
    (0..30 * 60).for_each(|t| step_ship(&mut s, &autopilot(), spec, world, &AllDoors::default(), Tick(t)));
    assert!(s.held, "{model} never got there");
    s
}

#[test]
fn every_ship_with_a_dock_gets_there_from_all_sides_without_touching() {
    let (world, port) = open();
    for (model, spec) in ships() {
        let d = dock_target(port, &spec).unwrap_or_else(|| panic!("{model} has docks but its flight file has no target"));
        let side = d.out.cross(d.up);
        let starts = [
            ("ahead", d.out * 400.0, DQuat::IDENTITY),
            ("far ahead", d.out * 1_900.0 + side * 700.0, DQuat::from_rotation_y(2.0)),
            ("beside", side * 250.0, DQuat::from_rotation_y(1.0)),
            ("the other side", side * -250.0 + d.up * 40.0, DQuat::from_rotation_x(2.5)),
            ("above", d.up * 300.0, DQuat::from_rotation_z(1.0)),
            ("behind", d.out * -300.0, DQuat::from_rotation_y(3.0)),
            ("far behind", d.out * -1_800.0 + d.up * 5.0, DQuat::IDENTITY),
            // As close as she fits whichever way she lies: a long ship reaches further than the Tern.
            ("close beside the arm", d.out * -d.port.length() * 0.3 + side * (40.0 + spec.size.max_element()), d.attitude()),
        ];
        for (name, off, rot) in starts {
            let mut s = at(port.pose.frame, d.port + off, rot, d, &spec);
            let (hull, mut fastest) = (s.hull, 0.0f64);
            let mut t = 0;
            while !s.held {
                let (before, gap) = (s.clone(), d.off(&s.pose).0);
                step_ship(&mut s, &autopilot(), &spec, &world, &AllDoors::default(), Tick(t));
                // Walls push a ship out of them, which her speed does not account for.
                let slid = (s.pose.pos - before.pose.pos - s.vel.linear * TICK_DT).length();
                assert!(s.held || slid < 0.02 && s.vel.linear.distance(before.vel.linear) < 1.0, "{model} from {name} hit something at {:.1}", s.pose.pos);
                if gap < 10.0 {
                    fastest = fastest.max(s.vel.linear.length());
                }
                t += 1;
                assert!(t < 30 * 1_200, "{model} from {name} is still {:?} off at {:.1}, moving {:.2}", d.off(&s.pose), s.pose.pos, s.vel.linear);
            }
            println!("{model} from {name}: {} s", t / 30);
            assert!(s.hull == hull && fastest < 1.0, "{model} from {name}: hull {}, {fastest} m/s", s.hull);
            (0..90).for_each(|i| step_ship(&mut s, &autopilot(), &spec, &world, &AllDoors::default(), Tick(t + i)));
            assert!(d.off(&s.pose).0 < 1e-6 && d.off(&s.pose).1 < 1e-6 && s.vel == Velocity::default(), "{:?}", d.off(&s.pose));
            assert_eq!(mated(&model, &s.pose).unwrap().port.door, "door_dock");
        }
    }
}

#[test]
fn a_held_ship_stays_as_it_is_until_its_pilot_pushes_off() {
    let (world, port) = open();
    let spec = ShipSpec::tern();
    let mut s = docked(&world, port, "tern", &spec);
    let there = s.clone();
    let doors = AllDoors::default();
    // Levers for things that are not thrust do nothing.
    let fiddle = PilotInput { rotate: DVec3::ONE, gear_down: false, panels_open: true, mode: FlightMode::Travel, ..autopilot() };
    (0..300).for_each(|t| step_ship(&mut s, &fiddle, &spec, &world, &doors, Tick(t)));
    assert_eq!((s.pose, s.visible.gear, s.visible.panels, s.visible.mode), (there.pose, there.visible.gear, there.visible.panels, there.visible.mode));
    assert!(s.held);

    // Straight off the port, and she does not feel the end of the arm on the way.
    let own = ship_docks("tern")[0].faces;
    let away = PilotInput { translate: -own * 0.5, mode: s.visible.mode, ..Default::default() };
    let mut last = 0.0;
    for t in 0..30 * 5 {
        step_ship(&mut s, &away, &spec, &world, &doors, Tick(t));
        let out = (s.pose.pos - there.pose.pos).dot(port.pose.forward());
        assert!(out >= last && out - last < s.vel.linear.length() * TICK_DT + 0.01, "jumped from {last} to {out}");
        last = out;
    }
    assert!(!s.held && s.docking.is_none() && last > 20.0 && s.hull == there.hull, "{last}");
}

#[test]
fn nobody_flies_through_the_arm() {
    let (world, port) = open();
    let spec = ShipSpec::tern();
    let d = dock_target(port, &spec).unwrap();
    // Uncleared, so nothing catches her: square on, and turned away. Her outline is a row of balls, so it
    // is not quite as wide everywhere as she is at the door.
    for turn in [0.0, 0.3, 1.2] {
        let mut s = at(port.pose.frame, d.port + d.out * 30.0, d.attitude() * DQuat::from_rotation_y(turn), d, &spec);
        s.docking = None;
        s.vel.linear = d.out * -4.0;
        let mut drift = PilotInput::default();
        drift.assists.hold_velocity = false;
        let mut nearest = f64::MAX;
        for t in 0..30 * 15 {
            step_ship(&mut s, &drift, &spec, &world, &AllDoors::default(), Tick(t));
            nearest = nearest.min((s.pose.pos - d.port).dot(d.out));
        }
        assert!(nearest > 2.2 && !s.held, "turned {turn}, her middle came within {nearest:.2} of the port");
    }
}

#[test]
fn a_throttle_left_open_does_not_tear_the_ship_off_again() {
    let (world, port) = open();
    let spec = ShipSpec::tern();
    let d = dock_target(port, &spec).unwrap();
    let mut s = at(port.pose.frame, d.berth() + d.out * 5.0, d.attitude(), d, &spec);
    let open = PilotInput { throttle: 1.0, ..autopilot() };
    (0..30 * 60).for_each(|t| step_ship(&mut s, &open, &spec, &world, &AllDoors::default(), Tick(t)));
    assert!(s.held);
    step_ship(&mut s, &autopilot(), &spec, &world, &AllDoors::default(), Tick(0));
    step_ship(&mut s, &open, &spec, &world, &AllDoors::default(), Tick(0));
    assert!(!s.held, "but opening it afterwards leaves");
}

#[test]
fn a_dropped_connection_leaves_her_still_and_unhurt() {
    let (world, port) = open();
    let spec = ShipSpec::tern();
    let d = dock_target(port, &spec).unwrap();
    for by_hand in [false, true] {
        let mut s = at(port.pose.frame, d.gate() + d.out * 50.0, d.attitude(), d, &spec);
        let mut input = autopilot();
        if by_hand {
            input = PilotInput { translate: d.attitude().inverse() * -d.out * 0.3, ..Default::default() };
        }
        (0..90).for_each(|t| step_ship(&mut s, &input, &spec, &world, &AllDoors::default(), Tick(t)));
        assert!(s.vel.linear.length() > 0.5);
        let nobody = coasting(&input);
        (0..30 * 180).for_each(|t| step_ship(&mut s, &nobody, &spec, &world, &AllDoors::default(), Tick(t)));
        assert!(s.vel.linear.length() < 0.01 && s.hull == 1.0, "{:.3}", s.vel.linear);
        assert_eq!(s.held, !by_hand, "the autopilot finishes what it began");
    }
}

/// From the pilot's seat to the middle of the station and back, on foot.
#[test]
fn people_walk_between_the_seat_and_the_station() {
    walk("tern", &ShipSpec::tern());
}

fn walk(model: &str, spec: &ShipSpec) {
    let (world, port) = open();
    let ship = docked(&world, port, model, spec);
    let c = cabin(model).unwrap();
    let own = &ship_docks(model)[0];
    let place = &scene()[port.built].place;
    let mut doors = AllDoors::default();
    for p in place.points.iter().filter(|p| p.moves()) {
        doors.0[port.built].put(place, &p.name, true);
    }
    let mut cabin_doors = CabinDoors::default();
    c.doors.iter().filter(|d| !d.is_outer() || d.name == own.door).for_each(|d| cabin_doors.set(&d.name, true));
    (0..300).for_each(|_| drop(cabin_doors.step(c, TICK_DT, |_| false)));

    let around = |t: u64| {
        let me = Aboard { id: SHIP, model, pose: ship.pose, vel: ship.vel, doors: &cabin_doors, air: None };
        Around { world: &world, doors: &doors, ships: vec![me], crates: vec![], tick: Tick(t) }
    };
    // Straight up to and through the doors, the whole way in the airlock and the collar.
    let hall = |z: f64| DVec3::new(0.0, 0.0, z);
    let sill = own.pos;
    let mut me = FootState::new(FrameId::Interior(SHIP), DVec3::ZERO, DVec3::Y, 0.0);
    if model == "tern" {
        tl_foot::sit(&mut me, seat_pose(c, "seat_pilot", SHIP).unwrap());
        assert!(leave_seat(&mut me, &around(0), None) && me.stance != Stance::Seated);
    } else {
        // Ladders and lifts lead to the seats of the larger ones, so from the room behind the door.
        me.pos = sill - own.faces * 2.0;
    }

    // In the ship's axes, or the station's once out there. The stairs down are not on a straight line.
    let aboard = |p: DVec3| (true, p);
    let route = way_down(c, &cabin_doors, own.door.as_str(), me.pos, sill - own.faces * 0.6);
    let mut stops: Vec<(bool, DVec3)> = route.into_iter().map(aboard).collect();
    stops.extend([-34.0, -31.0, -20.0, -10.0, -4.0].map(|z| (false, hall(z))));
    let back: Vec<_> = stops.iter().rev().copied().collect();
    let mut t = 0;
    let (mut lowest, mut highest) = (f64::MAX, f64::MIN);
    for (leg, stops) in [("out", stops), ("back", back)] {
        for (in_ship, to) in stops {
            let start = t;
            loop {
                let here = if in_ship == matches!(me.frame, FrameId::Interior(_)) {
                    me.pos
                } else if in_ship {
                    ship.pose.rot.inverse() * (me.pos - ship.pose.pos)
                } else {
                    ship.pose.pos + ship.pose.rot * me.pos
                };
                let way = (to - here).with_y(0.0);
                if way.length() < 0.25 {
                    break;
                }
                let way = if in_ship { ship.pose.rot * way } else { way };
                let axes = if let FrameId::Interior(_) = me.frame { ship.pose.rot } else { DQuat::IDENTITY };
                let way = (axes * me.basis).inverse() * way;
                let yaw = me.last_input_yaw + (-way.x).atan2(-way.z) - me.look_yaw;
                t += 1;
                assert!(t - start < 30 * 20, "{leg}: stuck at {:.2} in {:?} on the way to {to:.2}", me.pos, me.frame);
                step_person(&mut me, &FootInput { move_dir: DVec3::NEG_Z * (way.length() * 2.0).min(1.0), yaw, ..Default::default() }, &around(t));
                // The way across is level and never lets go of their feet.
                if me.frame == port.pose.frame && me.pos.z < -32.0 {
                    (lowest, highest) = (lowest.min(me.pos.y), highest.max(me.pos.y));
                    assert_eq!(me.stance, Stance::Stand, "{leg} at {:.2}", me.pos);
                }
            }
        }
        assert_eq!(me.frame == port.pose.frame, leg == "out", "{leg}: ended in {:?}", me.frame);
    }
    assert!(lowest > -0.05 && highest < 0.1, "a step of {lowest:.3} to {highest:.3} at the sill");
}

#[test]
fn people_walk_in_and_out_of_the_other_ships() {
    ships().iter().filter(|(m, _)| m != "tern").for_each(|(m, s)| walk(m, s));
}

/// A walk through a cabin on a grid, from floor to floor. Stairs count, jumps do not.
fn way_down(c: &tl_sim::cabin::Cabin, doors: &CabinDoors, door: &str, from: DVec3, to: DVec3) -> Vec<DVec3> {
    use std::collections::{HashMap, VecDeque};
    use tl_sim::place::Nearest;
    const CELL: f64 = 0.15;
    let blocks: Vec<_> = c.solid_docked(doors, Some(door)).collect();
    let key = |p: DVec3| ((p.x / CELL).round() as i32, (p.y / 0.4).round() as i32, (p.z / CELL).round() as i32);
    let fits = |feet: DVec3| (0..5).all(|i| {
        let ball = feet + DVec3::Y * (0.67 + 0.25 * f64::from(i));
        blocks.iter().all(|b| matches!(b.nearest(ball), Nearest::Outside(p) if p.distance(ball) > 0.31))
    });
    let mut came = HashMap::from([(key(from), (from, from))]);
    let mut next = VecDeque::from([from]);
    while let Some(at) = next.pop_front() {
        if at.distance(to) < 0.3 {
            let (mut path, mut at) = (vec![at], at);
            while came[&key(at)].0 != at {
                at = came[&key(at)].0;
                path.push(at);
            }
            path.reverse();
            return path;
        }
        for (dx, dz) in [(1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)] {
            let (x, z) = (at.x + dx * CELL, at.z + dz * CELL);
            let tops = blocks.iter().filter_map(|b| b.top(x, z)).filter(|y| (y - at.y).abs() < 0.36);
            let Some(y) = tops.max_by(f64::total_cmp) else { continue };
            let p = DVec3::new(x, y, z);
            if !came.contains_key(&key(p)) && fits(p) {
                came.insert(key(p), (at, p));
                next.push_back(p);
            }
        }
    }
    panic!("no way from {from:.2} to {to:.2}; {} spots", came.len());
}

/// From where visitors arrive up to the shut door, with a ship on the other side of it.
#[test]
fn the_way_to_the_shut_door_is_clear() {
    let (world, port) = open();
    let ship = docked(&world, port, "tern", &ShipSpec::tern());
    let (doors, own) = (AllDoors::default(), CabinDoors::default());
    let me = Aboard { id: SHIP, model: "tern", pose: ship.pose, vel: ship.vel, doors: &own, air: None };
    let around = Around { world: &world, doors: &doors, ships: vec![me], crates: vec![], tick: Tick(0) };
    let spawn = scene()[port.built].place.spawn("dock").unwrap();
    let mut s = FootState::new(port.pose.frame, spawn.at, DVec3::Y, 0.0);
    let input = FootInput { move_dir: DVec3::NEG_Z, ..Default::default() };
    for _ in 0..30 * 4 {
        step_person(&mut s, &input, &around);
    }
    assert!((-32.6..-32.0).contains(&s.pos.z), "stopped at {:.2}, {:?}", s.pos, s.stance);

    // There is air in the collar while she is there, and none once she has gone.
    let collar = |a: &Around, z: f64| a.in_collar(port.pose.frame, DVec3::new(0.0, 0.9, z));
    assert!(collar(&around, -33.0) && collar(&around, -35.0) && !collar(&around, -36.0) && !collar(&around, -31.0));
    let gone = Around { ships: vec![], crates: vec![], ..around };
    assert!(!collar(&gone, -34.0));
}
