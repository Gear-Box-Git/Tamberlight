//! A player with only what is on in every world visits outposts: what they can use there works, and a ship
//! that cannot leave is fetched. A file of its own, because outposts are there for the whole program.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, AccountId, EntityId, FrameId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Ctx, Jobs};
use tl_ledger::{Ledger, MemoryStorage};
use tl_market::MarketSpec;
use tl_server::{game::{Game, Start}, preview::Preview, save::Kind};
use tl_sim::{scene, Built};
use tl_world::body;

type G = Game<MemoryStorage>;
const ANN: AccountId = AccountId(7_000);

fn open(disk: &MemoryStorage) -> G {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let content = || Content::load(&data).unwrap();
    let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), content()).unwrap();
    j.new_player(ANN).unwrap();
    let ship = j.player(ANN).unwrap().first_ship;
    j.grant(Ctx::new(TxId(1), 1), ANN, 5_000).unwrap();
    j.stock(Ctx::new(TxId(2), 1), ANN, "mail_sack", 1, ship, 8).unwrap();
    drop(j);
    let mut g = Game::open(disk.clone(), content(), ships, 1_000).unwrap();
    g.start = Start::Flat;
    g.data = Some(data);
    g.market = Some(MarketSpec::standard());
    for p in Preview::open_in(Kind::Solo) {
        g.turn_on(p).unwrap();
    }
    g.join(ANN, "Ann").unwrap();
    g
}
fn run(g: &mut G, seconds: u32) {
    (0..seconds * 30).for_each(|_| g.step(|_, _| Control::None));
}
fn ask(g: &mut G, action: Action) -> Result<(), Refusal> {
    g.request(ANN, TxId(rand::random()), action)
}
fn id(b: &Built) -> u16 {
    if let FrameId::Body(id) = b.pose.frame { id } else { panic!() }
}
/// Their ship on a pad there, at rest. The torn hull at False Bottom is too narrow for a Tern.
fn land(g: &mut G, b: &Built) -> bool {
    if b.name == "false_bottom" {
        return false;
    }
    // In a hangar, on its own pad.
    let all = tl_sim::pad_list(id(b));
    let Some(pad) = all.iter().find(|p| p.bay.map(|i| &scene()[i].pose) == b.bay.map(|_| &b.pose)).map(|p| p.pose) else { return false };
    let item = g.jobs().player(ANN).unwrap().first_ship;
    let at = Pose { pos: pad.pos + pad.up() * (ShipSpec::tern().standing_height() - 0.05), ..pad };
    let frame = tl_sim::frame_for(&g.world, &at, false, g.tick());
    let at = g.world.change_frame(&at, &Velocity::default(), frame, g.tick()).unwrap().0;
    let s = g.ship_mut(item).unwrap();
    (s.pose, s.vel, s.visible.gear) = (at, Velocity::default(), 1.0);
    true
}
fn say(text: &str) -> Action {
    Action::Say { channel: Channel::Nearby, text: text.into() }
}

