//! How the computer's fighters fight, and fights inside a ship, in the real game with the network left out.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{fight::*, msg::*, test::TestAsk, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{fight::aboard::Holds, game::{Game, Start}, preview::Preview};
use tl_sim::Own;

const ANN: AccountId = AccountId(3000);
type G = Game<MemoryStorage>;

fn open() -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = ["tern", "stray", "pick", "wren", "magpie", "drudge"].map(|m| (m.to_string(), ShipSpec::from_ron(&std::fs::read_to_string(data.join(format!("ships/{m}.ron"))).unwrap()).unwrap()));
    let mut game = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), HashMap::from(ships), 1_000_000).unwrap();
    game.start = Start::Flat;
    game.allow_tests();
    game.turn_on(Preview::Fight).unwrap();
    game.join(ANN, "Ann").unwrap();
    game
}

fn foot(g: &G) -> FootState {
    match g.snapshot(ANN).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    }
}

fn test(g: &mut G, ask: TestAsk) {
    g.request(ANN, TxId(rand::random()), Action::Test(ask)).unwrap();
}

fn heard(g: &mut G) -> Vec<FightEvent> {
    g.take_out().into_iter().filter(|(a, _)| *a == ANN).filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(e)) = m { Some(e) } else { None }).collect()
}


fn at_the_gorge() -> G {
    let mut g = open();
    test(&mut g, TestAsk::Mend);
    test(&mut g, TestAsk::Arm { guns: vec!["ostrell_p9".into(), "ostrell_sp2".into()] });
    test(&mut g, TestAsk::Go { to: "gorge_camp/arrive_1".into(), ship: false });
    g
}

#[test]
fn robbers_hide_shout_and_take_their_time_to_hit() {
    // One fight alone goes by luck: in a short one they have hardly reached their cover. So several are judged together.
    let fights: Vec<_> = std::thread::scope(|s| {
        let all: Vec<_> = (0..8).map(|n| s.spawn(move || walk_into_the_camp(n * 7))).collect();
        all.into_iter().map(|t| t.join().unwrap()).collect()
    });
    let (hidden, seen) = fights.iter().fold((0, 0), |a, f| (a.0 + f.0, a.1 + f.1));
    assert!(hidden * 4 > seen, "they keep behind things: {hidden} of {seen}");
    // How a robber's aim sways goes by their entity id, so now and then one is lucky at once. Mostly they are not.
    let mut before: Vec<usize> = fights.iter().map(|f| f.2).collect();
    before.sort();
    assert!(before[before.len() / 2] > 10, "the first shots mostly miss: {before:?}");
}

/// How often the robbers were hidden, of how often they were looked for, and the shots before the first hit, after
/// waiting so many more ticks.
fn walk_into_the_camp(wait: u32) -> (u32, u32, usize) {
    let mut g = at_the_gorge();
    let (mut shouts, mut shots, mut stung, mut first_hit) = (HashMap::<Shout, u32>::new(), 0, 0, None);
    let (mut hidden, mut seen, mut crouched) = (0, 0, 0);
    // Whoever is still looking at a black screen is left alone.
    for _ in 0..30 * 20 + wait {
        g.step(|_, _| Control::Foot(FootInput::default()));
    }
    assert!(!heard(&mut g).iter().any(|e| matches!(e, FightEvent::Shots { .. } | FightEvent::Stung { .. })), "nobody shoots before she moves");
    let mut spots: HashMap<EntityId, Vec<DVec3>> = HashMap::new();
    let at = foot(&g).pos;
    let ahead = FootInput { yaw: foot(&g).last_input_yaw, ..FootInput::default() };
    for tick in 0..60 * 30 {
        // She walks a third of the way in, then stands there and does nothing.
        let walk = foot(&g).pos.distance(at) < 9.0;
        let input = FootInput { move_dir: if walk { DVec3::NEG_Z } else { DVec3::ZERO }, ..ahead };
        g.step(|_, _| Control::Foot(input));
        g.with_fight(|f, h| {
            let eye = |who| f.fighter(who).map(|f| Pose { pos: f.eye(), ..f.foot.pose() }).unwrap();
            let me = eye(ANN);
            for (id, who, kind, pose) in f.people() {
                if !kind.starts_with("robber") || f.fighter(who).unwrap().mind.as_ref().unwrap().foe.is_none() {
                    continue;
                }
                seen += 1;
                let chest = eye(who);
                let frame = h.around.open_frame(&me);
                let (a, b) = (h.around.pose_in(&me, frame).unwrap().pos, h.around.pose_in(&chest, frame).unwrap().pos);
                hidden += u32::from(!h.around.clear(frame, a, b));
                crouched += u32::from(chest.pos.distance(pose.pos) < 1.3);
                if tick % 30 == 0 {
                    spots.entry(id).or_default().push(pose.pos);
                }
            }
        });
        for e in heard(&mut g) {
            match e {
                FightEvent::Shout { what, .. } => *shouts.entry(what).or_default() += 1,
                FightEvent::Shots { burst, .. } => shots += burst.shots.len(),
                FightEvent::Stung { .. } => {
                    stung += 1;
                    first_hit = first_hit.or(Some((tick, shots)));
                }
                _ => {}
            }
        }
        if !g.fighting().unwrap().body_of(ANN).unwrap().is_up() {
            println!("down after {} s", tick / 30);
            break;
        }
    }
    println!("shouts {shouts:?}, shots {shots}, hits {stung}, first {first_hit:?}, hidden {hidden} and crouched {crouched} of {seen}");
    for (id, at) in &spots {
        println!("{id:?} went {:.1} m", at.windows(2).map(|w| w[0].distance(w[1])).sum::<f64>());
    }
    assert!(shouts.contains_key(&Shout::Found));
    let (_, before) = first_hit.expect("whoever stands in the open is hit in the end");
    (hidden, seen, before)
}

