//! Stopping somebody's crossing in the running world: players, raiders and the law. FLT-020.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{
    msg::*,
    ship::{FlightMode, PilotInput},
    test::TestAsk,
    AccountId, EntityId, FrameId, Pose, TxId,
};
use tl_flight::{damper, ShipSpec};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_world::{body, Environment, World};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type World_ = Game<MemoryStorage>;
type Told = Vec<(AccountId, GameEvent)>;

fn open(previews: &[Preview]) -> World_ {
    let mut game = open_for_play(&MemoryStorage::new(), previews);
    game.allow_tests();
    game
}

fn open_for_play(disk: &MemoryStorage, previews: &[Preview]) -> World_ {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let mut ships = HashMap::new();
    for f in std::fs::read_dir(data.join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron")) {
        ships.insert(f.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&f).unwrap()).unwrap());
    }
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    for p in previews {
        game.turn_on(*p).unwrap();
    }
    game
}

fn item(game: &World_, who: AccountId) -> tl_core::ItemId {
    game.jobs().player(who).unwrap().first_ship
}
fn id(game: &World_, who: AccountId) -> EntityId {
    game.ship(item(game, who)).unwrap().0
}
fn ask(game: &mut World_, who: AccountId, action: Action) -> Result<(), Refusal> {
    game.request(who, TxId(rand::random()), action)
}

/// In open space off the Ring, facing along -Z.
fn put(game: &mut World_, who: AccountId, off: DVec3, rot: DQuat) {
    let pos = World::tamber().body_pose(body::CORRIN, game.tick()).pos + DVec3::Z * 60_000.0 + off;
    let item = item(game, who);
    let s = game.ship_mut(item).unwrap();
    s.pose = Pose { frame: FrameId::System, pos, rot };
    s.vel = Default::default();
}

/// Everyone's hands for a while. Ann warms, tending with `skill` or not at all; the rest sit still.
fn fly(game: &mut World_, seconds: f64, skill: Option<f64>) -> Told {
    let mut told = Vec::new();
    for _ in 0..(seconds * 30.0) as u32 {
        let fitted = game.ship(item(game, ANN)).map(|s| s.0).and_then(|s| game.wicks_mut()?.get(s).copied());
        let stick = fitted.zip(skill).and_then(|(f, k)| Some(f.wick.crossing?.flame?.tend(f.drive.temper, f.damp, k))).unwrap_or_default();
        let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, rotate: DVec3::new(stick.y, -stick.x, 0.0), panels_open: true, ..Default::default() };
        let still = PilotInput { panels_open: true, ..Default::default() };
        game.step(|who, _| Control::Pilot(if who == ANN { go } else { still }));
        told.extend(game.take_out().into_iter().filter_map(|(a, m)| if let ToClient::Event(e) = m { Some((a, e)) } else { None }));
    }
    told
}

fn news(told: &Told, who: AccountId, ship: EntityId) -> Vec<WickNews> {
    told.iter().filter_map(|(a, e)| match e { GameEvent::Wick { ship: s, news } if *a == who && *s == ship => Some(*news), _ => None }).collect()
}

/// Ann is about to cross to Oru, and Bob's nose is on her from this far off.
fn two(previews: &[Preview], far: f64) -> (World_, EntityId, EntityId) {
    let mut game = open(previews);
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    put(&mut game, ANN, DVec3::ZERO, DQuat::IDENTITY);
    put(&mut game, BOB, DVec3::Z * far, DQuat::IDENTITY);
    fly(&mut game, 0.5, None);
    ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
    let (a, b) = (id(&game, ANN), id(&game, BOB));
    (game, a, b)
}

#[test]
fn a_player_damps_another_and_both_are_told() {
    let (mut game, ann, bob) = two(&[Preview::Wick], 9_000.0);
    ask(&mut game, BOB, Action::Damp { on: true }).unwrap();
    let told = fly(&mut game, 60.0, None);
    assert_eq!(news(&told, ANN, ann), [WickNews::Damped]);
    assert_eq!(news(&told, BOB, ann), [WickNews::Damped]);
    let holds: Vec<_> = told.iter().filter(|(a, _)| *a == ANN).filter_map(|(_, e)| if let GameEvent::Damper { by, on } = e { Some((*by, *on)) } else { None }).collect();
    assert_eq!(holds, [(bob, Some(ann)), (bob, None)]);
    let grips: Vec<_> = told.iter().filter(|(a, _)| *a == BOB).filter_map(|(_, e)| if let GameEvent::Damping { on: Some(on), far, grip } = e { Some((*on, *far, *grip)) } else { None }).collect();
    assert!(grips.iter().all(|g| g.0 == ann && (8_000.0..10_000.0).contains(&g.1)) && grips[0].2 > 0.95 && grips.last().unwrap().2 < 0.1, "{grips:?}");
    assert!(told.iter().all(|(a, e)| *a == BOB || !matches!(e, GameEvent::Damping { .. })), "only whoever does it is told how it goes");
    // Her glass is gone, she is where she was, and nothing keeps her from trying again.
    let f = *game.wicks_mut().unwrap().get(ann).unwrap();
    assert!(f.wick.crossing.is_none() && f.wick.glass < f.drive.glass - 3.0 && f.damp.is_none() && f.hold.is_none());
    // But he cannot light his own for a while.
    assert!(game.wicks_mut().unwrap().get(bob).unwrap().hold.is_some());
}

