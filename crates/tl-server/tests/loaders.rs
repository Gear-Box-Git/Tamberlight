//! The dock crews, who carry a player's crates wherever there is a shop (`loaders.rs`), without a network.

use glam::{DQuat, DVec3};
use std::{collections::{HashMap, HashSet}, path::Path};
use tl_core::{deal::*, msg::*, event::EventNews, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Ctx, Jobs};
use tl_ledger::{Asset, Entry, Holder, Ledger, MemoryStorage, Place, MINT};
use tl_market::MarketSpec;
use tl_server::{game::Game, preview::Preview};
use tl_world::body;

const ANN: AccountId = AccountId(1000);
type G = Game<MemoryStorage>;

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
/// By the freight lift of one of Corrin's hangars.
fn hangar(n: usize) -> Pose {
    let b = &tl_sim::scene()[n];
    b.out(DVec3::new(18.0, 0.0, 3.0), DQuat::IDENTITY)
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

/// How it is flown is tested with the first delivery. This sets the ship down at Vantry, with its owner in it.
fn set_down_at_vantry(g: &mut G, who: AccountId) {
    let ship = g.jobs().player(who).unwrap().first_ship;
    let above = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::Y * (ShipSpec::tern().standing_height() + 0.1), rot: DQuat::IDENTITY };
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


fn seconds(g: &mut G, n: usize) {
    (0..n * 30).for_each(|_| g.step(|_, _| Control::None));
}
/// What the crew has said to Ann since last time.
fn said(g: &mut G) -> Vec<String> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == ANN);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::World(EventNews::Says { text, .. })) = m { Some(text) } else { None }).collect()
}
fn first_ship(g: &G) -> ItemId {
    g.jobs().player(ANN).unwrap().first_ship
}
fn place(g: &G, item: ItemId) -> Place {
    g.jobs().ledger().holder(item).unwrap().place.clone()
}
/// Waits until the crew has nothing to do, and says how many seconds that took.
fn finish(g: &mut G) -> usize {
    for n in 0..300 {
        seconds(g, 1);
        if g.loaders().waiting() == 0 && g.loaders().people() == 0 {
            return n;
        }
    }
    panic!("the crew is still at work after five minutes: {} crates wait", g.loaders().waiting());
}
fn take(g: &mut G, def: &str) -> ItemId {
    let offer = g.jobs().offers(ANN).into_iter().find(|o| o.def == def).unwrap().id;
    g.request(ANN, TxId(rand::random()), Action::AcceptJob { offer }).unwrap();
    g.jobs().jobs_of(ANN).next().unwrap().waiting().next().unwrap()
}
fn shift(items: &[ItemId], aboard: bool) -> DealAsk {
    DealAsk::Shift { items: items.to_vec(), aboard }
}
/// Ann in her hangar with this many crates of her own by the lift, each light enough to carry.
fn with_tea(disk: &MemoryStorage, n: u32) -> (G, Vec<ItemId>) {
    let mut g = open(disk);
    join(&mut g, ANN, "Ann", hangar(0));
    let (ctx, here) = (|k: u32| Ctx::new(TxId(7_000 + u128::from(k)), 1_000), Holder::new(ANN, Place::Site("corrin.hangar".into())));
    let content = g.jobs().content().clone();
    drop(g);
    let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), content).unwrap();
    for k in 0..n {
        let kg = j.crate_kg("tea_and_coffee").unwrap();
        j.ledger_mut().apply(TxId(8_000 + u128::from(k)), &Entry::transfer(Holder::wallet(MINT), here.clone(), Asset::Bulk("tea_and_coffee".into()), kg)).unwrap();
        j.fill_crate(ctx(k), ANN, "tea_and_coffee", here.clone(), here.place.clone()).unwrap();
    }
    drop(j);
    let mut g = open(disk);
    join(&mut g, ANN, "Ann", hangar(0));
    (g, (0..n).map(|k| tl_jobs::crate_id(ctx(k).tx)).collect())
}

/// Stephen's own words: nobody should have to carry crates in a town. Ann never touches one.
#[test]
fn the_first_delivery_is_carried_by_the_crew_at_both_ends() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, "Ann", hangar(0));
    let item = take(&mut g, "first_delivery");
    let took = finish(&mut g);
    println!("loaded in {took} s: {:?}", said(&mut g));
    assert_eq!(place(&g, item), Place::Ship(first_ship(&g)));
    let (_, c) = g.crates().crates().find(|(_, c)| c.item == item).unwrap();
    assert!(c.strapped && matches!(c.pose.frame, FrameId::Interior(_)), "{c:?}");
    assert!(took < 90, "{took} s");
    let before = g.jobs().ledger().credits(ANN);
    set_down_at_vantry(&mut g, ANN);
    let took = finish(&mut g);
    println!("delivered in {took} s: {:?}", said(&mut g));
    assert_eq!(g.jobs().jobs_of(ANN).count(), 0, "handed over at the clinic");
    assert!(g.jobs().ledger().credits(ANN) > before);
}

