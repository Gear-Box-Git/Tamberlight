//! The world without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, ship::PilotInput, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, Start, PILOT};
use tl_sim::{cabin::{cabin, CabinDoors}, people_agree, step_person, Aboard, AllDoors, Around, Own};
use tl_world::body;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

fn open(disk: &MemoryStorage) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat; // most of these fly at once
    game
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

/// Moves someone's ship out of its hangar, into the open.
fn launch(game: &mut Game<MemoryStorage>, who: AccountId) {
    let item = ship_of(game, who);
    game.ship_mut(item).unwrap().pose.pos = DVec3::new(0.0, 60.0, -7_000.0);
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
    let homes = told.iter().filter(|m| matches!(m, ToClient::Spawn { kind: EntityKind::Place { name }, .. } if name == "corrin_hangar"));
    assert_eq!(homes.count(), 8);
    launch(&mut game, ANN);
    assert!(told.contains(&ToClient::Event(GameEvent::Seated { who: me, ship, seat: PILOT.into() })));
    assert!(told.iter().any(|m| matches!(m, ToClient::Event(GameEvent::Jobs { offers, .. }) if !offers.is_empty())));

    fly(&mut game, 30, PilotInput { throttle: 1.0, ..Default::default() });
    let (snap, own) = game.snapshot(ANN).unwrap();
    let Some(Own::Ship { id, state, wick: None }) = own else { panic!("no exact state") };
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
    launch(&mut game, ANN);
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

    // Leaving on purpose frees the place within seconds, but not at once.
    game.join(ANN, "Ann").unwrap();
    game.quit(ANN);
    fly(&mut game, 30, PilotInput::default());
    assert!(game.has(ANN));
    fly(&mut game, 5 * 30, PilotInput::default());
    assert!(!game.has(ANN));
}

/// Sets a ship just above a Vantry pad and lets it down on its lift engines.
fn land_at_vantry(cleared: bool) -> (Game<MemoryStorage>, Vec<ToClient>, i64) {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    let before = game.jobs().ledger().credits(ANN);
    come_down(&mut game, cleared);
    let told = events(&mut game, ANN);
    (game, told, before)
}

fn come_down(game: &mut Game<MemoryStorage>, cleared: bool) {
    come_down_by(game, cleared, DVec3::ZERO);
}

/// The same, this far beside the pad.
fn come_down_by(game: &mut Game<MemoryStorage>, cleared: bool, aside: DVec3) {
    let item = ship_of(game, ANN);
    let down = PilotInput { translate: DVec3::NEG_Y * 0.4, lift_engines: true, gear_down: true, mode: tl_core::ship::FlightMode::Air, ..Default::default() };
    let above = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::Y * 30.0, rot: DQuat::IDENTITY };
    let (above, _) = game.world.change_frame(&above, &Default::default(), FrameId::Body(body::ORU), game.tick()).unwrap();
    let s = game.ship_mut(item).unwrap();
    s.pose = Pose { pos: above.pos + aside, ..above };
    s.vel = Default::default();
    s.visible.mode = down.mode;
    s.visible.panels = 0.0;
    if cleared {
        ask(game, ANN, Action::HailTower { station: body::VANTRY }).unwrap();
        assert!(game.ship(item).unwrap().1.landing.is_some());
        // Dropping out on the way down must not lose the pad.
        game.leave(ANN);
        game.take_out();
        game.join(ANN, "Ann").unwrap();
        let again = |m: &ToClient| matches!(m, ToClient::Event(GameEvent::Tower { station: body::VANTRY, line: TowerLine::Cleared { .. } }));
        assert!(events(game, ANN).iter().any(again));
    }
    for _ in 0..60 {
        fly(game, 30, down);
        if game.ship(item).unwrap().1.on_ground() {
            break;
        }
    }
    let s = game.ship(item).unwrap().1;
    assert!(s.on_ground(), "still up at {} moving {}", s.pose.pos, s.vel.linear);
}

#[test]
fn a_ship_that_slides_on_to_its_pad_has_landed() {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    let item = ship_of(&game, ANN);
    come_down(&mut game, true);
    // As if the legs had met the floor 30 m short of the pad and she had slid from there.
    let pad = game.ship(item).unwrap().1.pose;
    let away = pad.rot * DVec3::X * -30.0;
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    let item = ship_of(&game, ANN);
    let still = PilotInput { gear_down: true, mode: tl_core::ship::FlightMode::Air, ..Default::default() };
    let landed = |m: &ToClient| matches!(m, ToClient::Event(GameEvent::Tower { line: TowerLine::Landed, .. }));
    come_down_by(&mut game, true, away);
    fly(&mut game, 60, still);
    assert!(!events(&mut game, ANN).iter().any(landed), "that is not her pad");
    assert!(game.ship(item).unwrap().1.landing.is_some());
    let up = game.ship(item).unwrap().1.pose.pos.normalize();
    let s = game.ship_mut(item).unwrap();
    s.pose.pos = pad.pos + up * 0.02;
    fly(&mut game, 60, still);
    assert!(events(&mut game, ANN).iter().any(landed), "she stands on her pad and nobody noticed");
    assert!(game.ship(item).unwrap().1.landing.is_none(), "the pad is still promised");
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

/// Each ship gets a place of its own to arrive, the nearest to the middle that nobody else is bound for.
#[test]
fn ships_bound_for_the_same_place_are_sent_apart() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    let crew: Vec<AccountId> = (0..4).map(|n| AccountId(1000 + n)).collect();
    let end = |g: &mut Game<MemoryStorage>, who| {
        ask(g, who, Action::PlotBurn { to: Some(body::VANTRY) }).unwrap();
        g.ship(ship_of(g, who)).unwrap().1.burn.unwrap().to
    };
    for who in &crew {
        game.join(*who, "Friend").unwrap();
        launch(&mut game, *who);
    }
    let ends: Vec<DVec3> = crew.iter().map(|who| end(&mut game, *who)).collect();
    for (n, a) in ends.iter().enumerate() {
        for b in &ends[n + 1..] {
            let apart = a.distance(*b);
            assert!((200.0..1_200.0).contains(&apart), "{apart:.0} m apart");
        }
    }
    let again = end(&mut game, crew[1]);
    assert!(again.distance(ends[1]) < 1.0, "asking twice keeps the place");

    // A server that was killed still knows which places are taken.
    game.save();
    drop(game);
    let mut game = open(&disk);
    let late = AccountId(1010);
    game.join(late, "Late").unwrap();
    launch(&mut game, late);
    let last = end(&mut game, late);
    assert!(ends.iter().all(|e| e.distance(last) > 200.0), "sent to a place that was taken");
}

