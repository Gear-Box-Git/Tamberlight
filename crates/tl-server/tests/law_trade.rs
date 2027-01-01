//! Where trade and the law meet: the area's tax, and goods that are not yours to have.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{deal::{ContractForm, DealAsk, DealNews, Shop, WantedCard}, fight::FightAction, msg::*, person::Limb, AccountId, EntityId, Pose, TxId};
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
    g.vouch(who);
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
    let mut g = open(&[Preview::Trade, Preview::Fight]);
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

/// What the contract screen says: whom the law wants, and the contracts to sign.
fn contracts(g: &mut G, who: AccountId) -> (Vec<WantedCard>, Vec<tl_core::deal::ContractCard>) {
    g.take_out();
    g.request(who, TxId(rand::random()), Action::Deal(DealAsk::Contracts)).unwrap();
    let news = g.take_out().into_iter().find_map(|(a, m)| if let (true, ToClient::Event(GameEvent::Deal(DealNews::Contracts { open, wanted, .. }))) = (a == who, m) { Some((wanted, open)) } else { None });
    news.unwrap()
}
fn bounty(g: &mut G, who: AccountId, name: &str, on: &str) -> Result<(), Refusal> {
    let form = ContractForm { kind: "contract_bounty".into(), about: on.into(), count: 1, from: String::new(), to: String::new(), crates: vec![], flat: 400, share_bp: 0, least_share: 0, costs: 0, bond: 0, hours: 2 };
    g.request(who, tx(name), Action::Deal(DealAsk::Post(form)))
}
/// Ann has killed someone, and Cat has put 400 credits on her head, which Bob signs for.
fn hunted() -> (G, EntityId) {
    let mut g = open(&[Preview::Trade, Preview::Fight]);
    let ann = join(&mut g, ANN, 5.0);
    for (who, z) in [(BOB, 6.0), (CAT, 9.0), (AccountId(3000), 11.0)] {
        join(&mut g, who, z);
        contracts(&mut g, who);
    }
    contracts(&mut g, ANN);
    assert!(contracts(&mut g, CAT).0.is_empty(), "nobody has done anything yet");
    g.with_fight(|f, h| f.harm_for_test(h, AccountId(3000), Some(ANN), Limb::Head, 400.0));
    rest(&mut g, 35);
    let (wanted, _) = contracts(&mut g, CAT);
    assert!(wanted.len() == 1 && wanted[0].bounty > 0, "{wanted:?}");
    assert_eq!(bounty(&mut g, CAT, "on nobody", "0123"), Err(Refusal::Gone));
    assert_eq!(bounty(&mut g, ANN, "on herself", &wanted[0].key), Err(Refusal::Gone));
    assert!(contracts(&mut g, ANN).0.is_empty());
    bounty(&mut g, CAT, "post", &wanted[0].key).unwrap();
    let (_, open) = contracts(&mut g, BOB);
    assert_eq!((open.len(), open[0].form.about.as_str()), (1, "Someone"), "her name, not her number");
    let id = open[0].id;
    assert_eq!(g.request(ANN, tx("herself"), Action::Deal(DealAsk::Sign { id })), Err(Refusal::Gone));
    g.request(BOB, tx("sign"), Action::Deal(DealAsk::Sign { id })).unwrap();
    (g, ann)
}

#[test]
fn a_bounty_is_paid_to_whoever_signed_and_brings_them_in() {
    let (mut g, ann) = hunted();
    let money = |g: &G, who| g.jobs().ledger().credits(who);
    let (bob, cat) = (money(&g, BOB), money(&g, CAT));
    rest(&mut g, 60);
    assert_eq!(money(&g, BOB), bob, "she is still free");
    let from_law = contracts(&mut g, CAT).0[0].bounty;
    g.request(ANN, tx("give up"), Action::Fight(FightAction::GiveUp)).unwrap();
    g.move_person(BOB, floor(5.8));
    rest(&mut g, 2);
    g.request(BOB, tx("arrest"), Action::Fight(FightAction::Arrest { who: ann })).unwrap();
    rest(&mut g, 35);
    assert_eq!((money(&g, BOB), money(&g, CAT)), (bob + 400 + from_law, cat));
    assert_eq!(g.jobs().jobs_of(BOB).count(), 0);
}

#[test]
fn a_bounty_goes_back_if_someone_else_brings_them_in() {
    let (mut g, ann) = hunted();
    let money = |g: &G, who| g.jobs().ledger().credits(who);
    let (bob, cat) = (money(&g, BOB), money(&g, CAT));
    g.request(ANN, tx("give up"), Action::Fight(FightAction::GiveUp)).unwrap();
    let dan = AccountId(2003);
    join(&mut g, dan, 5.8);
    g.request(dan, tx("arrest"), Action::Fight(FightAction::Arrest { who: ann })).unwrap();
    rest(&mut g, 35);
    assert_eq!((money(&g, BOB), money(&g, CAT)), (bob, cat + 400));
    assert_eq!(g.jobs().jobs_of(BOB).count(), 0);
}
