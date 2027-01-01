//! The prison mine under Hale, walked everywhere a person can get to, with what stands in it.

use glam::{DQuat, DVec3};
use std::collections::HashMap;
use tl_core::{FrameId, Tick};
use tl_foot::{FootInput, FootState};
use tl_sim::{scene, step_person, AllDoors, Around};
use tl_world::{body, World};

/// Cells this far apart, metres, and the most ticks it takes to run across one.
const CELL: f64 = 0.8;
const ACROSS: u32 = 16;
const SETTLE: u32 = 45;

/// From the cells, on foot, to every seam, job, hatch and vent and to where everyone stands. Nobody
/// gets out into the rock or the open on the way, or falls out of the world.
#[test]
fn everything_in_the_mine_can_be_walked_to_and_nothing_leads_out() {
    let world = World::current();
    let cave = world.caves().unwrap().all().iter().find(|c| c.name == "Hale Mine").unwrap();
    let (i, built) = scene().iter().enumerate().find(|(_, b)| b.name == "hale_prison").unwrap();
    let mut doors = AllDoors::default();
    for hatch in 1..=3 {
        doors.0[i].put(&built.place, &format!("door_hatch_{hatch}"), true);
    }
    let around = Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(1) };
    let at = |f: &FootState| built.pose.rot.inverse() * (f.pos - built.pose.pos);
    let cell = |p: DVec3| [(p.x / CELL).round() as i32, (p.y / 1.2).round() as i32, (p.z / CELL).round() as i32];
    let start = built.out(built.place.spawn("cell_1").unwrap().at, DQuat::IDENTITY);
    let up = built.pose.rot * DVec3::Y;
    let mut first = FootState::new(FrameId::Body(body::HALE), start.pos, up, 0.0);
    (0..20).for_each(|_| step_person(&mut first, &FootInput::default(), &around));
    // A step to a neighbour: where that leaves someone, if they get there and can stand.
    let step = |here: &FootState, k: i32, crouch: bool| -> Option<FootState> {
        let from = at(here);
        let way = DQuat::from_rotation_y(f64::from(k) * std::f64::consts::FRAC_PI_2) * DVec3::NEG_Z;
        let to = cell(from + way * CELL);
        let goal = DVec3::new(f64::from(to[0]) * CELL, from.y, f64::from(to[2]) * CELL);
        // Not into the rock, and bent low only where the roof is.
        let open = |up: f64| (-2..=2).any(|y| cave.inside(&world, goal + DVec3::Y * (up + f64::from(y) * 0.25)));
        if !open(0.7) || crouch && cave.inside(&world, goal + DVec3::Y * 2.0) {
            return None;
        }
        let mut me = *here;
        let view = me.basis * DQuat::from_rotation_y(me.look_yaw);
        for _ in 0..if crouch { ACROSS * 3 } else { ACROSS } {
            let left = (goal - at(&me)).with_y(0.0);
            if left.length() < 0.1 {
                break;
            }
            let dir = view.inverse() * (built.pose.rot * (left / 0.3).clamp_length_max(1.0));
            let input = FootInput { move_dir: dir.with_y(0.0), run: !crouch, crouch, yaw: me.last_input_yaw, pitch: me.last_input_pitch, ..Default::default() };
            step_person(&mut me, &input, &around);
        }
        for _ in 0..SETTLE {
            if me.grounded && me.vel.length() < 0.1 {
                break;
            }
            let input = FootInput { crouch, yaw: me.last_input_yaw, pitch: me.last_input_pitch, ..Default::default() };
            step_person(&mut me, &input, &around);
        }
        (me.grounded && (goal - at(&me)).with_y(0.0).length() < CELL * 0.4).then_some(me)
    };
    let mut been: HashMap<[i32; 3], DVec3> = HashMap::from([(cell(at(&first)), at(&first))]);
    let mut edge = vec![first];
    while !edge.is_empty() {
        let (seen, all) = (&been, &edge);
        let share = edge.len().div_ceil(4);
        let got: Vec<(DVec3, FootState)> = std::thread::scope(|s| {
            let one = |here: &FootState| {
                let from = at(here);
                let new = |k: &i32| {
                    let to = cell(from + DQuat::from_rotation_y(f64::from(*k) * std::f64::consts::FRAC_PI_2) * DVec3::NEG_Z * CELL);
                    !(-1..=1).any(|y| seen.contains_key(&[to[0], to[1] + y, to[2]]))
                };
                (0..4).filter(new).filter_map(|k| step(here, k, false).or_else(|| step(here, k, true)).map(|me| (from, me))).collect::<Vec<_>>()
            };
            let hands: Vec<_> = all.chunks(share).map(|part| s.spawn(move || part.iter().flat_map(one).collect::<Vec<_>>())).collect();
            hands.into_iter().flat_map(|h| h.join().unwrap()).collect()
        });
        edge.clear();
        for (from, me) in got {
            let now = at(&me);
            assert!(cave.inside(&world, now + DVec3::Y * 0.7), "out of the mine at {now:.1}, from {from:.1}");
            if been.insert(cell(now), now).is_none() {
                edge.push(me);
            }
        }
    }
    println!("{} places stood on, {:.0} square metres", been.len(), been.len() as f64 * CELL * CELL);
    let near = |p: DVec3, far: f64| been.values().any(|b| (b.y - p.y).abs() < 1.0 && b.with_y(0.0).distance(p.with_y(0.0)) < far);
    let points = built.place.points.iter().filter(|p| p.name != "lift_mine").map(|p| (&p.name, p.at, p.radius));
    let spawns = built.place.spawns.iter().map(|s| (&s.name, s.at, 1.0));
    let missed: Vec<_> = points.chain(spawns).filter(|(_, p, far)| !near(*p, *far)).collect();
    assert!(missed.is_empty(), "nobody can walk to {missed:.1?}");
    assert!(been.len() as f64 * CELL * CELL > 4_500.0, "the mine has shrunk");
}

