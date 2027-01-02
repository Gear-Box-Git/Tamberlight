//! Everyday clothes: sold at two counters, paid for once, kept, and told to those who see the wearer.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeMap, HashMap, HashSet}, path::Path};
use tl_core::{
    clothes::{ClothesAction, ClothesRow, Kind, Outfit, Shop, Worn},
    msg::{Action, Control, EntityKind, GameEvent, Refusal, ToClient},
    AccountId, EntityId, TxId,
};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, Entry, Fault, Holder, MemoryStorage, RecordChange, Storage, MINT};
use tl_server::{game::{clothes::catalogue, Game, Start}, preview::Preview, save::KIND_PERSON};
use tl_sim::scene;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const FREE: [&str; 4] = ["tee", "trousers", "work_boots", "leather_belt"];
type G = Game<MemoryStorage>;

fn open(disk: &MemoryStorage) -> G {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    g.start = Start::Flat;
    g
}
fn rest(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::None);
    }
}
fn shop(place: &str) -> &'static Shop {
    catalogue().shops.iter().find(|s| s.place == place).unwrap()
}
/// Puts someone so far from where one stands to use this counter, and gives the building.
fn stand(g: &mut G, who: AccountId, s: &Shop, off: f64) -> EntityId {
    let b = scene().iter().find(|b| b.name == s.place).unwrap();
    g.move_person(who, b.out(b.place.point(&s.point).unwrap().at + DVec3::X * off, DQuat::IDENTITY));
    g.building_named(&s.place).unwrap()
}
fn purse(g: &mut G, who: AccountId, credits: i64) {
    let (me, mint) = (Holder::wallet(who), Holder::wallet(MINT));
    let has = money(g, who);
    let entries = if credits >= has { Entry::credits(mint, me, credits - has) } else { Entry::credits(me, mint, has - credits) };
    g.give(TxId(rand::random()), &entries);
}
fn money(g: &G, who: AccountId) -> i64 {
    g.jobs().ledger().credits(who)
}
fn ask(g: &mut G, who: AccountId, a: ClothesAction) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), Action::Clothes(a))
}
fn buy(target: EntityId, s: &Shop, id: &str) -> ClothesAction {
    ClothesAction::Buy { target, point: s.point.clone(), id: id.into() }
}
fn events(g: &mut G, who: AccountId) -> Vec<GameEvent> {
    g.take_out().into_iter().filter(|(a, _)| *a == who).filter_map(|(_, m)| if let ToClient::Event(e) = m { Some(e) } else { None }).collect()
}
/// The last they were told about what they own, and what was for sale.
fn wardrobe(g: &mut G, who: AccountId) -> Option<(HashSet<String>, Vec<ClothesRow>)> {
    events(g, who).into_iter().rev().find_map(|e| if let GameEvent::Wardrobe { owned, rows } = e { Some((owned.into_iter().collect(), rows)) } else { None })
}
fn told(g: &mut G, who: AccountId) -> Vec<(EntityId, Outfit)> {
    events(g, who).into_iter().filter_map(|e| if let GameEvent::Clothes { who, outfit } = e { Some((who, outfit)) } else { None }).collect()
}
fn owned(more: &[&str]) -> HashSet<String> {
    FREE.iter().chain(more).map(|s| s.to_string()).collect()
}
fn outfit(worn: &[(Kind, &str, u8)]) -> Outfit {
    Outfit { on: true, worn: worn.iter().map(|(k, id, colour)| (*k, Worn { id: id.to_string(), colour: *colour })).collect() }
}
/// The outfit in the `Spawn` that `who` was sent about `about`.
fn seen(out: &[(AccountId, ToClient)], who: AccountId, about: EntityId) -> Option<Option<Outfit>> {
    out.iter().rev().find_map(|(a, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Person { outfit, .. }, .. } if *a == who && *id == about => Some(outfit.clone()),
        _ => None,
    })
}

#[test]
fn the_file_is_sound_and_its_counters_exist() {
    tl_world::set_outposts(true);
    let all = catalogue();
    assert_eq!(all.check(), Ok(()));
    assert_eq!(all.free, FREE);
    for s in &all.shops {
        assert!(scene().iter().any(|b| b.name == s.place && b.place.point(&s.point).is_some()), "{s:?}");
        assert!(all.sold_at(s).any(|i| i.shops.len() == 1), "{} has nothing of its own", s.name);
    }
    for i in &all.items {
        assert!((15..=400).contains(&i.price) && (4..=6).contains(&i.colours.len()) && !i.shops.is_empty(), "{i:?}");
    }
}

