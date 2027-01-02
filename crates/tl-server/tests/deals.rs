//! Shops, stalls, contracts and face-to-face trade in the running game, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{deal::*, msg::*, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Ctx, Goal, JobDef, Jobs, Verb};
use tl_ledger::{Asset, Entry, Fault, Holder, Ledger, MemoryStorage, Place, MINT};
use tl_market::{till, warehouse, MarketSpec};
use tl_server::{game::Game, preview::Preview};
use tl_world::body;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type G = Game<MemoryStorage>;

fn shut(disk: &MemoryStorage) -> G {
    shut_with(disk, |_| {})
}
fn shut_with(disk: &MemoryStorage, change: impl Fn(&mut Content)) -> G {
    static CONTENT: std::sync::OnceLock<Content> = std::sync::OnceLock::new();
    let content = CONTENT.get_or_init(|| Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap());
    let mut content = content.clone();
    change(&mut content);
    Game::open(disk.clone(), content, HashMap::from([("tern".to_string(), ShipSpec::tern())]), 1_000).unwrap()
}
fn open(disk: &MemoryStorage) -> G {
    open_with(disk, |_| {})
}
fn open_with(disk: &MemoryStorage, change: impl Fn(&mut Content)) -> G {
    let mut g = shut_with(disk, change);
    g.market = Some(MarketSpec::standard());
    g.turn_on(Preview::Trade).unwrap();
    g
}
fn tx(name: &str) -> TxId {
    TxId(tl_ledger::derive_id(name, &[]))
}
fn ask(g: &mut G, who: AccountId, name: &str, a: DealAsk) -> Result<(), Refusal> {
    g.request(who, tx(name), Action::Deal(a))
}
/// Everything said about trade since last time.
fn news(g: &mut G, who: AccountId) -> Vec<DealNews> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == who);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Deal(n)) = m { Some(n) } else { None }).collect()
}
fn shop(g: &mut G, who: AccountId) -> Shop {
    g.take_out();
    g.request(who, TxId(rand::random()), Action::Deal(DealAsk::Shop)).unwrap();
    news(g, who).into_iter().find_map(|n| if let DealNews::Shop(s) = n { Some(s) } else { None }).unwrap()
}
fn money(g: &G, who: AccountId) -> i64 {
    g.jobs().ledger().credits(who)
}
/// By the freight lift of one of Corrin's hangars.
fn hangar(n: usize) -> Pose {
    let b = &tl_sim::scene()[n];
    b.out(DVec3::new(18.0, 0.0, 3.0), DQuat::IDENTITY)
}
fn vantry() -> Pose {
    Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(18.0, 0.0, 10.0), rot: DQuat::IDENTITY }
}
fn join(g: &mut G, who: AccountId, name: &str, at: Pose) -> EntityId {
    let id = g.join(who, name).unwrap();
    g.vouch(who);
    g.move_person(who, at);
    // A tick, so that ships settle on their pads.
    g.step(|_, _| Control::None);
    g.take_out();
    id
}
/// The market's own numbers, and the ledger's, for every shelf and till.
fn check(g: &mut G) {
    let m = g.deals().unwrap().market().clone();
    let l = g.jobs().ledger();
    for p in &m.spec().places {
        assert_eq!(l.credits(till(&p.key).owner), m.till(&p.key).unwrap(), "{}", p.key);
        for s in &p.shelves {
            assert_eq!(l.balance(&warehouse(&p.key), &Asset::Bulk(s.good.clone())), m.stock(&p.key, &s.good).unwrap(), "{} at {}", s.good, p.key);
        }
    }
}
fn buy(good: &str, crates: u32, aboard: bool) -> DealAsk {
    DealAsk::Buy { good: good.into(), crates, at_most: 1_000_000, aboard }
}

#[test]
fn switched_off_there_is_no_trade_and_nothing_is_saved() {
    let mut g = shut(&MemoryStorage::new());
    join(&mut g, ANN, "Ann", hangar(0));
    for a in [DealAsk::Shop, DealAsk::Contracts, buy("tea_and_coffee", 1, false)] {
        assert_eq!(g.request(ANN, TxId(rand::random()), Action::Deal(a)), Err(Refusal::Invalid));
    }
    assert!(news(&mut g, ANN).is_empty());
    assert_eq!(g.jobs().ledger().credits(till("vantry").owner), 0);
}

#[test]
fn goods_bought_on_the_ring_stand_by_the_lift_and_sell_again() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, "Ann", hangar(0));
    // Bob's hangar is another one, so his goods must come out there.
    join(&mut g, BOB, "Bob", hangar(1));
    let before = shop(&mut g, ANN);
    assert_eq!((before.place.as_str(), before.crates.len()), ("corrin_ring", 0));
    let tea = before.shelves.iter().find(|s| s.good == "tea_and_coffee").unwrap().clone();
    let start = money(&g, ANN);
    assert_eq!(ask(&mut g, ANN, "cheap", DealAsk::Buy { good: tea.good.clone(), crates: 3, at_most: 1, aboard: false }), Err(Refusal::PriceMoved));
    for _ in 0..2 {
        // The reply was lost, so the client asks again.
        ask(&mut g, ANN, "tea", buy("tea_and_coffee", 3, false)).unwrap();
    }
    ask(&mut g, BOB, "bob's tea", buy("tea_and_coffee", 1, false)).unwrap();
    let paid = start - money(&g, ANN);
    assert_eq!(paid, tea.buy[2], "exactly what the shelf said three would cost");
    for (who, n, built) in [(ANN, 3, 0), (BOB, 1, 1)] {
        let mine: Vec<_> = g.crates().crates().filter(|(_, c)| g.jobs().ledger().holder(c.item).unwrap().owner == who).map(|(_, c)| c.pose).collect();
        assert_eq!(mine.len(), n);
        assert!(mine.iter().all(|p| p.pos.distance(hangar(built).pos) < 12.0), "{who:?}: {mine:?}");
    }
    check(&mut g);

    let now = shop(&mut g, ANN);
    let items: Vec<ItemId> = now.crates.iter().map(|c| c.item).collect();
    assert_eq!(items.len(), 3);
    let bobs = shop(&mut g, BOB).crates[0].item;
    let bring = now.shelves.iter().find(|s| s.good == "tea_and_coffee").unwrap().bring.clone();
    let before_sale = money(&g, ANN);
    assert_eq!(ask(&mut g, ANN, "theft", DealAsk::Sell { items: vec![bobs], at_least: 0 }), Err(Refusal::Gone));
    assert_eq!(ask(&mut g, ANN, "greedy", DealAsk::Sell { items: items.clone(), at_least: 10_000 }), Err(Refusal::PriceMoved));
    for _ in 0..2 {
        ask(&mut g, ANN, "sale", DealAsk::Sell { items: items.clone(), at_least: bring[2] }).unwrap();
    }
    assert_eq!((bring.len(), money(&g, ANN) - before_sale), (3, bring[2]), "exactly what the shop said they would bring");
    assert!(money(&g, ANN) < start && money(&g, ANN) > start - paid, "a round trip in one place always loses a little");
    assert_eq!(shop(&mut g, ANN).crates.len(), 0);
    check(&mut g);

    // Bought here and there, seen from elsewhere, with its age.
    g.move_person(ANN, vantry());
    let far = shop(&mut g, ANN);
    assert_eq!(far.place, "vantry");
    assert!(far.seen.iter().any(|s| s.place == "corrin_ring" && s.good == "tea_and_coffee" && s.age == 0));
    g.move_person(ANN, Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 0.0, -9_000.0), rot: DQuat::IDENTITY });
    assert_eq!(ask(&mut g, ANN, "far", DealAsk::Shop), Err(Refusal::TooFar));
}

