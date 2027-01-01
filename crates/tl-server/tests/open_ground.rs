//! "Land for me" over a moon, away from any port.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, ship::*, AccountId, FrameId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, Start};
use tl_world::{body, Environment};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

fn game(who: &[AccountId]) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    who.iter().for_each(|a| _ = game.join(*a, "Someone").unwrap());
    fly(&mut game, 60, false);
    game
}

fn fly(game: &mut Game<MemoryStorage>, ticks: u32, autoland: bool) {
    let mut p = PilotInput { gear_down: !autoland, mode: FlightMode::Air, ..Default::default() };
    p.assists.autoland = autoland;
    (0..ticks).for_each(|_| game.step(|_, _| Control::Pilot(p)));
}

fn ship(game: &Game<MemoryStorage>, who: AccountId) -> &tl_flight::ShipState {
    game.ship(game.jobs().player(who).unwrap().first_ship).unwrap().1
}

/// Puts someone's ship at rest above a moon.
fn lift(game: &mut Game<MemoryStorage>, who: AccountId, moon: u16, way: DVec3, height: f64) {
    let item = game.jobs().player(who).unwrap().first_ship;
    let pos = way.normalize() * (game.world.body(moon).unwrap().radius + game.world.height(moon, way.normalize()) + height);
    let rot = DQuat::from_rotation_arc(DVec3::Y, way.normalize());
    let s = game.ship_mut(item).unwrap();
    (s.pose, s.vel) = (Pose { frame: FrameId::Body(moon), pos, rot }, Velocity::default());
    fly(game, 5, false);
}

/// The place of the town, in the frame of its moon.
fn vantry(game: &Game<MemoryStorage>) -> DVec3 {
    game.world.anchor(body::VANTRY).unwrap().pos
}

fn until_down(game: &mut Game<MemoryStorage>, who: AccountId) -> u32 {
    let mut t = 0;
    while !ship(game, who).on_ground() {
        fly(game, 30, true);
        t += 1;
        assert!(t < 900, "never came down: {:?}", ship(game, who).pose);
    }
    t
}

#[test]
fn a_beginner_over_vantry_is_put_down_whole_where_a_base_may_stand() {
    let mut g = game(&[ANN]);
    let town = vantry(&g);
    lift(&mut g, ANN, body::ORU, town, 94_000.0);
    let fuel = ship(&g, ANN).fuel;
    fly(&mut g, 60, false);
    assert!(ship(&g, ANN).landing.is_none(), "nobody asked");
    fly(&mut g, 45, true);
    let to = ship(&g, ANN).landing.expect("somewhere to land").pos;
    assert!(to.distance(town) > 3_100.0, "too near the port for a base");
    let t = until_down(&mut g, ANN);
    fly(&mut g, 90, false);
    let s = ship(&g, ANN);
    println!("down in {t} s, {:.0} m from the mark, hull {}, fuel used {:.2}", s.pose.pos.distance(to), s.hull, (fuel - s.fuel) / ShipSpec::tern().fuel_capacity);
    assert!(s.hull > 0.99 && s.landing.is_none() && !s.faults.gear_lost);
    assert!(s.pose.up().dot(s.pose.pos.normalize()) > 0.99, "standing level");
}

#[test]
fn every_moon_has_somewhere_to_land() {
    let mut g = game(&[ANN]);
    for (moon, way) in [(body::ORU, DVec3::new(-0.95, 0.29, 0.0)), (body::ORU, DVec3::new(-0.1, -0.97, 0.25)), (3, DVec3::new(0.62, 0.39, -0.67)), (4, DVec3::new(0.43, 0.32, 0.86))] {
        lift(&mut g, ANN, moon, way, 5_000.0);
        let began = std::time::Instant::now();
        let t = until_down(&mut g, ANN);
        fly(&mut g, 60, false);
        let s = ship(&g, ANN);
        println!("moon {moon}: {t} s, hull {}, {:?} to run", s.hull, began.elapsed());
        assert!(s.hull > 0.99 && !s.faults.gear_lost && s.pose.up().dot(s.pose.pos.normalize()) > 0.98);
    }
}

#[test]
fn friends_side_by_side_get_ground_of_their_own() {
    let mut g = game(&[ANN, BOB]);
    let way = DVec3::new(-0.1, 0.96, -0.25);
    lift(&mut g, ANN, body::ORU, way, 3_000.0);
    lift(&mut g, BOB, body::ORU, way + DVec3::X * 0.0005, 3_000.0);
    fly(&mut g, 45, true);
    let marks = [ANN, BOB].map(|a| ship(&g, a).landing.unwrap().pos);
    assert!(marks[0].distance(marks[1]) > 40.0, "{marks:?}");
    until_down(&mut g, ANN);
    until_down(&mut g, BOB);
    assert!([ANN, BOB].iter().all(|a| ship(&g, *a).hull > 0.99));
}

#[test]
fn taking_over_forgets_the_ground_and_a_tower_comes_first() {
    let mut g = game(&[ANN]);
    let town = vantry(&g);
    lift(&mut g, ANN, body::ORU, town, 5_000.0);
    fly(&mut g, 45, true);
    let open = ship(&g, ANN).landing.expect("open ground");
    fly(&mut g, 45, false);
    assert!(ship(&g, ANN).landing.is_none());
    fly(&mut g, 45, true);
    g.request(ANN, TxId(1), Action::HailTower { station: body::VANTRY }).unwrap();
    fly(&mut g, 45, true);
    let pad = ship(&g, ANN).landing.expect("the pad");
    assert!(pad.pos.distance(town) < 1_000.0 && pad != open);
    fly(&mut g, 45, false);
    assert!(ship(&g, ANN).landing.is_some(), "a pad from a tower stays");
}
