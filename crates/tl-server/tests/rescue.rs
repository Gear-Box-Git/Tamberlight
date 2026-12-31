//! Ways out of trouble, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, ship::PilotInput, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::{ShipSpec, ShipState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, Start, PILOT};
use tl_world::body;

type Play = Game<MemoryStorage>;
const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

fn open(disk: &MemoryStorage) -> Play {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    game
}
fn ask(g: &mut Play, who: AccountId, action: Action) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), action)
}
fn say(g: &mut Play, who: AccountId, text: &str) -> Result<(), Refusal> {
    ask(g, who, Action::Say { channel: Channel::Nearby, text: text.into() })
}
fn run(g: &mut Play, seconds: u32) {
    (0..seconds * 30).for_each(|_| g.step(|_, _| Control::None));
}
fn fly(g: &mut Play, ticks: u32, p: PilotInput) {
    (0..ticks).for_each(|_| g.step(|_, _| Control::Pilot(p)));
}
fn item(g: &Play, who: AccountId) -> ItemId {
    g.jobs().player(who).unwrap().first_ship
}
fn ship(g: &Play, who: AccountId) -> (EntityId, ShipState) {
    g.ship(item(g, who)).map(|(id, s)| (id, s.clone())).unwrap()
}
fn place(g: &Play, who: AccountId) -> Pose {
    g.snapshot(who).unwrap().0.entities.into_iter().find(|e| e.person.is_some() && Some(e.id) == me(g, who)).unwrap().pose
}
fn me(g: &Play, who: AccountId) -> Option<EntityId> {
    match g.snapshot(who)?.1? {
        tl_sim::Own::Person { id, .. } => Some(id),
        tl_sim::Own::Ship { .. } => None,
    }
}
fn on_a_pad(g: &Play, who: AccountId, station: u16) -> bool {
    let s = ship(g, who).1;
    s.on_ground() && tl_sim::pads(station).iter().any(|p| s.pose.frame == p.frame && p.pos.distance(s.pose.pos) < 25.0)
}
fn cleared(g: &mut Play, who: AccountId) -> bool {
    g.take_out().iter().any(|(a, m)| *a == who && matches!(m, ToClient::Event(GameEvent::Tower { line: TowerLine::Cleared { .. }, .. })))
}
/// The first `n` hangars, taken by people who then leave or stay.
fn crowd(g: &mut Play, from: u128, stay: bool) -> Vec<AccountId> {
    let all: Vec<_> = (0..tl_sim::pads(body::CORRIN).len() as u128).map(|i| AccountId(from + i)).collect();
    for who in &all {
        g.join(*who, "Someone").unwrap();
        fly(g, 60, PilotInput { gear_down: true, ..Default::default() });
        if !stay {
            g.quit(*who);
        }
    }
    run(g, 7);
    all
}

#[test]
fn hangars_of_people_who_have_gone_are_given_to_those_who_are_here() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    let gone = crowd(&mut g, 2000, false);
    let parked: Vec<_> = gone.iter().map(|w| ship(&g, *w).1).collect();
    assert!(gone.iter().all(|w| on_a_pad(&g, *w, body::CORRIN)), "nothing moves while nobody needs the room");
    g.join(ANN, "Ann").unwrap();
    run(&mut g, 2);
    assert!(on_a_pad(&g, ANN, body::CORRIN));
    let out: Vec<_> = gone.iter().copied().filter(|w| !on_a_pad(&g, *w, body::CORRIN)).collect();
    assert_eq!(out.len(), 1, "only one makes way");

    // After a restart its owner finds it in a hangar again, just as it was.
    g.save();
    let mut g = open(&disk);
    let i = gone.iter().position(|w| *w == out[0]).unwrap();
    g.join(out[0], "Someone").unwrap();
    run(&mut g, 2);
    let s = ship(&g, out[0]).1;
    assert!(on_a_pad(&g, out[0], body::CORRIN) && s.hull == parked[i].hull && (s.fuel - parked[i].fuel).abs() < 1.0);
    assert!(on_a_pad(&g, ANN, body::CORRIN) || !g.has(ANN));
}

