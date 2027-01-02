//! Ways out of trouble, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, ship::PilotInput, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::{ShipSpec, ShipState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, Start, PILOT};
use tl_world::{body, Environment as _};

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
fn on_a_pad(g: &Play, who: AccountId, station: u16) -> bool {
    let s = ship(g, who).1;
    s.on_ground() && tl_sim::pads(station).iter().any(|p| s.pose.frame == p.frame && p.pos.distance(s.pose.pos) < 25.0)
}
fn cleared(g: &mut Play, who: AccountId) -> bool {
    g.take_out().iter().any(|(a, m)| *a == who && matches!(m, ToClient::Event(GameEvent::Tower { line: TowerLine::Cleared { .. }, .. })))
}
/// Every hangar a Tern fits, taken by people who then leave or stay.
fn crowd(g: &mut Play, from: u128, stay: bool) -> Vec<AccountId> {
    let room = tl_sim::pad_list(body::CORRIN).iter().filter(|p| p.size >= tl_sim::Size::of(&ShipSpec::tern())).count();
    let all: Vec<_> = (0..room as u128).map(|i| AccountId(from + i)).collect();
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

    // After a restart its owner has it brought up again, just as it was.
    g.save();
    let mut g = open(&disk);
    let i = gone.iter().position(|w| *w == out[0]).unwrap();
    g.join(out[0], "Someone").unwrap();
    let it = item(&g, out[0]);
    ask(&mut g, out[0], Action::Ships(tl_core::calls::ShipAsk::Call { ship: it, at_most: 0 })).unwrap();
    run(&mut g, 10);
    let s = ship(&g, out[0]).1;
    assert!(on_a_pad(&g, out[0], body::CORRIN) && s.hull == parked[i].hull && (s.fuel - parked[i].fuel).abs() < 1.0);
    assert!(on_a_pad(&g, ANN, body::CORRIN) || !g.has(ANN));
}

#[test]
fn a_ship_that_waits_for_a_pad_gets_one_when_an_owner_leaves() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    g.ship_mut(item(&g, ANN)).unwrap().pose.pos = DVec3::new(0.0, 60.0, -3_000.0);
    run(&mut g, 2);
    let here = crowd(&mut g, 2000, true);
    assert!(here.iter().all(|w| on_a_pad(&g, *w, body::CORRIN)));
    ask(&mut g, ANN, Action::HailTower { station: body::CORRIN }).unwrap();
    run(&mut g, 5);
    assert!(!cleared(&mut g, ANN));
    assert!(here.iter().all(|w| on_a_pad(&g, *w, body::CORRIN)), "nobody who is with their ship is moved");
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
    state.pose = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(0.0, 3_000.0, 0.0), rot: DQuat::IDENTITY };
    assert_eq!(open_it(&mut g), Err(Refusal::NotAllowed), "not high up in the air");

    // Dry, wrecked and with its legs torn off, on the hangar floor.
    let state = g.ship_mut(s).unwrap();
    state.pose = Pose { rot: at.pose.rot * DQuat::from_rotation_z(0.6), ..at.pose };
    (state.vel, state.hull, state.fuel, state.faults.gear_lost) = (Default::default(), 0.0, 0.0, true);
    fly(&mut g, 180, Default::default());
    assert!(!ship(&g, ANN).1.on_ground(), "it is not on its legs");
    open_it(&mut g).unwrap();
}

