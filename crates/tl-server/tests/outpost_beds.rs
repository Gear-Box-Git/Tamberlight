//! Beds and clinics of the outposts, in the real game with the network left out. A file of its own, because
//! outposts are there for the whole program.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{fight::*, msg::*, person::Limb, AccountId, EntityId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Built, Own};

type G = Game<MemoryStorage>;
const ANN: AccountId = AccountId(7_100);

fn open() -> G {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    g.start = Start::Flat;
    g.turn_on(Preview::Fight).unwrap();
    g.join(ANN, "Ann").unwrap();
    run(&mut g, 3);
    g
}
fn run(g: &mut G, ticks: u32) {
    (0..ticks).for_each(|_| g.step(|_, _| Control::None));
}
fn heard(g: &mut G) -> Vec<FightEvent> {
    g.take_out().into_iter().filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(e)) = m { Some(e) } else { None }).collect()
}
fn feet(g: &G) -> Pose {
    match g.snapshot(ANN).unwrap().1 {
        Some(Own::Person { state, .. }) => state.pose(),
        other => panic!("{other:?}"),
    }
}
fn me(g: &G) -> EntityId {
    match g.snapshot(ANN).unwrap().1 {
        Some(Own::Person { id, .. }) => id,
        other => panic!("{other:?}"),
    }
}
fn place(name: &str) -> &'static Built {
    scene().iter().find(|b| b.name == name).unwrap()
}
/// Lies down there. Says what the bed is called and what its cupboard holds.
fn lie(g: &mut G, b: &Built, point: &str) -> Result<(String, Option<(u32, u32)>), String> {
    g.take_out();
    g.move_person(ANN, b.out(b.place.point(point).unwrap().at + DVec3::Y * 0.05, DQuat::IDENTITY));
    run(g, 3);
    let out = g.take_out();
    let new: Vec<EntityId> = out.into_iter().filter_map(|(_, m)| if let ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } = m { (name == b.name).then_some(id) } else { None }).collect();
    let near = g.sight().look(me(g), &[]);
    let mut all = new.into_iter().chain(near);
    all.find(|i| g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Rest { target: *i, point: point.into() })).is_ok()).ok_or("refused")?;
    run(g, 1);
    heard(g).into_iter().find_map(|e| if let FightEvent::Bed { place, left } = e { Some((place, left)) } else { None }).ok_or("no bed".into())
}
/// Kills her and waits until she is up again. Says where she woke.
fn wake(g: &mut G) -> String {
    g.take_out();
    g.with_fight(|f, h| f.harm_for_test(h, ANN, None, Limb::Head, 400.0));
    for _ in 0..30 * 16 {
        run(g, 1);
        if let Some(place) = heard(g).into_iter().find_map(|e| if let FightEvent::Woke { place } = e { Some(place) } else { None }) {
            return place;
        }
    }
    panic!("never woke");
}
fn stand(g: &mut G, b: &Built) {
    let s = b.place.spawns.iter().find(|s| s.name.starts_with("arrive") || s.name.starts_with("npc") || s.name.starts_with("dock")).unwrap();
    g.move_person(ANN, b.out(s.at, DQuat::IDENTITY));
    run(g, 3);
}

/// The game offered "Lie down and mend" at every one of them, and the server refused. So it did in the crew rooms of hangars.
#[test]
fn every_bed_at_every_outpost_can_be_slept_in() {
    let mut g = open();
    let (mut beds, mut clinics, mut flats, mut bad) = (0, 0, 0, vec![]);
    for b in scene().iter().filter(|b| b.is_outpost() || b.bay.is_some()) {
        for p in b.place.points.iter().filter(|p| p.kind == "bed") {
            beds += 1;
            flats += u32::from(b.bay.is_some());
            match lie(&mut g, b, &p.name) {
                Ok((name, left)) => {
                    clinics += u32::from(left.is_some());
                    if left.is_some_and(|(n, _)| n == 0) || name.ends_with("at ") {
                        bad.push(format!("{} in {}: {name} {left:?}", p.name, b.name));
                    }
                }
                Err(e) => bad.push(format!("{} in {}: {e}", p.name, b.name)),
            }
        }
    }
    assert!(bad.is_empty(), "{} of {beds}:\n{}", bad.len(), bad.join("\n"));
    assert!(beds > 150 && clinics > 40 && flats > 28, "{beds} beds, {clinics} in clinics, {flats} in hangars");
}

#[test]
fn people_wake_at_an_outpost_only_near_a_clinic_or_in_the_bed_they_chose() {
    let mut g = open();
    let (leeward, fort) = (place("ostrell_dust_clinic"), place("ostrell_canyon_fort"));
    // Never been there, and there is no clinic: back to a town, where ships are.
    stand(&mut g, fort);
    assert!(!wake(&mut g).contains("Rimwatch"));
    // A clinic takes in whoever falls beside it, and uses up what it has.
    stand(&mut g, leeward);
    for _ in 0..2 {
        assert_eq!(wake(&mut g), "the clinic at Leeward");
        let woke = feet(&g);
        run(&mut g, 60);
        let now = feet(&g);
        assert!(now.frame == woke.frame && now.pos.distance(woke.pos) < 0.6, "{woke:?} {now:?}");
    }
    let (_, left) = lie(&mut g, leeward, "bed_med_1").unwrap();
    assert!(left.is_some());
    // A bunk they lay down in wakes them near it, but not from another moon.
    let (name, left) = lie(&mut g, fort, "bed_1").unwrap();
    assert_eq!((name.as_str(), left), ("a bunk at Rimwatch", None));
    assert_eq!(wake(&mut g), "a bunk at Rimwatch");
    stand(&mut g, place("ostrell_cold_battery"));
    assert!(!wake(&mut g).contains("Rimwatch"));
    // The hospital wakes those who chose it from anywhere.
    let (name, _) = lie(&mut g, place("lantern_quiet_lawn"), "bed_ward_1").unwrap();
    assert!(name.starts_with("the hospital at "), "{name}");
    g.move_person(ANN, scene()[0].out(scene()[0].place.point("bed_1").unwrap().at, DQuat::IDENTITY));
    run(&mut g, 3);
    assert_eq!(wake(&mut g), name);
}

#[test]
fn every_clinic_sells_dressings() {
    let mut g = open();
    let (mut found, mut bad) = (0, vec![]);
    for b in scene().iter().filter(|b| b.is_outpost()) {
        for p in b.place.points.iter().filter(|p| ["term_clinic", "term_surgery", "term_heal", "term_treatment", "term_medical"].contains(&p.name.as_str())) {
            found += 1;
            g.move_person(ANN, b.out(p.at + DVec3::Y * 0.05, DQuat::IDENTITY));
            run(&mut g, 3);
            let near = g.sight().look(me(&g), &[]);
            g.take_out();
            for i in near {
                let _ = g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Browse { target: i, point: p.name.clone() }));
            }
            run(&mut g, 1);
            if !heard(&mut g).iter().any(|e| matches!(e, FightEvent::Shelf { rows, .. } if rows.iter().any(|r| r.id == "dressing"))) {
                bad.push(format!("{} in {}", p.name, b.name));
            }
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
    assert!(found >= 8, "{found}");
}
