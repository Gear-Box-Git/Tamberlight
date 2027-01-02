//! Events that grow from the state of the world, without a network. Nothing here puts an event or a job in by
//! hand unless its name says `test world`: the shops run short and the rest follows.

use std::{collections::HashMap, path::{Path, PathBuf}, sync::LazyLock};
use tl_core::{deal::DealAsk, event::{Counts, EventCard, EventNews}, msg::*, test::TestAsk, AccountId, ItemId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{rush, Content};
use tl_ledger::{derive_id, Asset, Fault, Ledger, MemoryStorage};
use tl_market::{till, warehouse, MarketSpec};
use tl_server::{events::EVERY, game::{Game, Start}, preview::Preview};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const START: u64 = 1_800_000_000;
const MEDICINE: &str = "cold_medicine";
type G = Game<MemoryStorage>;

fn data() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}
static CONTENT: LazyLock<Content> = LazyLock::new(|| Content::load(&data()).unwrap());

/// The market as it is, or with Vantry used to having so much more of something that it is now short of it.
fn spec(short: Option<&str>) -> MarketSpec {
    let mut m = MarketSpec::standard();
    for s in m.places.iter_mut().filter(|p| p.key == "vantry").flat_map(|p| &mut p.shelves).filter(|s| Some(s.good.as_str()) == short) {
        (s.stock, s.room) = (s.stock * 5 / 2, s.room * 5 / 2);
    }
    m
}
fn open(disk: &MemoryStorage, short: Option<&str>, life: bool) -> G {
    open_with(disk, spec(short), life)
}
fn open_with(disk: &MemoryStorage, market: MarketSpec, life: bool) -> G {
    let mut g = Game::open(disk.clone(), CONTENT.clone(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), START).unwrap();
    g.start = Start::Seat;
    g.data = Some(data());
    g.market = Some(market);
    // Only for getting about and for goods to sell.
    g.allow_tests();
    if life {
        g.turn_on(Preview::Life).unwrap();
    }
    g.turn_on(Preview::Trade).unwrap();
    // As in every world online: whoever takes a job may have a party to share its pay with.
    g.social = Some(tl_social::Rules::load(&data()).unwrap());
    g.turn_on(Preview::Social).unwrap();
    g
}
/// A world that was well off until now.
fn short_of(good: &str) -> (MemoryStorage, G) {
    let disk = MemoryStorage::new();
    drop(open(&disk, None, true));
    let g = open(&disk, Some(good), true);
    (disk, g)
}
fn test(g: &mut G, who: AccountId, a: TestAsk) {
    g.request(who, TxId(rand::random()), Action::Test(a.clone())).unwrap_or_else(|e| panic!("{a:?}: {e:?}"));
}
/// Joins, and stands on a pad at Vantry with so many tonnes of this aboard.
fn arrive(g: &mut G, who: AccountId, good: &str, tonnes: u8) {
    g.join(who, if who == ANN { "Ann" } else { "Bob" }).unwrap();
    test(g, who, TestAsk::Go { to: "pad/7/0".into(), ship: true });
    if tonnes > 0 {
        test(g, who, TestAsk::Crates { good: CONTENT.freight(good).into(), count: tonnes });
    }
    wait(g, 1);
}
fn wait(g: &mut G, seconds: u64) {
    (0..seconds * 30).for_each(|_| g.step(|_, _| Control::None));
}
/// Long enough for one look at the world.
fn look(g: &mut G) {
    wait(g, EVERY);
}
fn news(g: &mut G, who: AccountId) -> Vec<EventNews> {
    g.take_out().into_iter().filter(|(a, _)| *a == who).filter_map(|(_, m)| if let ToClient::Event(GameEvent::World(n)) = m { Some(n) } else { None }).collect()
}
fn says(n: &[EventNews]) -> Vec<&str> {
    n.iter().filter_map(|n| if let EventNews::Says { text, .. } = n { Some(text.as_str()) } else { None }).collect()
}
fn cards(n: &[EventNews]) -> Vec<EventCard> {
    n.iter().rev().find_map(|n| if let EventNews::All { events } = n { Some(events.clone()) } else { None }).unwrap_or_default()
}
fn crates(g: &G, who: AccountId, good: &str) -> Vec<ItemId> {
    let of = |i: &ItemId| g.jobs().item(*i).is_some_and(|i| matches!(&i.kind, tl_jobs::ItemKind::Crate { good: x, .. } if CONTENT.traded(x) == good));
    let mut all: Vec<_> = g.jobs().ledger().items().filter(|(_, h)| h.owner == who).map(|(i, _)| i).filter(of).collect();
    all.sort_unstable();
    all
}
fn sell(g: &mut G, who: AccountId, tx: &str, items: Vec<ItemId>) -> Result<(), Refusal> {
    g.request(who, TxId(derive_id(tx, &[who.0])), Action::Deal(DealAsk::Sell { items, at_least: 0 }))
}
fn buy(g: &mut G, who: AccountId, good: &str, crates: u32) {
    g.request(who, TxId(rand::random()), Action::Deal(DealAsk::Buy { good: good.into(), crates, at_most: 1_000_000, aboard: true })).unwrap();
}
fn done(g: &G) -> i64 {
    g.deals().unwrap().events().unwrap().live()[0].done()
}
fn stock(g: &G, good: &str) -> i64 {
    g.deals().unwrap().market().stock("vantry", good).unwrap()
}
fn mood(g: &G) -> f64 {
    let r = g.residents().unwrap();
    r.people().mood(r.setting(), "vantry").unwrap()
}
fn points(g: &G, who: AccountId) -> i32 {
    g.jobs().player(who).unwrap().trust.get("vantry.council").map_or(0, |t| t.points)
}
/// Nothing came from nowhere: every credit, kilogram and thing adds up to zero with the mint, and the shops' own
/// numbers are the ledger's.
fn adds_up(disk: &MemoryStorage, g: &G) {
    Ledger::open(disk.clone()).unwrap().audit().unwrap();
    let (m, l) = (g.deals().unwrap().market(), g.jobs().ledger());
    for p in &m.spec().places {
        assert_eq!(l.credits(till(&p.key).owner), m.till(&p.key).unwrap(), "{}", p.key);
        for s in &p.shelves {
            assert_eq!(l.balance(&warehouse(&p.key), &Asset::Bulk(s.good.clone())), m.stock(&p.key, &s.good).unwrap(), "{} at {}", s.good, p.key);
        }
    }
}

