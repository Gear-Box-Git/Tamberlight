//! Guns and how they are held, in the real game with the network left out: weight, batteries, heat, rest.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{fight::*, msg::*, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_gear::catalogue::Catalogue;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};
use tl_world::body;

const ANN: AccountId = AccountId(2000);
const BOB: AccountId = AccountId(2001);
type G = Game<MemoryStorage>;

fn open() -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    game.start = Start::Flat;
    game.turn_on(Preview::Fight).unwrap();
    game
}
fn foot(g: &G, who: AccountId) -> FootState {
    match g.snapshot(who).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    }
}
fn heard(g: &mut G, who: AccountId) -> Vec<FightEvent> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == who);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(e)) = m { Some(e) } else { None }).collect()
}
fn rest(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::None);
    }
}
/// On the floor of the first hangar, facing -Z.
fn hangar(x: f64, z: f64) -> Pose {
    scene()[0].out(DVec3::new(x, 0.02, z), DQuat::IDENTITY)
}
/// Where weight is less: the moon town.
fn town() -> Pose {
    let b = scene().iter().find(|b| b.pose.frame == FrameId::Body(body::VANTRY)).expect("the town");
    b.out(b.place.spawns[0].at, DQuat::IDENTITY)
}
fn kit_gun(g: &G, who: AccountId) -> &tl_gear::gun::Gun {
    let k = g.fighting().unwrap().kit_of(who).unwrap();
    k.guns.last().unwrap()
}
/// Holds the gun level and straight ahead of where they face.
fn level(g: &G, who: AccountId, stance: GunHold, trigger: bool) -> Control {
    let me = foot(g, who);
    let pitch = me.last_input_pitch - me.look_pitch;
    Control::Foot(FootInput { yaw: me.last_input_yaw, pitch, gun: stance, trigger, ..Default::default() })
}
fn hold(g: &mut G, who: AccountId, stance: GunHold, trigger: bool, ticks: u32) -> Vec<FightEvent> {
    for _ in 0..ticks {
        let c = level(g, who, stance, trigger);
        g.step(|w, _| if w == who { c.clone() } else { Control::None });
    }
    heard(g, who)
}
/// Pulls the trigger over and over.
fn fire(g: &mut G, who: AccountId, pulls: u32) -> Vec<FightEvent> {
    let mut all = Vec::new();
    for _ in 0..pulls {
        all.extend(hold(g, who, GunHold::Aiming, true, 3));
        all.extend(hold(g, who, GunHold::Aiming, false, 25));
    }
    all
}
fn id(g: &G, who: AccountId) -> EntityId {
    match g.snapshot(who).unwrap().1 {
        Some(Own::Person { id, .. }) => id,
        other => panic!("{other:?}"),
    }
}
/// The climb of their own first shot: others about may be shooting too.
fn kick_of(g: &G, of: AccountId, events: &[FightEvent]) -> f32 {
    let me = id(g, of);
    events.iter().find_map(|e| if let FightEvent::Shots { who, burst } = e { (*who == me).then_some(burst.kick) } else { None }).expect("a shot of their own")
}

#[test]
fn a_bullet_gun_kicks_more_where_the_shooter_weighs_less_and_an_energy_gun_does_not() {
    let cat = Catalogue::builtin();
    let mut kicks = Vec::new();
    for gun in ["ostrell_p9", "volt_spark"] {
        let mut g = open();
        for (who, at) in [(ANN, hangar(-15.0, 12.0)), (BOB, town())] {
            g.join(who, "Someone").unwrap();
            g.move_person(who, at);
            g.with_fight(|f, _| f.arm_for_test(who, gun));
        }
        rest(&mut g, 60);
        let load = |g: &G| g.fighting().unwrap().kit_of(ANN).unwrap().load_kg(&cat);
        let before = load(&g);
        let e = fire(&mut g, ANN, 2);
        let spent = before - load(&g);
        assert_eq!(spent > 0.001, gun == "ostrell_p9", "bullets weigh and charge does not: {gun} shed {spent} kg");
        let ann = kick_of(&g, ANN, &e);
        let e = fire(&mut g, BOB, 2);
        let bob = kick_of(&g, BOB, &e);
        println!("{gun}: kick {ann} in the hangar, {bob} in the town");
        kicks.push((ann, bob, cat.gun(gun).unwrap().kick as f32));
    }
    let [(a, b, _), (c, d, _)] = kicks[..] else { unreachable!() };
    assert!(b > a * 1.2, "a bullet kicks more on the moon: {a} then {b}");
    assert!((c - d).abs() < 0.01, "charge has no weight: {c} then {d}");
}