#[test]
fn the_shops_of_the_arrivals_hall_are_corrins_however_the_wheel_stands() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, "Ann", hangar(1));
    let world = tl_world::World::with_sites();
    for point in ["term_port_1", "term_jobs_1"] {
        let spot = tl_sim::spots::find_spot(&world, &format!("corrin_hall/{point}")).unwrap();
        g.move_person(ANN, spot.foot.unwrap());
        for _ in 0..4 {
            assert_eq!(shop(&mut g, ANN).place, "corrin_ring", "at {point}");
            (0..7 * 30).for_each(|_| g.step(|_, _| tl_core::msg::Control::None));
        }
    }
    // What she buys there comes out by the freight lift of a hangar, not among the seats.
    ask(&mut g, ANN, "tea", buy("tea_and_coffee", 1, false)).unwrap();
    let crates: Vec<_> = g.crates().crates().map(|(_, c)| c.pose).collect();
    assert_eq!(crates.len(), 1);
    assert_eq!(crates[0].frame, FrameId::Body(body::CORRIN), "{crates:?}");
    check(&mut g);
}

#[test]
fn dock_hands_fill_the_ship_until_it_is_full() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, "Ann", hangar(0));
    let start = money(&g, ANN);
    ask(&mut g, ANN, "in", buy("tea_and_coffee", 10, true)).unwrap();
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    assert_eq!(g.jobs().ledger().items_at(&Place::Ship(ship)).count(), 10);
    let poses: Vec<_> = g.crates().crates().map(|(_, c)| (c.pose, c.strapped)).collect();
    for (i, (p, strapped)) in poses.iter().enumerate() {
        assert!(*strapped && matches!(p.frame, FrameId::Interior(_)));
        assert!(poses[..i].iter().all(|(q, _)| q.pos.distance(p.pos) > 1.19), "{poses:?}");
    }
    assert_eq!(ask(&mut g, ANN, "more", buy("tea_and_coffee", 24, true)), Err(Refusal::NoSpace));
    let s = shop(&mut g, ANN);
    assert!(s.crates.iter().all(|c| c.aboard));
    ask(&mut g, ANN, "out", DealAsk::Sell { items: s.crates.iter().map(|c| c.item).collect(), at_least: 0 }).unwrap();
    assert!(money(&g, ANN) < start);
    check(&mut g);
}

#[test]
fn a_restart_keeps_the_market_and_a_day_of_trade_adds_up() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, "Ann", hangar(0));
    ask(&mut g, ANN, "tea", buy("tea_and_coffee", 2, false)).unwrap();
    let m = g.deals().unwrap().market().clone();
    drop(g);
    let mut g = open(&disk);
    assert_eq!(*g.deals().unwrap().market(), m);
    // Ten minutes of ticks, and the shops move on.
    for _ in 0..(10 * 60 + 2) * 30 {
        g.step(|_, _| Control::None);
    }
    assert_eq!(g.deals().unwrap().market().minute(), 10);
    check(&mut g);
    drop(g);
    check(&mut open(&disk));
}

/// Buys and sells with the disk failing at every save in turn. Asking again must finish the job,
/// once, with books and market agreeing.
#[test]
fn trade_survives_a_failing_disk_at_every_save() {
    let story = |g: &mut G| -> Result<(), Refusal> {
        ask(g, ANN, "buy", buy("tea_and_coffee", 3, false))?;
        let items: Vec<ItemId> = (0..3).map(|n| tl_jobs::bought_id(tx("buy"), n)).collect();
        ask(g, ANN, "sell", DealAsk::Sell { items: items[..2].to_vec(), at_least: 0 })?;
        ask(g, ANN, "stall", DealAsk::List { item: items[2], price: 20 })
    };
    let mut calm = open(&MemoryStorage::new());
    join(&mut calm, ANN, "Ann", hangar(0));
    story(&mut calm).unwrap();
    let want = money(&calm, ANN);
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for n in 0..5 {
            let disk = MemoryStorage::new();
            let mut g = open(&disk);
            join(&mut g, ANN, "Ann", hangar(0));
            disk.fail_after(n, fault);
            let _ = story(&mut g);
            disk.restart();
            // Without a restart of the server, and then with one.
            story(&mut g).unwrap();
            check(&mut g);
            assert_eq!(money(&g, ANN), want, "{fault:?} at {n}");
            drop(g);
            let mut g = open(&disk);
            check(&mut g);
            assert_eq!((money(&g, ANN), g.jobs().listings().count()), (want, 1));
        }
    }
}

#[test]
fn a_stall_sells_to_whoever_comes_by() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, "Ann", hangar(0));
    join(&mut g, BOB, "Bob", hangar(0));
    ask(&mut g, ANN, "tea", buy("tea_and_coffee", 1, false)).unwrap();
    let item = tl_jobs::bought_id(tx("tea"), 0);
    ask(&mut g, ANN, "list", DealAsk::List { item, price: 25 }).unwrap();
    assert_eq!(g.crates().crates().count(), 0, "behind the counter");
    g.take_out();
    ask(&mut g, BOB, "look", DealAsk::Stalls).unwrap();
    let DealNews::Stalls { listings, .. } = &news(&mut g, BOB)[0] else { panic!() };
    assert_eq!((listings[0].seller.as_str(), listings[0].price, listings[0].mine), ("Ann", 25, false));
    let id = listings[0].id;
    g.move_person(BOB, vantry());
    assert_eq!(ask(&mut g, BOB, "too far", DealAsk::BuyListed { id }), Err(Refusal::TooFar));
    g.move_person(BOB, hangar(0));
    let (a, b) = (money(&g, ANN), money(&g, BOB));
    ask(&mut g, BOB, "deal", DealAsk::BuyListed { id }).unwrap();
    assert_eq!((money(&g, ANN), money(&g, BOB)), (a + 25, b - 25));
    assert_eq!(g.jobs().ledger().holder(item).unwrap().owner, BOB);
    assert_eq!(g.crates().crates().count(), 1);
}