#[test]
fn a_ship_that_waits_for_a_pad_gets_one_when_an_owner_leaves() {
    let mut g = open(&MemoryStorage::new());
    let here = crowd(&mut g, 2000, true);
    g.join(ANN, "Ann").unwrap();
    run(&mut g, 2);
    assert!(!on_a_pad(&g, ANN, body::CORRIN) && here.iter().all(|w| on_a_pad(&g, *w, body::CORRIN)), "nobody who is here is moved");
    ask(&mut g, ANN, Action::HailTower { station: body::CORRIN }).unwrap();
    run(&mut g, 5);
    assert!(!cleared(&mut g, ANN));
    g.quit(here[2]);
    run(&mut g, 9);
    assert!(cleared(&mut g, ANN));
    assert!(ship(&g, ANN).1.landing.is_some());
}

#[test]
fn a_pad_promised_early_is_known_on_arrival() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    let s = item(&g, ANN);
    g.ship_mut(s).unwrap().pose.pos = DVec3::new(0.0, 60.0, -7_000.0);
    run(&mut g, 2);
    ask(&mut g, ANN, Action::HailTower { station: body::VANTRY }).unwrap();
    run(&mut g, 2);
    assert!(ship(&g, ANN).1.landing.is_none(), "too far to use it");
    let pad = tl_sim::pad_target(&g.world, body::VANTRY, 0).unwrap();
    let up = pad.pos.normalize();
    let state = g.ship_mut(s).unwrap();
    state.pose = Pose { frame: FrameId::Body(body::ORU), pos: pad.pos + up * 9_000.0, rot: DQuat::from_rotation_arc(DVec3::Y, up) };
    state.vel = Default::default();
    run(&mut g, 2);
    assert!(ship(&g, ANN).1.landing.is_some());
}

#[test]
fn a_passenger_can_land_the_ship_when_the_pilot_has_gone() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    let (id, _) = ship(&g, ANN);
    ask(&mut g, BOB, Action::LeaveSeat).unwrap();
    let beside = Pose { frame: FrameId::Interior(id), pos: DVec3::new(0.0, 1.15, -16.5), rot: DQuat::IDENTITY };
    let sit = |g: &mut Play| ask(g, BOB, Action::Interact { target: id, point: PILOT.into() });
    let s = item(&g, ANN);
    run(&mut g, 2);
    g.quit(ANN);
    run(&mut g, 7);
    g.move_person(BOB, beside);
    assert_eq!(sit(&mut g), Err(Refusal::NotAllowed), "nobody takes a parked ship");
    g.ship_mut(s).unwrap().pose.pos = DVec3::new(0.0, 60.0, -7_000.0);
    run(&mut g, 1);
    assert_eq!(sit(&mut g), Ok(()));
}

#[test]
fn a_wreck_on_its_side_lets_people_out() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    let (id, at) = ship(&g, ANN);
    let door = tl_sim::cabin::cabin("tern").unwrap().door("door_side").unwrap().pos;
    let open_it = |g: &mut Play| {
        g.move_person(ANN, Pose { frame: FrameId::Interior(id), pos: DVec3::new(door.x * 0.6, door.y, door.z), rot: DQuat::IDENTITY });
        ask(g, ANN, Action::Interact { target: id, point: "door_side".into() })
    };
    let s = item(&g, ANN);
    let state = g.ship_mut(s).unwrap();
    state.pose.pos = DVec3::new(0.0, 60.0, -7_000.0);
    assert_eq!(open_it(&mut g), Err(Refusal::NotAllowed), "not in space");

    // Dry, wrecked and with its legs torn off, on the hangar floor.
    let state = g.ship_mut(s).unwrap();
    state.pose = Pose { rot: at.pose.rot * DQuat::from_rotation_z(0.6), ..at.pose };
    (state.vel, state.hull, state.fuel, state.faults.gear_lost) = (Default::default(), 0.0, 0.0, true);
    fly(&mut g, 180, Default::default());
    assert!(!ship(&g, ANN).1.on_ground(), "it is not on its legs");
    open_it(&mut g).unwrap();
}

#[test]
fn someone_lost_is_put_back_at_home_or_aboard() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    assert_eq!(say(&mut g, ANN, "/stuck"), Err(Refusal::Busy), "sitting down");
    ask(&mut g, ANN, Action::LeaveSeat).unwrap();
    let lost = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(900.0, 40.0, 0.0), rot: DQuat::IDENTITY };
    g.move_person(ANN, lost);
    say(&mut g, ANN, "/stuck").unwrap();
    let at = place(&g, ANN);
    assert!(at.frame == FrameId::Body(body::CORRIN) && at.pos.distance(ship(&g, ANN).1.pose.pos) < 60.0, "in the flat by the ship: {at:?}");
    assert_eq!(say(&mut g, ANN, "/stuck"), Err(Refusal::Busy), "not again at once");

    let (id, s) = (ship(&g, ANN).0, item(&g, ANN));
    g.ship_mut(s).unwrap().pose.pos = DVec3::new(0.0, 60.0, -7_000.0);
    run(&mut g, 31);
    g.move_person(ANN, lost);
    say(&mut g, ANN, " /Stuck").unwrap();
    assert_eq!(place(&g, ANN).frame, FrameId::Interior(id));
}

