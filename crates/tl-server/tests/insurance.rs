//! What a destroyed ship costs, what comes back and when, for each level of insurance. No network.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeMap, HashMap}, path::Path};
use tl_core::{calls::*, deal::*, msg::*, social::*, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{ship_id, Content, ItemKind};
use tl_ledger::{derive_id, Entry, Fault, Holder, MemoryStorage, Place, MINT, SCRAP};
use tl_server::{game::{Game, Start}, preview::Preview};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const START: u64 = 1_000;
type G = Game<MemoryStorage>;

fn open(disk: &MemoryStorage) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let files = std::fs::read_dir(data.join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    let specs: HashMap<_, _> = files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect();
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), specs, START).unwrap();
    g.start = Start::Flat;
    g.market = Some(tl_market::MarketSpec::standard());
    [Preview::Trade, Preview::Combat, Preview::Wick].iter().for_each(|p| g.turn_on(*p).unwrap());
    g
}
/// Every credit and item is somewhere, once.
fn audit(g: G, disk: &MemoryStorage) {
    drop(g);
    tl_ledger::Ledger::open(disk.clone()).unwrap().audit().unwrap();
}
fn wait(g: &mut G, ticks: u32) {
    (0..ticks).for_each(|_| g.step(|_, _| Control::None));
}
fn tx(name: &str) -> TxId {
    TxId(derive_id(name, &[]))
}
fn ask(g: &mut G, who: AccountId, name: &str, a: DealAsk) -> Result<(), Refusal> {
    g.request(who, tx(name), Action::Deal(a))
}
fn settle(g: &mut G, who: AccountId, name: &str, ship: ItemId, whole: bool) -> Result<(), Refusal> {
    g.request(who, tx(name), Action::Ships(ShipAsk::Settle { ship, whole, at_most: 400 }))
}
fn mine(g: &mut G, who: AccountId, ship: ItemId) -> OwnShip {
    g.take_out();
    g.request(who, TxId(rand::random()), Action::Deal(DealAsk::Ships)).unwrap();
    let all = g.take_out().into_iter().find_map(|(a, m)| if let (true, ToClient::Event(GameEvent::Deal(DealNews::Ships { mine, .. }))) = (a == who, m) { Some(mine) } else { None });
    all.unwrap().into_iter().find(|s| s.ship == ship).unwrap()
}
fn card(g: &mut G, who: AccountId, ship: ItemId) -> ShipCard {
    g.take_out();
    g.request(who, TxId(rand::random()), Action::Ships(ShipAsk::List)).unwrap();
    news(g, who).into_iter().find_map(|n| if let ShipNews::Yours { ships, .. } = n { ships.into_iter().find(|s| s.ship == ship) } else { None }).unwrap()
}
fn claim(g: &mut G, who: AccountId, ship: ItemId) -> Claim {
    let Call::Lost(c) = card(g, who, ship).call else { panic!("no claim on her") };
    c
}
fn news(g: &mut G, who: AccountId) -> Vec<ShipNews> {
    g.take_out().into_iter().filter_map(|(a, m)| if let (true, ToClient::Event(GameEvent::Ships(n))) = (a == who, m) { Some(n) } else { None }).collect()
}
fn money(g: &G, who: AccountId) -> i64 {
    g.jobs().ledger().credits(who)
}
fn first(g: &G, who: AccountId) -> ItemId {
    g.jobs().player(who).unwrap().first_ship
}
/// Where people arrive at Corrin.
fn in_hall(g: &G, who: AccountId) -> bool {
    let hall = &tl_sim::scene()[tl_sim::ride::hall(tl_world::body::CORRIN).unwrap()];
    let at = g.where_is(who).unwrap();
    at.frame == hall.pose.frame && at.pos.distance(hall.pose.pos) < 100.0
}
/// By the lift, clear of the pad.
fn aside(g: &mut G, who: AccountId) {
    g.move_person(who, tl_sim::scene()[0].out(DVec3::new(25.0, 0.1, 3.0), DQuat::IDENTITY));
}
fn join(g: &mut G, who: AccountId, credits: i64) {
    g.join(who, "Someone").unwrap();
    let has = money(g, who);
    if credits > 0 {
        g.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), credits));
    } else if has > 0 {
        g.give(TxId(rand::random()), &Entry::credits(Holder::wallet(who), Holder::wallet(MINT), has));
    }
    wait(g, 2);
    aside(g, who);
}
/// Rounds, missiles and decoys in her.
type Racks = (Vec<u16>, Vec<u16>, [u16; 3]);
fn racks(g: &mut G, ship: ItemId) -> Racks {
    let id = g.ship(ship).unwrap().0;
    let s = g.combat_mut().unwrap().systems(id).unwrap().0;
    (s.guns.iter().map(|g| g.rounds).collect(), s.racks.clone(), s.decoys)
}
/// Everything that is anybody's, but for what is scrapped and money: each item, what it is and whose.
fn things(g: &G) -> BTreeMap<ItemId, (String, AccountId, Place)> {
    let what = |i: ItemId| match g.jobs().item(i).map(|i| &i.kind) {
        Some(ItemKind::Ship { model }) => model.clone(),
        Some(ItemKind::Crate { good, .. }) => good.clone(),
        other => format!("{other:?}"),
    };
    g.jobs().ledger().items().filter(|(_, h)| h.owner != SCRAP).map(|(i, h)| (i, (what(i), h.owner, h.place.clone()))).collect()
}
fn aboard(g: &G, ship: ItemId) -> Vec<ItemId> {
    let mut all: Vec<_> = g.jobs().ledger().items_at(&Place::Ship(ship)).collect();
    all.sort_unstable();
    all
}
/// Her ship is out in empty space, with herself aboard.
fn fly_off(g: &mut G, who: AccountId, ship: ItemId) -> EntityId {
    let id = g.ship(ship).unwrap().0;
    g.move_person(who, Pose { frame: FrameId::Interior(id), pos: DVec3::ZERO, rot: DQuat::IDENTITY });
    let s = g.ship_mut(ship).unwrap();
    s.pose = Pose { frame: FrameId::System, pos: DVec3::new(1.0e8, 2.0e7, 5.0e7), rot: DQuat::IDENTITY };
    s.vel = Default::default();
    wait(g, 5);
    id
}
fn blow_up(g: &mut G, ship: ItemId) {
    let id = g.ship(ship).unwrap().0;
    let s = g.combat_mut().unwrap().systems_mut(id).unwrap();
    (s.hull, s.structure) = (0.0, 0.0);
    wait(g, 2);
}
/// An Escort Tern with three crates and half empty racks, insured and out in space.
fn loaded(g: &mut G, cover: Cover) -> ItemId {
    join(g, ANN, 500_000);
    let ship = first(g, ANN);
    ask(g, ANN, "escort", DealAsk::Refit { ship, model: "tern_escort".into(), at_most: 100_000 }).unwrap();
    wait(g, 60);
    ask(g, ANN, "tea", DealAsk::Buy { good: "tea_and_coffee".into(), crates: 3, at_most: 10_000, aboard: true }).unwrap();
    if cover > Cover::Hull {
        let price = mine(g, ANN, ship).covers.into_iter().find(|c| c.0 == cover).unwrap().1;
        ask(g, ANN, "insure", DealAsk::Insure { ship, cover, at_most: price }).unwrap();
    }
    let id = fly_off(g, ANN, ship);
    let s = g.combat_mut().unwrap().systems_mut(id).unwrap();
    s.guns.iter_mut().for_each(|g| g.rounds = 7);
    (s.racks[0], s.decoys) = (1, [1, 2, 3]);
    ship
}