#[test]
fn a_hauling_contract_is_posted_signed_and_paid_on_delivery() {
    let mut g = open(&MemoryStorage::new());
    let a = join(&mut g, ANN, "Ann", hangar(0));
    join(&mut g, BOB, "Bob", hangar(0));
    ask(&mut g, ANN, "tea", buy("tea_and_coffee", 1, false)).unwrap();
    let item = tl_jobs::bought_id(tx("tea"), 0);
    let form = |kind: &str| ContractForm {
        kind: kind.into(),
        about: "tea".into(),
        count: 1,
        from: String::new(), // where the crates are
        to: "vantry.pad".into(),
        crates: vec![item],
        flat: 200,
        share_bp: 0,
        least_share: 0,
        costs: 0,
        bond: 0,
        hours: 2,
    };
    assert_eq!(ask(&mut g, ANN, "scout", DealAsk::Post(form("contract_scout"))), Err(Refusal::Invalid), "nobody could check it yet");
    assert_eq!(ask(&mut g, ANN, "guard", DealAsk::Post(form("contract_guard"))), Err(Refusal::Invalid), "that is about a person, not crates");
    let (ann, bob) = (money(&g, ANN), money(&g, BOB));
    ask(&mut g, ANN, "post", DealAsk::Post(form("contract_haul"))).unwrap();
    assert_eq!(money(&g, ANN), ann - 200, "locked");
    g.take_out();
    ask(&mut g, BOB, "read", DealAsk::Contracts).unwrap();
    let DealNews::Contracts { open, .. } = &news(&mut g, BOB)[0] else { panic!() };
    assert_eq!((open[0].poster.as_str(), open[0].goods.as_slice()), ("Ann", ["tea_and_coffee_tonne".to_string()].as_slice()));
    let id = open[0].id;
    ask(&mut g, BOB, "sign", DealAsk::Sign { id }).unwrap();
    // It weighs a tonne, so the dock hands load it into Bob's ship.
    let crate_id = g.crates().crates().map(|(id, _)| id).next().unwrap();
    assert!(g.request(BOB, tx("by hand"), Action::PickUp { item: crate_id }).is_err());
    let cargo = |g: &mut G, who| shop(g, who).cargo.iter().map(|c| c.item).collect::<Vec<_>>();
    assert_eq!((cargo(&mut g, BOB), cargo(&mut g, ANN)), (vec![item], vec![]), "only for whoever carries it");
    let shift = |aboard| DealAsk::Shift { items: vec![item], aboard };
    ask(&mut g, BOB, "load", shift(true)).unwrap();
    ask(&mut g, BOB, "load", shift(true)).unwrap();
    let ship = g.jobs().player(BOB).unwrap().first_ship;
    assert_eq!(g.jobs().ledger().holder(item).unwrap().place, Place::Ship(ship));
    let (_, c) = g.crates().crates().next().unwrap();
    assert!(c.strapped && c.held.is_none() && matches!(c.pose.frame, FrameId::Interior(_)), "{c:?}");
    set_down_at_vantry(&mut g, BOB);
    let bob = money(&g, BOB).min(bob);
    ask(&mut g, BOB, "unload", shift(false)).unwrap();
    assert_eq!(money(&g, BOB), bob + 200);
    let held = g.jobs().ledger().holder(item).unwrap();
    assert_eq!((held.owner, &held.place), (ANN, &Place::Store("vantry.pad".into())));
    // And Ann fetches it there.
    assert_eq!(ask(&mut g, ANN, "not here", DealAsk::Fetch { item }), Err(Refusal::TooFar));
    g.move_person(ANN, vantry());
    ask(&mut g, ANN, "fetch", DealAsk::Fetch { item }).unwrap();
    assert_eq!(g.crates().crates().count(), 1);
    let _ = a;
}

/// Ann hires Bob for three minutes, and he signs.
fn hire(g: &mut G, n: &str) -> u64 {
    let nothing = String::new;
    let form = ContractForm { kind: "contract_guard".into(), about: nothing(), count: 3, from: nothing(), to: nothing(), crates: vec![], flat: 300, share_bp: 0, least_share: 0, costs: 0, bond: 0, hours: 1 };
    ask(g, ANN, &format!("post {n}"), DealAsk::Post(form)).unwrap();
    let id = g.jobs().postings().next().unwrap().0;
    ask(g, BOB, &format!("sign {n}"), DealAsk::Sign { id }).unwrap();
    id
}
fn wait(g: &mut G, seconds: u32) {
    (0..seconds * 30).for_each(|_| g.step(|_, _| Control::None));
}
/// Minutes Bob has served, while he is hired.
fn served(g: &G) -> Option<u32> {
    g.jobs().jobs_of(BOB).next().map(|j| j.count())
}

#[test]
fn in_flight_a_bodyguard_may_be_further_off() {
    let mut g = open(&MemoryStorage::new());
    for who in [ANN, BOB] {
        join(&mut g, who, "Someone", hangar(0));
    }
    hire(&mut g, "a trip");
    let ships = [ANN, BOB].map(|w| g.jobs().player(w).unwrap().first_ship);
    for (who, item) in [ANN, BOB].into_iter().zip(ships) {
        let ship = g.ship(item).unwrap().0;
        g.move_person(who, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 0.3, 0.0), rot: DQuat::IDENTITY });
    }
    for (apart, minutes) in [(1_000.0, 1), (9_000.0, 1), (2_000.0, 2)] {
        for _ in 0..62 {
            for (item, x) in ships.into_iter().zip([0.0, apart]) {
                let s = g.ship_mut(item).unwrap();
                s.pose = Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(x, 0.0, -5_000.0), ..s.pose };
                s.vel = Default::default();
            }
            wait(&mut g, 1);
        }
        assert_eq!(served(&g), Some(minutes), "{apart} metres");
    }
}

#[test]
fn a_bodyguard_whose_client_dies_keeps_the_pay_for_the_time_before() {
    let mut g = open(&MemoryStorage::new());
    g.turn_on(Preview::Fight).unwrap();
    for who in [ANN, BOB] {
        join(&mut g, who, "Someone", hangar(0));
    }
    let bob = money(&g, BOB);
    hire(&mut g, "in danger");
    wait(&mut g, 62);
    g.with_fight(|f, h| f.harm_for_test(h, ANN, None, tl_core::person::Limb::Head, 400.0));
    wait(&mut g, 2);
    assert_eq!((served(&g), money(&g, BOB)), (None, bob + 100));
}

#[test]
fn a_bodyguard_is_paid_for_the_minutes_spent_close_by() {
    let mut g = open(&MemoryStorage::new());
    let ann = join(&mut g, ANN, "Ann", hangar(0));
    join(&mut g, BOB, "Bob", hangar(0));
    let bob = money(&g, BOB);
    for (n, late) in [("first", false), ("second", true)] {
        let id = hire(&mut g, n);
        g.request(BOB, TxId(rand::random()), Action::ListJobs).unwrap();
        let told = g.take_out().into_iter().any(|(a, m)| a == BOB && matches!(m, ToClient::Event(GameEvent::Jobs { active, .. }) if active.iter().any(|c| c.guard == Some(ann) && c.notes.iter().any(|n| n.starts_with("Ann hired you for 3 minutes")))));
        assert!(told, "Bob reads whom to stay near");
        wait(&mut g, 62);
        assert_eq!(served(&g), Some(1));
        // Nobody is guarded from another moon.
        g.take_out();
        g.move_person(BOB, vantry());
        wait(&mut g, 90);
        assert_eq!(served(&g), Some(1));
        let told: Vec<_> = g.take_out().into_iter().filter(|(a, m)| *a == BOB && matches!(m, ToClient::Event(GameEvent::Jobs { active, .. }) if active.iter().any(|c| c.notes.iter().any(|n| n.starts_with("You are too far from Ann"))))).collect();
        assert_eq!(told.len(), 1, "Bob hears once that these minutes do not count");
        g.move_person(BOB, hangar(0));
        if late {
            g.request(BOB, tx("enough"), Action::AbandonJob { job: id }).unwrap();
        } else {
            wait(&mut g, 122);
        }
        assert_eq!(served(&g), None);
    }
    assert_eq!(money(&g, BOB), bob + 300 + 100, "all of the first, and a minute of the second");
}

#[test]
fn quick_hands_at_the_shop_are_not_turned_away() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, "Ann", hangar(0));
    rich(&mut g, ANN);
    for n in 0..40 {
        let what = if n % 2 == 0 { buy("tea_and_coffee", 1, false) } else { DealAsk::Sell { items: vec![tl_jobs::bought_id(tx(&format!("quick {}", n - 1)), 0)], at_least: 1 } };
        ask(&mut g, ANN, &format!("quick {n}"), what).unwrap_or_else(|e| panic!("number {n}: {e:?}"));
    }
    assert_eq!(ask(&mut g, ANN, "a script", buy("tea_and_coffee", 1, false)), Err(Refusal::Busy), "but nobody presses this fast for long");
    wait(&mut g, 61);
    ask(&mut g, ANN, "later", buy("tea_and_coffee", 1, false)).unwrap();
}

