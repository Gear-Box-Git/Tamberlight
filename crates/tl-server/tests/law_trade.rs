//! Where trade and the law meet: the area's tax, and goods that are not yours to have.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{deal::{DealAsk, DealNews, Shop}, fight::FightAction, msg::*, person::Limb, AccountId, EntityId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{derive_id, Entry, Holder, MemoryStorage, Place};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::Own;

const ANN: AccountId = AccountId(2000);
const BOB: AccountId = AccountId(2001);
const CAT: AccountId = AccountId(2002);
type G = Game<MemoryStorage>;

fn open(previews: &[Preview]) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    g.start = Start::Flat;
    g.market = Some(tl_market::MarketSpec::standard());
    previews.iter().for_each(|p| g.turn_on(*p).unwrap());
    g
}
fn floor(z: f64) -> Pose {
    tl_sim::scene()[0].out(DVec3::new(-15.0, 0.02, z), DQuat::IDENTITY)
}
fn join(g: &mut G, who: AccountId, z: f64) -> EntityId {
    g.join(who, "Someone").unwrap();
    g.move_person(who, floor(z));
    rest(g, 5);
    g.take_out();
    match g.snapshot(who).unwrap().1 {
        Some(Own::Person { id, .. }) => id,
        other => panic!("{other:?}"),
    }
}
fn rest(g: &mut G, ticks: u32) {
    (0..ticks).for_each(|_| g.step(|_, _| Control::None));
}
fn tx(name: &str) -> TxId {
    TxId(derive_id(name, &[]))
}
fn shop(g: &mut G, who: AccountId) -> Shop {
    g.take_out();
    g.request(who, TxId(rand::random()), Action::Deal(DealAsk::Shop)).unwrap();
    let news = g.take_out().into_iter().find_map(|(a, m)| if let (true, ToClient::Event(GameEvent::Deal(DealNews::Shop(s)))) = (a == who, m) { Some(s) } else { None });
    news.unwrap()
}
fn buy_tea(g: &mut G, who: AccountId, name: &str) -> tl_core::ItemId {
    g.request(who, tx(name), Action::Deal(DealAsk::Buy { good: "tea_and_coffee".into(), crates: 1, at_most: 1_000, aboard: true })).unwrap();
    tl_jobs::bought_id(tx(name), 0)
}

#[test]
fn killings_raise_the_tax_that_everybody_pays() {
    let mut g = open(&[Preview::Trade, Preview::Fight]);
    join(&mut g, ANN, 5.0);
    let tea = buy_tea(&mut g, ANN, "tea");
    rest(&mut g, 35);
    let calm = shop(&mut g, ANN);
    assert_eq!(calm.tax_bp, 200);
    for n in 0..12 {
        let (by, on) = (AccountId(3000 + n), AccountId(4000 + n));
        join(&mut g, by, 9.0);
        join(&mut g, on, 11.0);
        g.with_fight(|f, h| f.harm_for_test(h, on, Some(by), Limb::Head, 400.0));
    }
    rest(&mut g, 35);
    let tense = shop(&mut g, ANN);
    assert!(tense.tax_bp > calm.tax_bp, "still {}", tense.tax_bp);
    let worth = |s: &Shop| s.crates.iter().find(|c| c.item == tea).unwrap().worth.unwrap();
    assert!(worth(&tense) < worth(&calm));
    let before = g.jobs().ledger().credits(ANN);
    g.request(ANN, tx("sell"), Action::Deal(DealAsk::Sell { items: vec![tea], at_least: worth(&tense) })).unwrap();
    assert_eq!(g.jobs().ledger().credits(ANN) - before, worth(&tense), "what the shop showed is what it pays");
}

#[test]
fn without_the_law_the_tax_is_the_calm_one() {
    let mut g = open(&[Preview::Trade]);
    join(&mut g, ANN, 5.0);
    assert_eq!(shop(&mut g, ANN).tax_bp, 200);
}

#[test]
fn a_marshal_may_stop_whoever_has_the_goods_of_a_stranger() {
    let mut g = open(&[Preview::Trade, Preview::Fight, Preview::Social]);
    join(&mut g, ANN, 8.0);
    rest(&mut g, 40);
    let guard = g.fighting().unwrap().people().into_iter().find(|p| p.2 == "guard").unwrap().3;
    g.move_person(ANN, Pose { pos: guard.pos + DVec3::new(1.0, 0.2, 0.0), ..guard });
    rest(&mut g, 2);
    for a in [FightAction::JoinMarshals, FightAction::Shift { on: true }] {
        g.request(ANN, TxId(rand::random()), Action::Fight(a)).unwrap();
    }
    g.move_person(ANN, floor(8.0));
    let bob = join(&mut g, BOB, 5.0);
    join(&mut g, CAT, 2.0);
    let stop = |g: &mut G| g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Stop { who: bob }));
    // His own tea is nobody's business.
    buy_tea(&mut g, BOB, "his");
    assert_eq!(stop(&mut g), Err(Refusal::NotAllowed));
    // Hers, in his ship, is.
    let hers = buy_tea(&mut g, CAT, "hers");
    let from = g.jobs().ledger().holder(hers).unwrap().clone();
    let his_ship = g.jobs().player(BOB).unwrap().first_ship;
    g.give(tx("carried off"), &Entry::item(from, Holder::new(CAT, Place::Ship(his_ship)), hers));
    stop(&mut g).unwrap();
}
