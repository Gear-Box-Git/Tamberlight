//! Docking at a station with a port, as the server sees it. A file of its own, because outposts are
//! switched on for the whole program.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, ship::PilotInput, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview, save::Kind};
use tl_sim::{dock_target, mated, ports, scene, Own, Port};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type World = Game<MemoryStorage>;

fn open(disk: &MemoryStorage) -> World {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    game.turn_on(Preview::Wick).unwrap();
    game
}

fn port() -> (&'static Port, u16) {
    let port = ports().iter().find(|p| scene()[p.built].name == "ostrell_picket").unwrap();
    let FrameId::Body(id) = port.pose.frame else { panic!() };
    (port, id)
}

fn ask(game: &mut World, who: AccountId, action: Action) -> Result<(), Refusal> {
    game.request(who, TxId(rand::random()), action)
}

fn fly(game: &mut World, ticks: u32, p: PilotInput) {
    (0..ticks).for_each(|_| game.step(|_, _| Control::Pilot(p)));
}

fn auto() -> PilotInput {
    let mut p = PilotInput { gear_down: true, ..Default::default() };
    p.assists.autoland = true;
    p
}

fn heard(game: &mut World, who: AccountId) -> Vec<ToClient> {
    game.take_out().into_iter().filter(|(a, _)| *a == who).map(|(_, m)| m).collect()
}

/// Joins, puts their ship 80 m out from the port, and calls the tower.
fn come(game: &mut World, who: AccountId, name: &str) -> (ItemId, EntityId) {
    game.join(who, name).unwrap();
    let item = game.jobs().player(who).unwrap().first_ship;
    let (port, station) = port();
    let d = dock_target(port, &ShipSpec::tern()).unwrap();
    let s = game.ship_mut(item).unwrap();
    s.pose = Pose { frame: port.pose.frame, pos: d.gate() + d.out * 20.0, rot: d.attitude() };
    fly(game, 6, PilotInput::default());
    ask(game, who, Action::HailTower { station }).unwrap();
    (item, game.ship(item).unwrap().0)
}

fn dock(game: &mut World, who: AccountId, name: &str) -> (ItemId, EntityId) {
    let ids = come(game, who, name);
    assert!(game.ship(ids.0).unwrap().1.docking.is_some(), "cleared, but not told where");
    for _ in 0..200 {
        if game.ship(ids.0).unwrap().1.held {
            break;
        }
        fly(game, 30, auto());
    }
    fly(game, 90, PilotInput::default());
    assert!(game.ship(ids.0).unwrap().1.held, "never docked");
    ids
}

/// Puts them on their feet at a spot and has them use something there.
fn use_at(game: &mut World, who: AccountId, frame: FrameId, pos: DVec3, target: EntityId, point: &str) -> Result<(), Refusal> {
    game.move_person(who, Pose { frame, pos, rot: DQuat::IDENTITY });
    ask(game, who, Action::Interact { target, point: point.into() })
}

/// What they were told about doors, newest last: whose, which, and how open.
fn doors(told: &[ToClient]) -> Vec<(EntityId, &str, f32)> {
    let of = |m: &'_ ToClient| matches!(m, ToClient::Event(GameEvent::PointChanged { .. }));
    told.iter().filter(|m| of(m)).map(|m| match m {
        ToClient::Event(GameEvent::PointChanged { target, point, open }) => (*target, point.as_str(), *open),
        _ => unreachable!(),
    }).collect()
}

fn picket(told: &[ToClient]) -> EntityId {
    let named = |m: &ToClient| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "ostrell_picket" => Some(*id),
        _ => None,
    };
    told.iter().find_map(named).expect("never told of the station")
}

const AIRLOCK: DVec3 = DVec3::new(1.6, -2.05, -15.2);
const PILOT_SIDE: DVec3 = DVec3::new(0.0, 1.15, -16.6);

