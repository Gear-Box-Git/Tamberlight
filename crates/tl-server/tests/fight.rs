//! Fighting on foot, in the real game with the network left out.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_body::Life;
use tl_core::{fight::*, msg::*, person::Limb, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};
use tl_world::body;

const ANN: AccountId = AccountId(2000);
const BOB: AccountId = AccountId(2001);
const CAT: AccountId = AccountId(2002);
type G = Game<MemoryStorage>;

fn open_at(disk: &MemoryStorage, now: u64) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, now).unwrap();
    game.start = Start::Flat;
    game.turn_on(Preview::Fight).unwrap();
    game
}
fn open(disk: &MemoryStorage) -> G {
    open_at(disk, 1_000_000)
}

fn foot(g: &G, who: AccountId) -> FootState {
    match g.snapshot(who).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    }
}
fn id(g: &G, who: AccountId) -> EntityId {
    match g.snapshot(who).unwrap().1 {
        Some(Own::Person { id, .. }) => id,
        other => panic!("{other:?}"),
    }
}
fn ask(g: &mut G, who: AccountId, a: FightAction) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), Action::Fight(a))
}
fn heard(g: &mut G, who: AccountId) -> Vec<FightEvent> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == who);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(e)) = m { Some(e) } else { None }).collect()
}
fn buy_at(target: EntityId, id: &str) -> Action {
    Action::Fight(FightAction::Buy { target, point: "term_guns".into(), id: id.into(), count: 1 })
}
fn rest(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::None);
    }
}
fn body(g: &G, who: AccountId) -> &tl_body::Body {
    g.fighting().unwrap().body_of(who).unwrap()
}

/// On the floor of the first hangar, `z` metres along its open side, facing -Z.
fn floor(z: f64) -> Pose {
    let b = &scene()[0];
    b.out(DVec3::new(-15.0, 0.02, z), DQuat::IDENTITY)
}
/// Aims at someone and holds the trigger down.
fn aim(g: &G, who: AccountId, at: DVec3, trigger: bool) -> Control {
    let me = foot(g, who);
    let eye = me.pos + me.up() * (me.height - 0.12);
    let d = (me.basis.inverse() * (at - eye)).normalize();
    let (yaw, pitch) = ((-d.x).atan2(-d.z), d.y.asin());
    Control::Foot(FootInput { yaw: me.last_input_yaw + yaw - me.look_yaw, pitch: me.last_input_pitch + pitch - me.look_pitch, gun: GunHold::Aiming, trigger, ..Default::default() })
}
fn shoot(g: &mut G, who: AccountId, on: AccountId, up: f64, ticks: u32) {
    for i in 0..ticks {
        let at = foot(g, on);
        let c = aim(g, who, at.pos + at.up() * up, i > 25 && i % 8 < 4);
        g.step(|w, _| if w == who { c.clone() } else { Control::None });
    }
}
fn two(disk: &MemoryStorage) -> G {
    let mut g = open(disk);
    for (who, z) in [(ANN, 12.0), (BOB, 5.0)] {
        g.join(who, "Someone").unwrap();
        g.move_person(who, floor(z));
    }
    rest(&mut g, 10);
    g
}

