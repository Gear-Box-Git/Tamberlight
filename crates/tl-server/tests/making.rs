//! Workshops and bases in the running game, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path, sync::OnceLock};
use tl_bases::{Spot, Survey};
use tl_core::{make::*, msg::*, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Ctx, Jobs};
use tl_ledger::{derive_id, Asset, Entry, Fault, Holder, Ledger, MemoryStorage, Place, MINT};
use tl_server::{game::Game, preview::Preview};
use tl_world::{body, Environment, World};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const START: u64 = 1_000;
type G = Game<MemoryStorage>;

fn content() -> Content {
    static CONTENT: OnceLock<Content> = OnceLock::new();
    CONTENT.get_or_init(|| Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap()).clone()
}
fn shut(disk: &MemoryStorage, now: u64) -> G {
    Game::open(disk.clone(), content(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), now).unwrap()
}
fn open(disk: &MemoryStorage, now: u64) -> G {
    let mut g = shut(disk, now);
    g.turn_on(Preview::Bases).unwrap();
    g
}
fn tx(name: &str) -> TxId {
    TxId(derive_id(name, &[]))
}
fn ask(g: &mut G, who: AccountId, name: &str, a: MakeAsk) -> Result<(), Refusal> {
    g.request(who, tx(name), Action::Make(a))
}
fn news(g: &mut G, who: AccountId) -> Vec<MakeNews> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == who);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Make(n)) = m { Some(n) } else { None }).collect()
}
fn bench(g: &mut G, who: AccountId) -> BenchView {
    g.take_out();
    g.request(who, TxId(rand::random()), Action::Make(MakeAsk::Bench)).unwrap();
    news(g, who).into_iter().find_map(|n| if let MakeNews::Bench(b) = n { Some(b) } else { None }).unwrap()
}
fn base(g: &mut G, who: AccountId) -> BaseView {
    g.take_out();
    g.request(who, TxId(rand::random()), Action::Make(MakeAsk::Base)).unwrap();
    news(g, who).into_iter().find_map(|n| if let MakeNews::Base(b) = n { Some(*b) } else { None }).unwrap()
}
fn kg(heaps: &[Heap], good: &str) -> i64 {
    heaps.iter().find(|h| h.good == good).map_or(0, |h| h.kg)
}
fn hangar() -> Pose {
    tl_sim::scene()[0].out(DVec3::new(18.0, 0.0, 3.0), DQuat::IDENTITY)
}
fn join(g: &mut G, who: AccountId, name: &str, at: Pose) -> EntityId {
    let id = g.join(who, name).unwrap();
    g.move_person(who, at);
    // A tick, so that ships settle on their pads.
    g.step(|_, _| Control::None);
    g.take_out();
    id
}

/// Before the game opens: a new player with these crates by the freight lift, and money.
fn stock(disk: &MemoryStorage, who: AccountId, crates: &[(&str, u32)]) {
    let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), content()).unwrap();
    j.new_player(who).unwrap();
    let id = |what: &str, n: u32| TxId(derive_id(what, &[who.0, n.into()]));
    j.ledger_mut().apply(id("money", 0), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 200_000)).unwrap();
    for (good, n) in crates {
        let here = Place::Site("corrin.freight".into());
        let kg = j.crate_kg(good).unwrap() * i64::from(*n);
        let loose = Entry::transfer(Holder::wallet(MINT), Holder::new(who, here.clone()), Asset::Bulk(j.content().traded(good).into()), kg);
        j.ledger_mut().apply(id(good, 1_000), &loose).unwrap();
        for k in 0..*n {
            j.fill_crate(Ctx::new(id(good, k), START), who, good, Holder::new(who, here.clone()), here.clone()).unwrap();
        }
    }
}
/// Saves, stops, and starts again this many minutes later.
fn later(mut g: G, disk: &MemoryStorage, now: &mut u64, minutes: u64) -> G {
    g.save();
    drop(g);
    *now += minutes * 60;
    let mut g = open(disk, *now);
    for (who, name) in [(ANN, "Ann"), (BOB, "Bob")] {
        if g.jobs().player(who).is_some() {
            g.join(who, name).unwrap();
        }
    }
    // Each base catches up by at most a day in a step.
    for _ in 0..90 {
        g.step(|_, _| Control::None);
    }
    g
}
fn items(b: &[NearCrate]) -> Vec<ItemId> {
    b.iter().map(|c| c.item).collect()
}