#[test]
fn a_shortage_brings_an_event_and_a_job_that_nobody_put_there() {
    let (disk, mut g) = short_of(MEDICINE);
    arrive(&mut g, ANN, MEDICINE, 0);
    g.take_out();
    look(&mut g);
    let events = g.deals().unwrap().events().unwrap();
    let [e] = events.live() else { panic!("{:?}", events.live()) };
    assert_eq!((e.kind.as_str(), e.place.as_str(), e.good.as_str(), e.goal), ("relief", "vantry", MEDICINE, 4_000));
    assert_eq!(events.talk(), [("vantry".to_string(), "relief".to_string())]);
    let key = rush::key("relief", "vantry", MEDICINE);
    let out = g.take_out();
    // On her board without her asking, and she hears of it where she stands.
    let boards = out.iter().filter_map(|(_, m)| if let ToClient::Event(GameEvent::Jobs { offers, .. }) = m { Some(offers) } else { None });
    let offer = boards.flatten().find(|o| o.key == key).expect("on the board").clone();
    let heard: Vec<_> = out.into_iter().filter_map(|(_, m)| if let ToClient::Event(GameEvent::World(n)) = m { Some(n) } else { None }).collect();
    assert!(says(&heard)[0].contains("cold medicine") && says(&heard)[0].contains("4 tonnes"), "{heard:?}");
    let card = &cards(&heard)[0];
    assert_eq!((card.place.as_str(), card.title.as_str(), card.counts, card.done, card.goal, card.ended), ("Vantry", "Cold medicine for Vantry", Counts::Kilograms, 0, 4_000, None));

    // Once for each event, whether it is finished or given up.
    g.request(ANN, TxId(1), Action::AcceptJob { offer: offer.id }).unwrap();
    let job = g.jobs().jobs_of(ANN).next().unwrap().id;
    assert_eq!(g.jobs().job(job).unwrap().def, key);
    g.request(ANN, TxId(2), Action::AbandonJob { job }).unwrap();
    assert!(g.jobs().offers(ANN).iter().all(|o| o.def != key));
    // Somebody who comes later hears of it too, and has it on the board.
    arrive(&mut g, BOB, MEDICINE, 0);
    look(&mut g);
    let late = news(&mut g, BOB);
    assert_eq!((says(&late).len(), cards(&late).len()), (1, 1), "{late:?}");
    assert!(g.jobs().offers(BOB).iter().any(|o| o.def == key));
    look(&mut g);
    assert!(news(&mut g, BOB).is_empty(), "once is enough");
    adds_up(&disk, &g);
}

