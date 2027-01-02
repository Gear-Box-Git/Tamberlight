//! The belt, the backpack, the locker and the ground, in the real game with the network left out.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{fight::*, msg::*, person::Limb, AccountId, EntityId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_gear::armour::PieceSlot;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{fight::fighter::Kit, game::{Game, Start}, preview::Preview};
use tl_sim::scene;

const ANN: AccountId = AccountId(2000);
const BOB: AccountId = AccountId(2001);
type G = Game<MemoryStorage>;

/// The lodgings over the hall at Corrin, with the gun wall, the wardrobe and the bunks.
fn lodge() -> &'static tl_sim::Built {
    scene().iter().find(|b| b.name == "corrin_hall").unwrap()
}
fn floor(z: f64) -> Pose {
    scene()[0].out(DVec3::new(-15.0, 0.02, z), DQuat::IDENTITY)
}
fn rest(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::None);
    }
}
/// Ann and Bob side by side in the first hangar, far from any shelf.
fn open(disk: &MemoryStorage, now: u64) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, now).unwrap();
    g.start = Start::Flat;
    g.turn_on(Preview::Fight).unwrap();
    for (who, z) in [(ANN, 5.0), (BOB, 6.0)] {
        g.join(who, "Someone").unwrap();
        g.move_person(who, floor(z));
    }
    rest(&mut g, 10);
    g
}
fn to_locker(g: &mut G, who: AccountId) {
    g.move_person(who, lodge().out(lodge().place.point("term_guns").unwrap().at, DQuat::IDENTITY));
    rest(g, 2);
}
fn ask(g: &mut G, who: AccountId, a: FightAction) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), Action::Fight(a))
}
fn shift(g: &mut G, who: AccountId, what: Held, from: Nook, to: Nook) -> Result<(), Refusal> {
    ask(g, who, FightAction::Move { what, from, to, count: 1, onto: None })
}
fn kit(g: &G, who: AccountId) -> &Kit {
    g.fighting().unwrap().kit_of(who).unwrap()
}
fn piles(g: &mut G, who: AccountId) -> Vec<PileCard> {
    g.take_out();
    ask(g, who, FightAction::Rummage).unwrap();
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == who);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(FightEvent::Near { piles })) = m { Some(piles) } else { None }).next_back().unwrap()
}
fn piece(slot: &str) -> Held {
    Held::Piece { slot: slot.into() }
}
fn gear(at: u16, id: &str) -> Held {
    Held::Gear { at, id: id.into() }
}
fn tally(g: &mut G) -> std::collections::BTreeMap<String, i64> {
    g.with_fight(|f, h| f.tally(h)).unwrap()
}

#[test]
fn armour_and_guns_go_in_the_backpack_and_back_on_without_a_locker() {
    let mut g = open(&MemoryStorage::new(), 1_000);
    let all = tally(&mut g);
    shift(&mut g, ANN, piece("helmet"), Nook::Worn, Nook::Bag).unwrap();
    assert!(kit(&g, ANN).worn.get(PieceSlot::Helmet).is_none() && kit(&g, ANN).bag.len() == 1);
    let pistol = Held::Gun { at: 0, id: "dray_courier".into() };
    ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
    shift(&mut g, ANN, pistol.clone(), Nook::Worn, Nook::Bag).unwrap();
    assert!(kit(&g, ANN).guns.is_empty());
    assert_eq!(shift(&mut g, ANN, pistol, Nook::Worn, Nook::Bag), Err(Refusal::Gone));
    assert_eq!(ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }), Err(Refusal::Invalid), "it is not at hand");
    assert_eq!(shift(&mut g, ANN, gear(0, "dray_courier"), Nook::Bag, Nook::Worn), Err(Refusal::Gone), "the first is the helmet");
    shift(&mut g, ANN, gear(1, "dray_courier"), Nook::Bag, Nook::Worn).unwrap();
    shift(&mut g, ANN, gear(0, "dray_light_helmet"), Nook::Bag, Nook::Worn).unwrap();
    assert!(kit(&g, ANN).bag.is_empty() && kit(&g, ANN).guns.len() == 1 && kit(&g, ANN).worn.pieces.len() == 8);
    assert_eq!(tally(&mut g), all);
    assert_eq!(shift(&mut g, ANN, piece("helmet"), Nook::Worn, Nook::Locker), Err(Refusal::TooFar));
}

