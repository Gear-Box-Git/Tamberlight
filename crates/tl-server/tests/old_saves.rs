//! Worlds saved before there were outposts, opened with them, and the other way round. A file of its
//! own with one test at a time, because the switch is for the whole program.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path, sync::Mutex};
use tl_core::{msg::*, AccountId, EntityId, FrameId, ItemId, Pose, Tick, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Ctx, Jobs};
use tl_ledger::{Asset, Holder, Ledger, MemoryStorage, Place};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, spots::{upright, ways_in}, Built};
use tl_world::{body, World};

type G = Game<MemoryStorage>;
static ONE_AT_A_TIME: Mutex<()> = Mutex::new(());

fn data() -> std::path::PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}
fn open(disk: &MemoryStorage, outposts: bool) -> G {
    tl_world::set_outposts(outposts);
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data()).unwrap(), ships, 1_000).unwrap();
    g.start = Start::Flat;
    if outposts {
        g.turn_on(Preview::Outposts).unwrap();
    }
    g
}
fn who(i: usize) -> AccountId {
    AccountId(5_000 + i as u128)
}
fn run(g: &mut G, seconds: u32) {
    (0..seconds * 30).for_each(|_| g.step(|_, _| Control::None));
}
fn first(g: &G, who: AccountId) -> ItemId {
    g.jobs().player(who).unwrap().first_ship
}
/// A crate of theirs in the first of their ships.
fn give(disk: &MemoryStorage, who: AccountId) -> ItemId {
    let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), Content::load(&data()).unwrap()).unwrap();
    j.new_player(who).unwrap();
    let ship = j.player(who).unwrap().first_ship;
    j.grant(Ctx::new(TxId(rand::random()), 1), who, 500).unwrap();
    j.stock(Ctx::new(TxId(rand::random()), 1), who, "mail_sack", 1, ship, 8).unwrap();
    let all: Vec<ItemId> = j.ledger().items_at(&Place::Ship(ship)).collect();
    assert_eq!(all.len(), 1);
    all[0]
}
fn owned(g: &G) -> Vec<(Holder, Asset, i64)> {
    let mut all: Vec<_> = g.jobs().ledger().holdings().filter(|(h, ..)| h.owner.0 >= 5_000 && h.owner.0 < 6_000).map(|(h, a, n)| (h.clone(), a.clone(), n)).collect();
    all.sort_by_key(|x| format!("{x:?}"));
    all
}
fn moon_of(sites: &World, b: &Built) -> Option<u16> {
    let FrameId::Body(id) = b.pose.frame else { return None };
    match sites.anchor(id)?.frame {
        FrameId::Body(moon) => Some(moon),
        _ => None,
    }
}
fn to(world: &World, p: &Pose, frame: FrameId, tick: Tick) -> Pose {
    world.change_frame(p, &Velocity::default(), frame, tick).unwrap().0
}

