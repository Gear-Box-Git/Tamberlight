//! Guns and armour that players make: worn, put away, sold and used up, without a network.

use glam::DQuat;
use std::{collections::HashMap, path::Path, sync::OnceLock};
use tl_core::{deal::*, fight::*, make::*, msg::*, AccountId, EntityId, ItemId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{locker, Content, Jobs};
use tl_ledger::{derive_id, Batch, Entry, Fault, Holder, Ledger, MemoryStorage, Place, RecordChange, MINT};
use tl_market::MarketSpec;
use tl_server::{fight::fighter::Kit, game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};

const ANN: AccountId = AccountId(3000);
const BOB: AccountId = AccountId(3001);
const GUN: ItemId = ItemId(71);
const CHEST: ItemId = ItemId(72);
const PRESSURE: ItemId = ItemId(73);
const SIGHT: ItemId = ItemId(74);
const KNIFE: ItemId = ItemId(75);
const SMOKE: ItemId = ItemId(76);
type G = Game<MemoryStorage>;

/// The lodgings over the hall at Corrin, with the gun wall, the wardrobe and the bunks.
fn lodge() -> &'static tl_sim::Built {
    scene().iter().find(|b| b.name == "corrin_hall").unwrap()
}
fn content() -> Content {
    static CONTENT: OnceLock<Content> = OnceLock::new();
    CONTENT.get_or_init(|| Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap()).clone()
}
fn tx() -> TxId {
    TxId(rand::random())
}

/// Ann has made a gun, a chest plate, a pressure suit, a sight, a knife and a smoke grenade, and Bob has money.
fn made() -> MemoryStorage {
    let disk = MemoryStorage::new();
    let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), content()).unwrap();
    for (who, name) in [(ANN, "Ann"), (BOB, "Bob")] {
        j.new_player(who).unwrap();
        let entries = Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 50_000).to_vec();
        let records = vec![RecordChange::put("making_name", format!("{:032x}", who.0), serde_json::to_vec(name).unwrap())];
        j.ledger_mut().commit(Batch { tx: tx(), entries, records }).unwrap();
    }
    for (item, design, quality) in [(GUN, "gun.ostrell_p9", 900), (CHEST, "armour.dray.medium.chest", 1000), (PRESSURE, "suit.dray.pressure", 200), (SIGHT, "part.muzzle_hider", 500), (KNIFE, "blade.kettle_knife", 700), (SMOKE, "thrown.dray_smoke", 300)] {
        let made = tl_market::craft::Made { item: design.into(), quality, creator: ANN, ready: 0 };
        let records = vec![RecordChange::put("craft_made", format!("{:032x}", item.0), serde_json::to_vec(&made).unwrap())];
        j.ledger_mut().commit(Batch { tx: tx(), entries: Entry::item(Holder::wallet(MINT), locker(ANN), item).to_vec(), records }).unwrap();
    }
    disk
}