#[test]
fn a_burn_is_plotted_flown_and_can_be_given_up() {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    let item = ship_of(&game, ANN);
    let plot = |g: &mut Game<MemoryStorage>, to| ask(g, ANN, Action::PlotBurn { to });
    assert_eq!(plot(&mut game, Some(body::CORRIN)), Err(Refusal::Invalid));
    launch(&mut game, ANN);
    plot(&mut game, Some(body::VANTRY)).unwrap();
    plot(&mut game, None).unwrap();
    assert!(game.ship(item).unwrap().1.burn.is_none());

    plot(&mut game, Some(body::VANTRY)).unwrap();
    let go = PilotInput { mode: tl_core::ship::FlightMode::Travel, throttle: 1.0, ..Default::default() };
    let mut ticks = 0;
    while game.ship(item).unwrap().1.burn.is_some() {
        fly(&mut game, 30, go);
        ticks += 30;
        if ticks == 30 * 100 {
            assert_eq!(plot(&mut game, Some(body::CORRIN)), Err(Refusal::Busy), "already under way");
        }
        assert!(ticks < 30 * 700, "never arrived");
    }
    let s = game.ship(item).unwrap().1;
    assert_eq!(s.pose.frame, FrameId::Body(body::ORU));
    ask(&mut game, ANN, Action::LeaveSeat).unwrap();
    assert_eq!(plot(&mut game, Some(body::CORRIN)), Err(Refusal::NotAllowed), "only from the pilot's seat");
}

fn hangar_of(told: &[ToClient], n: usize) -> (EntityId, Pose) {
    let mut homes = told.iter().filter_map(|m| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, pose, .. } if name == "corrin_hangar" => Some((*id, *pose)),
        _ => None,
    });
    homes.nth(n).unwrap()
}

/// Where a door or lift was last said to be heading.
fn heading(told: &[ToClient], place: EntityId, name: &str) -> Option<f32> {
    let of = |m: &ToClient| match m {
        ToClient::Event(GameEvent::PointChanged { target, point, open }) if *target == place && point == name => Some(*open),
        _ => None,
    };
    told.iter().filter_map(of).next_back()
}

#[test]
fn the_tower_opens_the_hangar_and_a_restart_does_not_shut_it_on_the_ship() {
    // Killed half way through the door, and just after lifting off, on the way to it.
    leave_with_a_kill(30.0);
    leave_with_a_kill(2.0);
}

fn tower(told: &[ToClient]) -> Vec<TowerLine> {
    let line = |m: &ToClient| if let ToClient::Event(GameEvent::Tower { line, .. }) = m { Some(*line) } else { None };
    told.iter().filter_map(line).collect()
}

fn leave_with_a_kill(at: f64) {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    let (hangar, pose) = hangar_of(&events(&mut game, ANN), 0);
    let item = ship_of(&game, ANN);
    let idle = PilotInput { gear_down: true, ..Default::default() };
    fly(&mut game, 60, idle);
    assert!(game.ship(item).unwrap().1.on_ground(), "stands on the hangar floor");

    ask(&mut game, ANN, Action::HailTower { station: body::CORRIN }).unwrap();
    let told = events(&mut game, ANN);
    for leaf in 1..=5 {
        assert_eq!(heading(&told, hangar, &format!("door_main_{leaf}")), Some(1.0));
    }
    // Told to go only once the way out is fully open, and a little hop does not shut it again.
    assert_eq!(tower(&told), []);
    fly(&mut game, 30, PilotInput { lift_engines: true, translate: DVec3::Y * 0.1, ..idle });
    assert!(!game.ship(item).unwrap().1.on_ground());
    fly(&mut game, 12 * 30, idle);
    assert_eq!(tower(&events(&mut game, ANN)), []);
    fly(&mut game, 8 * 30, idle);
    let told = events(&mut game, ANN);
    assert_eq!(tower(&told), [TowerLine::Cleared { pad: 0 }]);
    assert_eq!(heading(&told, hangar, "door_main_3"), None);
    assert!(game.ship(item).unwrap().1.on_ground());
    let ahead = |g: &Game<MemoryStorage>| (g.ship(item).unwrap().1.pose.pos - pose.pos).dot(pose.forward());
    let up = |y| PilotInput { translate: DVec3::new(0.0, y, 0.0), lift_engines: true, ..idle };
    let on = |z: f64| PilotInput { translate: DVec3::NEG_Z * z, ..up(0.0) };
    fly(&mut game, 30, up(0.12));
    while ahead(&game) < at {
        fly(&mut game, 1, on(0.3));
    }
    game.save();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    let told = events(&mut game, ANN);
    assert_eq!(heading(&told, hangar_of(&told, 0).0, "door_main_3"), Some(1.0));
    while ahead(&game) < 470.0 {
        fly(&mut game, 30, on(1.0));
        assert!(game.tick().0 < 30 * 200, "stuck at {}", ahead(&game));
    }
    assert!(game.ship(item).unwrap().1.hull > 0.999);
    // Gone, so the door shuts behind them.
    assert_eq!(heading(&events(&mut game, ANN), hangar, "door_main_3"), Some(0.0));
}

#[test]
fn doors_need_someone_near_and_do_not_close_on_them() {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    fly(&mut game, 10, PilotInput::default());
    let (hangar, home) = hangar_of(&events(&mut game, ANN), 0);
    let press = |g: &mut Game<MemoryStorage>, point: &str| ask(g, ANN, Action::Interact { target: hangar, point: point.into() });
    let stand = |g: &mut Game<MemoryStorage>, x: f64, z: f64| g.move_person(ANN, Pose { pos: home.pos + home.rot * DVec3::new(x, 0.0, z), ..home });
    let wait = |g: &mut Game<MemoryStorage>, ticks| (0..ticks).for_each(|_| g.step(|_, _| Control::None));

    assert_eq!(press(&mut game, "door_flat"), Err(Refusal::Busy), "strapped in");
    stand(&mut game, 0.0, 14.0);
    assert_eq!(press(&mut game, "door_flat"), Err(Refusal::TooFar));
    assert_eq!(press(&mut game, "door_none"), Err(Refusal::Invalid));
    assert_eq!(press(&mut game, "term_jobs"), Err(Refusal::Invalid), "a desk does not move");
    stand(&mut game, 21.5, 14.6);
    game.take_out();
    press(&mut game, "door_flat").unwrap();
    let told = game.take_out();
    for who in [ANN, BOB] {
        assert!(told.iter().any(|(a, m)| *a == who && matches!(m, ToClient::Event(GameEvent::PointChanged { open: 1.0, .. }))), "both see it");
    }
    wait(&mut game, 40);
    // In the doorway: it starts to shut, then opens again.
    stand(&mut game, 22.84, 14.625);
    press(&mut game, "door_flat").unwrap();
    wait(&mut game, 40);
    assert_eq!(heading(&events(&mut game, ANN), hangar, "door_flat"), Some(1.0));

    // The lift answers from its platform, up or down.
    stand(&mut game, 22.0, 3.25);
    press(&mut game, "lift_freight").unwrap();
    wait(&mut game, 9 * 30);
    game.move_person(ANN, Pose { pos: home.pos + home.rot * DVec3::new(27.5, 4.0, 3.25), ..home });
    press(&mut game, "lift_freight").unwrap();
    assert_eq!(heading(&events(&mut game, ANN), hangar, "lift_freight"), Some(0.0));
}

