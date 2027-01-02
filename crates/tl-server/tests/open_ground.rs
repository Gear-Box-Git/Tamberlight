//! "Land for me" over a moon, away from any port.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_bases::{Survey, FUEL};
use tl_core::{make::MakeAsk, msg::*, ship::*, AccountId, FrameId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Asset, Entry, Holder, MemoryStorage, MINT};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_world::{body, Environment};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

fn opened(disk: &MemoryStorage, now: u64) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, now).unwrap();
    game.start = Start::Seat;
    game
}

fn game(who: &[AccountId]) -> Game<MemoryStorage> {
    let mut game = opened(&MemoryStorage::new(), 1_000);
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

/// A base of Ann's on level ground of Oru, `way` from the middle of the moon, and where it stands.
fn settle(g: &mut Game<MemoryStorage>, way: DVec3) -> (u64, DVec3) {
    g.turn_on(Preview::Bases).unwrap();
    g.give(TxId(900), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 10_000));
    lift(g, ANN, body::ORU, way, 3_000.0);
    until_down(g, ANN);
    fly(g, 60, false);
    g.request(ANN, TxId(901), Action::Make(MakeAsk::Claim { name: "Two Lamps".into(), heading: 0.0, company: false })).unwrap();
    let homes = g.making().unwrap().homes().unwrap().bases();
    let (id, b) = homes.bases().next().unwrap();
    (id, Survey::place(&b.spot, b.level, DVec3::ZERO))
}

/// `far` metres over the ground from a place on Oru.
fn off(g: &Game<MemoryStorage>, at: DVec3, far: f64) -> DVec3 {
    let up = at.normalize();
    DQuat::from_axis_angle(up.any_orthonormal_vector(), far / g.world.body(body::ORU).unwrap().radius) * up
}

#[test]
fn land_for_me_goes_home_to_a_base_near_by_or_asked_for() {
    let mut g = game(&[ANN]);
    let (base, home) = settle(&mut g, DVec3::new(-0.1, 0.96, -0.25));
    for (far, high, asked) in [(4_000.0, 2_000.0, false), (30_000.0, 94_000.0, false), (60_000.0, 94_000.0, true), (150_000.0, 94_000.0, true), (80_000.0, 3_000.0, true), (250_000.0, 3_000.0, true)] {
        let way = off(&g, home, far);
        lift(&mut g, ANN, body::ORU, way, high);
        let item = g.jobs().player(ANN).unwrap().first_ship;
        g.ship_mut(item).unwrap().fuel = 24_000.0;
        if asked {
            g.request(ANN, TxId(far as u128 + high as u128), Action::Make(MakeAsk::Course { base })).unwrap();
        }
        let t = until_down(&mut g, ANN);
        fly(&mut g, 60, false);
        let s = ship(&g, ANN);
        println!("{far} m off, {high} up: {t} s, {:.0} m from the base, hull {}, fuel used {:.2}", s.pose.pos.distance(home), s.hull, 1.0 - s.fuel / 24_000.0);
        assert!(s.hull > 0.99 && (75.0..160.0).contains(&s.pose.pos.distance(home)));
    }
}

/// The same ship and base after so many minutes with the server off.
fn later(g: Game<MemoryStorage>, disk: &MemoryStorage, now: &mut u64, minutes: u64) -> Game<MemoryStorage> {
    drop(g);
    *now += minutes * 60;
    let mut g = opened(disk, *now);
    g.turn_on(Preview::Bases).unwrap();
    g.join(ANN, "Ann").unwrap();
    fly(&mut g, 120, false);
    g
}