#[test]
fn every_pad_has_a_pump_within_reach() {
    for station in [body::CORRIN, body::VANTRY] {
        for (i, pad) in tl_sim::pad_list(station).iter().enumerate() {
            // A hangar has its own. Under the open sky it is one of the town's.
            let built = |n: usize, b: &tl_sim::Built| pad.bay.map_or(b.name == "vantry", |own| own == n);
            let pumps = tl_sim::scene().iter().enumerate().filter(|(n, b)| built(*n, b)).flat_map(|(_, b)| {
                b.place.points.iter().filter(|p| p.name == "term_ship" || p.name.starts_with("term_fuel")).map(|p| b.pose.pos + b.pose.rot * p.at)
            });
            let near = pumps.map(|p| p.distance(pad.pose.pos)).fold(f64::MAX, f64::min);
            assert!(near < 130.0, "{station}, {}: {near:.0} m", i + 1);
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
    // Enough for either trip: Corrin to Vantry burns about 20,000 kg.
    let fuel = ship(&g, ANN).1.fuel;
    assert!(fuel > 21_000.0 && fuel < tank, "{fuel}");

    // A tow leaves as much, or the ship would run dry again on its next trip.
    let state = g.ship_mut(s).unwrap();
    (state.fuel, state.faults.gear_lost) = (0.0, true);
    ask(&mut g, ANN, Action::Say { channel: tl_core::msg::Channel::Nearby, text: "/tow".into() }).unwrap();
    fly(&mut g, 60, PilotInput { gear_down: true, ..Default::default() });
    let state = ship(&g, ANN).1;
    assert!(state.fuel > 21_000.0 && !state.faults.gear_lost && state.on_ground(), "{state:?}");
}

#[test]
fn a_ship_by_a_pump_is_filled_from_inside_for_the_same_money() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    fly(&mut g, 60, PilotInput { gear_down: true, ..Default::default() });
    let (s, tank) = (item(&g, ANN), ShipSpec::tern().fuel_capacity);
    let (id, down) = ship(&g, ANN);
    let credits = |g: &Play, who| g.jobs().ledger().credits(who);
    let fill = |g: &mut Play, who| ask(g, who, Action::Interact { target: id, point: "fill_tank".into() });
    let inside = Pose { frame: FrameId::Interior(id), pos: DVec3::new(0.0, 1.15, -16.5), rot: DQuat::IDENTITY };

    // From the pilot's seat, and then on foot.
    for on_foot in [false, true] {
        if on_foot {
            ask(&mut g, ANN, Action::LeaveSeat).unwrap();
            g.move_person(ANN, inside);
        }
        g.ship_mut(s).unwrap().fuel = tank * 0.5;
        let before = credits(&g, ANN);
        fill(&mut g, ANN).unwrap();
        assert_eq!((ship(&g, ANN).1.fuel, before - credits(&g, ANN)), (tank, 100));
        assert_eq!(fill(&mut g, ANN), Err(Refusal::NoSpace), "full");
    }

    // Not by a guest, nor from outside.
    g.ship_mut(s).unwrap().fuel = tank * 0.5;
    g.move_person(BOB, inside);
    let before = (credits(&g, ANN), credits(&g, BOB));
    assert_eq!(fill(&mut g, BOB), Err(Refusal::NotAllowed));
    let hangar = &tl_sim::scene()[0];
    let desk = hangar.place.point("term_ship").unwrap().at;
    g.move_person(ANN, Pose { frame: hangar.pose.frame, pos: hangar.pose.pos + hangar.pose.rot * desk, rot: hangar.pose.rot });
    assert_eq!(fill(&mut g, ANN), Err(Refusal::TooFar), "not aboard");

    // Nor in flight, nor down where there is no pump.
    g.move_person(ANN, inside);
    g.ship_mut(s).unwrap().pose.pos = down.pose.pos + down.pose.rot * DVec3::Y * 5.0;
    g.ship_mut(s).unwrap().telemetry.feet_down = 0;
    assert!(!ship(&g, ANN).1.on_ground());
    assert_eq!(fill(&mut g, ANN), Err(Refusal::TooFar), "off the floor");
    let state = g.ship_mut(s).unwrap();
    (state.telemetry, state.pose) = (down.telemetry, Pose { pos: down.pose.pos + DVec3::X * 5_000.0, ..down.pose });
    assert!(ship(&g, ANN).1.on_ground());
    assert_eq!(fill(&mut g, ANN), Err(Refusal::TooFar), "no pump");
    assert_eq!((credits(&g, ANN), credits(&g, BOB)), before, "nobody paid");
}

#[test]
fn someone_who_dropped_out_makes_room_on_a_full_server_but_may_come_back_first() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    assert!(!g.free_a_place(), "both are here");
    g.leave(BOB);
    run(&mut g, 50);
    assert!(!g.free_a_place(), "Bob may only have lost the line");
    run(&mut g, 12);
    assert!(g.free_a_place());
    run(&mut g, 1);
    assert!(g.has(ANN) && !g.has(BOB));
    g.join(BOB, "Bob").unwrap();
}