#[test]
fn two_people_swap_tea_for_money_and_walking_off_ends_it() {
    let mut g = open(&MemoryStorage::new());
    let a = join(&mut g, ANN, "Ann", hangar(0));
    let b = join(&mut g, BOB, "Bob", hangar(0));
    ask(&mut g, ANN, "tea", buy("tea_and_coffee", 1, false)).unwrap();
    let item = tl_jobs::bought_id(tx("tea"), 0);
    let start = |g: &mut G, n: &str| {
        ask(g, ANN, &format!("ask {n}"), DealAsk::Swap { with: b }).unwrap();
        assert_eq!(news(g, BOB).last(), Some(&DealNews::SwapAsked { by: a }));
        ask(g, BOB, &format!("yes {n}"), DealAsk::Swap { with: a }).unwrap();
    };
    start(&mut g, "1");
    g.move_person(BOB, vantry());
    for _ in 0..31 {
        g.step(|_, _| Control::None);
    }
    assert_eq!(news(&mut g, ANN).last(), Some(&DealNews::SwapOver { done: false }));
    g.move_person(BOB, hangar(0));
    start(&mut g, "2");
    assert_eq!(ask(&mut g, BOB, "not his", DealAsk::Offer { credits: 0, items: vec![item] }), Err(Refusal::TooFar));
    assert_eq!(ask(&mut g, BOB, "too much", DealAsk::Offer { credits: 1_000_000, items: vec![] }), Err(Refusal::NotEnoughMoney));
    ask(&mut g, ANN, "lay out", DealAsk::Offer { credits: 0, items: vec![item] }).unwrap();
    ask(&mut g, BOB, "pay", DealAsk::Offer { credits: 40, items: vec![] }).unwrap();
    let Some(DealNews::Swap(view)) = news(&mut g, ANN).pop() else { panic!() };
    assert_eq!((view.theirs.credits, view.mine.crates.len(), view.with), (40, 1, b));
    assert_eq!(ask(&mut g, ANN, "old", DealAsk::Agree { rev: view.rev - 1 }), Err(Refusal::Invalid));
    let (am, bm) = (money(&g, ANN), money(&g, BOB));
    ask(&mut g, ANN, "ok", DealAsk::Agree { rev: view.rev }).unwrap();
    assert_eq!(money(&g, ANN), am, "one is not enough");
    ask(&mut g, BOB, "ok too", DealAsk::Agree { rev: view.rev }).unwrap();
    ask(&mut g, BOB, "ok too", DealAsk::Agree { rev: view.rev }).unwrap();
    assert_eq!((money(&g, ANN), money(&g, BOB)), (am + 40, bm - 40));
    assert_eq!(g.jobs().ledger().holder(item).unwrap().owner, BOB);
    assert_eq!(news(&mut g, BOB).last(), Some(&DealNews::SwapOver { done: true }));
}

#[test]
fn a_trading_job_counts_goods_bought_where_it_starts_and_sold_where_it_ends() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.offer_all_work(true);
    join(&mut g, ANN, "Ann", hangar(0));
    let gift = Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 10_000);
    g.give(tx("gift"), &gift);
    let offer = g.jobs().offers(ANN).into_iter().find(|o| o.def == "trading_tea_for_the_tea_house").unwrap().id;
    g.request(ANN, tx("accept"), Action::AcceptJob { offer }).unwrap();
    let done = |g: &G| g.jobs().job(offer).unwrap().progress.clone();
    ask(&mut g, ANN, "water", buy("tea_and_coffee", 2, false)).unwrap();
    assert_eq!(done(&g).values().copied().collect::<Vec<_>>(), [2_000]);
    let items: Vec<ItemId> = (0..2).map(|n| tl_jobs::bought_id(tx("water"), n)).collect();
    ask(&mut g, ANN, "back", DealAsk::Sell { items, at_least: 0 }).unwrap();
    assert_eq!(done(&g).len(), 1, "selling it straight back earns nothing");
}

/// Saves someone who has done the first delivery, which has tests of its own.
fn after_the_first_delivery(disk: &MemoryStorage, who: AccountId) {
    let content = shut(&MemoryStorage::new()).jobs().content().clone();
    let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), content).unwrap();
    let ship = j.new_player(who).unwrap();
    let at = |name: &str| Ctx::new(tx(name), 1_000);
    let offer = j.offers(who).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
    j.accept(at("first"), who, offer, 1, &[]).unwrap();
    let item = j.jobs_of(who).next().unwrap().waiting().next().unwrap();
    j.pick_up(at("up"), who, item).unwrap();
    j.load(at("in"), who, item, ship, 24).unwrap();
    j.pick_up(at("out"), who, item).unwrap();
    j.set_down(at("down"), who, item, Some("vantry.clinic")).unwrap();
    assert_eq!(j.jobs_of(who).count(), 0);
}

/// How it is flown is tested with the first delivery. This sets the ship down at Vantry, with its owner in it.
fn set_down_at_vantry(g: &mut G, who: AccountId) {
    let ship = g.jobs().player(who).unwrap().first_ship;
    let above = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::Y * 8.0, rot: DQuat::IDENTITY };
    let (above, _) = g.world.change_frame(&above, &Default::default(), FrameId::Body(body::ORU), g.tick()).unwrap();
    let s = g.ship_mut(ship).unwrap();
    (s.pose, s.vel, s.visible.mode, s.visible.gear) = (above, Default::default(), tl_core::ship::FlightMode::Air, 1.0);
    let there = g.ship(ship).unwrap().0;
    g.move_person(who, Pose { frame: FrameId::Interior(there), pos: DVec3::new(0.0, 0.3, 0.0), rot: DQuat::IDENTITY });
    for _ in 0..900 {
        g.step(|_, _| Control::None);
    }
    assert!(g.ship(ship).unwrap().1.on_ground());
}