#[test]
fn a_base_with_a_pad_takes_the_ship_and_fills_it_up() {
    let (disk, mut now) = (MemoryStorage::new(), 1_000);
    let mut g = opened(&disk, now);
    g.join(ANN, "Ann").unwrap();
    fly(&mut g, 60, false);
    let (base, home) = settle(&mut g, DVec3::new(-0.1, 0.96, -0.25));
    let store = g.making().unwrap().homes().unwrap().bases().holder(base).unwrap();
    for (n, (good, kg)) in [("hull_plate", 11_000), ("copper_wire", 1_000), ("fine_steel", 2_500), ("resin", 500), ("salvaged_circuits", 60), (FUEL, 3_000)].into_iter().enumerate() {
        g.give(TxId(950 + n as u128), &Entry::transfer(Holder::wallet(MINT), store.clone(), Asset::Bulk(good.into()), kg));
    }
    let fuel_left = |g: &Game<MemoryStorage>| g.jobs().ledger().balance(&store, &Asset::Bulk(FUEL.into()));
    // She stands beside the plot, clear of the building site.
    let beside = off(&g, home, 90.0);
    lift(&mut g, ANN, body::ORU, beside, 30.0);
    until_down(&mut g, ANN);
    let ask = |g: &mut Game<MemoryStorage>, n: u128, what: MakeAsk| g.request(ANN, TxId(n), Action::Make(what)).unwrap();
    let place = |module: &str, x, z| MakeAsk::Place { module: module.into(), x, z, turn: 0 };
    ask(&mut g, 960, place("generator", 0, 0));
    ask(&mut g, 961, place("store", 0, 4));
    ask(&mut g, 962, place("landing_pad", 4, 4));
    assert_eq!(g.request(ANN, TxId(963), Action::Make(place("rover_bay", 0, 10))), Err(Refusal::Gone), "there are no rovers yet");
    g.save();
    g = later(g, &disk, &mut now, 400);
    ask(&mut g, 964, MakeAsk::Upgrade { id: 3 });
    g.save();
    g = later(g, &disk, &mut now, 400);

    let item = g.jobs().player(ANN).unwrap().first_ship;
    for (stock, filled) in [(true, 1.0), (false, 0.0)] {
        let way = off(&g, home, 3_000.0);
        lift(&mut g, ANN, body::ORU, way, 2_000.0);
        g.ship_mut(item).unwrap().fuel = 12_000.0;
        if !stock {
            let rest = fuel_left(&g);
            g.give(TxId(970), &Entry::transfer(store.clone(), Holder::wallet(MINT), Asset::Bulk(FUEL.into()), rest));
        }
        let had = fuel_left(&g);
        until_down(&mut g, ANN);
        let down = ship(&g, ANN).fuel;
        fly(&mut g, 90, false);
        let (s, used) = (ship(&g, ANN), had - fuel_left(&g));
        println!("{:.1} m from the plot's middle, fuel {down} then {}, {used} kg from the store, hull {}", s.pose.pos.distance(home), s.fuel, s.hull);
        assert!(s.pose.pos.distance(home) < 15.0 && s.hull > 0.99, "on the pad");
        if filled > 0.0 {
            assert!(s.fuel > 23_900.0 && (1_000..1_400).contains(&used));
        } else {
            assert!(s.fuel <= down && used == 0);
        }
    }
}

/// From behind a moon the ship goes round it, and then on, without being asked twice.
#[test]
fn a_course_from_the_far_side_of_a_moon_goes_round_it() {
    let mut g = game(&[ANN]);
    let to = |g: &Game<MemoryStorage>, b: u16| g.world.body_pose(b, g.tick()).pos;
    let away = to(&g, body::ORU) - to(&g, body::CORRIN);
    let behind = g.world.body_pose(body::ORU, g.tick()).rot.inverse() * away.normalize();
    lift(&mut g, ANN, body::ORU, behind, 96_000.0);
    g.request(ANN, TxId(700), Action::PlotBurn { to: Some(body::CORRIN) }).unwrap();
    let (mut burns, mut lit) = (0, false);
    for _ in 0..30 * 600 {
        let levers = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
        g.step(|_, _| Control::Pilot(levers));
        let now = ship(&g, ANN).burn.is_some_and(|b| b.elapsed.is_some());
        burns += i32::from(now && !lit);
        lit = now;
        if burns == 2 && !now {
            break;
        }
    }
    let s = ship(&g, ANN);
    let (at, _) = g.world.change_frame(&s.pose, &s.vel, FrameId::System, g.tick()).unwrap();
    let far = at.pos.distance(to(&g, body::CORRIN));
    assert!(burns == 2 && far < 20_000.0, "{burns} burns, {far} m from the Ring, {} left", s.fuel / 24_000.0);
}