#[test]
fn switched_off_there_are_no_workshops_and_nothing_is_saved() {
    let disk = MemoryStorage::new();
    let mut g = shut(&disk, START);
    join(&mut g, ANN, "Ann", hangar());
    for a in [MakeAsk::Bench, MakeAsk::Mine, MakeAsk::Make { design: "gun.ostrell_p9".into() }] {
        assert_eq!(g.request(ANN, TxId(rand::random()), Action::Make(a)), Err(Refusal::Invalid));
    }
    assert!(news(&mut g, ANN).is_empty());
    drop(g);
    let mut l = Ledger::open(disk).unwrap();
    for kind in ["making", "making_name", "base", "base_log", "craft_order"] {
        assert!(l.records(kind).unwrap().is_empty(), "{kind}");
    }
}

#[test]
fn workshops_alone_have_no_bases() {
    let mut g = shut(&MemoryStorage::new(), START);
    g.turn_on(Preview::Craft).unwrap();
    g.join(ANN, "Ann").unwrap();
    assert_eq!(news(&mut g, ANN), [MakeNews::Open { bases: false }]);
    assert_eq!(ask(&mut g, ANN, "mine", MakeAsk::Mine), Err(Refusal::Invalid));
}

#[test]
fn a_gun_is_made_from_crates_and_remembers_who_made_it() {
    let disk = MemoryStorage::new();
    let gun = "gun.ostrell_p9";
    stock(&disk, ANN, &[("fine_steel", 1), ("hull_plate", 1), ("copper_wire", 1), ("ceramic", 1), ("resin", 1), ("salvaged_circuits", 1), ("suit_cloth", 1)]);
    // Ann learned the plan at work, since Ostrell sells it only to people it trusts.
    let mut l = Ledger::open(disk.clone()).unwrap();
    tl_craft::Crafts::open(&mut l, tl_craft::Rules::standard()).unwrap().teach(&mut l, tx("teach"), ANN, gun, 100).unwrap();
    drop(l);
    let mut now = START;
    let mut g = open(&disk, now);
    join(&mut g, ANN, "Ann", hangar());
    let b = bench(&mut g, ANN);
    assert_eq!((b.bench.as_str(), b.level, b.goods.len(), b.crates.len()), ("works.corrin", 2, 0, 7));
    assert_eq!(b.known, [(gun.to_string(), 100)]);
    assert_eq!(ask(&mut g, ANN, "none", MakeAsk::Make { design: gun.into() }), Err(Refusal::Gone), "nothing to make it of");
    assert_eq!(ask(&mut g, ANN, "untrusted", MakeAsk::BuyPlan { design: "gun.ostrell_p9".into() }), Err(Refusal::Invalid), "known already");

    let all = MakeAsk::Bring { items: items(&b.crates) };
    for _ in 0..2 {
        // The reply was lost, so the client asks again.
        ask(&mut g, ANN, "bring", all.clone()).unwrap();
    }
    let b = bench(&mut g, ANN);
    assert_eq!((b.goods.len(), b.crates.len()), (7, 0));
    assert_eq!(g.crates().crates().count(), 0, "the crates are gone from the floor");
    let purse = g.jobs().ledger().credits(ANN);
    for _ in 0..2 {
        ask(&mut g, ANN, "make", MakeAsk::Make { design: gun.into() }).unwrap();
    }
    assert!(g.jobs().ledger().credits(ANN) < purse, "the maker is paid for its pattern");
    let order = bench(&mut g, ANN).orders[0].clone();
    assert_eq!(ask(&mut g, ANN, "early", MakeAsk::Collect { order: order.id }), Err(Refusal::Busy));

    // It goes on while the server is off.
    g = later(g, &disk, &mut now, order.minutes as u64 + 1);
    assert_eq!(bench(&mut g, ANN).orders[0].left, 0);
    g.move_person(ANN, Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 0.0, -9_000.0), rot: DQuat::IDENTITY });
    assert_eq!(ask(&mut g, ANN, "far", MakeAsk::Collect { order: order.id }), Err(Refusal::TooFar));
    g.move_person(ANN, hangar());
    for _ in 0..2 {
        ask(&mut g, ANN, "collect", MakeAsk::Collect { order: order.id }).unwrap();
    }
    let things = bench(&mut g, ANN).things;
    assert_eq!((things.len(), things[0].what.as_str(), things[0].maker.as_deref()), (1, gun, Some("Ann")));

    // What is left can go back into a crate.
    let left = kg(&bench(&mut g, ANN).goods, "hull_plate");
    assert_eq!(ask(&mut g, ANN, "too much", MakeAsk::Pack { crate_of: "hull_plate_tonne".into(), aboard: false }), Err(Refusal::Gone));
    let resin = kg(&bench(&mut g, ANN).goods, "resin");
    let one = g.jobs().crate_kg("suit_cloth").unwrap();
    if kg(&bench(&mut g, ANN).goods, "suit_cloth") >= one {
        ask(&mut g, ANN, "pack", MakeAsk::Pack { crate_of: "suit_cloth".into(), aboard: true }).unwrap();
        assert_eq!(g.crates().crates().count(), 1);
    }
    assert!(left > 0 && resin > 0);
    ask(&mut g, ANN, "apart", MakeAsk::TakeApart { item: things[0].item }).unwrap();
    assert!(bench(&mut g, ANN).things.is_empty());
}

