//! Finds places for residents to stand, for every address below that has none yet in
//! `data/characters/setting/spots.ron`, and adds them to that file. To have an address done again, take it out first.
//! `cargo run --release -p tl-residents --example spots`
//! Then run the example `busy` for the buildings it names.
//! Each address has a middle and a reach; what comes out is on a floor, clear of walls, doors, desks,
//! named characters and the crates of the stories.

use glam::DVec3;
use std::{fmt::Write, path::Path};
use tl_residents::{crowd::{clear_of, room_at}, stage::Near, Library, Stages};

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
    ("vantry/tram", "vantry", (31.0, 6.0, 78.0), 7.0, 5),
    ("corrin_yards/harrow_yard", "corrin_yards", (0.0, 0.0, -52.0), 26.0, 12),
    ("corrin_yards/harrow_office", "corrin_yards", (31.0, 0.3, -18.0), 8.0, 4),
    ("corrin_yards/committee_room", "corrin_yards", (-38.0, 0.3, -21.0), 11.0, 8),
    ("corrin_yards/slow_lorry", "corrin_yards", (-127.0, 0.0, 0.0), 10.0, 4),
    ("corrin_yards/bunkhouses", "corrin_yards", (-87.5, 0.3, -18.0), 8.0, 6),
    ("corrin_yards/ship_hall", "corrin_yards", (3.0, 0.3, 21.0), 12.0, 12),
    ("corrin_yards/square", "corrin_yards", (0.0, 0.0, 0.0), 14.0, 9),
    ("corrin_yards/canteen", "corrin_yards", (71.0, 0.3, 18.5), 7.0, 7),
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

