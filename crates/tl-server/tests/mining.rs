//! Seams worked with the hand tools in the running game, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, person::ToolHead, AccountId, EntityId, FrameId, Pose};
use tl_flight::ShipSpec;
use tl_foot::FootInput;
use tl_jobs::{Content, ItemKind};
use tl_ledger::{MemoryStorage, Place};
use tl_server::{game::Game, preview::Preview};
use tl_world::body;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type G = Game<MemoryStorage>;

fn shut(disk: &MemoryStorage, now: u64) -> G {
    let content = Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap();
    Game::open(disk.clone(), content, HashMap::from([("tern".to_string(), ShipSpec::tern()), ("pick".to_string(), tl_sim::cabin::ship_spec("pick").unwrap().clone())]), now).unwrap()
}
fn open(disk: &MemoryStorage) -> G {
    let mut g = shut(disk, 1_000);
    g.market = Some(tl_market::MarketSpec::standard());
    g.turn_on(Preview::Trade).unwrap();
    g
}
/// On the open floor of the landing yard at Vantry.
fn stand() -> Pose {
    Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(18.0, 0.0, 10.0), rot: DQuat::IDENTITY }
}
fn join(g: &mut G, who: AccountId, at: Pose) -> EntityId {
    let id = g.join(who, "Ann").unwrap();
    g.move_person(who, at);
    g.step(|_, _| Control::None);
    id
}
/// A seam `ahead` metres in front of where Ann stands, at the height of her eyes, facing her.
fn seam(g: &mut G, ahead: f64) {
    let at = stand();
    let face = Pose { pos: at.pos + at.rot * DVec3::new(0.0, 1.6, -ahead), rot: at.rot * DQuat::from_rotation_y(std::f64::consts::PI), ..at };
    let place = g.building_named("vantry").unwrap();
    g.mining().unwrap().add(place, "seam_test", face);
}
/// Holds a tool to the rock for this long. Returns what Ann was told of the seam.
fn work(g: &mut G, tool: ToolHead, on: bool, seconds: f64) -> Vec<SeamState> {
    let mut told = Vec::new();
    for _ in 0..(seconds * 30.0) as u32 {
        g.step(|who, _| if who == ANN { Control::Foot(FootInput { tool: Some(tool), trigger: on, ..Default::default() }) } else { Control::None });
        told.extend(seen(g, ANN));
    }
    told
}
fn seen(g: &mut G, who: AccountId) -> Vec<SeamState> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == who);
    mine.filter_map(|(_, m)| match m {
        ToClient::Event(GameEvent::Seam { point, state, .. }) if point == "seam_test" => Some(state),
        _ => None,
    })
    .collect()
}
/// Lampstone crates and where the books say they are.
fn dug(g: &G, who: AccountId) -> Vec<Place> {
    let ore = |i: tl_core::ItemId| matches!(g.jobs().item(i).map(|i| &i.kind), Some(ItemKind::Crate { good, .. }) if good == "lampstone");
    g.jobs().ledger().items().filter(|(i, h)| h.owner == who && ore(*i)).map(|(_, h)| h.place.clone()).collect()
}
/// Tests the rock, warms it till it glows and drills it.
fn crack(g: &mut G) {
    work(g, ToolHead::Drill, true, 2.2);
    work(g, ToolHead::Cutter, true, 7.0);
    work(g, ToolHead::Drill, true, 1.7);
}

#[test]
fn a_seam_is_tested_warmed_and_cracked_into_a_crate_of_your_own() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, stand());
    seam(&mut g, 2.0);
    let told = work(&mut g, ToolHead::Drill, true, 2.2);
    assert_eq!(told.last().unwrap().tested.as_deref(), Some("lampstone"));
    let told = work(&mut g, ToolHead::Cutter, true, 7.0);
    assert!((0.65..0.9).contains(&told.last().unwrap().heat), "{told:?}");
    assert!(told.len() < 60, "{} messages in seven seconds", told.len());
    assert_eq!(dug(&g, ANN), []);
    let told = work(&mut g, ToolHead::Drill, true, 1.7);
    assert!(told.last().unwrap().gone);
    // Landed at the port, so the shop can buy it as it lies.
    assert_eq!(dug(&g, ANN), [Place::Site("vantry.pad".into())]);
    // On the floor between her and the rock, where she can pick it up.
    let (id, at) = g.crates().crates().map(|(id, c)| (id, c.pose)).find(|(_, p)| p.frame == stand().frame && p.pos.distance(stand().pos) < 2.0).expect("a crate on the floor");
    assert!(at.pos.y.abs() < 0.1, "{at:?}");
    // Nothing more comes of it, however long she works.
    crack(&mut g);
    assert_eq!(dug(&g, ANN).len(), 1);
    g.request(ANN, tl_core::TxId(7), Action::PickUp { item: id }).unwrap();
    assert_eq!(dug(&g, ANN), [Place::Hands(ANN)]);

    // Killed without a last save: one crate, and the seam is still spent until its time.
    drop(g);
    let saved = tl_ledger::Ledger::open(disk.clone()).unwrap().audit();
    assert!(saved.is_ok(), "{saved:?}");
    let g = open(&disk);
    assert_eq!(dug(&g, ANN).len(), 1);
}