#[test]
fn every_pad_has_a_pump_within_reach() {
    for (name, station, pump) in [("corrin_hangar", body::CORRIN, "term_ship"), ("vantry", body::VANTRY, "term_fuel")] {
        let pumps: Vec<_> = tl_sim::scene().iter().filter(|b| b.name == name).flat_map(|b| {
            b.place.points.iter().filter(|p| p.name.starts_with(pump)).map(|p| b.pose.pos + b.pose.rot * p.at)
        }).collect();
        for pad in tl_sim::pads(station) {
            let near = pumps.iter().map(|p| p.distance(pad.pos)).fold(f64::MAX, f64::min);
            assert!(near < 130.0, "{name}: {near:.0} m");
        }
    }
}

#[test]
fn a_pump_fills_the_tank_for_money_and_strands_nobody() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    fly(&mut g, 60, PilotInput { gear_down: true, ..Default::default() });
    ask(&mut g, ANN, Action::LeaveSeat).unwrap();
    let hangar = &tl_sim::scene()[0];
    let desk = hangar.place.point("term_ship").unwrap().at;
    let target = g.building_named("corrin_hangar").unwrap();
    let fill = |g: &mut Play| ask(g, ANN, Action::Interact { target, point: "term_ship".into() });
    assert_eq!(fill(&mut g), Err(Refusal::TooFar));
    g.move_person(ANN, Pose { frame: hangar.pose.frame, pos: hangar.pose.pos + hangar.pose.rot * (desk + DVec3::Y * 0.02), rot: hangar.pose.rot });
    let (s, tank) = (item(&g, ANN), ShipSpec::tern().fuel_capacity);
    let credits = |g: &Play| g.jobs().ledger().credits(ANN);

    g.ship_mut(s).unwrap().fuel = tank * 0.5;
    let before = credits(&g);
    fill(&mut g).unwrap();
    assert_eq!((ship(&g, ANN).1.fuel, before - credits(&g)), (tank, 100));
    assert_eq!(fill(&mut g), Err(Refusal::NoSpace), "full");
    assert_eq!(credits(&g), before - 100);
    // Paid and filled in one save.
    let mut again = open(&disk);
    again.join(ANN, "Ann").unwrap();
    assert_eq!((ship(&again, ANN).1.fuel, again.jobs().ledger().credits(ANN)), (tank, before - 100));

    while credits(&g) > 0 {
        g.ship_mut(s).unwrap().fuel = 0.0;
        fill(&mut g).unwrap();
    }
    g.ship_mut(s).unwrap().fuel = 0.0;
    fill(&mut g).unwrap();
    // Enough to fly home from the far end.
    let fuel = ship(&g, ANN).1.fuel;
    assert!(fuel > 0.3 * tank && fuel < 0.5 * tank);
    // On the side of Oru that faces Corrin.
    let ring = Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::ZERO, rot: DQuat::IDENTITY };
    let up = g.world.change_frame(&ring, &Default::default(), FrameId::Body(body::ORU), g.tick()).unwrap().0.pos.normalize();
    let far = g.world.body(body::ORU).unwrap().radius + 100_000.0;
    let state = g.ship_mut(s).unwrap();
    state.pose = Pose { frame: FrameId::Body(body::ORU), pos: up * far, rot: DQuat::from_rotation_arc(DVec3::Y, up) };
    state.fuel = fuel * 0.8; // some goes on the climb
    let id = ship(&g, ANN).0;
    g.move_person(ANN, Pose { frame: FrameId::Interior(id), pos: DVec3::new(0.0, 1.15, -16.5), rot: DQuat::IDENTITY });
    ask(&mut g, ANN, Action::Interact { target: id, point: PILOT.into() }).unwrap();
    assert_eq!(ask(&mut g, ANN, Action::PlotBurn { to: Some(body::CORRIN) }), Ok(()));
}
