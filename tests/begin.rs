//! Each small ship that a new player can begin with is flown by a bot, out of the hangar at Corrin, over to Oru and
//! down on a pad at Vantry, in the job she comes with. What is done on foot there is tested in
//! `crates/tl-server/tests/marks.rs` and `mining.rs`.

use glam::DQuat;
use std::path::Path;
use tl_bots::{link::Incoming, pilot::{Pilot, Stage}, sim_link::{Quality, SimLink, Wire}};
use tl_core::{calls::ShipAsk, msg::*, AccountId, FrameId, Pose, TxId};
use tl_jobs::{Content, Goal};
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::cabin::{cabin, ship_spec};

const ANN: AccountId = AccountId(1000);

fn fly(start: &str) {
    let content = Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap();
    let s = content.starts.iter().find(|s| s.key == start).unwrap().clone();
    let def = content.jobs[&s.job].clone();
    let ships = [(s.ship.clone(), ship_spec(&s.ship).unwrap().clone())].into();
    let mut g = Game::open(MemoryStorage::new(), content, ships, 1_000).unwrap();
    g.start = Start::Hall;
    g.market = Some(tl_market::MarketSpec::standard());
    g.turn_on(Preview::Trade).unwrap();
    g.join(ANN, "Ann").unwrap();
    g.request(ANN, TxId(1), Action::Begin { start: start.into() }).unwrap();
    let item = g.jobs().player(ANN).unwrap().first_ship;
    // Up from the store, into a hangar of her size.
    g.request(ANN, TxId(9), Action::Ships(ShipAsk::Call { ship: item, at_most: 0 })).unwrap();
    for _ in 0..450 {
        g.step(|_, _| Control::None);
    }
    let (id, her) = g.ship(item).map(|(id, s)| (id, s.pose)).unwrap();
    let bay = tl_sim::scene().iter().filter(|b| b.pose.frame == her.frame && b.place.spawn("hangar").is_some());
    let bay = bay.min_by(|a, b| a.pose.pos.distance(her.pos).total_cmp(&b.pose.pos.distance(her.pos))).unwrap();
    let floor = bay.place.spawn("hangar").unwrap().at;
    g.move_person(ANN, Pose { pos: bay.pose.pos + bay.pose.rot * floor, ..bay.pose });
    for _ in 0..150 {
        g.step(|_, _| Control::None); // a passenger comes aboard
    }
    let inside = cabin(&s.ship).unwrap();
    let at = |pos| Pose { frame: FrameId::Interior(id), pos, rot: DQuat::IDENTITY };
    // The courier's crate goes in the first place that takes it.
    if def.crates > 0 {
        let out = g.take_out();
        let box_id = out.iter().find_map(|(_, m)| if let ToClient::Spawn { id, kind: EntityKind::Crate { .. }, .. } = m { Some(*id) } else { None });
        let box_id = box_id.or_else(|| (0..5_000).map(tl_core::EntityId).find(|id| g.crates().get(*id).is_some())).expect("a crate beside her");
        let lies = g.crates().get(box_id).unwrap().pose;
        g.move_person(ANN, Pose { pos: lies.pos + lies.rot * glam::DVec3::X * 1.2, ..lies });
        for _ in 0..10 {
            g.step(|_, _| Control::None);
        }
        g.request(ANN, TxId(2), Action::PickUp { item: box_id }).unwrap();
        g.move_person(ANN, at(inside.entries[0].pos.with_x(0.0).with_y(inside.crates[0].pos.y)));
        for _ in 0..10 {
            g.step(|_, _| Control::None);
        }
        g.request(ANN, TxId(3), Action::Place { pose: at(inside.crates[0].pos), strap: true }).unwrap();
        for _ in 0..30 {
            g.step(|_, _| Control::None);
        }
    }
    g.move_person(ANN, at(inside.seat("seat_pilot").unwrap().pos));
    g.request(ANN, TxId(4), Action::Interact { target: id, point: "seat_pilot".into() }).unwrap();

    let mut bot = Pilot::only_flying();
    bot.other_work = true;
    let (mut wire, mut seq) = (Wire::new(Quality::GOOD, 7), 0);
    let mut held = Control::None;
    let mut now = 0;
    while bot.stage != Stage::Landed {
        now += 1;
        let her = g.ship(item).unwrap().1;
        assert!(now < 30 * 2400, "{start}: {:?} at {:?}, {:?}", bot.stage, her.pose, bot.refusals);
        let (mut joined, was_up) = (false, wire.up);
        bot.step(now, &mut SimLink { now, wire: &mut wire, seq: &mut seq, joined: &mut joined });
        if joined && !was_up {
            g.join(ANN, "Ann").unwrap();
        }
        let (inputs, requests) = wire.at_server(now);
        if let Some(i) = inputs.into_iter().max_by_key(|i| i.tick) {
            held = i.control;
        }
        for r in requests {
            let result = g.request(ANN, TxId(1_000 + u128::from(r.seq)), r.action);
            wire.to_client(now, Incoming::Msg(ToClient::Reply { seq: r.seq, result }));
        }
        g.step(|_, _| held.clone());
        for (_, m) in g.take_out() {
            wire.to_client(now, Incoming::Msg(m));
        }
        if now % 2 == 0 {
            if let Some((snap, _)) = g.snapshot(ANN) {
                wire.to_client(now, Incoming::Snapshot(snap));
            }
        }
    }
    let her = g.ship(item).unwrap().1;
    let fuel = her.fuel / ship_spec(&s.ship).unwrap().fuel_capacity;
    println!("{start}: {} down after {} s with {:.0}% fuel, hull {:.3}", s.ship, now / 30, fuel * 100.0, her.hull);
    assert_eq!(her.hull, 1.0, "{start}");
    assert!(fuel > 0.4, "{start}: {fuel} of a tank is not enough to come home");
    let job = g.jobs().jobs_of(ANN).next().expect("still hers to finish");
    let goal = &def.steps[usize::from(job.stage)].goal;
    assert!(matches!(goal, Goal::Deliver | Goal::Do(..)) && usize::from(job.stage) > 5, "{start}: still to {goal:?}");
}

#[test]
fn the_courier_gets_down_to_vantry() {
    fly("courier");
}
#[test]
fn the_miner_gets_down_to_vantry() {
    fly("miner");
}
#[test]
fn the_repairer_gets_down_to_vantry() {
    fly("repairer");
}
#[test]
fn the_surveyor_gets_down_to_vantry() {
    fly("surveyor");
}
#[test]
fn the_pilot_for_hire_gets_down_to_vantry() {
    fly("pilot");
}