#[test]
fn shots_go_through_armour_put_someone_down_and_death_loses_nothing() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk);
    let before = g.fighting().unwrap().count();
    let wallet = g.jobs().ledger().credits(BOB);
    ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
    g.take_out();
    shoot(&mut g, ANN, BOB, 1.2, 60);
    let e = heard(&mut g, BOB);
    assert!(e.iter().any(|e| matches!(e, FightEvent::Struck { limb: Limb::Chest, .. })), "{e:?}");
    assert!(body(&g, BOB).harm(Limb::Chest) > 5.0 && body(&g, BOB).bleed_rate() > 0.0);
    let plate = |g: &G| g.fighting().unwrap().kit_of(BOB).unwrap().worn.get(tl_gear::armour::PieceSlot::Chest).unwrap().sides;
    assert!(plate(&g).iter().any(|s| *s < 1.0), "the plate wore: {:?}", plate(&g));
    // Until he falls, reloading as needed.
    for _ in 0..12 {
        if !body(&g, BOB).is_up() {
            break;
        }
        ask(&mut g, ANN, FightAction::Reload { round: RoundKind::Standard }).unwrap();
        shoot(&mut g, ANN, BOB, 1.2, 150);
    }
    assert!(matches!(body(&g, BOB).life, Life::Down { .. }), "{:?}", body(&g, BOB).life);
    let was = foot(&g, BOB).pos;
    g.step(|_, _| Control::Foot(FootInput { move_dir: DVec3::NEG_Z, ..Default::default() }));
    rest(&mut g, 30);
    assert!(foot(&g, BOB).pos.distance(was) < 0.3, "someone down cannot walk");
    // He lets go, and the server is killed just after.
    let fired = before.0 - g.fighting().unwrap().count().0;
    assert!(fired >= 5);
    ask(&mut g, BOB, FightAction::LetGo).unwrap();
    assert!(body(&g, BOB).is_dead());
    let after = g.fighting().unwrap().count();
    assert_eq!(after, (before.0 - fired, before.1, before.2));
    drop(g);
    let mut g = open(&disk);
    g.join(BOB, "Bob").unwrap();
    assert!(body(&g, BOB).is_dead());
    rest(&mut g, 30 * 14);
    assert!(body(&g, BOB).is_up());
    let at = scene()[1].pose.rot.inverse() * (foot(&g, BOB).pos - scene()[1].pose.pos);
    assert!(at.x > 23.0 && at.z > 15.0, "wakes in his own flat, not hers: {at}");
    let kit = g.fighting().unwrap().kit_of(BOB).unwrap();
    assert_eq!((kit.guns.len(), kit.worn.pieces.len(), kit.dressings), (1, 8, 0));
    assert!(kit.guns[0].condition < 0.95);
    assert_eq!(g.jobs().ledger().credits(BOB), wallet);
    // His pack still lies there, and only one person can have it.
    let pack = g.fighting().unwrap().others().find(|o| matches!(o.1, EntityKind::Pack { .. })).expect("a pack").0;
    assert_eq!(ask(&mut g, BOB, FightAction::Search { who: pack }), Err(Refusal::TooFar));
    g.move_person(BOB, floor(5.0));
    rest(&mut g, 2);
    ask(&mut g, BOB, FightAction::Search { who: pack }).unwrap();
    assert_eq!(ask(&mut g, BOB, FightAction::Search { who: pack }), Err(Refusal::Gone));
    assert_eq!(g.fighting().unwrap().kit_of(BOB).unwrap().dressings, 3);
}

#[test]
fn a_friend_dresses_wounds_and_helps_them_up() {
    let mut g = two(&MemoryStorage::new());
    g.with_fight(|f, h| {
        f.harm_for_test(h, BOB, None, Limb::Chest, 110.0);
        f.harm_for_test(h, BOB, None, Limb::LeftLeg, 50.0);
    });
    let bob = id(&g, BOB);
    assert_eq!(ask(&mut g, ANN, FightAction::Treat { who: bob }), Err(Refusal::TooFar));
    g.move_person(ANN, floor(6.2));
    rest(&mut g, 5);
    ask(&mut g, ANN, FightAction::Treat { who: bob }).unwrap();
    rest(&mut g, 30 * 18);
    assert!(body(&g, BOB).is_up() && body(&g, BOB).bleed_rate() == 0.0, "{:?}", body(&g, BOB));
    assert_eq!(g.fighting().unwrap().kit_of(ANN).unwrap().dressings, 1);
    // He limps until a bed has seen to him.
    assert!(foot(&g, BOB).speed_scale < 0.8);
}