/// A flat, open place on Oru, far from any port, in the moon's own frame, a little above the ground.
fn oru() -> DVec3 {
    static AT: OnceLock<DVec3> = OnceLock::new();
    *AT.get_or_init(|| {
        let world = World::tamber();
        let r = tl_bases::Rules::standard();
        let s = Survey { world: &world, belt: None };
        let spots = (0..60).map(|k| Spot::Moon { body: body::ORU, lat: -50.0 + f64::from(k % 10) * 10.0, lon: f64::from(k / 10) * 57.0 + 3.0, heading: 0.0 });
        let steep = |spot: &Spot| s.depths(spot, s.level(spot, r.base.plot_cells).unwrap(), (0, 0), r.base.plot_cells).unwrap().into_iter().fold(0.0, f64::max);
        let open = spots.filter(|p| s.to_places(p) > r.base.from_places);
        let best = open.map(|p| (steep(&p), p)).min_by(|a, b| a.0.total_cmp(&b.0)).unwrap().1;
        Survey::place(&best, s.level(&best, r.base.plot_cells).unwrap(), DVec3::ZERO)
    })
}
fn oru_pose(aside: f64) -> Pose {
    let up = oru().normalize();
    let east = DVec3::Y.cross(up).normalize();
    Pose { frame: FrameId::Body(body::ORU), pos: oru() + east * aside, rot: DQuat::from_rotation_arc(DVec3::Y, up) }
}
/// Ann's ship on the ground beside where the base will be, with everything she owns in its hold.
fn ship_out(g: &mut G) {
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let s = g.ship_mut(ship).unwrap();
    let mut pose = oru_pose(75.0);
    pose.pos += pose.up() * 3.0;
    (s.pose, s.vel, s.visible.mode, s.visible.gear) = (pose, Default::default(), tl_core::ship::FlightMode::Air, 1.0);
    let there = g.ship(ship).unwrap().0;
    g.move_person(ANN, Pose { frame: FrameId::Interior(there), pos: DVec3::new(0.0, 0.3, 0.0), rot: DQuat::IDENTITY });
    for _ in 0..600 {
        g.step(|_, _| Control::None);
    }
    assert!(g.ship(ship).unwrap().1.on_ground());
}

