//! The Wick drive in the running world, which is off unless switched on.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{
    msg::*,
    ship::{FlightMode, PilotInput},
    AccountId, EntityId, FrameId, Pose, Tick, TxId,
};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::Game, preview::Preview};
use tl_sim::Own;
use tl_world::{body, Environment, World};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const CAT: AccountId = AccountId(1002);

fn open(disk: &MemoryStorage, wicks: bool) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = tl_server::game::Start::Seat;
    if wicks {
        game.turn_on(Preview::Wick).unwrap();
    }
    game
}

fn ship_of(game: &Game<MemoryStorage>, who: AccountId) -> tl_core::ItemId {
    game.jobs().player(who).unwrap().first_ship
}

fn id_of(game: &Game<MemoryStorage>, who: AccountId) -> EntityId {
    game.ship(ship_of(game, who)).unwrap().0
}

fn ask(game: &mut Game<MemoryStorage>, who: AccountId, action: Action) -> Result<(), Refusal> {
    game.request(who, TxId(rand::random()), action)
}

/// Puts someone's ship this far from the middle of a body, at rest in open space.
fn put(game: &mut Game<MemoryStorage>, who: AccountId, near: u16, off: DVec3) {
    let pos = World::tamber().body_pose(near, game.tick()).pos + off;
    let item = ship_of(game, who);
    let s = game.ship_mut(item).unwrap();
    s.pose = Pose { frame: FrameId::System, pos, rot: DQuat::IDENTITY };
    s.vel = Default::default();
}

fn go() -> PilotInput {
    PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() }
}

/// Ann flies, the others sit still.
fn fly(game: &mut Game<MemoryStorage>, seconds: u32) -> Vec<(AccountId, ToClient)> {
    let mut told = Vec::new();
    for _ in 0..seconds * 30 {
        game.step(|who, _| Control::Pilot(if who == ANN { go() } else { PilotInput::default() }));
        told.extend(game.take_out());
    }
    told
}

fn crossed(told: &[(AccountId, ToClient)], who: AccountId, ship: EntityId) -> usize {
    let news = ToClient::Event(GameEvent::Wick { ship, news: WickNews::Crossed });
    told.iter().filter(|(a, m)| *a == who && *m == news).count()
}

fn embers(told: &[(AccountId, ToClient)], who: AccountId) -> Vec<(EntityId, Pose, f32, f32)> {
    let one = |(a, m): &(AccountId, ToClient)| match m {
        ToClient::Spawn { id, kind: EntityKind::Ember { life, left }, pose, .. } if *a == who => Some((*id, *pose, *life, *left)),
        _ => None,
    };
    told.iter().filter_map(one).collect()
}

/// Flies until Ann's ship crosses.
fn until_crossed(game: &mut Game<MemoryStorage>) -> Vec<(AccountId, ToClient)> {
    let (ship, mut told) = (id_of(game, ANN), Vec::new());
    for _ in 0..200 {
        told.extend(fly(game, 1));
        if crossed(&told, ANN, ship) > 0 {
            return told;
        }
    }
    panic!("never crossed");
}

#[test]
fn without_the_switch_there_is_no_drive() {
    let mut game = open(&MemoryStorage::new(), false);
    game.join(ANN, "Ann").unwrap();
    put(&mut game, ANN, body::CORRIN, DVec3::Z * 12_000.0);
    assert_eq!(ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }), Err(Refusal::Invalid));
    fly(&mut game, 1);
    assert!(matches!(game.own_view(ANN).unwrap().1, Some(Own::Ship { wick: None, .. })));
}