/// Ann with the crate of her first job in her hands, and where it was.
fn with_crate(g: &mut Play) -> (EntityId, Pose) {
    let offer = g.jobs().offers(ANN).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
    ask(g, ANN, Action::AcceptJob { offer }).unwrap();
    let (id, at) = g.crates().crates().map(|(id, c)| (id, c.pose)).next().unwrap();
    g.move_person(ANN, at);
    ask(g, ANN, Action::PickUp { item: id }).unwrap();
    (id, at)
}

#[test]
fn a_crate_under_a_landing_ship_is_moved_aside() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    let (id, _) = with_crate(&mut g);
    let s = item(&g, ANN);
    let stand = ship(&g, ANN).1.pose;
    let foot = ShipSpec::tern().gear.feet.iter().max_by(|a, b| a.z.total_cmp(&b.z)).copied().unwrap();
    g.ship_mut(s).unwrap().pose.pos += stand.up() * 5.0;
    let under = stand.pos + stand.rot * foot;
    g.move_person(ANN, Pose { pos: under + stand.rot * DVec3::Z * 1.3, ..stand });
    ask(&mut g, ANN, Action::Place { pose: Pose { pos: under + stand.up() * 0.3, ..stand }, strap: false }).unwrap();
    run(&mut g, 12);
    assert!(ship(&g, ANN).1.on_ground());
    let c = g.crates().get(id).unwrap().pose;
    let far = c.pos.distance(under);
    assert!((0.7..4.0).contains(&far) && (c.pos - under).dot(stand.up()).abs() < 0.3, "{far} m off, at {}", c.pos);
}

#[test]
fn a_crate_in_hand_when_the_server_dies_stands_on_the_floor_after() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    let (_, floor) = with_crate(&mut g);
    // In the middle of a jump.
    g.move_person(ANN, Pose { pos: floor.pos + floor.up() * 0.9, ..floor });
    g.save();
    let rests = floor.pos;
    drop(g);
    let g = open(&disk);
    let c = g.crates().crates().next().unwrap().1;
    assert!(c.held.is_none() && (c.pose.pos - rests).dot(floor.up()).abs() < 0.1, "{} but the floor is at {rests}", c.pose.pos);
}

#[test]
fn a_crate_let_go_of_does_not_end_inside_another() {
    let mut g = open(&MemoryStorage::new());
    let mut spot = None;
    for who in [ANN, BOB] {
        g.join(who, "Ann").unwrap();
        let offer = g.jobs().offers(who).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
        ask(&mut g, who, Action::AcceptJob { offer }).unwrap();
        let (id, at) = g.crates().crates().filter(|(_, c)| c.held.is_none()).map(|(id, c)| (id, c.pose)).last().unwrap();
        g.move_person(who, at);
        ask(&mut g, who, Action::PickUp { item: id }).unwrap();
        g.move_person(who, *spot.get_or_insert(at));
        g.quit(who);
        run(&mut g, 7);
    }
    let at: Vec<_> = g.crates().crates().map(|(_, c)| c.pose.pos).collect();
    assert!(at.len() == 2 && at[0].distance(at[1]) > 0.5, "{at:?}");
}

/// Ann's ship drifts in space and she stands by a door of it.
fn adrift(g: &mut Play, door: &str) -> EntityId {
    let s = item(g, ANN);
    ask(g, ANN, Action::LeaveSeat).unwrap();
    let state = g.ship_mut(s).unwrap();
    (state.pose.pos, state.vel) = (DVec3::new(0.0, 60.0, -7_000.0), Default::default());
    let id = ship(g, ANN).0;
    let sill = tl_sim::cabin::cabin("tern").unwrap().door(door).unwrap().pos;
    // A step into the middle of the ship from an outside door, or beside an inner one.
    let at = if door == "door_side" { sill - DVec3::X * 1.2 } else { sill + DVec3::X * 1.2 };
    g.move_person(ANN, Pose { frame: FrameId::Interior(id), pos: at + DVec3::Y * 0.02, rot: DQuat::IDENTITY });
    id
}
fn heard(g: &mut Play, name: &str) -> Vec<f32> {
    let all = g.take_out().into_iter().filter(|(a, _)| *a == ANN);
    all.filter_map(|(_, m)| if let ToClient::Event(GameEvent::PointChanged { point, open, .. }) = m { (point == name).then_some(open) } else { None }).collect()
}