fn open_with(disk: &MemoryStorage, on: &[Preview]) -> (G, EntityId) {
    let mut g = Game::open(disk.clone(), content(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), 1_000).unwrap();
    g.start = Start::Flat;
    g.market = Some(MarketSpec::standard());
    for p in on {
        g.turn_on(*p).unwrap();
    }
    let mut at = None;
    for (who, name) in [(ANN, "Ann"), (BOB, "Bob")] {
        g.join(who, name).unwrap();
        g.vouch(who);
        g.move_person(who, lodge().out(lodge().place.point("term_guns").unwrap().at, DQuat::IDENTITY));
    }
    for _ in 0..4 {
        g.step(|_, _| Control::None);
        at = at.or(g.take_out().into_iter().find_map(|(_, m)| match m {
            ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "corrin_hall" => Some(id),
            _ => None,
        }));
    }
    (g, at.unwrap())
}
fn open(disk: &MemoryStorage) -> (G, EntityId) {
    open_with(disk, &[Preview::Trade, Preview::Fight, Preview::Craft])
}
fn fight(g: &mut G, who: AccountId, a: FightAction) -> Result<(), Refusal> {
    g.request(who, tx(), Action::Fight(a))
}
fn deal(g: &mut G, who: AccountId, a: DealAsk) -> Result<(), Refusal> {
    g.request(who, tx(), Action::Deal(a))
}
fn take(g: &mut G, who: AccountId, item: ItemId) -> Result<(), Refusal> {
    fight(g, who, FightAction::TakeMade { item })
}
fn kit(g: &G, who: AccountId) -> &Kit {
    g.fighting().unwrap().kit_of(who).unwrap()
}
fn events(g: &mut G, who: AccountId) -> Vec<GameEvent> {
    g.take_out().into_iter().filter(|(a, _)| *a == who).filter_map(|(_, m)| if let ToClient::Event(e) = m { Some(e) } else { None }).collect()
}
fn stored(g: &mut G, who: AccountId, target: EntityId) -> Vec<StoredCard> {
    g.take_out();
    fight(g, who, FightAction::Browse { target, point: "term_guns".into() }).unwrap();
    events(g, who).into_iter().find_map(|e| if let GameEvent::Fight(FightEvent::Shelf { stored, .. }) = e { Some(stored) } else { None }).unwrap()
}
fn stalls(g: &mut G, who: AccountId) -> (Vec<ListingCard>, Vec<GearCard>) {
    g.take_out();
    deal(g, who, DealAsk::Stalls).unwrap();
    events(g, who).into_iter().find_map(|e| if let GameEvent::Deal(DealNews::Stalls { listings, gear, .. }) = e { Some((listings, gear)) } else { None }).unwrap()
}
fn gun_of(g: &G, who: AccountId) -> Option<usize> {
    kit(g, who).guns.iter().position(|x| x.made.is_some())
}
/// Each made thing is in one place, and the kits say the same as the books.
fn check(g: &G) {
    let worn = Place::Store("worn".into());
    for who in [ANN, BOB] {
        let k = kit(g, who);
        let mut on: Vec<ItemId> = k.guns.iter().filter_map(|x| x.made.as_ref()).chain(k.worn.pieces.iter().filter_map(|p| p.made.as_ref())).chain(k.bag.iter().filter_map(|s| s.made())).map(|m| ItemId(m.item)).collect();
        on.sort_unstable();
        let mut books: Vec<ItemId> = g.jobs().ledger().items_at(&worn).filter(|i| g.jobs().ledger().holder(*i).unwrap().owner == who).collect();
        books.sort_unstable();
        assert_eq!(on, books);
        assert!(k.stored.iter().all(|s| s.item().is_none()));
    }
}

#[test]
fn a_made_gun_is_carried_put_away_and_comes_back_as_it_was() {
    let disk = made();
    let (mut g, at) = open(&disk);
    let have = stored(&mut g, ANN, at);
    let ids: Vec<&str> = have.iter().map(|s| s.id.as_str()).collect();
    assert_eq!(ids, ["ostrell_p9", "dray_medium_chest", "dray_light_pressure", "muzzle_hider", "kettle_knife", "dray_smoke"]);
    assert_eq!(have[0].made, Some(MadeCard { item: GUN, quality: 900, by: "Ann".into() }));
    assert_eq!(take(&mut g, BOB, GUN), Err(Refusal::Gone), "it is not Bob's");
    take(&mut g, ANN, GUN).unwrap();
    assert_eq!(take(&mut g, ANN, GUN), Err(Refusal::Gone), "there is only one");
    check(&g);

    // It is steadier than a bought one, and no more deadly.
    let i = gun_of(&g, ANN).unwrap();
    let cat = tl_gear::catalogue::Catalogue::builtin();
    let mine = kit(&g, ANN).guns[i].clone();
    let mut shop = mine.clone();
    shop.made = None;
    let (a, b) = (mine.stats(&cat).unwrap(), shop.stats(&cat).unwrap());
    assert!(a.spread < b.spread && a.far > b.far && a.damage == b.damage);

    // A part goes on, and stays on through the locker and a restart.
    fight(&mut g, ANN, FightAction::Buy { target: at, point: "term_guns".into(), id: "muzzle_hider".into(), count: 1 }).unwrap();
    fight(&mut g, ANN, FightAction::FitPart { gun: i as u8, part: "muzzle_hider".into() }).unwrap();
    fight(&mut g, ANN, FightAction::Store { gun: i as u8 }).unwrap();
    check(&g);
    assert_eq!(gun_of(&g, ANN), None);
    drop(g);
    let (mut g, at) = open(&disk);
    assert_eq!(stored(&mut g, ANN, at)[0].parts, ["muzzle_hider"]);
    let apart = |g: &mut G, item| g.request(ANN, tx(), Action::Make(MakeAsk::TakeApart { item }));
    assert_eq!(apart(&mut g, GUN), Err(Refusal::Busy), "the part on it would be lost");
    take(&mut g, ANN, GUN).unwrap();
    let i = gun_of(&g, ANN).unwrap() as u8;
    assert_eq!(apart(&mut g, GUN), Err(Refusal::Gone), "not while it is carried");
    fight(&mut g, ANN, FightAction::RemovePart { gun: i, part: "muzzle_hider".into() }).unwrap();
    fight(&mut g, ANN, FightAction::Store { gun: i }).unwrap();
    apart(&mut g, GUN).unwrap();
    assert_eq!(take(&mut g, ANN, GUN), Err(Refusal::Gone));
    check(&g);
}

