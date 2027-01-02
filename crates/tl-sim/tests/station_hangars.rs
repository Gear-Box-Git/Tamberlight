//! The stations out in the system that have a stack of hangars: what stands there, and ships that fly in by themselves.

use glam::{DQuat, DVec3};
use tl_core::{ship::PilotInput, FrameId, Pose, Tick, Velocity};
use tl_flight::ShipState;
use tl_sim::{cabin::ship_spec, fits, pad_list, pad_target, ride::{cars, hall}, scene, step_ship, AllDoors, Size};
use tl_world::World;

/// Ports of the outposts with a hall, by name.
fn ports(world: &World) -> Vec<(u16, String)> {
    tl_world::set_outposts(true);
    let all = world.bodies().iter().filter(|b| b.id > tl_world::body::VANTRY && hall(b.id).is_some());
    all.map(|b| (b.id, b.name.to_string())).collect()
}

fn world() -> World {
    tl_world::set_outposts(true);
    World::current()
}

/// A town on a moon has pits in the ground, with roofs that open, where a station has a stack with front doors.
fn on_a_moon(world: &World, port: u16) -> bool {
    matches!(world.anchor(port).map(|a| a.frame), Some(FrameId::Body(_)))
}

#[test]
fn every_hall_has_its_lifts_desks_and_hangars() {
    let world = world();
    let ports = ports(&world);
    assert!(!ports.is_empty());
    for (port, name) in ports {
        let pads = pad_list(port);
        for (i, p) in pads.iter().enumerate() {
            assert_eq!(usize::from(p.number(i)), i + 1, "{name}: what is painted is what the tower says");
            assert!(p.bay.is_none() || p.pose.frame == FrameId::Body(port), "{name}");
        }
        let of = |size| pads.iter().filter(|p| p.bay.is_some() && p.size == size).count();
        assert_eq!((of(Size::Small), of(Size::Medium), of(Size::Large)), (6, 4, usize::from(!on_a_moon(&world, port))), "{name}");
        let here = || cars().iter().filter(|c| c.station == port);
        assert!(here().filter(|c| c.pad.is_none()).count() >= 4, "{name} has too few lifts");
        assert_eq!(here().filter(|c| c.pad.is_some()).count(), pads.iter().filter(|p| p.bay.is_some()).count(), "{name}: a lift in every hangar");
        let place = &scene()[hall(port).unwrap()].place;
        for n in 1..=6 {
            assert!(place.point(&format!("term_call_{n}")).is_some(), "{name} has no ship desk {n}");
        }
        for n in 1..=12 {
            let s = place.spawn(&format!("arrive_{n}")).unwrap_or_else(|| panic!("{name} has no arrive_{n}"));
            assert!(on_a_moon(&world, port) || place.volumes("gravity").any(|v| v.holds(s.at + DVec3::Y * 0.5)), "{name}: nobody can stand or breathe at arrive_{n}");
        }
    }
}

#[test]
fn ships_of_every_size_land_in_every_station_hangar_by_themselves() {
    let world = world();
    let runs: Vec<(u16, String, usize)> = ports(&world).into_iter().flat_map(|(port, name)| (0..pad_list(port).len()).filter(move |p| pad_list(port)[*p].bay.is_some()).map(move |p| (port, name.clone(), p))).collect();
    let bad: Vec<String> = std::thread::scope(|all| {
        let (world, runs) = (&world, &runs);
        let parts: Vec<_> = (0..4).map(|part| all.spawn(move || {
            let mut bad = Vec::new();
            for (port, name, pad) in runs.iter().skip(part).step_by(4) {
                let bay = &pad_list(*port)[*pad];
                let model = match bay.size { Size::Small => "stoat", Size::Medium => "mastiff", _ => "gannet" };
                let spec = ship_spec(model).unwrap();
                assert!(fits(*port, *pad as u16, spec));
                let mut doors = AllDoors::default();
                doors.0[bay.bay.unwrap()].put(&scene()[bay.bay.unwrap()].place, "door_main_1", true);
                // In front, from the far side of the station, and from right behind the hangar on its own line.
                let starts = [bay.pose.pos + bay.pose.rot * DVec3::new(120.0, 80.0, -700.0), -bay.pose.forward() * 900.0 + DVec3::Y * 40.0, bay.pose.pos - bay.pose.forward() * 900.0];
                // Pits are come at from the sky: straight above, and across the town from both ends.
                let above = [bay.pose.pos + DVec3::Y * 300.0, bay.pose.pos + DVec3::new(120.0, 250.0, -700.0), bay.pose.pos + DVec3::new(-60.0, 200.0, 700.0)];
                for start in if on_a_moon(world, *port) { above } else { starts } {
                    let mut s = ShipState::new(Pose { pos: start, rot: DQuat::from_rotation_z(2.0), ..bay.pose }, spec);
                    if on_a_moon(world, *port) {
                        // Ships come to a town in its moon's frame.
                        let moon = world.anchor(*port).unwrap().frame;
                        s.pose = world.change_frame(&Pose { rot: DQuat::from_rotation_y(2.0), ..s.pose }, &Velocity::default(), moon, Tick(0)).unwrap().0;
                    }
                    s.landing = pad_target(world, *port, *pad as u16);
                    let mut fly = PilotInput::default();
                    fly.assists.autoland = true;
                    let mut t = 0;
                    while !(s.on_ground() && s.vel.linear.length() < 0.05) && t < 30 * 600 {
                        t += 1;
                        step_ship(&mut s, &fly, spec, world, &doors, Tick(t));
                    }
                    let (here, _) = world.change_frame(&s.pose, &Velocity::default(), bay.pose.frame, Tick(0)).unwrap();
                    let off = bay.pose.rot.inverse() * (here.pos - bay.pose.pos);
                    if !s.on_ground() || off.x.hypot(off.z) > 1.5 || s.hull < 0.999 {
                        bad.push(format!("{name}: {model} into {} from {start:.0}: at {off:.1} after {} s, hull {:.3}", pad + 1, t / 30, s.hull));
                    }
                }
            }
            bad
        })).collect();
        parts.into_iter().flat_map(|p| p.join().unwrap()).collect()
    });
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}