#[test]
fn what_two_players_bring_adds_up_ends_it_well_and_lasts() {
    let (disk, mut g) = short_of(MEDICINE);
    arrive(&mut g, ANN, MEDICINE, 2);
    arrive(&mut g, BOB, MEDICINE, 2);
    look(&mut g);
    let (glad, trust) = (mood(&g), (points(&g, ANN), points(&g, BOB)));
    g.take_out();
    let hers = crates(&g, ANN, MEDICINE);
    for _ in 0..2 {
        // The reply was lost, so the client asks again.
        sell(&mut g, ANN, "sale", hers.clone()).unwrap();
        assert_eq!(done(&g), 2_000);
    }
    assert!(matches!(news(&mut g, ANN).as_slice(), [EventNews::Counted { done: 2_000, goal: 4_000, .. }]));

    // The server is killed between the two, before it saves anything else.
    drop(g);
    let mut g = open(&disk, Some(MEDICINE), true);
    assert_eq!(done(&g), 2_000);
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    wait(&mut g, 1);
    sell(&mut g, ANN, "sale", hers).unwrap();
    assert_eq!(done(&g), 2_000, "asked once more after the restart");
    let his = crates(&g, BOB, MEDICINE);
    sell(&mut g, BOB, "sale", his).unwrap();
    assert_eq!(done(&g), 4_000);
    let coming = |g: &G| g.deals().unwrap().market().shipments().iter().filter(|s| s.to == "vantry" && s.good == MEDICINE).map(|s| s.kg).sum::<i64>();
    let before = coming(&g);
    g.take_out();
    look(&mut g);
    let heard = news(&mut g, ANN);
    assert!(says(&heard)[0].contains("thanks you"), "{heard:?}");
    assert_eq!(cards(&heard)[0].ended, Some(true));
    let check = |g: &G| {
        let e = g.deals().unwrap().events().unwrap();
        assert!(e.live().is_empty() && e.over().len() == 1 && e.over()[0].met);
        assert_eq!(e.talk(), [("vantry".to_string(), "relief_met".to_string())]);
        assert!((mood(g) - glad - 8.0).abs() < 0.01, "{} from {glad}", mood(g));
        assert_eq!((points(g, ANN), points(g, BOB)), (trust.0 + 10, trust.1 + 10));
        assert!(g.jobs().offers(ANN).iter().all(|o| !o.def.starts_with("relief")), "the job goes with it");
        adds_up(&disk, g);
    };
    check(&g);
    let after = coming(&g);
    assert!(after > before, "a freighter has set off");
    drop(g);
    let mut g = open(&disk, Some(MEDICINE), true);
    check(&g);
    assert_eq!(coming(&g), after);
    // Nothing more at Vantry for now, and the same ending does not come twice.
    g.join(ANN, "Ann").unwrap();
    look(&mut g);
    look(&mut g);
    check(&g);
}