#[test]
fn a_server_killed_during_a_burn_carries_it_on() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    let item = ship_of(&game, ANN);
    launch(&mut game, ANN);
    ask(&mut game, ANN, Action::PlotBurn { to: Some(body::ORU) }).unwrap();
    let go = PilotInput { mode: tl_core::ship::FlightMode::Travel, throttle: 1.0, ..Default::default() };
    fly(&mut game, 30 * 90, go);
    game.save();
    let before = game.ship(item).unwrap().1.clone();
    assert!(before.vel.linear.length() > 1.0e4, "under way");
    drop(game);

    // Nobody is back yet, and it still arrives.
    let mut game = open(&disk);
    let left = before.burn.map(|b| b.duration - b.elapsed.unwrap()).unwrap();
    game.step(|_, _| Control::None);
    let moved = game.ship(item).unwrap().1.pose.pos.distance(before.pose.pos);
    assert!((moved * 30.0 / before.vel.linear.length() - 1.0).abs() < 0.05, "went {moved} in a tick");
    (0..(left * 30.0) as u32 + 30).for_each(|_| game.step(|_, _| Control::None));
    let s = game.ship(item).unwrap().1;
    assert!(s.burn.is_none() && s.pose.frame == FrameId::Body(body::ORU), "{:?}", s.pose);
}

#[test]
fn a_restart_remembers_who_was_leaving_and_excuses_who_was_landing() {
    // Killed 100 m from the pad: not on it, but not yet away either.
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    let item = ship_of(&game, ANN);
    let place = |g: &Game<MemoryStorage>| g.jobs().ledger().holder(item).unwrap().place.clone();
    let home = tl_ledger::Place::Site("corrin.hangar".into());
    assert_eq!(place(&game), home);
    let ship = game.ship_mut(item).unwrap();
    ship.pose.pos += ship.pose.forward() * 100.0;
    game.save();
    let mut game = open(&disk);
    assert_eq!(place(&game), home);
    launch(&mut game, ANN);
    fly(&mut game, 2, PilotInput::default());
    assert_ne!(place(&game), home, "noticed leaving");

    // Killed 20 m above a pad it had been cleared for.
    game.join(ANN, "Ann").unwrap();
    let money = game.jobs().ledger().credits(ANN);
    let above = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::Y * 20.0, rot: DQuat::IDENTITY };
    let (above, _) = game.world.change_frame(&above, &Default::default(), FrameId::Body(body::ORU), game.tick()).unwrap();
    let ship = game.ship_mut(item).unwrap();
    (ship.pose, ship.vel, ship.visible.mode) = (above, Default::default(), tl_core::ship::FlightMode::Air);
    game.save();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    let down = PilotInput { translate: DVec3::NEG_Y * 0.4, lift_engines: true, gear_down: true, mode: tl_core::ship::FlightMode::Air, ..Default::default() };
    fly(&mut game, 30 * 40, down);
    assert_eq!(place(&game), tl_ledger::Place::Site("vantry.pad".into()));
    assert_eq!(game.jobs().ledger().credits(ANN), money, "not fined");
}

#[test]
fn a_server_killed_during_an_autopilot_landing_still_lands_the_ship() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    let item = ship_of(&game, ANN);
    let above = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(0.0, 900.0, 0.0), rot: DQuat::IDENTITY };
    let (above, _) = game.world.change_frame(&above, &Default::default(), FrameId::Body(body::ORU), game.tick()).unwrap();
    let ship = game.ship_mut(item).unwrap();
    (ship.pose, ship.vel, ship.visible.mode) = (above, Default::default(), tl_core::ship::FlightMode::Air);
    ask(&mut game, ANN, Action::HailTower { station: body::VANTRY }).unwrap();
    let mut land = PilotInput { gear_down: true, mode: tl_core::ship::FlightMode::Air, ..Default::default() };
    land.assists.autoland = true;
    fly(&mut game, 30 * 10, land);
    assert!(!game.ship(item).unwrap().1.on_ground());
    game.save();

    // Its pilot never comes back.
    let mut game = open(&disk);
    let mut ticks = 0;
    while !game.ship(item).unwrap().1.on_ground() {
        game.step(|_, _| Control::None);
        ticks += 1;
        assert!(ticks < 30 * 300, "never came down");
    }
    (0..60).for_each(|_| game.step(|_, _| Control::None));
    assert!(game.ship(item).unwrap().1.hull > 0.999);
    assert_eq!(game.jobs().ledger().holder(item).unwrap().place, tl_ledger::Place::Site("vantry.pad".into()));
}

#[test]
fn ship_doors_and_seats_work_for_those_near_them() {
    let mut game = open(&MemoryStorage::new());
    let ann = game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    let (ship, item) = (game.ship(ship_of(&game, ANN)).unwrap().0, ship_of(&game, ANN));
    fly(&mut game, 60, PilotInput { gear_down: true, ..Default::default() });
    let press = |g: &mut Game<MemoryStorage>, who, point: &str| {
        ask(g, who, Action::Interact { target: ship, point: point.into() })
    };
    let stand = |g: &mut Game<MemoryStorage>, who, x: f64, y: f64, z: f64| {
        g.move_person(who, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY });
    };
    let wait = |g: &mut Game<MemoryStorage>, ticks| (0..ticks).for_each(|_| g.step(|_, _| Control::None));

    assert_eq!(press(&mut game, ANN, "door_cargo"), Err(Refusal::Busy), "strapped in");
    ask(&mut game, ANN, Action::LeaveSeat).unwrap();
    assert_eq!(press(&mut game, ANN, "door_cargo"), Err(Refusal::TooFar));
    stand(&mut game, ANN, -1.5, -2.05, -9.0);
    game.take_out();
    press(&mut game, ANN, "door_cargo").unwrap();
    assert_eq!(heading(&events(&mut game, BOB), ship, "door_cargo"), Some(1.0), "Bob sees it from his own ship");
    wait(&mut game, 30 * 7);

    // Bob walks to the foot of the ramp and shuts it from there.
    let outside = game.ship(item).unwrap().1.pose;
    game.move_person(BOB, Pose { pos: outside.pos + outside.rot * DVec3::new(-9.2, -4.0, -9.0), ..outside });
    press(&mut game, BOB, "door_cargo").unwrap();
    // Ann is in the doorway, so it opens again.
    stand(&mut game, ANN, -2.6, -2.05, -9.0);
    wait(&mut game, 30 * 7);
    assert_eq!(heading(&events(&mut game, ANN), ship, "door_cargo"), Some(1.0));

    // A guest may sit beside the pilot but not at the controls.
    stand(&mut game, BOB, 0.0, 1.15, -16.5);
    assert_eq!(press(&mut game, BOB, "seat_pilot"), Err(Refusal::NotAllowed));
    press(&mut game, BOB, "seat_copilot").unwrap();
    stand(&mut game, ANN, 0.0, 1.15, -16.5);
    assert_eq!(press(&mut game, ANN, "seat_nowhere"), Err(Refusal::Invalid));
    assert_eq!(press(&mut game, ANN, "seat_copilot"), Err(Refusal::Busy));
    press(&mut game, ANN, "seat_pilot").unwrap();
    assert!(
        events(&mut game, BOB)
            .iter()
            .any(|m| matches!(m, ToClient::Event(GameEvent::Seated { who, .. }) if *who == ann))
    );

    // Taking off shuts the ramp, and it stays shut in flight.
    let up = PilotInput { translate: DVec3::Y * 0.12, lift_engines: true, gear_down: true, ..Default::default() };
    game.step(|who, _| if who == ANN { Control::Pilot(up) } else { Control::None });
    for _ in 0..40 {
        game.step(|who, _| if who == ANN { Control::Pilot(up) } else { Control::None });
    }
    assert!(!game.ship(item).unwrap().1.on_ground());
    assert_eq!(heading(&events(&mut game, ANN), ship, "door_cargo"), Some(0.0));
    stand(&mut game, BOB, -1.5, -2.05, -9.0);
    assert_eq!(press(&mut game, BOB, "door_cargo"), Err(Refusal::NotAllowed));
}

