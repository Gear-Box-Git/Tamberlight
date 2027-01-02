//! Crew paint on a real game: a party's or a company's colours on all who belong, and nobody's own lost.

use glam::DQuat;
use std::{collections::HashMap, path::Path};
use tl_core::{fight::*, msg::*, social::*, AccountId, EntityId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, Entry, Holder, Ledger, MemoryStorage, RecordChange, MINT};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};

const ANN: AccountId = AccountId(2000);
const BOB: AccountId = AccountId(2001);
const CAT: AccountId = AccountId(2002);
const ALL: [(AccountId, &str); 3] = [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat")];
const RED: [u8; 3] = [200, 30, 20];
const BLUE: [u8; 3] = [20, 40, 200];
type G = Game<MemoryStorage>;

fn open(disk: &MemoryStorage) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    g.start = Start::Flat;
    g.social = Some(tl_social::Rules::load(&data).unwrap());
    g.turn_on(Preview::Social).unwrap();
    g.turn_on(Preview::Fight).unwrap();
    for (who, name) in ALL {
        g.join(who, name).unwrap();
        g.move_person(who, scene()[0].out(scene()[0].place.point("term_guns").unwrap().at, DQuat::IDENTITY));
    }
    rest(&mut g, 45);
    g
}
fn rest(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::None);
    }
}
fn ask(g: &mut G, who: AccountId, a: FightAction) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), Action::Fight(a))
}
fn social(g: &mut G, who: AccountId, a: SocialAsk) {
    g.request(who, TxId(rand::random()), Action::Social(a)).unwrap();
    rest(g, 30);
}
fn coat(c: [u8; 3], number: u16, wear: u8) -> Paint {
    Paint { colours: [Some(c), Some(c), None], number: Some(number), wear }
}
fn body(g: &G, who: AccountId) -> EntityId {
    match g.snapshot(who).unwrap().1 {
        Some(Own::Person { id, .. }) => id,
        other => panic!("{other:?}"),
    }
}
/// The paint everyone is shown on someone, as a newcomer would be told it.
fn shows(g: &G, who: AccountId) -> Paint {
    let seen = g.fighting().unwrap().intro(body(g, who));
    seen.into_iter().find_map(|e| if let GameEvent::Fight(FightEvent::Wearing { paint, .. }) = e { Some(paint) } else { None }).unwrap()
}
fn news(g: &mut G, who: AccountId) -> Vec<SocialNews> {
    g.take_out().into_iter().filter(|(a, _)| *a == who).filter_map(|(_, m)| if let ToClient::Event(GameEvent::Social(n)) = m { Some(n) } else { None }).collect()
}
fn party(g: &mut G, leader: AccountId, other: AccountId, name: &str) {
    g.take_out();
    social(g, leader, SocialAsk::Invite(Whom::Named(name.into())));
    let id = news(g, other).into_iter().rev().find_map(|n| if let SocialNews::Circle(c) = n { c.invites.first().map(|i| i.id) } else { None }).expect("asked");
    social(g, other, SocialAsk::AnswerParty { party: id, yes: true });
}