/// The requirement itself: the quote is seen at the yard before leaving, the wait is that long to the second, and
/// what comes back is what was insured, once.
#[test]
fn shp_012_a_claim_returns_exactly_what_was_insured_once_after_the_wait_that_was_quoted() {
    for cover in [Cover::Hull, Cover::Parts, Cover::Cargo] {
        let disk = MemoryStorage::new();
        let mut g = open(&disk);
        let ship = loaded(&mut g, cover);
        let (quoted, before, had, held) = (card(&mut g, ANN, ship), things(&g), racks(&mut g, ship), money(&g, ANN));
        assert_eq!((quoted.cover, quoted.crates), (cover, 3));
        let crates = aboard(&g, ship);
        blow_up(&mut g, ship);

        // Nothing is gone and nothing is back yet. She and all in her wait where nobody can reach them.
        let now = |g: &G| things(g).into_iter().map(|(i, (what, who, _))| (i, what, who)).collect::<Vec<_>>();
        let then: Vec<_> = before.iter().map(|(i, (what, who, _))| (*i, what.clone(), *who)).collect();
        assert_eq!(now(&g), then);
        assert_eq!(card(&mut g, ANN, ship).at, ShipAt::Store { station: tl_world::body::CORRIN });
        assert!(in_hall(&g, ANN), "her crew is safe");
        let (bare, loose) = (cover == Cover::Hull, if cover == Cover::Cargo { 0 } else { 3 });
        let c = claim(&mut g, ANN, ship);
        assert_eq!(c, Claim { cover, seconds: quoted.wait, fee: 0, whole: 400, fit: bare, shells: bare, crates: loose }, "told what will be missing");

        g.set_now(START + u64::from(quoted.wait) - 1);
        assert_eq!(settle(&mut g, ANN, "early", ship, false), Err(Refusal::Busy), "a second too soon");
        g.set_now(START + u64::from(quoted.wait));
        g.take_out();
        wait(&mut g, 31);
        assert!(news(&mut g, ANN).contains(&ShipNews::Rebuilt { model: "tern_escort".into() }), "told when it is over");
        settle(&mut g, ANN, "claim", ship, false).unwrap();
        settle(&mut g, ANN, "claim", ship, false).unwrap(); // the reply was lost
        assert_eq!(settle(&mut g, ANN, "again", ship, false), Err(Refusal::Gone));
        assert_eq!(settle(&mut g, ANN, "and whole", ship, true), Err(Refusal::Gone));

        let mut want = before.clone();
        want.get_mut(&ship).unwrap().2 = Place::Site("corrin.hangar".into());
        if bare {
            want.get_mut(&ship).unwrap().0 = "tern".into();
        }
        if cover < Cover::Cargo {
            crates.iter().for_each(|i| drop(want.remove(i)));
        }
        assert_eq!(things(&g), want, "{cover:?}");
        assert_eq!(aboard(&g, ship), if cover == Cover::Cargo { crates } else { vec![] });
        assert_eq!(money(&g, ANN), held, "{cover:?}: neither paid nor earned");
        let back = racks(&mut g, ship);
        if bare {
            assert!(back.0.iter().chain(&back.1).chain(&back.2).all(|n| *n == 0), "{back:?}");
        } else {
            assert_eq!(back, had, "what was left in them and no more");
        }
        assert_eq!(mine(&mut g, ANN, ship).cover, Cover::Hull, "a claim uses the insurance up");

        // She comes up into a hangar by herself, and after a restart everything is as it was.
        wait(&mut g, 10 * 30);
        assert!(g.ship(ship).unwrap().1.on_ground());
        g.save();
        drop(g);
        let mut g = open(&disk);
        assert_eq!(things(&g), want);
        join(&mut g, ANN, 1);
        assert_eq!(racks(&mut g, ship), back);
        assert!(!matches!(card(&mut g, ANN, ship).call, Call::Lost(_)));
        audit(g, &disk);
    }
}