#[test]
fn all_nine_kinds_are_sold_and_paid_for_in_both_shops_without_any_preview() {
    for s in &catalogue().shops {
        let disk = MemoryStorage::default();
        let mut g = open(&disk);
        g.join(ANN, "Ann").unwrap();
        assert_eq!(wardrobe(&mut g, ANN), Some((owned(&[]), vec![])), "told on joining");
        purse(&mut g, ANN, 2_000);
        let at = stand(&mut g, ANN, s, 0.0);
        ask(&mut g, ANN, ClothesAction::Browse { target: at, point: s.point.clone() }).unwrap();
        let rows = wardrobe(&mut g, ANN).unwrap().1;
        assert_eq!(rows.iter().map(|r| r.id.as_str()).collect::<Vec<_>>(), catalogue().sold_at(s).map(|i| i.id.as_str()).collect::<Vec<_>>());
        let (mut left, mut bought) = (2_000, Vec::new());
        for kind in Kind::ALL {
            let r = rows.iter().find(|r| r.kind == kind && !FREE.contains(&r.id.as_str())).unwrap_or_else(|| panic!("{kind:?} in {}", s.name));
            ask(&mut g, ANN, buy(at, s, &r.id)).unwrap_or_else(|e| panic!("{} in {}: {e:?}", r.id, s.name));
            left -= r.price;
            bought.push(r.id.as_str());
            let news = events(&mut g, ANN);
            assert!(news.contains(&GameEvent::Paid { amount: -r.price, balance: left }), "{news:?}");
            let GameEvent::Wardrobe { owned: now, rows: still } = news.last().unwrap() else { panic!("{news:?}") };
            assert_eq!((now.iter().cloned().collect::<HashSet<_>>(), still), (owned(&bought), &rows));
            assert_eq!(money(&g, ANN), left);
        }
        g.step(|_, _| Control::None);
        drop(g); // killed
        let mut g = open(&disk);
        g.join(ANN, "Ann").unwrap();
        assert_eq!(wardrobe(&mut g, ANN).unwrap().0, owned(&bought));
        assert_eq!(money(&g, ANN), left);
    }
}

#[test]
fn a_purchase_is_refused_or_repeated_without_harm() {
    let mut g = open(&MemoryStorage::default());
    g.join(ANN, "Ann").unwrap();
    let (corrin, vantry) = (shop("corrin_hall"), shop("vantry"));
    let at = stand(&mut g, ANN, corrin, 0.0);
    purse(&mut g, ANN, 100);
    let refused = |g: &mut G, a, why| {
        assert_eq!(ask(g, ANN, a), Err(why));
        assert_eq!(money(g, ANN), 100);
    };
    refused(&mut g, buy(at, corrin, "bomber"), Refusal::NotEnoughMoney);
    refused(&mut g, buy(at, corrin, "tee"), Refusal::NotAllowed);
    refused(&mut g, buy(at, corrin, "crown"), Refusal::Invalid);
    refused(&mut g, buy(at, corrin, "long_coat"), Refusal::Invalid); // only in Vantry
    refused(&mut g, buy(EntityId(u64::MAX), corrin, "cap"), Refusal::Invalid);
    refused(&mut g, ClothesAction::Buy { target: at, point: "term_gunsmith".into(), id: "cap".into() }, Refusal::Invalid);
    let town = g.building_named("vantry").unwrap();
    refused(&mut g, buy(town, vantry, "cap"), Refusal::TooFar);
    stand(&mut g, ANN, corrin, 4.0);
    refused(&mut g, buy(at, corrin, "cap"), Refusal::TooFar);
    refused(&mut g, ClothesAction::Browse { target: at, point: corrin.point.clone() }, Refusal::TooFar);

    stand(&mut g, ANN, corrin, 0.0);
    g.take_out();
    for _ in 0..2 {
        g.request(ANN, TxId(77), Action::Clothes(buy(at, corrin, "cap"))).unwrap();
        assert_eq!(wardrobe(&mut g, ANN).unwrap().0, owned(&["cap"]), "answered each time");
        assert_eq!(money(&g, ANN), 65, "paid for once");
    }
    assert_eq!(ask(&mut g, ANN, buy(at, corrin, "cap")), Err(Refusal::NotAllowed), "one is enough");
    assert_eq!(money(&g, ANN), 65);
}