#[test]
fn every_pump_and_job_board_at_an_outpost_works() {
    let mut g = open(&MemoryStorage::new());
    let item = g.jobs().player(ANN).unwrap().first_ship;
    let mut places = Vec::<(String, Pose, EntityId)>::new(); // hangars of one kind share a name
    let (mut pumps, mut boards, mut bad) = (0, 0, vec![]);
    for b in scene().iter().filter(|b| b.is_outpost()) {
        let there = land(&mut g, b);
        for p in b.place.points.iter().filter(|p| p.kind == "terminal") {
            let pump = p.name.starts_with("term_fuel") || p.name == "term_ship";
            if !pump && !p.name.starts_with("term_jobs") {
                continue;
            }
            g.move_person(ANN, b.out(p.at, DQuat::IDENTITY));
            g.ship_mut(item).unwrap().fuel = 300.0;
            g.ship_mut(item).unwrap().hull = 1.0;
            run(&mut g, 1);
            let told = g.take_out();
            for (_, m) in &told {
                if let ToClient::Spawn { id, kind: EntityKind::Place { name }, pose, .. } = m {
                    places.push((name.clone(), *pose, *id));
                }
            }
            if pump && there {
                pumps += 1;
                let asked = ask(&mut g, Action::Interact { target: places.iter().rev().find(|(n, at, _)| n == b.name && at.frame == b.pose.frame && at.pos.distance(b.pose.pos) < 1.0).unwrap().2, point: p.name.clone() });
                let fuel = g.ship(item).unwrap().1.fuel;
                if asked.is_err() || fuel < ShipSpec::tern().fuel_capacity * 0.85 {
                    bad.push(format!("{} in {}: {asked:?}, {fuel:.0} kg", p.name, b.name));
                }
            } else if !pump {
                boards += 1;
                ask(&mut g, Action::ListJobs).unwrap();
                let offers = g.take_out().into_iter().any(|(_, m)| matches!(m, ToClient::Event(GameEvent::Jobs { offers, .. }) if !offers.is_empty()));
                if !offers {
                    bad.push(format!("nothing on {} in {}", p.name, b.name));
                }
            }
        }
    }
    assert!(pumps > 40 && boards > 35, "{pumps} pumps, {boards} boards");
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

/// A repair desk says what it would cost, takes that, and the ship is whole. It did nothing once.
#[test]
fn every_repair_desk_at_an_outpost_mends_a_ship() {
    let mut g = open(&MemoryStorage::new());
    let item = g.jobs().player(ANN).unwrap().first_ship;
    let (ship, _) = g.ship(item).unwrap();
    let mut places = HashMap::<String, EntityId>::new();
    let (mut mended, mut bad) = (0, vec![]);
    for b in scene().iter().filter(|b| b.is_outpost()) {
        let Some(desk) = b.place.point("term_repair") else { continue };
        let there = land(&mut g, b);
        g.move_person(ANN, b.out(desk.at, DQuat::IDENTITY));
        let whole = g.combat_mut().unwrap().systems_mut(ship).unwrap().hull;
        g.combat_mut().unwrap().systems_mut(ship).unwrap().hull = whole * 0.9;
        g.take_out();
        run(&mut g, 2);
        let mut price = None;
        for (_, m) in g.take_out() {
            match m {
                ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } => drop(places.insert(name, id)),
                ToClient::Combat(bytes) => {
                    for t in tl_combat::decode_all::<tl_combat::Tell>(&bytes).unwrap() {
                        if let tl_combat::Tell::Workshop(d) = t {
                            price = d.map(|d| d.quote.price);
                        }
                    }
                }
                _ => {}
            }
        }
        let desk = Action::Interact { target: places[b.name], point: "term_repair".into() };
        if !there {
            assert_eq!((price, ask(&mut g, desk)), (None, Err(Refusal::TooFar)), "{}: no ship is near", b.name);
            g.combat_mut().unwrap().systems_mut(ship).unwrap().hull = whole;
            continue;
        }
        let had = g.jobs().ledger().credits(ANN);
        let asked = ask(&mut g, desk.clone());
        let paid = had - g.jobs().ledger().credits(ANN);
        let again = ask(&mut g, desk.clone());
        let mut hull = 0.0;
        for _ in 0..60 {
            run(&mut g, 1);
            hull = g.combat_mut().unwrap().systems_mut(ship).unwrap().hull;
            if hull >= whole {
                break;
            }
        }
        if asked.is_err() || paid <= 0 || price != Some(paid) || again != Err(Refusal::Busy) || hull < whole || ask(&mut g, desk) != Err(Refusal::Gone) {
            bad.push(format!("{}: {asked:?}, {price:?} asked, {paid} paid, then {again:?}, hull {hull} of {whole}", b.name));
        }
        mended += 1;
        let entry = tl_ledger::Entry::credits(tl_ledger::Holder::wallet(tl_ledger::MINT), tl_ledger::Holder::wallet(ANN), paid.max(0));
        g.give(TxId(rand::random()), &entry);
    }
    assert!(mended > 22 && bad.is_empty(), "{mended} mended\n{}", bad.join("\n"));
}

/// The weather posts, relays and radios had screens that did nothing.
#[test]
fn every_weather_post_and_relay_has_something_to_say() {
    let mut g = open(&MemoryStorage::new());
    let (mut read, mut places) = (0, HashMap::<String, EntityId>::new());
    for b in scene().iter().filter(|b| b.is_outpost()) {
        for p in b.place.points.iter().filter(|p| ["term_weather", "term_relay", "term_radio"].contains(&p.name.as_str())) {
            g.move_person(ANN, b.out(p.at, DQuat::IDENTITY));
            run(&mut g, 1);
            for (_, m) in g.take_out() {
                if let ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } = m {
                    places.insert(name, id);
                }
            }
            let id = places[b.name];
            let desk = || Action::Interact { target: id, point: p.name.clone() };
            ask(&mut g, desk()).unwrap_or_else(|e| panic!("{} in {}: {e:?}", p.name, b.name));
            let said = g.take_out().into_iter().find_map(|(_, m)| match m {
                ToClient::Event(GameEvent::Local(tl_core::story::LocalNews::Says { name, line })) => Some(format!("{name}: {}", line.text)),
                _ => None,
            });
            let said = said.unwrap_or_else(|| panic!("{} in {} says nothing", p.name, b.name));
            println!("{}: {said}", b.name);
            assert!(said.len() > 40 && said.ends_with('.'), "{said}");
            assert_eq!(said.starts_with("Weather"), p.name == "term_weather");
            // Not from across the room.
            g.move_person(ANN, b.out(p.at + DVec3::Y * 9.0, DQuat::IDENTITY));
            assert_eq!(ask(&mut g, desk()), Err(Refusal::TooFar));
            read += 1;
        }
    }
    assert!(read >= 13, "{read}");
}