/// What it was before there was insurance: 400 credits, at once, with everything. Nobody is worse off.
#[test]
fn paying_has_her_whole_at_once_and_keeps_the_insurance() {
    for cover in [Cover::Hull, Cover::Cargo] {
        let mut g = open(&MemoryStorage::new());
        let ship = loaded(&mut g, cover);
        let (held, crates) = (money(&g, ANN), aboard(&g, ship));
        blow_up(&mut g, ship);
        assert_eq!(money(&g, ANN), held, "nothing is taken before she chooses");
        assert_eq!(g.request(ANN, tx("cheaper"), Action::Ships(ShipAsk::Settle { ship, whole: true, at_most: 399 })), Err(Refusal::PriceMoved));
        for _ in 0..2 {
            settle(&mut g, ANN, "whole", ship, true).unwrap();
        }
        assert_eq!(money(&g, ANN), held - 400);
        assert_eq!(aboard(&g, ship), crates);
        let own = mine(&mut g, ANN, ship);
        assert_eq!((own.model.as_str(), own.cover, own.lost), ("tern_escort", cover, None));
        let id = g.ship(ship).unwrap().0;
        let (sys, spec) = g.combat_mut().unwrap().systems(id).unwrap();
        assert_eq!((sys.hull, sys.racks[0]), (spec.hull, spec.racks[0].count));
        wait(&mut g, 10 * 30);
        assert!(g.ship(ship).unwrap().1.on_ground(), "up in a hangar");
    }
}