#[test]
fn neglect_ends_it_badly_and_that_lasts_too() {
    let (disk, mut g) = short_of(MEDICINE);
    arrive(&mut g, ANN, MEDICINE, 1);
    look(&mut g);
    let (glad, trust, had) = (mood(&g), points(&g, ANN), stock(&g, MEDICINE));
    // One tonne is not enough.
    let hers = crates(&g, ANN, MEDICINE);
    sell(&mut g, ANN, "sale", hers).unwrap();
    test(&mut g, ANN, TestAsk::Event { kind: "relief".into() });
    g.take_out();
    look(&mut g);
    assert!(says(&news(&mut g, ANN))[0].contains("still need 3 tonnes"), "the half-way line");
    wait(&mut g, 30);
    assert!(says(&news(&mut g, ANN))[0].contains("no more cold medicine"));
    let left = stock(&g, MEDICINE);
    assert!(left <= (had + 1_000) / 2 + 1, "people bought up half of what there was: {left} of {had}");
    let check = |g: &G| {
        let e = g.deals().unwrap().events().unwrap();
        assert!(e.live().is_empty() && !e.over()[0].met && e.over()[0].done == 1_000);
        assert_eq!(e.talk(), [("vantry".to_string(), "relief_missed".to_string())]);
        assert!((mood(g) - glad + 10.0).abs() < 0.01);
        assert_eq!(points(g, ANN), trust);
        assert_eq!(stock(g, MEDICINE), left);
        adds_up(&disk, g);
    };
    check(&g);
    drop(g);
    check(&open(&disk, Some(MEDICINE), true));
}

/// Storage that fails as the event ends, whether or not it was saved, ends it once all the same.
#[test]
fn a_failing_disk_ends_it_once() {
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        let (disk, mut g) = short_of(MEDICINE);
        arrive(&mut g, ANN, MEDICINE, 4);
        look(&mut g);
        let (glad, trust) = (mood(&g), points(&g, ANN));
        let hers = crates(&g, ANN, MEDICINE);
        sell(&mut g, ANN, "sale", hers).unwrap();
        wait(&mut g, EVERY - 2);
        while g.deals().unwrap().events().unwrap().over().is_empty() && !g.jobs().ledger().needs_reload() {
            disk.fail_after(0, fault);
            g.step(|_, _| Control::None);
        }
        disk.restart();
        (0..3).for_each(|_| look(&mut g));
        let e = g.deals().unwrap().events().unwrap();
        assert_eq!((e.live().len(), e.over().len(), e.over()[0].met), (0, 1, true), "{fault:?}");
        assert_eq!(points(&g, ANN), trust + 10, "{fault:?}");
        adds_up(&disk, &g);
        assert!((mood(&g) - glad - 8.0).abs() < 0.01, "{fault:?}: {} from {glad}", mood(&g));
        g.save();
        drop(g);
        let g = open(&disk, Some(MEDICINE), true);
        assert!((mood(&g) - glad - 8.0).abs() < 0.01, "{fault:?}: {} from {glad}", mood(&g));
    }
}

#[test]
fn the_same_crates_round_and_round_count_once() {
    let (disk, mut g) = short_of(MEDICINE);
    arrive(&mut g, ANN, MEDICINE, 2);
    arrive(&mut g, BOB, MEDICINE, 0);
    test(&mut g, ANN, TestAsk::Money { amount: 100_000 });
    test(&mut g, BOB, TestAsk::Money { amount: 100_000 });
    look(&mut g);
    for n in 0..3 {
        let hers = crates(&g, ANN, MEDICINE);
        sell(&mut g, ANN, &format!("sale {n}"), hers).unwrap();
        assert_eq!(done(&g), 2_000);
        buy(&mut g, ANN, MEDICINE, 2);
        assert_eq!(done(&g), 0);
    }
    // Nor does it help if one buys them and the other sells.
    let hers = crates(&g, ANN, MEDICINE);
    sell(&mut g, ANN, "last", hers).unwrap();
    buy(&mut g, BOB, MEDICINE, 2);
    let his = crates(&g, BOB, MEDICINE);
    sell(&mut g, BOB, "his", his).unwrap();
    assert_eq!(done(&g), 2_000);
    adds_up(&disk, &g);
}