#[test]
fn a_party_scheme_is_worn_by_all_of_it_and_nobodys_own_is_lost() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    ask(&mut g, ANN, FightAction::Paint { paint: coat(RED, 1, 40) }).unwrap();
    ask(&mut g, BOB, FightAction::Paint { paint: coat(BLUE, 7, 0) }).unwrap();
    let save = FightAction::CrewScheme { company: false, paint: Some(coat(RED, 99, 40)) };
    assert_eq!(ask(&mut g, ANN, save.clone()), Err(Refusal::Gone), "nobody to save it for");
    party(&mut g, ANN, BOB, "Bob");
    assert_eq!(ask(&mut g, BOB, save.clone()), Err(Refusal::NotAllowed), "he does not lead");
    let worn_out = FightAction::CrewScheme { company: false, paint: Some(coat(RED, 1, 101)) };
    assert_eq!(ask(&mut g, ANN, worn_out), Err(Refusal::Invalid));
    g.take_out();
    ask(&mut g, ANN, save).unwrap();
    rest(&mut g, 60);
    assert_eq!(shows(&g, BOB), coat(RED, 7, 40), "the crew's coat, his own number");
    assert_eq!(shows(&g, CAT), Paint::default(), "not one of them");
    let bob = body(&g, BOB);
    let told = g.take_out();
    assert!(told.iter().any(|(a, m)| *a == CAT && matches!(m, ToClient::Event(GameEvent::Fight(FightEvent::Wearing { who, paint, .. })) if *who == bob && *paint == coat(RED, 7, 40))), "those who see him see it");

    ask(&mut g, BOB, FightAction::WearScheme { on: false }).unwrap();
    assert_eq!(shows(&g, BOB), coat(BLUE, 7, 0), "his own, as it was");
    ask(&mut g, BOB, FightAction::WearScheme { on: true }).unwrap();
    assert_eq!(shows(&g, BOB), coat(RED, 7, 40));

    // Whoever joins later gets it, and whoever leaves gets their own back.
    party(&mut g, ANN, CAT, "Cat");
    rest(&mut g, 30);
    assert_eq!(shows(&g, CAT).colours, coat(RED, 0, 0).colours);
    social(&mut g, BOB, SocialAsk::LeaveParty);
    rest(&mut g, 30);
    assert_eq!(shows(&g, BOB), coat(BLUE, 7, 0));

    // It is still there after a restart.
    drop(g);
    let mut g = open(&disk);
    rest(&mut g, 45);
    assert_eq!(shows(&g, CAT).colours, coat(RED, 0, 0).colours, "saved");
    assert_eq!(shows(&g, BOB), coat(BLUE, 7, 0));
}

#[test]
fn a_company_scheme_needs_the_right_to_paint() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.give(TxId(77), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 20_000));
    g.save();
    drop(g);
    // Enough jobs behind her to give money freely.
    let mut l = Ledger::open(disk.clone()).unwrap();
    let kind = tl_jobs::KIND_PLAYER;
    let (key, was) = l.records(kind).unwrap().into_iter().find(|r| r.0.ends_with(&format!("{:x}", ANN.0))).unwrap();
    let mut player: serde_json::Value = serde_json::from_slice(&was).unwrap();
    player["done"] = serde_json::json!({ "courier_cake_for_pim": tl_jobs::SETTLED_AFTER_JOBS });
    l.commit(Batch { tx: TxId(78), entries: vec![], records: vec![RecordChange::put(kind, key, serde_json::to_vec(&player).unwrap())] }).unwrap();
    drop(l);
    let mut g = open(&disk);
    social(&mut g, ANN, SocialAsk::Found { name: "Lamp".into(), tag: "LAMP".into() });
    g.take_out();
    social(&mut g, ANN, SocialAsk::Recruit(Whom::Named("Bob".into())));
    let company = news(&mut g, BOB).into_iter().rev().find_map(|n| if let SocialNews::Circle(c) = n { c.offers.first().map(|i| i.id) } else { None }).expect("asked");
    social(&mut g, BOB, SocialAsk::AnswerCompany { company, yes: true });
    let save = |c| FightAction::CrewScheme { company: true, paint: Some(coat(c, 0, 10)) };
    assert_eq!(ask(&mut g, BOB, save(BLUE)), Err(Refusal::NotAllowed), "the lowest rank may not");
    ask(&mut g, ANN, save(BLUE)).unwrap();
    rest(&mut g, 30);
    assert_eq!(shows(&g, BOB).colours, coat(BLUE, 0, 0).colours);
    // A party goes before a company.
    party(&mut g, BOB, ANN, "Ann");
    ask(&mut g, BOB, FightAction::CrewScheme { company: false, paint: Some(coat(RED, 0, 0)) }).unwrap();
    rest(&mut g, 30);
    assert_eq!(shows(&g, ANN).colours, coat(RED, 0, 0).colours);
    ask(&mut g, BOB, FightAction::CrewScheme { company: false, paint: None }).unwrap();
    assert_eq!(shows(&g, ANN).colours, coat(BLUE, 0, 0).colours, "dropped, the company's again");
}
