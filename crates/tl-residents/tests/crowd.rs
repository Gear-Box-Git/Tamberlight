//! The simulated residents as players see them: real spots in the built world, and people who come and go.

use glam::{DQuat, DVec3};
use std::{collections::BTreeSet, path::Path};
use tl_core::{FrameId, Pose, Tick};
use tl_residents::crowd::{clear_of, looks, Awake, Crowd};
use tl_residents::stage::Near;
use tl_residents::{Library, Population, Stages};
use tl_world::World;

fn library() -> Library {
    tl_world::set_outposts(true);
    Library::load(&data()).unwrap()
}
fn data() -> std::path::PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}

#[test]
fn every_spot_is_a_place_to_stand_clear_of_the_named_characters() {
    let library = library();
    let stages = Stages::load(&data(), &library).unwrap();
    let world = World::current();
    let doors = tl_sim::AllDoors::default();
    let around = tl_sim::Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(0) };
    let from = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
    let stands = &library.setting.stands;
    assert!(stands.len() > 100, "{}", stands.len());
    let mut wrong = Vec::new();
    for s in stands {
        let pose = s.spot.pose(&world, &from, Tick(0)).unwrap_or_else(|| panic!("{s:?} is not in the world"));
        let mut who = tl_foot::FootState::new(pose.frame, pose.pos, pose.up(), 0.0);
        let air = tl_sim::pressure_at(&around, &who);
        for _ in 0..15 {
            tl_sim::step_person(&mut who, &Default::default(), &around);
        }
        let moved = who.pos.distance(pose.pos);
        if moved > 0.1 || air < 50_000.0 {
            wrong.push(format!("{} {:?}: moved {moved:.2} m, {air:.0} Pa", s.address, s.spot.at));
        }
        let Near::Place(building) = &s.spot.near else { panic!("{s:?} is not in a building") };
        wrong.extend(clear_of(&stages, building, s.spot.at.into()).map(|what| format!("{} {:?} is in the way of {what}", s.address, s.spot.at)));
        let crowded = stands.iter().any(|o| o != s && o.spot.near == s.spot.near && DVec3::from(o.spot.at).distance(s.spot.at.into()) < 0.9);
        if crowded {
            wrong.push(format!("{} {:?} has somebody on it already", s.address, s.spot.at));
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

#[test]
fn those_who_stay_keep_their_place_and_nobody_is_seen_twice() {
    let library = library();
    let setting = &library.setting;
    let people = Population::new(setting, 7);
    let spots: Vec<u16> = (0u16..).zip(&setting.stands).filter(|(_, s)| s.address.starts_with("corrin_ring/")).map(|(i, _)| i).collect();
    let mut hangars = [Crowd::default(), Crowd::default(), Crowd::default(), Crowd::default()];
    let (mut kept, mut walked, mut left, mut most) = (0, 0, 0, 0);
    for minute in 0..tl_residents::residents::DAY {
        let awake = Awake::at(&people, setting, minute);
        let here: BTreeSet<u32> = people.awake(setting, minute).filter(|(_, at)| at.starts_with("corrin_ring/")).map(|(r, _)| r.id).collect();
        let mut seen = BTreeSet::new();
        for (which, crowd) in (0..).zip(&mut hangars) {
            let before = crowd.clone();
            crowd.refresh(setting, &awake, &spots, which, 4, minute);
            for (spot, who) in crowd.iter() {
                assert!(seen.insert(who), "{who} is in two places");
                let _ = spot;
                assert!(here.contains(&who), "{who} is not at Corrin");
            }
            for (spot, who) in before.iter() {
                match crowd.spot_of(who) {
                    Some(s) if s == spot => kept += 1,
                    Some(_) => walked += 1,
                    None => left += 1,
                }
            }
        }
        most = most.max(seen.len());
    }
    assert!(most > 40, "only {most} seen");
    // Somebody is always on their way, and most stand long enough to be talked to.
    assert!(walked > left && left > 0, "{walked} walked, {left} left");
    assert!((15..40).contains(&(kept / (walked + left))), "{kept} kept, {walked} walked, {left} left");
}

#[test]
fn bodies_suit_names() {
    let library = library();
    let people = Population::new(&library.setting, 7);
    let mut seen = BTreeSet::new();
    for r in people.people() {
        let name = people.name(&library.setting, r);
        let (body, ..) = looks(&library.setting, r.id, &name);
        let woman = library.setting.rules.women.iter().any(|w| name.starts_with(&format!("{w} ")));
        assert_eq!(body.starts_with('f'), woman, "{name}");
        seen.insert(body);
    }
    assert_eq!(seen.len(), 4);
}

/// Those who lean have a wall at their back, and those who only walk about for show (`client/places/rounds.json`) go
/// through nothing and nobody.
#[test]
fn walls_are_there_to_lean_on_and_rounds_are_clear() {
    let library = library();
    let stages = Stages::load(&data(), &library).unwrap();
    let stands = &library.setting.stands;
    let solid = |place: &tl_sim::place::Place, p: DVec3| {
        place.colliders.iter().any(|b| b.at.distance(p) < b.half.length() + 0.1 && matches!(b.nearest(p), tl_sim::place::Nearest::Inside { .. }))
    };
    let find = |name: &str| &tl_sim::scene().iter().find(|b| b.name == name).unwrap_or_else(|| panic!("no place {name}")).place;
    let mut wrong = Vec::new();
    for s in stands.iter().filter(|s| s.busy == tl_residents::stage::Busy::Lean) {
        let Near::Place(name) = &s.spot.near else { continue };
        let back = DVec3::Z.rotate_y(s.spot.yaw.to_radians());
        let at = DVec3::from(s.spot.at) + DVec3::Y * 1.1;
        let wall = f64::from(tl_foot::anim::WALL);
        if solid(find(name), at + back * (wall - 0.02)) || !solid(find(name), at + back * (wall + 0.12)) {
            wrong.push(format!("{name} {:?} leans on nothing, or in the wall", s.spot.at));
        }
    }
    let rounds: std::collections::BTreeMap<String, Vec<serde_json::Value>> =
        serde_json::from_str(&std::fs::read_to_string(data().join("../client/places/rounds.json")).unwrap()).unwrap();
    assert!(rounds.len() > 5);
    for (name, all) in &rounds {
        for r in all {
            let stops: Vec<DVec3> = r["stops"].as_array().unwrap().iter().map(|s| DVec3::from_array([0, 1, 2].map(|i| s[i].as_f64().unwrap()))).collect();
            for w in stops.windows(2) {
                for i in 0..=40 {
                    let p = w[0].lerp(w[1], f64::from(i) / 40.0);
                    if [0.4, 1.0, 1.6].iter().any(|y| solid(find(name), p + DVec3::Y * *y)) {
                        wrong.push(format!("{name}: somebody walks through a wall at {p:.2}"));
                    }
                    let met = stands.iter().any(|s| matches!(&s.spot.near, Near::Place(n) if n == name) && DVec3::from(s.spot.at).distance(p) < 0.9);
                    if met || clear_of(&stages, name, p).is_some() {
                        wrong.push(format!("{name}: somebody walks into another at {p:.2}"));
                    }
                }
            }
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

/// The arrivals hall is a piece of a turning wheel. People stood aslant to its floor, and on its tables.
#[test]
fn on_a_wheel_everyone_stands_on_the_floor_and_straight_towards_the_axle() {
    let world = tl_world::World::current();
    let hall = tl_sim::scene().iter().find(|b| b.name == "corrin_hall").unwrap();
    let round = hall.place.round;
    assert!(round > 100.0);
    let library = library();
    let stages = Stages::load(&data(), &library).unwrap();
    let named = stages.looks.values().filter_map(|l| l.home.as_ref());
    let mut seen = 0;
    for s in library.setting.stands.iter().map(|s| &s.spot).chain(named).filter(|s| matches!(&s.near, Near::Place(p) if p == "corrin_hall")) {
        let at = DVec3::from(s.at);
        let axle = DVec3::new(at.x, round, 0.0);
        assert!((axle.distance(at) - round).abs() < 0.1, "{s:?} is {:.2} m over the floor", round - axle.distance(at));
        let pose = s.pose(&world, &hall.pose, Tick(0)).unwrap();
        let up: DVec3 = hall.pose.rot.inverse() * pose.up();
        assert!(up.dot((axle - at).normalize()) > 0.9999, "{s:?} leans");
        seen += 1;
    }
    assert!(seen > 35, "{seen}");
}

/// 46 outposts had pads, desks and beds, and nobody in them.
#[test]
fn somebody_is_about_at_every_outpost_at_any_hour() {
    let library = library();
    let setting = &library.setting;
    let people = Population::new(setting, 7);
    let name = |near: &Near| if let Near::Place(n) = near { n.clone() } else { String::new() };
    // Nobody has lived in these for a long time.
    let ruins = ["first_landing", "the_patience"];
    let outposts: Vec<_> = tl_sim::scene().iter().filter(|b| b.is_outpost() && b.bay.is_none() && !ruins.contains(&b.name)).map(|b| b.name).collect();
    assert!(outposts.len() > 50, "{}", outposts.len());
    let spots = |o: &str| (0u16..).zip(&setting.stands).filter(|(_, s)| name(&s.spot.near) == o).map(|(i, _)| i).collect::<Vec<u16>>();
    // What is there, its spots, who is seen, how many at most, and for how long there is nobody.
    let mut all: Vec<_> = outposts.iter().map(|o| (*o, spots(o), Crowd::default(), 0, 0)).collect();
    const STEP: usize = 10;
    for minute in (0..tl_residents::residents::DAY).step_by(STEP) {
        let awake = Awake::at(&people, setting, minute);
        for (_, spots, crowd, most, empty) in &mut all {
            crowd.refresh(setting, &awake, spots, 0, 1, minute);
            let here = crowd.iter().count();
            (*empty, *most) = (*empty + if here == 0 { STEP } else { 0 }, here.max(*most));
        }
    }
    // Two or three people may all be asleep for a while.
    let wrong: Vec<_> = all.iter().filter(|a| a.3 < 2 || a.4 > 6 * 60).map(|a| format!("{}: up to {} seen, nobody for {} minutes", a.0, a.3, a.4)).collect();
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

/// The seven new ship halls and Vantry's stood empty when they opened.
#[test]
fn somebody_waits_in_every_ship_hall_at_any_hour() {
    let library = library();
    let setting = &library.setting;
    let people = Population::new(setting, 7);
    let halls: std::collections::BTreeSet<_> = setting.stands.iter().map(|s| s.address.as_str()).filter(|a| a.ends_with("/ship_hall")).collect();
    // Every port with ship desks but Corrin, whose hall has other names for its corners.
    let with_desks = tl_sim::scene().iter().filter(|b| b.name != "corrin_hall" && b.place.point("term_call_1").is_some()).count();
    assert_eq!(halls.len(), with_desks, "{halls:?}");
    for hall in halls {
        let spots: Vec<u16> = (0u16..).zip(&setting.stands).filter(|(_, s)| s.address == hall).map(|(i, _)| i).collect();
        for s in spots.iter().map(|s| &setting.stands[usize::from(*s)].spot) {
            let b = tl_sim::scene().iter().find(|b| matches!(&s.near, Near::Place(n) if b.name == n)).unwrap();
            let town = b.name == "vantry_hall"; // Oru has air of its own
            assert!(town || b.place.keeps_air(DVec3::from(s.at) + DVec3::Y), "no air at {hall} at {:?}", s.at);
        }
        let mut crowd = Crowd::default();
        let (mut sum, mut least, mut looks) = (0, usize::MAX, 0);
        for minute in (0..tl_residents::residents::DAY).step_by(20) {
            crowd.refresh(setting, &Awake::at(&people, setting, minute), &spots, 0, 1, minute);
            let here = crowd.iter().count();
            (sum, least, looks) = (sum + here, least.min(here), looks + 1);
        }
        println!("{hall}: {least} at least, {:.1} on average, room for {}", sum as f64 / f64::from(looks), spots.len());
        assert!(least >= 1 && sum >= 2 * looks as usize, "{hall}: {least} at least, {sum} in {looks} looks");
    }
}