#[test]
fn a_base_is_claimed_built_and_runs_while_everyone_is_away() {
    let disk = MemoryStorage::new();
    stock(&disk, ANN, &[("hull_plate_tonne", 4), ("suit_cloth", 1), ("copper_wire", 3), ("resin", 2)]);
    stock(&disk, BOB, &[]);
    let mut now = START;
    let mut g = open(&disk, now);
    join(&mut g, ANN, "Ann", hangar());
    // Into the ship at the port, as the dock hands would.
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let all = items(&bench(&mut g, ANN).crates);
    assert_eq!(all.len(), 10);
    for item in &all {
        g.give(TxId(item.0 ^ 1), &Entry::item(Holder::new(ANN, Place::Site("corrin.freight".into())), Holder::new(ANN, Place::Ship(ship)), *item));
    }
    g = later(g, &disk, &mut now, 0);
    ship_out(&mut g);
    let bob = join(&mut g, BOB, "Bob", oru_pose(2.0));
    g.take_out();
    assert_eq!(ask(&mut g, ANN, "no base", MakeAsk::Base), Err(Refusal::TooFar));

    // Aboard a ship beside it is near enough to work at a base, but the claim is where she stands.
    g.move_person(ANN, oru_pose(0.0));
    ask(&mut g, ANN, "survey", MakeAsk::Survey { heading: 0.0 }).unwrap();
    let Some(MakeNews::Survey(s)) = news(&mut g, ANN).pop() else { panic!("no survey") };
    assert_eq!((s.fit, s.why_not), (true, None));
    let purse = g.jobs().ledger().credits(ANN);
    for _ in 0..2 {
        ask(&mut g, ANN, "claim", MakeAsk::Claim { name: "Dust & Tea".into(), heading: 0.0 }).unwrap();
    }
    assert_eq!(purse - g.jobs().ledger().credits(ANN), s.fee, "paid once");
    let b = base(&mut g, ANN);
    assert_eq!((b.card.name.as_str(), b.card.body, b.may.own, b.crates.len(), b.air), ("Dust & Tea", body::ORU, true, 10, true));
    ask(&mut g, BOB, "too near", MakeAsk::Survey { heading: 0.0 }).unwrap();
    assert!(matches!(news(&mut g, BOB)[..], [MakeNews::Survey(SurveyView { fit: false, why_not: Some(NoClaim::TooNear), .. })]));

    // The drones fetch the crates from the ship. There is no store yet, so the goods wait in the yard.
    ask(&mut g, ANN, "bring", MakeAsk::Bring { items: items(&b.crates) }).unwrap();
    let b = base(&mut g, ANN);
    assert_eq!((kg(&b.yard, "hull_plate"), b.goods.len(), b.crates.len()), (4_000, 0, 0));
    assert_eq!(g.jobs().ledger().items_at(&Place::Ship(ship)).count(), 0);
    let put = |module: &str, x, z| MakeAsk::Place { module: module.into(), x, z, turn: 0 };
    assert_eq!(ask(&mut g, BOB, "graffiti", put("tent", 3, 3)), Err(Refusal::NotAllowed));
    assert_eq!(ask(&mut g, ANN, "nonsense", put("volcano", 8, 8)), Err(Refusal::Gone));
    ask(&mut g, ANN, "ground", MakeAsk::Ground).unwrap();
    let Some(MakeNews::Ground { plots, .. }) = news(&mut g, ANN).pop() else { panic!("no ground") };
    assert_eq!((plots.len(), plots[0].2.len()), (5, 256));
    for (name, a) in [("tent", put("tent", 8, 8)), ("wind", put("wind_tower", 5, 8)), ("store", put("store", 10, 8))] {
        ask(&mut g, ANN, name, a.clone()).unwrap();
        ask(&mut g, ANN, name, a).unwrap();
    }
    let b = base(&mut g, ANN);
    assert_eq!((b.modules.len(), b.queue.len(), kg(&b.yard, "hull_plate")), (3, 3, 4_000 - 40 - 900 - 2_400));

    // Ann lets Bob in to bring things, not to take them.
    ask(&mut g, ANN, "admit", MakeAsk::Admit { who: bob, role: GuestRole::Helper }).unwrap();
    assert_eq!(ask(&mut g, BOB, "help yourself", MakeAsk::Pack { crate_of: "copper_wire".into(), aboard: false }), Err(Refusal::NotAllowed));
    assert_eq!(base(&mut g, BOB).guests.iter().map(|g| g.name.as_str()).collect::<Vec<_>>(), ["Bob"]);

    // Six hours with the server off.
    g = later(g, &disk, &mut now, 360);
    g.move_person(ANN, oru_pose(0.0));
    let b = base(&mut g, ANN);
    assert!(b.queue.is_empty() && b.modules.iter().all(|m| m.level == 1 && m.health > 900), "{:?}", b.modules);
    assert_eq!(b.yard.len(), 0, "the drones moved the rest into the store");
    assert!(kg(&b.goods, "hull_plate") >= 600, "{:?}", b.goods);
    let built = |h: &(i64, Happening)| matches!(&h.1, Happening::Built { .. });
    assert_eq!(b.log.iter().filter(|h| built(h)).count(), 3);
    assert_eq!(b.card.rent_minutes, 7 * 1440 - 360);

    // A crate into her hands, on to the racks, and off again.
    ask(&mut g, ANN, "pack", MakeAsk::Pack { crate_of: "copper_wire".into(), aboard: false }).unwrap();
    let held = g.jobs().ledger().items_at(&Place::Hands(ANN)).next().unwrap();
    assert_eq!(g.crates().crates().filter(|(_, c)| c.held == Some(ANN)).count(), 1);
    for _ in 0..2 {
        ask(&mut g, ANN, "rack", MakeAsk::Rack { item: held }).unwrap();
        // Hands are free again, though the request was sent twice.
        assert_eq!(g.crates().crates().count(), 0);
    }
    assert_eq!(base(&mut g, ANN).things.len(), 1);
    ask(&mut g, ANN, "unrack", MakeAsk::Unrack { item: held }).unwrap();
    assert_eq!(g.jobs().ledger().holder(held).unwrap().place, Place::Hands(ANN));

    // Given up, everything waits at a port.
    let plate = kg(&base(&mut g, ANN).goods, "hull_plate");
    for _ in 0..2 {
        ask(&mut g, ANN, "leave", MakeAsk::Abandon).unwrap();
    }
    assert_eq!(g.making().unwrap().homes().unwrap().bases().bases().count(), 0);
    g.move_person(ANN, hangar());
    assert!(bench(&mut g, ANN).unclaimed);
    ask(&mut g, ANN, "reclaim", MakeAsk::Reclaim).unwrap();
    let b = bench(&mut g, ANN);
    assert!(!b.unclaimed);
    assert_eq!(kg(&b.goods, "hull_plate"), plate + (40 + 900 + 2_400) * 40 / 100);
}