#[test]
fn a_made_suit_goes_on_and_off_with_everything_that_hangs_from_it() {
    let disk = made();
    let (mut g, at) = open(&disk);
    let shop_things = kit(&g, ANN).worn.pieces.len();
    take(&mut g, ANN, PRESSURE).unwrap();
    take(&mut g, ANN, CHEST).unwrap();
    check(&g);
    assert_eq!(kit(&g, ANN).stored.len(), 2, "the bought ones are put away");
    assert_eq!(kit(&g, ANN).worn.pieces.len(), shop_things);

    // Buying another in its place, twice with one request, sends the made one back once.
    let buy = Action::Fight(FightAction::Buy { target: at, point: "term_wardrobe".into(), id: "dray_medium_chest".into(), count: 1 });
    g.move_person(ANN, lodge().out(lodge().place.point("term_wardrobe").unwrap().at, DQuat::IDENTITY));
    g.step(|_, _| Control::None);
    for _ in 0..2 {
        g.request(ANN, TxId(9), buy.clone()).unwrap();
    }
    check(&g);
    assert_eq!(g.jobs().ledger().holder(CHEST), Some(&locker(ANN)));

    take(&mut g, ANN, CHEST).unwrap();
    fight(&mut g, ANN, FightAction::TakeOff { slot: "pressure".into() }).unwrap();
    check(&g);
    assert_eq!(kit(&g, ANN).worn.pieces.len(), 1, "only the skin suit is left");
    assert_eq!(take(&mut g, ANN, CHEST), Err(Refusal::NotAllowed), "nothing to mount it on");
    take(&mut g, ANN, PRESSURE).unwrap();
    take(&mut g, ANN, CHEST).unwrap();
    check(&g);
}

#[test]
fn a_better_plate_lasts_longer() {
    use tl_gear::{armour::*, catalogue::*, made::Made};
    let cat = Catalogue::builtin();
    let left = |quality: Option<i64>| {
        let mut worn = Worn::default();
        worn.put_on(&cat.armour, Piece::new(Maker::Dray, Weight::Light, PieceSlot::Skin)).unwrap();
        worn.put_on(&cat.armour, Piece::new(Maker::Dray, Weight::Light, PieceSlot::Pressure)).unwrap();
        let made = quality.map(|quality| Made { item: 1, quality, by: "Ann".into() });
        worn.put_on(&cat.armour, Piece { made, ..Piece::new(Maker::Dray, Weight::Medium, PieceSlot::Chest) }).unwrap();
        let blow = Blow { harm: Harm::Rock, damage: 30.0, pierce: 0.0, burn: 0.0 };
        worn.take(&cat.armour, Spot { part: BodyPart::Chest, side: Side::Front, tip: false }, blow);
        worn.get(PieceSlot::Chest).unwrap().sides[0]
    };
    assert!(left(Some(1000)) > left(None) && left(None) > left(Some(0)));
    assert_eq!(left(Some(500)), left(None));
}