/// Whoever puts up a bed wakes in it when they die near by, and nowhere near it when they die far away.
#[test]
fn a_bed_in_a_base_wakes_its_owner() {
    let (disk, mut now) = (MemoryStorage::new(), 1_000);
    let mut g = opened(&disk, now);
    g.join(ANN, "Ann").unwrap();
    fly(&mut g, 60, false);
    let (base, home) = settle(&mut g, DVec3::new(-0.1, 0.96, -0.25));
    assert_eq!(g.may_leave(&[ANN]), Err(Refusal::Busy), "her land is on this server");
    let store = g.making().unwrap().homes().unwrap().bases().holder(base).unwrap();
    for (n, (good, kg)) in [("hull_plate", 40), ("suit_cloth", 60)].into_iter().enumerate() {
        g.give(TxId(950 + n as u128), &Entry::transfer(Holder::wallet(MINT), store.clone(), Asset::Bulk(good.into()), kg));
    }
    g.request(ANN, TxId(960), Action::Make(MakeAsk::Place { module: "tent".into(), x: 2, z: 2, turn: 0 })).unwrap();
    g.save();
    drop(g);
    now += 600;
    let mut g = opened(&disk, now);
    g.start = Start::Flat;
    g.turn_on(Preview::Bases).unwrap();
    g.turn_on(Preview::Fight).unwrap();
    g.join(ANN, "Ann").unwrap();
    fly(&mut g, 30, false);
    for (far, here) in [(300.0, true), (20_000.0, true), (90_000.0, false)] {
        let up = off(&g, home, far);
        let pos = up * (g.world.body(body::ORU).unwrap().radius + g.world.height(body::ORU, up) + 0.1);
        g.move_person(ANN, Pose { frame: FrameId::Body(body::ORU), pos, rot: DQuat::from_rotation_arc(DVec3::Y, up) });
        fly(&mut g, 3, false);
        g.take_out();
        g.with_fight(|f, h| f.harm_for_test(h, ANN, None, tl_core::person::Limb::Head, 400.0));
        let woke = (0..30 * 16).find_map(|_| {
            fly(&mut g, 1, false);
            g.take_out().into_iter().find_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(tl_core::fight::FightEvent::Woke { place })) = m { Some(place) } else { None })
        });
        assert_eq!(woke.as_deref() == Some("Two Lamps"), here, "{far} m away, woke in {woke:?}");
        if here {
            fly(&mut g, 60, false);
            let Some(tl_sim::Own::Person { state, .. }) = g.snapshot(ANN).unwrap().1 else { panic!("on foot") };
            assert!(state.pos.distance(home) < 60.0, "{} m from the middle of the base", state.pos.distance(home));
        }
    }
}

/// It used to swap between diving and braking on the way, and a ship that came with a first base had
/// nothing left to fly home on.
#[test]
fn coming_down_from_orbit_leaves_enough_to_fly_home() {
    let spec = ShipSpec::tern();
    for drift in [0.0, 130.0] {
        let mut g = game(&[ANN]);
        let town = vantry(&g);
        lift(&mut g, ANN, body::ORU, town, 94_000.0);
        let item = g.jobs().player(ANN).unwrap().first_ship;
        let s = g.ship_mut(item).unwrap();
        s.fuel = spec.fuel_capacity;
        s.vel.linear = town.normalize().any_orthonormal_vector() * drift;
        until_down(&mut g, ANN);
        let used = 1.0 - ship(&g, ANN).fuel / spec.fuel_capacity;
        println!("drifting at {drift} m/s: {used:.2} of the tank");
        assert!(used < 0.35, "{used:.2} of the tank, from a drift of {drift} m/s");
    }
}
