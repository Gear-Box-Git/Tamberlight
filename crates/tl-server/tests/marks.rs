//! Races and surveys in the running game, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, person::ToolHead, AccountId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::FootInput;
use tl_jobs::{marks::{By, Mark}, Content, Fact};
use tl_ledger::MemoryStorage;
use tl_server::{game::Game, preview::Preview};
use tl_world::World;

const ANN: AccountId = AccountId(1000);
type G = Game<MemoryStorage>;

fn content() -> Content {
    let mut c = Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap();
    // Offered at once, not after other work.
    c.jobs.values_mut().filter(|d| d.trial).for_each(|d| d.after = None);
    c
}
fn open(disk: &MemoryStorage, now: u64) -> G {
    let mut g = Game::open(disk.clone(), content(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), now).unwrap();
    g.start = tl_server::game::Start::Seat;
    g.market = Some(tl_market::MarketSpec::standard());
    g.turn_on(Preview::Trade).unwrap();
    g.offer_all_work(true);
    g
}
fn accept(g: &mut G, def: &str) -> u64 {
    let offer = g.jobs().offers(ANN).into_iter().find(|o| o.def == def).unwrap().id;
    g.request(ANN, TxId(rand::random()), Action::AcceptJob { offer }).unwrap();
    offer
}
fn marks(def: &str) -> Vec<Mark> {
    content().marks[def].clone()
}
/// Puts Ann's ship at a pose for a tick. How it is flown there is up to the pilot.
fn fly_to(g: &mut G, at: Pose) {
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let s = g.ship_mut(ship).unwrap();
    (s.pose, s.vel) = (at, Default::default());
    g.step(|_, _| Control::None);
}
fn counts(g: &mut G) -> Vec<u32> {
    g.take_out().into_iter().filter_map(|(_, m)| if let ToClient::Event(GameEvent::JobCount { done, .. }) = m { Some(done) } else { None }).collect()
}

/// No gate is inside a building or the ground, and none is out of a ship's reach of the last.
#[test]
fn every_point_is_in_the_clear() {
    let world = World::tamber();
    for (key, marks) in &content().marks {
        for (i, m) in marks.iter().enumerate() {
            let at = m.pose();
            let ground = tl_sim::ground_under(&world, &at, tl_core::Tick(0));
            match m.by {
                By::Ship => {
                    let far = tl_sim::scene().iter().filter(|b| b.pose.frame == at.frame && b.name != "vantry").map(|b| b.pose.pos.distance(at.pos)).fold(f64::INFINITY, f64::min);
                    assert!(far > 280.0 + m.radius, "{key} {i}: {far} m from a building");
                    assert!(ground.is_none_or(|g| g.height > m.radius + 40.0), "{key} {i}: {ground:?}");
                    if let Some(o) = marks[..i].last() {
                        let apart = o.pose().pos.distance(at.pos);
                        assert!((m.radius * 2.0..1_000.0).contains(&apart), "{key} {i}: {apart} m from the last");
                    }
                }
                By::Scanner => assert!(ground.is_some_and(|g| g.height < 3.0), "{key} {i}: nobody can stand by it, {ground:?}"),
            }
        }
    }
}