#[test]
fn a_ship_docks_is_saved_there_and_leaves() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    let money = |g: &World, who| g.jobs().ledger().credits(who);
    game.join(ANN, "Ann").unwrap();
    let before = money(&game, ANN);
    let (item, _) = dock(&mut game, ANN, "Ann");
    let (_, station) = port();
    assert!(heard(&mut game, ANN).contains(&ToClient::Event(GameEvent::Tower { station, line: TowerLine::Landed })));
    assert_eq!(game.jobs().ledger().holder(item).unwrap().place, tl_ledger::Place::Site("ostrell_picket.dock".into()));
    assert_eq!(money(&game, ANN), before, "fined, though cleared");

    // The port is taken, so another has to wait, and is told nothing of where it is.
    let (other, _) = come(&mut game, BOB, "Bob");
    assert!(game.ship(other).unwrap().1.docking.is_none());
    assert!(heard(&mut game, BOB).iter().any(|m| matches!(m, ToClient::Event(GameEvent::Tower { line: TowerLine::Queue { .. }, .. }))));

    // Out of Ann's way, or she would run into him when she leaves.
    game.ship_mut(other).unwrap().pose.pos += DVec3::Y * 300.0;

    let there = game.ship(item).unwrap().1.pose;
    // Plotting a burn would take her out of the station's frame, with people in the doorway.
    let to = Some(tl_world::body::CORRIN);
    assert_eq!(ask(&mut game, ANN, Action::PlotBurn { to }), Err(Refusal::Busy));
    assert_eq!(ask(&mut game, ANN, Action::PlotWick { to }), Err(Refusal::Busy));
    assert_eq!(game.ship(item).unwrap().1.pose, there);
    game.save();
    drop(game);
    let mut game = open(&disk);
    assert!(game.ship(item).unwrap().1.held, "not docked after a restart");
    game.join(ANN, "Ann").unwrap();
    fly(&mut game, 60, PilotInput::default());
    let s = game.ship(item).unwrap().1;
    assert!(s.held && s.pose.pos.distance(there.pos) < 1e-6 && mated("tern", &s.pose).unwrap().door == "door_side");

    // Off again: away from the port is to her left.
    let away = PilotInput { translate: DVec3::NEG_X, ..Default::default() };
    fly(&mut game, 30 * 20, away);
    let s = game.ship(item).unwrap().1;
    let gone = s.pose.pos.distance(there.pos);
    assert!(!s.held && s.hull == 1.0 && gone > 400.0, "{gone} away");
    assert_ne!(game.jobs().ledger().holder(item).unwrap().place, tl_ledger::Place::Site("ostrell_picket.dock".into()));
}

#[test]
fn a_dropped_connection_on_the_way_in_ends_docked() {
    let mut game = open(&MemoryStorage::new());
    let (item, _) = come(&mut game, ANN, "Ann");
    fly(&mut game, 30 * 20, auto());
    assert!(!game.ship(item).unwrap().1.held);
    game.leave(ANN);
    fly(&mut game, 30 * 120, PilotInput::default());
    let s = game.ship(item).unwrap().1;
    assert!(s.held && s.hull == 1.0 && s.vel == Default::default(), "{:?}", s.vel);
}

#[test]
fn doors_open_only_on_to_a_docked_ship_and_shut_when_she_goes() {
    let mut game = open(&MemoryStorage::new());
    let (item, ship) = come(&mut game, ANN, "Ann");
    let told = heard(&mut game, ANN);
    let arm = picket(&told);
    let (port, _) = port();
    let (inside, outside) = (DVec3::Z * -32.0, DVec3::Z * -33.8);
    let frame = port.pose.frame;
    game.join(BOB, "Bob").unwrap();
    ask(&mut game, BOB, Action::LeaveSeat).unwrap();

    // Nobody there yet: shut from the inside, but nobody is left in the collar.
    assert_eq!(use_at(&mut game, BOB, frame, inside, arm, port.door), Err(Refusal::NotAllowed));
    use_at(&mut game, BOB, frame, outside, arm, port.door).unwrap();
    use_at(&mut game, BOB, frame, outside, arm, port.door).unwrap();
    fly(&mut game, 60, PilotInput::default());

    ask(&mut game, ANN, Action::HailTower { station: port_id() }).unwrap();
    for _ in 0..200 {
        fly(&mut game, 30, auto());
    }
    assert!(game.ship(item).unwrap().1.held);
    heard(&mut game, ANN);

    ask(&mut game, ANN, Action::LeaveSeat).unwrap();
    let own = FrameId::Interior(ship);
    assert_eq!(use_at(&mut game, ANN, own, DVec3::new(-1.6, -2.05, -9.0), ship, "door_cargo"), Err(Refusal::NotAllowed), "that one leads nowhere");
    use_at(&mut game, ANN, own, AIRLOCK, ship, "door_side").unwrap();
    use_at(&mut game, ANN, frame, inside, arm, port.door).unwrap();
    // Out there is where she means to be, so nobody carries her back in.
    for _ in 0..150 {
        game.step(|_, _| Control::Foot(FootInput::default()));
    }
    let Some(Own::Person { state, .. }) = game.own_view(ANN).unwrap().1 else { panic!("still in a seat") };
    assert!(state.frame == frame && state.pos.distance(inside) < 0.1, "{} in {:?}", state.pos, state.frame);
    let told = heard(&mut game, ANN);
    assert!(doors(&told).iter().all(|d| d.2 > 0.5), "{:?}", doors(&told));

    use_at(&mut game, ANN, own, PILOT_SIDE, ship, "seat_pilot").unwrap();
    heard(&mut game, ANN);
    fly(&mut game, 30 * 4, PilotInput { translate: DVec3::NEG_X * 0.3, ..Default::default() });
    let told = heard(&mut game, ANN);
    assert!(doors(&told).contains(&(ship, "door_side", 0.0)) && doors(&told).contains(&(arm, port.door, 0.0)), "{:?}", doors(&told));
    // Not far yet, and she can come back.
    ask(&mut game, ANN, Action::HailTower { station: port_id() }).unwrap();
    assert!(game.ship(item).unwrap().1.docking.is_some());
}