#[test]
fn a_backpack_holds_only_so_much_and_takes_what_is_in_it_along() {
    let mut g = open(&MemoryStorage::new(), 1_000);
    let all = tally(&mut g);
    // 22 litres and the pockets: most plates go in, and the boots no more.
    shift(&mut g, ANN, piece("helmet"), Nook::Worn, Nook::Bag).unwrap();
    shift(&mut g, ANN, piece("chest"), Nook::Worn, Nook::Bag).unwrap();
    shift(&mut g, ANN, piece("legs"), Nook::Worn, Nook::Bag).unwrap();
    assert_eq!(shift(&mut g, ANN, piece("boots"), Nook::Worn, Nook::Bag), Err(Refusal::NoSpace));
    assert_eq!(shift(&mut g, ANN, piece("pack"), Nook::Worn, Nook::Bag), Err(Refusal::NoSpace), "not into itself");
    // Put down, it holds all that it held. Bob takes what fits in his.
    shift(&mut g, ANN, piece("pack"), Nook::Worn, Nook::Ground).unwrap();
    let k = kit(&g, ANN);
    assert!(k.bag.is_empty() && k.dressings == 0 && k.pouch.belt.len() == 2, "only the belt is left");
    let there = piles(&mut g, BOB);
    assert_eq!((there.len(), there[0].inside.gear.len(), there[0].inside.dressings), (1, 4, 3));
    let pile = there[0].who.unwrap();
    ask(&mut g, BOB, FightAction::Search { who: pile }).unwrap();
    let left = piles(&mut g, BOB);
    assert!(kit(&g, BOB).dressings == 6 && !kit(&g, BOB).bag.is_empty());
    let took = kit(&g, BOB).bag.len();
    assert_eq!(took + left.first().map_or(0, |p| p.inside.gear.len()), 4);
    assert_eq!(tally(&mut g), all);
}

#[test]
fn what_is_put_down_outlives_a_kill_and_only_one_person_gets_it() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, 1_000);
    ask(&mut g, ANN, FightAction::Move { what: Held::Dressings, from: Nook::Bag, to: Nook::Ground, count: 2, onto: None }).unwrap();
    shift(&mut g, ANN, piece("boots"), Nook::Worn, Nook::Ground).unwrap();
    assert_eq!(piles(&mut g, ANN).len(), 1, "it joins what was put down before");
    drop(g);
    let mut g = open(&disk, 1_010);
    let there = piles(&mut g, BOB);
    assert_eq!((there[0].inside.gear[0].id.as_str(), there[0].inside.dressings), ("dray_light_boots", 2));
    let from = Nook::Pile(there[0].who.unwrap());
    // Putting on someone else's boots leaves his own on the ground, not in hers.
    shift(&mut g, BOB, gear(0, "dray_light_boots"), from, Nook::Worn).unwrap();
    assert_eq!(shift(&mut g, ANN, gear(0, "dray_light_boots"), from, Nook::Worn), Err(Refusal::Gone));
    assert_eq!(piles(&mut g, BOB).len(), 2);
    assert_eq!(ask(&mut g, BOB, FightAction::Move { what: Held::Dressings, from, to: Nook::Bag, count: 3, onto: None }), Err(Refusal::Gone), "there are two");
    ask(&mut g, BOB, FightAction::Move { what: Held::Dressings, from, to: Nook::Bag, count: 2, onto: None }).unwrap();
    assert_eq!(piles(&mut g, BOB).len(), 1, "an empty pile is gone");
    g.move_person(BOB, floor(16.0));
    rest(&mut g, 2);
    assert!(piles(&mut g, BOB).is_empty());
}

#[test]
fn spare_gear_stays_with_the_body_and_what_was_worn_comes_back() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, 1_000);
    shift(&mut g, ANN, piece("arms"), Nook::Worn, Nook::Bag).unwrap();
    let all = tally(&mut g);
    g.with_fight(|f, h| f.harm_for_test(h, ANN, None, Limb::Chest, 5000.0));
    ask(&mut g, ANN, FightAction::LetGo).ok();
    assert_eq!(kit(&g, ANN).worn.pieces.len(), 7);
    assert!(kit(&g, ANN).bag.is_empty());
    assert_eq!(tally(&mut g), all);
    let body = &piles(&mut g, BOB)[0];
    assert_eq!(body.inside.gear[0].id, "dray_light_arms");
}