#[test]
fn a_failing_disk_takes_neither_the_money_nor_the_clothes_alone() {
    let s = shop("corrin_hall");
    for (fault, paid) in [(Fault::BeforeCommit, false), (Fault::AfterCommit, true), (Fault::LostReply, true)] {
        for killed in [false, true] {
            let what = format!("{fault:?}, killed: {killed}");
            let disk = MemoryStorage::default();
            let mut g = open(&disk);
            g.join(ANN, "Ann").unwrap();
            let at = stand(&mut g, ANN, s, 0.0);
            purse(&mut g, ANN, 100);
            disk.fail_after(0, fault);
            let answer = g.request(ANN, TxId(5), Action::Clothes(buy(at, s, "cap")));
            assert_eq!(answer, if fault == Fault::LostReply { Ok(()) } else { Err(Refusal::Busy) }, "{what}");
            g.save(); // must not write over what is not known yet
            disk.restart();
            g.take_out();
            if killed {
                drop(g);
                g = open(&disk);
                g.join(ANN, "Ann").unwrap();
            } else {
                g.save();
                ask(&mut g, ANN, ClothesAction::Browse { target: at, point: s.point.clone() }).unwrap();
            }
            let has = wardrobe(&mut g, ANN).unwrap().0.contains("cap");
            assert_eq!((has, money(&g, ANN)), (paid, if paid { 65 } else { 100 }), "{what}");
            // Asking again ends the same way for all of them.
            stand(&mut g, ANN, s, 0.0);
            let at = g.building_named(&s.place).unwrap();
            g.request(ANN, TxId(5), Action::Clothes(buy(at, s, "cap"))).unwrap();
            assert_eq!((wardrobe(&mut g, ANN).unwrap().0, money(&g, ANN)), (owned(&["cap"]), 65), "{what}");
            g.save();
            drop(g);
            let mut g = open(&disk);
            g.join(ANN, "Ann").unwrap();
            assert_eq!((wardrobe(&mut g, ANN).unwrap().0, money(&g, ANN)), (owned(&["cap"]), 65), "{what}");
        }
    }
}

#[test]
fn only_what_is_owned_goes_on_and_it_is_still_on_after_a_kill() {
    let disk = MemoryStorage::default();
    let mut g = open(&disk);
    let ann = g.join(ANN, "Ann").unwrap();
    assert_eq!(seen(&g.take_out(), ANN, ann), Some(None), "nothing chosen yet");
    // Anywhere, for nothing. Not owned, of another kind, unknown, and a colour it does not come in.
    let wild = outfit(&[(Kind::Shirt, "tee", 2), (Kind::Headgear, "cap", 0), (Kind::Gloves, "trousers", 0), (Kind::Patch, "crown", 0), (Kind::Legwear, "trousers", 200)]);
    ask(&mut g, ANN, ClothesAction::Wear { outfit: wild }).unwrap();
    let tame = outfit(&[(Kind::Shirt, "tee", 2), (Kind::Legwear, "trousers", 0)]);
    assert_eq!(told(&mut g, ANN), [(ann, tame.clone())]);

    let s = shop("vantry");
    purse(&mut g, ANN, 100);
    let at = stand(&mut g, ANN, s, 0.0);
    ask(&mut g, ANN, buy(at, s, "cap")).unwrap();
    assert!(told(&mut g, ANN).is_empty(), "buying puts nothing on");
    let next = outfit(&[(Kind::Shirt, "tee", 1), (Kind::Headgear, "cap", 3)]);
    ask(&mut g, ANN, ClothesAction::Wear { outfit: next.clone() }).unwrap();
    drop(g); // killed: nothing is saved on the way out
    let mut g = open(&disk);
    let ann = g.join(ANN, "Ann").unwrap();
    assert_eq!(seen(&g.take_out(), ANN, ann), Some(Some(next)));
    let refused = (0..40).filter(|_| ask(&mut g, ANN, ClothesAction::Wear { outfit: tame.clone() }).is_err()).count();
    assert!(refused > 20, "each one is a save: {refused}");
}