/// The same for outposts: the building is the first half of the address, and people stand around what there is to
/// use there, in the same room. Address, points, how many at most.
type Room = (&'static str, &'static [&'static str], usize);
const ROOMS: &[Room] = &[
    ("ostrell_canyon_fort/gate", &["term_repair", "term_prisoner", "bay_gate"], 4),
    ("ostrell_canyon_fort/hall", &["term_shop", "term_jobs"], 4),
    ("ostrell_canyon_fort/bunks", &["bed_1"], 4),
    ("ostrell_high_watch/watch", &["term_relay", "term_power"], 2),
    ("ostrell_high_watch/desk", &["term_jobs"], 2),
    ("ostrell_high_watch/bunks", &["bed_1"], 1),
    ("ostrell_dust_clinic/ward", &["bed_med_1", "bed_med_3", "bed_med_5", "term_surgery"], 4),
    ("ostrell_dust_clinic/triage", &["term_jobs", "term_shop"], 4),
    ("ostrell_dust_clinic/bunks", &["bed_1"], 4),
    ("ostrell_ice_shelter/stores", &["term_supplies", "term_beacon"], 2),
    ("ostrell_ice_shelter/stove", &["bed_1"], 2),
    ("ostrell_cold_battery/front", &["term_shop", "term_jobs"], 2),
    ("ostrell_cold_battery/den", &["bed_1", "term_stash"], 2),
    ("ostrell_motor_pool/bays", &["term_repair", "bay_north_1", "bay_south_1", "lift_hoist"], 3),
    ("ostrell_motor_pool/office", &["term_office", "term_shop", "term_jobs"], 3),
    ("ostrell_motor_pool/bunks", &["bed_1"], 1),
    ("reefwright_spire/instruments", &["term_weather"], 2),
    ("reefwright_spire/table", &["term_jobs"], 2),
    ("reefwright_spire/bunks", &["bed_1"], 1),
    ("reefwright_terraces/terraces", &["term_shop", "term_jobs"], 3),
    ("reefwright_terraces/house", &["bed_2"], 3),
    ("reefwright_terraces/bunks", &["bed_1"], 1),
    ("reefwright_fan/bays", &["term_repair", "bay_1", "bay_3"], 3),
    ("reefwright_fan/counter", &["term_shop", "term_jobs"], 3),
    ("reefwright_fan/bunks", &["bed_1", "bed_2"], 1),
    ("reefwright_limpet/ward", &["term_clinic", "bed_2", "bed_5"], 3),
    ("reefwright_limpet/desk", &["term_jobs"], 3),
    ("reefwright_limpet/staff", &["bed_staff_1", "bed_staff_3"], 3),
    ("reefwright_cowrie/stores", &["term_supplies", "term_help"], 2),
    ("reefwright_cowrie/stove", &["bed_2"], 2),
    ("reefwright_urchin/relay", &["term_relay", "term_parts"], 2),
    ("reefwright_urchin/table", &["term_jobs"], 2),
    ("reefwright_urchin/bunks", &["bed_1"], 1),
    ("reefwright_husk/counter", &["term_fence", "term_jobs"], 3),
    ("reefwright_husk/hold", &["term_stash", "bed_2"], 3),
    ("reefwright_husk/bunks", &["bed_1", "bed_3"], 1),
    ("harrow_pithead/face", &["term_assay", "lift_cage", "term_winder"], 4),
    ("harrow_pithead/hut", &["term_jobs"], 4),
    ("harrow_pithead/bunks", &["bed_1", "bed_2"], 4),
    ("harrow_depot/docks", &["bay_dock_1", "bay_dock_2", "bay_dock_3", "bay_dock_4", "term_scale"], 4),
    ("harrow_depot/office", &["term_manifest", "term_jobs"], 4),
    ("harrow_depot/bunks", &["bed_1"], 4),
    ("harrow_relay_nineteen/relay", &["term_relay", "term_signal_lamp"], 2),
    ("harrow_relay_nineteen/records", &["term_records"], 2),
    ("harrow_relay_nineteen/bunks", &["bed_1"], 1),
    ("harrow_breakers/shed", &["term_repair", "door_shed"], 3),
    ("harrow_breakers/bunk", &["bed_1", "term_jobs"], 3),
    ("harrow_ice_rig/rig", &["term_control", "term_repair", "term_drill"], 3),
    ("harrow_ice_rig/bunks", &["term_jobs", "bed_1", "bed_2"], 3),
    ("harrow_garage/bays", &["term_repair", "bay_1", "bay_3"], 3),
    ("harrow_garage/cafe", &["term_cafe", "term_shop", "term_jobs"], 3),
    ("harrow_storm_shelter/radio", &["term_radio", "term_weather"], 2),
    ("harrow_storm_shelter/beds", &["bed_1", "bed_3", "term_medical", "bed_2"], 2),
    ("lantern_quiet_lawn/ward", &["term_treatment", "bed_ward_2", "bed_ward_8"], 4),
    ("lantern_quiet_lawn/lawn", &["seat_lawn_1", "seat_lawn_3"], 4),
    ("lantern_quiet_lawn/reception", &["term_reception"], 4),
    ("lantern_long_acre/hall", &["term_farm_jobs", "term_farm_sales"], 4),
    ("lantern_long_acre/house", &["bed_2"], 4),
    ("lantern_long_acre/bunks", &["bed_1"], 4),
    ("lantern_sunken_acre/acre", &["term_growers"], 3),
    ("lantern_sunken_acre/pool", &["seat_pool"], 3),
    ("lantern_sunken_acre/porch", &["bed_1"], 3),
    ("lantern_seed_vault/vault", &["term_first_tray"], 2),
    ("lantern_seed_vault/shelter", &["term_radio", "bed_2"], 2),
    ("lantern_warm_pools/watch", &["term_weather"], 2),
    ("lantern_warm_pools/pool", &["seat_pool"], 2),
    ("lantern_warm_pools/bunks", &["bed_1", "bed_2"], 1),
    ("stack_halfway/desk", &["term_shop", "term_jobs", "term_weather"], 4),
    ("stack_halfway/diner", &["term_food"], 4),
    ("stack_halfway/rooms", &["bed_7"], 4),
    ("stack_pound/customs", &["term_customs", "term_shop", "term_jobs"], 3),
    ("stack_pound/cabin", &["term_watch", "bed_1"], 3),
    ("stack_pithead/face", &["term_belts", "lift_cage", "term_repair"], 4),
    ("stack_pithead/canteen", &["term_food", "term_shop", "term_jobs"], 4),
    ("stack_pithead/bunks", &["bed_1"], 4),
    ("stack_breakers/yard", &["term_repair", "term_scale"], 3),
    ("stack_breakers/office", &["term_shop", "term_jobs"], 3),
    ("stack_breakers/bunks", &["bed_1"], 1),
    ("stack_clinic/ward", &["term_heal", "bed_2", "bed_5", "term_surgery"], 3),
    ("stack_clinic/hall", &["term_shop", "term_jobs"], 3),
    ("stack_clinic/staff", &["bed_7"], 3),
    ("stack_greens/tubes", &["term_farm", "term_fish"], 4),
    ("stack_greens/packing", &["term_shop", "term_jobs", "term_repair"], 4),
    ("stack_greens/home", &["bed_1", "bed_2"], 4),
    ("stack_needle/radio", &["term_relay"], 3),
    ("stack_needle/store", &["term_shop", "term_jobs"], 2),
    ("burrow_cellars/cellar", &["term_shop", "term_jobs", "term_repair"], 3),
    ("burrow_cellars/home", &["bed_1", "bed_2"], 3),
    ("burrow_through/garage", &["term_repair", "bay_1", "term_jobs"], 3),
    ("burrow_through/home", &["bed_1", "bed_3", "bed_4"], 3),
    ("burrow_ledges/ward", &["term_clinic", "term_surgery", "bed_5b"], 4),
    ("burrow_ledges/medicines", &["term_medicines", "term_jobs"], 4),
    ("burrow_ledges/rooms", &["bed_8a", "bed_8b"], 4),
    ("picked_clean/yard", &["term_scale", "term_press"], 3),
    ("picked_clean/office", &["term_shop", "term_ledger"], 3),
    ("picked_clean/bunks", &["bed_1"], 1),
    ("slow_puncture/garage", &["term_repair"], 2),
    ("slow_puncture/shop", &["term_shop"], 2),
    ("slow_puncture/bunks", &["bed_1"], 1),
    ("second_crop/rows", &["job_tend_1", "job_tend_3", "job_tend_5"], 3),
    ("second_crop/market", &["term_market", "term_jobs", "term_farm"], 3),
    ("second_crop/house", &["bed_1", "bed_3"], 3),
    ("keel_up/rescue", &["term_rescue"], 2),
    ("keel_up/table", &["seat_1", "seat_2"], 2),
    ("keel_up/loft", &["bed_1", "bed_7"], 2),
    ("windfall/instruments", &["term_weather"], 2),
    ("windfall/bunk", &["bed_1"], 2),
    ("tall_story/relay", &["term_relay", "seat_relay"], 2),
    ("tall_story/power", &["term_power"], 2),
    ("tall_story/bunk", &["bed_1"], 2),
    ("ostrell_picket/booth", &["term_scan", "term_customs"], 3),
    ("ostrell_picket/hall", &["term_jobs"], 3),
    ("ostrell_picket/bunks", &["bed_1"], 1),
    ("lantern_high_table/kitchen", &["term_shop", "term_jobs"], 3),
    ("lantern_high_table/tables", &["seat_table_1", "seat_table_2", "seat_table_3"], 3),
    ("lantern_high_table/sleep", &["bed_2", "bed_4"], 3),
    ("lantern_lost_drum/camp", &["term_fence", "term_quiet_jobs"], 2),
    ("lantern_lost_drum/fire", &["bed_2"], 2),
    ("burrow_prospect/claim", &["term_claim", "term_repair"], 2),
    ("burrow_prospect/home", &["bed_1", "bed_2"], 2),
    ("burrow_listener/post", &["term_relay", "term_repair"], 2),
    ("burrow_listener/home", &["bed_1", "bed_2"], 2),
    ("burrow_old_four/counter", &["term_fence"], 2),
    ("burrow_old_four/den", &["term_vault"], 2),
    ("burrow_hollow/desk", &["term_shop", "term_jobs", "term_repair"], 4),
    ("burrow_hollow/hall", &["bed_3", "bed_12", "bed_20"], 4),
];

/// Nothing solid between two people's chests.
fn sees(place: &tl_sim::place::Place, a: DVec3, b: DVec3) -> bool {
    let n = (a.distance(b) / 0.15).ceil() as i32;
    (0..=n).map(|i| a.lerp(b, f64::from(i) / f64::from(n.max(1))) + DVec3::Y * 1.45).all(|p| place.colliders.iter().filter(|c| c.at.distance(p) < c.half.length() + 0.1).all(|c| !matches!(c.nearest(p), tl_sim::place::Nearest::Inside { .. })))
}

/// A building, its busy, the circles it may stand in, and how many spots it wants.
type Wanted = (&'static str, &'static str, Vec<(DVec3, f64)>, usize);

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
    for s in &library.setting.stands {
        let Near::Place(name) = &s.spot.near else { continue };
        taken.push((name, s.spot.at.into()));
    }
    let known = |address: &str| library.setting.stands.iter().any(|s| s.address == address);
    let (mut out, mut done) = (String::new(), std::collections::BTreeSet::new());
    let mut all: Vec<Wanted> = ZONES.iter().map(|&(a, b, m, r, n)| (a, b, vec![(m.into(), r)], n)).collect();
    for &(address, points, most) in ROOMS {
        let building = address.split('/').next().unwrap();
        let place = &tl_sim::scene().iter().find(|b| b.name == building).unwrap_or_else(|| panic!("no {building}")).place;
        let at = |n: &&str| (place.point(n).unwrap_or_else(|| panic!("{building} has no {n}")).at, 5.0);
        all.push((address, building, points.iter().map(at).collect(), most));
    }
    for (address, building, middles, most) in all {
        if known(address) {
            continue;
        }
        let Some(built) = tl_sim::scene().iter().find(|b| b.name == building) else {
            eprintln!("{address}: {building} is not built");
            continue;
        };
        let walked = rounds(&data, building);
        let mut airless = 0;
        let mut free: Vec<DVec3> = Vec::new();
        for (middle, i, k) in middles.iter().flat_map(|&(m, r)| {
            let n = (r / 0.2) as i32;
            (-n..=n).flat_map(move |i| (-n..=n).map(move |k| (m, i, k)))
        }) {
            let reach = middles[0].1;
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
            // Round a desk, only where somebody at it could be seen, and not on a step or a roof.
            if ROOMS.iter().any(|r| r.0 == address) && ((at.y - middle.y).abs() > 0.3 || !sees(&built.place, at, middle)) {
                continue;
            }
            if clear_of(&stages, building, at).is_none() && walked.iter().all(|w| w.distance(at) > 0.7) {
                free.push(at);
            }
        }
        let found = free.len();
        let near = |p: &DVec3| middles.iter().copied().min_by(|a, b| a.0.distance(*p).total_cmp(&b.0.distance(*p))).unwrap().0;
        // In twos: one near the middle and as far from others as can be, and one to talk to.
        let mut here: Vec<(DVec3, f64)> = Vec::new();
        while here.len() < most {
            let room = |p: &DVec3| taken.iter().filter(|(b, _)| *b == building).map(|(_, t)| t.distance(*p)).fold(f64::MAX, f64::min);
            let worth = |p: &DVec3| room(p).min(4.5) - p.distance(near(p)) * 0.12;
            let Some(a) = free.iter().copied().filter(|p| room(p) > 1.8).max_by(|a, b| worth(a).total_cmp(&worth(b))) else { break };
            taken.push((building, a));
            let friend = free.iter().copied().filter(|p| (1.05..1.45).contains(&p.distance(a)) && taken.iter().filter(|(b, t)| *b == building && *t != a).all(|(_, t)| t.distance(*p) > 1.8));
            let friend = friend.min_by(|p, q| p.distance(near(p)).total_cmp(&q.distance(near(q)))).filter(|_| here.len() + 1 < most && here.len() % 3 != 2);
            let face = |from: DVec3, to: DVec3| (-(to.x - from.x)).atan2(-(to.z - from.z)).to_degrees().round();
            if let Some(b) = friend {
                taken.push((building, b));
                here.extend([(a, face(a, b)), (b, face(b, a))]);
            } else {
                here.push((a, face(a, near(&a))));
            }
        }
        eprintln!("{address}: {} of {most}, {found} to pick from, {airless} without air", here.len());
        if here.is_empty() {
            continue;
        }
        done.insert(building);
        writeln!(out, "    {address:?}: [").unwrap();
        for (p, yaw) in here {
            writeln!(out, "        (near: Place({building:?}), at: ({:.2}, {:.2}, {:.2}), yaw: {yaw:.1}),", p.x, p.y, p.z).unwrap();
        }
        out.push_str("    ],\n");
    }
    let file = data.join("characters/setting/spots.ron");
    let text = std::fs::read_to_string(&file).unwrap();
    std::fs::write(&file, format!("{}{out}}}\n", text.trim_end().strip_suffix('}').unwrap())).unwrap();
    println!("{}", done.into_iter().collect::<Vec<_>>().join(" "));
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