#[test]
fn the_airlock_opens_to_space_once_it_is_empty_and_stays_so_in_the_save() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    let id = adrift(&mut g, "door_side");
    run(&mut g, 1);
    g.take_out();
    ask(&mut g, ANN, Action::Interact { target: id, point: "door_side".into() }).unwrap();
    assert_eq!(heard(&mut g, "wait_door_side"), [1.0]);
    run(&mut g, 3);
    assert_eq!(heard(&mut g, "door_side"), [0.0; 0], "not while there is air in the lock");
    run(&mut g, 5);
    let told: Vec<_> = g.take_out().into_iter().filter_map(|(_, m)| if let ToClient::Event(GameEvent::PointChanged { point, open, .. }) = m { Some((point, open)) } else { None }).collect();
    let has = |p: &str, v: f32| told.contains(&(p.to_owned(), v));
    assert!(has("door_side", 1.0) && has("wait_door_side", 0.0) && has("air_airlock", 0.0), "{told:?}");

    g.save();
    let mut again = open(&disk);
    again.join(ANN, "Ann").unwrap();
    run(&mut again, 1);
    let air = heard(&mut again, "air_airlock");
    assert!(air.first().is_some_and(|p| *p < 0.2), "{air:?}");
}

#[test]
fn the_cargo_door_warns_before_it_empties_the_hold() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    let id = adrift(&mut g, "door_cargo");
    run(&mut g, 1);
    g.take_out();
    let door = |g: &mut Play| ask(g, ANN, Action::Interact { target: id, point: "door_cargo".into() });
    door(&mut g).unwrap();
    assert_eq!(heard(&mut g, "warn_door_cargo"), [1.0]);
    run(&mut g, 2);
    door(&mut g).unwrap();
    run(&mut g, 14);
    assert_eq!(heard(&mut g, "door_cargo"), [1.0]);
    // Near the ground, or at speed through air, nothing opens.
    g.ship_mut(item(&g, ANN)).unwrap().pose = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(0.0, 3_000.0, 0.0), rot: DQuat::IDENTITY };
    run(&mut g, 1);
    assert_eq!(heard(&mut g, "door_cargo"), [0.0]);
    assert_eq!(door(&mut g), Err(Refusal::NotAllowed));
}

#[test]
fn a_crate_let_go_of_in_the_sky_goes_back_but_one_dropped_off_a_roof_lands_below() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    let (id, began) = with_crate(&mut g);
    let world = tl_world::World::tamber();
    let way = DVec3::new(0.2, 1.0, 0.3).normalize();
    let ground = world.body(body::ORU).unwrap().radius + world.height(body::ORU, way);
    // Whichever way up she floats.
    let over = |high: f64| Pose { frame: FrameId::Body(body::ORU), pos: way * (ground + high), rot: DQuat::from_rotation_x(2.0) };
    let falling = over(60_000.0);
    g.move_person(ANN, falling);
    let front = Pose { pos: falling.pos + falling.forward(), ..falling };
    assert_eq!(ask(&mut g, ANN, Action::Place { pose: front, strap: false }), Err(Refusal::NotAllowed), "she holds on to it");
    g.quit(ANN);
    run(&mut g, 10);
    let c = g.crates().get(id).unwrap();
    let site = |g: &Play| g.jobs().ledger().holder(c.item).unwrap().place.clone();
    assert!(c.held.is_none() && c.pose.frame == began.frame && site(&g) == tl_ledger::Place::Site("corrin.hangar".into()), "{:?} {:?}", c.pose, site(&g));

    g.join(ANN, "Ann").unwrap();
    g.move_person(ANN, c_pose(&g, id));
    ask(&mut g, ANN, Action::PickUp { item: id }).unwrap();
    let falling = over(20.0);
    g.move_person(ANN, falling);
    ask(&mut g, ANN, Action::Place { pose: Pose { pos: falling.pos + falling.forward(), ..falling }, strap: false }).unwrap();
    let at = c_pose(&g, id);
    let high = at.pos.length() - ground;
    assert!(at.frame == FrameId::Body(body::ORU) && high.abs() < 0.5 && at.up().dot(way) > 0.99, "{high} m up, {at:?}");
}
fn c_pose(g: &Play, id: EntityId) -> Pose {
    g.crates().get(id).unwrap().pose
}