#[test]
fn nobody_is_punished_for_an_unseen_murder_and_everybody_for_a_seen_one() {
    let mut g = two(&MemoryStorage::new());
    let kill = |g: &mut G| {
        g.with_fight(|f, h| f.harm_for_test(h, BOB, Some(ANN), Limb::Head, 400.0));
        rest(g, 40);
    };
    kill(&mut g);
    assert!(!g.fighting().unwrap().is_wanted(ANN));
    rest(&mut g, 30 * 14);
    g.join(CAT, "Cat").unwrap();
    g.move_person(BOB, floor(5.0));
    g.move_person(CAT, floor(-2.0));
    rest(&mut g, 5);
    g.take_out();
    kill(&mut g);
    assert!(g.fighting().unwrap().is_wanted(ANN), "Cat saw it");
    let e = heard(&mut g, ANN);
    let card = e.iter().rev().find_map(|e| if let FightEvent::Record(r) = e { Some(r.clone()) } else { None }).expect("told");
    assert!(card.wanted && card.fines == 9000 && card.bounty == 1500, "{card:?}");
    // She pays, if she can.
    let have = g.jobs().ledger().credits(ANN);
    let paid = ask(&mut g, ANN, FightAction::PayFines);
    if have >= 9000 {
        paid.unwrap();
        assert_eq!(g.jobs().ledger().credits(ANN), have - 9000);
    } else {
        assert_eq!(paid, Err(Refusal::NotEnoughMoney));
        assert!(g.fighting().unwrap().is_wanted(ANN));
    }
}

#[test]
fn buying_takes_the_money_once_and_only_at_the_counter() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3);
    let hangar = g.take_out().into_iter().find_map(|(_, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, pose, .. } if name == "corrin_hangar" && pose == scene()[0].pose => Some(id),
        _ => None,
    }).unwrap();
    let buy = |id: &str, count| Action::Fight(FightAction::Buy { target: hangar, point: "term_guns".into(), id: id.into(), count });
    assert_eq!(g.request(ANN, TxId(1), buy("dray_steward", 1)), Err(Refusal::TooFar));
    let p = scene()[0].place.point("term_guns").unwrap();
    g.move_person(ANN, scene()[0].out(p.at, DQuat::IDENTITY));
    rest(&mut g, 2);
    let have = g.jobs().ledger().credits(ANN);
    assert!(have >= 980, "{have}");
    for _ in 0..2 {
        g.request(ANN, TxId(77), buy("dray_steward", 1)).unwrap();
    }
    assert_eq!(g.jobs().ledger().credits(ANN), have - 980);
    assert_eq!(g.fighting().unwrap().kit_of(ANN).unwrap().guns.len(), 2);
    assert_eq!(g.request(ANN, TxId(78), buy("cal_sporting", 1)), Err(Refusal::NotEnoughMoney));
    assert_eq!(g.request(ANN, TxId(80), buy("ostrell_frag", 4_000_000_000)), Err(Refusal::Invalid));
    drop(g);
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    assert_eq!(g.fighting().unwrap().kit_of(ANN).unwrap().guns.len(), 2, "bought is bought, even after a kill");
}

#[test]
fn a_fast_gun_is_told_of_a_few_shots_at_a_time() {
    let mut g = two(&MemoryStorage::new());
    let hangar = g.sight().look(id(&g, ANN), &[]).into_iter().find(|i| g.request(ANN, TxId(9), buy_at(*i, "dray_steward")) == Err(Refusal::TooFar)).unwrap();
    g.move_person(ANN, scene()[0].out(scene()[0].place.point("term_guns").unwrap().at, DQuat::IDENTITY));
    rest(&mut g, 2);
    g.request(ANN, TxId(10), buy_at(hangar, "dray_steward")).unwrap();
    g.move_person(ANN, floor(12.0));
    ask(&mut g, ANN, FightAction::Draw { gun: Some(1) }).unwrap();
    rest(&mut g, 2);
    ask(&mut g, ANN, FightAction::NextMode).unwrap();
    rest(&mut g, 30);
    ask(&mut g, ANN, FightAction::Reload { round: RoundKind::Standard }).unwrap();
    rest(&mut g, 150);
    g.take_out();
    let (mut own, mut told) = (Vec::new(), Vec::new());
    for i in 0..110u64 {
        // Past him, into the wall.
        let c = aim(&g, ANN, foot(&g, BOB).pos + DVec3::Y * 3.5, (40..90).contains(&i));
        g.step(|w, _| if w == ANN { c.clone() } else { Control::None });
        for (to, m) in g.take_out() {
            let ToClient::Event(GameEvent::Fight(FightEvent::Shots { burst, .. })) = m else { continue };
            let shots = burst.shots.iter().enumerate().map(|(n, s)| (i, burst.seed(n), s.dir()));
            if to == ANN { own.extend(shots) } else { told.push(shots.collect::<Vec<_>>()) }
        }
    }
    let all: Vec<_> = told.iter().flatten().collect();
    assert!(own.len() >= 10, "{} shots", own.len());
    assert_eq!(all.len(), own.len(), "everyone hears of every shot in the end");
    assert!(all.iter().zip(&own).all(|(a, b)| a.1 == b.1 && a.2 == b.2), "and of the same ones");
    assert!(told.len() <= 50 / 8 + 3, "{} shots in {} messages", own.len(), told.len());
}