#[test]
fn someone_with_nothing_has_their_ship_back_at_once_for_nothing() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, 0);
    let ship = first(&g, ANN);
    fly_off(&mut g, ANN, ship);
    let id = g.ship(ship).unwrap().0;
    blow_up(&mut g, ship);
    assert!(!matches!(card(&mut g, ANN, ship).call, Call::Lost(_)));
    assert_eq!(g.where_is(ANN).unwrap().frame, FrameId::Interior(id), "still in her");
    assert!(g.ship(ship).unwrap().1.on_ground());
    assert_eq!(money(&g, ANN), 0);
}

/// Hiding the money after the loss does not make her cheaper, and never leaves anyone without a ship.
#[test]
fn the_price_is_fixed_when_it_happens() {
    let mut g = open(&MemoryStorage::new());
    let ship = loaded(&mut g, Cover::Hull);
    join(&mut g, BOB, 0);
    blow_up(&mut g, ship);
    let all = money(&g, ANN);
    g.give(tx("to Bob"), &Entry::credits(Holder::wallet(ANN), Holder::wallet(BOB), all));
    assert_eq!(claim(&mut g, ANN, ship).whole, 400);
    assert_eq!(settle(&mut g, ANN, "broke", ship, true), Err(Refusal::NotEnoughMoney));
    g.set_now(START + 1_000);
    settle(&mut g, ANN, "but not stranded", ship, false).unwrap();
    assert!(g.ship(ship).is_some());
}

