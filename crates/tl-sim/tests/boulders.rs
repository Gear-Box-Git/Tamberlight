//! Boulders bigger than a person are solid for everyone, and lie where nobody has built.

use glam::{DQuat, DVec3};
use tl_core::{ship::{Assists, PilotInput}, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{ShipSpec, ShipState};
use tl_foot::{FootInput, FootState};
use tl_sim::{step_person, step_ship, AllDoors, Around};
use tl_world::{body, boulder::Boulder, ground, Environment, World};

const MOONS: [u16; 3] = [body::ORU, body::SILL, body::HALE];

/// Boulders far from anything, biggest first.
fn some(world: &World, moon: u16) -> Vec<Boulder> {
    let r = world.body(moon).unwrap().radius;
    let mut all: Vec<_> = (0..12).flat_map(|k| world.boulders_near(moon, ground::direction(25.0 + 3.0 * k as f64, 60.0 + 9.0 * k as f64) * r, 300.0)).collect();
    all.sort_by(|a, b| b.size.total_cmp(&a.size));
    all
}

fn ahead(from: DVec3, to: DVec3) -> DQuat {
    let up = from.normalize();
    let back = (from - to).reject_from_normalized(up).normalize();
    DQuat::from_mat3(&glam::DMat3::from_cols(up.cross(back), up, back))
}

#[test]
fn someone_walking_into_a_boulder_stops_and_can_stand_on_one() {
    let (world, doors) = (World::with_sites(), AllDoors::default());
    for moon in MOONS {
        let all = some(&world, moon);
        assert!(all.len() > 5, "{} on {moon}", all.len());
        println!("moon {moon}: {} boulders, the biggest {:.1} m across", all.len(), all[0].size * 2.0);
        for b in &all[..5] {
            let up = b.at.normalize();
            let side = up.any_orthonormal_vector();
            let around = |t| Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(t) };
            // Walk at it from five metres off its side.
            let start = b.at + side * (b.reach() + 5.0);
            let (h, _) = world.surface(moon, start).unwrap();
            let start = start.normalize() * (world.body(moon).unwrap().radius + h);
            let mut s = FootState::new(FrameId::Body(moon), start, up, 0.0);
            let to = s.basis.inverse() * (b.at - start);
            let walk = FootInput { move_dir: DVec3::NEG_Z, yaw: (-to.x).atan2(-to.z), ..FootInput::default() };
            let mut deepest = f64::MAX;
            for t in 0..600 {
                step_person(&mut s, &walk, &around(t));
                deepest = deepest.min(b.gap(s.pos + up * 0.9).0);
            }
            assert!(deepest > 0.2, "{moon}: went {deepest} into a boulder of {}", b.size);
            // Dropped on its top, they stay there.
            let mut s = FootState::new(FrameId::Body(moon), b.at + up * (b.size * 1.6 + 0.5), up, 0.0);
            for t in 0..400 {
                step_person(&mut s, &FootInput::default(), &around(t));
            }
            let over = b.gap(s.pos + up * 0.1).0;
            assert!(over > -0.02, "{moon}: {over} above a boulder of {}", b.size);
        }
    }
}

#[test]
fn a_shot_stops_at_a_boulder() {
    let (world, doors) = (World::with_sites(), AllDoors::default());
    let around = Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(3) };
    for b in &some(&world, body::ORU)[..5] {
        let up = b.at.normalize();
        let side = up.any_orthonormal_vector();
        let (from, to) = (b.at + up * b.size * 0.4 + side * 10.0, b.at + up * b.size * 0.4 - side * 10.0);
        let s = around.struck(FrameId::Body(body::ORU), from, to - from).expect("a hit");
        let at = from + (to - from) * s.part;
        assert!(b.gap(at).0.abs() < 1e-6 || s.part < 0.4, "{:?}", b.gap(at));
    }
}

