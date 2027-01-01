//! "Land for me" into the home hangars at Corrin, which can only be entered through their door.

use glam::{DQuat, DVec3};
use tl_core::{ship::PilotInput, Pose, Tick};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::{pad_fits, pad_target, pads, scene, step_ship, AllDoors};
use tl_world::{body, World};

fn fleet() -> Vec<ShipSpec> {
    let folder = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let files = std::fs::read_dir(folder).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    files.map(|p| ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap_or_else(|e| panic!("{p:?}: {e}"))).collect()
}

#[test]
fn every_ship_that_fits_lands_in_every_hangar_by_itself() {
    let world = World::tamber();
    let fits: Vec<_> = fleet().into_iter().filter(|s| pad_fits(body::CORRIN, s)).collect();
    assert!(fits.len() > 10);
    // In front, high, low and to the side, close by, and from behind the hangar. Metres in its axes.
    let starts = [DVec3::new(0.0, 60.0, -720.0), DVec3::new(300.0, 200.0, -900.0), DVec3::new(-150.0, -60.0, -400.0), DVec3::new(5.0, 3.0, -110.0), DVec3::new(-100.0, 90.0, 60.0),
        // Where a long burn ends, behind the station, and places like it: out to 7 km to the side, above and below.
        DVec3::new(1724.0, 1489.0, 4493.0), DVec3::new(0.0, 22.0, -620.0), DVec3::new(-6800.0, 400.0, 1200.0), DVec3::new(5200.0, -900.0, 3800.0), DVec3::new(200.0, 3500.0, 40.0), DVec3::new(-900.0, -2600.0, 900.0)];
    // Some of them moving, as a pilot would be, and leaning.
    let moving = [(8, DVec3::new(150.0, 0.0, -40.0)), (1, DVec3::new(-25.0, -10.0, 40.0)), (6, DVec3::new(0.0, 0.0, 30.0))];
    let mut bad = Vec::new();
    std::thread::scope(|scope| {
        let runs: Vec<_> = fits.iter().enumerate().map(|(n, spec)| {
            let (world, starts, moving) = (&world, &starts, &moving);
            scope.spawn(move || {
                let mut bad = Vec::new();
                for (i, start) in starts.iter().enumerate() {
                    let hangar = (n + i) % pads(body::CORRIN).len();
                    let home = pads(body::CORRIN)[hangar];
                    let mut doors = AllDoors::default();
                    doors.0[hangar].put(&scene()[hangar].place, "door_main_1", true);
                    let rot = home.rot * DQuat::from_rotation_y(i as f64 * 1.3);
                    let mut s = ShipState::new(Pose { pos: home.pos + home.rot * *start, rot, ..home }, spec);
                    if let Some((_, v)) = moving.iter().find(|m| m.0 == i) {
                        s.vel.linear = home.rot * *v;
                        s.pose.rot *= DQuat::from_rotation_z(0.5) * DQuat::from_rotation_x(-0.3);
                    }
                    s.landing = pad_target(world, body::CORRIN, hangar as u16);
                    let mut fly = PilotInput::default();
                    fly.assists.autoland = true;
                    let mut t = 0;
                    let near = |s: &ShipState| s.pose.pos.distance(home.pos) < spec.standing_height() + 2.0;
                    while !(near(&s) && s.on_ground() && s.vel.linear.length() < 0.02) && t < 30 * 600 {
                        t += 1;
                        step_ship(&mut s, &fly, spec, world, &doors, Tick(t));
                    }
                    let off = home.rot.inverse() * (s.pose.pos - home.pos);
                    if !s.on_ground() || off.x.hypot(off.z) > 1.5 || s.hull < 0.999 || s.pose.forward().dot(home.forward()) < 0.99 {
                        bad.push(format!("{} from {start}: at {off:.1} after {} s, hull {:.3}", spec.name, t / 30, s.hull));
                    }
                }
                bad
            })
        }).collect();
        runs.into_iter().for_each(|r| bad.extend(r.join().unwrap()));
    });
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}