/// Looked at all the way: they walk, they don't jump, and the crate goes with them.
#[test]
fn the_crew_is_seen_to_walk_with_the_crate() {
    let (mut g, items) = with_tea(&MemoryStorage::new(), 3);
    ask(&mut g, ANN, "in", shift(&items, true)).unwrap();
    let (mut last, mut carried, mut people): (HashMap<EntityId, DVec3>, usize, HashSet<EntityId>) = Default::default();
    let her = g.ship(first_ship(&g)).unwrap().0;
    for _ in 0..120 * 30 {
        g.step(|_, _| Control::None);
        let ship = g.ship(first_ship(&g)).unwrap().1.pose;
        let Some((snap, _)) = g.snapshot(ANN) else { continue };
        for e in &snap.entities {
            let Some(p) = e.person.as_ref().filter(|_| g.loaders().is_one(e.id)) else { continue };
            let out = if e.pose.frame == FrameId::Interior(her) { e.pose.out_of(&ship) } else { e.pose };
            people.insert(e.id);
            if let Some(before) = last.insert(e.id, out.pos) {
                assert!(out.pos.distance(before) < 0.6, "jumped {} m", out.pos.distance(before));
            }
            if let Some(id) = p.carrying {
                carried += 1;
                let c = g.crates().crates().find(|(i, _)| *i == id).unwrap().1;
                assert_eq!(c.pose.frame, e.pose.frame);
                assert!(c.pose.pos.distance(e.pose.pos) < 2.0);
            }
        }
        if g.loaders().waiting() == 0 && g.loaders().people() == 0 {
            break;
        }
    }
    assert!(people.len() >= 2 && carried > 100, "{} people, {carried} ticks with a crate", people.len());
    assert!(items.iter().all(|i| place(&g, *i) == Place::Ship(first_ship(&g))));
}

#[test]
fn own_goods_go_in_and_come_out_again() {
    let (mut g, items) = with_tea(&MemoryStorage::new(), 2);
    seconds(&mut g, 10);
    assert!(items.iter().all(|i| matches!(place(&g, *i), Place::Site(_))), "nobody asked");
    for aboard in [true, false] {
        for _ in 0..2 {
            // The reply was lost, so it is asked again.
            ask(&mut g, ANN, if aboard { "in" } else { "out" }, shift(&items, aboard)).unwrap();
        }
        assert_eq!(g.loaders().waiting(), 2);
        finish(&mut g);
        assert!(items.iter().all(|i| matches!(place(&g, *i), Place::Ship(_)) == aboard));
    }
}

/// Takes the crew away in the middle of it, at every stage of the work.
#[test]
fn nothing_is_lost_when_she_leaves_or_the_server_restarts() {
    for stop in [1, 4, 8, 12, 16, 20, 26] {
        let disk = MemoryStorage::new();
        let (mut g, items) = with_tea(&disk, 3);
        ask(&mut g, ANN, "in", shift(&items, true)).unwrap();
        seconds(&mut g, stop);
        drop(g);
        let mut g = open(&disk);
        g.join(ANN, "Ann").unwrap();
        finish(&mut g);
        assert_eq!(g.crates().crates().count(), 3);
        assert!(items.iter().all(|i| place(&g, *i) == Place::Ship(first_ship(&g))), "they went on after a restart at {stop} s");

        let (mut g, items) = with_tea(&MemoryStorage::new(), 3);
        ask(&mut g, ANN, "in", shift(&items, true)).unwrap();
        seconds(&mut g, stop);
        let ship = first_ship(&g);
        g.ship_mut(ship).unwrap().pose.pos += DVec3::Y * 2.0;
        seconds(&mut g, 2);
        let waits = items.iter().filter(|i| matches!(place(&g, **i), Place::Site(_))).count();
        assert_eq!((g.loaders().waiting(), g.loaders().people(), g.crates().crates().count()), (0, 0, 3), "after {stop} s");
        assert!(g.crates().crates().all(|(_, c)| c.crew.is_none() && matches!(c.pose.frame, FrameId::Interior(_)) == matches!(place(&g, c.item), Place::Ship(_))));
        assert!(waits == 0 || said(&mut g).iter().any(|s| s.contains("before we were done")));
    }
}