/// Everything but the walking, which has no controls yet: people are put where they would walk.
#[test]
fn a_new_player_delivers_the_first_crate_and_is_paid_even_if_the_server_dies() {
    for kills in [false, true] {
        let disk = MemoryStorage::new();
        let mut game = open(&disk);
        // The server stops without saving, and she comes back.
        let kill = |game: Game<MemoryStorage>| {
            if !kills {
                return game;
            }
            drop(game);
            let mut game = open(&disk);
            game.join(ANN, "Ann").unwrap();
            game
        };
        let stand = |g: &mut Game<MemoryStorage>, frame, x: f64, y: f64, z: f64| {
            g.move_person(ANN, Pose { frame, pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY });
        };
        let the_crate = |g: &Game<MemoryStorage>| g.crates().crates().map(|(id, c)| (id, c.clone())).next().unwrap();
        let aboard = |g: &Game<MemoryStorage>| FrameId::Interior(g.ship(ship_of(g, ANN)).unwrap().0);
        let coast = |g: &mut Game<MemoryStorage>, ticks| fly(g, ticks, PilotInput { gear_down: true, ..Default::default() });

        game.join(ANN, "Ann").unwrap();
        let before = game.jobs().ledger().credits(ANN);
        let offer = game.jobs().offers(ANN).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
        ask(&mut game, ANN, Action::AcceptJob { offer }).unwrap();
        coast(&mut game, 10);
        let (id, c) = the_crate(&game);
        let seen = |m: &ToClient| matches!(m, ToClient::Spawn { id: i, item: Some(_), kind: EntityKind::Crate { good }, .. } if *i == id && good == "cold_medicine");
        assert!(events(&mut game, ANN).iter().any(seen), "shown the crate in her own hangar");
        assert_eq!(ask(&mut game, ANN, Action::PickUp { item: id }), Err(Refusal::NotAllowed), "strapped in");
        game = kill(game);
        assert_eq!(the_crate(&game).1.pose, c.pose);

        // Into the ship with it.
        game.move_person(ANN, c.pose);
        coast(&mut game, 20);
        let (id, _) = the_crate(&game);
        ask(&mut game, ANN, Action::PickUp { item: id }).unwrap();
        let (snap, _) = game.snapshot(ANN).unwrap();
        assert!(snap.entities.iter().any(|e| e.person.is_some_and(|p| p.carrying == Some(id))));
        let hold = aboard(&game);
        stand(&mut game, hold, 1.0, -2.05, -1.8);
        let bay = Pose { frame: hold, pos: DVec3::new(1.5, -1.5, -1.8), rot: DQuat::IDENTITY };
        ask(&mut game, ANN, Action::Place { pose: bay, strap: true }).unwrap();
        game = kill(game);
        let (_, c) = the_crate(&game);
        assert!(c.strapped && c.pose.frame == aboard(&game));
        coast(&mut game, 20);
        let item = ship_of(&game, ANN);
        assert_eq!(game.ship(item).unwrap().1.cargo.mass, 40.0);
        let (id, _) = the_crate(&game);
        let straps = |told: Vec<ToClient>| told.into_iter().filter_map(|m| match m {
            ToClient::Event(GameEvent::CrateStrapped { id, strapped, .. }) => Some((id, strapped)),
            _ => None,
        }).next_back();
        assert_eq!(straps(events(&mut game, ANN)), Some((id, true)));

        // Out, across and down.
        let hold = aboard(&game);
        let FrameId::Interior(ship) = hold else { unreachable!() };
        if !kills {
            stand(&mut game, hold, 0.0, 1.15, -16.5);
            ask(&mut game, ANN, Action::Interact { target: ship, point: PILOT.into() }).unwrap();
        }
        ask(&mut game, ANN, Action::HailTower { station: body::CORRIN }).unwrap();
        launch(&mut game, ANN);
        coast(&mut game, 5);
        ask(&mut game, ANN, Action::PlotBurn { to: Some(body::VANTRY) }).unwrap();
        let go = PilotInput { mode: tl_core::ship::FlightMode::Travel, throttle: 1.0, ..Default::default() };
        let burning = |g: &Game<MemoryStorage>| g.ship(item).unwrap().1.burn.is_some_and(|b| b.elapsed.is_some());
        for _ in 0..60 {
            if !burning(&game) {
                fly(&mut game, 30, go);
            }
        }
        assert!(burning(&game));
        game.ship_mut(item).unwrap().burn = None;
        come_down(&mut game, true);
        game = kill(game);
        assert_eq!(the_crate(&game).1.pose.pos, c.pose.pos, "still strapped where it was");

        // Over the counter.
        let hold = aboard(&game);
        stand(&mut game, hold, 1.0, -2.05, -1.8);
        let (id, _) = the_crate(&game);
        ask(&mut game, ANN, Action::PickUp { item: id }).unwrap();
        coast(&mut game, 2);
        // After a kill she took it out before the first tick, so there was nothing to take back.
        assert_eq!(straps(events(&mut game, ANN)), (!kills).then_some((id, false)));
        let town = FrameId::Body(body::VANTRY);
        stand(&mut game, town, 71.6, 0.3, 6.0);
        events(&mut game, ANN);
        let counter = Pose { frame: town, pos: DVec3::new(71.6, 1.4, 4.95), rot: DQuat::IDENTITY };
        ask(&mut game, ANN, Action::Place { pose: counter, strap: false }).unwrap();
        let told = events(&mut game, ANN);
        let pay = game.jobs().content().jobs["first_delivery"].pay;
        assert!(told.iter().any(|m| matches!(m, ToClient::Event(GameEvent::Paid { amount, .. }) if *amount == pay)), "{told:?}");
        game = kill(game);
        assert_eq!(game.jobs().ledger().credits(ANN), before + pay);
        assert_eq!(game.jobs().jobs_of(ANN).count(), 0);
    }
}

#[test]
fn a_crate_in_hand_keeps_you_out_of_seats_and_stays_when_you_go() {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    let offer = game.jobs().offers(ANN).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
    ask(&mut game, ANN, Action::AcceptJob { offer }).unwrap();
    let (id, at) = game.crates().crates().map(|(id, c)| (id, c.pose)).next().unwrap();
    game.move_person(ANN, at);
    ask(&mut game, ANN, Action::PickUp { item: id }).unwrap();
    let ship = game.ship(ship_of(&game, ANN)).unwrap().0;
    let here = Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 1.15, -16.5), rot: DQuat::IDENTITY };
    game.move_person(ANN, here);
    assert_eq!(ask(&mut game, ANN, Action::Interact { target: ship, point: PILOT.into() }), Err(Refusal::Busy));

    game.quit(ANN);
    fly(&mut game, 5 * 30 + 2, PilotInput::default());
    assert!(!game.has(ANN));
    let c = game.crates().get(id).unwrap();
    assert!(c.held.is_none() && c.pose.pos.distance(here.pos) < 0.1, "{c:?}");
    game.join(ANN, "Ann").unwrap();
    assert!(events(&mut game, ANN).iter().any(|m| matches!(m, ToClient::Spawn { id: i, .. } if *i == id)));
}