#[test]
fn a_crash_between_any_two_saves_loses_and_copies_nothing() {
    let total = |g: &G, good: &str| {
        let crates: i64 = g.jobs().ledger().items().filter(|(_, h)| h.owner == ANN).filter_map(|(i, _)| g.jobs().contents(i)).filter(|c| c.0 == good).map(|c| c.1).sum();
        crates + g.jobs().ledger().balance(&Holder::new(ANN, Place::Store("works.corrin".into())), &Asset::Bulk(good.into()))
    };
    for skip in 0..8 {
        for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
            let disk = MemoryStorage::new();
            stock(&disk, ANN, &[("fine_steel", 2)]);
            let mut g = open(&disk, START);
            join(&mut g, ANN, "Ann", hangar());
            let had = total(&g, "fine_steel");
            let crates = items(&bench(&mut g, ANN).crates);
            disk.fail_after(skip, fault);
            for _ in 0..12 {
                let _ = ask(&mut g, ANN, "bring", MakeAsk::Bring { items: crates.clone() });
                g.step(|_, _| Control::None);
            }
            disk.restart();
            drop(g);
            let mut g = open(&disk, START);
            join(&mut g, ANN, "Ann", hangar());
            assert_eq!(total(&g, "fine_steel"), had, "{skip} {fault:?}");
            ask(&mut g, ANN, "bring", MakeAsk::Bring { items: crates }).unwrap();
            assert_eq!(kg(&bench(&mut g, ANN).goods, "fine_steel"), had);
        }
    }
}