#[test]
fn what_is_sold_on_the_way_is_gone_from_their_hands() {
    let (mut g, items) = with_tea(&MemoryStorage::new(), 1);
    ask(&mut g, ANN, "in", shift(&items, true)).unwrap();
    for _ in 0..60 * 30 {
        g.step(|_, _| Control::None);
        if g.crates().crates().any(|(_, c)| c.crew.is_some()) {
            break;
        }
    }
    let (id, c) = g.crates().crates().next().map(|(id, c)| (id, c.clone())).unwrap();
    assert!(c.crew.is_some());
    assert_eq!(g.request(ANN, tx("mine"), Action::PickUp { item: id }), Err(Refusal::Busy));
    ask(&mut g, ANN, "sale", DealAsk::Sell { items: items.clone(), at_least: 0 }).unwrap();
    finish(&mut g);
    assert_eq!(g.crates().crates().count(), 0);
}

#[test]
fn a_full_ship_and_someone_elses_goods_are_refused() {
    let (mut g, items) = with_tea(&MemoryStorage::new(), 25);
    ask(&mut g, ANN, "fill", shift(&items[..24], true)).unwrap();
    println!("24 crates in {} s", finish(&mut g));
    assert!(items[..24].iter().all(|i| matches!(place(&g, *i), Place::Ship(_))));
    assert_eq!(ask(&mut g, ANN, "one more", shift(&items[24..], true)), Err(Refusal::NoSpace));
    let bob = AccountId(1001);
    join(&mut g, bob, "Bob", hangar(0));
    assert_eq!(ask(&mut g, bob, "his", shift(&items[24..], true)), Err(Refusal::NotAllowed));
}

#[test]
fn they_leave_smuggled_goods_to_whoever_took_the_job() {
    let mut g = open_with(&MemoryStorage::new(), |c| {
        let job = c.jobs.get_mut("first_delivery").unwrap();
        job.illegal = true;
    });
    join(&mut g, ANN, "Ann", hangar(0));
    let item = take(&mut g, "first_delivery");
    seconds(&mut g, 40);
    assert!(matches!(place(&g, item), Place::Site(_)));
    let words = said(&mut g);
    assert_eq!(words.iter().filter(|s| s.contains("never saw it")).count(), 1, "{words:?}");
    assert_eq!(ask(&mut g, ANN, "in", shift(&[item], true)), Err(Refusal::NotAllowed));
}

/// Whoever is quicker than the crew carries it, and whoever takes it out again keeps it out.
#[test]
fn a_crate_in_her_own_hands_is_left_to_her() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, "Ann", hangar(0));
    let item = take(&mut g, "first_delivery");
    let (id, at) = g.crates().crates().find(|(_, c)| c.item == item).map(|(id, c)| (id, c.pose)).unwrap();
    g.move_person(ANN, Pose { pos: at.pos + at.rot * DVec3::new(0.0, 0.0, 1.0), ..at });
    g.request(ANN, tx("hers"), Action::PickUp { item: id }).unwrap();
    seconds(&mut g, 60);
    assert_eq!((place(&g, item), g.loaders().people()), (Place::Hands(ANN), 0));
}

/// Work with a step for strapping down: what the crew straps counts for it.
#[test]
fn eight_blocks_of_ice_are_loaded_strapped_and_handed_over() {
    let mut g = open_with(&MemoryStorage::new(), |c| {
        let def = c.jobs.iter().find(|(_, d)| d.good == "core_ice" && d.trial && d.crates == 8).map(|(k, _)| k.clone()).unwrap();
        let job = c.jobs.get_mut(&def).unwrap();
        (job.after, job.open, job.trial) = (None, true, false);
        c.jobs.retain(|k, _| *k == def || k == "first_delivery");
    });
    join(&mut g, ANN, "Ann", hangar(0));
    let def = g.jobs().content().jobs.keys().find(|k| *k != "first_delivery").unwrap().clone();
    take(&mut g, &def);
    println!("8 crates in {} s", finish(&mut g));
    let job = g.jobs().jobs_of(ANN).next().unwrap();
    assert_eq!(job.stage, 2, "loaded and strapped down: {job:?}");
    set_down_at_vantry(&mut g, ANN);
    println!("8 crates out in {} s", finish(&mut g));
    assert_eq!(g.jobs().jobs_of(ANN).count(), 0);
}