#[test]
fn a_crossing_is_seen_from_both_ends_and_its_ember_can_be_read() {
    let mut game = open(&MemoryStorage::new(), true);
    for (who, name) in [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat")] {
        game.join(who, name).unwrap();
    }
    let ann = id_of(&game, ANN);
    put(&mut game, ANN, body::CORRIN, DVec3::Z * 12_000.0);
    put(&mut game, BOB, body::CORRIN, DVec3::Z * 32_000.0);
    fly(&mut game, 1);
    let from = game.ship(ship_of(&game, ANN)).unwrap().1.pose.pos;
    ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();

    // Bob sees the lamps go out while it warms.
    let mut dimmest = 0.0f32;
    let mut told = Vec::new();
    while crossed(&told, ANN, ann) == 0 {
        told.extend(fly(&mut game, 1));
        let seen = game.sight().state(ann).and_then(|e| e.ship).unwrap();
        dimmest = dimmest.max(seen.dimmed);
        assert!(told.len() < 100_000 && game.tick() < Tick(30 * 300), "never crossed");
    }
    told.extend(fly(&mut game, 1));
    assert!(dimmest > 0.9, "{dimmest}");
    assert_eq!(crossed(&told, BOB, ann), 1);
    assert!(told.iter().any(|(a, m)| *a == BOB && matches!(m, ToClient::Despawn { id, .. } if *id == ann)));
    let far = game.ship(ship_of(&game, ANN)).unwrap().1.pose.pos.distance(from);
    assert!(far > 1_000_000.0, "{far}");

    // The ember is where the ship was. Bob, far off, sees it but cannot read it.
    let glow = embers(&told, BOB);
    assert_eq!(glow.len(), 1);
    let (ember, pose, life, left) = glow[0];
    let off = pose.pos.distance(from);
    assert!(off < 20_000.0 && life == 120.0 && left > 117.0, "{off} {life} {left}");
    let read = |told: &[(AccountId, ToClient)]| told.iter().filter(|(_, m)| matches!(m, ToClient::Event(GameEvent::EmberRead { .. }))).cloned().collect::<Vec<_>>();
    assert!(read(&told).is_empty());

    // Up close he is told where it leads, once.
    let item = ship_of(&game, BOB);
    game.ship_mut(item).unwrap().pose.pos = pose.pos + DVec3::X * 3_000.0;
    let told = fly(&mut game, 5);
    assert_eq!(read(&told), [(BOB, ToClient::Event(GameEvent::EmberRead { ember, to: body::ORU }))]);

    // And then it is out.
    let told = fly(&mut game, 125);
    assert!(told.iter().any(|(a, m)| *a == BOB && matches!(m, ToClient::Despawn { id, .. } if *id == ember)));
    // Someone who comes later finds nothing.
    put(&mut game, CAT, body::CORRIN, DVec3::Z * 13_000.0);
    assert!(embers(&fly(&mut game, 2), CAT).is_empty());
}

#[test]
fn whoever_is_waiting_at_the_far_end_sees_it_arrive() {
    let mut game = open(&MemoryStorage::new(), true);
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    let ann = id_of(&game, ANN);
    put(&mut game, ANN, body::CORRIN, DVec3::Z * 12_000.0);
    ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
    let (end, item) = (game.wicks_mut().unwrap().get(ann).unwrap().wick.crossing.unwrap().to, ship_of(&game, BOB));
    let b = game.ship_mut(item).unwrap();
    (b.pose, b.vel) = (Pose { frame: FrameId::System, pos: end + DVec3::Y * 5_000.0, rot: DQuat::IDENTITY }, Default::default());
    let mut told = until_crossed(&mut game);
    told.extend(fly(&mut game, 2));
    assert_eq!(crossed(&told, BOB, ann), 1);
    let spawn = told.iter().position(|(a, m)| *a == BOB && matches!(m, ToClient::Spawn { id, .. } if *id == ann)).expect("sees it");
    let news = told.iter().position(|(a, m)| *a == BOB && matches!(m, ToClient::Event(GameEvent::Wick { .. }))).unwrap();
    assert!(spawn < news, "the ship first, then the news of it");
}