#[test]
fn a_crash_while_drones_unload_a_ship_loses_and_copies_nothing() {
    // Set up once: a base with nothing in it, and two crates beside it.
    let ready = |disk: &MemoryStorage| {
        stock(disk, ANN, &[("hull_plate", 2)]);
        let mut g = open(disk, START);
        join(&mut g, ANN, "Ann", hangar());
        let ship = g.jobs().player(ANN).unwrap().first_ship;
        for item in items(&bench(&mut g, ANN).crates) {
            g.give(TxId(item.0 ^ 1), &Entry::item(Holder::new(ANN, Place::Site("corrin.freight".into())), Holder::new(ANN, Place::Ship(ship)), item));
        }
        let mut g = later(g, disk, &mut START.clone(), 0);
        ship_out(&mut g);
        g.move_person(ANN, oru_pose(0.0));
        ask(&mut g, ANN, "claim", MakeAsk::Claim { name: "Dust & Tea".into(), heading: 0.0 }).unwrap();
        g.save();
        g
    };
    for skip in 0..5 {
        let disk = MemoryStorage::new();
        let mut g = ready(&disk);
        let crates = base(&mut g, ANN).crates;
        let had: i64 = crates.iter().map(|c| c.kg).sum();
        disk.fail_after(skip, Fault::AfterCommit);
        let _ = ask(&mut g, ANN, "bring", MakeAsk::Bring { items: items(&crates) });
        disk.restart();
        drop(g);
        let mut g = open(&disk, START);
        g.join(ANN, "Ann").unwrap();
        g.move_person(ANN, oru_pose(0.0));
        ask(&mut g, ANN, "bring", MakeAsk::Bring { items: items(&crates) }).unwrap();
        let b = base(&mut g, ANN);
        assert_eq!((kg(&b.yard, "hull_plate"), b.crates.len()), (had, 0), "{skip}");
    }
}

#[test]
fn a_base_stands_in_the_world_and_opens_to_its_own_people() {
    let disk = MemoryStorage::new();
    stock(&disk, ANN, &[("hull_plate", 6), ("suit_cloth", 1)]);
    stock(&disk, BOB, &[]);
    let mut now = START;
    let mut g = open(&disk, now);
    join(&mut g, ANN, "Ann", hangar());
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    for item in items(&bench(&mut g, ANN).crates) {
        g.give(TxId(item.0 ^ 1), &Entry::item(Holder::new(ANN, Place::Site("corrin.freight".into())), Holder::new(ANN, Place::Ship(ship)), item));
    }
    g = later(g, &disk, &mut now, 0);
    ship_out(&mut g);
    g.move_person(ANN, oru_pose(0.0));
    join(&mut g, BOB, "Bob", oru_pose(12.0));
    ask(&mut g, ANN, "claim", MakeAsk::Claim { name: "Dust & Tea".into(), heading: 0.0 }).unwrap();
    let all = items(&base(&mut g, ANN).crates);
    ask(&mut g, ANN, "bring", MakeAsk::Bring { items: all }).unwrap();

    // The first Bob hears of it is the empty plot, and then each change.
    let hears = |g: &mut G| -> Vec<ToClient> {
        (0..6).for_each(|_| g.step(|_, _| Control::None));
        g.take_out().into_iter().filter(|(a, _)| *a == BOB).map(|(_, m)| m).collect()
    };
    let seen = hears(&mut g);
    let spawned = seen.iter().find_map(|m| match m {
        ToClient::Spawn { id, kind: EntityKind::Base { name, modules }, .. } => Some((*id, name.clone(), modules.len())),
        _ => None,
    });
    let (id, name, n) = spawned.expect("Bob sees the base");
    assert_eq!((name.as_str(), n), ("Dust & Tea", 0));
    for (n, (x, z)) in [(i32::MAX, 0), (i32::MIN, i32::MIN)].into_iter().enumerate() {
        assert_eq!(ask(&mut g, ANN, &format!("far off {n}"), MakeAsk::Place { module: "tent".into(), x, z, turn: 0 }), Err(Refusal::NoSpace));
    }
    // Her ship stands 75 m east, which is on the next plot: joined on, nothing can go under it.
    ask(&mut g, ANN, "extend", MakeAsk::Extend { x: 1, z: 0 }).unwrap();
    let put = |x| MakeAsk::Place { module: "tent".into(), x, z: 8, turn: 0 };
    assert_eq!(ask(&mut g, ANN, "under the ship", put(23)), Err(Refusal::NoSpace));
    ask(&mut g, ANN, "tent", put(8)).unwrap();
    let changes: Vec<_> = hears(&mut g).into_iter().filter_map(|m| if let ToClient::Event(GameEvent::BaseChanged { id, modules }) = m { Some((id, modules)) } else { None }).collect();
    assert!(changes.len() == 1 && changes[0].0 == id && changes[0].1[0].level == 0, "{changes:?}");

    // Built. The door faces -z, 2.5 m from the middle of the tent at (2.5, 2.5).
    let mut g = later(g, &disk, &mut now, 360);
    let there = |g: &G, x: f64, z: f64| {
        let spot = g.making().unwrap().homes().unwrap().bases().bases().next().map(|(_, b)| (b.spot.turn(), b.level)).unwrap();
        Pose { frame: FrameId::Body(body::ORU), pos: spot.0 * DVec3::new(x, spot.1, z), rot: spot.0 }
    };
    let (out, inside) = (there(&g, 2.5, -1.0), there(&g, 2.5, 2.0));
    g.move_person(BOB, out);
    g.join(BOB, "Bob").unwrap();
    let seen = hears(&mut g);
    let (id, module) = seen
        .iter()
        .find_map(|m| if let ToClient::Spawn { id, kind: EntityKind::Base { modules, .. }, .. } = m { Some((*id, modules[0].id)) } else { None })
        .unwrap();
    let door = |g: &mut G, who| g.request(who, TxId(rand::random()), Action::Interact { target: id, point: format!("door_{module}") });
    assert_eq!(door(&mut g, BOB), Err(Refusal::NotAllowed));
    g.move_person(ANN, out);
    assert_eq!(door(&mut g, ANN), Ok(()));
    let news = hears(&mut g);
    assert!(news.iter().any(|m| matches!(m, ToClient::Event(GameEvent::PointChanged { target, open, .. }) if *target == id && *open == 1.0)), "{news:?}");
    // Whoever is shut in can always get out.
    (0..40).for_each(|_| g.step(|_, _| Control::None));
    g.move_person(BOB, inside);
    assert_eq!(door(&mut g, BOB), Ok(()));

    // Given up, it is gone from the world too.
    ask(&mut g, ANN, "leave", MakeAsk::Abandon).unwrap();
    assert!(hears(&mut g).iter().any(|m| matches!(m, ToClient::Despawn { id: gone } if *gone == id)));
}

