//! Bots rob the vault of the lawless station on their own feet: three keys, the wait, and the crates carried out
//! to the one place a ship can land. A file of its own, because outposts are there for the whole program.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, story::LocalNews, AccountId, EntityId, FrameId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::{Content, ItemKind};
use tl_ledger::{MemoryStorage, Place as Held};
use tl_market::MarketSpec;
use tl_residents::ways::Ways;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{pads, scene, Built, Own};

type G = Game<MemoryStorage>;
const ANN: AccountId = AccountId(7_200);
const BOB: AccountId = AccountId(7_201);
const NOW: u64 = 1_000_000;

fn den() -> &'static Built {
    scene().iter().find(|b| b.name == "false_bottom").unwrap()
}
fn at(point: &str) -> DVec3 {
    den().place.point(point).unwrap().at
}
fn open(disk: &MemoryStorage, now: u64) -> G {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, now).unwrap();
    g.start = Start::Flat;
    g.market = Some(MarketSpec::standard());
    g.turn_on(Preview::Trade).unwrap();
    g.turn_on(Preview::Outposts).unwrap();
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    g
}
fn run(g: &mut G, seconds: u32) {
    (0..seconds * 30).for_each(|_| g.step(|_, _| Control::None));
}
/// Where someone stands, in the station's own axes, and which way they are turned.
fn feet(g: &G, who: AccountId) -> (DVec3, DQuat) {
    let Some(Own::Person { state, .. }) = g.snapshot(who).unwrap().1 else { panic!("not on foot") };
    let pose = state.pose();
    assert_eq!(pose.frame, den().pose.frame);
    let back = den().pose.rot.inverse();
    (back * (pose.pos - den().pose.pos), back * pose.rot)
}
fn put(g: &mut G, who: AccountId, to: DVec3) {
    g.move_person(who, den().out(to + DVec3::Y * 0.05, DQuat::IDENTITY));
    run(g, 1);
}
/// The building, as the game numbers it.
fn door(g: &mut G) -> EntityId {
    let out = g.take_out().into_iter();
    out.filter_map(|(_, m)| if let ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } = m { (name == "false_bottom").then_some(id) } else { None }).next().expect("in sight")
}
fn ask(g: &mut G, who: AccountId, a: Action) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), a)
}
/// What the station tells somebody who uses a point of it.
fn hear(g: &mut G, who: AccountId) -> Vec<String> {
    let mine = g.take_out().into_iter().filter(|(to, _)| *to == who);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Local(LocalNews::Says { line, .. })) = m { Some(line.text) } else { None }).collect()
}
fn use_it(g: &mut G, who: AccountId, den: EntityId, point: &str) -> String {
    g.take_out();
    ask(g, who, Action::Interact { target: den, point: point.into() }).unwrap();
    hear(g, who).concat()
}
/// The ends of the stair between the decks, which is too steep for the residents' ways.
const STAIR: [DVec3; 2] = [DVec3::new(5.2, 0.0, 9.4), DVec3::new(5.2, -4.4, 16.3)];
/// From the torn hold to the junk shop, round the loose plate.
const SHOP: [DVec3; 3] = [DVec3::new(2.2, 0.0, -9.0), DVec3::new(0.3, 0.0, -6.0), DVec3::new(0.0, 0.0, -3.5)];
/// On their own feet, opening the doors they come to.
fn walk(g: &mut G, who: AccountId, den_id: EntityId, ways: &Ways, to: DVec3) {
    let from = feet(g, who).0;
    let way = |a: DVec3, b: DVec3| ways.way(a, b).unwrap_or_else(|| panic!("no way from {a} to {b}"));
    // Each part of the way, from the landing deck down to the market.
    let part = |p: DVec3| if p.y < -2.0 { 2 } else { usize::from(p.z > -5.0) };
    let joins = [SHOP.to_vec(), STAIR.to_vec()];
    let (mut here, mut trail) = (from, Vec::new());
    while part(here) != part(to) {
        let down = part(here) < part(to);
        let mut join = joins[if down { part(here) } else { part(here) - 1 }].clone();
        if !down {
            join.reverse();
        }
        trail.extend(way(here, join[0]));
        here = *join.last().unwrap();
        trail.extend(join);
    }
    trail.extend(way(here, to));
    let mut asked: Vec<String> = Vec::new();
    for p in trail {
        let mut left = 30 * 12;
        loop {
            let (here, turned) = feet(g, who);
            let way = (p - here) * DVec3::new(1.0, 0.0, 1.0);
            if way.length() < 0.35 {
                break;
            }
            left -= 1;
            assert!(left > 0, "{who:?} is stuck at {here} on the way to {p}");
            for d in den().place.points.iter().filter(|d| d.kind == "door" && d.at.distance(here) < 1.9) {
                if !asked.contains(&d.name) {
                    asked.push(d.name.clone());
                    let _ = ask(g, who, Action::Interact { target: den_id, point: d.name.clone() });
                }
            }
            let move_dir = (turned.inverse() * way).normalize_or_zero();
            g.step(|w, _| if w == who { Control::Foot(FootInput { move_dir, ..Default::default() }) } else { Control::None });
        }
    }
}
fn crates(g: &G) -> Vec<(EntityId, Pose)> {
    let mut all: Vec<_> = g.crates().crates().filter(|(_, c)| c.good == "lampglass").map(|(id, c)| (id, c.pose)).collect();
    all.sort_by_key(|c| c.0);
    all
}