/// Work on trial is offered with trade switched on, and never asks for what this server cannot see.
#[test]
fn work_on_trial_can_be_done_between_the_two_ports() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, "Ann", hangar(0));
    let content = g.jobs().content().clone();
    let trials: Vec<_> = content.jobs.iter().filter(|(_, d)| d.trial).collect();
    assert!(trials.len() >= 43);
    let market = MarketSpec::standard();
    let sells = |station: &str, good: &str| {
        let place = if station == "corrin" { "corrin_ring" } else { station };
        market.places.iter().any(|p| p.key == place && p.shelves.iter().any(|s| s.good == good))
    };
    // Those with twists are played to the end in peaceful.rs.
    for (key, d) in trials.iter().filter(|(k, _)| !content.twists.contains_key(*k)) {
        assert!(!d.open, "{key}: open work is offered everywhere");
        for site in [&d.from, &d.to] {
            assert!(content.spots.contains_key(site), "{key}: {site} is not built");
        }
        let (from, to) = (&content.sites[&d.from].station, &content.sites[&d.to].station);
        let port = |p: &String| ["corrin", "vantry", "ostrell_picket"].contains(&p.as_str());
        let chosen = |i: usize| content.twists.get(*key).is_some_and(|t| t.choices.iter().any(|c| usize::from(c.step) == i));
        for (i, s) in d.steps.iter().enumerate() {
            let seen = match &s.goal {
                Goal::Enter(site) => content.spots.contains_key(site),
                Goal::Clearance(p) | Goal::Leave(p) | Goal::Land(p) => port(p),
                Goal::Air(b) => ["oru", "sill", "hale", "ondra"].contains(&b.as_str()),
                Goal::Load | Goal::Sit | Goal::Burn | Goal::Deliver => true,
                Goal::Do(Verb::Buy, good, _) => sells(from, good),
                Goal::Do(Verb::Sell, good, _) => sells(to, good),
                Goal::Do(Verb::Stow, good, n) => *good == d.good && *n == u32::from(d.crates) && content.goods[good].by_hand,
                Goal::Do(Verb::Sample | Verb::Heat | Verb::Crack, good, n) if good == "lampstone" => [from, to].iter().any(|s| *s == "vantry") && *n <= 10,
                Goal::Do(Verb::Refine, good, _) => to == "vantry" && good == "lampstone",
                Goal::Do(Verb::Accuse, _, _) => content.cases.contains_key(*key),
                Goal::Do(v, t, _) if content.fights.get(*key).is_some_and(|f| f.tells(*v, t)) => true,
                Goal::Do(..) if chosen(i) => true,
                Goal::Do(..) => content.marks.get(*key).is_some_and(|m| m.iter().any(|m| usize::from(m.step) == i)),
            };
            assert!(seen, "{key}: nobody would notice {:?}", s.goal);
        }
    }
    let offered = |g: &G| g.jobs().offers(ANN).into_iter().filter(|o| content.jobs[&o.def].trial).count();
    // This world has no outposts, so neither is there work that leads to one.
    let near = |k: &String, d: &JobDef| {
        let twist = content.twists.get(k);
        let eyes = twist.iter().filter_map(|t| t.watch.as_ref()).flat_map(|w| &w.eyes).map(|e| e.near);
        let marks = content.marks.get(k).into_iter().flatten().map(|m| m.near).chain(twist.iter().flat_map(|t| &t.choices).map(|c| c.near)).chain(eyes);
        let sites = [&d.from, &d.to].map(|s| content.sites[s].station.as_str());
        marks.map(|n| n.station()).chain(sites).all(|s| tl_jobs::outposts::named(s).is_none() && s != "ostrell_picket")
    };
    assert_eq!(offered(&g), trials.iter().filter(|(k, d)| d.after.is_none() && content.begun_with(k).is_none() && near(k, d)).count());
    // Work with guns among it: ship combat is on in every game.
    assert!(g.jobs().offers(ANN).iter().any(|o| content.fights.contains_key(&o.def)));
    let mut off = shut(&MemoryStorage::new());
    join(&mut off, ANN, "Ann", hangar(0));
    assert_eq!(offered(&off), 0);
}

/// Twenty tonnes of steel, from the board to the pay, with the dock hands at both ends.
#[test]
fn a_freight_job_is_loaded_flown_and_handed_over() {
    let disk = MemoryStorage::new();
    after_the_first_delivery(&disk, ANN);
    let mut g = open(&disk);
    join(&mut g, ANN, "Ann", hangar(1));
    let offer = g.jobs().offers(ANN).into_iter().find(|o| o.def == "hauling_twenty_tonnes_of_plate").unwrap().id;
    let before = money(&g, ANN);
    g.request(ANN, tx("accept"), Action::AcceptJob { offer }).unwrap();
    let cargo: Vec<ItemId> = shop(&mut g, ANN).cargo.iter().map(|c| c.item).collect();
    assert_eq!(cargo.len(), 20);
    ask(&mut g, ANN, "load", DealAsk::Shift { items: cargo.clone(), aboard: true }).unwrap();
    assert!(shop(&mut g, ANN).cargo.iter().all(|c| c.aboard));
    set_down_at_vantry(&mut g, ANN);
    ask(&mut g, ANN, "unload", DealAsk::Shift { items: cargo, aboard: false }).unwrap();
    let d = &g.jobs().content().jobs["hauling_twenty_tonnes_of_plate"];
    assert!(money(&g, ANN) > before + d.pay * 6 / 10 && money(&g, ANN) <= before + d.pay, "{} for a job that pays {}", money(&g, ANN) - before, d.pay);
    assert_eq!(g.jobs().jobs_of(ANN).count(), 0);
    check(&mut g);
}

fn works(g: &mut G, who: AccountId) -> Works {
    g.take_out();
    g.request(who, TxId(rand::random()), Action::Deal(DealAsk::Works)).unwrap();
    news(g, who).into_iter().find_map(|n| if let DealNews::Works(w) = n { Some(w) } else { None }).unwrap()
}
/// Opens at a time of day, since furnaces go by the calendar.
fn open_at(disk: &MemoryStorage, now: u64) -> G {
    let mut g = open(disk);
    g.set_now(now);
    g
}
/// Enough to buy a load of stone.
fn rich(g: &mut G, who: AccountId) {
    let tx = TxId(rand::random());
    g.give(tx, &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 20_000));
}

#[test]
fn stone_goes_into_the_furnace_and_rods_come_out() {
    let disk = MemoryStorage::new();
    let start = 1_000_000;
    let mut g = open_at(&disk, start);
    join(&mut g, ANN, "Ann", vantry());
    join(&mut g, BOB, "Bob", vantry());
    rich(&mut g, ANN);
    ask(&mut g, ANN, "stone", buy("lampstone", 9, false)).unwrap();
    let w = works(&mut g, ANN);
    let items: Vec<ItemId> = w.crates.iter().map(|c| c.item).collect();
    let row = w.melts.iter().find(|m| m.method == "slow_leach" && m.good == "lampstone").unwrap().clone();
    assert_eq!((items.len(), row.fee.len(), row.kg.len(), row.minutes.len()), (9, 9, 9, 9));
    let melt = |items: &[ItemId]| DealAsk::Melt { method: "slow_leach".into(), items: items.to_vec() };
    assert_eq!(ask(&mut g, BOB, "theft", melt(&items)), Err(Refusal::Gone));
    assert_eq!(ask(&mut g, ANN, "twice", melt(&[items[0], items[0]])), Err(Refusal::Invalid));
    assert_eq!(ask(&mut g, ANN, "none", melt(&[])), Err(Refusal::Invalid));
    assert_eq!(ask(&mut g, ANN, "how", DealAsk::Melt { method: "magic".into(), items: items.clone() }), Err(Refusal::Invalid));
    let before = money(&g, ANN);
    for _ in 0..2 {
        ask(&mut g, ANN, "melt", melt(&items)).unwrap();
    }
    assert_eq!(before - money(&g, ANN), row.fee[8], "the fee it showed, once");
    assert_eq!(g.pack(&[ANN], tx("away"), "b").err(), Some(Refusal::Busy), "her metal is in this furnace, so she stays on this server");
    let w = works(&mut g, ANN);
    assert_eq!((w.crates.len(), w.batches.len()), (0, 1));
    let batch = w.batches[0].clone();
    assert_eq!((batch.kg, batch.left, batch.takes), (row.kg[8], row.minutes[8], row.minutes[8]));
    assert_eq!(g.crates().crates().count(), 0, "the stone is gone from the pad");
    assert!(works(&mut g, BOB).batches.is_empty());
    let pour = DealAsk::Pour { id: batch.id, aboard: false };
    assert_eq!(ask(&mut g, ANN, "early", pour.clone()), Err(Refusal::Busy));
    assert_eq!(ask(&mut g, BOB, "not his", pour.clone()), Err(Refusal::Gone));
    g.move_person(ANN, hangar(0));
    assert_eq!(ask(&mut g, ANN, "far", pour.clone()), Err(Refusal::Gone), "the Ring has no furnace");
    drop(g);

    // It melts on while the server is down.
    let mut g = open_at(&disk, start + 60 * row.minutes[8] as u64);
    join(&mut g, ANN, "Ann", vantry());
    for _ in 0..2 {
        ask(&mut g, ANN, "pour", pour.clone()).unwrap();
    }
    let w = works(&mut g, ANN);
    let each = 40;
    assert_eq!((w.batches.len(), w.kept), (0, vec![("lampglass".to_owned(), row.kg[8] % each)]));
    let rods = shop(&mut g, ANN).crates;
    assert_eq!((rods.len() as i64, rods[0].good.as_str()), (row.kg[8] / each, "lampglass"));
    g.jobs().ledger();
    check(&mut g);
    let before = money(&g, ANN);
    ask(&mut g, ANN, "sell", DealAsk::Sell { items: rods.iter().map(|c| c.item).collect(), at_least: 1 }).unwrap();
    assert!(money(&g, ANN) > before);
    check(&mut g);
}