#[test]
fn too_much_heat_shatters_it_and_nothing_is_left() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, stand());
    seam(&mut g, 2.0);
    let told = work(&mut g, ToolHead::Cutter, true, 12.0);
    assert!(told.last().unwrap().gone);
    crack(&mut g);
    assert_eq!(dug(&g, ANN), []);
    // It grows back.
    g.set_now(1_000 + 1_300);
    let told = work(&mut g, ToolHead::Drill, false, 0.5);
    assert!(!told.last().unwrap().gone);
    crack(&mut g);
    assert_eq!(dug(&g, ANN).len(), 1);
}

#[test]
fn it_takes_a_working_tool_pointed_from_close_by() {
    let far = |ahead: f64, on: bool, tool: ToolHead| {
        let mut g = open(&MemoryStorage::new());
        join(&mut g, ANN, stand());
        seam(&mut g, ahead);
        work(&mut g, tool, on, 2.5)
    };
    let untouched = |told: Vec<SeamState>| told.iter().all(|s| *s == SeamState::default());
    assert!(untouched(far(4.0, true, ToolHead::Drill)));
    assert!(untouched(far(-2.0, true, ToolHead::Drill)));
    assert!(untouched(far(2.0, false, ToolHead::Drill)));
    assert!(untouched(far(2.0, true, ToolHead::Scan)));
    assert!(far(2.0, true, ToolHead::Drill).last().unwrap().tested.is_some());
}

#[test]
fn others_see_the_tool_and_the_glow() {
    let mut g = open(&MemoryStorage::new());
    let ann = join(&mut g, ANN, stand());
    let beside = Pose { pos: stand().pos + DVec3::new(2.0, 0.0, 0.0), ..stand() };
    join(&mut g, BOB, beside);
    seam(&mut g, 2.0);
    let input = FootInput { tool: Some(ToolHead::Cutter), trigger: true, ..Default::default() };
    for _ in 0..90 {
        g.step(|who, _| if who == ANN { Control::Foot(input) } else { Control::None });
    }
    assert!(seen(&mut g, BOB).last().unwrap().heat > 0.2);
    let snap = g.snapshot(BOB).unwrap().0;
    let state = snap.entities.iter().find(|e| e.id == ann).unwrap();
    assert!(format!("{state:?}").contains("tool: Some(Cutter), tool_on: true"), "{state:?}");
}

#[test]
fn switched_off_a_tool_works_no_rock() {
    let mut g = shut(&MemoryStorage::new(), 1_000);
    let ann = join(&mut g, ANN, stand());
    assert!(g.mining().is_none());
    assert!(work(&mut g, ToolHead::Cutter, true, 1.0).is_empty());
    // The hand tool itself is there from the first day.
    let snap = g.snapshot(ANN).unwrap().0;
    let me = snap.entities.iter().find(|e| e.id == ann);
    assert!(format!("{me:?}").contains("Cutter"));
}

/// Every seam in the cutting at Vantry can be worked by somebody standing at it, and its crate lands
/// where they can lift it.
#[test]
fn the_real_seams_can_be_worked_and_their_crates_lifted() {
    let b = tl_sim::scene().iter().find(|b| b.name == "vantry").unwrap();
    let seams: Vec<_> = b.place.points.iter().filter(|p| p.kind == "seam").collect();
    assert_eq!(seams.len(), 10);
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, stand());
    for (n, p) in seams.into_iter().enumerate() {
        let face = b.out(p.at, DQuat::from_rotation_y(p.yaw.to_radians()));
        let out = face.rot * DVec3::NEG_Z;
        let feet = Pose { pos: face.pos + out * 1.7 - DVec3::Y, rot: DQuat::IDENTITY, ..face };
        g.move_person(ANN, feet);
        // The yaw is counted from north, as the server tells the client when it puts someone down.
        let input = |tool, trigger| FootInput { tool: Some(tool), trigger, yaw: p.yaw.to_radians() + std::f64::consts::PI, pitch: -(0.6f64 / 1.7).atan(), ..Default::default() };
        for (tool, seconds) in [(ToolHead::Drill, 2.2), (ToolHead::Cutter, 7.0), (ToolHead::Drill, 1.7)] {
            for _ in 0..(seconds * 30.0) as u32 {
                g.step(|_, _| Control::Foot(input(tool, true)));
            }
        }
        assert_eq!(dug(&g, ANN), vec![Place::Loose; n + 1], "{}", p.name);
        let near = g.crates().crates().map(|(id, c)| (id, c.pose)).filter(|(_, at)| at.frame == face.frame).min_by(|a, b| a.1.pos.distance(feet.pos).total_cmp(&b.1.pos.distance(feet.pos)));
        let (item, at) = near.unwrap();
        assert!(at.pos.y.abs() < 0.2, "{} left its crate at {at:?}", p.name);
        g.request(ANN, tl_core::TxId(rand::random()), Action::PickUp { item }).unwrap_or_else(|e| panic!("{}: {e:?}", p.name));
        let pose = Pose { pos: feet.pos + out * 1.2, rot: DQuat::from_rotation_y(p.yaw.to_radians()), ..feet };
        g.request(ANN, tl_core::TxId(rand::random()), Action::Place { pose, strap: false }).unwrap_or_else(|e| panic!("{}: {e:?}", p.name));
    }
}

