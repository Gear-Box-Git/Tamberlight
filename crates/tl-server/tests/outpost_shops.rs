//! Shops at the outposts: what is bought waits beside the pad or goes aboard, and what is brought sells.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{deal::{DealAsk, DealNews, Shop}, msg::*, AccountId, EntityId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Ctx, Jobs};
use tl_ledger::{Ledger, MemoryStorage, Place};
use tl_market::MarketSpec;
use tl_server::{game::{Game, Start}, preview::Preview, save::Kind};
use tl_sim::{ground_under, pads, route::Ways, scene, Built};

type G = Game<MemoryStorage>;
const ANN: AccountId = AccountId(7_000);

fn open(disk: &MemoryStorage) -> G {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let content = || Content::load(&data).unwrap();
    let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), content()).unwrap();
    j.new_player(ANN).unwrap();
    j.grant(Ctx::new(TxId(1), 1), ANN, 2_000_000).unwrap();
    drop(j);
    let mut g = Game::open(disk.clone(), content(), ships, 1_000).unwrap();
    g.start = Start::Flat;
    g.data = Some(data);
    g.market = Some(MarketSpec::standard());
    for p in Preview::open_in(Kind::Solo) {
        g.turn_on(p).unwrap();
    }
    g.join(ANN, "Ann").unwrap();
    g
}
fn run(g: &mut G, seconds: u32) {
    (0..seconds * 30).for_each(|_| g.step(|_, _| Control::None));
}
fn deal(g: &mut G, ask: DealAsk) -> Result<(), Refusal> {
    g.request(ANN, TxId(rand::random()), Action::Deal(ask))
}
fn shop(g: &mut G, place: &str) -> Shop {
    g.take_out();
    deal(g, DealAsk::Shop).unwrap_or_else(|e| panic!("{place}: {e:?}"));
    let news = |(_, m)| if let ToClient::Event(GameEvent::Deal(DealNews::Shop(s))) = m { Some(s) } else { None };
    g.take_out().into_iter().rev().find_map(news).expect("a shop")
}
fn land(g: &mut G, b: &Built) -> bool {
    let FrameId::Body(id) = b.pose.frame else { panic!() };
    // The torn hull at False Bottom is too narrow for a Tern.
    let Some(pad) = pads(id).first().copied().filter(|_| b.name != "false_bottom") else { return false };
    let item = g.jobs().player(ANN).unwrap().first_ship;
    let at = Pose { pos: pad.pos + pad.up() * (ShipSpec::tern().standing_height() - 0.05), ..pad };
    let frame = tl_sim::frame_for(&g.world, &at, false, g.tick());
    let at = g.world.change_frame(&at, &Velocity::default(), frame, g.tick()).unwrap().0;
    let s = g.ship_mut(item).unwrap();
    (s.pose, s.vel, s.visible.gear) = (at, Velocity::default(), 1.0);
    true
}
fn crate_at(g: &G, item: ItemId) -> Option<(EntityId, Pose)> {
    g.crates().crates().find(|(_, c)| c.item == item).map(|(id, c)| (id, c.pose))
}
fn local(b: &Built, p: &Pose) -> DVec3 {
    b.pose.rot.inverse() * (p.pos - b.pose.pos)
}

#[test]
fn every_shop_at_an_outpost_buys_and_sells() {
    let mut g = open(&MemoryStorage::new());
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let (mut tried, mut bad) = (0, vec![]);
    for b in scene().iter().filter(|b| b.is_outpost()) {
        let Some(desk) = b.place.points.iter().find(|p| p.name.starts_with("term_shop")) else { continue };
        let there = land(&mut g, b);
        g.move_person(ANN, b.out(desk.at, DQuat::IDENTITY));
        run(&mut g, 15); // so many requests a minute
        let s = shop(&mut g, b.name);
        // Where its goods come out, if it is a town or the refinery, which have a stock of their own.
        let own = match b.name {
            "harrow_refinery" => Some("harrow_refinery.pad"),
            "sill_camp" => Some("sill_camp.strip"),
            "corrin_yards" => Some("corrin_yards.freight"),
            _ => None,
        };
        assert_eq!((s.outpost.as_deref(), s.furnace), (own.is_none().then_some(b.name), b.name == "harrow_refinery"), "{}", b.name);
        // The cheapest freight that the shop has.
        let freight = |good: &str| !g.jobs().content().goods[good].by_hand;
        let row = s.shelves.iter().filter(|r| !r.buy.is_empty() && r.sell.is_some() && freight(&r.sold_as)).min_by_key(|r| r.buy[0]).unwrap_or_else(|| panic!("{}: bare shelves", b.name));
        let (good, price) = (row.good.clone(), row.buy[0]);
        let had = g.jobs().ledger().credits(ANN);
        if let Err(e) = deal(&mut g, DealAsk::Buy { good: good.clone(), crates: 1, at_most: price, aboard: false }) {
            bad.push(format!("{}: buying {good}: {e:?}", b.name));
            continue;
        }
        assert_eq!(had - g.jobs().ledger().credits(ANN), price, "{}", b.name);
        run(&mut g, 1);
        let mine = shop(&mut g, b.name).crates;
        let [it] = &mine[..] else { panic!("{}: {mine:?}", b.name) };
        let (_, at) = crate_at(&g, it.item).unwrap_or_else(|| panic!("{}: the crate is nowhere", b.name));
        let over = ground_under(&g.world, &at, g.tick()).map_or(f64::MAX, |d| d.height);
        if !(!it.aboard && over.abs() < 0.3 && at.frame == b.pose.frame) {
            bad.push(format!("{}: the crate hangs {over:.2} m over the floor at {}", b.name, local(b, &at)));
        }
        // Somebody can walk there from the desk.
        if Ways::new(b, &[]).route(local(b, &at) + DVec3::new(0.0, 0.0, 1.6), desk.at).is_none() {
            bad.push(format!("{}: no way from the crate at {} to the desk", b.name, local(b, &at)));
        }
        if there {
            // Aboard and off again with the desk, then sold.
            for (aboard, place) in [(true, Place::Ship(ship)), (false, Place::Site(own.map_or_else(|| format!("{}.pad", b.name), Into::into)))] {
                if let Err(e) = deal(&mut g, DealAsk::Shift { items: vec![it.item], aboard }) {
                    bad.push(format!("{}: shifting, aboard {aboard}: {e:?}", b.name));
                }
                assert_eq!(g.jobs().ledger().holder(it.item).unwrap().place, place, "{}", b.name);
            }
        } else {
            assert_eq!(deal(&mut g, DealAsk::Shift { items: vec![it.item], aboard: true }), Err(Refusal::TooFar), "{}: no ship is there", b.name);
        }
        let had = g.jobs().ledger().credits(ANN);
        if let Err(e) = deal(&mut g, DealAsk::Sell { items: vec![it.item], at_least: 1 }) {
            bad.push(format!("{}: selling {good}: {e:?}", b.name));
        }
        let got = g.jobs().ledger().credits(ANN) - had;
        // Nobody earns by standing still.
        assert!(got > 0 && got < price, "{}: {good} bought for {price}, sold for {got}", b.name);
        tried += 1;
    }
    assert!(tried == 29 && bad.is_empty(), "{tried} tried\n{}", bad.join("\n"));
}