/// Walks to a spot in the axes of the frame they are in, or of a ship parked there. Guesses every
/// step as the game does, and says how many guesses were wrong.
fn walk(game: &mut Game<MemoryStorage>, who: AccountId, ship: Option<tl_core::ItemId>, doors: &mut CabinDoors, x: f64, z: f64) -> u32 {
    let mut wrong = 0;
    for _ in 0..30 * 20 {
        let Some(Own::Person { state: mut me, .. }) = game.snapshot(who).unwrap().1 else { panic!("not on foot") };
        let (id, s) = game.ship(ship_of(game, ANN)).unwrap();
        let from = ship.filter(|_| me.frame != FrameId::Interior(id)).map(|i| game.ship(i).unwrap().1.pose);
        let here = from.map_or(me.pos, |p| p.rot.inverse() * (me.pos - p.pos));
        let way = (DVec3::new(x, 0.0, z) - here).with_y(0.0);
        if way.length() < 0.15 {
            return wrong;
        }
        let way = me.basis.inverse() * (from.map_or(DQuat::IDENTITY, |p| p.rot) * way);
        let yaw = me.last_input_yaw + (-way.x).atan2(-way.z) - me.look_yaw;
        let input = FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() };
        doors.step(cabin("tern").unwrap(), tl_core::TICK_DT, |_| false);
        let tern = Aboard { id, model: "tern", pose: s.pose, vel: s.vel, doors, air: None };
        let around = Around { world: &game.world, doors: &AllDoors::default(), ships: vec![tern], crates: vec![], tick: tl_core::Tick(game.tick().0 + 1) };
        step_person(&mut me, &input, &around);
        game.step(|a, _| if a == who { Control::Foot(input) } else { Control::None });
        let Some(Own::Person { state, .. }) = game.snapshot(who).unwrap().1 else { unreachable!() };
        wrong += u32::from(!people_agree(&me, &state));
    }
    panic!("stuck on the way to {x} {z}: {:?}", game.snapshot(who).unwrap().1);
}

#[test]
fn a_pilot_walks_out_of_the_ship_as_predicted_and_is_there_after_a_restart() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    let item = ship_of(&game, ANN);
    let ship = game.ship(item).unwrap().0;
    fly(&mut game, 60, PilotInput { gear_down: true, ..Default::default() });
    let mut doors = CabinDoors::default();
    ask(&mut game, ANN, Action::LeaveSeat).unwrap();
    let press = |g: &mut Game<MemoryStorage>, doors: &mut CabinDoors, name: &str| {
        ask(g, ANN, Action::Interact { target: ship, point: name.into() }).unwrap();
        doors.set(name, true);
        for _ in 0..200 {
            doors.step(cabin("tern").unwrap(), tl_core::TICK_DT, |_| false);
            g.step(|_, _| Control::None);
        }
    };
    let mut wrong = walk(&mut game, ANN, None, &mut doors, 0.0, -15.0);
    press(&mut game, &mut doors, "door_cockpit");
    for (x, z) in [(0.0, -13.0), (0.0, -9.6), (-1.75, -9.6), (-1.75, -13.6), (-0.5, -13.5), (0.6, -11.2)] {
        wrong += walk(&mut game, ANN, None, &mut doors, x, z);
    }
    press(&mut game, &mut doors, "door_hold");
    for (x, z) in [(0.6, -9.6), (-1.2, -9.0)] {
        wrong += walk(&mut game, ANN, None, &mut doors, x, z);
    }

    // The server stops while she is in the hold.
    game.save();
    drop(game);
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    let ship = game.ship(item).unwrap().0;
    let Some(Own::Person { state, .. }) = game.snapshot(ANN).unwrap().1 else { panic!("back in the pilot's seat") };
    assert!(state.frame == FrameId::Interior(ship) && state.pos.distance(DVec3::new(-1.2, -2.05, -9.0)) < 0.4, "{state:?}");

    let mut doors = CabinDoors::default();
    // The ship settles on its legs first.
    fly(&mut game, 5, PilotInput { gear_down: true, ..Default::default() });
    ask(&mut game, ANN, Action::Interact { target: ship, point: "door_cargo".into() }).unwrap();
    doors.set("door_cargo", true);
    for _ in 0..200 {
        doors.step(cabin("tern").unwrap(), tl_core::TICK_DT, |_| false);
        game.step(|_, _| Control::None);
    }
    for x in [-4.5, -10.0] {
        wrong += walk(&mut game, ANN, Some(item), &mut doors, x, -9.0);
    }
    assert_eq!(wrong, 0, "the client would have been corrected");
    let me = game.join(ANN, "Ann").unwrap();
    let seen = |g: &Game<MemoryStorage>| g.snapshot(BOB).unwrap().0.entities.into_iter().find(|e| e.id == me).map(|e| e.pose);
    assert_eq!(seen(&game), None, "Bob is in his own hangar next door");
    let her = game.own_view(ANN).unwrap().1.map(|o| match o {
        Own::Person { state, .. } => state.pos,
        _ => panic!("on foot"),
    });
    game.move_person(BOB, Pose { frame: FrameId::Body(body::CORRIN), pos: her.unwrap() + DVec3::NEG_X * 3.0, rot: DQuat::IDENTITY });
    for _ in 0..6 {
        game.step(|_, _| Control::None);
    }
    assert_eq!(seen(&game).expect("Bob sees her from inside").frame, FrameId::Body(body::CORRIN));
}

#[test]
fn new_players_wake_in_the_flat_by_their_own_hangar_and_never_twice() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    game.start = Start::Flat;
    let on_foot = |g: &Game<MemoryStorage>, who| match g.snapshot(who).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    };
    for who in [ANN, BOB] {
        game.join(who, "Someone").unwrap();
        for _ in 0..30 {
            game.step(|_, _| Control::None);
        }
        let me = on_foot(&game, who);
        assert!(me.grounded, "{me:?}");
        let ship = game.ship(ship_of(&game, who)).unwrap().1.pose;
        let at = ship.rot.inverse() * (me.pos - ship.pos);
        assert!(at.x > 23.0 && at.z > 15.0 && at.z < 27.0, "in the flat beside their own ship: {at}");
    }
    // The next time, she is where she left off.
    game.move_person(ANN, Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(40.0, 0.3, 0.0), rot: DQuat::IDENTITY });
    game.save();
    drop(game);
    let mut game = open(&disk);
    game.start = Start::Flat;
    game.join(ANN, "Ann").unwrap();
    assert_eq!(on_foot(&game, ANN).frame, FrameId::Body(body::VANTRY));
}

#[test]
fn whoever_falls_off_vantry_is_put_back_at_the_port() {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    let mut from = |x: f64, y: f64, z: f64| {
        game.move_person(ANN, Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY });
        for _ in 0..12 * tl_core::TICK_HZ {
            game.step(|_, _| Control::None);
        }
        match game.snapshot(ANN).unwrap().1 {
            Some(Own::Person { state, .. }) => *state,
            other => panic!("{other:?}"),
        }
    };
    // Someone who came by ship may walk about down there.
    let me = from(-30.0, -80.0, -33.0);
    assert!(me.grounded && me.pos.y < -10.0, "{me:?}");
    // On pad 1, then over the canyon beside it.
    from(0.0, 0.1, -20.0);
    let me = from(0.0, 0.5, -33.0);
    assert!(me.grounded && me.pos.y.abs() < 0.5 && me.pos.x > 20.0, "back at the port: {me:?}");
    // On the ground behind the port there are steps, so she is left there.
    let me = from(33.0, 0.0, -30.0);
    assert!(me.grounded && me.pos.y < -2.0 && me.pos.y > -4.0 && (me.pos.x - 33.0).abs() < 1.0, "{me:?}");
}

