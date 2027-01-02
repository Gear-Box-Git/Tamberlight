//! Finds places for residents to stand and prints `data/characters/setting/spots.ron`:
//! `cargo run --release -p tl-residents --example spots`
//! Each address has a middle and a reach; what comes out is on a floor, clear of walls, doors, desks,
//! named characters and the crates of the stories.

use glam::DVec3;
use std::path::Path;
use tl_residents::{crowd::{clear_of, room_at}, Library, Stages};

/// Address, building, middle, reach in metres, and how many at most.
type Zone = (&'static str, &'static str, (f64, f64, f64), f64, usize);
const ZONES: &[Zone] = &[
    ("corrin_ring/repair_dock", "corrin_hall", (7.0, 0.5, -15.0), 7.0, 8),
    ("corrin_ring/hiring_hall", "corrin_hall", (9.0, 0.2, 9.0), 6.0, 6),
    ("corrin_ring/long_table", "corrin_hall", (8.9, 1.3, 24.0), 7.0, 7),
    ("corrin_ring/marshals_office", "corrin_hall", (-1.0, 2.9, -35.0), 6.0, 3),
    ("corrin_ring/tower", "corrin_hall", (8.0, 1.1, -22.0), 5.0, 3),
    ("corrin_ring/tamber_mutual", "corrin_hall", (-4.0, 0.3, 12.0), 6.0, 3),
    ("corrin_ring/harbour_board", "corrin_hall", (3.0, 0.0, 0.0), 6.0, 3),
    ("vantry/port", "vantry", (26.0, 0.0, 9.0), 13.0, 9),
    ("vantry/port_clinic", "vantry", (68.8, 0.3, 6.0), 4.5, 3),
    ("vantry/oda_noodles", "vantry", (46.0, 0.3, 0.0), 6.0, 7),
    ("vantry/guard_post", "vantry", (40.0, 0.3, 0.0), 4.0, 2),
    ("vantry/council_hall", "vantry", (78.0, 0.3, 0.0), 3.5, 3),
    ("vantry/tea_house", "vantry", (59.5, 0.3, 0.0), 5.0, 5),
    ("vantry/dray_works", "vantry", (72.0, 0.3, 0.0), 4.0, 3),
    ("vantry/ice_bar", "vantry", (82.5, 0.3, 0.0), 3.5, 5),
    ("vantry/tram", "vantry", (88.0, 0.3, 0.0), 4.0, 4),
    ("corrin_yards/harrow_yard", "corrin_yards", (0.0, 0.0, -52.0), 26.0, 12),
    ("corrin_yards/harrow_office", "corrin_yards", (31.0, 0.3, -18.0), 8.0, 4),
    ("corrin_yards/committee_room", "corrin_yards", (-38.0, 0.3, -21.0), 11.0, 8),
    ("corrin_yards/slow_lorry", "corrin_yards", (-127.0, 0.0, 0.0), 10.0, 4),
    ("corrin_yards/bunkhouses", "corrin_yards", (-87.5, 0.3, -18.0), 8.0, 6),
    ("hale_prison/gatehouse", "hale_prison", (-53.0, 0.0, 0.0), 12.0, 4),
    ("sill_camp/clinic", "sill_camp", (-21.0, 0.0, -16.0), 7.0, 5),
    ("sill_camp/the_thaw", "sill_camp", (0.0, 0.0, -30.0), 9.0, 9),
    ("sill_camp/strip", "sill_camp", (-11.0, 0.0, -1.5), 7.0, 5),
    ("sill_camp/bunks", "sill_camp", (-23.0, 0.0, -30.0), 8.0, 5),
    ("sill_camp/weather_post", "sill_camp", (31.0, 0.0, -16.0), 4.0, 1),
    ("burrow/kitchen", "burrow", (0.0, 0.3, 54.0), 9.0, 6),
    ("burrow/shaft_one", "burrow", (-20.2, 0.3, 66.0), 11.0, 4),
    ("grindstone_station/key_hall", "false_bottom", (2.0, 0.3, -7.0), 9.0, 7),
    ("harrow_refinery/furnace_floor", "harrow_refinery", (10.0, 1.6, 0.0), 18.0, 6),
    ("harrow_refinery/pier", "harrow_refinery", (52.0, 5.5, 0.0), 14.0, 4),
    ("lantern_gardens/drum_two", "lantern_drum_two", (4.5, 0.3, -34.0), 12.0, 5),
    ("ostrell_bastion/command", "ostrell_bastion", (12.0, 0.3, -12.0), 8.0, 4),
    ("ostrell_bastion/stores", "ostrell_bastion", (-9.8, 0.3, -14.0), 7.0, 3),
    ("patchwork_wheel/salvage_yard", "odd_lot", (3.4, 0.3, 12.0), 9.0, 5),
    ("reefwright_shell/new_chamber", "reefwright_shell", (10.0, 0.0, -29.0), 9.0, 3),
    ("stackhouse/front_desk", "stackhouse", (-3.0, 0.3, -8.0), 9.0, 6),
];