#[test]
fn whoever_looks_after_the_furnace_gets_more_metal() {
    let start = 1_000_000;
    let run = |choose: fn(bool) -> bool| {
        let disk = MemoryStorage::new();
        let mut g = open_at(&disk, start);
        join(&mut g, ANN, "Ann", vantry());
        join(&mut g, BOB, "Bob", vantry());
        rich(&mut g, ANN);
        ask(&mut g, ANN, "stone", buy("lampstone", 9, false)).unwrap();
        let items = works(&mut g, ANN).crates.iter().map(|c| c.item).collect();
        ask(&mut g, ANN, "melt", DealAsk::Melt { method: "slow_leach".into(), items }).unwrap();
        let first = works(&mut g, ANN).batches[0].clone();
        let mut wanted = vec![];
        for n in 0..4 {
            // It is remembered over a restart.
            drop(g);
            g = open_at(&disk, start + (first.takes * 60 * n / 4) as u64 + 60);
            join(&mut g, ANN, "Ann", vantry());
            join(&mut g, BOB, "Bob", vantry());
            let cold = works(&mut g, ANN).batches[0].wants.expect("it has drifted");
            wanted.push(cold);
            let tend = DealAsk::Tend { id: first.id, hotter: choose(cold) };
            assert_eq!(ask(&mut g, BOB, &format!("not his {n}"), tend.clone()), Err(Refusal::Gone));
            for _ in 0..2 {
                ask(&mut g, ANN, &format!("tend {n}"), tend.clone()).unwrap();
            }
            assert_eq!(works(&mut g, ANN).batches[0].wants, None, "seen to");
            assert_eq!(ask(&mut g, ANN, &format!("more {n}"), tend), Err(Refusal::Invalid), "once for each drift");
        }
        let last = works(&mut g, ANN).batches[0].clone();
        g.set_now(start + first.takes as u64 * 60);
        assert_eq!(works(&mut g, ANN).batches[0].wants, None, "it is done");
        ask(&mut g, ANN, "pour", DealAsk::Pour { id: first.id, aboard: false }).unwrap();
        let out = shop(&mut g, ANN).crates.len() as i64 * 40 + works(&mut g, ANN).kept.first().map_or(0, |k| k.1);
        assert_eq!(out, last.kg, "what it said");
        check(&mut g);
        (first, last)
    };
    let (first, best) = run(|cold| cold);
    assert!(first.more_kg > 0);
    assert_eq!((best.kg, best.more_kg), (first.kg + first.more_kg, 0));
    let (_, worst) = run(|cold| !cold);
    assert_eq!((worst.kg, worst.more_kg), (first.kg, 0));
}

#[test]
fn a_furnace_loses_nothing_when_the_disk_fails_at_any_save() {
    let story = |g: &mut G| -> Result<(), Refusal> {
        let items: Vec<ItemId> = (0..5).map(|n| tl_jobs::bought_id(tx("stone"), n)).collect();
        ask(g, ANN, "melt", DealAsk::Melt { method: "rush".into(), items })
    };
    let pour = |g: &mut G| -> Result<(), Refusal> {
        ask(g, ANN, &format!("look {}", rand::random::<u64>()), DealAsk::Works)?;
        let Some(b) = works(g, ANN).batches.first().cloned() else { return Ok(()) };
        ask(g, ANN, "pour", DealAsk::Pour { id: b.id, aboard: true })
    };
    let state = |g: &mut G| {
        let w = works(g, ANN);
        (money(g, ANN), w.kept, w.batches.len(), shop(g, ANN).crates.len())
    };
    let ready = |disk: &MemoryStorage| {
        let mut g = open_at(disk, 1_000_000);
        join(&mut g, ANN, "Ann", vantry());
        rich(&mut g, ANN);
        ask(&mut g, ANN, "stone", buy("lampstone", 5, false)).unwrap();
        g
    };
    let mut calm = ready(&MemoryStorage::new());
    story(&mut calm).unwrap();
    calm.set_now(1_010_000);
    pour(&mut calm).unwrap();
    let want = state(&mut calm);
    assert_eq!((&want.1, want.2, want.3), (&vec![("lampglass".to_owned(), 37)], 0, 0));
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for n in 0..3 {
            let disk = MemoryStorage::new();
            let mut g = ready(&disk);
            disk.fail_after(n, fault);
            let _ = story(&mut g);
            g.set_now(1_010_000);
            let _ = pour(&mut g);
            disk.restart();
            story(&mut g).unwrap();
            g.set_now(1_020_000);
            pour(&mut g).unwrap();
            assert_eq!(state(&mut g), want, "{fault:?} at {n}");
            drop(g);
            let mut g = open_at(&disk, 1_020_000);
            join(&mut g, ANN, "Ann", vantry());
            assert_eq!(state(&mut g), want, "{fault:?} at {n}, reopened");
            check(&mut g);
        }
    }
}

/// Cut out by hand, packed into crates that were not there before, loaded and handed over on the Ring.
#[test]
fn salvage_is_cut_out_and_shipped() {
    for (def, crates) in [("salvage_old_power_carts", 2), ("salvage_two_fuel_wagons", 4)] {
        let mut g = open_with(&MemoryStorage::new(), |c| c.jobs.get_mut(def).unwrap().after = None);
        join(&mut g, ANN, "Ann", hangar(1));
        set_down_at_vantry(&mut g, ANN);
        let job = g.jobs().offers(ANN).into_iter().find(|o| o.def == def).unwrap().id;
        g.request(ANN, tx("accept"), Action::AcceptJob { offer: job }).unwrap();
        let marks = g.jobs().content().marks[def].clone();
        for m in &marks {
            assert!(g.jobs().job(job).unwrap().crates.is_empty(), "nothing is packed yet");
            let tl_jobs::marks::By::Tool(head) = m.by else { unreachable!() };
            let at = m.aim();
            let before = (g.jobs().job(job).unwrap().stage, g.jobs().job(job).unwrap().count());
            let done = [DVec3::Z, DVec3::NEG_Z, DVec3::X, DVec3::NEG_X].into_iter().any(|side| {
                let feet = Pose { pos: (at.pos + side * 2.4).with_y(0.1), ..at };
                g.move_person(ANN, feet);
                let look = at.pos - (feet.pos + DVec3::Y * 1.5);
                let input = tl_foot::FootInput { tool: Some(head), trigger: true, yaw: (-look.x).atan2(-look.z), pitch: (look.y / look.length()).asin(), ..Default::default() };
                for _ in 0..(m.seconds * 30.0) as u32 + 15 {
                    g.step(|_, _| Control::Foot(input));
                }
                let j = g.jobs().job(job).unwrap();
                (j.stage, j.count()) != before
            });
            assert!(done, "{def}: nobody can reach {m:?}");
        }
        let packed = g.jobs().job(job).unwrap().crates.clone();
        assert_eq!(packed.len(), crates);
        assert!(packed.iter().all(|c| g.jobs().ledger().holder(*c).unwrap().place == Place::Site("vantry.pad".into())));
        g.move_person(ANN, vantry());
        let cargo: Vec<ItemId> = shop(&mut g, ANN).cargo.iter().map(|c| c.item).collect();
        if g.jobs().content().goods[&g.jobs().content().jobs[def].good].by_hand {
            assert!(cargo.is_empty(), "small enough to carry");
            continue;
        }
        ask(&mut g, ANN, "load", DealAsk::Shift { items: cargo.clone(), aboard: true }).unwrap();
        assert_eq!(g.jobs().job(job).unwrap().stage, 3, "{def}");
        check(&mut g);
    }
}