#[test]
fn foam_sets_where_it_lands_and_can_be_shot_away_and_a_light_stays() {
    let mut g = two(&MemoryStorage::new());
    let hangar = scene()[0].place.point("term_guns").unwrap();
    let shop = g.sight().look(id(&g, ANN), &[]).into_iter().find(|i| g.request(ANN, TxId(9), buy_at(*i, "harrow_foam")) == Err(Refusal::TooFar)).unwrap();
    g.move_person(ANN, scene()[0].out(hangar.at, DQuat::IDENTITY));
    rest(&mut g, 2);
    for (n, what) in ["harrow_foam", "dray_sticky_light"].into_iter().enumerate() {
        g.request(ANN, TxId(10 + n as u128), buy_at(shop, what)).unwrap();
    }
    g.move_person(ANN, floor(12.0));
    g.move_person(BOB, floor(-2.0));
    rest(&mut g, 2);
    g.take_out();
    let seen = |g: &mut G| -> Vec<(EntityId, String, [f32; 3])> {
        g.take_out().into_iter().filter_map(|(to, m)| match m {
            ToClient::Spawn { id, kind: EntityKind::Stuck { kind, size }, .. } if to == BOB => Some((id, kind, size)),
            _ => None,
        }).collect()
    };
    // At the floor in front of her.
    let way = (floor(7.0).pos - (floor(12.0).pos + DVec3::Y * 1.6)).normalize();
    ask(&mut g, ANN, FightAction::Throw { kind: "harrow_foam".into(), dir: way }).unwrap();
    rest(&mut g, 40);
    ask(&mut g, ANN, FightAction::Throw { kind: "dray_sticky_light".into(), dir: DVec3::new(way.x, 0.6, way.z) }).unwrap();
    rest(&mut g, 150);
    let there = seen(&mut g);
    assert_eq!(there.len(), 2, "{there:?}");
    let foam = there.iter().find(|t| t.1 == "harrow_foam").unwrap();
    assert!(foam.2[0] > 1.0 && there.iter().any(|t| t.2 == [0.0; 3]));
    // Nobody walks through it.
    let gone = |g: &mut G| g.take_out().into_iter().any(|(to, m)| to == BOB && matches!(m, ToClient::Despawn { id } if id == foam.0));
    let ahead = Control::Foot(FootInput { move_dir: DVec3::NEG_Z, ..Default::default() });
    let start = foot(&g, ANN).pos;
    for _ in 0..150 {
        g.step(|w, _| if w == ANN { ahead.clone() } else { Control::None });
    }
    let walked = foot(&g, ANN).pos.distance(start);
    assert!((1.0..7.0).contains(&walked), "{walked}");
    assert!(!gone(&mut g));
    // Enough shots clear it.
    ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
    let mut cleared = false;
    for i in 0..900 {
        let c = aim(&g, ANN, floor(7.0).pos + DVec3::Y * 0.4, i % 12 < 3);
        g.step(|w, _| if w == ANN { c.clone() } else { Control::None });
        if i % 240 == 200 {
            let _ = ask(&mut g, ANN, FightAction::Reload { round: RoundKind::Standard });
        }
        cleared |= gone(&mut g);
    }
    assert!(cleared, "shot away");
}

/// Kills her and waits until she is up again. Says where she woke.
fn wake(g: &mut G) -> String {
    g.take_out();
    g.with_fight(|f, h| f.harm_for_test(h, ANN, None, Limb::Head, 400.0));
    for _ in 0..30 * 16 {
        rest(g, 1);
        let woke = heard(g, ANN).into_iter().find_map(|e| if let FightEvent::Woke { place } = e { Some(place) } else { None });
        if let Some(place) = woke {
            return place;
        }
    }
    panic!("never woke");
}