/// Blowing her up is never cheaper than having her repaired was before, and not at all when friends do it.
#[test]
fn nobody_gains_by_blowing_up_their_own_ship() {
    // Damage she had before is charged, as far as the 400 that it always cost.
    let mut g = open(&MemoryStorage::new());
    let ship = loaded(&mut g, Cover::Cargo);
    let id = g.ship(ship).unwrap().0;
    let s = g.combat_mut().unwrap().systems_mut(id).unwrap();
    s.hull -= 150.0;
    wait(&mut g, 60);
    let owed = g.combat_mut().unwrap().owed(id);
    assert!(owed > 100, "{owed}");
    blow_up(&mut g, ship);
    let (c, held) = (claim(&mut g, ANN, ship), money(&g, ANN));
    assert_eq!(c.fee, owed.min(400));
    g.set_now(START + 1_000);
    assert_eq!(g.request(ANN, tx("for nothing"), Action::Ships(ShipAsk::Settle { ship, whole: false, at_most: 0 })), Err(Refusal::PriceMoved));
    settle(&mut g, ANN, "claim", ship, false).unwrap();
    assert_eq!(money(&g, ANN), held - c.fee);

    // Someone in her party on the trigger: no claim, and it costs what it did before there was one.
    for friends in [true, false] {
        let mut g = open(&MemoryStorage::new());
        g.social = Some(tl_social::Rules::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap());
        g.turn_on(Preview::Social).unwrap();
        let ship = loaded(&mut g, Cover::Cargo);
        g.join(BOB, "Bob").unwrap();
        wait(&mut g, 2);
        g.take_out();
        if friends {
            g.request(ANN, tx("invite"), Action::Social(SocialAsk::Invite(Whom::Named("Bob".into())))).unwrap();
            wait(&mut g, 40);
            let party = g.take_out().into_iter().find_map(|(to, m)| if let (BOB, ToClient::Event(GameEvent::Social(SocialNews::Circle(c)))) = (to, m) { c.invites.first().map(|i| i.id) } else { None }).unwrap();
            g.request(BOB, tx("yes"), Action::Social(SocialAsk::AnswerParty { party, yes: true })).unwrap();
        }
        let his = first(&g, BOB);
        let (hers, his, held) = (g.ship(ship).unwrap().0, g.ship(his).unwrap().0, money(&g, ANN));
        for _ in 0..40 {
            g.combat_mut().unwrap().harm(his, hers, 1.0e5);
        }
        wait(&mut g, 2);
        let open = matches!(card(&mut g, ANN, ship).call, Call::Lost(_));
        assert_eq!((open, held - money(&g, ANN)), (!friends, if friends { 400 } else { 0 }), "friends {friends}");
        assert_eq!((aboard(&g, ship).len(), mine(&mut g, ANN, ship).cover), (3, Cover::Cargo));
    }
}

#[test]
fn what_the_insurer_will_not_do() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, 200_000);
    join(&mut g, BOB, 0);
    let (tern, his) = (first(&g, ANN), first(&g, BOB));
    let insure = |ship, cover, at_most| DealAsk::Insure { ship, cover, at_most };
    let own = mine(&mut g, ANN, tern);
    let [(Cover::Parts, parts), (Cover::Cargo, cargo)] = own.covers[..] else { panic!("{:?}", own.covers) };
    assert_eq!(ask(&mut g, ANN, "his", insure(his, Cover::Parts, 400)), Err(Refusal::Gone));
    assert_eq!(ask(&mut g, ANN, "free", insure(tern, Cover::Hull, 400)), Err(Refusal::Invalid));
    assert_eq!(ask(&mut g, ANN, "dearer", insure(tern, Cover::Parts, parts - 1)), Err(Refusal::PriceMoved));
    assert_eq!(ask(&mut g, BOB, "poor", insure(his, Cover::Parts, 400)), Err(Refusal::NotEnoughMoney));
    let before = money(&g, ANN);
    for _ in 0..2 {
        ask(&mut g, ANN, "parts", insure(tern, Cover::Parts, parts)).unwrap();
    }
    assert_eq!(before - money(&g, ANN), parts, "once, though the answer was lost");
    assert_eq!(ask(&mut g, ANN, "twice", insure(tern, Cover::Parts, 400)), Err(Refusal::Invalid));
    ask(&mut g, ANN, "more", insure(tern, Cover::Cargo, cargo)).unwrap();
    assert_eq!(before - money(&g, ANN), cargo, "the dearer level costs the difference");
    // A ship without a hold has nothing in it to insure, and one in store can be insured.
    ask(&mut g, ANN, "stoat", DealAsk::BuyShip { model: "stoat".into(), at_most: 100_000 }).unwrap();
    let stoat = ship_id(tx("stoat"));
    assert_eq!(mine(&mut g, ANN, stoat).covers.iter().map(|c| c.0).collect::<Vec<_>>(), [Cover::Parts]);
    assert_eq!(ask(&mut g, ANN, "no hold", insure(stoat, Cover::Cargo, 400)), Err(Refusal::Invalid));
    ask(&mut g, ANN, "in store", insure(stoat, Cover::Parts, 400)).unwrap();

    // Not while she is out, and nobody settles for somebody else or without a loss.
    g.ship_mut(his).unwrap().pose.pos += DVec3::Y * 4_000.0;
    g.give(tx("rich"), &Entry::credits(Holder::wallet(MINT), Holder::wallet(BOB), 5_000));
    wait(&mut g, 2);
    assert_eq!(ask(&mut g, BOB, "out", insure(his, Cover::Parts, 400)), Err(Refusal::NotAllowed));
    assert_eq!(settle(&mut g, ANN, "no loss", tern, true), Err(Refusal::Gone));
    blow_up(&mut g, his);
    g.set_now(START + 1_000);
    assert_eq!(settle(&mut g, ANN, "not hers", his, true), Err(Refusal::Gone));
    // Until it is settled she cannot be called, towed, insured or fitted out.
    aside(&mut g, BOB);
    assert_eq!(g.request(BOB, tx("call"), Action::Ships(ShipAsk::Call { ship: his, at_most: 400 })), Err(Refusal::Busy));
    assert!(g.request(BOB, tx("tow"), Action::Say { channel: Channel::Nearby, text: "/tow".into() }).is_err());
    assert_eq!(ask(&mut g, BOB, "late", insure(his, Cover::Parts, 400)), Err(Refusal::Busy));
    assert!(ask(&mut g, BOB, "fit", DealAsk::Refit { ship: his, model: "tern_cargo".into(), at_most: 100_000 }).is_err());
    settle(&mut g, BOB, "his own", his, false).unwrap();
}