#[test]
fn it_is_sold_with_its_makers_name_and_never_while_it_is_worn() {
    let disk = made();
    let (mut g, _) = open(&disk);
    let (_, gear) = stalls(&mut g, ANN);
    assert_eq!(gear.len(), 6, "parts sell too");
    let card = gear.iter().find(|c| c.item == GUN).unwrap().clone();
    assert_eq!((card.design.as_str(), card.maker.as_str(), card.quality, card.condition), ("gun.ostrell_p9", "Ann", 900, 1000));
    take(&mut g, ANN, GUN).unwrap();
    let list = |item| DealAsk::List { item, price: card.worth };
    assert_eq!(deal(&mut g, ANN, list(GUN)), Err(Refusal::Gone), "she is carrying it");
    let i = gun_of(&g, ANN).unwrap() as u8;
    fight(&mut g, ANN, FightAction::Store { gun: i }).unwrap();
    assert_eq!(deal(&mut g, BOB, list(GUN)), Err(Refusal::Gone), "it is not his to sell");
    assert_eq!(deal(&mut g, ANN, DealAsk::List { item: GUN, price: 0 }), Err(Refusal::Invalid));
    assert_eq!(deal(&mut g, ANN, DealAsk::List { item: GUN, price: 1 }), Err(Refusal::NotAllowed), "a new player cannot give away so much");
    deal(&mut g, ANN, list(GUN)).unwrap();
    assert_eq!(deal(&mut g, ANN, list(GUN)), Err(Refusal::Gone), "on sale already");
    assert_eq!(take(&mut g, ANN, GUN), Err(Refusal::Gone));
    assert_eq!(g.request(ANN, tx(), Action::Make(MakeAsk::TakeApart { item: GUN })), Err(Refusal::Gone));
    let id = stalls(&mut g, ANN).0[0].id;
    // She changes her mind, and changes it back.
    deal(&mut g, ANN, DealAsk::Unlist { id }).unwrap();
    assert_eq!(g.jobs().ledger().holder(GUN), Some(&locker(ANN)));
    deal(&mut g, ANN, list(GUN)).unwrap();

    // Names are saved once a second.
    for _ in 0..tl_core::TICK_HZ {
        g.step(|_, _| Control::None);
    }
    drop(g);
    let (mut g, _) = open(&disk);
    let listing = stalls(&mut g, BOB).0.remove(0);
    assert_eq!((listing.seller.as_str(), listing.mine, listing.gear.unwrap().maker.as_str()), ("Ann", false, "Ann"));
    let purse = |g: &G, who| g.jobs().ledger().credits(who);
    let (a, b) = (purse(&g, ANN), purse(&g, BOB));
    for _ in 0..2 {
        g.request(BOB, TxId(8), Action::Deal(DealAsk::BuyListed { id: listing.id })).unwrap();
    }
    assert_eq!((purse(&g, ANN), purse(&g, BOB)), (a + card.worth, b - card.worth));
    take(&mut g, BOB, GUN).unwrap();
    assert_eq!(kit(&g, BOB).guns[1].made.as_ref().unwrap().by, "Ann");
    check(&g);
    // Bob sells it on, and it is still Ann's work.
    fight(&mut g, BOB, FightAction::Store { gun: 1 }).unwrap();
    deal(&mut g, BOB, list(GUN)).unwrap();
    let l = &stalls(&mut g, ANN).0[0];
    assert_eq!((l.seller.as_str(), l.gear.as_ref().unwrap().maker.as_str()), ("Bob", "Ann"));
}

#[test]
fn it_goes_on_working_with_workshops_or_fighting_switched_off() {
    let disk = made();
    let (mut g, _) = open(&disk);
    take(&mut g, ANN, GUN).unwrap();
    drop(g);
    // No workshops: she still has the gun, and can put it away.
    let (mut g, at) = open_with(&disk, &[Preview::Fight, Preview::Trade]);
    check(&g);
    let i = gun_of(&g, ANN).unwrap() as u8;
    fight(&mut g, ANN, FightAction::Store { gun: i }).unwrap();
    assert!(stored(&mut g, ANN, at).iter().all(|s| s.made.is_none()));
    check(&g);
    drop(g);
    // No fighting: it sells all the same, until workshops are switched off as well.
    let (mut g, _) = open_with(&disk, &[Preview::Trade, Preview::Craft]);
    deal(&mut g, ANN, DealAsk::List { item: GUN, price: 5_000 }).unwrap();
    drop(g);
    let (mut g, _) = open_with(&disk, &[Preview::Trade]);
    let l = stalls(&mut g, ANN).0.remove(0);
    assert_eq!((l.good.as_str(), l.gear), ("gun.ostrell_p9", None));
    deal(&mut g, ANN, DealAsk::Unlist { id: l.id }).unwrap();
    assert_eq!(g.jobs().ledger().holder(GUN), Some(&locker(ANN)));
}