#[test]
fn a_ships_sick_bay_wakes_people_only_while_it_has_supplies() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3);
    let mut out = g.take_out().into_iter();
    let ship = out.find_map(|(_, m)| if let ToClient::Spawn { id, kind: EntityKind::Ship { .. }, .. } = m { Some(id) } else { None }).unwrap();
    let bay = Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.2, 0.27, 2.4), rot: DQuat::IDENTITY };
    let lie = |g: &mut G| {
        g.move_person(ANN, bay);
        rest(g, 3);
        g.take_out();
        ask(g, ANN, FightAction::Rest { target: ship, point: "term_medical".into() }).unwrap();
        rest(g, 1);
        heard(g, ANN).into_iter().find_map(|e| if let FightEvent::Bed { left, .. } = e { Some(left) } else { None }).unwrap()
    };
    assert_eq!(lie(&mut g), Some((0, 6)), "a ship carries none until they are brought");
    assert_ne!(wake(&mut g), "the ship's sick bay", "an empty one wakes nobody");
    g.with_fight(|f, _| f.give_supplies_for_test(ANN, 2));
    assert_eq!(lie(&mut g), Some((2, 6)));
    assert_eq!(g.fighting().unwrap().kit_of(ANN).unwrap().supplies, 0);
    assert_eq!(wake(&mut g), "the ship's sick bay");
    assert_eq!(foot(&g, ANN).frame, FrameId::Interior(ship));
    drop(g);
    // Ships get new numbers when the server starts again, and the cupboard goes with the ship.
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3);
    assert_eq!(wake(&mut g), "the ship's sick bay");
    assert_ne!(wake(&mut g), "the ship's sick bay", "both used up");
}

#[test]
fn robbers_shoot_travellers_and_a_bounty_is_paid_once() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 60);
    let robbers: Vec<_> = g.fighting().unwrap().people().into_iter().filter(|p| p.2 == "robber").collect();
    assert_eq!(robbers.len(), 3);
    let (rid, _, _, at) = robbers[0].clone();
    assert_eq!(at.frame, FrameId::Body(body::VANTRY));
    // Standing on the land, not falling through it.
    rest(&mut g, 60);
    let now = g.fighting().unwrap().people().into_iter().find(|p| p.0 == rid).unwrap().3;
    assert!(now.pos.distance(at.pos) < 4.0, "{at:?} {now:?}");
    g.move_person(ANN, Pose { pos: at.pos + DVec3::new(0.0, 0.5, -14.0), rot: DQuat::IDENTITY, ..at });
    g.take_out();
    let mut hit = 0;
    for _ in 0..30 * 12 {
        rest(&mut g, 1);
        hit += heard(&mut g, ANN).iter().filter(|e| matches!(e, FightEvent::Struck { .. })).count();
    }
    assert!(hit > 0, "twelve seconds in the open, and nobody hit her");
}

/// Everyone of the computer's falls down.
fn fell(g: &mut G, kind: &str, by: Option<AccountId>) -> Vec<(EntityId, AccountId, String, Pose)> {
    let all: Vec<_> = g.fighting().unwrap().people().into_iter().filter(|p| p.2.starts_with(kind)).collect();
    g.with_fight(|f, h| all.iter().for_each(|p| f.harm_for_test(h, p.1, by, Limb::Chest, 105.0)));
    all
}

#[test]
fn a_robber_brought_in_alive_pays_once() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 60);
    let robbers = fell(&mut g, "robber", Some(ANN));
    let (rid, _, _, at) = robbers.iter().find(|r| r.2 == "robber").unwrap().clone();
    g.move_person(ANN, Pose { pos: at.pos + DVec3::new(0.5, 0.2, 0.0), ..at });
    rest(&mut g, 3);
    let have = g.jobs().ledger().credits(ANN);
    ask(&mut g, ANN, FightAction::Arrest { who: rid }).unwrap();
    assert_eq!(g.jobs().ledger().credits(ANN), have + 450);
    assert_eq!(ask(&mut g, ANN, FightAction::Arrest { who: rid }), Err(Refusal::Gone));
    assert!(!g.fighting().unwrap().is_wanted(ANN), "robbers are fair game");
}