#[test]
fn a_gun_laid_over_a_crate_is_steady() {
    let mut g = at_the_gorge();
    let camp = tl_sim::scene().iter().find(|b| b.name == "gorge_camp").unwrap();
    g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Draw { gun: Some(0) })).unwrap();
    let rests = |g: &mut G, x: f64, z: f64, crouch: bool| {
        g.move_person(ANN, camp.out(DVec3::new(x, 0.9, z), DQuat::IDENTITY));
        let yaw = foot(g).last_input_yaw;
        (0..60).for_each(|_| g.step(|_, _| Control::Foot(FootInput { yaw, crouch, gun: GunHold::Aiming, ..FootInput::default() })));
        let f = g.fighting().unwrap().fighter(ANN).unwrap();
        f.rested
    };
    assert!(rests(&mut g, 7.0, -2.0, false), "standing, over the cube beside it");
    assert!(!rests(&mut g, 7.0, -2.0, true), "crouched, it is in the way");
    assert!(rests(&mut g, 1.4, -3.4, false), "standing, over a crate");
    assert!(!rests(&mut g, 1.4, -34.0, true), "nothing to lie on here");
}

/// Turned so that -Z looks along `dir`.
fn looking(dir: DVec3) -> (f64, f64) {
    ((-dir.x).atan2(-dir.z), dir.normalize().y.asin())
}