#[test]
fn a_good_pilot_gets_away_from_a_damper() {
    let (mut game, ann, _) = two(&[Preview::Wick], 9_000.0);
    ask(&mut game, BOB, Action::Damp { on: true }).unwrap();
    let told = fly(&mut game, 62.0, Some(0.9));
    assert_eq!(news(&told, ANN, ann), [WickNews::Crossed]);
}

#[test]
fn one_that_comes_late_pulls_her_short() {
    let (mut game, ann, _) = two(&[Preview::Wick], 9_000.0);
    fly(&mut game, 53.0, None);
    let (from, to) = { let c = game.wicks_mut().unwrap().get(ann).unwrap().wick.crossing.unwrap(); (c.from, c.to) };
    ask(&mut game, BOB, Action::Damp { on: true }).unwrap();
    let mut told = fly(&mut game, 9.0, None);
    assert_eq!(news(&told, ANN, ann), [WickNews::Short], "once");
    let at = game.ship(item(&game, ANN)).unwrap().1.pose;
    let part = (at.pos - from).length() / (to - from).length();
    assert!(at.frame == FrameId::System && (0.3..0.8).contains(&part), "{part}");
    told.extend(fly(&mut game, 1.0, None));
    assert!(game.wicks_mut().unwrap().embers().count() == 1 && news(&told, BOB, ann) == [WickNews::Short]);
    // In the dark for longer, then she can go on from there.
    fly_still(&mut game, 90.0);
    ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
    assert_eq!(news(&fly(&mut game, 70.0, None), ANN, ann), [WickNews::Crossed]);
}

#[test]
fn a_damper_needs_reach_aim_a_pilot_and_a_ship_that_has_one() {
    let crosses = |far: f64, turn: f64, then: fn(&mut World_)| {
        let (mut game, ann, _) = two(&[Preview::Wick], far);
        put(&mut game, BOB, DVec3::Z * far, DQuat::from_rotation_y(turn));
        ask(&mut game, BOB, Action::Damp { on: true }).unwrap();
        then(&mut game);
        news(&fly(&mut game, 62.0, None), ANN, ann) == [WickNews::Crossed]
    };
    let range = damper::fits()["tern"].range;
    assert!(!crosses(range - 1_500.0, 0.0, |_| ()));
    assert!(crosses(range + 1_500.0, 0.0, |_| ()), "out of reach");
    assert!(crosses(9_000.0, 1.0, |_| ()), "pointed elsewhere");
    assert!(crosses(9_000.0, 0.0, |g| ask(g, BOB, Action::Damp { on: false }).unwrap()), "switched off");
    assert!(crosses(9_000.0, 0.0, |g| ask(g, BOB, Action::LeaveSeat).unwrap()), "nobody at the controls");
    // Not without the drives, not from a dock or a passenger's seat, and not with no damper.
    let mut game = open(&[]);
    game.join(ANN, "Ann").unwrap();
    assert_eq!(ask(&mut game, ANN, Action::Damp { on: true }), Err(Refusal::Invalid));
    let mut game = open(&[Preview::Wick]);
    game.join(ANN, "Ann").unwrap();
    assert_eq!(ask(&mut game, ANN, Action::Damp { on: true }), Err(Refusal::Busy), "on the pad");
    ask(&mut game, ANN, Action::LeaveSeat).unwrap();
    assert_eq!(ask(&mut game, ANN, Action::Damp { on: true }), Err(Refusal::NotAllowed));
}

#[test]
fn it_is_the_wick_or_the_damper_and_never_both() {
    let (mut game, ann, _) = two(&[Preview::Wick], 9_000.0);
    ask(&mut game, ANN, Action::Damp { on: true }).unwrap();
    assert!(game.wicks_mut().unwrap().get(ann).unwrap().wick.crossing.is_none());
    ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
    assert_eq!(news(&fly(&mut game, 62.0, None), ANN, ann), [WickNews::Crossed]);
}