/// A kill of the server, or a disk that fails, at every step from the loss to her being back.
#[test]
fn a_server_that_dies_half_way_neither_loses_nor_doubles_anything() {
    for (whole, cover) in [(false, Cover::Parts), (false, Cover::Cargo), (true, Cover::Hull)] {
        for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
            for n in 0..6 {
                let say = format!("{fault:?} {n}, {cover:?}, whole {whole}");
                let disk = MemoryStorage::new();
                let mut g = open(&disk);
                let ship = loaded(&mut g, cover);
                g.save();
                let (held, crates) = (money(&g, ANN), aboard(&g, ship));
                disk.fail_after(n, fault);
                blow_up(&mut g, ship);
                g.set_now(START + 1_000);
                wait(&mut g, 31);
                let _ = settle(&mut g, ANN, "claim", ship, whole);
                wait(&mut g, 5 * 30);
                drop(g);
                disk.restart();

                let mut g = open(&disk);
                join(&mut g, ANN, 1);
                // The client asks again with the same request. If even the loss was forgotten, she is out there still.
                g.set_now(START + 2_000);
                let open = matches!(card(&mut g, ANN, ship).call, Call::Lost(_));
                let again = settle(&mut g, ANN, "claim", ship, whole);
                assert!(!open || again.is_ok(), "{say}: {again:?}");
                let paid = held + 1 - money(&g, ANN);
                let settled = again.is_ok();
                // Once she could not be saved as lost, she came home for the 400 of before.
                assert!(paid == 400 || paid == 0 && !(whole && settled), "{say}: paid {paid}");
                let kept = if settled && !whole && cover < Cover::Cargo { vec![] } else { crates };
                assert_eq!(aboard(&g, ship), kept, "{say}");
                assert_eq!(things(&g).values().filter(|t| t.1 == ANN).count(), 1 + kept.len(), "{say}");
                assert!(g.ship(ship).is_some(), "{say}");
                audit(g, &disk);
            }
        }
    }
}