#[test]
fn nobody_hops_vantrys_rails_and_steps_lead_back_up() {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    // Running that way for ten seconds, jumping whenever there is ground to jump from or not at all.
    let mut run = |at: DVec3, way: DVec3, hop: bool| {
        let rot = DQuat::from_rotation_y((-way.x).atan2(-way.z));
        game.move_person(ANN, Pose { frame: FrameId::Body(body::VANTRY), pos: at, rot });
        let (mut low, mut last) = (f64::MAX, DVec3::ZERO);
        for t in 0..10 * tl_core::TICK_HZ {
            let input = FootInput { move_dir: DVec3::NEG_Z, run: true, jump: hop && t % 40 < 25, ..Default::default() };
            game.step(|_, _| Control::Foot(input));
            let Some(Own::Person { state, .. }) = game.snapshot(ANN).unwrap().1 else { panic!("not on foot") };
            (low, last) = (low.min(state.pos.y), state.pos);
        }
        (low, last)
    };
    for (at, way) in [
        (DVec3::new(-10.0, 0.1, -20.0), DVec3::NEG_Z),             // pad 1, over the canyon
        (DVec3::new(-20.0, 0.1, 5.0), DVec3::NEG_X),
        (DVec3::new(30.0, 0.1, 18.0), DVec3::Z),                   // the apron, clear of its crates
        (DVec3::new(22.0, 0.1, -40.0), DVec3::X),                  // the walkway to pad 3, both sides
        (DVec3::new(24.0, 0.1, -40.0), DVec3::NEG_X),
        (DVec3::new(-5.0, 0.1, 85.0), DVec3::NEG_X),               // pad 2
    ] {
        let (low, last) = run(at, way, true);
        assert!(low > -0.5, "from {at} over the rail to {last}, {low} m down");
    }
    for z in [33.7, -33.7] {
        let (_, up) = run(DVec3::new(31.0, -2.5, z), DVec3::NEG_X, false);
        assert!(up.y > -0.1 && up.x < 25.0, "up the steps, got to {up}");
    }
}

#[test]
fn someone_pushed_out_of_a_ship_in_flight_is_brought_back_in() {
    // High over Vantry they fall. In space they float beside the ship, and fly home by themselves.
    let over = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(0.0, 3_000.0, 0.0), rot: DQuat::IDENTITY };
    for (falls, floats) in [(true, false), (false, true), (false, false)] {
        let mut game = open(&MemoryStorage::new());
        game.join(ANN, "Ann").unwrap();
        let item = ship_of(&game, ANN);
        let ship = game.ship(item).unwrap().0;
        if falls {
            game.ship_mut(item).unwrap().pose = over;
        }
        if floats {
            game.ship_mut(item).unwrap().pose.pos += DVec3::Y * 5_000.0;
        }
        fly(&mut game, 60, PilotInput { gear_down: true, ..Default::default() });
        let aboard = |g: &Game<MemoryStorage>| {
            let (snap, _) = g.snapshot(ANN).unwrap();
            snap.entities.iter().find(|e| e.person.is_some()).unwrap().pose.frame == FrameId::Interior(ship)
        };
        // Over the roof.
        game.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 6.0, -5.0), rot: DQuat::IDENTITY });
        (0..30).for_each(|_| game.step(|_, _| Control::None));
        assert!(!aboard(&game));
        (0..30 * 3).for_each(|_| game.step(|_, _| Control::None));
        assert_eq!(aboard(&game), falls, "outside a parked ship is a fine place to be, floats: {floats}");
    }
}

#[test]
fn people_hear_those_near_them_whom_they_can_see() {
    let mut game = open(&MemoryStorage::new());
    let ann = game.join(ANN, "Ann").unwrap();
    let bob = game.join(BOB, "Bob").unwrap();
    let item = ship_of(&game, ANN);
    let ship = game.ship(item).unwrap().0;
    let wait = |g: &mut Game<MemoryStorage>| (0..10).for_each(|_| g.step(|_, _| Control::None));
    let aboard = Pose { frame: FrameId::Interior(ship), pos: DVec3::new(-1.0, -2.05, -9.0), rot: DQuat::IDENTITY };
    let nobody = |g: &Game<MemoryStorage>| g.hearing(&[ANN, BOB]).values().all(|(_, to)| to.is_empty());
    ask(&mut game, ANN, Action::LeaveSeat).unwrap();
    ask(&mut game, BOB, Action::LeaveSeat).unwrap();
    wait(&mut game);
    assert!(nobody(&game), "each in their own ship");

    game.move_person(ANN, aboard);
    game.move_person(BOB, Pose { pos: aboard.pos + DVec3::Z * 3.0, ..aboard });
    wait(&mut game);
    let both = game.hearing(&[ANN, BOB]);
    assert_eq!(both, [(ANN, (ann, vec![BOB])), (BOB, (bob, vec![ANN]))].into());

    // Through the shut hull he is as near as before, but out of sight.
    let outside = game.ship(item).unwrap().1.pose;
    game.move_person(BOB, Pose { pos: outside.pos + outside.rot * DVec3::new(-9.2, -4.0, -9.0), ..outside });
    wait(&mut game);
    assert!(nobody(&game), "{:?}", game.hearing(&[ANN, BOB]));

    game.move_person(BOB, aboard);
    wait(&mut game);
    game.leave(BOB);
    assert!(nobody(&game), "a body whose player has gone hears nothing");
}

fn stand(game: &mut Game<MemoryStorage>, frame: FrameId, x: f64, y: f64, z: f64) {
    game.move_person(ANN, Pose { frame, pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY });
}

