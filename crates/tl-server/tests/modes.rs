//! Modes as others see them, and life aboard during a long burn. FLT-001 and FLT-007.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{
    person::Stance,
    msg::*,
    ship::{FlightMode, PilotInput, ShipVisible},
    AccountId, EntityId, FrameId, ItemId, Pose, TxId,
};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, Start};
use tl_sim::Own;
use tl_world::{body, Environment, World};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type G = Game<MemoryStorage>;

/// Ann and Bob at the controls of their ships in open space off the Ring, 300 m apart.
fn two() -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    g.start = Start::Seat;
    g.allow_tests();
    let off = World::tamber().body_pose(body::CORRIN, g.tick()).pos + DVec3::Z * 60_000.0;
    for (who, name, x) in [(ANN, "Ann", 0.0), (BOB, "Bob", 300.0)] {
        g.join(who, name).unwrap();
        put(&mut g, who, Pose { frame: FrameId::System, pos: off + DVec3::X * x, rot: DQuat::IDENTITY });
    }
    fly(&mut g, 30 * 8, FlightMode::Work, 0.0);
    g
}
fn item(g: &G, who: AccountId) -> ItemId {
    g.jobs().player(who).unwrap().first_ship
}
fn id(g: &G, who: AccountId) -> EntityId {
    g.ship(item(g, who)).unwrap().0
}
fn put(g: &mut G, who: AccountId, pose: Pose) {
    let item = item(g, who);
    let s = g.ship_mut(item).unwrap();
    (s.pose, s.vel) = (pose, Default::default());
}
/// Ann flies like this, and Bob leaves his levers alone.
fn fly(g: &mut G, ticks: u32, mode: FlightMode, throttle: f64) {
    for _ in 0..ticks {
        g.step(|who, _| Control::Pilot(if who == ANN { PilotInput { mode, throttle, ..Default::default() } } else { PilotInput::default() }));
    }
    g.take_out();
}
/// Ann's ship as Bob is sent it.
fn seen(g: &mut G) -> ShipVisible {
    let ann = id(g, ANN);
    g.snapshot(BOB).unwrap().0.entities.iter().find(|e| e.id == ann).and_then(|e| e.ship).expect("Bob sees her")
}

#[test]
fn another_pilot_sees_the_mode_change_take_its_seconds_and_the_panels_move() {
    let mut g = two();
    let limits = ShipSpec::tern().limits;
    let before = seen(&mut g);
    assert_eq!((before.mode, before.panels), (FlightMode::Work, 0.0));

    // Travel mode waits for the panels, work mode only for its own seconds.
    for (to, needs) in [(FlightMode::Travel, limits.mode_time.max(limits.panel_time)), (FlightMode::Work, limits.mode_time)] {
        let (from, mut ticks, mut halfway) = (seen(&mut g).mode, 0u32, false);
        while seen(&mut g).mode == from {
            fly(&mut g, 1, to, 0.0);
            ticks += 1;
            halfway |= (0.3..0.7).contains(&seen(&mut g).panels);
            assert!(ticks < 30 * 20, "never in {to:?}");
        }
        let took = f64::from(ticks) / 30.0;
        assert!((took - needs).abs() < 0.3, "{to:?} took {took:.2} s, not {needs} s");
        assert!(halfway, "the panels are seen on their way");
        assert_eq!(seen(&mut g).mode, to);
    }
    fly(&mut g, 30 * 6, FlightMode::Work, 0.0);
    assert_eq!(seen(&mut g).panels, 0.0);
}

/// The pilot gets up once under way. The drive burns on, and she walks about until it has arrived.
#[test]
fn the_pilot_can_walk_the_ship_during_a_burn_and_still_arrives() {
    let mut g = two();
    g.request(ANN, TxId(rand::random()), Action::PlotBurn { to: Some(body::ORU) }).unwrap();
    let ship = item(&g, ANN);
    let lit = |g: &G| g.ship(ship).unwrap().1.burn.is_some_and(|b| b.elapsed.is_some());
    for _ in 0..90 {
        if !lit(&g) {
            fly(&mut g, 30, FlightMode::Travel, 1.0);
        }
    }
    assert!(lit(&g), "never lit");
    g.request(ANN, TxId(rand::random()), Action::LeaveSeat).unwrap();

    let inside = FrameId::Interior(id(&g, ANN));
    let on_foot = |g: &G| match g.own_view(ANN) {
        Some((_, Some(Own::Person { state, .. }))) => state,
        _ => panic!("not on foot"),
    };
    let (mut far, mut seconds) = (0.0, 0);
    while lit(&g) {
        // A second one way, then an eighth of a turn.
        let (from, yaw) = (on_foot(&g), f64::from(seconds) * std::f64::consts::FRAC_PI_4);
        for _ in 0..30 {
            g.step(|who, _| if who == ANN { Control::Foot(FootInput { yaw, move_dir: DVec3::NEG_Z, ..Default::default() }) } else { Control::Pilot(PilotInput::default()) });
        }
        g.take_out();
        let now = on_foot(&g);
        assert_eq!(now.frame, inside, "still aboard after {seconds} s");
        assert_ne!(now.stance, Stance::Seated);
        assert!(now.pos.is_finite() && now.pos.distance(from.pos) < 10.0, "thrown about: {} m in a second", now.pos.distance(from.pos));
        far += now.pos.distance(from.pos);
        seconds += 1;
        assert!(seconds < 600, "never arrived");
    }
    assert!(seconds > 60, "a long burn, not {seconds} s");
    assert!(far > f64::from(seconds) * 0.3, "walked only {far:.0} m in {seconds} s");
    let s = g.ship(ship).unwrap().1;
    let end = g.world.change_frame(&s.pose, &s.vel, FrameId::Body(body::ORU), g.tick()).unwrap().0.pos.length();
    println!("walked {far:.0} m in {seconds} s, and was {:.0} km from the middle of Oru", end / 1000.0);
    assert!(end < 400_000.0, "{end} m from Oru");
}
