//! The world without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, ship::PilotInput, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, PILOT};
use tl_sim::Own;
use tl_world::body;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

fn open(disk: &MemoryStorage) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap()
}

fn events(game: &mut Game<MemoryStorage>, who: AccountId) -> Vec<ToClient> {
    game.take_out().into_iter().filter(|(a, _)| *a == who).map(|(_, m)| m).collect()
}

fn ship_of(game: &Game<MemoryStorage>, who: AccountId) -> tl_core::ItemId {
    game.jobs().player(who).unwrap().first_ship
}

fn ask(game: &mut Game<MemoryStorage>, who: AccountId, action: Action) -> Result<(), Refusal> {
    game.request(who, TxId(rand::random()), action)
}

fn fly(game: &mut Game<MemoryStorage>, ticks: u32, p: PilotInput) {
    for _ in 0..ticks {
        game.step(|_, _| Control::Pilot(p));
    }
}

#[test]
fn a_new_player_wakes_at_the_controls_of_their_own_ship() {
    let mut game = open(&MemoryStorage::new());
    let me = game.join(ANN, "Ann").unwrap();
    let told = events(&mut game, ANN);
    assert!(matches!(told[0], ToClient::Welcome { you, .. } if you == me));
    let ship = told.iter().find_map(|m| match m {
        ToClient::Spawn { id, item: Some(i), kind: EntityKind::Ship { model }, .. } if *i == ship_of(&game, ANN) && model == "tern" => Some(*id),
        _ => None,
    });
    let ship = ship.expect("told about the ship");
    assert!(told.contains(&ToClient::Event(GameEvent::Seated { who: me, ship, seat: PILOT.into() })));
    assert!(told.iter().any(|m| matches!(m, ToClient::Event(GameEvent::Jobs { offers, .. }) if !offers.is_empty())));

    fly(&mut game, 30, PilotInput { throttle: 1.0, ..Default::default() });
    let (snap, own) = game.snapshot(ANN).unwrap();
    let Some(Own::Ship { id, state }) = own else { panic!("no exact state") };
    assert_eq!(id, ship);
    assert!(state.vel.linear.length() > 1.0);
    assert!(snap.own_ship.unwrap().fuel > 0.0);
    assert!(snap.entities.iter().any(|e| e.id == me) && snap.entities.iter().any(|e| e.id == ship));
}

#[test]
fn players_only_hear_of_what_is_near_and_cannot_take_each_others_ships() {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    let bob = game.join(BOB, "Bob").unwrap();
    let (ann_ship, bob_ship) = (ship_of(&game, ANN), ship_of(&game, BOB));
    let ann_ship_id = game.ship(ann_ship).unwrap().0;
    let bob_ship_id = game.ship(bob_ship).unwrap().0;
    assert!(game.ship(ann_ship).unwrap().1.pose.pos.distance(game.ship(bob_ship).unwrap().1.pose.pos) > 30.0, "ships start apart");
    fly(&mut game, 10, PilotInput::default());
    let sees = |g: &Game<MemoryStorage>, id: EntityId| g.snapshot(ANN).unwrap().0.entities.iter().any(|e| e.id == id);
    assert!(sees(&game, bob) && sees(&game, bob_ship_id));

    ask(&mut game, BOB, Action::LeaveSeat).unwrap();
    assert_eq!(ask(&mut game, BOB, Action::Interact { target: ann_ship_id, point: PILOT.into() }), Err(Refusal::TooFar));

    let far = game.ship_mut(bob_ship).unwrap();
    far.pose = Pose { frame: FrameId::System, pos: DVec3::new(1.0e8, 0.0, 0.0), rot: DQuat::IDENTITY };
    events(&mut game, ANN);
    fly(&mut game, 10, PilotInput::default());
    let told = events(&mut game, ANN);
    for id in [bob, bob_ship_id] {
        assert!(told.contains(&ToClient::Despawn { id }));
    }
    for _ in 0..40 {
        fly(&mut game, 1, PilotInput::default());
        assert!(!sees(&game, bob) && !sees(&game, bob_ship_id));
    }
}