#[test]
fn a_hit_knocks_a_damper_out_for_a_while() {
    let (mut game, ann, bob) = two(&[Preview::Wick, Preview::Combat], 9_000.0);
    ask(&mut game, BOB, Action::Damp { on: true }).unwrap();
    // Well before the lights draw any raiders, who would damp her too.
    fly(&mut game, 5.0, None);
    let damped = |g: &mut World_| g.wicks_mut().unwrap().get(ann).unwrap().damp.is_some();
    assert!(damped(&mut game));
    game.combat_mut().unwrap().harm(EntityId(999_999), bob, 5.0);
    fly(&mut game, 0.2, None);
    assert!(!damped(&mut game));
    fly(&mut game, damper::STAGGER - 1.0, None);
    assert!(!damped(&mut game));
    fly(&mut game, 1.5, None);
    assert!(damped(&mut game), "and then it takes hold again by itself");
}

#[test]
fn stopping_an_honest_traveller_is_a_crime_and_stopping_the_wanted_is_not() {
    for wanted in [false, true] {
        let (mut game, ann, _) = two(&[Preview::Wick, Preview::Fight], 9_000.0);
        if wanted {
            game.with_fight(|f, h| f.charge_for_test(h, tl_law::Crime::Murder, ANN, BOB));
        }
        let crimes = |g: &World_, who| g.fighting().unwrap().record_of(who).crimes.len();
        let before = crimes(&game, ANN);
        ask(&mut game, BOB, Action::Damp { on: true }).unwrap();
        assert_eq!(news(&fly(&mut game, 60.0, None), ANN, ann), [WickNews::Damped]);
        assert_eq!((crimes(&game, ANN), crimes(&game, BOB) > 0), (before, !wanted), "wanted: {wanted}");
    }
}

fn alone() -> (World_, EntityId) {
    let mut game = open(&[Preview::Wick, Preview::Combat]);
    game.join(ANN, "Ann").unwrap();
    put(&mut game, ANN, DVec3::ZERO, DQuat::IDENTITY);
    fly(&mut game, 0.5, None);
    let ann = id(&game, ANN);
    (game, ann)
}

#[test]
fn raiders_come_to_the_light_and_hold_off() {
    let (mut crossed, mut put_out) = (0, 0);
    for skill in [Some(0.85), None] {
        let (mut game, ann) = alone();
        ask(&mut game, ANN, Action::Test(TestAsk::Interdict { runaway: false })).unwrap();
        ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
        let (mut told, mut held, mut nearest) = (Vec::new(), 0, f64::INFINITY);
        while news(&told, ANN, ann).is_empty() && told.len() < 50_000 {
            told.extend(fly(&mut game, 0.5, skill));
            let me = game.ship(item(&game, ANN)).unwrap().1.pose;
            let f = *game.wicks_mut().unwrap().get(ann).unwrap();
            held += usize::from(f.damp.is_some());
            if f.wick.crossing.is_some() {
                let c = game.combat_mut().unwrap();
                nearest = c.npcs().filter(|n| n.2.pose.frame == me.frame).map(|n| n.2.pose.pos.distance(me.pos)).fold(nearest, f64::min);
            }
            assert!(f.hold.is_none(), "nobody fires while the lights go out");
        }
        println!("{skill:?}: {:?}, damped for {} s, never nearer than {nearest:.0} m", news(&told, ANN, ann), held / 2);
        assert!(held > 10 && nearest > 3_500.0);
        match news(&told, ANN, ann)[..] {
            [WickNews::Crossed] => crossed += 1,
            [WickNews::Damped] => put_out += 1,
            ref n => panic!("{n:?}"),
        }
        if skill.is_none() {
            // And then they come in.
            fly_still(&mut game, 90.0);
            let me = game.ship(item(&game, ANN)).unwrap().1.pose;
            let c = game.combat_mut().unwrap();
            assert!(c.npcs().any(|n| n.2.pose.pos.distance(me.pos) < 3_500.0));
        }
    }
    assert_eq!((crossed, put_out), (1, 1));
}

#[test]
fn not_every_crossing_draws_raiders() {
    // The first lamp of each is seen or not by chance, so most go undisturbed.
    let mut met = 0;
    for _ in 0..12 {
        let (mut game, _) = alone();
        ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
        fly(&mut game, 16.0, None);
        met += usize::from(game.combat_mut().unwrap().npcs().next().is_some());
    }
    println!("{met} of 12");
    assert!(met < 10);
}