#[test]
fn nobody_changes_plates_in_a_fight_but_a_bag_can_be_opened() {
    let mut g = open(&MemoryStorage::new(), 1_000);
    g.with_fight(|f, h| f.harm_for_test(h, ANN, Some(BOB), Limb::LeftArm, 5.0));
    assert_eq!(shift(&mut g, ANN, piece("chest"), Nook::Worn, Nook::Bag), Err(Refusal::Busy));
    let count = kit(&g, ANN).pouch.belt[0].count;
    shift(&mut g, ANN, Held::Magazine { at: 0, count }, Nook::Belt, Nook::Bag).unwrap();
    rest(&mut g, 30 * 10 + 1);
    shift(&mut g, ANN, piece("chest"), Nook::Worn, Nook::Bag).unwrap();
}

#[test]
fn the_locker_keeps_everything_and_one_request_sent_twice_moves_one_thing() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, 1_000);
    to_locker(&mut g, ANN);
    let all = tally(&mut g);
    let once = Action::Fight(FightAction::Move { what: Held::Dressings, from: Nook::Bag, to: Nook::Locker, count: 1, onto: None });
    for _ in 0..2 {
        g.request(ANN, TxId(9), once.clone()).unwrap();
    }
    assert_eq!((kit(&g, ANN).dressings, kit(&g, ANN).kept.dressings), (2, 1));
    let count = kit(&g, ANN).pouch.belt[0].count;
    shift(&mut g, ANN, Held::Magazine { at: 0, count }, Nook::Belt, Nook::Locker).unwrap();
    shift(&mut g, ANN, piece("pressure"), Nook::Worn, Nook::Locker).unwrap();
    assert_eq!(kit(&g, ANN).worn.pieces.len(), 1, "all that hangs from it came off too");
    assert_eq!(kit(&g, ANN).kept.dressings, 3, "and the backpack with what was in it");
    let here = piles(&mut g, ANN);
    assert_eq!((here[0].who, here[0].inside.gear.len(), here[0].inside.magazines.len()), (None, 7, 1));
    assert_eq!(tally(&mut g), all);
    drop(g);
    let mut g = open(&disk, 1_010);
    assert_eq!(tally(&mut g), all);
}

#[test]
fn part_empty_magazines_are_filled_from_each_other() {
    let mut g = open(&MemoryStorage::new(), 1_000);
    g.with_fight(|f, _| {
        let k = f.kit_for_test(ANN);
        k.pouch.belt[0].count = 3;
        k.pouch.belt[1].count = 4;
    });
    ask(&mut g, ANN, FightAction::Repack).unwrap();
    assert_eq!(kit(&g, ANN).pouch.belt.iter().map(|m| m.count).collect::<Vec<_>>(), [7, 0]);
    assert_eq!(ask(&mut g, ANN, FightAction::Repack), Err(Refusal::Gone), "nothing left to do");
}

#[test]
fn an_old_save_opens_with_an_empty_backpack() {
    let old = serde_json::json!({ "worn": { "pieces": [], "cell": 0.0 }, "guns": [], "blade": null, "pouch": { "belt": [], "pack": [], "loose": [] }, "thrown": {}, "dressings": 2, "stored": [] });
    let k: Kit = serde_json::from_value(old).unwrap();
    assert!(k.bag.is_empty() && k.kept.is_empty() && k.dressings == 2);
}