fn port_id() -> u16 {
    port().1
}

/// The work that sends someone out to an outpost, taken, carried over on foot and paid.
#[test]
fn the_post_for_the_picket_is_delivered_and_paid() {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut content = Content::load(&data).unwrap();
    let def = content.jobs.get_mut("courier_post_for_the_picket").unwrap();
    assert_eq!(def.after.take().as_deref(), Some("first_delivery"), "the sack would be somebody's first");
    let pay = def.pay;
    let mut game = Game::open(MemoryStorage::new(), content, ships, 1_000).unwrap();
    game.start = Start::Flat;
    game.data = Some(data);
    game.market = Some(tl_market::MarketSpec::standard());
    Preview::open_in(Kind::Solo).for_each(|p| game.turn_on(p).unwrap());
    game.join(ANN, "Ann").unwrap();
    let hangar = scene().iter().find(|b| b.name == "corrin_hangar").unwrap();
    game.move_person(ANN, hangar.out(DVec3::new(17.4, 0.0, 3.2), DQuat::IDENTITY));
    fly(&mut game, 2, PilotInput::default());

    let offer = game.jobs().offers(ANN).into_iter().find(|o| o.def == "courier_post_for_the_picket").expect("nobody offers it").id;
    ask(&mut game, ANN, Action::AcceptJob { offer }).unwrap();
    let sack = |g: &World| g.crates().crates().next().map(|(id, c)| (id, c.pose)).unwrap();
    let (id, at) = sack(&game);
    let by = |at: Pose| Pose { pos: at.pos + at.rot * DVec3::new(0.0, 0.05, 1.1), ..at };
    game.move_person(ANN, by(at));
    ask(&mut game, ANN, Action::PickUp { item: id }).unwrap();
    let item = game.jobs().player(ANN).unwrap().first_ship;
    let hold = Pose { frame: FrameId::Interior(game.ship(item).unwrap().0), pos: DVec3::new(0.0, -2.05, -2.0), rot: DQuat::IDENTITY };
    game.move_person(ANN, hold);
    ask(&mut game, ANN, Action::Place { pose: Pose { pos: DVec3::new(1.5, -2.0, -1.8), ..hold }, strap: true }).unwrap();

    let ship = game.ship(item).unwrap().0;
    use_at(&mut game, ANN, FrameId::Interior(ship), PILOT_SIDE, ship, "seat_pilot").unwrap();

    // The flight over is tried elsewhere.
    game.tell_jobs(tl_jobs::Fact::Left { ship: item, station: "corrin" });
    game.tell_jobs(tl_jobs::Fact::Burning { ship: item });
    dock(&mut game, ANN, "Ann");
    assert_eq!(game.jobs().job(offer).unwrap().stage, 4, "only the last step is left");

    let (id, at) = sack(&game);
    game.move_person(ANN, Pose { pos: DVec3::new(0.0, -2.05, -1.8), ..at });
    ask(&mut game, ANN, Action::PickUp { item: id }).unwrap();
    let hall = scene().iter().find(|b| b.name == "ostrell_picket").unwrap();
    let there = hall.out(DVec3::new(0.0, 0.05, -3.0), DQuat::IDENTITY);
    game.move_person(ANN, there);
    let before = game.jobs().ledger().credits(ANN);
    ask(&mut game, ANN, Action::Place { pose: hall.out(DVec3::new(0.0, 0.1, -4.0), DQuat::IDENTITY), strap: false }).unwrap();
    fly(&mut game, 30, PilotInput::default());
    assert!(game.jobs().job(offer).is_none(), "not done: {:?}", game.jobs().job(offer));
    assert_eq!(game.jobs().ledger().credits(ANN) - before, pay);
}