/// At every outpost: a ship in the middle of it, and its owner and a crate by the way in, all standing on
/// the land as it was.
#[test]
fn whatever_stood_where_an_outpost_is_now_comes_out_of_it_whole() {
    let _one = ONE_AT_A_TIME.lock().unwrap_or_else(|e| e.into_inner());
    tl_world::set_outposts(true);
    let sites = World::current();
    let outposts: Vec<&Built> = scene().iter().filter(|b| b.is_outpost() && b.bay.is_none()).collect();
    assert_eq!(outposts.len(), 79);
    let ways = ways_in();
    let disk = MemoryStorage::new();
    let crates: Vec<ItemId> = (0..outposts.len()).map(|i| give(&disk, who(i))).collect();

    let mut g = open(&disk, false);
    let (spec, mut sets) = (ShipSpec::tern(), vec![]);
    for (i, b) in outposts.iter().enumerate() {
        g.join(who(i), &format!("P{i}")).unwrap();
        let ship = first(&g, who(i));
        g.take_out_of_store(ship);
        let tick = g.tick();
        let moon = moon_of(&sites, b);
        let frame = moon.map_or(FrameId::System, FrameId::Body);
        // Over the middle on some, and to one side of it on others.
        let side = DVec3::new([0.0, 12.0, -18.0][i % 3], 0.0, [0.0, 10.0][i % 2]);
        let at = to(&sites, &b.out(side, DQuat::IDENTITY), frame, tick);
        let world = World::current();
        let s = g.ship_mut(ship).unwrap();
        (s.pose, s.vel) = (at, Velocity::default());
        if let Some(moon) = moon {
            s.pose.pos = at.pos.normalize() * (world.body(moon).unwrap().radius + tl_world::Environment::height(&world, moon, at.pos.normalize()) + spec.standing_height());
            upright(&world, s, &spec, tick);
        }
        s.fuel = 1_000.0 + i as f64;
        sets.push((ship, moon, frame));
    }
    // People and crates, where the ground is good to stand on.
    let mut carried = vec![false; outposts.len()];
    for (i, b) in outposts.iter().enumerate() {
        let (_, moon, frame) = sets[i];
        let Some(moon) = moon else { continue };
        let Some(way) = ways.iter().find(|p| p.frame == b.pose.frame) else { continue };
        let mut at = to(&sites, way, frame, g.tick());
        let up = at.pos.normalize();
        at.pos = up * (g.world.body(moon).unwrap().radius + tl_world::Environment::height(&g.world, moon, up) + 0.05);
        let (ship, _) = g.ship(sets[i].0).unwrap();
        let sack = g.crates().crates().find(|(_, c)| c.item == crates[i]).map(|(id, c)| (id, c.pose)).unwrap();
        // From the hold into their hands, and out to where they stood.
        g.move_person(who(i), Pose { frame: FrameId::Interior(ship), pos: sack.1.pos + DVec3::Y * 0.05 + DVec3::Z * 1.1, rot: DQuat::IDENTITY });
        if g.request(who(i), TxId(rand::random()), Action::PickUp { item: sack.0 }).is_ok() {
            carried[i] = true;
        }
        g.move_person(who(i), at);
        if carried[i] {
            let ahead = Pose { pos: at.pos + at.rot * DVec3::NEG_Z * 0.9, ..at };
            g.request(who(i), TxId(rand::random()), Action::Place { pose: ahead, strap: false }).unwrap();
        }
    }
    assert!(carried.iter().filter(|c| **c).count() > 35, "only {} crates lie outside", carried.iter().filter(|c| **c).count());
    g.save();
    let (before, tick) = (owned(&g), g.tick());
    drop(g);

    let mut g = open(&disk, true);
    for i in 0..outposts.len() {
        g.join(who(i), &format!("P{i}")).unwrap();
    }
    run(&mut g, 8);
    let mut bad = vec![];
    assert!(g.tick().0 > tick.0);
    assert_eq!(owned(&g).len(), before.len(), "something was lost or doubled");
    for (i, b) in outposts.iter().enumerate() {
        let (item, moon, _) = sets[i];
        let (_, s) = g.ship(item).unwrap();
        let caught = tl_sim::caught_in(&g.world, &tl_sim::AllDoors::default(), &s.pose, &spec, g.tick());
        if caught.is_some() {
            bad.push(format!("{}: the ship is still in the walls", b.name));
        }
        if s.hull < 1.0 || (s.fuel - 1_000.0 - i as f64).abs() > 5.0 {
            bad.push(format!("{}: hull {:.2}, fuel {:.0} of {}", b.name, s.hull, s.fuel, 1_000 + i));
        }
        if s.vel.linear.length() > 2.0 && s.pose.frame != FrameId::System {
            bad.push(format!("{}: the ship goes {:.1} m/s", b.name, s.vel.linear.length()));
        }
        // A wreck has no pads: whoever stood in one finds their ship in the store at home.
        let home = s.pose.frame == FrameId::Body(body::CORRIN) || (b.name.starts_with("wreck_") && s.pose.frame == FrameId::System);
        if moon.is_some() && !home {
            let g = tl_sim::ground_under(&g.world, &s.pose, g.tick()).map(|x| x.height - spec.standing_height());
            if !g.is_some_and(|h| (-1.0..2.5).contains(&h)) {
                bad.push(format!("{}: the ship is {g:?} over its legs", b.name));
            }
        }
        let feet = g.where_is(who(i)).unwrap();
        if moon.is_some() && !matches!(feet.frame, FrameId::Interior(_)) {
            let h = tl_sim::ground_under(&g.world, &feet, g.tick()).map(|x| x.height);
            if !h.is_some_and(|h| (-0.3..1.5).contains(&h)) {
                bad.push(format!("{}: feet {h:?} over the floor in {:?}", b.name, feet.frame));
            }
        }
        // Whoever goes up to their crate can pick it up.
        if carried[i] {
            let (id, pose) = g.crates().crates().find(|(_, c)| c.item == crates[i]).map(|(id, c)| (id, c.pose)).unwrap();
            let h = tl_sim::ground_under(&g.world, &pose, g.tick()).map(|x| x.height);
            if !h.is_some_and(|h| (-0.3..1.0).contains(&h)) {
                bad.push(format!("{}: the crate is {h:?} over the floor", b.name));
            }
            let reached = (0..8).any(|k| {
                let turn = pose.rot * DQuat::from_rotation_y(f64::from(k) * 0.785);
                g.move_person(who(i), Pose { pos: pose.pos + turn * DVec3::Z * 1.2 + pose.up() * 0.1, rot: turn, ..pose });
                run(&mut g, 1);
                g.request(who(i), TxId(rand::random()), Action::PickUp { item: id }).is_ok()
            });
            if !reached {
                bad.push(format!("{}: nobody can pick the crate up at {:?}", b.name, pose.frame));
            }
        }
    }
    assert!(bad.is_empty(), "{} faults:\n{}", bad.len(), bad.join("\n"));
}