#[test]
fn bots_rob_the_vault_and_carry_everything_to_their_ship() {
    let mut g = open(&MemoryStorage::new(), NOW);
    let FrameId::Body(id) = den().pose.frame else { panic!() };
    assert_eq!(pads(id).len(), 1, "one way out for a ship");
    let deck = DVec3::new(0.0, 0.0, -38.0);
    let stops = ["term_watch", "term_bar", "term_stall_1", "term_vault"].map(at);
    // Residents open no doors, so for them a door is a wall. The bots do.
    let mut doorless = den().place.clone();
    doorless.colliders.retain(|b| !b.point.as_ref().is_some_and(|p| p.starts_with("door_")));
    let ways = Ways::new(&doorless, &[&stops[..], &[deck, deck + DVec3::Z * 15.0, deck + DVec3::Z * 35.0], &STAIR].concat());
    put(&mut g, ANN, deck);
    let den_id = door(&mut g);
    put(&mut g, BOB, deck + DVec3::X * 2.0);

    // Each takes what is nearest. Bob waits at the lock, so that somebody is there when it opens.
    for (who, point) in [(ANN, "term_watch"), (BOB, "term_stall_1"), (ANN, "term_bar")] {
        walk(&mut g, who, den_id, &ways, at(point));
        assert!(use_it(&mut g, who, den_id, point).contains("You take the"));
    }
    walk(&mut g, BOB, den_id, &ways, at("term_vault"));
    assert!(use_it(&mut g, BOB, den_id, "term_vault").contains("somebody has the red one"));
    walk(&mut g, ANN, den_id, &ways, at("term_vault") + DVec3::new(0.0, 0.0, 1.0));
    assert!(use_it(&mut g, ANN, den_id, "term_vault").contains("It opens in 90 seconds"));
    assert!(crates(&g).is_empty());
    assert!(use_it(&mut g, BOB, den_id, "term_vault").contains("turning"), "not before its time");
    run(&mut g, 91);
    assert!(hear(&mut g, BOB).iter().any(|t| t == "The vault is open."));
    assert!(use_it(&mut g, BOB, den_id, "term_vault").contains("one for each key"));

    let found = crates(&g);
    assert_eq!(found.len(), 3);
    for (i, a) in found.iter().enumerate() {
        assert!(found[..i].iter().all(|b| a.1.pos.distance(b.1.pos) > 0.5), "one inside another: {found:?}");
    }
    // Out with them, past the shelf, up the stairs and over the deck, and into the ship on the pad.
    let pad = pads(id)[0];
    let item = g.jobs().player(ANN).unwrap().first_ship;
    let ship_at = Pose { pos: pad.pos + pad.up() * (ShipSpec::tern().standing_height() - 0.05), ..pad };
    let s = g.ship_mut(item).unwrap();
    (s.pose, s.vel, s.visible.gear) = (ship_at, Velocity::default(), 1.0);
    for (n, (c, pose)) in found.into_iter().enumerate() {
        // Ann brought two of the keys, and Bob one.
        let who = [ANN, ANN, BOB][n];
        let spot = den().pose.rot.inverse() * (pose.pos - den().pose.pos);
        let beside = [DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z].map(|d| spot + d * 1.1);
        let from = at("term_vault");
        let beside = beside.into_iter().find(|b| ways.way(from, *b).is_some()).expect("room beside it");
        walk(&mut g, who, den_id, &ways, beside);
        ask(&mut g, who, Action::PickUp { item: c }).unwrap();
        walk(&mut g, who, den_id, &ways, deck + DVec3::X * 2.0 * n as f64);
        let (here, _) = feet(&g, who);
        ask(&mut g, who, Action::Place { pose: den().out(here - DVec3::Z * 1.2, DQuat::IDENTITY), strap: false }).unwrap();
        run(&mut g, 1);
    }
    for (_, p) in crates(&g) {
        let out = den().pose.rot.inverse() * (p.pos - den().pose.pos);
        assert!(out.z < -34.0, "on the landing deck: {out}");
    }
}