#[test]
fn a_race_counts_gates_in_order_and_pays_by_the_clock() {
    let def = "racing_round_the_ring";
    for (seconds, percent) in [(100, 100), (200, 85), (1_000, 50)] {
        let disk = MemoryStorage::new();
        let mut g = open(&disk, 1_000);
        g.join(ANN, "Ann").unwrap();
        g.step(|_, _| Control::None);
        let job = accept(&mut g, def);
        let gates = marks(def);
        let ship = g.jobs().player(ANN).unwrap().first_ship;
        g.tell_jobs(Fact::Left { ship, station: "corrin" });
        assert_eq!(g.jobs().job(job).unwrap().stage, 2);
        g.take_out();
        fly_to(&mut g, gates[3].pose());
        assert!(counts(&mut g).is_empty(), "the fourth gate first is no use");
        for m in &gates[..4] {
            fly_to(&mut g, m.pose());
        }
        assert_eq!(counts(&mut g), [1, 2, 3, 4]);
        // Killed half way round: the gates and the clock are kept.
        drop(g);
        let mut g = open(&disk, 1_000 + seconds);
        g.join(ANN, "Ann").unwrap();
        let seated = g.request(ANN, TxId(rand::random()), Action::ListJobs);
        assert!(seated.is_ok());
        let card = g.take_out().into_iter().find_map(|(_, m)| if let ToClient::Event(GameEvent::Jobs { active, .. }) = m { active.into_iter().next() } else { None }).unwrap();
        assert_eq!((card.stage, card.done), (2, 4));
        let before = g.jobs().ledger().credits(ANN);
        for m in &gates[4..] {
            fly_to(&mut g, m.pose());
        }
        assert!(g.jobs().job(job).is_none());
        assert_eq!(g.jobs().ledger().credits(ANN) - before, g.jobs().content().jobs[def].pay * percent / 100, "after {seconds} s");
    }
}

#[test]
fn a_ship_has_to_stay_for_a_survey() {
    let def = "surveying_the_ring_from_outside";
    let mut g = open(&MemoryStorage::new(), 1_000);
    g.join(ANN, "Ann").unwrap();
    g.step(|_, _| Control::None);
    accept(&mut g, def);
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    g.tell_jobs(Fact::Left { ship, station: "corrin" });
    g.take_out();
    let at = marks(def)[0].pose();
    let away = Pose { pos: at.pos * 2.0, ..at };
    for _ in 0..200 {
        fly_to(&mut g, at);
    }
    fly_to(&mut g, away);
    for _ in 0..200 {
        fly_to(&mut g, at);
    }
    assert!(counts(&mut g).is_empty(), "twice six seconds is not eight");
    for _ in 0..50 {
        fly_to(&mut g, at);
    }
    assert_eq!(counts(&mut g), [1]);
}

#[test]
fn surveys_on_foot_are_done_with_the_scanner() {
    for def in ["surveying_the_cutting", "surveying_tired_concrete"] {
        let mut g = open(&MemoryStorage::new(), 1_000);
        g.join(ANN, "Ann").unwrap();
        g.step(|_, _| Control::None);
        let job = accept(&mut g, def);
        let before = g.jobs().ledger().credits(ANN);
        for (n, m) in marks(def).iter().enumerate() {
            let there = m.pose();
            // From the side that is nearer the middle of the yard or pad, looking at it.
            let middle = if def == "surveying_the_cutting" { DVec3::new(56.0, 0.0, 54.0) } else { DVec3::new(2.0, 0.0, there.pos.z + 2.0) };
            let back = (middle - there.pos).with_y(0.0).normalize() * 2.0;
            let feet = Pose { frame: there.frame, pos: (there.pos + back).with_y(0.0), rot: DQuat::IDENTITY };
            g.move_person(ANN, feet);
            let look = there.pos - (feet.pos + DVec3::Y * 1.6);
            let input = |tool| FootInput { tool: Some(tool), trigger: true, yaw: (-look.x).atan2(-look.z), pitch: (look.y / look.length()).asin(), ..Default::default() };
            for _ in 0..150 {
                g.step(|_, _| Control::Foot(input(ToolHead::Drill)));
            }
            assert_eq!(g.jobs().job(job).unwrap().count(), n as u32, "a drill scans nothing");
            for _ in 0..150 {
                g.step(|_, _| Control::Foot(input(ToolHead::Scan)));
            }
            assert_eq!(g.jobs().job(job).map_or(marks(def).len() as u32, |j| j.count()), n as u32 + 1, "{def} {n}");
        }
        assert_eq!(g.jobs().ledger().credits(ANN) - before, g.jobs().content().jobs[def].pay);
    }
}