#[test]
fn a_raider_who_runs_crosses_by_the_same_rules_and_can_be_kept_from_it() {
    for damp in [false, true] {
        let (mut game, _) = alone();
        ask(&mut game, ANN, Action::Test(TestAsk::Interdict { runaway: true })).unwrap();
        let her = game.combat_mut().unwrap().npcs().next().unwrap().0;
        if damp {
            ask(&mut game, ANN, Action::Damp { on: true }).unwrap();
        }
        let from = game.ship(item(&game, ANN)).unwrap().1.pose;
        let (mut told, mut dimmest, mut seconds) = (Vec::new(), 0.0f32, 0.0);
        while news(&told, ANN, her).is_empty() && seconds < 120.0 {
            seconds += 0.5;
            // Ann keeps her nose on her.
            let at = game.combat_mut().unwrap().npc(her).map(|n| n.1.pose).expect("she is still here");
            let item = item(&game, ANN);
            let s = game.ship_mut(item).unwrap();
            let gap = at.pos - s.pose.pos;
            s.pose.rot = DQuat::from_rotation_arc(DVec3::NEG_Z, gap.normalize());
            dimmest = dimmest.max(game.combat_mut().unwrap().npc(her).unwrap().1.visible.dimmed);
            told.extend(fly_still(&mut game, 0.5));
        }
        let what = news(&told, ANN, her);
        println!("damped {damp}: {what:?} after {seconds} s, {dimmest}");
        let now = game.combat_mut().unwrap().npc(her).map(|n| n.1.pose).expect("she waits where she came out");
        if damp {
            assert_eq!(what, [WickNews::Damped]);
            assert!(now.pos.distance(from.pos) < 100_000.0);
        } else {
            assert!(what == [WickNews::Crossed] && dimmest > 0.9 && (59.0..80.0).contains(&seconds));
            assert!(now.pos.distance(from.pos) > 1.0e6);
            assert_eq!(game.wicks_mut().unwrap().embers().count(), 1, "it says where she went");
            fly_still(&mut game, 60.0);
            let later = game.combat_mut().unwrap().npc(her).map(|n| n.1.pose).expect("for a good while");
            assert!(later.pos.distance(now.pos) < 30_000.0);
        }
        }
}

/// Nobody touches anything.
fn fly_still(game: &mut World_, seconds: f64) -> Told {
    let mut told = Vec::new();
    for _ in 0..(seconds * 30.0) as u32 {
        game.step(|_, _| Control::Pilot(PilotInput { panels_open: true, ..Default::default() }));
        told.extend(game.take_out().into_iter().filter_map(|(a, m)| if let ToClient::Event(e) = m { Some((a, e)) } else { None }));
    }
    told
}

#[test]
fn in_a_test_world_raiders_come_to_a_wick_only_when_asked_for() {
    let trip = |asked: bool| {
        let mut game = open(&[Preview::Wick, Preview::Combat]);
        game.join(ANN, "Ann").unwrap();
        ask(&mut game, ANN, Action::Test(TestAsk::Go { to: "flight/far".into(), ship: true })).unwrap();
        if asked {
            ask(&mut game, ANN, Action::Test(TestAsk::Interdict { runaway: false })).unwrap();
        }
        fly_still(&mut game, 1.0);
        ask(&mut game, ANN, Action::PlotWick { to: Some(body::SILL) }).unwrap();
        let ann = id(&game, ANN);
        news(&fly(&mut game, 85.0, None), ANN, ann)
    };
    assert_eq!(trip(true), [WickNews::Damped]);
    // By chance they would come to three in ten.
    for _ in 0..12 {
        assert_eq!(trip(false), [WickNews::Crossed]);
    }
}

#[test]
fn in_a_world_for_play_raiders_come_by_chance() {
    let damped = (0..30).filter(|_| {
        // They leave those alone who have not finished a job yet. Test money counts as one.
        let disk = MemoryStorage::new();
        let mut before = open_for_play(&disk, &[Preview::Wick, Preview::Combat]);
        before.allow_tests();
        before.join(ANN, "Ann").unwrap();
        ask(&mut before, ANN, Action::Test(TestAsk::Money { amount: 1 })).unwrap();
        before.save();
        drop(before);
        let mut game = open_for_play(&disk, &[Preview::Wick, Preview::Combat]);
        game.join(ANN, "Ann").unwrap();
        let ship = id(&game, ANN);
        let seat = tl_sim::cabin::cabin("tern").unwrap().seat("seat_pilot").unwrap().pos;
        game.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: seat, rot: DQuat::IDENTITY });
        ask(&mut game, ANN, Action::Interact { target: ship, point: "seat_pilot".into() }).unwrap();
        put(&mut game, ANN, DVec3::ZERO, DQuat::IDENTITY);
        fly(&mut game, 0.5, None);
        ask(&mut game, ANN, Action::PlotWick { to: Some(body::ORU) }).unwrap();
        let ann = id(&game, ANN);
        news(&fly(&mut game, 62.0, None), ANN, ann) != [WickNews::Crossed]
    }).count();
    // Three in ten. Fewer than one or more than 22 happens once in many thousand runs.
    assert!((1..=22).contains(&damped), "{damped} of 30");
}
