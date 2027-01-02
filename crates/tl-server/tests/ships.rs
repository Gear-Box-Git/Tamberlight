//! Ships on loan: `--preview ships` and `/ship NAME`. Flying each one is in `tests/fleet.rs` at the
//! top of the repository.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, AccountId, EntityId, FrameId, Pose, TxId, person::Stance};
use tl_foot::FootInput;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, PILOT}, preview::Preview};
use tl_sim::{cabin::{ship_spec, SHIPS}, Own};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

fn open(disk: &MemoryStorage, lend: bool) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = SHIPS.iter().map(|m| (m.to_string(), ship_spec(m).unwrap().clone())).collect::<HashMap<_, _>>();
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_800_000_000).unwrap();
    if lend {
        game.turn_on(Preview::Ships).unwrap();
    }
    game
}

fn say(game: &mut Game<MemoryStorage>, who: AccountId, text: &str) -> Result<(), Refusal> {
    game.request(who, TxId(rand::random()), Action::Say { channel: Channel::Nearby, text: text.into() })
}

fn wait(game: &mut Game<MemoryStorage>, ticks: u32) -> Vec<(AccountId, ToClient)> {
    let mut out = game.take_out();
    for _ in 0..ticks {
        game.step(|_, _| Control::None);
        out.extend(game.take_out());
    }
    out
}

/// The ships of a kind that someone has been told of and not told are gone.
fn seen(out: &[(AccountId, ToClient)], who: AccountId, model: &str) -> Vec<EntityId> {
    let mut ids = vec![];
    for (_, m) in out.iter().filter(|(a, _)| *a == who) {
        match m {
            ToClient::Spawn { id, kind: EntityKind::Ship { model: m, .. }, .. } if m == model => ids.push(*id),
            ToClient::Despawn { id } => ids.retain(|i| i != id),
            _ => {}
        }
    }
    ids
}

fn said(out: &[(AccountId, ToClient)], who: AccountId) -> Vec<String> {
    out.iter().filter(|(a, _)| *a == who).filter_map(|(_, m)| match m {
        ToClient::Event(GameEvent::Said { text, .. }) => Some(text.clone()),
        _ => None,
    }).collect()
}

/// How far they can walk in a second, trying a few ways.
fn walks(game: &mut Game<MemoryStorage>, who: AccountId) -> f64 {
    let at = |g: &Game<MemoryStorage>| match g.own_view(who) {
        Some((_, Some(Own::Person { state, .. }))) => state,
        _ => panic!("not on foot"),
    };
    let mut best: f64 = 0.0;
    let ahead = at(game).last_input_yaw;
    for turn in 0..8 {
        let from = at(game);
        let yaw = ahead + f64::from(turn) * std::f64::consts::FRAC_PI_4;
        for _ in 0..30 {
            game.step(|_, _| Control::Foot(FootInput { yaw, move_dir: DVec3::NEG_Z, ..Default::default() }));
        }
        assert_ne!(at(game).stance, Stance::Seated);
        best = best.max(at(game).pos.distance(from.pos));
    }
    best
}

#[test]
fn without_the_preview_it_is_only_talk() {
    let mut game = open(&MemoryStorage::new(), false);
    game.join(ANN, "Ann").unwrap();
    wait(&mut game, 1);
    say(&mut game, ANN, "/ship wren").unwrap();
    let out = wait(&mut game, 30);
    assert_eq!(said(&out, ANN), ["/ship wren"]);
    assert!(seen(&out, ANN, "wren").is_empty());
}

#[test]
fn every_ship_can_be_borrowed_and_an_unknown_one_is_answered_with_their_names() {
    let mut game = open(&MemoryStorage::new(), true);
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    say(&mut game, ANN, "/ship galleon").unwrap();
    let told = said(&wait(&mut game, 1), ANN).join(" ");
    for (n, model) in SHIPS.iter().enumerate() {
        // Turn about, as nobody may ask more than twelve times a minute.
        let who = [ANN, BOB][n % 2];
        assert!(told.contains(model), "{model} is not in: {told}");
        say(&mut game, who, &format!("/ship {model}")).unwrap();
        let out = wait(&mut game, 40);
        assert_eq!(seen(&out, who, model).len(), 1, "{model}");
        assert!(walks(&mut game, who) > 1.0, "{model}: stuck where they were put");
    }
}