/// Up the canyon with crates aboard. Every climb into sight of the town costs once, and only between the
/// first gate and the last.
#[test]
fn smugglers_who_climb_are_seen() {
    let def = "smuggling_spirits_up_the_canyon";
    // By the tonne, so that the dock hands can load it.
    let mut g = open_with(&MemoryStorage::new(), |c| {
        let d = c.jobs.get_mut(def).unwrap();
        (d.after, d.good) = (None, "spirits_tonne".into());
    });
    join(&mut g, ANN, "Ann", hangar(1));
    let job = g.jobs().offers(ANN).into_iter().find(|o| o.def == def).unwrap().id;
    g.request(ANN, tx("accept"), Action::AcceptJob { offer: job }).unwrap();
    let cargo: Vec<ItemId> = shop(&mut g, ANN).cargo.iter().map(|c| c.item).collect();
    ask(&mut g, ANN, "load", DealAsk::Shift { items: cargo.clone(), aboard: true }).unwrap();
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let id = g.ship(ship).unwrap().0;
    let seat = tl_sim::cabin::cabin("tern").unwrap().seat("seat_pilot").unwrap().pos;
    g.move_person(ANN, Pose { frame: FrameId::Interior(id), pos: seat, rot: DQuat::IDENTITY });
    g.request(ANN, tx("sit"), Action::Interact { target: id, point: "seat_pilot".into() }).unwrap();
    for fact in [tl_jobs::Fact::Cleared { ship, station: "corrin" }, tl_jobs::Fact::Left { ship, station: "corrin" }, tl_jobs::Fact::Burning { ship }, tl_jobs::Fact::InAir { ship, body: "oru" }] {
        g.tell_jobs(fact);
    }
    assert_eq!(g.jobs().job(job).unwrap().stage, 5);
    let fly = |g: &mut G, at: Pose, up: f64| {
        let s = g.ship_mut(ship).unwrap();
        (s.pose, s.vel) = (Pose { pos: at.pos + DVec3::Y * up, ..at }, Default::default());
        g.step(|_, _| Control::None);
    };
    let gates = g.jobs().content().marks[def].clone();
    fly(&mut g, gates[0].pose(), 400.0);
    assert_eq!(g.jobs().job(job).unwrap().lost, 0, "nobody looks that far down the canyon");
    for m in &gates[..3] {
        fly(&mut g, m.pose(), 0.0);
    }
    for (i, lost) in [20, 40].into_iter().enumerate() {
        g.take_out();
        for _ in 0..5 {
            fly(&mut g, gates[3].pose(), 200.0);
        }
        assert_eq!(g.jobs().job(job).unwrap().lost, lost);
        let note = g.take_out().into_iter().find_map(|(_, m)| if let ToClient::Event(GameEvent::Jobs { active, .. }) = m { active[0].notes.first().cloned() } else { None });
        assert_eq!(note.unwrap(), format!("You have lost {lost} percent of the pay so far."));
        fly(&mut g, gates[2 + i].pose(), 0.0);
    }
    for m in &gates[3..] {
        fly(&mut g, m.pose(), 0.0);
    }
    fly(&mut g, gates[6].pose(), 400.0);
    let j = g.jobs().job(job).unwrap();
    assert_eq!((j.stage, j.lost), (6, 40), "past the last gate the town may look");
    let before = money(&g, ANN);
    set_down_at_vantry(&mut g, ANN);
    ask(&mut g, ANN, "unload", DealAsk::Shift { items: cargo, aboard: false }).unwrap();
    assert!(g.jobs().job(job).is_none());
    let full = g.jobs().content().jobs[def].pay;
    assert!((full * 5 / 10..=full * 6 / 10).contains(&(money(&g, ANN) - before)), "{}", money(&g, ANN) - before);
}

/// Ann wants an escort to Vantry.
fn want_escort(g: &mut G, n: &str) -> Result<u64, Refusal> {
    let nothing = String::new;
    let form = ContractForm { kind: "contract_escort".into(), about: nothing(), count: 1, from: nothing(), to: "vantry.pad".into(), crates: vec![], flat: 300, share_bp: 0, least_share: 0, costs: 0, bond: 0, hours: 1 };
    ask(g, ANN, &format!("post {n}"), DealAsk::Post(form))?;
    Ok(g.jobs().postings().next().unwrap().0)
}
/// Both in their own ships, which is how a trip starts.
fn both_aboard(g: &mut G) -> [ItemId; 2] {
    for who in [ANN, BOB] {
        join(g, who, "Someone", hangar(0));
    }
    let ships = [ANN, BOB].map(|w| g.jobs().player(w).unwrap().first_ship);
    for (who, item) in [ANN, BOB].into_iter().zip(ships) {
        let ship = g.ship(item).unwrap().0;
        g.move_person(who, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 0.3, 0.0), rot: DQuat::IDENTITY });
    }
    g.step(|_, _| Control::None);
    ships
}
/// Holds the two ships in the sky for a while: where along a line, and how fast.
fn hold(g: &mut G, ships: [ItemId; 2], at: [(f64, f64); 2], seconds: u32) {
    for _ in 0..seconds * 30 {
        for (item, (x, speed)) in ships.into_iter().zip(at) {
            let s = g.ship_mut(item).unwrap();
            s.pose = Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(x, 0.0, -5_000.0), ..s.pose };
            s.vel = tl_core::Velocity { linear: DVec3::X * speed, ..Default::default() };
        }
        g.step(|_, _| Control::None);
    }
}
fn lost(g: &G) -> Option<u8> {
    g.jobs().jobs_of(BOB).next().map(|j| j.lost)
}

#[test]
fn an_escort_is_paid_when_the_two_arrive_together() {
    let mut g = open(&MemoryStorage::new());
    let ships = both_aboard(&mut g);
    let (ann, bob) = (money(&g, ANN), money(&g, BOB));
    let id = want_escort(&mut g, "a trip").unwrap();
    assert_eq!(money(&g, ANN), ann - 300, "locked");
    ask(&mut g, BOB, "sign", DealAsk::Sign { id }).unwrap();
    wait(&mut g, 90);
    assert_eq!(lost(&g), Some(0), "nobody has left yet");
    hold(&mut g, ships, [(0.0, 0.0), (1_000.0, 0.0)], 70);
    assert_eq!(lost(&g), Some(0), "close by");
    // She lands first, and is there alone.
    g.move_person(ANN, vantry());
    hold(&mut g, ships, [(0.0, 0.0), (1_000.0, 0.0)], 70);
    assert_eq!((lost(&g), money(&g, BOB)), (Some(0), bob), "not until he is there too");
    g.move_person(BOB, vantry());
    wait(&mut g, 2);
    assert_eq!((lost(&g), money(&g, ANN), money(&g, BOB)), (None, ann - 300, bob + 300));
}