fn wanted(g: &mut G) {
    g.join(CAT, "Cat").unwrap();
    g.move_person(CAT, floor(-2.0));
    rest(g, 5);
    g.with_fight(|f, h| f.harm_for_test(h, BOB, Some(ANN), Limb::Head, 400.0));
    assert!(g.fighting().unwrap().is_wanted(ANN));
}

#[test]
fn an_outlaw_who_gives_up_works_off_the_sentence_and_goes_home() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk);
    wanted(&mut g);
    let ann = id(&g, ANN);
    g.move_person(CAT, floor(11.0));
    rest(&mut g, 2);
    assert_eq!(ask(&mut g, CAT, FightAction::Arrest { who: ann }), Err(Refusal::NotAllowed), "still on her feet");
    ask(&mut g, ANN, FightAction::GiveUp).unwrap();
    let have = g.jobs().ledger().credits(CAT);
    ask(&mut g, CAT, FightAction::Arrest { who: ann }).unwrap();
    assert_eq!(g.jobs().ledger().credits(CAT), have + 1500);
    g.take_out();
    rest(&mut g, 60);
    let built = scene().iter().find(|b| b.name == "hale_prison").unwrap();
    let inside = |g: &G| built.pose.rot.inverse() * (foot(g, ANN).pos - built.pose.pos);
    assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::HALE));
    assert!(foot(&g, ANN).grounded && inside(&g).y.abs() < 0.2, "{}", inside(&g));
    let mut out = g.take_out();
    let mine = out.iter().find_map(|(a, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if *a == ANN && name == "hale_prison" => Some(*id),
        _ => None,
    }).expect("she sees the mine");
    let left = |out: &mut Vec<(AccountId, ToClient)>| out.drain(..).filter_map(|(a, m)| match m {
        ToClient::Event(GameEvent::Fight(FightEvent::Prison { left, .. })) if a == ANN => Some(left),
        _ => None,
    }).next_back();
    let first = left(&mut out).unwrap().unwrap();
    assert!((880..=900).contains(&first), "a quarter of an hour for murder: {first}");
    assert_eq!(ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }), Err(Refusal::NotAllowed));
    // She digs twice and weighs it.
    let go = |g: &mut G, point: &str| {
        let p = built.place.point(point).unwrap();
        g.move_person(ANN, built.out(p.at + DVec3::Y * 0.05, DQuat::IDENTITY));
        rest(g, 3);
        ask(g, ANN, FightAction::Labour { target: mine, point: point.into() })
    };
    for _ in 0..2 {
        go(&mut g, "ore_1").unwrap();
        rest(&mut g, 30 * 7);
    }
    go(&mut g, "weigh_1").unwrap();
    rest(&mut g, 60);
    let after = left(&mut g.take_out()).unwrap().unwrap();
    assert_eq!(first - after, 12);
    // The clock runs while the server is off.
    g.save();
    rest(&mut g, 31);
    drop(g);
    let mut g = open_at(&disk, 1_000_000 + 890);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 60);
    assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::CORRIN), "served, and home");
    assert!(!g.fighting().unwrap().is_wanted(ANN));
}

#[test]
fn the_vent_leads_out_and_makes_things_worse() {
    let mut g = two(&MemoryStorage::new());
    wanted(&mut g);
    let ann = id(&g, ANN);
    g.move_person(CAT, floor(11.0));
    rest(&mut g, 2);
    ask(&mut g, ANN, FightAction::GiveUp).unwrap();
    ask(&mut g, CAT, FightAction::Arrest { who: ann }).unwrap();
    g.take_out();
    rest(&mut g, 30);
    let built = scene().iter().find(|b| b.name == "hale_prison").unwrap();
    let mine = g.take_out().into_iter().find_map(|(_, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "hale_prison" => Some(id),
        _ => None,
    }).unwrap();
    g.move_person(ANN, built.out(built.place.point("vent_1").unwrap().at, DQuat::IDENTITY));
    rest(&mut g, 3);
    ask(&mut g, ANN, FightAction::Labour { target: mine, point: "vent_1".into() }).unwrap();
    rest(&mut g, 30 * 41);
    assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::VANTRY));
    assert!(g.fighting().unwrap().is_wanted(ANN));
    assert_eq!(ask(&mut g, ANN, FightAction::PayFines), Err(Refusal::NotAllowed), "no paying your way out of that");
}