/// Ann's base on Oru with Bob as a builder, and enough in the yard for anything.
fn shared(disk: &MemoryStorage) -> G {
    stock(disk, ANN, &[("hull_plate", 1)]);
    stock(disk, BOB, &[]);
    let mut g = open(disk, START);
    join(&mut g, ANN, "Ann", oru_pose(0.0));
    let bob = join(&mut g, BOB, "Bob", oru_pose(2.0));
    ask(&mut g, ANN, "claim", MakeAsk::Claim { name: "Dust & Tea".into(), heading: 0.0 }).unwrap();
    ask(&mut g, ANN, "admit", MakeAsk::Admit { who: bob, role: GuestRole::Builder }).unwrap();
    let homes = g.making().unwrap().homes().unwrap().bases();
    let yard = homes.yard(homes.bases().next().unwrap().0).unwrap();
    for good in ["hull_plate", "fine_steel", "copper_wire", "suit_cloth", "resin", "ceramic", "lampglass", "ondra_fuel", "salvaged_circuits"] {
        g.give(tx(good), &Entry::transfer(Holder::wallet(MINT), yard.clone(), Asset::Bulk(good.into()), if good == "hull_plate" { 5_500 } else { 500 }));
    }
    g
}
fn put(module: &str, x: i32, z: i32, turn: u8) -> MakeAsk {
    MakeAsk::Place { module: module.into(), x, z, turn }
}
fn at_base(g: &G, at: DVec3) -> Pose {
    let (turn, level) = g.making().unwrap().homes().unwrap().bases().bases().next().map(|(_, b)| (b.spot.turn(), b.level)).unwrap();
    Pose { frame: FrameId::Body(body::ORU), pos: turn * (at + DVec3::Y * level), rot: turn }
}