/// Cords, rods and pipes that go up to the roof end in it, not in the air under it. And nothing of the
/// vents, which have to be seen and reached, is sunk in the rock.
#[test]
fn what_hangs_from_the_roof_reaches_it_and_the_vents_stand_clear() {
    let world = World::current();
    let cave = world.caves().unwrap().all().iter().find(|c| c.name == "Hale Mine").unwrap();
    let file = std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/../../client/assets/places/hale_prison.json")).unwrap();
    let doc: serde_json::Value = serde_json::from_str(&file).unwrap();
    let hung: Vec<[f64; 3]> = serde_json::from_value(doc["hung"].clone()).unwrap();
    assert!(hung.len() > 100, "only {}", hung.len());
    let short: Vec<_> = hung.iter().map(|p| DVec3::from(*p)).filter(|p| cave.inside(&world, *p)).map(|p| {
        (p, (0..200).map(|k| f64::from(k) * 0.05).find(|d| !cave.inside(&world, p + DVec3::Y * *d)))
    }).collect();
    assert!(short.is_empty(), "these end in the air, and by how much: {short:.2?}");

    let built = scene().iter().find(|b| b.name == "hale_prison").unwrap();
    let mut faults = 0;
    for p in built.place.points.iter().filter(|p| p.name.starts_with("vent_")) {
        // The frame's four corners, just in front of it. People stand 0.55 m from it.
        let corner = |x: f64, y: f64, z: f64| p.at + DQuat::from_rotation_y(p.yaw.to_radians()) * DVec3::new(x, y, z - 0.55);
        let sunk: Vec<_> = [-0.72, -0.35, 0.0, 0.35, 0.72].into_iter().flat_map(|x| [0.22, 0.95, 1.45, 1.7].map(|y| (x, y))).filter_map(|(x, y)| {
            let need = (0..40).map(|k| f64::from(k) * 0.05).find(|d| cave.inside(&world, corner(x, y, -0.2 + d)));
            (need != Some(0.0)).then_some((x, y, need))
        }).collect();
        let floor = (-20..40).map(|k| f64::from(k) * 0.05).find(|y| cave.inside(&world, p.at + DVec3::Y * *y));
        println!("{}: sunk {sunk:.2?}, floor {floor:.2?}", p.name);
        faults += sunk.len();
    }
    assert_eq!(faults, 0, "parts of the vents are in the rock");
}