#[test]
fn a_crash_keeps_ships_money_and_time() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    let item = ship_of(&game, ANN);
    fly(&mut game, 330, PilotInput { throttle: 1.0, ..Default::default() });
    // Saved at tick 300; the rest is lost with the crash.
    let money = game.jobs().ledger().credits(ANN);
    drop(game);
    let mut game = open(&disk);
    assert_eq!(game.tick().0, 300);
    assert_eq!(game.jobs().ledger().credits(ANN), money);
    let state = game.ship(item).unwrap().1.clone();
    assert!(state.vel.linear.length() > 10.0, "still moving");
    assert!(state.fuel < ShipSpec::tern().fuel_capacity);
    game.join(ANN, "Ann").unwrap();
    assert_eq!(ship_of(&game, ANN), item, "no second free ship");
    assert_eq!(game.jobs().ledger().items().filter(|(i, _)| *i == item).count(), 1);
}

#[test]
fn dropping_out_keeps_your_body_and_letting_go_stops_the_engines() {
    let mut game = open(&MemoryStorage::new());
    let me = game.join(ANN, "Ann").unwrap();
    fly(&mut game, 60, PilotInput { throttle: 1.0, ..Default::default() });
    game.leave(ANN);
    game.take_out();
    fly(&mut game, 60, PilotInput { throttle: 1.0, ..Default::default() });
    assert!(game.take_out().is_empty(), "nothing is sent to someone who is not there");
    let item = ship_of(&game, ANN);
    assert_eq!(game.ship(item).unwrap().1.visible.throttle, 0.0);
    assert_eq!(game.join(ANN, "Ann").unwrap(), me);
    assert!(matches!(events(&mut game, ANN)[0], ToClient::Welcome { .. }));

    game.leave(ANN);
    fly(&mut game, 5 * 60 * 30 + 2, PilotInput::default());
    assert!(!game.has(ANN));
    assert!(game.ship(item).is_some(), "the ship stays");
}

/// Sets a ship just above a Vantry pad and lets it down on its lift engines.
fn land_at_vantry(cleared: bool) -> (Game<MemoryStorage>, Vec<ToClient>, i64) {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    let before = game.jobs().ledger().credits(ANN);
    let item = ship_of(&game, ANN);
    let down = PilotInput { translate: DVec3::NEG_Y * 0.4, lift_engines: true, gear_down: true, mode: tl_core::ship::FlightMode::Air, ..Default::default() };
    let above = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::Y * 30.0, rot: DQuat::IDENTITY };
    let (above, _) = game.world.change_frame(&above, &Default::default(), FrameId::Body(body::ORU), game.tick()).unwrap();
    let s = game.ship_mut(item).unwrap();
    s.pose = above;
    s.vel = Default::default();
    s.visible.mode = down.mode;
    s.visible.panels = 0.0;
    if cleared {
        ask(&mut game, ANN, Action::HailTower { station: body::VANTRY }).unwrap();
        assert!(game.ship(item).unwrap().1.landing.is_some());
        // Dropping out on the way down must not lose the pad.
        game.leave(ANN);
        game.take_out();
        game.join(ANN, "Ann").unwrap();
        let again = |m: &ToClient| matches!(m, ToClient::Event(GameEvent::Tower { station: body::VANTRY, line: TowerLine::Cleared { .. } }));
        assert!(events(&mut game, ANN).iter().any(again));
    }
    for _ in 0..60 {
        fly(&mut game, 30, down);
        if game.ship(item).unwrap().1.on_ground() {
            break;
        }
    }
    let s = game.ship(item).unwrap().1;
    assert!(s.on_ground(), "still up at {} moving {}", s.pose.pos, s.vel.linear);
    let told = events(&mut game, ANN);
    (game, told, before)
}

#[test]
fn landing_is_noticed_and_only_the_uncleared_are_fined() {
    let landed = ToClient::Event(GameEvent::Tower { station: body::VANTRY, line: TowerLine::Landed });
    let (game, told, before) = land_at_vantry(true);
    assert!(told.contains(&landed), "{told:?}");
    assert_eq!(game.jobs().ledger().credits(ANN), before);
    let holder = game.jobs().ledger().holder(ship_of(&game, ANN)).unwrap();
    assert_eq!(holder.place, tl_ledger::Place::Site("vantry.pad".into()));

    let (game, told, before) = land_at_vantry(false);
    assert!(told.contains(&landed));
    assert_eq!(game.jobs().ledger().credits(ANN), before - game.jobs().content().new_player.landing_fine);
}