#[test]
fn two_builders_at_once_get_and_pay_for_one_of_each_thing() {
    let disk = MemoryStorage::new();
    let mut g = shared(&disk);
    let mut now = START;
    let had = kg(&base(&mut g, ANN).yard, "hull_plate");
    // Both want the same spot, or spots that overlap, in the same tick.
    ask(&mut g, ANN, "ann", put("tent", 9, 9, 0)).unwrap();
    let one = had - kg(&base(&mut g, ANN).yard, "hull_plate");
    assert_eq!(ask(&mut g, BOB, "bob", put("tent", 9, 9, 0)), Err(Refusal::NoSpace));
    // A cell so far off that adding to it goes over the end of the numbers.
    for x in [i32::MAX, i32::MIN] {
        assert_eq!(ask(&mut g, ANN, &format!("far {x}"), put("tent", x, 9, 0)), Err(Refusal::NoSpace));
    }
    assert_eq!(ask(&mut g, BOB, "bob 2", put("living", 9, 8, 0)), Err(Refusal::NoSpace));
    assert_eq!(kg(&base(&mut g, ANN).yard, "hull_plate"), had - one, "only the first is paid for");
    // Something that would leave the tent with no way in, and the same a little further off.
    assert_eq!(ask(&mut g, BOB, "block", put("generator", 9, 8, 0)), Err(Refusal::NoSpace));
    ask(&mut g, BOB, "clear", put("generator", 9, 5, 0)).unwrap();
    ask(&mut g, BOB, "hall", put("living", 5, 9, 1)).unwrap();

    g = later(g, &disk, &mut now, 600);
    g.move_person(ANN, oru_pose(0.0));
    g.move_person(BOB, oru_pose(2.0));
    let b = base(&mut g, BOB);
    let id = |key: &str| b.modules.iter().find(|m| m.kind == key).unwrap().id;
    assert!(b.modules.len() == 3 && b.modules.iter().all(|m| m.level == 1), "{:?}", b.modules);
    ask(&mut g, ANN, "up", MakeAsk::Upgrade { id: id("living") }).unwrap();
    assert!(ask(&mut g, BOB, "up too", MakeAsk::Upgrade { id: id("living") }).is_err());
    // One takes it down while the other is still building on it, and both try to take down one thing.
    let _ = ask(&mut g, BOB, "down", MakeAsk::TakeDown { id: id("living") });
    ask(&mut g, ANN, "down generator", MakeAsk::TakeDown { id: id("generator") }).unwrap();
    let after = kg(&base(&mut g, ANN).yard, "hull_plate") + kg(&base(&mut g, ANN).goods, "hull_plate");
    assert!(ask(&mut g, BOB, "down generator too", MakeAsk::TakeDown { id: id("generator") }).is_err());
    assert_eq!(kg(&base(&mut g, ANN).yard, "hull_plate") + kg(&base(&mut g, ANN).goods, "hull_plate"), after, "nothing comes back twice");
    assert!(base(&mut g, ANN).modules.iter().all(|m| m.kind != "generator"));
}

#[test]
fn a_crate_falls_to_the_ground_when_the_floor_under_it_goes() {
    let disk = MemoryStorage::new();
    let mut g = shared(&disk);
    let mut now = START;
    ask(&mut g, ANN, "hall", put("living", 8, 8, 0)).unwrap();
    g = later(g, &disk, &mut now, 600);
    // One on the floor, and one on top of it.
    let height = |g: &G, p: &Pose| {
        let up = p.pos.normalize();
        p.pos.length() - g.world.body(body::ORU).unwrap().radius - g.world.height(body::ORU, up)
    };
    for (name, y) in [("a", 0.05), ("b", 0.8)] {
        g.move_person(ANN, at_base(&g, DVec3::new(2.5, 0.1, 6.5)));
        ask(&mut g, ANN, name, MakeAsk::Pack { crate_of: "copper_wire".into(), aboard: false }).unwrap();
        let pose = at_base(&g, DVec3::new(2.5, y, 5.3));
        g.request(ANN, tx(&format!("put {name}")), Action::Place { pose, strap: false }).unwrap();
    }
    let lie = |g: &G| {
        let mut all: Vec<f64> = g.crates().crates().filter(|(_, c)| c.good == "copper_wire").map(|(_, c)| height(g, &c.pose)).collect();
        all.sort_by(f64::total_cmp);
        all
    };
    let before = lie(&g);
    assert!(before.len() == 2 && before[0] > 0.8 && before[1] > before[0] + 0.3, "{before:?}");
    let module = base(&mut g, ANN).modules[0].id;
    ask(&mut g, ANN, "down", MakeAsk::TakeDown { id: module }).unwrap();
    let after = lie(&g);
    assert!(after[0].abs() < 0.1 && after[1] > after[0] + 0.3 && after[1] < after[0] + 1.0, "{before:?} then {after:?}");
    // And there they still are after a restart.
    let g = later(g, &disk, &mut now, 1);
    let again = lie(&g);
    assert!(again.iter().zip(&after).all(|(a, b)| (a - b).abs() < 0.01), "{after:?} then {again:?}");
}