/// A wreck is towed from anywhere, from the seat or on foot, with whatever money there is.
#[test]
fn a_wreck_is_towed_home_with_everything_aboard() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    let offer = game.jobs().offers(ANN).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
    ask(&mut game, ANN, Action::AcceptJob { offer }).unwrap();
    let (id, at) = game.crates().crates().map(|(id, c)| (id, c.pose)).next().unwrap();
    let item = ship_of(&game, ANN);
    let (ship, pad) = game.ship(item).map(|(id, s)| (id, s.pose)).unwrap();
    let hold = FrameId::Interior(ship);
    game.move_person(ANN, at);
    ask(&mut game, ANN, Action::PickUp { item: id }).unwrap();
    stand(&mut game, hold, 1.0, -2.05, -1.8);
    let bay = Pose { frame: hold, pos: DVec3::new(1.5, -1.5, -1.8), rot: DQuat::IDENTITY };
    ask(&mut game, ANN, Action::Place { pose: bay, strap: true }).unwrap();
    let jobs = game.jobs().jobs_of(ANN).count();
    let packed = game.crates().crates().next().unwrap().1.pose.pos;

    // Adrift far from anything, out of fuel. An old save keeps such a ship just as it was.
    let far = Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 0.0, 5e6), rot: DQuat::IDENTITY };
    let wreck = |game: &mut Game<MemoryStorage>, pose: Pose| {
        // Through the ship's systems: they say what the hull is worth.
        let id = game.ship(item).unwrap().0;
        game.combat_mut().unwrap().systems_mut(id).unwrap().hull = 0.0;
        let s = game.ship_mut(item).unwrap();
        (s.pose, s.fuel) = (pose, 0.0);
        fly(game, 30, PilotInput::default());
        assert!(game.ship(item).unwrap().1.faults.engines_dead);
    };
    wreck(&mut game, far);
    game.save();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    assert_eq!(game.ship(item).unwrap().1.hull, 0.0);
    let before = game.jobs().ledger().credits(ANN);
    events(&mut game, ANN);
    ask(&mut game, ANN, Action::HailTower { station: body::VANTRY }).unwrap();
    assert_eq!(tower(&events(&mut game, ANN)), [TowerLine::Landed]);
    assert_eq!(game.jobs().ledger().credits(ANN), before - 150 - 180, "the tow, and the fuel it left with");

    // Killed the moment after, it is still there.
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    fly(&mut game, 60, PilotInput { gear_down: true, ..Default::default() });
    let (now, s) = game.ship(item).unwrap();
    assert!(s.pose.pos.distance(pad.pos) < 1.0 && s.on_ground(), "at {:?} not {pad:?}, down {}, gear {}", s.pose, s.on_ground(), s.visible.gear);
    assert!(s.hull >= 0.5 && s.fuel > 0.0 && s.faults == Default::default());
    let c = game.crates().crates().next().unwrap().1;
    assert!(c.strapped && c.pose.frame == FrameId::Interior(now) && c.pose.pos == packed);
    assert_eq!(game.jobs().jobs_of(ANN).count(), jobs);

    // Wrecked where it stands, with the owner outside it and not a credit left.
    let place = game.ship(item).unwrap().1.pose;
    wreck(&mut game, place);
    while game.jobs().ledger().credits(ANN) > 0 {
        ask(&mut game, ANN, Action::HailTower { station: body::CORRIN }).unwrap();
        wreck(&mut game, place);
    }
    stand(&mut game, FrameId::Body(body::VANTRY), 71.6, 0.3, 6.0);
    ask(&mut game, ANN, Action::HailTower { station: body::CORRIN }).unwrap();
    assert_eq!(game.jobs().ledger().credits(ANN), 0);
    let s = game.ship(item).unwrap().1;
    assert!(s.hull >= 0.5 && s.pose.pos.distance(pad.pos) < 1.0);
}

#[test]
fn a_stuck_ship_is_towed_when_asked_in_chat_but_a_flying_one_is_not() {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    let (anns, bobs) = (ship_of(&game, ANN), ship_of(&game, BOB));
    let pad = game.ship(anns).unwrap().1.pose;
    let tow = |g: &mut Game<MemoryStorage>, who| ask(g, who, Action::Say { channel: Channel::Nearby, text: "/tow".into() });

    // Jammed in the doorway, 34 m from its pad.
    let s = game.ship_mut(anns).unwrap();
    s.pose.pos = pad.pos + pad.forward() * 34.0;
    s.vel = Default::default();
    events(&mut game, BOB);
    tow(&mut game, ANN).unwrap();
    let s = game.ship(anns).unwrap().1;
    assert!(s.pose.pos.distance(pad.pos) < 1.0 && s.hull == 1.0);
    // Nobody hears it said, and nobody else's ship moves.
    assert!(!events(&mut game, BOB).iter().any(|m| matches!(m, ToClient::Event(GameEvent::Said { .. }))));

    let s = game.ship_mut(bobs).unwrap();
    s.pose.pos += s.pose.forward() * 900.0;
    s.vel.linear = DVec3::X * 50.0;
    let was = s.pose.pos;
    assert_eq!(tow(&mut game, BOB), Err(Refusal::NotAllowed));
    assert_eq!(game.ship(bobs).unwrap().1.pose.pos, was);
    // Its own pad was not given away meanwhile to a wreck, and with every pad taken it waits outside.
    let pads = tl_sim::pads(body::CORRIN);
    let mut others: Vec<_> = (0..pads.len() as u64).map(|i| AccountId(100 + u128::from(i))).collect();
    for who in &others {
        let _ = game.join(*who, "Someone");
    }
    others.retain(|who| game.has(*who));
    // Through the ship's systems: they say what the hull is worth.
    let id = game.ship(bobs).unwrap().0;
    game.combat_mut().unwrap().systems_mut(id).unwrap().hull = 0.0;
    game.step(|_, _| Control::None);
    assert_eq!(game.ship(bobs).unwrap().1.hull, 0.0);
    ask(&mut game, BOB, Action::HailTower { station: body::CORRIN }).unwrap();
    let at = game.ship(bobs).unwrap().1.pose.pos;
    let near = others.iter().chain([&ANN]).map(|w| game.ship(ship_of(&game, *w)).unwrap().1.pose.pos.distance(at)).fold(f64::MAX, f64::min);
    assert!(near > 25.0, "put on top of another ship, {near} m");
    assert!(game.ship(bobs).unwrap().1.hull >= 0.5);
}

#[test]
fn the_pilot_can_climb_back_in_by_the_side_steps() {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    let item = ship_of(&game, ANN);
    fly(&mut game, 60, PilotInput { gear_down: true, ..Default::default() });
    ask(&mut game, ANN, Action::LeaveSeat).unwrap();
    let (ship, at) = game.ship(item).map(|(id, s)| (id, s.pose)).unwrap();
    // On the ground beside the steps, looking at the door.
    let foot = at.rot * DVec3::new(7.5, 0.0, -15.2) + at.pos;
    let ground = game.snapshot(ANN).map(|_| at.pos.y - 4.05).unwrap();
    let rot = at.rot * DQuat::from_rotation_y(std::f64::consts::FRAC_PI_2);
    game.move_person(ANN, Pose { frame: at.frame, pos: foot.with_y(ground), rot });
    game.request(ANN, TxId(77), Action::Interact { target: ship, point: "door_side".into() }).unwrap();
    (0..30 * 5).for_each(|_| game.step(|_, _| Control::None));
    let place = |g: &Game<MemoryStorage>| g.snapshot(ANN).unwrap().0.entities.into_iter().find(|e| e.person.is_some()).unwrap().pose;
    for _ in 0..30 * 8 {
        game.step(|_, _| Control::Foot(FootInput { move_dir: DVec3::NEG_Z, ..Default::default() }));
    }
    assert_eq!(place(&game).frame, FrameId::Interior(ship));
}