#[test]
fn an_energy_gun_uses_up_its_battery_gets_hot_and_cools_when_put_away() {
    let mut g = open();
    g.join(ANN, "Ann").unwrap();
    g.move_person(ANN, hangar(-15.0, 12.0));
    g.with_fight(|f, _| f.arm_for_test(ANN, "volt_sprint"));
    rest(&mut g, 60);
    let gun = g.fighting().unwrap().kit_of(ANN).unwrap().guns.len() as u8 - 1;
    let full = kit_gun(&g, ANN).loaded();
    let mut too_hot = false;
    for _ in 0..40 {
        let mut e = hold(&mut g, ANN, GunHold::Aiming, true, 3);
        e.extend(hold(&mut g, ANN, GunHold::Aiming, false, 8));
        too_hot |= e.iter().any(|e| matches!(e, FightEvent::Gun { what: GunMoment::TooHot, .. }));
        if too_hot || kit_gun(&g, ANN).loaded() == 0 {
            break;
        }
    }
    let (left, hot) = (kit_gun(&g, ANN).loaded(), kit_gun(&g, ANN).heat);
    assert!(left < full, "the battery runs down: {left} of {full}");
    assert!(too_hot && hot > 0.6, "it heats: {hot} after {} shots, too hot {too_hot}", full - left);
    // Put away, it cools all the same.
    g.request(ANN, TxId(1), Action::Fight(FightAction::Draw { gun: None })).unwrap();
    rest(&mut g, 30 * 20);
    assert!(kit_gun(&g, ANN).heat == 0.0, "still {} hot after twenty seconds holstered", kit_gun(&g, ANN).heat);
    // A fresh battery goes in and the old one is kept.
    g.request(ANN, TxId(2), Action::Fight(FightAction::Draw { gun: Some(gun) })).unwrap();
    rest(&mut g, 60);
    g.request(ANN, TxId(3), Action::Fight(FightAction::Reload { round: RoundKind::Standard })).unwrap();
    rest(&mut g, 30 * 8);
    assert_eq!(kit_gun(&g, ANN).loaded(), full);
}

#[test]
fn a_gun_laid_on_something_sways_less() {
    let mut g = open();
    g.join(ANN, "Ann").unwrap();
    g.with_fight(|f, _| f.arm_for_test(ANN, "ostrell_p9"));
    g.move_person(ANN, hangar(-15.0, 12.0));
    rest(&mut g, 60);
    let sway = |g: &mut G| {
        let e = hold(g, ANN, GunHold::Lowered, false, 20);
        drop(e);
        hold(g, ANN, GunHold::Aiming, false, 45).into_iter().rev().find_map(|e| if let FightEvent::Hands(h) = e { Some(h) } else { None }).expect("hands")
    };
    let open_air = sway(&mut g);
    assert!(!open_air.rested);
    // Anything in the hangar that stands about waist to chest high.
    let b = &scene()[0];
    let mut found = None;
    for c in b.place.colliders.iter().filter(|c| c.point.is_none() && (1.1..1.4).contains(&(c.at.y + c.half.y)) && c.rot == DQuat::IDENTITY) {
        let at = DVec3::new(c.at.x, 0.02, c.at.z + c.half.z + 0.5);
        g.move_person(ANN, b.out(at, DQuat::IDENTITY));
        let h = sway(&mut g);
        if h.rested && foot(&g, ANN).grounded {
            found = Some(h);
            break;
        }
    }
    let rested = found.expect("something to rest on in the hangar");
    assert!(rested.sway < open_air.sway * 0.8, "{} rested against {} free", rested.sway, open_air.sway);
}