#[test]
fn a_second_ship_replaces_the_first_unless_someone_else_is_in_it() {
    let mut game = open(&MemoryStorage::new(), true);
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    say(&mut game, ANN, "/ship wren").unwrap();
    let mut out = wait(&mut game, 40);
    let wren = seen(&out, ANN, "wren")[0];
    let cabin = Pose { frame: FrameId::Interior(wren), pos: DVec3::new(0.0, -0.9, 0.5), rot: DQuat::IDENTITY };
    game.move_person(BOB, cabin);
    assert_eq!(say(&mut game, ANN, "/ship stray"), Err(Refusal::Busy));
    game.move_person(BOB, Pose { frame: FrameId::Body(tl_world::body::ORU), pos: DVec3::X * 3.0e5, rot: DQuat::IDENTITY });
    say(&mut game, ANN, "/ship stray").unwrap();
    out.extend(wait(&mut game, 40));
    assert_eq!((seen(&out, ANN, "wren").len(), seen(&out, ANN, "stray").len()), (0, 1));
}

#[test]
fn a_killed_server_forgets_the_loan_and_whoever_was_aboard_can_walk() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk, true);
    game.join(ANN, "Ann").unwrap();
    let owned = game.jobs().ledger().items().count();
    say(&mut game, ANN, "/ship wren").unwrap();
    let wren = seen(&wait(&mut game, 40), ANN, "wren")[0];
    game.move_person(ANN, Pose { frame: FrameId::Interior(wren), pos: DVec3::new(0.0, -0.9, 0.5), rot: DQuat::IDENTITY });
    wait(&mut game, 5);
    assert!(matches!(game.own_view(ANN), Some((_, Some(Own::Person { state, .. }))) if state.frame == FrameId::Interior(wren)));
    game.save();
    assert_eq!(game.jobs().ledger().items().count(), owned, "a loan is not property");
    drop(game);

    for lend in [true, false] {
        let mut game = open(&disk, lend);
        game.join(ANN, "Ann").unwrap();
        let out = wait(&mut game, 40);
        assert!(seen(&out, ANN, "wren").is_empty());
        if matches!(game.own_view(ANN), Some((_, Some(Own::Ship { .. })))) {
            continue; // back at the controls of their own ship
        }
        assert!(walks(&mut game, ANN) > 1.0);
    }
}

#[test]
fn a_ship_can_be_borrowed_from_its_own_seat_and_got_out_of() {
    let mut game = open(&MemoryStorage::new(), true);
    game.join(ANN, "Ann").unwrap();
    for model in ["patience", "stray"] {
        say(&mut game, ANN, &format!("/ship {model} fly")).unwrap();
        let ship = seen(&wait(&mut game, 40), ANN, model)[0];
        assert!(matches!(game.own_view(ANN), Some((_, Some(Own::Ship { id, .. }))) if id == ship));
        game.request(ANN, TxId(rand::random()), Action::LeaveSeat).unwrap();
        assert!(walks(&mut game, ANN) > 1.0);
    }
}

#[test]
fn nobody_flies_a_loan_without_reaching_its_seat() {
    let mut game = open(&MemoryStorage::new(), true);
    game.join(ANN, "Ann").unwrap();
    say(&mut game, ANN, "/ship wren").unwrap();
    let wren = seen(&wait(&mut game, 40), ANN, "wren")[0];
    for point in [PILOT, "ladder_nowhere", "door_nowhere"] {
        let done = game.request(ANN, TxId(rand::random()), Action::Interact { target: wren, point: point.into() });
        assert!(done.is_err(), "{point}");
    }
}