/// Only ports had a tow for a ship that lies there with some fuel left.
#[test]
fn a_ship_stuck_at_any_outpost_is_towed_with_what_is_in_it() {
    let mut g = open(&MemoryStorage::new());
    let item = g.jobs().player(ANN).unwrap().first_ship;
    run(&mut g, 2);
    let mut tows = 0;
    for b in scene().iter().filter(|b| b.is_outpost()) {
        if !land(&mut g, b) {
            continue;
        }
        // Twelve tows a minute are allowed.
        run(&mut g, if tows % 10 == 9 { 61 } else { 1 });
        tows += 1;
        g.ship_mut(item).unwrap().fuel = 100.0;
        let had = g.jobs().ledger().credits(ANN);
        ask(&mut g, say("/tow")).unwrap_or_else(|e| panic!("{}: {e:?}", b.name));
        run(&mut g, 1);
        let s = g.ship(item).unwrap().1;
        let port = tl_sim::towers().iter().any(|t| s.pose.frame == FrameId::Body(*t)) || s.pose.frame == FrameId::Body(body::ORU);
        assert!(port, "{}: {:?}", b.name, s.pose.frame);
        assert!(s.fuel > ShipSpec::tern().fuel_capacity * 0.8, "{}: {}", b.name, s.fuel);
        assert!(g.jobs().ledger().credits(ANN) < had, "{}: for nothing", b.name);
        assert_eq!(g.jobs().ledger().items_at(&tl_ledger::Place::Ship(item)).count(), 1);
        let entry = tl_ledger::Entry::credits(tl_ledger::Holder::wallet(tl_ledger::MINT), tl_ledger::Holder::wallet(ANN), 500);
        g.give(TxId(rand::random()), &entry);
    }
    // Not from open country, or it would be a free way home.
    let s = g.ship_mut(item).unwrap();
    s.pose = Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 0.0, 5_900.0), rot: DQuat::IDENTITY };
    assert_eq!(ask(&mut g, say("/tow")), Err(Refusal::NotAllowed));
}

/// The ground round an outpost is its moon's, and a crate could not be put down on it.
#[test]
fn a_crate_can_be_put_down_on_the_ground_round_an_outpost() {
    let mut g = open(&MemoryStorage::new());
    let item = g.jobs().player(ANN).unwrap().first_ship;
    let (ship, _) = g.ship(item).unwrap();
    let (sack, at) = g.crates().crates().map(|(id, c)| (id, c.pose)).next().unwrap();
    g.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: at.pos + DVec3::new(0.0, 0.05, 1.1), rot: DQuat::IDENTITY });
    ask(&mut g, Action::PickUp { item: sack }).unwrap();
    for name in ["ostrell_canyon_fort", "stack_halfway", "burrow_ledges", "harrow_depot", "stack_greens"] {
        let b = scene().iter().find(|b| b.name == name).unwrap();
        // Well past its last wall.
        let high = b.out(DVec3::new(180.0, 60.0, 30.0), DQuat::IDENTITY);
        let over = tl_sim::ground_under(&g.world, &high, g.tick()).unwrap().height;
        let feet = Pose { pos: high.pos - DVec3::Y * (over - 0.05), ..high };
        g.move_person(ANN, feet);
        run(&mut g, 2);
        let feet = g.where_is(ANN).unwrap();
        assert_eq!(feet.frame, b.pose.frame);
        let ahead = Pose { pos: feet.pos + feet.rot * DVec3::new(0.0, 0.3, -0.9), ..feet };
        ask(&mut g, Action::Place { pose: ahead, strap: false }).unwrap_or_else(|e| panic!("{name}: {e:?}"));
        let lies = g.crates().get(sack).unwrap().pose;
        let over = tl_sim::ground_under(&g.world, &lies, g.tick()).unwrap().height;
        assert!(over.abs() < 0.6, "{name}: {over} over the ground");
        ask(&mut g, Action::PickUp { item: sack }).unwrap_or_else(|e| panic!("{name}: {e:?}"));
    }
}

/// A Tern that fills her tank at home gets to any outpost and back without a pump on the way.
#[test]
fn a_full_tank_is_enough_to_come_home_from_any_outpost() {
    let g = open(&MemoryStorage::new());
    let spec = ShipSpec::tern();
    let drive = spec.drive;
    let at = |frame| g.world.change_frame(&Pose { frame, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, &Velocity::default(), FrameId::System, g.tick()).unwrap().0.pos;
    let home = at(FrameId::Body(body::CORRIN));
    for b in scene().iter().filter(|b| b.is_outpost()) {
        let way = tl_flight::burn::duration(at(b.pose.frame).distance(home), drive.speed);
        assert!(2.0 * way * drive.fuel_rate < spec.fuel_capacity * 0.5, "{}: {way:.0} s each way", b.name);
    }
}