#[test]
fn what_players_carried_off_first_is_asked_for_again() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, None, true);
    arrive(&mut g, ANN, MEDICINE, 0);
    test(&mut g, ANN, TestAsk::Money { amount: 100_000 });
    buy(&mut g, ANN, MEDICINE, 3);
    look(&mut g);
    assert!(g.deals().unwrap().events().unwrap().live().is_empty(), "nothing is short yet");
    g.save();
    drop(g);
    let mut g = open(&disk, Some(MEDICINE), true);
    g.join(ANN, "Ann").unwrap();
    look(&mut g);
    let e = &g.deals().unwrap().events().unwrap().live()[0];
    assert_eq!((e.good.as_str(), e.goal), (MEDICINE, 7_000), "four, and the three she took");
}

#[test]
fn a_full_warehouse_wants_things_carried_off() {
    let disk = MemoryStorage::new();
    drop(open(&disk, None, true));
    // Vantry is used to less tea than it has.
    let mut m = spec(None);
    let tea = m.places[0].shelves.iter_mut().find(|s| s.good == "tea_and_coffee").unwrap();
    (tea.stock, tea.price, tea.empty_price) = (tea.stock / 2, 140, 180);
    let mut g = open_with(&disk, m, true);
    arrive(&mut g, ANN, "tea_and_coffee", 0);
    test(&mut g, ANN, TestAsk::Money { amount: 100_000 });
    look(&mut g);
    let e = g.deals().unwrap().events().unwrap().live()[0].clone();
    assert_eq!((e.kind.as_str(), e.good.as_str(), e.goal), ("market_evening", "tea_and_coffee", 4_000));
    buy(&mut g, ANN, "tea_and_coffee", 4);
    assert_eq!(done(&g), 4_000);
    let back = crates(&g, ANN, "tea_and_coffee");
    sell(&mut g, ANN, "back", back).unwrap();
    assert_eq!(done(&g), 0);
    buy(&mut g, ANN, "tea_and_coffee", 4);
    let trust = points(&g, ANN);
    look(&mut g);
    assert!(g.deals().unwrap().events().unwrap().over()[0].met);
    assert_eq!(points(&g, ANN), trust + 10);
    adds_up(&disk, &g);
}

#[test]
fn ships_lost_on_the_way_bring_a_scare_and_beaten_raiders_end_it() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, None, true);
    g.turn_on(Preview::Combat).unwrap();
    arrive(&mut g, ANN, MEDICINE, 0);
    look(&mut g);
    assert!(g.deals().unwrap().events().unwrap().live().is_empty());
    let bound = |g: &G| g.deals().unwrap().market().shipments().iter().filter(|s| s.to == "vantry").count();
    // The shops' own freighters set off when the market first moves.
    wait(&mut g, 600);
    let was = bound(&g);
    assert!(was >= 2, "{was}");
    g.lose_a_ship("vantry");
    g.lose_a_ship("vantry");
    assert_eq!(bound(&g), was - 2, "what they carried never comes");
    look(&mut g);
    let scare = g.deals().unwrap().events().unwrap().live()[0].clone();
    assert_eq!((scare.kind.as_str(), scare.place.as_str(), scare.goal), ("pirate_scare", "vantry", 3));
    for n in 1..=3 {
        g.beat_a_raider(&[ANN]);
        assert_eq!(done(&g), n);
    }
    drop(g);
    let mut g = open(&disk, None, true);
    assert_eq!(done(&g), 3, "saved as they were beaten");
    g.join(ANN, "Ann").unwrap();
    look(&mut g);
    assert!(g.deals().unwrap().events().unwrap().over()[0].met);
    adds_up(&disk, &g);
}