#[test]
fn the_vault_pays_once_and_keys_find_their_way_back() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, NOW);
    put(&mut g, ANN, at("term_vault"));
    let den_id = door(&mut g);
    let points = ["term_watch", "term_bar", "term_stall_1"];
    // Too far, and from elsewhere.
    assert_eq!(ask(&mut g, ANN, Action::Interact { target: den_id, point: "term_bar".into() }), Err(Refusal::TooFar));
    // A key that is taken cannot be taken again, and goes back when its owner leaves.
    put(&mut g, ANN, at("term_bar"));
    use_it(&mut g, ANN, den_id, "term_bar");
    put(&mut g, BOB, at("term_bar"));
    assert!(use_it(&mut g, BOB, den_id, "term_bar").contains("empty"));
    let home = scene()[0].out(scene()[0].place.point("bed_1").unwrap().at, DQuat::IDENTITY);
    g.move_person(ANN, home);
    run(&mut g, 1);
    assert!(use_it(&mut g, BOB, den_id, "term_bar").contains("You take the blue"));
    // Or when it is kept for too long.
    run(&mut g, 301);
    assert!(use_it(&mut g, BOB, den_id, "term_bar").contains("You take the blue"));
    let fill = |g: &mut G| {
        for p in points.into_iter().chain(["term_vault"]) {
            put(g, BOB, at(p));
            use_it(g, BOB, den_id, p);
        }
        run(g, 91);
    };
    // Nobody takes it: it shuts, and is still full.
    fill(&mut g);
    run(&mut g, 61);
    assert!(hear(&mut g, BOB).iter().any(|t| t.contains("shut again")));
    assert!(crates(&g).is_empty());
    fill(&mut g);
    use_it(&mut g, BOB, den_id, "term_vault");
    assert_eq!(crates(&g).len(), 3);
    assert!(use_it(&mut g, BOB, den_id, "term_vault").contains("about 180 minutes"));
    // They are his, in the books too.
    let owned = |g: &G| g.jobs().ledger().holdings().filter(|(h, a, n)| *n > 0 && h.owner == BOB && matches!(h.place, Held::Loose | Held::Site(_)) && matches!(a, tl_ledger::Asset::Item(i) if matches!(g.jobs().item(*i).map(|i| &i.kind), Some(ItemKind::Crate { good, .. }) if good == "lampglass"))).count();
    assert_eq!(owned(&g), 3);
    drop(g);
    // A restart does not fill it. Three hours do.
    for (later, full) in [(60, false), (3 * 3600 + 1, true)] {
        let mut g = open(&disk, NOW + later);
        put(&mut g, BOB, at("term_vault"));
        let den_id = door(&mut g);
        assert_eq!(owned(&g), 3, "a restart neither loses nor copies them");
        assert_eq!(use_it(&mut g, BOB, den_id, "term_vault").contains("takes three keys"), full);
    }
}

/// Vantry is in Lockdown, which sends patrols everywhere the law holds. It does not hold here.
#[test]
fn no_law_no_patrol_and_no_tax_reach_the_station() {
    use tl_core::{fight::{FightAction, FightEvent}, person::Limb, test::{LawScene, TestAsk}};
    let mut g = open(&MemoryStorage::new(), NOW);
    g.turn_on(Preview::Fight).unwrap();
    g.allow_tests();
    let street = scene().iter().find(|b| b.name == "vantry").unwrap();
    let s = street.place.spawn("npc_street_1").unwrap();
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    g.move_person(ANN, street.out(s.at, s.rot()));
    run(&mut g, 2);
    ask(&mut g, ANN, Action::Test(TestAsk::Law(LawScene::Lockdown))).unwrap();
    run(&mut g, 3);
    let told = |g: &mut G| {
        let mine = g.take_out().into_iter().filter(|(to, _)| *to == ANN);
        mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(FightEvent::Area { threat, tax_bp, .. })) = m { Some((threat.is_some(), tax_bp)) } else { None }).next_back()
    };
    assert_eq!(told(&mut g), Some((true, 1000)));
    put(&mut g, ANN, at("term_bar"));
    put(&mut g, BOB, at("term_bar") + DVec3::Z * 1.5);
    run(&mut g, 3);
    assert_eq!(told(&mut g), Some((false, 0)), "nobody's law and no tax");
    // A killing in front of everybody is nobody's business, and the key goes back to its hook.
    let den_id = g.sight().look(match g.snapshot(ANN).unwrap().1 { Some(Own::Person { id, .. }) => id, _ => panic!() }, &[]).into_iter().find(|i| ask(&mut g, ANN, Action::Interact { target: *i, point: "term_bar".into() }).is_ok()).unwrap();
    g.with_fight(|f, h| f.harm_for_test(h, ANN, Some(BOB), Limb::Head, 400.0));
    run(&mut g, 2);
    assert!(!g.fighting().unwrap().is_wanted(BOB));
    assert!(use_it(&mut g, BOB, den_id, "term_bar").contains("You take the blue key"));
    run(&mut g, 60);
    assert!(g.fighting().unwrap().people().iter().all(|p| p.3.frame != den().pose.frame), "no guards come");
    assert!(ask(&mut g, BOB, Action::Fight(FightAction::PayFines)).is_err(), "nothing to answer for");
}