#[test]
fn the_first_crate_comes_to_the_hangar_its_owner_lands_in() {
    let mut g = open(&MemoryStorage::new());
    for who in [2_001, 2_002].map(AccountId) {
        g.join(who, "Someone").unwrap();
    }
    let eve = AccountId(2_003);
    g.join(eve, "Eve").unwrap();
    run(&mut g, 1);
    let hers = item(&g, eve);
    // Her ship is out in space, and she takes the job from there.
    let away = Pose { pos: DVec3::new(0.0, 60.0, -3_000.0), ..ship(&g, eve).1.pose };
    g.ship_mut(hers).unwrap().pose = away;
    run(&mut g, 1);
    let offer = g.jobs().offers(eve).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
    ask(&mut g, eve, Action::AcceptJob { offer }).unwrap();
    run(&mut g, 1);
    let crate_ = |g: &Play| g.crates().crates().map(|(_, c)| c.pose.pos).next().unwrap();
    let began = crate_(&g);
    // She lands in another hangar than the crate's: the free one that is furthest from it.
    let free = tl_sim::pad_list(body::CORRIN)[2..8].iter().map(|p| p.pose);
    let to = free.max_by(|a, b| a.pos.distance(began).total_cmp(&b.pos.distance(began))).unwrap();
    let parked = Pose { pos: to.pos + to.up() * ShipSpec::tern().standing_height(), ..to };
    let state = g.ship_mut(hers).unwrap();
    (state.pose, state.vel) = (parked, Default::default());
    run(&mut g, 2);
    let now = crate_(&g);
    assert!(now.distance(parked.pos) < 40.0 && now.distance(began) > 50.0, "{began} to {now}, she is at {}", parked.pos);
    run(&mut g, 2);
    assert_eq!(crate_(&g), now, "and it stays there");
}

#[test]
fn asking_for_tows_over_and_over_does_not_fill_the_save() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    run(&mut g, 1);
    let s = item(&g, ANN);
    let tow = |g: &mut Play| {
        // A wreck both outside and in: the systems say what the hull is worth.
        let id = g.ship(s).unwrap().0;
        g.combat_mut().unwrap().systems_mut(id).unwrap().hull = 0.0;
        g.ship_mut(s).unwrap().hull = 0.0;
        ask(g, ANN, Action::Say { channel: Channel::Nearby, text: "/tow".into() })
    };
    let written = |g: &mut Play| {
        let before = g.jobs().ledger().credits(ANN);
        let n = (0..40).filter(|_| tow(g).is_ok()).count();
        (n, before - g.jobs().ledger().credits(ANN))
    };
    let (towed, paid) = written(&mut g);
    assert!((3..20).contains(&towed) && paid > 0, "{towed} tows for {paid}");
    assert_eq!(tow(&mut g), Err(Refusal::Busy));

    // With nothing left it is free, still limited, and nothing is written.
    let all = g.jobs().ledger().credits(ANN);
    g.give(TxId(77), &tl_ledger::Entry::credits(tl_ledger::Holder::wallet(ANN), tl_ledger::Holder::wallet(tl_ledger::MINT), all));
    run(&mut g, 61);
    let history = || tl_ledger::Ledger::open(disk.clone()).unwrap().history(ANN, 1_000).unwrap().len();
    let was = history();
    let (towed, paid) = written(&mut g);
    assert!(towed >= 3 && paid == 0, "{towed} tows for {paid}");
    assert_eq!(history(), was);
}