#[test]
fn an_escort_loses_pay_only_for_time_apart_that_is_their_own_doing() {
    let mut g = open(&MemoryStorage::new());
    let ships = both_aboard(&mut g);
    let (ann, bob) = (money(&g, ANN), money(&g, BOB));
    let id = want_escort(&mut g, "a trip").unwrap();
    ask(&mut g, BOB, "sign", DealAsk::Sign { id }).unwrap();
    hold(&mut g, ships, [(0.0, -300.0), (9_000.0, 100.0)], 65);
    assert_eq!(lost(&g), Some(0), "she flew away from him");
    hold(&mut g, ships, [(0.0, 0.0), (9_000.0, -300.0)], 65);
    assert_eq!(lost(&g), Some(0), "he is on his way back to her");
    hold(&mut g, ships, [(0.0, 0.0), (9_000.0, 300.0)], 125);
    assert_eq!(lost(&g), Some(20), "he went after someone else");
    for who in [ANN, BOB] {
        g.move_person(who, vantry());
    }
    wait(&mut g, 2);
    assert_eq!((money(&g, ANN), money(&g, BOB)), (ann - 240, bob + 240), "the rest goes back");
}

#[test]
fn an_escort_is_hired_before_the_trip_and_not_after() {
    let mut g = open(&MemoryStorage::new());
    for who in [ANN, BOB] {
        join(&mut g, who, "Someone", hangar(0));
    }
    let id = want_escort(&mut g, "a trip").unwrap();
    for who in [ANN, BOB] {
        g.move_person(who, vantry());
    }
    let bob = money(&g, BOB);
    assert_eq!(ask(&mut g, BOB, "late", DealAsk::Sign { id }), Err(Refusal::TooFar));
    assert_eq!(money(&g, BOB), bob);
    ask(&mut g, ANN, "never mind", DealAsk::Unpost { id }).unwrap();
    assert_eq!(want_escort(&mut g, "to where she is"), Err(Refusal::Invalid));
}

#[test]
fn a_gunner_is_paid_for_minutes_at_a_turret_in_flight() {
    let mut g = open(&MemoryStorage::new());
    let ships = both_aboard(&mut g);
    let nothing = String::new;
    let post = |g: &mut G, n: &str| {
        let form = ContractForm { kind: "contract_gunner".into(), about: nothing(), count: 3, from: nothing(), to: nothing(), crates: vec![], flat: 300, share_bp: 0, least_share: 0, costs: 0, bond: 0, hours: 1 };
        ask(g, ANN, n, DealAsk::Post(form))
    };
    let (ann, bob) = (money(&g, ANN), money(&g, BOB));
    post(&mut g, "guns").unwrap();
    let id = g.jobs().postings().next().unwrap().0;
    ask(&mut g, BOB, "sign", DealAsk::Sign { id }).unwrap();
    // In his own ship he is no gunner of hers.
    hold(&mut g, ships, [(0.0, 0.0), (500.0, 0.0)], 62);
    assert_eq!(served(&g), Some(0));
    let hers = g.ship(ships[0]).unwrap().0;
    g.move_person(BOB, Pose { frame: FrameId::Interior(hers), pos: DVec3::new(0.0, 1.15, -16.5), rot: DQuat::IDENTITY });
    hold(&mut g, ships, [(0.0, 0.0), (500.0, 0.0)], 62);
    assert_eq!(served(&g), Some(0), "only a passenger");
    // The seat beside hers works the turret.
    g.request(BOB, tx("sit"), Action::Interact { target: hers, point: "seat_copilot".into() }).unwrap();
    hold(&mut g, ships, [(0.0, 0.0), (500.0, 0.0)], 62);
    assert_eq!(served(&g), Some(1));
    // He gives up early: one minute of three is paid.
    g.request(BOB, tx("quit"), Action::AbandonJob { job: id }).unwrap();
    assert_eq!((money(&g, ANN), money(&g, BOB)), (ann - 100, bob + 100));
}

/// A new name a minute would otherwise bring somebody the credits everyone starts with.
#[test]
fn a_throwaway_account_cannot_send_its_first_credits_to_a_friend() {
    let mut g = open(&MemoryStorage::new());
    let ann = join(&mut g, ANN, "Ann", hangar(0));
    g.join(BOB, "Bob").unwrap();
    g.move_person(BOB, hangar(0));
    g.step(|_, _| Control::None);
    let start = money(&g, ANN);
    assert_eq!(ask(&mut g, BOB, "pay", DealAsk::Pay { to: ann, amount: 1_000 }), Err(Refusal::NotAllowed));
    assert_eq!(money(&g, ANN), start);
    g.vouch(BOB);
    ask(&mut g, BOB, "pay later", DealAsk::Pay { to: ann, amount: 1_000 }).unwrap();
}

/// New accounts are held to what goods are usually worth, and so are bonds. A crate that shops sell for
/// far less than that would be a way round it.
#[test]
fn a_crate_is_worth_about_what_shops_ask_for_it() {
    let g = open(&MemoryStorage::new());
    let goods = &g.jobs().content().goods;
    let places = MarketSpec::standard().places;
    let mut seen = 0;
    for (key, good) in goods {
        let name = good.of.as_deref().unwrap_or(key);
        let asks: Vec<f64> = places.iter().flat_map(|p| &p.shelves).filter(|s| s.good == name).map(|s| s.price as f64 * good.crate_mass_kg / 1_000.0).collect();
        if asks.is_empty() {
            continue;
        }
        let (least, most) = asks.iter().fold((f64::MAX, 0.0f64), |(a, b), x| (a.min(*x), b.max(*x)));
        let value = good.value as f64;
        assert!(value <= 2.0 * most.max(1.0) && value >= least / 2.0, "{key} is worth {value}, and shops ask {least} to {most}");
        seen += 1;
    }
    assert!(seen > 20, "{seen}");
}

/// What the trade screen compares: the price here, and those seen elsewhere with their age. Four places need
/// four ports with a shop, and there are two so far, so nobody can have seen more prices than that.
#[test]
fn a_shop_tells_what_was_seen_elsewhere_how_old_it_is_and_where_else_there_are_shops() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, "Ann", hangar(0));
    let here = shop(&mut g, ANN);
    assert!(here.seen.is_empty(), "nothing of a place nobody has been to");
    assert_eq!(here.ports, ["corrin_ring", "vantry"]);
    g.move_person(ANN, vantry());
    wait(&mut g, 1);
    let there = shop(&mut g, ANN);
    let price = |s: &Shop, good: &str| s.shelves.iter().find(|r| r.good == good).unwrap().price;
    let seen = |s: &Shop, good: &str| s.seen.iter().find(|p| p.good == good).map(|p| (p.place.clone(), p.price, p.age));
    assert_eq!(seen(&there, "hull_plate"), Some(("corrin_ring".into(), price(&here, "hull_plate"), 0)));

    // Later the price is still the one that was seen, and its age is told.
    wait(&mut g, 1_200);
    g.move_person(ANN, hangar(0));
    wait(&mut g, 1);
    let back = shop(&mut g, ANN);
    let (place, old, age) = seen(&back, "hull_plate").unwrap();
    assert_eq!((place.as_str(), old), ("vantry", price(&there, "hull_plate")));
    assert!((15..=25).contains(&age), "{age} minutes");
    let places: std::collections::BTreeSet<_> = back.seen.iter().map(|p| p.place.as_str()).collect();
    assert!(places.iter().all(|p| back.ports.iter().any(|x| x == p)), "a price from a place without a shop: {places:?}");
}