/// The disk fails at every save in turn. Each thing must stay in one place, with the kit saying the same
/// as the books, whether the server goes on or starts again.
#[test]
fn a_failing_disk_neither_copies_nor_loses_what_is_made() {
    let story = |g: &mut G| {
        let _ = take(g, ANN, GUN);
        let _ = take(g, ANN, CHEST);
        if let Some(i) = gun_of(g, ANN) {
            let _ = fight(g, ANN, FightAction::Store { gun: i as u8 });
        }
        let _ = deal(g, ANN, DealAsk::List { item: GUN, price: 5_000 });
    };
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for n in 0..4 {
            for restart in [false, true] {
                let disk = made();
                let (mut g, at) = open(&disk);
                disk.fail_after(n, fault);
                story(&mut g);
                disk.restart();
                if restart {
                    drop(g);
                    g = open(&disk).0;
                } else {
                    stored(&mut g, ANN, at);
                }
                check(&g);
                story(&mut g);
                check(&g);
                assert_eq!(g.jobs().listings().count(), 1, "{fault:?} at {n}, restart {restart}");
                g.save();
                drop(g);
                let (mut g, _) = open(&disk);
                check(&g);
                for item in [GUN, CHEST, PRESSURE, SIGHT] {
                    assert_eq!(g.jobs().ledger().holder(item).unwrap().owner, ANN);
                }
                g.step(|_, _| Control::None);
            }
        }
    }
}

/// An old kit saved over a newer one, as if the server had died at the worst moment.
#[test]
fn a_kit_that_disagrees_with_the_books_is_put_right_on_joining() {
    let disk = made();
    let (mut g, _) = open(&disk);
    let row = |disk: &MemoryStorage| {
        let key = format!("{:032x}", ANN.0);
        Ledger::open(disk.clone()).unwrap().records("fighter").unwrap().into_iter().find(|(k, _)| *k == key).unwrap()
    };
    g.save();
    let without = row(&disk);
    take(&mut g, ANN, GUN).unwrap();
    let with = row(&disk);
    drop(g);
    let put = |(k, v): (String, Vec<u8>)| {
        let records = vec![RecordChange::put("fighter", k, v)];
        Ledger::open(disk.clone()).unwrap().commit(Batch { tx: TxId(derive_id("old", &[rand::random()])), entries: vec![], records }).unwrap();
    };
    put(without);
    let (g, _) = open(&disk);
    check(&g);
    assert_eq!(g.jobs().ledger().holder(GUN), Some(&locker(ANN)), "she can take it again");
    drop(g);
    put(with);
    let (g, _) = open(&disk);
    check(&g);
    assert_eq!(gun_of(&g, ANN), None, "no second gun");
}

#[test]
fn a_made_part_blade_and_grenade_are_used_once_and_never_doubled() {
    let disk = made();
    let (mut g, shelf) = open(&disk);
    // The books balance: each is in the locker until it is used, and then gone from it.
    let left = |g: &G| g.jobs().ledger().items_at(&locker(ANN).place).filter(|i| g.jobs().ledger().holder(*i) == Some(&locker(ANN))).count();
    let before = left(&g);
    let cards = stored(&mut g, ANN, shelf);
    for id in ["muzzle_hider", "kettle_knife", "dray_smoke"] {
        assert_eq!(cards.iter().find(|c| c.id == id).unwrap().made.as_ref().unwrap().by, "Ann", "{id} is on the rack");
    }
    assert_eq!(fight(&mut g, BOB, FightAction::FitPart { gun: 0, part: "muzzle_hider".into() }), Err(Refusal::Gone), "it is not his");
    // Straight onto the gun, though the reply is lost and it is asked twice.
    let once = tx();
    for _ in 0..2 {
        let _ = g.request(ANN, once, Action::Fight(FightAction::FitPart { gun: 0, part: "muzzle_hider".into() }));
    }
    assert_eq!(kit(&g, ANN).guns[0].parts, ["muzzle_hider"]);
    assert_eq!(fight(&mut g, ANN, FightAction::FitPart { gun: 0, part: "muzzle_hider".into() }), Err(Refusal::Gone), "there was only one");
    fight(&mut g, ANN, FightAction::RemovePart { gun: 0, part: "muzzle_hider".into() }).unwrap();
    fight(&mut g, ANN, FightAction::FitPart { gun: 0, part: "muzzle_hider".into() }).unwrap();

    let had = kit(&g, ANN).thrown.get("dray_smoke").copied().unwrap_or(0);
    take(&mut g, ANN, KNIFE).unwrap();
    take(&mut g, ANN, SMOKE).unwrap();
    assert_eq!((take(&mut g, ANN, KNIFE), take(&mut g, ANN, SMOKE)), (Err(Refusal::Gone), Err(Refusal::Gone)));
    drop(g);
    let (mut g, shelf) = open(&disk);
    let k = kit(&g, ANN);
    assert_eq!((k.blade.as_deref(), k.thrown["dray_smoke"]), (Some("kettle_knife"), had + 1));
    assert_eq!(k.guns[0].parts, ["muzzle_hider"]);
    assert_eq!(left(&g), before - 3);
    assert!(stored(&mut g, ANN, shelf).iter().all(|c| !["muzzle_hider", "kettle_knife", "dray_smoke"].contains(&c.id.as_str())));
    check(&g);
}

