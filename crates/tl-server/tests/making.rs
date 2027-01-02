//! Workshops and bases in the running game, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path, sync::OnceLock};
use tl_bases::{Spot, Survey};
use tl_core::{make::*, msg::*, ship::PilotInput, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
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
    g.turn_on(Preview::Craft).unwrap();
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

/// Where nobody fights, a workshop makes materials and nothing that could not be used.
#[test]
fn bases_alone_make_only_materials() {
    let mut g = shut(&MemoryStorage::new(), START);
    g.turn_on(Preview::Bases).unwrap();
    g.join(ANN, "Ann").unwrap();
    assert!(news(&mut g, ANN).contains(&MakeNews::Open { bases: true, things: false }));
    assert_eq!(ask(&mut g, ANN, "gun", MakeAsk::Make { design: "gun.ostrell_p9".into() }), Err(Refusal::Invalid));
    assert_eq!(ask(&mut g, ANN, "plan", MakeAsk::BuyPlan { design: "part.handle_cord".into() }), Err(Refusal::Invalid));
    assert_ne!(ask(&mut g, ANN, "resin", MakeAsk::Refine { process: "resin".into(), batches: 1 }), Err(Refusal::Invalid));
}

#[test]
fn workshops_alone_have_no_bases() {
    let mut g = shut(&MemoryStorage::new(), START);
    g.turn_on(Preview::Craft).unwrap();
    g.join(ANN, "Ann").unwrap();
    assert_eq!(news(&mut g, ANN), [MakeNews::Open { bases: false, things: true }]);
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
    ask(&mut g, ANN, "survey", MakeAsk::Survey { heading: 0.0, company: false }).unwrap();
    let Some(MakeNews::Survey(s)) = news(&mut g, ANN).pop() else { panic!("no survey") };
    assert_eq!((s.fit, s.why_not), (true, None));
    let purse = g.jobs().ledger().credits(ANN);
    for _ in 0..2 {
        ask(&mut g, ANN, "claim", MakeAsk::Claim { name: "Dust & Tea".into(), heading: 0.0, company: false }).unwrap();
    }
    assert_eq!(purse - g.jobs().ledger().credits(ANN), s.fee, "paid once");
    let b = base(&mut g, ANN);
    assert_eq!((b.card.name.as_str(), b.card.body, b.may.own, b.crates.len(), b.air), ("Dust & Tea", body::ORU, true, 10, true));
    ask(&mut g, BOB, "too near", MakeAsk::Survey { heading: 0.0, company: false }).unwrap();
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
        ask(&mut g, ANN, "claim", MakeAsk::Claim { name: "Dust & Tea".into(), heading: 0.0, company: false }).unwrap();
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
    ask(&mut g, ANN, "claim", MakeAsk::Claim { name: "Dust & Tea".into(), heading: 0.0, company: false }).unwrap();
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
    ask(&mut g, ANN, "claim", MakeAsk::Claim { name: "Dust & Tea".into(), heading: 0.0, company: false }).unwrap();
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

/// Numbers that look random and are the same every time.
struct Dice(u128, u64);
impl Dice {
    fn roll(&mut self, n: usize) -> usize {
        self.1 += 1;
        (derive_id("dice", &[self.0, self.1.into()]) % n as u128) as usize
    }
    fn of<T: Clone>(&mut self, all: &[T]) -> T {
        all[self.roll(all.len())].clone()
    }
}

const CAT: AccountId = AccountId(1002);
const GOODS: [&str; 5] = ["fine_steel", "copper_wire", "suit_cloth", "resin", "ceramic"];

/// Kilograms of a good that people have, or that are in something they ordered or built here. Nothing the players
/// can do makes this grow.
fn everywhere(g: &G, good: &str) -> i64 {
    let had: i64 = g.jobs().ledger().holdings().filter(|(h, a, _)| *a == Asset::Bulk(good.into()) && [ANN, BOB, CAT].contains(&h.owner)).map(|h| h.2).sum();
    let making = g.making().unwrap();
    let crates: i64 = g.jobs().ledger().items().filter(|(_, h)| [ANN, BOB, CAT].contains(&h.owner)).filter_map(|(i, _)| g.jobs().contents(i)).filter(|c| c.0 == good).map(|c| c.1).sum();
    let ordered: i64 = making.crafts().orders().flat_map(|(_, o)| &o.took).filter(|m| m.good == good).map(|m| m.kg).sum();
    let bases = making.homes().unwrap().bases();
    let mut built = 0;
    for (_, b) in bases.bases() {
        built += b.queue.iter().flat_map(|q| &q.took).filter(|t| t.0 == good).map(|t| t.1).sum::<i64>();
        for m in b.modules.values() {
            let levels = &bases.rules().modules[&m.kind].levels[..usize::from(m.level)];
            built += levels.iter().flat_map(|l| &l.cost).filter(|c| c.0 == good).map(|c| c.1).sum::<i64>();
        }
    }
    had + crates + ordered + built
}

fn racked(g: &G, base: u64) -> Vec<ItemId> {
    g.jobs().ledger().items_at(&Place::Store(format!("base.{base}"))).collect()
}

/// What must hold after anything at all.
fn sound(g: &G, what: &str) {
    for (h, a, n) in g.jobs().ledger().holdings() {
        assert!(n >= 0 || ![ANN, BOB, CAT].contains(&h.owner), "{what}: {h:?} owes {n} of {a:?}");
    }
    let bases = g.making().unwrap().homes().unwrap().bases();
    for (id, b) in bases.bases() {
        let mut cells = std::collections::BTreeSet::new();
        for (n, m) in &b.modules {
            let (w, d) = bases.rules().modules[&m.kind].size;
            let (w, d) = if m.turn % 2 == 0 { (w, d) } else { (d, w) };
            for c in (0..w).flat_map(|x| (0..d).map(move |z| (m.at.x + x, m.at.z + z))) {
                assert!(cells.insert(c), "{what}: two things in one place at {c:?}");
            }
            assert!(m.level > 0 || b.queue.iter().any(|q| q.module == *n), "{what}: a site nobody will build");
        }
        assert!(b.queue.iter().all(|q| b.modules.contains_key(&q.module)), "{what}: work on something that is gone");
        assert!(racked(g, id).len() <= b.racks(bases.rules()), "{what}: more on the racks than fits");
    }
    // Each crate that lies about is one the books know, and the other way round.
    for (_, c) in g.crates().crates() {
        let h = g.jobs().ledger().holder(c.item);
        assert!(h.is_some_and(|h| !matches!(h.place, Place::Store(_))), "{what}: a crate on the floor that the books have at {h:?}");
    }
}

/// Ann owns the base, Bob builds and Cat keeps the store. All ask for things as they please, and again, and at the
/// same moment as each other, while the server and its disk give out now and then.
fn crowd(seed: u128, turns: usize) -> usize {
    let disk = MemoryStorage::new();
    stock(&disk, CAT, &[("copper_wire", 1)]);
    let mut l = Ledger::open(disk.clone()).unwrap();
    let mut c = tl_craft::Crafts::open(&mut l, tl_craft::Rules::standard()).unwrap();
    for (n, who) in [ANN, BOB, CAT].into_iter().enumerate() {
        c.teach(&mut l, tx(&format!("teach {n}")), who, "gun.ostrell_p9", 100).unwrap();
        c.teach(&mut l, tx(&format!("teach part {n}")), who, "part.muzzle_hider", 100).unwrap();
    }
    drop((c, l));
    let mut g = shared(&disk);
    let mut now = START;
    let cat = join(&mut g, CAT, "Cat", oru_pose(1.0));
    ask(&mut g, ANN, "admit cat", MakeAsk::Admit { who: cat, role: GuestRole::Keeper }).unwrap();
    // A workshop with power to begin with, and plenty to use up.
    let (yard, more) = {
        let homes = g.making().unwrap().homes().unwrap().bases();
        (homes.yard(homes.bases().next().unwrap().0).unwrap(), GOODS.iter().chain(&["hull_plate", "ondra_fuel"]))
    };
    for good in more {
        g.give(tx(&format!("more {good}")), &Entry::transfer(Holder::wallet(MINT), yard.clone(), Asset::Bulk((*good).into()), if *good == "hull_plate" { 9_000 } else { 2_500 }));
    }
    for (name, a) in [("a shop", put("workshop", 1, 1, 0)), ("its power", put("generator", 5, 1, 0)), ("a store", put("store", 13, 1, 0))] {
        ask(&mut g, ANN, name, a).unwrap();
    }
    g.save();
    drop(g);
    now += 5 * 60 * 60;
    let back = |disk: &MemoryStorage, now: u64| {
        let mut g = open(disk, now);
        for (n, (who, name)) in [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat")].into_iter().enumerate() {
            g.join(who, name).unwrap();
            g.move_person(who, oru_pose(n as f64));
        }
        (0..40).for_each(|_| g.step(|_, _| Control::None));
        g
    };
    drop(back(&disk, now));
    now += 20 * 60;
    let mut g = back(&disk, now);
    assert_eq!(bench(&mut g, BOB).level, 1);
    let mut d = Dice(seed, 0);
    let mut last: Vec<(AccountId, TxId, MakeAsk)> = vec![];
    let mut told = vec![];
    let mut had: Vec<i64> = GOODS.iter().map(|x| everywhere(&g, x)).collect();
    for turn in 0..turns {
        let who = d.of(&[ANN, BOB, BOB, CAT]);
        let id = TxId(derive_id("crowd", &[seed, turn as u128]));
        let bases = g.making().unwrap().homes().unwrap().bases();
        let (base, b) = bases.bases().next().unwrap();
        // The first two keep the workshop going.
        let mut modules: Vec<u32> = b.modules.keys().copied().filter(|m| *m > 2).collect();
        modules.push(99);
        let racked = racked(&g, base);
        let mut crates: Vec<ItemId> = g.jobs().ledger().items().filter(|(i, h)| h.owner == who && g.jobs().contents(*i).is_some()).map(|(i, _)| i).collect();
        crates.sort_unstable();
        let things: Vec<ItemId> = crates.iter().chain(&racked).copied().chain([ItemId(5)]).collect();
        let mut orders: Vec<u64> = g.making().unwrap().crafts().orders().map(|(i, _)| i).collect();
        orders.sort_unstable();
        orders.push(5);
        let a = match d.roll(19) {
            0..=4 => {
                let kind = d.of(&["tent", "living", "store", "wind_tower", "generator", "sun_field"]);
                put(kind, 1 + d.roll(13) as i32, 6 + d.roll(8) as i32, d.roll(4) as u8)
            }
            5 => MakeAsk::Upgrade { id: d.of(&modules) },
            6 => MakeAsk::CancelBuild { id: d.of(&modules) },
            7 => MakeAsk::TakeDown { id: d.of(&modules) },
            8 => MakeAsk::Switch { id: d.of(&modules), on: d.roll(2) == 0 },
            9 | 10 => MakeAsk::Pack { crate_of: d.of(&["copper_wire", "resin", "suit_cloth"]).into(), aboard: false },
            11 | 12 if !crates.is_empty() => MakeAsk::Bring { items: vec![d.of(&crates)] },
            13 if !crates.is_empty() => MakeAsk::Rack { item: d.of(&crates) },
            13 => MakeAsk::Rack { item: d.of(&things) },
            14 if !racked.is_empty() => MakeAsk::Unrack { item: d.of(&racked) },
            14 => MakeAsk::Unrack { item: d.of(&things) },
            15 => MakeAsk::Stop { order: d.of(&orders) },
            16 => MakeAsk::Collect { order: d.of(&orders) },
            _ => MakeAsk::Make { design: d.of(&["gun.ostrell_p9", "part.muzzle_hider"]).into() },
        };
        // Some of it is asked for again, late, after others have changed things.
        let (who, id, a) = if !last.is_empty() && d.roll(5) == 0 { d.of(&last) } else { (who, id, a) };
        let what = format!("seed {seed}, turn {turn}, {who:?} {a:?}");
        g.save();
        // The disk gives out in the middle, and the server is started again.
        let falls = d.roll(9) == 0;
        if falls {
            disk.fail_after(d.roll(3) as u64, d.of(&[Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply]));
        }
        let got = g.request(who, id, Action::Make(a.clone()));
        told.push(format!("{who:?} {a:?} {got:?}"));
        // Goods are spent for nothing only by stopping or taking down what has begun.
        let wastes = matches!(a, MakeAsk::CancelBuild { .. } | MakeAsk::TakeDown { .. } | MakeAsk::Stop { .. } | MakeAsk::Collect { .. });
        last.push((who, id, a));
        let is: Vec<i64>;
        if falls {
            disk.restart();
            drop(g);
            now += d.roll(4) as u64 * 60;
            g = back(&disk, now);
            is = GOODS.iter().map(|x| everywhere(&g, x)).collect();
        } else {
            is = GOODS.iter().map(|x| everywhere(&g, x)).collect();
            (0..d.roll(3)).for_each(|_| g.step(|_, _| Control::None));
        }
        g.take_out();
        let tail = told[told.len().saturating_sub(12)..].join("\n  ");
        for (k, good) in GOODS.iter().enumerate() {
            assert!(is[k] <= had[k] && (wastes || is[k] == had[k]), "{what}: {good} went from {} to {}\n  {tail}", had[k], is[k]);
        }
        had = is;
        sound(&g, &format!("{what}\n  {tail}"));
        // Time passes, a few minutes or an hour, and what was ordered gets built.
        if turn % 12 == 11 {
            g.save();
            drop(g);
            now += 60 * d.of(&[3, 20, 90]);
            g = back(&disk, now);
            sound(&g, &format!("{what}, some time later"));
            had = GOODS.iter().map(|x| everywhere(&g, x)).collect();
        }
    }
    told.iter().filter(|t| t.ends_with("Ok(())")).count()
}

#[test]
fn a_crowd_at_one_base_never_loses_or_doubles_anything() {
    // CROWD=200 plays many more, by hand.
    let seeds = std::env::var("CROWD").ok().and_then(|n| n.parse().ok()).unwrap_or(4);
    let done: usize = (0..seeds).map(|seed| crowd(seed, 100)).sum();
    assert!(done as u128 > seeds * 25, "nearly everything was refused: {done} went through");
}

/// Bob, a helper, turns some of Ann's ore into plate and is then shown the door.
#[test]
fn what_a_guest_left_on_the_bench_is_not_lost_with_them() {
    let disk = MemoryStorage::new();
    let mut now = START;
    let mut l = Ledger::open(disk.clone()).unwrap();
    tl_craft::Crafts::open(&mut l, tl_craft::Rules::standard()).unwrap().teach(&mut l, tx("teach"), BOB, "part.muzzle_hider", 100).unwrap();
    drop(l);
    let mut g = shared(&disk);
    let homes = g.making().unwrap().homes().unwrap().bases();
    let store = homes.holder(homes.bases().next().unwrap().0).unwrap();
    ask(&mut g, ANN, "shop", put("workshop", 1, 1, 0)).unwrap();
    ask(&mut g, ANN, "power", put("generator", 5, 1, 0)).unwrap();
    ask(&mut g, ANN, "store", put("tent", 9, 1, 0)).unwrap();
    let stand = |g: &mut G| {
        g.move_person(ANN, oru_pose(0.0));
        g.move_person(BOB, oru_pose(2.0));
    };
    for _ in 0..2 {
        g = later(g, &disk, &mut now, 240);
        stand(&mut g);
    }
    for (good, kg) in [("scrap", 200), ("fine_steel", 20)] {
        g.give(tx(&format!("inside {good}")), &Entry::transfer(Holder::wallet(MINT), store.clone(), Asset::Bulk(good.into()), kg));
    }
    ask(&mut g, BOB, "wire", MakeAsk::Refine { process: "copper_wire".into(), batches: 4 }).unwrap();
    for name in ["a part", "another"] {
        ask(&mut g, BOB, name, MakeAsk::Make { design: "part.muzzle_hider".into() }).unwrap();
    }
    let guest = base(&mut g, ANN).guests[0].id;
    ask(&mut g, ANN, "out", MakeAsk::Dismiss { guest }).unwrap();
    g = later(g, &disk, &mut now, 60);
    stand(&mut g);
    let wire = |g: &mut G| {
        let b = base(g, ANN);
        kg(&b.goods, "copper_wire") + kg(&b.yard, "copper_wire")
    };
    let had = wire(&mut g);
    let all: Vec<(u64, bool)> = g.making().unwrap().crafts().orders().map(|(id, o)| (id, matches!(o.work, tl_craft::Work::Goods { .. }))).collect();
    let order = all.iter().find(|o| o.1).unwrap().0;
    let parts: Vec<u64> = all.iter().filter(|o| !o.1).map(|o| o.0).collect();
    assert_eq!(ask(&mut g, BOB, "mine", MakeAsk::Collect { order }), Err(Refusal::TooFar));
    let shown = bench(&mut g, ANN).orders;
    assert!(shown.iter().any(|o| o.id == order), "{shown:?}");
    ask(&mut g, ANN, "ours", MakeAsk::Collect { order }).unwrap();
    ask(&mut g, ANN, "ours", MakeAsk::Collect { order }).unwrap();
    assert_eq!(wire(&mut g), had + 88);

    // The parts are his. They are not for her to take, and wait for him at any port.
    assert_eq!(ask(&mut g, ANN, "not hers", MakeAsk::Collect { order: parts[0] }), Err(Refusal::Gone));
    g.move_person(BOB, hangar());
    ask(&mut g, BOB, "his", MakeAsk::Collect { order: parts[0] }).unwrap();
    assert_eq!(bench(&mut g, BOB).orders.len(), 1);
    // So does the other, once there is no base at all.
    ask(&mut g, ANN, "leave", MakeAsk::Abandon).unwrap();
    for _ in 0..2 {
        ask(&mut g, BOB, "his too", MakeAsk::Collect { order: parts[1] }).unwrap();
    }
    assert_eq!(bench(&mut g, BOB).things.len(), 2);
}

/// She lands on ground that is only marked out, and then the drones finish building there.
#[test]
fn a_ship_that_lands_on_a_building_site_is_not_built_into() {
    let disk = MemoryStorage::new();
    let mut now = START;
    let mut g = shared(&disk);
    ask(&mut g, ANN, "hall", put("living", 8, 8, 0)).unwrap();
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let mut pose = at_base(&g, DVec3::new(2.5, 3.0, 7.5));
    pose.pos += pose.up() * 1.0;
    let s = g.ship_mut(ship).unwrap();
    (s.pose, s.vel, s.visible.mode, s.visible.gear) = (pose, Default::default(), tl_core::ship::FlightMode::Air, 1.0);
    (0..600).for_each(|_| g.step(|_, _| Control::None));
    let landed = g.ship(ship).unwrap().1.pose.pos;
    assert!(g.ship(ship).unwrap().1.on_ground());
    g = later(g, &disk, &mut now, 300);
    assert_eq!(base(&mut g, ANN).modules[0].level, 1);
    (0..300).for_each(|_| g.step(|_, _| Control::None));
    // The roof is under her now, not through her, and she can leave.
    let s = g.ship(ship).unwrap().1;
    assert!(s.pose.pos.length() - landed.length() > 3.0 && s.vel.linear.length() < 0.1);
    let was = s.pose.pos.length();
    let there = g.ship(ship).unwrap().0;
    g.move_person(ANN, Pose { frame: FrameId::Interior(there), pos: DVec3::new(0.0, 1.15, -16.5), rot: DQuat::IDENTITY });
    g.request(ANN, tx("sit"), Action::Interact { target: there, point: "seat_pilot".into() }).unwrap();
    let up = PilotInput { translate: DVec3::Y, lift_engines: true, mode: tl_core::ship::FlightMode::Air, gear_down: true, ..Default::default() };
    (0..300).for_each(|_| g.step(|_, _| Control::Pilot(up)));
    assert!(g.ship(ship).unwrap().1.pose.pos.length() > was + 5.0);
}

#[test]
fn whoever_buys_a_plan_is_told_what_is_left_in_their_purse() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, START);
    join(&mut g, ANN, "Ann", hangar());
    let had = g.jobs().ledger().credits(ANN);
    g.take_out();
    let plan = MakeAsk::BuyPlan { design: "part.handle_cord".into() };
    let mut told = || {
        ask(&mut g, ANN, "plan", plan.clone()).unwrap();
        let mine = g.take_out().into_iter().filter(|(who, _)| *who == ANN);
        let paid: Vec<_> = mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Paid { amount, balance }) = m { Some((amount, balance)) } else { None }).collect();
        paid
    };
    assert_eq!(told(), [(-160, had - 160)], "a new player can afford a first plan");
    assert_eq!(told(), [], "asked twice, paid once");
}