#[test]
fn those_who_see_someone_are_told_what_they_wear_and_others_are_not() {
    let mut g = open(&MemoryStorage::default());
    let ann = g.join(ANN, "Ann").unwrap();
    let bob = g.join(BOB, "Bob").unwrap();
    let on = |colour| outfit(&[(Kind::Shirt, "tee", colour)]);
    stand(&mut g, ANN, shop("corrin_hall"), 0.0);
    stand(&mut g, BOB, shop("vantry"), 0.0);
    rest(&mut g, 60);
    g.take_out();
    ask(&mut g, ANN, ClothesAction::Wear { outfit: on(1) }).unwrap();
    rest(&mut g, 60);
    let out = g.take_out();
    assert!(out.iter().any(|(a, m)| *a == ANN && *m == ToClient::Event(GameEvent::Clothes { who: ann, outfit: on(1) })));
    assert_eq!(seen(&out, BOB, ann), None);
    assert!(!out.iter().any(|(a, m)| *a == BOB && matches!(m, ToClient::Event(GameEvent::Clothes { .. }))), "Bob is on a planet");

    // Coming along later he sees it, and hears of a change. What she owns stays her own business.
    stand(&mut g, BOB, shop("corrin_hall"), -1.0);
    rest(&mut g, 60);
    assert_eq!(seen(&g.take_out(), BOB, ann), Some(Some(on(1))));
    ask(&mut g, ANN, ClothesAction::Wear { outfit: on(3) }).unwrap();
    purse(&mut g, ANN, 100);
    let at = g.building_named("corrin_hall").unwrap();
    ask(&mut g, ANN, buy(at, shop("corrin_hall"), "cap")).unwrap();
    let news = events(&mut g, BOB);
    assert!(news.contains(&GameEvent::Clothes { who: ann, outfit: on(3) }), "{news:?}");
    assert!(!news.iter().any(|e| matches!(e, GameEvent::Wardrobe { .. } | GameEvent::Paid { .. })), "{news:?}");
    assert_ne!(ann, bob);
}

#[test]
fn an_old_save_opens_with_the_free_set_and_an_unreadable_outfit_costs_nothing_else() {
    let mut disk = MemoryStorage::default();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    purse(&mut g, ANN, 100);
    let s = shop("corrin_hall");
    let at = stand(&mut g, ANN, s, 0.0);
    ask(&mut g, ANN, buy(at, s, "cap")).unwrap();
    ask(&mut g, ANN, ClothesAction::Wear { outfit: outfit(&[(Kind::Headgear, "cap", 1)]) }).unwrap();
    drop(g);
    let (key, row) = disk.records(KIND_PERSON).unwrap().remove(0);
    let saved: BTreeMap<String, serde_json::Value> = serde_json::from_slice(&row).unwrap();
    let mut old = saved.clone();
    assert!(old.remove("clothes").is_some() && old.remove("outfit").is_some());
    let mut later = saved.clone();
    later.insert("outfit".into(), serde_json::json!({"on": true, "worn": {"cape": {"id": "cape", "colour": 1}}}));
    later.insert("clothes".into(), serde_json::json!(["cap", "cape"]));
    for (saved, has, what) in [(old, owned(&[]), "before clothes"), (later, owned(&["cap"]), "from a later version")] {
        let records = vec![RecordChange::put(KIND_PERSON, key.clone(), serde_json::to_vec(&saved).unwrap())];
        disk.commit(&Batch { tx: TxId(rand::random()), entries: Vec::new(), records }).unwrap();
        let mut g = open(&disk);
        let id = g.join(ANN, "Ann").unwrap();
        let out = g.take_out();
        assert_eq!(seen(&out, ANN, id), Some(None), "{what}");
        let got = out.into_iter().find_map(|(_, m)| if let ToClient::Event(GameEvent::Wardrobe { owned, .. }) = m { Some(owned) } else { None }).unwrap();
        assert_eq!(got.into_iter().collect::<HashSet<_>>(), has, "{what}");
        g.save();
        let kept = String::from_utf8(disk.records(KIND_PERSON).unwrap().remove(0).1).unwrap();
        assert_eq!(kept.contains("\"cape\""), what != "before clothes", "what another version sold is still theirs: {kept}");
    }
}

#[test]
fn armour_is_sold_beside_the_clothes_only_while_fighting_is_on() {
    use tl_core::fight::{FightAction, FightEvent};
    for fight in [false, true] {
        let mut g = open(&MemoryStorage::default());
        if fight {
            g.turn_on(Preview::Fight).unwrap();
        }
        g.join(ANN, "Ann").unwrap();
        purse(&mut g, ANN, 100);
        for s in &catalogue().shops {
            let at = stand(&mut g, ANN, s, 0.0);
            rest(&mut g, 2);
            g.take_out();
            let armour = g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Browse { target: at, point: s.point.clone() }));
            assert_eq!(armour, if fight { Ok(()) } else { Err(Refusal::Invalid) });
            assert_eq!(events(&mut g, ANN).iter().any(|e| matches!(e, GameEvent::Fight(FightEvent::Shelf { .. }))), fight);
            ask(&mut g, ANN, ClothesAction::Browse { target: at, point: s.point.clone() }).unwrap();
            assert!(!wardrobe(&mut g, ANN).unwrap().1.is_empty(), "{}", s.name);
        }
    }
}