/// What was parked with outposts there is not in the way of anything, and stays put when the world opens again.
#[test]
fn ships_parked_on_the_pads_of_outposts_stay_there() {
    let _one = ONE_AT_A_TIME.lock().unwrap_or_else(|e| e.into_inner());
    let disk = MemoryStorage::new();
    let mut g = open(&disk, true);
    let spec = ShipSpec::tern();
    let mut parked = vec![];
    for (i, b) in scene().iter().filter(|b| b.is_outpost() && b.bay.is_none() && b.name != "false_bottom").enumerate() {
        let FrameId::Body(id) = b.pose.frame else { panic!() };
        let Some(pad) = tl_sim::pads(id).first().copied() else { continue };
        g.join(who(i), &format!("P{i}")).unwrap();
        let at = Pose { pos: pad.pos + pad.up() * (spec.standing_height() - 0.1), ..pad };
        let at = to(&g.world, &at, tl_sim::frame_for(&g.world, &at, false, g.tick()), g.tick());
        let ship = first(&g, who(i));
        g.take_out_of_store(ship);
        let s = g.ship_mut(ship).unwrap();
        (s.pose, s.vel, s.visible.gear) = (at, Velocity::default(), 1.0);
        parked.push((b.name, ship));
    }
    run(&mut g, 5);
    let was: Vec<Pose> = parked.iter().map(|(_, s)| g.ship(*s).unwrap().1.pose).collect();
    g.save();
    drop(g);
    let mut g = open(&disk, true);
    run(&mut g, 3);
    assert!(parked.len() > 50);
    for ((name, ship), was) in parked.iter().zip(&was) {
        let s = g.ship(*ship).unwrap().1;
        assert_eq!(s.pose.frame, was.frame, "{name}");
        assert!(s.pose.pos.distance(was.pos) < 0.3, "{name}: moved {:.2} m", s.pose.pos.distance(was.pos));
        assert!(s.on_ground(), "{name}: she does not stand");
    }
}

/// A crate set down in a station, in a world that has no such station: it may not be nowhere.
#[test]
fn a_crate_left_at_an_outpost_is_at_a_port_when_outposts_are_off_again() {
    let _one = ONE_AT_A_TIME.lock().unwrap_or_else(|e| e.into_inner());
    let disk = MemoryStorage::new();
    let sack = give(&disk, who(0));
    let mut g = open(&disk, true);
    g.join(who(0), "Ann").unwrap();
    let (ship, _) = g.ship(first(&g, who(0))).unwrap();
    let (id, at) = g.crates().crates().find(|(_, c)| c.item == sack).map(|(id, c)| (id, c.pose)).unwrap();
    g.move_person(who(0), Pose { frame: FrameId::Interior(ship), pos: at.pos + DVec3::new(0.0, 0.05, 1.1), rot: DQuat::IDENTITY });
    g.request(who(0), TxId(rand::random()), Action::PickUp { item: id }).unwrap();
    let way = ways_in().into_iter().find(|p| p.frame == FrameId::Body(g.world.site("burrow").unwrap().id)).unwrap();
    g.move_person(who(0), way);
    g.request(who(0), TxId(rand::random()), Action::Place { pose: Pose { pos: way.pos + way.rot * DVec3::new(0.0, 0.3, -0.9), ..way }, strap: false }).unwrap();
    g.save();
    drop(g);
    let mut g = open(&disk, false);
    g.join(who(0), "Ann").unwrap();
    run(&mut g, 2);
    let lies = |g: &G| -> Pose { g.crates().crates().find(|(_, c): &(EntityId, _)| c.item == sack).expect("the crate is gone").1.pose };
    assert!(matches!(lies(&g).frame, FrameId::Body(body::CORRIN | body::VANTRY)), "{:?}", lies(&g));
    assert!(matches!(g.where_is(who(0)).unwrap().frame, FrameId::Body(body::CORRIN) | FrameId::Interior(_)));
}

/// Nobody is sent to a place that is not in their world.
#[test]
fn work_at_an_outpost_is_offered_only_where_there_are_outposts() {
    let _one = ONE_AT_A_TIME.lock().unwrap_or_else(|e| e.into_inner());
    for on in [true, false] {
        tl_world::set_outposts(on);
        let mut content = Content::load(&data()).unwrap();
        content.jobs.get_mut("courier_post_for_the_picket").unwrap().after = None;
        let mut g = Game::open(MemoryStorage::new(), content, HashMap::from([("tern".to_string(), ShipSpec::tern())]), 1_000).unwrap();
        g.market = Some(tl_market::MarketSpec::standard());
        g.turn_on(Preview::Trade).unwrap();
        g.join(who(0), "Ann").unwrap();
        let offers = g.jobs().offers(who(0));
        assert!(!offers.is_empty());
        assert_eq!(offers.iter().any(|o| o.def == "courier_post_for_the_picket"), on);
    }
}