/// The hangar was rebuilt between two downloads, with walls where people had been standing.
#[test]
fn someone_saved_where_a_wall_now_stands_wakes_beside_it() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    let hangar = &tl_sim::scene()[0];
    let walls: Vec<_> = hangar.place.colliders.iter().filter(|b| b.half.y > 1.5 && b.point.is_none() && b.at.y - b.half.y < 0.3 && b.half.x.min(b.half.z) < 1.0).collect();
    let place = |g: &Game<MemoryStorage>| g.snapshot(ANN).unwrap().0.entities.into_iter().find(|e| e.person.is_some()).unwrap().pose;
    let mut tried = 0;
    for b in walls.iter().step_by(walls.len() / 8) {
        let at = hangar.pose.pos + hangar.pose.rot * DVec3::new(b.at.x, 0.05, b.at.z);
        game.move_person(ANN, Pose { frame: hangar.pose.frame, pos: at, rot: hangar.pose.rot });
        game.save();
        let mut game = open(&disk);
        game.join(ANN, "Ann").unwrap();
        let woke = place(&game);
        for _ in 0..30 {
            game.step(|_, _| Control::None);
        }
        let ways = (0..4).map(|i| {
            let mut game = open(&disk);
            game.join(ANN, "Ann").unwrap();
            let look = f64::from(i) * std::f64::consts::FRAC_PI_2;
            for _ in 0..40 {
                game.step(|_, _| Control::Foot(FootInput { move_dir: DQuat::from_rotation_y(look) * DVec3::NEG_Z, ..Default::default() }));
            }
            place(&game).pos.distance(woke.pos)
        });
        let far = ways.fold(0.0, f64::max);
        assert!(far > 0.8, "still stuck at {:?}, saved in the wall at {:?}: {far} m", woke, b.at);
        assert!(place(&game).pos.distance(woke.pos) < 2.0, "fell from {woke:?}");
        tried += 1;
    }
    assert!(tried > 3, "{tried} walls");

    // Someone with room is left exactly where they were.
    game.move_person(ANN, Pose { frame: hangar.pose.frame, pos: hangar.pose.pos + hangar.pose.rot * DVec3::new(0.0, 0.02, 20.0), rot: hangar.pose.rot });
    game.save();
    let was = place(&game);
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    assert_eq!(place(&game).pos, was.pos);
}

/// The lift from a hangar to the arrivals hall on the wheel, and back down to the hangar each rider has a ship in.
/// The hall turns, the hangars do not.
#[test]
fn a_lift_takes_people_from_the_hangar_to_the_hall_and_back() {
    let mut game = open(&MemoryStorage::new());
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    fly(&mut game, 10, PilotInput::default());
    let mut told = events(&mut game, ANN);
    let (hangar, home) = hangar_of(&told, 0);
    let car = |pad| tl_sim::ride::cars().iter().find(|c| (c.station, c.pad) == (body::CORRIN, pad)).unwrap();
    let ends = [car(Some(0)), car(None)];
    assert_eq!((game.bay_of(ANN), game.bay_of(BOB)), (Some((body::CORRIN, 0)), Some((body::CORRIN, 1))));
    let wait = |g: &mut Game<MemoryStorage>, ticks| (0..ticks).for_each(|_| g.step(|_, _| Control::None));
    let me = |g: &Game<MemoryStorage>| match g.own_view(ANN).unwrap().1 {
        Some(Own::Person { state, .. }) => state,
        _ => panic!("on foot"),
    };
    let press = |g: &mut Game<MemoryStorage>, target, point: &str| ask(g, ANN, Action::Interact { target, point: point.into() });
    // Outside the car, only the door answers.
    game.move_person(ANN, Pose { pos: home.pos + home.rot * DVec3::new(0.0, 0.0, 31.6), ..home });
    press(&mut game, hangar, "door_ride_ring_a").unwrap();
    wait(&mut game, 60);
    assert!(press(&mut game, hangar, "ride_ring").is_err());
    // Bob stands in the doorway: the lift waits for him, and gives up in the end.
    let inside = |end: &tl_sim::ride::Car, x: f64, z: f64| Pose { pos: end.floor.pos + end.floor.rot * DVec3::new(x, 0.0, z), ..end.floor };
    game.move_person(ANN, inside(ends[0], 0.4, -0.5));
    game.move_person(BOB, inside(ends[0], 0.0, 1.25));
    press(&mut game, hangar, "ride_ring").unwrap();
    assert_eq!(press(&mut game, hangar, "door_ride_ring_a"), Err(Refusal::Busy));
    wait(&mut game, 25 * 30);
    assert!(ends[0].holds(&me(&game).pose()), "it does not go with an open door");
    // Then he steps in, and both go down. They land where they stood, and the hall's turning holds them there.
    game.move_person(BOB, inside(ends[0], -0.4, 0.5));
    press(&mut game, hangar, "ride_ring").unwrap();
    wait(&mut game, 14 * 30);
    let there = inside(ends[1], 0.4, -0.5);
    let state = me(&game);
    assert_eq!(state.frame, FrameId::Body(body::CORRIN_RIM));
    assert!(state.pos.distance(there.pos) < 0.05, "{:?} but {:?}", state.pos, there.pos);
    told.extend(events(&mut game, ANN));
    let hall = told.iter().find_map(|m| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "corrin_hall" => Some(*id),
        _ => None,
    });
    let hall = hall.expect("she is told of the hall");
    assert_eq!(heading(&told, hall, "door_ride_1_a"), Some(1.0), "and it opens");
    // A minute later, two turns of the wheel on, she still stands there.
    wait(&mut game, 60 * 30);
    assert!(me(&game).pos.distance(there.pos) < 0.05);
    press(&mut game, hall, "ride_1").unwrap();
    wait(&mut game, 14 * 30);
    assert!(me(&game).pos.distance(inside(ends[0], 0.4, -0.5).pos) < 0.05);
    let Some((_, Some(Own::Person { state: bob, .. }))) = game.own_view(BOB) else { panic!("on foot") };
    assert!(bob.pos.distance(inside(car(Some(1)), -0.4, 0.5).pos) < 0.05, "Bob goes to his own, not to hers: {:?}", bob.pos);
}

#[test]
fn everyone_hears_who_came_and_who_went() {
    let mut game = open(&MemoryStorage::new());
    let news = |game: &mut Game<MemoryStorage>| -> Vec<_> {
        let to = |(a, m)| if let ToClient::Event(GameEvent::Here { name, change, players, .. }) = m { Some((a, name, change, players)) } else { None };
        game.take_out().into_iter().filter_map(to).collect()
    };
    let (sam, ari) = (AccountId(501), AccountId(502));
    game.join(sam, "Sam").unwrap();
    news(&mut game);
    game.join(ari, "Ari").unwrap();
    let mut told = news(&mut game);
    told.sort_by_key(|t| t.0);
    assert_eq!(told.iter().map(|t| (t.0, t.1.as_str(), t.2)).collect::<Vec<_>>(), [(sam, "Ari", Coming::Joined), (ari, "Ari", Coming::Joined)]);
    let mut hangars: Vec<_> = told[0].3.iter().map(|p| p.hangar.unwrap()).collect();
    hangars.dedup();
    assert_eq!(hangars.len(), 2, "each beside their own hangar");
    // Taking over a connection is not coming again.
    game.join(ari, "Ari").unwrap();
    let told = news(&mut game);
    assert_eq!((told.len(), told[0].0, told[0].2, told[0].3.len()), (1, ari, Coming::Again, 2));
    game.leave(ari);
    let told = news(&mut game);
    assert_eq!((told.len(), told[0].0, told[0].2, told[0].3.len()), (1, sam, Coming::Lost, 1));
    game.join(ari, "Ari").unwrap();
    news(&mut game);
    game.quit(ari);
    assert_eq!(news(&mut game)[0].2, Coming::Left);
}