/// The wait goes on while nobody is there, also with the server off, and the owner hears of it on coming back.
#[test]
fn an_owner_who_was_away_loses_nothing_and_is_told() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    let ship = loaded(&mut g, Cover::Hull);
    join(&mut g, BOB, 0);
    let id = g.ship(ship).unwrap().0;
    g.move_person(BOB, Pose { frame: FrameId::Interior(id), pos: DVec3::new(0.0, 0.0, 1.0), rot: DQuat::IDENTITY });
    aside(&mut g, ANN);
    g.leave(ANN);
    wait(&mut g, 6 * 60 * 30); // her body is gone too
    let crates = aboard(&g, ship);
    g.take_out();
    blow_up(&mut g, ship);
    assert!(news(&mut g, BOB).contains(&ShipNews::Saved { model: "tern_escort".into() }));
    assert!(in_hall(&g, BOB));
    g.save();
    drop(g);

    let mut g = open(&disk);
    g.set_now(START + 7 * 86_400);
    wait(&mut g, 60);
    assert_eq!(aboard(&g, ship), crates, "nothing is decided for her");
    g.take_out();
    g.join(ANN, "Ann").unwrap();
    let told = news(&mut g, ANN).into_iter().find_map(|n| if let ShipNews::Yours { ships, told: true, .. } = n { Some(ships) } else { None }).expect("told on joining");
    let Call::Lost(c) = told[0].call else { panic!("{told:?}") };
    assert_eq!((c.seconds, c.crates), (0, 3));
    settle(&mut g, ANN, "claim", ship, false).unwrap();
    assert_eq!(aboard(&g, ship), []);
}

/// What a friend has in her hold is not for her owner to give up.
#[test]
fn what_belongs_to_somebody_else_always_comes_back() {
    let mut g = open(&MemoryStorage::new());
    let ship = loaded(&mut g, Cover::Hull);
    join(&mut g, BOB, 1);
    let crates = aboard(&g, ship);
    let (from, to) = (Holder::new(ANN, Place::Ship(ship)), Holder::new(BOB, Place::Ship(ship)));
    g.give(tx("a gift"), &Entry::item(from, to, crates[0]));
    blow_up(&mut g, ship);
    g.set_now(START + 1_000);
    assert_eq!(claim(&mut g, ANN, ship).crates, 2);
    settle(&mut g, ANN, "claim", ship, false).unwrap();
    assert_eq!(aboard(&g, ship), [crates[0]]);
}

/// Something to do meanwhile: another ship of theirs, if they have one.
#[test]
fn another_ship_can_be_flown_while_she_is_waited_for() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, 200_000);
    let tern = first(&g, ANN);
    ask(&mut g, ANN, "escort", DealAsk::Refit { ship: tern, model: "tern_escort".into(), at_most: 100_000 }).unwrap();
    ask(&mut g, ANN, "wren", DealAsk::BuyShip { model: "wren".into(), at_most: 50_000 }).unwrap();
    let wren = ship_id(tx("wren"));
    fly_off(&mut g, ANN, tern);
    blow_up(&mut g, tern);
    aside(&mut g, ANN);
    ask(&mut g, ANN, "out", DealAsk::BringShip { ship: wren }).unwrap();
    assert!(g.ship(tern).is_none() && g.ship(wren).is_some());
    assert!(mine(&mut g, ANN, tern).lost.is_some());
    assert_eq!(card(&mut g, ANN, tern).at, ShipAt::Store { station: tl_world::body::CORRIN }, "and she is still listed");
    assert_eq!(ask(&mut g, ANN, "back", DealAsk::BringShip { ship: tern }), Err(Refusal::Busy));
    g.save();
    drop(g);
    let mut g = open(&disk);
    join(&mut g, ANN, 1);
    g.set_now(START + 1_000);
    settle(&mut g, ANN, "claim", tern, false).unwrap();
    assert_eq!(mine(&mut g, ANN, tern).model, "tern");
    ask(&mut g, ANN, "now", DealAsk::BringShip { ship: tern }).unwrap();
    let (sys, r) = (g.ship(tern).unwrap().1.hull, racks(&mut g, tern));
    assert!(sys == 1.0 && r.0.iter().all(|n| *n == 0), "{r:?}");
}