#[test]
fn a_part_they_made_goes_into_a_build_for_nothing_and_only_once() {
    let disk = made();
    let (mut g, at) = open(&disk);
    let build = |from, at_most| FightAction::Build { target: at, point: "term_guns".into(), from, parts: vec!["muzzle_hider".into()], at_most };
    let new = || BuildFrom::New("ostrell_p9".into());
    let cat = tl_gear::catalogue::Catalogue::builtin();
    let (gun, part) = (cat.gun("ostrell_p9").unwrap().price, cat.part("muzzle_hider").unwrap().price);
    let had = g.jobs().ledger().credits(ANN);
    assert_eq!(fight(&mut g, BOB, build(new(), gun)), Err(Refusal::PriceMoved), "it is not his");
    for _ in 0..2 {
        g.request(ANN, TxId(9), Action::Fight(build(new(), gun))).unwrap();
    }
    assert_eq!(g.jobs().ledger().credits(ANN), had - gun);
    let paid: Vec<_> = events(&mut g, ANN).into_iter().filter_map(|e| if let GameEvent::Paid { amount, .. } = e { Some(amount) } else { None }).collect();
    assert_eq!(paid, [-gun], "told once, and the part is not counted as money");
    assert_ne!(g.jobs().ledger().holder(SIGHT), Some(&locker(ANN)), "it is used up");
    assert_eq!(kit(&g, ANN).guns.last().unwrap().parts, ["muzzle_hider"]);
    assert_eq!(fight(&mut g, ANN, build(new(), gun)), Err(Refusal::PriceMoved), "there was only one");
    fight(&mut g, ANN, build(new(), gun + part)).unwrap();
    check(&g);
}

fn range(g: &mut G, who: AccountId, target: EntityId, gun: Option<&str>) -> Result<(), Refusal> {
    let gun = gun.map(|id| Lent { id: id.into(), parts: Vec::new(), seed: 7, quality: 500 });
    fight(g, who, FightAction::Range { target, point: "term_guns".into(), gun })
}
/// Where they are once what was asked has been done.
fn stood(g: &mut G, who: AccountId) -> tl_core::Pose {
    g.step(|_, _| Control::None);
    g.fighting().unwrap().fighter(who).unwrap().foot.pose()
}
fn lane(events: &[GameEvent]) -> Option<Option<u8>> {
    events.iter().rev().find_map(|e| if let GameEvent::Fight(FightEvent::Range { lane }) = e { Some(*lane) } else { None })
}

#[test]
fn a_gun_tried_at_the_range_is_only_lent_and_hurts_nobody() {
    let (mut g, at) = open(&made());
    take(&mut g, ANN, GUN).unwrap();
    let before = stood(&mut g, ANN);
    let own = g.fighting().unwrap().fighter(ANN).unwrap().saved().kit;
    assert!(!own.guns.is_empty());
    g.take_out();
    assert_eq!(fight(&mut g, ANN, FightAction::LeaveRange), Err(Refusal::TooFar));
    assert_eq!(range(&mut g, ANN, at, Some("no_such_gun")), Err(Refusal::Invalid));
    range(&mut g, ANN, at, Some("kettle_lever")).unwrap();
    assert_eq!(lane(&events(&mut g, ANN)), Some(Some(0)));
    range(&mut g, BOB, at, None).unwrap();
    assert_eq!(lane(&events(&mut g, BOB)), Some(Some(1)));

    let b = scene().iter().find(|b| b.name == "firing_range").unwrap();
    let stand = b.out(b.place.spawn("lane_1").unwrap().at, DQuat::IDENTITY);
    assert!(stood(&mut g, ANN).pos.distance(stand.pos) < 0.1);
    assert_eq!(kit(&g, ANN).guns.len(), 1);
    assert!(kit(&g, ANN).guns[0].loaded() > 0);
    assert_eq!(g.fighting().unwrap().fighter(ANN).unwrap().saved().kit, own, "what is theirs is kept aside");
    // Nothing of theirs can be changed by way of the lent one.
    assert_eq!(fight(&mut g, ANN, FightAction::Store { gun: 0 }), Err(Refusal::NotAllowed));
    g.with_fight(|f, h| f.harm_for_test(h, BOB, Some(ANN), tl_core::person::Limb::Chest, 60.0));
    assert!(!g.fighting().unwrap().body_of(BOB).unwrap().bleeding().contains(&true));

    // Another gun in the same lane, then their own guns, as copies.
    range(&mut g, ANN, at, Some("ostrell_p9")).unwrap();
    assert_eq!(lane(&events(&mut g, ANN)), Some(Some(0)));
    range(&mut g, ANN, at, None).unwrap();
    assert_eq!(kit(&g, ANN).guns.len(), own.guns.len());

    fight(&mut g, ANN, FightAction::LeaveRange).unwrap();
    assert_eq!(lane(&events(&mut g, ANN)), Some(None));
    assert_eq!(*kit(&g, ANN), own);
    assert!(stood(&mut g, ANN).pos.distance(before.pos) < 0.1);
}