/// The first mining job, from the board to the pay.
#[test]
fn three_crates_dug_and_sold_earn_the_job_its_pay() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, stand());
    let offer = g.jobs().offers(ANN).into_iter().find(|o| o.def == "mining_first_glow").unwrap().id;
    g.request(ANN, tl_core::TxId(1), Action::AcceptJob { offer }).unwrap();
    dig_and_sell(g, 2);
}

/// The same work on somebody's first day, in the Pick.
#[test]
fn a_new_miner_is_paid_for_their_first_lampstone() {
    let mut g = open(&MemoryStorage::new());
    g.start = tl_server::game::Start::Hall;
    join(&mut g, ANN, stand());
    g.request(ANN, tl_core::TxId(1), Action::Begin { start: "miner".into() }).unwrap();
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    g.tell_jobs(tl_jobs::Fact::Landed { ship, station: "vantry" });
    dig_and_sell(g, 9);
}

fn dig_and_sell(mut g: G, stage: u8) {
    let (offer, def) = g.jobs().jobs_of(ANN).next().map(|j| (j.id, j.def.clone())).unwrap();
    for n in 0..3u64 {
        seam(&mut g, 2.0);
        crack(&mut g);
        assert_eq!(dug(&g, ANN).len() as u64, n + 1);
    }
    assert_eq!(g.jobs().job(offer).unwrap().stage, stage);
    let before = g.jobs().ledger().credits(ANN);
    let ore = |i: tl_core::ItemId| matches!(g.jobs().item(i).map(|i| &i.kind), Some(ItemKind::Crate { good, .. }) if good == "lampstone");
    let items: Vec<_> = g.jobs().ledger().items().filter(|(i, h)| h.owner == ANN && ore(*i)).map(|(i, _)| i).collect();
    g.request(ANN, tl_core::TxId(2), Action::Deal(tl_core::deal::DealAsk::Sell { items, at_least: 0 })).unwrap();
    assert_eq!(dug(&g, ANN), []);
    assert_eq!(g.jobs().jobs_of(ANN).count(), 0);
    let pay = g.jobs().content().jobs[&def].pay;
    let gain = g.jobs().ledger().credits(ANN) - before;
    assert!(gain > pay && gain < pay + 1_000, "{gain}");
}

/// Mining jobs held together used to be paid for the same seams, at nearly 2,000 credits a minute.
#[test]
fn a_seam_counts_for_one_job_only() {
    let disk = MemoryStorage::new();
    let content = open(&MemoryStorage::new()).jobs().content().clone();
    let mut j = tl_jobs::Jobs::open(tl_ledger::Ledger::open(disk.clone()).unwrap(), content).unwrap();
    j.offer_trials(true);
    j.new_player(ANN).unwrap();
    let mut n = 0;
    let mut ctx = || {
        n += 1;
        tl_jobs::Ctx::new(tl_core::TxId(n), 1_000)
    };
    // The others are offered once this one is done.
    let first = j.offers(ANN).into_iter().find(|o| o.def == "mining_first_glow").unwrap().id;
    j.accept(ctx(), ANN, first, 1, &[]).unwrap();
    for (verb, n) in [(tl_jobs::Verb::Sample, 1), (tl_jobs::Verb::Crack, 3), (tl_jobs::Verb::Sell, 450)] {
        j.did(ctx(), ANN, Some(first), verb, "lampstone", n).unwrap();
    }
    for def in ["mining_clean_breaks", "mining_rock_to_glass"] {
        let offer = j.offers(ANN).into_iter().find(|o| o.def == def).unwrap().id;
        j.accept(ctx(), ANN, offer, 1, &[]).unwrap();
        // All the tests the first one asks for. Both now wait for cracks.
        j.did(ctx(), ANN, Some(offer), tl_jobs::Verb::Sample, "lampstone", 6).unwrap();
    }
    drop(j);
    let mut g = open(&disk);
    join(&mut g, ANN, stand());
    assert_eq!(g.jobs().jobs_of(ANN).count(), 2);
    seam(&mut g, 2.0);
    crack(&mut g);
    assert_eq!(g.jobs().jobs_of(ANN).map(|j| j.count()).sum::<u32>(), 1);
}