#[test]
fn a_beaten_robbers_gun_can_be_taken_and_goes_onto_an_empty_shoulder() {
    let mut g = open(&MemoryStorage::new(), 1_000);
    rest(&mut g, 60);
    let robbers: Vec<_> = g.fighting().unwrap().people().into_iter().filter(|p| p.2.starts_with("robber")).collect();
    for _ in 0..40 {
        g.with_fight(|f, h| robbers.iter().for_each(|p| f.harm_for_test(h, p.1, Some(BOB), Limb::Chest, 5000.0)));
        rest(&mut g, 30);
    }
    let at = g.fighting().unwrap().others().find(|o| matches!(o.1, EntityKind::Pack { .. })).map(|o| (o.0, o.2));
    let (id, pose): (EntityId, Pose) = at.expect("he left something");
    g.move_person(BOB, pose);
    g.step(|_, _| Control::None);
    let pile = piles(&mut g, BOB).into_iter().find(|p| p.who == Some(id)).expect("in reach");
    let gun = pile.inside.gear.iter().position(|s| s.sides.is_none()).expect("his gun");
    let name = pile.inside.gear[gun].id.clone();
    shift(&mut g, BOB, gear(gun as u16, &name), Nook::Pile(id), Nook::Worn).unwrap();
    assert_eq!(kit(&g, BOB).guns.last().unwrap().spec, name);
}

#[test]
fn a_full_backpack_taken_off_is_picked_up_with_everything_in_it() {
    let mut g = open(&MemoryStorage::new(), 1_000);
    // Bob has nothing on his back and nothing in his pockets.
    shift(&mut g, BOB, piece("pack"), Nook::Worn, Nook::Bag).ok();
    g.with_fight(|f, _| {
        let k = f.kit_for_test(BOB);
        k.open_bag();
        k.worn.pieces.retain(|p| p.slot != PieceSlot::Pack);
    });
    // Ann fills hers, beyond what pockets hold.
    shift(&mut g, ANN, piece("helmet"), Nook::Worn, Nook::Bag).unwrap();
    shift(&mut g, ANN, piece("legs"), Nook::Worn, Nook::Bag).unwrap();
    let all = tally(&mut g);
    let packed = (kit(&g, ANN).bag.len(), kit(&g, ANN).dressings, kit(&g, ANN).pouch.pack.len(), kit(&g, ANN).thrown.clone());
    assert!(packed.0 == 2 && packed.1 > 0);
    shift(&mut g, ANN, piece("pack"), Nook::Worn, Nook::Ground).unwrap();
    let there = piles(&mut g, BOB);
    let at = there[0].inside.gear.iter().position(|s| s.id.ends_with("_pack")).expect("the pack itself") as u16;
    let (from, id) = (Nook::Pile(there[0].who.unwrap()), there[0].inside.gear[usize::from(at)].id.clone());
    let had = kit(&g, BOB).dressings;
    shift(&mut g, BOB, gear(at, &id), from, Nook::Worn).unwrap();
    let k = kit(&g, BOB);
    assert!(k.worn.get(PieceSlot::Pack).is_some());
    assert_eq!((k.bag.len(), k.dressings - had, k.pouch.pack.len(), k.thrown.clone()), (packed.0, packed.1, packed.2, packed.3));
    assert!(piles(&mut g, BOB).is_empty(), "nothing is left on the ground");
    assert_eq!(tally(&mut g), all);
}

#[test]
fn a_light_chest_refuses_a_heavy_pack() {
    let mut g = open(&MemoryStorage::new(), 1_000);
    let cat = tl_gear::catalogue::Catalogue::builtin();
    g.with_fight(|f, _| {
        use tl_gear::{armour::{Piece, Weight}, catalogue::Maker};
        for slot in [PieceSlot::Chest, PieceSlot::Pack] {
            f.kit_for_test(ANN).worn.put_on(&cat.armour, Piece::new(Maker::Dray, Weight::Heavy, slot)).unwrap();
        }
    });
    shift(&mut g, ANN, piece("pack"), Nook::Worn, Nook::Ground).unwrap();
    shift(&mut g, BOB, piece("pack"), Nook::Worn, Nook::Ground).unwrap();
    let pile = piles(&mut g, BOB).into_iter().find(|p| p.inside.gear.iter().any(|s| s.id == "dray_heavy_pack")).expect("hers");
    let at = pile.inside.gear.iter().position(|s| s.id == "dray_heavy_pack").unwrap() as u16;
    let all = tally(&mut g);
    assert_eq!(shift(&mut g, BOB, gear(at, "dray_heavy_pack"), Nook::Pile(pile.who.unwrap()), Nook::Worn), Err(Refusal::NotAllowed));
    assert!(kit(&g, BOB).worn.get(PieceSlot::Pack).is_none());
    assert_eq!(tally(&mut g), all);
}