#[test]
fn whoever_is_at_the_range_when_the_server_stops_can_still_walk_out() {
    let (mut g, _) = open(&made());
    let b = scene().iter().find(|b| b.name == "firing_range").unwrap();
    // At a lane with no gun of the house: they may ask for one there.
    g.move_person(ANN, b.out(b.place.point("term_lane_2").unwrap().at, DQuat::IDENTITY));
    g.step(|_, _| Control::None);
    let target = g.building_named("firing_range").unwrap();
    fight(&mut g, ANN, FightAction::Range { target, point: "term_lane_2".into(), gun: None }).unwrap();
    assert!(g.fighting().unwrap().fighter(ANN).unwrap().loan.is_some());
    fight(&mut g, ANN, FightAction::LeaveRange).unwrap();
    assert!(stood(&mut g, ANN).pos.distance(b.pose.pos) > 30.0, "out in the street");

    g.move_person(ANN, b.out(b.place.point("way_shop").unwrap().at, DQuat::IDENTITY));
    g.step(|_, _| Control::None);
    fight(&mut g, ANN, FightAction::LeaveRange).unwrap();
    let town = scene().iter().find(|b| b.name == "vantry").unwrap();
    let door = town.out(town.place.point("way_range").unwrap().at, DQuat::IDENTITY);
    assert!(stood(&mut g, ANN).pos.distance(door.pos) < 0.1, "outside the gunsmith's door to the range");

    // And from there back in, by that same door.
    let target = g.building_named("vantry").unwrap();
    fight(&mut g, ANN, FightAction::Range { target, point: "way_range".into(), gun: None }).unwrap();
    let lane = b.out(b.place.spawn("lane_1").unwrap().at, DQuat::IDENTITY);
    assert!(stood(&mut g, ANN).pos.distance(lane.pos) < 0.1);
}

/// From the locker to the bag, to the ground, to someone else, and through a death and a kill in between.
#[test]
fn a_made_gun_changes_hands_over_the_ground_and_is_never_in_two_places() {
    let disk = made();
    let (mut g, _) = open(&disk);
    let shift = |g: &mut G, who, what, from, to| fight(g, who, FightAction::Move { what, from, to, count: 1, onto: None });
    let it = Held::Made { item: GUN };
    let holder = |g: &G| g.jobs().ledger().holder(GUN).unwrap().clone();
    // A bigger pack first: a submachine gun and a plate do not go in the small one together.
    shift(&mut g, ANN, it.clone(), Nook::Locker, Nook::Bag).unwrap();
    shift(&mut g, ANN, Held::Made { item: KNIFE }, Nook::Locker, Nook::Bag).unwrap();
    assert!(g.jobs().ledger().holder(KNIFE).is_none_or(|h| h.owner != ANN), "a made knife is like any other once it is out");
    check(&g);
    assert_eq!(shift(&mut g, BOB, it.clone(), Nook::Locker, Nook::Bag), Err(Refusal::Gone), "it is not in his");
    shift(&mut g, ANN, it.clone(), Nook::Bag, Nook::Ground).unwrap();
    assert_eq!(holder(&g), Holder::new(ANN, Place::Store("pile".into())));
    drop(g);
    let (mut g, _) = open(&disk);
    let pile = g.fighting().unwrap().others().find(|o| matches!(o.1, EntityKind::Pack { .. })).expect("it lies there").0;
    shift(&mut g, BOB, it.clone(), Nook::Pile(pile), Nook::Worn).unwrap();
    assert_eq!(shift(&mut g, ANN, it.clone(), Nook::Pile(pile), Nook::Worn), Err(Refusal::Gone));
    check(&g);
    let at = gun_of(&g, BOB).unwrap();
    shift(&mut g, BOB, Held::Gun { at: at as u8, id: "ostrell_p9".into() }, Nook::Worn, Nook::Bag).unwrap();
    // He dies with it in his backpack, and she takes it back.
    g.with_fight(|f, h| f.harm_for_test(h, BOB, None, tl_core::person::Limb::Chest, 5000.0));
    let _ = fight(&mut g, BOB, FightAction::LetGo);
    assert_eq!(holder(&g), Holder::new(BOB, Place::Store("pile".into())));
    check(&g);
    let pile = g.fighting().unwrap().others().find(|o| matches!(o.1, EntityKind::Pack { .. })).expect("his").0;
    shift(&mut g, ANN, it.clone(), Nook::Pile(pile), Nook::Bag).unwrap();
    shift(&mut g, ANN, it, Nook::Bag, Nook::Locker).unwrap();
    assert_eq!(holder(&g), locker(ANN));
    check(&g);
}