/// In a test world nobody has to serve their time, or lie dead, before trying the next thing.
#[test]
fn going_somewhere_in_a_test_world_frees_and_heals() {
    use tl_core::test::TestAsk;
    let mut g = two(&MemoryStorage::new());
    g.allow_tests();
    let test = |g: &mut G, what| g.request(ANN, TxId(rand::random()), Action::Test(what)).unwrap();
    let street = || TestAsk::Go { to: "vantry/npc_street_1".into(), ship: false };
    wanted(&mut g);
    g.with_fight(|f, h| f.harm_for_test(h, ANN, None, Limb::LeftLeg, 50.0));
    test(&mut g, street());
    assert!(g.fighting().unwrap().is_wanted(ANN), "still wanted: going somewhere is not a pardon");
    test(&mut g, TestAsk::Mend);
    assert!(!g.fighting().unwrap().is_wanted(ANN) && body(&g, ANN).harm(Limb::LeftLeg) < 1.0);

    let mut g = two(&MemoryStorage::new());
    g.allow_tests();
    wanted(&mut g);
    ask(&mut g, ANN, FightAction::GiveUp).unwrap();
    let ann = id(&g, ANN);
    let at = foot(&g, ANN).pose();
    g.move_person(CAT, Pose { pos: at.pos + DVec3::X, ..at });
    rest(&mut g, 3);
    ask(&mut g, CAT, FightAction::Arrest { who: ann }).unwrap();
    rest(&mut g, 60);
    assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::HALE));
    test(&mut g, street());
    g.take_out();
    rest(&mut g, 60);
    assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::VANTRY));
    let told = g.take_out().into_iter().any(|(a, m)| a == ANN && matches!(m, ToClient::Event(GameEvent::Fight(FightEvent::Prison { left: None, .. }))));
    assert!(told, "her screen stops counting");

    g.with_fight(|f, h| f.harm_for_test(h, ANN, None, Limb::Head, 400.0));
    assert!(body(&g, ANN).is_dead());
    test(&mut g, street());
    assert!(body(&g, ANN).is_up());
}

#[test]
fn guards_shoot_a_wanted_killer_who_comes_to_town_and_lock_them_up() {
    let mut g = two(&MemoryStorage::new());
    wanted(&mut g);
    rest(&mut g, 40);
    let guard = g.fighting().unwrap().people().into_iter().find(|p| p.2 == "guard").unwrap().3;
    g.move_person(ANN, Pose { pos: guard.pos + DVec3::new(-6.0, 0.3, 0.0), ..guard });
    for _ in 0..30 * 60 {
        rest(&mut g, 1);
        if foot(&g, ANN).frame == FrameId::Body(body::HALE) {
            return;
        }
    }
    panic!("after a minute: {:?} at {}", body(&g, ANN).life, foot(&g, ANN).pos);
}

#[test]
fn a_marshal_joins_beside_a_guard_and_a_stop_without_cause_is_refused() {
    let mut g = two(&MemoryStorage::new());
    assert_eq!(ask(&mut g, ANN, FightAction::JoinMarshals), Err(Refusal::TooFar));
    rest(&mut g, 40);
    let guard = g.fighting().unwrap().people().into_iter().find(|p| p.2 == "guard").unwrap().3;
    g.move_person(ANN, Pose { pos: guard.pos + DVec3::new(1.0, 0.2, 0.0), ..guard });
    rest(&mut g, 2);
    ask(&mut g, ANN, FightAction::JoinMarshals).unwrap();
    ask(&mut g, ANN, FightAction::Shift { on: true }).unwrap();
    g.move_person(ANN, floor(8.0));
    rest(&mut g, 2);
    let bob = id(&g, BOB);
    assert_eq!(ask(&mut g, ANN, FightAction::Stop { who: bob }), Err(Refusal::NotAllowed));
    g.take_out();
    rest(&mut g, 4);
}