#[test]
fn a_ship_let_down_on_a_boulder_or_flown_into_one_stays_out_of_it() {
    let (world, doors, spec) = (World::with_sites(), AllDoors::default(), ShipSpec::tern());
    let balls = tl_sim::balls(&spec);
    for moon in MOONS {
        // On land that is nearly level: down a slope she slides away from it, which is another matter.
        let level = |b: &Boulder| {
            let up = b.at.normalize();
            let round = (0..8).map(|k| b.at + DQuat::from_axis_angle(up, f64::from(k) * 0.785) * up.any_orthonormal_vector() * 9.0);
            round.chain([b.at]).all(|p| world.surface(moon, p).is_some_and(|(_, lie)| lie.dot(up) > 0.965))
        };
        let all: Vec<_> = some(&world, moon).into_iter().filter(level).take(3).collect();
        assert!(!all.is_empty(), "none on level land of {moon}");
        for b in &all {
            let up = b.at.normalize();
            let side = up.any_orthonormal_vector();
            let gap = |s: &ShipState| balls.iter().map(|(at, r)| b.gap(s.pose.pos + s.pose.rot * *at).0 - r).fold(f64::MAX, f64::min);
            let down = PilotInput { gear_down: true, assists: Assists { hold_velocity: false, ..Assists::default() }, ..PilotInput::default() };
            // From just above it. A long drop hurts her legs on the land beside it, boulder or none.
            for off in [0.0, 4.0] {
                let mut s = ShipState::new(Pose { frame: FrameId::Body(moon), pos: b.at + up * (spec.standing_height() + b.size + 1.0) + side * off, rot: ahead(b.at, b.at + side) }, &spec);
                s.visible.gear = 1.0;
                let mut speeds = Vec::new();
                for t in 0..1200 {
                    step_ship(&mut s, &down, &spec, &world, &doors, Tick(t));
                    assert!(s.pose.pos.is_finite() && gap(&s) > -0.25, "{moon}: {} into it at {t}", gap(&s));
                    speeds.push(s.vel.linear.length());
                }
                let last = speeds[1100..].iter().fold(0.0, |a: f64, v| a.max(*v));
                println!("moon {moon} size {:.1} off {off}: ends at {last:.3} m/s, hull {:.2}, gap {:.2}", b.size, s.hull, gap(&s));
                assert!(last < 0.6 && s.hull > 0.9, "she never comes to rest: {last} m/s, hull {}", s.hull);
            }
            // Into its side at 60 m/s, low.
            let mut s = ShipState::new(Pose { frame: FrameId::Body(moon), pos: b.at + up * b.size * 0.7 + side * 80.0, rot: ahead(b.at + side * 80.0, b.at) }, &spec);
            s.vel = Velocity { linear: -side * 60.0, ..Velocity::default() };
            let fly = PilotInput::default();
            for t in 0..(2.0 / TICK_DT) as u64 {
                step_ship(&mut s, &fly, &spec, &world, &doors, Tick(t));
                assert!(gap(&s) > -0.25, "{moon}: {} into it", gap(&s));
            }
        }
    }
}

#[test]
fn no_boulder_lies_on_a_site_and_everyone_finds_the_same_ones() {
    let (a, b) = (World::with_sites(), World::with_sites());
    let (mut near, r) = (0, a.body(body::ORU).unwrap().radius);
    for site in a.bodies() {
        let tl_world::data::Place::Ground { body: on, lat, lon, .. } = site.place else { continue };
        let at = ground::direction(lat, lon) * a.body(on).unwrap().radius;
        assert!(a.boulders_near(on, at, site.radius.min(150.0)).is_empty(), "a boulder at {}", site.name);
        near += 1;
    }
    assert!(near > 5);
    let at = ground::direction(33.0, 50.0) * r;
    let (one, two) = (a.boulders_near(body::ORU, at, 900.0), b.boulders_near(body::ORU, at, 900.0));
    assert!(one.len() > 20 && one == two);
    for x in &one {
        let h = a.height(body::ORU, x.at.normalize());
        assert!((x.at.length() - r - h).abs() < 1.5, "off the ground");
    }
}

#[test]
fn building_a_base_clears_the_boulders_under_it() {
    let world = World::with_sites();
    let b = some(&world, body::ORU)[0];
    let up = b.at.normalize();
    let side = up.any_orthonormal_vector();
    let (from, to) = (b.at + up * b.size * 0.5 + side * 9.0, b.at + up * b.size * 0.5);
    let blocked = |doors: &AllDoors| {
        let around = Around { world: &world, doors, ships: vec![], crates: vec![], tick: Tick(3) };
        let hit = around.struck(FrameId::Body(body::ORU), from, to - from);
        hit.is_some_and(|s| b.gap(from + (to - from) * s.part).0.abs() < 1e-6)
    };
    let mut doors = AllDoors::default();
    assert!(blocked(&doors));
    let pad = tl_core::make::ModuleLook { id: 1, kind: "landing_pad".into(), x: 0, z: 0, turn: 0, level: 1, running: true, health: 10 };
    let near = Pose { frame: FrameId::Body(body::ORU), pos: b.at + up * 4.0, rot: ahead(b.at, b.at + side) };
    doors.stand(tl_core::EntityId(9), tl_sim::base::put_up(&world, near, std::slice::from_ref(&pad)));
    assert!(!blocked(&doors), "still there under the base");
    let mut doors = AllDoors::default();
    doors.stand(tl_core::EntityId(9), tl_sim::base::put_up(&world, Pose { pos: b.at + side * 400.0, ..near }, &[pad]));
    assert!(blocked(&doors), "gone though the base is far off");
}