/// To be with friends on another copy of the system: the claim goes along, and is settled there once.
#[test]
fn a_claim_goes_along_to_another_server() {
    let (from, to) = (MemoryStorage::new(), MemoryStorage::new());
    let (mut a, mut b) = (open(&from), open(&to));
    let ship = loaded(&mut a, Cover::Cargo);
    blow_up(&mut a, ship);
    wait(&mut a, 30);
    let parcel = a.pack(&[ANN], tx("move"), "b").unwrap();
    b.unpack(&parcel).unwrap();
    a.delivered(parcel.id).unwrap();
    b.join(ANN, "Ann").unwrap();
    assert_eq!(claim(&mut b, ANN, ship).cover, Cover::Cargo);
    b.set_now(START + 1_000);
    settle(&mut b, ANN, "claim", ship, false).unwrap();
    assert_eq!((aboard(&b, ship).len(), aboard(&a, ship).len()), (3, 0));
    audit(b, &to);
}

/// A save from before there was insurance has none of its fields.
#[test]
fn an_old_save_opens_and_every_ship_in_it_has_its_hull_insured() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, 5_000);
    let ship = first(&g, ANN);
    drop(g);
    let rows = tl_ledger::Ledger::open(disk.clone()).unwrap().records(tl_jobs::KIND_ITEM).unwrap();
    assert!(rows.iter().all(|(_, b)| !String::from_utf8_lossy(b).contains("cover") && !String::from_utf8_lossy(b).contains("lost")), "such a save looks like one from before");
    let mut g = open(&disk);
    join(&mut g, ANN, 1);
    assert_eq!(mine(&mut g, ANN, ship).cover, Cover::Hull);
    fly_off(&mut g, ANN, ship);
    blow_up(&mut g, ship);
    g.set_now(START + 1_000);
    settle(&mut g, ANN, "claim", ship, false).unwrap();
    assert!(g.ship(ship).is_some());
}

/// The same with any ship that goes below: the store is no dock. It used to mend her and fill her racks for nothing.
#[test]
fn a_ship_comes_out_of_the_store_as_damaged_and_as_empty_as_she_went_in() {
    for restart in [false, true] {
        let disk = MemoryStorage::new();
        let mut g = open(&disk);
        join(&mut g, ANN, 1_000);
        let ship = first(&g, ANN);
        wait(&mut g, 60);
        let id = g.ship(ship).unwrap().0;
        let s = g.combat_mut().unwrap().systems_mut(id).unwrap();
        s.hull *= 0.5;
        s.guns.iter_mut().for_each(|g| g.rounds = 7);
        let had = racks(&mut g, ship);
        g.move_person(ANN, Pose { frame: FrameId::Body(tl_world::body::CORRIN), pos: DVec3::new(0.0, 500.0, 0.0), rot: DQuat::IDENTITY });
        wait(&mut g, 2);
        assert!(g.store_ship(ship, tl_world::body::CORRIN));
        wait(&mut g, 60);
        g.save();
        if restart {
            drop(g);
            g = open(&disk);
            join(&mut g, ANN, 1);
            wait(&mut g, 2);
        }
        aside(&mut g, ANN);
        g.request(ANN, tx("call"), Action::Ships(ShipAsk::Call { ship, at_most: 0 })).unwrap();
        wait(&mut g, 30 * 30);
        let hull = g.ship(ship).unwrap().1.hull;
        assert!((hull - 0.5).abs() < 0.01, "{hull}");
        assert_eq!(racks(&mut g, ship), had);
    }
}
