//! Ships are solid to each other.

use glam::{DQuat, DVec3};
use tl_core::{ship::{FlightMode, PilotInput}, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::{fits, balls, keep_apart, pad_target, pads, step_ship, stop_at_ships, AllDoors, Other};
use tl_world::{body, World};

fn ships() -> Vec<(String, ShipSpec)> {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let files = std::fs::read_dir(dir).unwrap().filter_map(|f| Some(f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron")));
    let all: Vec<_> = files.map(|p| (p.file_stem().unwrap().to_str().unwrap().to_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect();
    assert!(all.len() >= 22);
    all
}

/// Somewhere with nothing round it.
const NOWHERE: DVec3 = DVec3::new(3.0e8, 4.0e8, 5.0e8);

fn ship(spec: &ShipSpec, off: DVec3, rot: DQuat, vel: DVec3) -> ShipState {
    let mut s = ShipState::new(Pose { frame: FrameId::System, pos: NOWHERE + off, rot }, spec);
    s.vel.linear = vel;
    s
}

/// How deep two ships are in each other, metres.
fn depth(a: &ShipState, sa: &ShipSpec, b: &ShipState, sb: &ShipSpec) -> f64 {
    let place = |s: &ShipState, spec| balls(spec).into_iter().map(|(at, r)| (s.pose.pos + s.pose.rot * at, r)).collect::<Vec<_>>();
    let (a, b) = (place(a, sa), place(b, sb));
    a.iter().flat_map(|(p, r)| b.iter().map(move |(q, s)| r + s - p.distance(*q))).fold(f64::MIN, f64::max)
}

#[test]
fn every_ship_stops_at_every_other() {
    let (world, all) = (World::current(), ships());
    let turns = [DQuat::IDENTITY, DQuat::from_rotation_y(1.2), DQuat::from_rotation_x(1.5)];
    for (na, sa) in &all {
        for (nb, sb) in &all {
            for (speed, held) in [(5.0, true), (5.0, false), (60.0, true), (60.0, false), (400.0, true), (400.0, false)] {
                for rot in turns {
                    let gap = (sa.size.length() + sb.size.length()) / 2.0 + speed / 10.0;
                    let mut a = ship(sa, DVec3::Z * gap, DQuat::IDENTITY, DVec3::NEG_Z * speed);
                    let mut b = ship(sb, DVec3::ZERO, rot, DVec3::ZERO);
                    b.held = held;
                    let at = b.pose;
                    let what = format!("{na} into {nb} at {speed}, held {held}");
                    let mut met = false;
                    for t in 0..(gap / speed * 30.0) as u64 + 30 {
                        // Nobody brakes.
                        a.pose.pos += a.vel.linear * TICK_DT;
                        b.pose.pos += b.vel.linear * TICK_DT;
                        let old = a.vel.linear;
                        keep_apart(&world, &AllDoors::default(), (&mut a, sa), (&mut b, sb), Tick(t));
                        met |= a.vel.linear != old;
                        assert!(depth(&a, sa, &b, sb) < 0.05, "{what}: {:.2} m deep", depth(&a, sa, &b, sb));
                        assert!(met || (a.pose.pos - b.pose.pos).z > 0.0, "{what}: went through");
                    }
                    assert!(met, "{what}: missed");
                    if held {
                        assert!(b.pose == at && b.hull == 1.0, "{what}: a docked ship was moved or hurt");
                    }
                    if speed < 6.0 {
                        assert!(a.hull == 1.0 && b.hull == 1.0, "{what}: a nudge did harm");
                    }
                }
            }
        }
    }
}

#[test]
fn the_lighter_ship_is_thrown_further() {
    let (world, all) = (World::current(), ships());
    let light = all.iter().min_by(|a, b| a.1.dry_mass.total_cmp(&b.1.dry_mass)).unwrap();
    let heavy = all.iter().max_by(|a, b| a.1.dry_mass.total_cmp(&b.1.dry_mass)).unwrap();
    let touching = heavy.1.size.z.max(heavy.1.size.x) / 2.0 + light.1.size.x / 2.0 - 0.5;
    let mut a = ship(&light.1, DVec3::Z * touching, DQuat::IDENTITY, DVec3::NEG_Z * 30.0);
    let mut b = ship(&heavy.1, DVec3::ZERO, DQuat::IDENTITY, DVec3::ZERO);
    for t in 0..60 {
        for s in [&mut a, &mut b] {
            s.pose.pos += s.vel.linear * TICK_DT;
        }
        keep_apart(&world, &AllDoors::default(), (&mut a, &light.1), (&mut b, &heavy.1), Tick(t));
    }
    assert!(a.hull < b.hull, "{} {}", a.hull, b.hull);
    assert!((a.vel.linear.z + 30.0).abs() > 5.0 * b.vel.linear.length(), "{} {}", a.vel.linear, b.vel.linear);
}

// Two ships loaded in the same place must not be flung apart.
#[test]
fn ships_inside_each_other_drift_apart() {
    let (world, spec) = (World::current(), ShipSpec::tern());
    let mut a = ship(&spec, DVec3::X, DQuat::IDENTITY, DVec3::ZERO);
    let mut b = ship(&spec, DVec3::ZERO, DQuat::IDENTITY, DVec3::ZERO);
    for t in 0..3_000 {
        let was = a.pose.pos;
        keep_apart(&world, &AllDoors::default(), (&mut a, &spec), (&mut b, &spec), Tick(t));
        assert!(a.pose.pos.distance(was) < 0.05);
    }
    assert!(depth(&a, &spec, &b, &spec) < 0.03 && a.hull == 1.0 && b.hull == 1.0, "{}", depth(&a, &spec, &b, &spec));
}

// The client works out bumps into ships that stand still by itself. It must get what the server gets.
#[test]
fn the_client_and_the_server_agree_about_a_docked_ship() {
    let world = World::current();
    let spec: &'static ShipSpec = Box::leak(Box::new(ShipSpec::tern()));
    let mut b = ship(spec, DVec3::ZERO, DQuat::from_rotation_y(0.4), DVec3::ZERO);
    b.held = true;
    let mut server = ship(spec, DVec3::new(3.0, 1.0, 60.0), DQuat::IDENTITY, DVec3::NEG_Z * 40.0);
    let mut client = server.clone();
    let others = [Other { pose: b.pose, vel: Velocity::default(), spec }];
    let (doors, idle) = (AllDoors::default(), PilotInput::default());
    for t in 0..120 {
        step_ship(&mut server, &idle, spec, &world, &doors, Tick(t));
        keep_apart(&world, &AllDoors::default(), (&mut b, spec), (&mut server, spec), Tick(t));
        step_ship(&mut client, &idle, spec, &world, &doors, Tick(t));
        stop_at_ships(&world, &doors, &mut client, spec, &others, Tick(t));
        assert!(server.pose.pos.distance(client.pose.pos) < 1e-3 && (server.hull - client.hull).abs() < 1e-6, "{t}: {} {}", server.pose.pos, client.pose.pos);
    }
    assert!(server.hull < 1.0);
}

/// Every pad at Vantry that takes a Tern has one on it but for one, or even that one has.
fn land_among(taken: bool) {
    let (world, tern, doors) = (World::current(), ShipSpec::tern(), AllDoors::default());
    let all = pads(body::VANTRY);
    let goal = pad_target(&world, body::VANTRY, 0).unwrap();
    let moon = FrameId::Body(body::ORU);
    let mut parked = vec![];
    for (i, p) in all.iter().enumerate().filter(|(i, _)| (taken || *i > 0) && fits(body::VANTRY, *i as u16, &tern)) {
        let t = pad_target(&world, body::VANTRY, i as u16).unwrap();
        let mut s = ShipState::new(Pose { frame: moon, pos: t.pos + t.up * tern.standing_height(), rot: t.attitude() }, &tern);
        for n in 0..60 {
            step_ship(&mut s, &PilotInput { mode: FlightMode::Air, gear_down: true, ..Default::default() }, &tern, &world, &doors, Tick(n));
        }
        assert!(s.on_ground(), "pad {i} of {} at {:?}", all.len(), p);
        parked.push(s);
    }
    // Longer ships do not fit between the buildings of Vantry, parked ships or not.
    for (name, spec) in ships().into_iter().filter(|(_, s)| taken || s.size.x < 64.0) {
        let mut s = ShipState::new(Pose { frame: moon, pos: goal.pos + goal.up * 400.0, rot: goal.attitude() }, &spec);
        s.landing = Some(goal);
        let mut input = PilotInput { mode: FlightMode::Air, gear_down: true, lift_engines: true, ..Default::default() };
        input.assists.autoland = true;
        let mut others = parked.clone();
        for t in 0..30 * 90 {
            step_ship(&mut s, &input, &spec, &world, &doors, Tick(t));
            for o in &mut others {
                keep_apart(&world, &AllDoors::default(), (o, &tern), (&mut s, &spec), Tick(t));
            }
        }
        println!("{name}: hull {:.2}, feet {}, {:.1} m off", s.hull, s.telemetry.feet_down, s.pose.pos.distance(goal.pos));
        assert!(s.hull > 0.9, "{name}: {}", s.hull);
        assert!(others == parked, "{name} moved or hurt a parked ship");
        assert!(taken || s.on_ground(), "{name} could not land beside the others");
    }
}

#[test]
fn every_ship_lands_between_parked_ones() {
    land_among(false);
}

#[test]
fn coming_down_on_a_parked_ship_hurts_nobody() {
    land_among(true);
}