#[test]
fn bad_requests_change_nothing_and_only_one_course_stands() {
    let mut game = open(&MemoryStorage::new(), true);
    game.join(ANN, "Ann").unwrap();
    let ann = id_of(&game, ANN);
    put(&mut game, ANN, body::CORRIN, DVec3::Z * 12_000.0);
    let plot = |g: &mut Game<MemoryStorage>, to| ask(g, ANN, Action::PlotWick { to });
    for to in [body::CORRIN, body::TAMBER, u16::MAX] {
        assert_eq!(plot(&mut game, Some(to)), Err(Refusal::Invalid), "{to}");
    }
    let crossing = |g: &mut Game<MemoryStorage>| g.wicks_mut().unwrap().get(ann).unwrap().wick.crossing.is_some();
    assert!(!crossing(&mut game));
    plot(&mut game, Some(body::ORU)).unwrap();
    assert!(crossing(&mut game));
    ask(&mut game, ANN, Action::PlotBurn { to: Some(body::VANTRY) }).unwrap();
    assert!(!crossing(&mut game));
    plot(&mut game, Some(body::ORU)).unwrap();
    let item = ship_of(&game, ANN);
    assert!(game.ship(item).unwrap().1.burn.is_none());
    ask(&mut game, ANN, Action::PlotBurn { to: None }).unwrap();
    assert!(!crossing(&mut game));
    // An empty rack.
    game.wicks_mut().unwrap().get_mut(ann).unwrap().wick.glass = 0.1;
    assert_eq!(plot(&mut game, Some(body::ORU)), Err(Refusal::NotAllowed));
    // The same request twice is one request.
    game.wicks_mut().unwrap().landed(ann);
    let tx = TxId(77);
    game.request(ANN, tx, Action::PlotWick { to: Some(body::ORU) }).unwrap();
    game.request(ANN, tx, Action::PlotWick { to: Some(body::ORU) }).unwrap();
    // Not from outside the pilot's seat.
    ask(&mut game, ANN, Action::LeaveSeat).unwrap();
    assert_eq!(plot(&mut game, None), Err(Refusal::NotAllowed));
}

#[test]
fn glass_burned_stays_burned_after_a_kill() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk, true);
    game.join(ANN, "Ann").unwrap();
    let ann = id_of(&game, ANN);
    let full = game.wicks_mut().unwrap().get(ann).unwrap().wick.glass;
    put(&mut game, ANN, body::CORRIN, DVec3::Z * 12_000.0);
    ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
    until_crossed(&mut game);
    let left = game.wicks_mut().unwrap().get(ann).unwrap().wick;
    assert!(left.glass < full - 10.0 && left.rest > 30.0);
    game.save();
    drop(game);

    let mut game = open(&disk, true);
    game.join(ANN, "Ann").unwrap();
    let ann = id_of(&game, ANN);
    let now = game.wicks_mut().unwrap().get(ann).unwrap().wick;
    assert!((now.glass - left.glass).abs() < 1e-6 && (now.rest - left.rest).abs() < 1.0, "{now:?}");
}

#[test]
fn a_kill_while_warming_leaves_the_ship_where_it_was() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk, true);
    game.join(ANN, "Ann").unwrap();
    let ann = id_of(&game, ANN);
    put(&mut game, ANN, body::CORRIN, DVec3::Z * 12_000.0);
    ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
    fly(&mut game, 45);
    let warmed = |g: &mut Game<MemoryStorage>, id| g.wicks_mut().unwrap().get(id).unwrap().wick.crossing.map(|c| c.warmed);
    assert!(warmed(&mut game, ann).unwrap() > 0.7);
    game.save();
    let at = game.ship(ship_of(&game, ANN)).unwrap().1.pose;
    drop(game);

    let mut game = open(&disk, true);
    game.join(ANN, "Ann").unwrap();
    let ann = id_of(&game, ANN);
    let pose = game.ship(ship_of(&game, ANN)).unwrap().1.pose;
    assert!(pose.frame == at.frame && pose.pos.distance(at.pos) < 1.0, "{pose:?}");
    assert_eq!(warmed(&mut game, ann), None, "it has to be plotted again");
    // And it can be.
    ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
    until_crossed(&mut game);
}

#[test]
fn a_ship_just_across_can_be_landed_by_its_autopilot() {
    let mut game = open(&MemoryStorage::new(), true);
    game.join(ANN, "Ann").unwrap();
    put(&mut game, ANN, body::CORRIN, DVec3::Z * 12_000.0);
    fly(&mut game, 1);
    ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
    // The pilot calls ahead, which must not put the wick out.
    ask(&mut game, ANN, Action::HailTower { station: body::VANTRY }).unwrap();
    until_crossed(&mut game);
    let land = PilotInput { assists: tl_core::ship::Assists { autoland: true, ..Default::default() }, ..Default::default() };
    let ship = ship_of(&game, ANN);
    for s in 1..=1_500 {
        for _ in 0..30 {
            game.step(|_, _| Control::Pilot(land));
            game.take_out();
        }
        let state = game.ship(ship).unwrap().1;
        if state.on_ground() {
            println!("down after {s} s, hull {}", state.hull);
            assert!(state.hull > 0.999 && s < 500);
            return;
        }
    }
    panic!("still up: {:?}", game.ship(ship).unwrap().1.pose);
}