/// Both ports were promised that it counts wherever they are found.
#[test]
fn one_raider_beaten_counts_for_both_ports_that_fear_them() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, None, true);
    arrive(&mut g, ANN, MEDICINE, 0);
    for port in ["vantry", "corrin_ring"] {
        g.lose_a_ship(port);
        g.lose_a_ship(port);
    }
    look(&mut g);
    g.beat_a_raider(&[ANN]);
    let all: Vec<_> = g.deals().unwrap().events().unwrap().live().iter().map(|l| (l.kind.as_str(), l.place.as_str(), l.done())).collect();
    assert_eq!(all, [("pirate_scare", "vantry", 1), ("pirate_scare", "corrin_ring", 1)]);
}

#[test]
fn every_kind_can_be_begun_in_a_test_world_and_ends_both_ways() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, None, true);
    arrive(&mut g, ANN, MEDICINE, 0);
    assert_eq!(g.request(ANN, TxId(5), Action::Test(TestAsk::Event { kind: "picnic".into() })), Err(Refusal::Invalid));
    for kind in ["strike", "pirate_scare", "relief", "standstill", "market_evening"] {
        test(&mut g, ANN, TestAsk::Event { kind: kind.into() });
        let events = g.deals().unwrap().events().unwrap();
        assert_eq!((events.live().len(), events.live()[0].kind.as_str()), (1, kind));
        test(&mut g, ANN, TestAsk::Event { kind: kind.into() });
        g.take_out();
        wait(&mut g, 40);
        let heard = news(&mut g, ANN);
        assert!(says(&heard).iter().all(|t| !t.contains('{') && t.chars().count() <= 230), "{heard:?}");
        let last = g.deals().unwrap().events().unwrap().over().last().unwrap().clone();
        assert_eq!((last.kind.as_str(), last.met), (kind, false));
        adds_up(&disk, &g);
    }
    // Each of them, by now, has had its say, and every line fits in a subtitle with the longest names.
    assert_eq!(g.deals().unwrap().events().unwrap().talk().len(), 5);
}

#[test]
fn unhappy_people_strike() {
    let disk = MemoryStorage::new();
    drop(open(&disk, None, true));
    let mut g = open(&disk, None, true);
    arrive(&mut g, ANN, MEDICINE, 0);
    look(&mut g);
    assert!(g.deals().unwrap().events().unwrap().live().is_empty());
    g.upset("vantry", -35);
    assert!(mood(&g) < 40.0);
    look(&mut g);
    assert_eq!(g.deals().unwrap().events().unwrap().live()[0].kind, "strike");
}

#[test]
fn switched_off_nothing_happens() {
    let disk = MemoryStorage::new();
    drop(open(&disk, None, false));
    let mut g = open(&disk, Some(MEDICINE), false);
    arrive(&mut g, ANN, MEDICINE, 1);
    let hers = crates(&g, ANN, MEDICINE);
    sell(&mut g, ANN, "sale", hers).unwrap();
    look(&mut g);
    look(&mut g);
    assert!(g.deals().unwrap().events().is_none());
    assert!(news(&mut g, ANN).is_empty());
    assert!(g.jobs().offers(ANN).iter().all(|o| !CONTENT.rush.contains_key(&o.def)));
    assert_eq!(g.request(ANN, TxId(9), Action::Test(TestAsk::Event { kind: "relief".into() })), Err(Refusal::Invalid));
    g.save();
    drop(g);
    let mut l = tl_ledger::Ledger::open(disk).unwrap();
    assert!(l.records(tl_server::events::KIND_EVENTS).unwrap().is_empty());
}

#[test]
fn nobody_playing_means_no_time_passes() {
    let (_disk, mut g) = short_of(MEDICINE);
    wait(&mut g, 30);
    assert!(g.deals().unwrap().events().unwrap().live().is_empty());
    arrive(&mut g, ANN, MEDICINE, 0);
    look(&mut g);
    let left = g.deals().unwrap().events().unwrap().live()[0].left_s;
    g.leave(ANN);
    wait(&mut g, 60);
    assert_eq!(g.deals().unwrap().events().unwrap().live()[0].left_s, left);
}