fn main() {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    tl_world::set_outposts(true);
    let library = Library::load(&data).unwrap();
    let stages = Stages::load(&data, &library).unwrap();
    let world = tl_world::World::current();
    let doors = tl_sim::AllDoors::default();
    let around = tl_sim::Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: tl_core::Tick(0) };
    let air = |p: &tl_core::Pose| tl_sim::pressure_at(&around, &tl_foot::FootState::new(p.frame, p.pos, p.up(), 0.0)) > 50_000.0;
    let mut taken: Vec<(&str, DVec3)> = Vec::new();
    println!("// Where simulated residents stand, by the address they are at (see places.ron).\n// Found with `cargo run -p tl-residents --example spots`; the tests hold them clear of walls and of the\n// named characters. Add or move any by hand.\n{{");
    for &(address, building, middle, reach, most) in ZONES {
        let Some(built) = tl_sim::scene().iter().find(|b| b.name == building) else {
            eprintln!("{address}: {building} is not built");
            continue;
        };
        let middle = DVec3::from(middle);
        let n = (reach / 0.2) as i32;
        let walked = rounds(&data, building);
        let mut airless = 0;
        let mut free: Vec<DVec3> = Vec::new();
        for (i, k) in (-n..=n).flat_map(|i| (-n..=n).map(move |k| (i, k))) {
            let at = middle + DVec3::new(f64::from(i), 0.0, f64::from(k)) * 0.2;
            if at.distance(middle) > reach {
                continue;
            }
            // A wheel's floor rises towards its ends, and a table top there is no floor.
            let round = built.place.round;
            let floor = if round > 0.0 { round - (round * round - at.z * at.z).sqrt() } else { at.y };
            let Some(at) = room_at(&built.place, at.with_y(floor)).filter(|p| round == 0.0 || (p.y - floor).abs() < 0.1) else { continue };
            if !air(&built.out(at, glam::DQuat::IDENTITY)) {
                airless += 1;
                continue;
            }
            if clear_of(&stages, building, at).is_none() && walked.iter().all(|w| w.distance(at) > 0.7) {
                free.push(at);
            }
        }
        let found = free.len();
        // In twos: one near the middle and as far from others as can be, and one to talk to.
        let mut here: Vec<(DVec3, f64)> = Vec::new();
        while here.len() < most {
            let room = |p: &DVec3| taken.iter().filter(|(b, _)| *b == building).map(|(_, t)| t.distance(*p)).fold(f64::MAX, f64::min);
            let worth = |p: &DVec3| room(p).min(4.5) - p.distance(middle) * 0.12;
            let Some(a) = free.iter().copied().filter(|p| room(p) > 1.8).max_by(|a, b| worth(a).total_cmp(&worth(b))) else { break };
            taken.push((building, a));
            let friend = free.iter().copied().filter(|p| (1.05..1.45).contains(&p.distance(a)) && taken.iter().filter(|(b, t)| *b == building && *t != a).all(|(_, t)| t.distance(*p) > 1.8));
            let friend = friend.min_by(|p, q| p.distance(middle).total_cmp(&q.distance(middle))).filter(|_| here.len() + 1 < most && here.len() % 3 != 2);
            let face = |from: DVec3, to: DVec3| (-(to.x - from.x)).atan2(-(to.z - from.z)).to_degrees().round();
            if let Some(b) = friend {
                taken.push((building, b));
                here.extend([(a, face(a, b)), (b, face(b, a))]);
            } else {
                here.push((a, face(a, middle)));
            }
        }
        eprintln!("{address}: {} of {most}, {found} to pick from, {airless} without air", here.len());
        println!("    {address:?}: [");
        for (p, yaw) in here {
            println!("        (near: Place({building:?}), at: ({:.1}, {:.2}, {:.1}), yaw: {yaw:.1}),", p.x, p.y, p.z);
        }
        println!("    ],");
    }
    println!("}}");
}

/// Points along the rounds of the people who are only for show.
fn rounds(data: &Path, building: &str) -> Vec<DVec3> {
    let text = std::fs::read_to_string(data.join(format!("../client/assets/places/{building}.json"))).unwrap();
    let all: serde_json::Value = serde_json::from_str(&text).unwrap();
    let at = |s: &serde_json::Value| DVec3::from_array([0, 1, 2].map(|i| s[i].as_f64().unwrap()));
    let mut out = Vec::new();
    for r in all["residents"].as_array().into_iter().flatten() {
        let stops: Vec<DVec3> = r["stops"].as_array().unwrap().iter().map(at).collect();
        out.extend(stops.windows(2).flat_map(|w| (0..=40).map(|i| w[0].lerp(w[1], f64::from(i) / 40.0)).collect::<Vec<_>>()));
        out.extend(stops.first());
    }
    out
}