#[test]
fn a_failing_disk_neither_copies_nor_loses_what_lies_on_the_ground() {
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        let disk = made();
        let (mut g, _) = open(&disk);
        let all = g.with_fight(|f, h| f.tally(h)).unwrap();
        let down = FightAction::Move { what: Held::Dressings, from: Nook::Bag, to: Nook::Ground, count: 2, onto: None };
        disk.fail_after(0, fault);
        let _ = fight(&mut g, ANN, down);
        disk.restart();
        let _ = fight(&mut g, ANN, FightAction::Rummage);
        assert_eq!(g.with_fight(|f, h| f.tally(h)).unwrap(), all, "{fault:?}");
        let pile = g.fighting().unwrap().others().find(|o| matches!(o.1, EntityKind::Pack { .. })).map(|o| o.0);
        if let Some(who) = pile {
            disk.fail_after(0, fault);
            let _ = fight(&mut g, BOB, FightAction::Search { who });
            disk.restart();
            let _ = fight(&mut g, BOB, FightAction::Rummage);
            assert_eq!(g.with_fight(|f, h| f.tally(h)).unwrap(), all, "{fault:?}");
        }
        drop(g);
        let (mut g, _) = open(&disk);
        assert_eq!(g.with_fight(|f, h| f.tally(h)).unwrap(), all, "{fault:?} and a kill");
    }
}

#[test]
fn others_are_told_what_hangs_on_the_chest_and_it_changes_as_it_is_used() {
    let disk = made();
    let (mut g, _) = open(&disk);
    let loops = |events: Vec<GameEvent>, of: EntityId| events.into_iter().filter_map(|e| if let GameEvent::Fight(FightEvent::Chest { who, loops }) = e { (who == of).then_some(loops) } else { None }).next_back();
    let ann = match g.snapshot(ANN).unwrap().1 {
        Some(Own::Person { id, .. }) => id,
        other => panic!("{other:?}"),
    };
    let round = |g: &mut G, ticks| {
        for _ in 0..ticks {
            g.step(|_, _| Control::None);
        }
        loops(events(g, BOB), ann)
    };
    g.with_fight(|f, _| f.arm_for_test(ANN, "ostrell_p9"));
    let told = round(&mut g, 60).expect("Bob sees it");
    let k = kit(&g, ANN);
    let mags = k.pouch.belt.iter().filter(|m| m.count > 0).count();
    assert!(mags > 0 && told.iter().filter(|l| l.as_str() == "mag:ostrell_p9").count() > 0, "{told:?}");
    assert!(told.len() == 8, "a light chest has eight loops, and magazines fill them first: {told:?}");
    // A grenade thrown is a loop emptied.
    g.with_fight(|f, _| {
        let k = f.kit_for_test(ANN);
        k.pouch.belt.truncate(2);
        k.thrown.insert("dray_smoke".into(), 1);
    });
    // Putting the gun away has the kit told afresh.
    fight(&mut g, ANN, FightAction::Draw { gun: None }).unwrap();
    let before = round(&mut g, 30).expect("told again");
    assert_eq!(before[2..], ["dray_smoke".to_string(), "dressing".to_string()], "{before:?}");
    fight(&mut g, ANN, FightAction::Throw { kind: "dray_smoke".into(), dir: glam::DVec3::NEG_Z }).unwrap();
    let after = round(&mut g, 30).expect("told again");
    assert!(!after.iter().any(|l| l == "dray_smoke"), "{after:?}");
}