#[test]
fn no_crate_stays_in_a_loan() {
    let mut game = open(&MemoryStorage::new(), true);
    game.join(ANN, "Ann").unwrap();
    let ask = |g: &mut Game<MemoryStorage>, a| g.request(ANN, TxId(rand::random()), a);
    let offer = game.jobs().offers(ANN).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
    ask(&mut game, Action::AcceptJob { offer }).unwrap();
    say(&mut game, ANN, "/ship tern").unwrap();
    let out = wait(&mut game, 40);
    let tern = *seen(&out, ANN, "tern").last().unwrap();
    let (id, at) = game.crates().crates().map(|(id, c)| (id, c.pose)).next().unwrap();
    game.move_person(ANN, at);
    ask(&mut game, Action::PickUp { item: id }).unwrap();
    assert_eq!(say(&mut game, ANN, "/ship wren"), Err(Refusal::Busy), "with a crate in hand");

    let hold = FrameId::Interior(tern);
    game.move_person(ANN, Pose { frame: hold, pos: DVec3::new(1.0, -2.05, -1.8), rot: DQuat::IDENTITY });
    let bay = Pose { frame: hold, pos: DVec3::new(1.5, -1.5, -1.8), rot: DQuat::IDENTITY };
    for strap in [true, false] {
        assert!(ask(&mut game, Action::Place { pose: bay, strap }).is_err(), "strapped: {strap}");
    }
    game.quit(ANN);
    wait(&mut game, 8 * 30);
    assert!(!game.has(ANN));
    let c = game.crates().crates().next().expect("the crate is still somewhere").1;
    assert_ne!(c.pose.frame, hold, "nobody could ever fetch it");
}

#[test]
fn nothing_of_a_loan_is_saved_or_charged_whatever_else_is_on() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk, true);
    for p in [Preview::Combat, Preview::Wick] {
        game.turn_on(p).unwrap();
    }
    game.join(ANN, "Ann").unwrap();
    let count = |g: &mut Game<MemoryStorage>| {
        g.save();
        let mut disk = disk.clone();
        ["ship_wick", tl_server::save::KIND_SYSTEMS, tl_server::save::KIND_SHIP].map(|k| tl_ledger::Storage::records(&mut disk, k).unwrap().len())
    };
    wait(&mut game, 5);
    let before = (count(&mut game), game.jobs().ledger().credits(ANN));
    say(&mut game, ANN, "/ship tern fly").unwrap();
    wait(&mut game, 40);
    assert!(matches!(game.own_view(ANN), Some((_, Some(Own::Ship { wick: Some(_), .. })))), "a loan has its Wick drive");
    assert_eq!((count(&mut game), game.jobs().ledger().credits(ANN)), before);
}

#[test]
fn two_ships_that_meet_in_space_bounce_and_both_are_dented() {
    for fighting in [false, true] {
        let mut game = open(&MemoryStorage::new(), false);
        if fighting {
            game.turn_on(Preview::Combat).unwrap();
        }
        game.join(ANN, "Ann").unwrap();
        game.join(BOB, "Bob").unwrap();
        wait(&mut game, 3);
        let nowhere = DVec3::new(3.0e8, 4.0e8, 5.0e8);
        for ((_, s), side) in game.ships_mut().zip([1.0, -1.0]) {
            s.pose = Pose { frame: FrameId::System, pos: nowhere + DVec3::X * side * 30.0, rot: DQuat::IDENTITY };
            s.vel.linear = DVec3::NEG_X * side * 25.0;
        }
        let mut nearest = f64::MAX;
        for _ in 0..90 {
            wait(&mut game, 1);
            let at: Vec<_> = game.ships_mut().map(|(_, s)| s.pose.pos).collect();
            assert_eq!(at.len(), 2);
            assert!(at[0].x > at[1].x, "one flew through the other, fighting {fighting}");
            nearest = nearest.min(at[0].distance(at[1]));
        }
        let hulls: Vec<_> = game.ships_mut().map(|(_, s)| s.hull).collect();
        assert!(nearest < 25.0 && hulls.iter().all(|h| (0.5..1.0).contains(h)), "{nearest} {hulls:?}, fighting {fighting}");
    }
}