#[test]
fn a_tick_with_everyone_stays_cheap() {
    let mut g = two(&MemoryStorage::new());
    let at = g.fighting().unwrap().people().first().map(|p| p.3);
    if let Some(at) = at {
        g.move_person(ANN, Pose { pos: at.pos + DVec3::new(3.0, 0.5, 0.0), ..at });
    }
    rest(&mut g, 30);
    let start = std::time::Instant::now();
    rest(&mut g, 90);
    let each = start.elapsed().as_secs_f64() * 1000.0 / 90.0;
    println!("{each:.2} ms a tick");
    assert!(each < 200.0, "{each} ms, even unoptimised");
}

#[test]
fn the_air_outside_is_told_truly_with_fighting_off() {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    g.start = Start::Flat;
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 12);
    let outside = |g: &G| g.snapshot(ANN).unwrap().0.own_person.unwrap().outside;
    assert_eq!(outside(&g), tl_core::person::Outside::Safe);
    let up = DVec3::new(0.3, 0.8, 0.5).normalize();
    g.move_person(ANN, Pose { frame: FrameId::Body(body::HALE), pos: up * 90_300.0, rot: DQuat::from_rotation_arc(DVec3::Y, up) });
    rest(&mut g, 12);
    assert_ne!(outside(&g), tl_core::person::Outside::Safe, "Hale has nothing to breathe");
}

#[test]
fn a_camera_is_a_witness_until_it_is_shot_out() {
    let prison = scene().iter().find(|b| b.name == "hale_prison").unwrap();
    let at = |x: f64| prison.out(prison.place.spawn("arrive_1").unwrap().at + DVec3::new(x, 0.02, 0.0), DQuat::IDENTITY);
    for shot_out in [false, true] {
        let mut g = open(&MemoryStorage::new());
        for (who, x) in [(ANN, 3.0), (BOB, 1.5)] {
            g.join(who, "Someone").unwrap();
            g.move_person(who, at(x));
        }
        rest(&mut g, 10);
        assert_eq!(g.fighting().unwrap().cameras().len(), 6);
        if shot_out {
            ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
            for i in 0..240 {
                let near = g.fighting().unwrap().cameras().into_iter().map(|c| c.1).filter(|p| p.frame == at(0.0).frame).min_by(|a, b| a.pos.distance(at(0.0).pos).total_cmp(&b.pos.distance(at(0.0).pos)));
                let Some(cam) = near else { break };
                let c = aim(&g, ANN, cam.pos + cam.up() * 0.08, i > 60 && i % 20 < 3);
                g.step(|w, _| if w == ANN { c.clone() } else { Control::None });
            }
            assert_eq!(g.fighting().unwrap().cameras().len(), 5, "shot out");
        }
        g.with_fight(|f, h| f.harm_for_test(h, BOB, Some(ANN), Limb::Head, 400.0));
        rest(&mut g, 5);
        assert_eq!(g.fighting().unwrap().is_wanted(ANN), !shot_out, "shot out: {shot_out}");
    }
}

#[test]
fn a_bed_wakes_people_only_as_far_away_as_its_grade_reaches() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3);
    let flat = scene()[0].place.point("bed_1").unwrap().at;
    g.move_person(ANN, scene()[0].out(flat, DQuat::IDENTITY));
    rest(&mut g, 3);
    let hangar = g.sight().look(id(&g, ANN), &[]).into_iter().find(|i| ask(&mut g, ANN, FightAction::Rest { target: *i, point: "bed_1".into() }).is_ok());
    assert!(hangar.is_some());
    assert_eq!(wake(&mut g), "your flat at Corrin", "the bed she chose, close by");
    let vantry = scene().iter().find(|b| b.name == "vantry").unwrap();
    g.move_person(ANN, vantry.out(vantry.place.spawn("npc_street_3").unwrap().at, DQuat::IDENTITY));
    rest(&mut g, 3);
    assert_eq!(wake(&mut g), "the clinic at Vantry", "too far for a cot, and a sick bay is near");
}