/// Ann walks through a ship from `from` with a carbine and fights whoever is in her, as a plain player
/// would: up to whoever is nearest, and stops to shoot whoever she sees.
fn board(model: &str, kinds: &[&str], from: DVec3, secs: u64) -> (G, EntityId, bool) {
    let mut g = open();
    test(&mut g, TestAsk::Mend);
    test(&mut g, TestAsk::Ship { model: model.into() });
    test(&mut g, TestAsk::Arm { guns: vec!["ostrell_p9".into()] });
    let ship = g.ship(g.jobs().player(ANN).unwrap().first_ship).unwrap().0;
    assert_eq!(g.with_fight(|f, h| f.man(h, ship, kinds)), Some(kinds.len()));
    assert_eq!(g.fighting().unwrap().holds(ship), Holds::Crew);
    g.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: from, rot: DQuat::IDENTITY });
    g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Draw { gun: Some(0) })).unwrap();
    let cabin = tl_sim::cabin::cabin(model).unwrap();
    let mut asked = 0;
    let (mut shouts, mut shots, mut hits, mut stung) = (HashMap::<Shout, u32>::new(), 0, 0, 0);
    for tick in 0..secs * 30 {
        let (goal, seen, up, shut) = g.with_fight(|f, h| {
            let me = f.fighter(ANN).unwrap();
            let eye = me.eye();
            let mut foes: Vec<_> = f.crew(ship).filter(|(_, c)| c.body.is_up() && !c.given_up).map(|(_, c)| {
                let chest = c.foot.pos + c.foot.up() * c.foot.height * 0.7;
                (chest, h.around.clear(FrameId::Interior(ship), eye, chest))
            }).collect();
            foes.sort_by(|a, b| (!a.1, a.0.distance(eye)).partial_cmp(&(!b.1, b.0.distance(eye))).unwrap());
            // One of the crew may have been through before her.
            let doors = h.around.ships.iter().find(|s| s.id == ship).unwrap().doors;
            let shut: Vec<_> = cabin.doors.iter().filter(|d| doors.open(&d.name) < 0.1).map(|d| d.name.clone()).collect();
            (foes.first().map(|x| x.0 - eye), foes.first().is_some_and(|x| x.1), me.body.is_up(), shut)
        }).unwrap();
        // Without anyone in sight she goes from door to door, through the ship.
        let goal = goal.map(|goal| {
            let at = foot(&g).pos;
            let doors = cabin.doors.iter().filter(|d| !d.is_outer());
            let ahead = doors.filter(|d| (d.pos.z - at.z) * goal.z > -0.7).min_by(|a, b| a.pos.distance(at).total_cmp(&b.pos.distance(at)));
            match ahead.filter(|d| !seen && (d.pos.z - at.z).abs() < goal.z.abs()) {
                Some(d) => {
                    if d.pos.distance(at) < 1.5 && shut.contains(&d.name) && tick > asked + 30 {
                        asked = tick;
                        let _ = g.request(ANN, TxId(rand::random()), Action::Interact { target: ship, point: d.name.clone() });
                    }
                    let side = (at.z - d.pos.z).signum();
                    let lined_up = (at.x - d.pos.x).abs() < 0.2 || (at.z - d.pos.z).abs() < 0.3;
                    d.pos + DVec3::new(0.0, 1.5, if lined_up { -1.0 } else { 0.8 } * side) - at - DVec3::Y * 1.6
                }
                None => goal,
            }
        });
        let Some(goal) = goal.filter(|_| up) else {
            println!("{model}: over after {} s, Ann up {up}, holds {:?}", tick / 30, g.fighting().unwrap().holds(ship));
            println!("  shouts {shouts:?}, crew shots {shots}, Ann hit them {hits}, hit her {stung}");
            return (g, ship, up);
        };
        let me = foot(&g);
        let want = looking(me.basis.inverse() * goal);
        let turn = |a: f64, b: f64| ((b - a + std::f64::consts::PI).rem_euclid(std::f64::consts::TAU) - std::f64::consts::PI).clamp(-0.12, 0.12);
        let (yaw, pitch) = (turn(me.look_yaw, want.0), turn(me.look_pitch, want.1));
        let on = yaw.abs() < 0.03 && pitch.abs() < 0.03 && seen;
        let input = FootInput {
            move_dir: if seen { DVec3::ZERO } else { DVec3::NEG_Z },
            yaw: me.last_input_yaw + yaw,
            pitch: me.last_input_pitch + pitch,
            gun: if seen { GunHold::Aiming } else { GunHold::Ready },
            trigger: on && tick % 8 < 3,
            ..FootInput::default()
        };
        g.step(|_, _| Control::Foot(input));
        if g.fighting().unwrap().kit_of(ANN).unwrap().guns[0].loaded() == 0 {
            let _ = g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Reload { round: RoundKind::Standard }));
        }
        for e in heard(&mut g) {
            match e {
                FightEvent::Shout { what, .. } => *shouts.entry(what).or_default() += 1,
                FightEvent::Shots { burst, .. } => shots += burst.shots.len(),
                FightEvent::Hit { .. } => hits += 1,
                FightEvent::Stung { .. } => stung += 1,
                _ => {}
            }
        }
    }
    for (_, c) in g.fighting().unwrap().crew(ship) {
        println!("  {} at {} up {} given up {}", c.name, c.foot.pos, c.body.is_up(), c.given_up);
    }
    println!("  Ann at {}, shouts {shouts:?}, shots {shots}, hits {hits}, stung {stung}", foot(&g).pos);
    panic!("nobody has {model} after {secs} s");
}

#[test]
fn a_boarder_takes_a_raider_room_by_room() {
    const TWO: [&str; 2] = ["raider", "raider_shotgun"];
    // From just inside the outer door, and the magpie from her engine room too.
    for (model, crew, from) in [
        ("stray", &TWO[..1], DVec3::new(0.8, -0.95, -0.2)),
        ("pick", &TWO[..1], DVec3::new(0.7, -1.5, -0.9)),
        ("wren", &TWO[..], DVec3::new(0.8, -0.95, -1.4)),
        ("magpie", &["raider", "raider_shotgun", "raider"][..], DVec3::new(1.6, -1.5, -8.7)),
        ("magpie", &["raider", "raider_shotgun", "raider"][..], DVec3::new(0.0, -1.5, 11.0)),
    ] {
        let (g, ship, up) = board(model, crew, from, 120);
        assert_eq!(g.fighting().unwrap().holds(ship), if up { Holds::Boarders(ANN) } else { Holds::Crew });
    }
}

#[test]
fn a_crew_of_four_finds_room_on_both_decks_of_a_drudge() {
    let mut g = open();
    test(&mut g, TestAsk::Ship { model: "drudge".into() });
    let ship = g.ship(g.jobs().player(ANN).unwrap().first_ship).unwrap().0;
    assert_eq!(g.with_fight(|f, h| f.man(h, ship, &["raider", "raider_shotgun", "raider", "raider"])), Some(4));
    for _ in 0..30 * 20 {
        g.step(|_, _| Control::Foot(FootInput::default()));
    }
    let cabin = tl_sim::cabin::cabin("drudge").unwrap();
    let crew: Vec<_> = g.fighting().unwrap().crew(ship).map(|(_, f)| (f.foot.grounded, cabin.room(f.foot.pos + DVec3::Y * 0.2).map(|r| r.name.clone()))).collect();
    println!("{crew:?}");
    assert!(crew.iter().all(|(stands, room)| *stands && room.is_some()), "{crew:?}");
}
