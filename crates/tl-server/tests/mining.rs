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
    Game::open(disk.clone(), content, HashMap::from([("tern".to_string(), ShipSpec::tern())]), now).unwrap()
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
    let place = g.building("vantry").unwrap();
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
    assert_eq!(dug(&g, ANN), [Place::Loose]);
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
        g.step(|who, _| if who == ANN { Control::Foot(input.clone()) } else { Control::None });
    }
    assert!(seen(&mut g, BOB).last().unwrap().heat > 0.2);
    let snap = g.snapshot(BOB).unwrap().0;
    let state = snap.entities.iter().find(|e| e.id == ann).unwrap();
    assert!(format!("{state:?}").contains("tool: Some(Cutter), tool_on: true"), "{state:?}");
}

#[test]
fn switched_off_nobody_holds_a_tool() {
    let mut g = shut(&MemoryStorage::new(), 1_000);
    let ann = join(&mut g, ANN, stand());
    assert!(g.mining().is_none());
    work(&mut g, ToolHead::Cutter, true, 1.0);
    let snap = g.snapshot(ANN).unwrap().0;
    let me = snap.entities.iter().find(|e| e.id == ann);
    assert!(!format!("{me:?}").contains("Cutter"));
}