/// Somebody who has been round the moons compares the price of one good at four places, each with its age.
#[test]
fn four_places_can_be_compared_once_their_shops_were_visited() {
    let mut g = open(&MemoryStorage::new());
    let mut last = None;
    // The shops of Vantry, Corrin Yards, Sill camp and Corrin Ring.
    for name in ["harrow_garage", "stack_pithead", "stack_needle", "stackhouse"] {
        let b = scene().iter().find(|b| b.name == name).unwrap();
        let desk = b.place.points.iter().find(|p| p.name.starts_with("term_shop")).unwrap();
        g.move_person(ANN, b.out(desk.at, DQuat::IDENTITY));
        // The market's clock moves on every ten minutes: here between the second shop and the third.
        run(&mut g, if last.is_none() { 2 } else { 303 });
        last = Some(shop(&mut g, b.name));
    }
    let s = last.unwrap();
    assert_eq!(s.ports, ["corrin_ring", "corrin_yards", "grindstone_station", "harrow_refinery", "sill_camp", "vantry"]);
    let elsewhere = |good: &str| s.seen.iter().filter(|p| p.good == good).map(|p| (p.place.as_str(), p.age)).collect::<Vec<_>>();
    let all = s.shelves.iter().map(|r| elsewhere(&r.good)).find(|e| e.len() == 3).expect("a good that all four trade in");
    let age = |place: &str| all.iter().find(|p| p.0 == place).unwrap_or_else(|| panic!("{place}: {all:?}")).1;
    assert_eq!((age("vantry"), age("corrin_yards"), age("sill_camp")), (10, 10, 0), "{all:?}");
}

/// The refinery's own furnace, which once only its residents could use.
#[test]
fn ore_melts_at_the_harrow_refinery() {
    let mut g = open(&MemoryStorage::new());
    let b = scene().iter().find(|b| b.name == "harrow_refinery").unwrap();
    assert!(land(&mut g, b));
    let desk = b.place.point("term_shop").unwrap();
    g.move_person(ANN, b.out(desk.at, DQuat::IDENTITY));
    run(&mut g, 2);
    let works = |g: &mut G| {
        g.take_out();
        deal(g, DealAsk::Works).unwrap();
        g.take_out().into_iter().find_map(|(_, m)| if let ToClient::Event(GameEvent::Deal(DealNews::Works(w))) = m { Some(w) } else { None }).expect("the furnace")
    };
    deal(&mut g, DealAsk::Buy { good: "metal_ore".into(), crates: 4, at_most: 1_000_000, aboard: false }).unwrap();
    let w = works(&mut g);
    assert_eq!((w.place.as_str(), w.crates.len(), w.batches.len()), ("harrow_refinery", 4, 0));
    deal(&mut g, DealAsk::Melt { method: "rush".into(), items: w.crates.iter().map(|c| c.item).collect() }).unwrap();
    let batch = works(&mut g).batches.remove(0);
    g.set_now(1_000 + 3_600);
    run(&mut g, 2);
    deal(&mut g, DealAsk::Pour { id: batch.id, aboard: false }).unwrap();
    let plate = shop(&mut g, b.name).crates;
    assert!(!plate.is_empty() && plate.iter().all(|c| c.good.starts_with("hull_plate")), "{plate:?}");
}
