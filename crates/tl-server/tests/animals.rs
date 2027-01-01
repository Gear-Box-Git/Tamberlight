//! The six animals in the running world.

use glam::DVec3;
use std::{collections::{BTreeMap, HashMap}, path::{Path, PathBuf}};
use tl_animals::{Act, Kind, Mode};
use tl_core::{animal::AnimalNews, fight::GunHold, msg::*, person::ToolHead, test::TestAsk, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::Game, preview::Preview};
use tl_sim::Own;

const ANN: AccountId = AccountId(1000);

fn data() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}

fn open(disk: &MemoryStorage, on: &[Preview]) -> Game<MemoryStorage> {
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data()).unwrap(), ships, 1_000).unwrap();
    game.data = Some(data());
    on.iter().for_each(|p| game.turn_on(*p).unwrap());
    game.allow_tests();
    game
}

fn wild(on: &[Preview]) -> Game<MemoryStorage> {
    let mut game = open(&MemoryStorage::new(), on);
    game.join(ANN, "Ann").unwrap();
    game
}

fn go(game: &mut Game<MemoryStorage>, kind: Kind) -> Result<(), Refusal> {
    let ship = kind == Kind::GasDrifter;
    game.request(ANN, TxId(rand::random()), Action::Test(TestAsk::Go { to: format!("animal/{}", kind.file()), ship }))
}

fn play(game: &mut Game<MemoryStorage>, seconds: f64, input: impl Fn() -> Control) -> Vec<ToClient> {
    let mut told = Vec::new();
    for _ in 0..(seconds * 30.0) as usize {
        game.step(|_, _| input());
        told.extend(game.take_out().into_iter().filter(|(a, _)| *a == ANN).map(|(_, m)| m));
    }
    told
}

fn still() -> Control {
    Control::Foot(FootInput::default())
}

/// Each animal this player has been told of, by the name of its kind.
fn met(told: &[ToClient]) -> BTreeMap<EntityId, String> {
    let one = |m: &ToClient| match m {
        ToClient::Spawn { id, kind: EntityKind::Animal { kind }, .. } => Some((*id, kind.clone())),
        _ => None,
    };
    told.iter().filter_map(one).collect()
}

fn acts(told: &[ToClient], of: EntityId) -> Vec<String> {
    let one = |m: &ToClient| match m {
        ToClient::Event(GameEvent::Animal(AnimalNews::Act { id, act, .. })) if *id == of => Some(act.clone()),
        _ => None,
    };
    told.iter().filter_map(one).collect()
}

#[test]
fn switched_off_there_are_none() {
    let mut game = wild(&[]);
    assert_eq!(go(&mut game, Kind::DuneGrazer), Err(Refusal::Invalid));
    assert!(game.animals().is_none());
}

#[test]
fn every_site_is_settled_on_ground_that_suits_it() {
    let game = wild(&[Preview::Animals]);
    let animals = game.animals().unwrap();
    let mut count = BTreeMap::new();
    for (body, _, wild) in animals.wild() {
        for a in &wild.animals {
            *count.entry(a.kind).or_insert(0) += 1;
            assert!(animals.fits(&game.world, body, a), "{a:?}");
        }
    }
    assert_eq!(count.len(), 6, "{count:?}");
    assert_eq!((count[&Kind::SillGiant], count[&Kind::IceEel]), (1, 1));
    let sites: usize = animals.wild().map(|w| w.2.groups.len()).sum();
    assert_eq!(sites, 12, "some home had no room");
}

#[test]
fn all_six_are_met_alive_and_they_keep_to_their_ground() {
    let mut game = wild(&[Preview::Animals]);
    let mut all = Vec::new();
    for kind in Kind::ALL {
        go(&mut game, kind).unwrap_or_else(|e| panic!("{}: {e:?}", kind.file()));
        all.extend(play(&mut game, 20.0, still));
        let told = &all;
        // Packs live near herds, so some have been seen already.
        let here: Vec<_> = met(told).into_iter().filter(|(_, k)| k == kind.file()).collect();
        assert!(!here.is_empty(), "no {} came into view", kind.file());
        assert!(here.iter().all(|(id, _)| !acts(told, *id).is_empty()), "nobody says what it does");
        let snap = game.snapshot(ANN).unwrap().0;
        let shown: Vec<_> = snap.entities.iter().filter(|e| here.iter().any(|(id, _)| *id == e.id)).collect();
        assert!(!shown.is_empty(), "{} is in no snapshot", kind.file());
        let me = game.where_is(ANN).unwrap();
        for e in &shown {
            assert!(e.pose.pos.is_finite() && e.vel.linear.length() < 14.0, "{e:?}");
        }
        println!("{}: {} in view, {:?}", kind.file(), here.len(), me.frame);
        let animals = game.animals().unwrap();
        for (body, _, wild) in animals.wild() {
            for a in wild.animals.iter().filter(|a| a.kind == kind) {
                assert!(animals.fits(&game.world, body, a), "{a:?}");
            }
        }
    }
}

// Meeting them closely.

fn foot(g: &Game<MemoryStorage>) -> FootState {
    match g.own_view(ANN).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    }
}

/// Looks at a place in the frame she stands in.
fn look(g: &Game<MemoryStorage>, at: DVec3) -> FootInput {
    let me = foot(g);
    let d = me.basis.inverse() * (at - (me.pos + me.up() * (me.height - 0.12)));
    let d = d.normalize();
    let (yaw, pitch) = ((-d.x).atan2(-d.z), d.y.asin());
    FootInput { yaw: me.last_input_yaw + yaw - me.look_yaw, pitch: me.last_input_pitch + pitch - me.look_pitch, ..Default::default() }
}

fn nearest(g: &Game<MemoryStorage>, kind: Kind) -> (Pose, Act, f64) {
    let me = g.where_is(ANN).unwrap();
    let all = g.animals().unwrap().shown().iter().filter(|s| s.kind == kind && s.state.pose.frame == me.frame);
    let s = all.min_by(|a, b| a.state.pose.pos.distance(me.pos).total_cmp(&b.state.pose.pos.distance(me.pos))).expect("one in view");
    let animals = g.animals().unwrap();
    let all = animals.wild().flat_map(|w| &w.2.animals).filter(|a| a.kind == kind);
    let a = all.min_by(|a, b| a.pos.distance(s.state.pose.pos).total_cmp(&b.pos.distance(s.state.pose.pos))).unwrap();
    (s.state.pose, a.act, a.health)
}

fn beside(g: &mut Game<MemoryStorage>, kind: Kind, far: f64) {
    let (at, ..) = nearest(g, kind);
    let side = at.pos + at.rot * DVec3::X * far;
    let ground = g.world.surface(match at.frame { FrameId::Body(b) => b, _ => panic!() }, side).unwrap().0;
    let r = g.world.body(match at.frame { FrameId::Body(b) => b, _ => panic!() }).unwrap().radius;
    g.move_person(ANN, Pose { pos: side.normalize() * (r + ground + 0.05), ..at });
}

fn stand_by(g: &mut Game<MemoryStorage>, kind: Kind) {
    go(g, kind).unwrap();
    play(g, 1.0, still);
}

#[test]
fn a_scanner_fills_the_notes_and_they_are_kept() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, &[Preview::Animals]);
    g.join(ANN, "Ann").unwrap();
    stand_by(&mut g, Kind::DuneGrazer);
    let mut cards = Vec::new();
    for _ in 0..30 * 25 {
        let (at, ..) = nearest(&g, Kind::DuneGrazer);
        let input = FootInput { tool: Some(ToolHead::Scan), trigger: true, ..look(&g, at.pos + at.up() * 1.4) };
        g.step(|_, _| Control::Foot(input));
        cards.extend(g.take_out().into_iter().filter_map(|(_, m)| match m {
            ToClient::Event(GameEvent::Animal(AnimalNews::Notes(c))) => Some(c),
            _ => None,
        }));
    }
    let last = cards.last().expect("nothing learned");
    assert_eq!((last.scanned, last.lines.len(), last.of), (1.0, 4, 4), "{last:?}");
    assert!(cards.len() < 70, "{} messages", cards.len());
    assert!(cards.windows(2).all(|w| w[1].scanned >= w[0].scanned));
    g.save();
    let again = open(&disk, &[Preview::Animals]);
    assert_eq!(again.animals().unwrap().notes(ANN).unwrap().species[&Kind::DuneGrazer].scanned, 1.0);
    // And a world without animals still opens.
    assert!(open(&disk, &[]).animals().is_none());
}

#[test]
fn a_pack_bites_whoever_walks_into_it() {
    let mut g = wild(&[Preview::Fight, Preview::Animals]);
    stand_by(&mut g, Kind::PackHunter);
    beside(&mut g, Kind::PackHunter, 4.0);
    let mut acts = std::collections::BTreeSet::new();
    let mut hurt = false;
    for _ in 0..30 * 40 {
        g.step(|_, _| still());
        acts.insert(format!("{:?}", nearest(&g, Kind::PackHunter).1));
        hurt = g.fighting().unwrap().body_of(ANN).unwrap().health().iter().any(|h| *h < 1.0);
        if hurt {
            break;
        }
    }
    assert!(hurt && acts.contains("Attack"), "{acts:?}");
}

#[test]
fn a_herd_that_is_shot_at_runs_and_a_grazer_can_be_killed() {
    let mut g = wild(&[Preview::Fight, Preview::Animals]);
    stand_by(&mut g, Kind::DuneGrazer);
    beside(&mut g, Kind::DuneGrazer, 20.0);
    play(&mut g, 0.5, still);
    g.with_fight(|f, _| f.arm_for_test(ANN, "dray_steward"));
    let (whole, start) = (nearest(&g, Kind::DuneGrazer).2, g.animals().unwrap().wild().map(|w| w.2.animals.len()).sum::<usize>());
    let mut least = f64::MAX;
    let mut fled = false;
    for i in 0..30 * 12 {
        let (at, _, health) = nearest(&g, Kind::DuneGrazer);
        least = least.min(health);
        let input = FootInput { gun: GunHold::Aiming, trigger: i % 8 < 4, ..look(&g, at.pos + at.up() * 1.45) };
        g.step(|_, _| Control::Foot(input));
        fled |= g.animals().unwrap().wild().any(|w| w.2.groups.iter().any(|g| matches!(g.mode, Mode::Flee(_))));
    }
    println!("health {whole} to {least}, {start} animals");
    assert!(fled && least < whole, "{least} of {whole}");
}

#[test]
fn the_giant_crushes_whoever_stands_where_it_steps() {
    let mut g = wild(&[Preview::Fight, Preview::Animals]);
    stand_by(&mut g, Kind::SillGiant);
    // Each foot goes down once in its walk, eleven seconds long: stand under one until it does.
    let mut down = false;
    for _ in 0..30 * 90 {
        let (at, act, _) = nearest(&g, Kind::SillGiant);
        if act == Act::Go {
            let under = at.pos + at.rot * DVec3::new(6.3, 0.0, -9.0);
            let (h, _) = g.world.surface(3, under).unwrap();
            let r = g.world.body(3).unwrap().radius;
            g.move_person(ANN, Pose { pos: under.normalize() * (r + h), ..at });
        }
        g.step(|_, _| still());
        if !g.fighting().unwrap().body_of(ANN).unwrap().is_up() {
            down = true;
            break;
        }
    }
    assert!(down, "nobody was trodden on");
}

#[test]
fn the_eel_goes_for_a_diver_and_leaves_the_shore_alone() {
    let mut g = wild(&[Preview::Fight, Preview::Animals]);
    stand_by(&mut g, Kind::IceEel);
    play(&mut g, 40.0, still);
    let whole = |g: &Game<MemoryStorage>| g.fighting().unwrap().body_of(ANN).unwrap().health().iter().all(|h| *h >= 1.0);
    assert!(whole(&g), "bitten on dry land");
    let (at, ..) = nearest(&g, Kind::IceEel);
    for _ in 0..20 {
        play(&mut g, 6.0, still);
        go(&mut g, Kind::IceEel).expect("it can be met wherever it has swum to");
    }
    let mut bitten = false;
    for i in 0..30 * 60 {
        if i % 30 == 0 {
            // Held under, at the bottom of the pool.
            let c = g.world.caves().unwrap().inside(&g.world, 2, at.pos).unwrap();
            let floor = c.floor(c.local(at.pos)).unwrap().0;
            let pos = c.body(floor + DVec3::Y * 0.05);
            g.move_person(ANN, Pose { pos, ..at });
        }
        g.step(|_, _| still());
        bitten |= g.animals().unwrap().wild().any(|w| w.2.animals.iter().any(|a| a.kind == Kind::IceEel && a.act == Act::Attack));
    }
    assert!(bitten, "it never struck");
}

/// Everything awake at once, by people standing beside each kind.
#[test]
fn animals_cost_little() {
    for kind in Kind::ALL {
        let mut g = wild(&[Preview::Animals]);
        let base = {
            let t = std::time::Instant::now();
            play(&mut g, 4.0, still);
            t.elapsed().as_secs_f64()
        };
        go(&mut g, kind).unwrap();
        play(&mut g, 2.0, still);
        let t = std::time::Instant::now();
        play(&mut g, 10.0, still);
        let ms = |s: f64, seconds: f64| s * 1000.0 / (seconds * 30.0);
        println!("{:12} {:.3} ms a tick beside them, {:.3} at home", kind.file(), ms(t.elapsed().as_secs_f64(), 10.0), ms(base, 4.0));
    }
}

/// Ten minutes beside each kind, looking for anything that gets stuck, leaves its ground or jumps.
#[test]
#[ignore = "half a minute; run it after changing how they live"]
fn nothing_goes_wrong_in_ten_minutes() {
    let only = std::env::var("ANIMAL").ok();
    for kind in Kind::ALL.into_iter().filter(|k| only.as_ref().is_none_or(|o| o == k.file())) {
        let mut g = wild(&[Preview::Animals]);
        go(&mut g, kind).unwrap();
        let mut was: BTreeMap<EntityId, DVec3> = BTreeMap::new();
        let (mut blocked, mut seen, mut far, mut news, mut deaths) = (0, 0, 0.0f64, 0, 0);
        let mut acts: BTreeMap<String, u32> = BTreeMap::new();
        for i in 0..30 * 600 {
            g.step(|_, _| still());
            news += g.take_out().iter().filter(|(_, m)| matches!(m, ToClient::Event(GameEvent::Animal(_)))).count();
            if i % 2 == 1 {
                continue;
            }
            let animals = g.animals().unwrap();
            for s in animals.shown() {
                let p = s.state.pose.pos;
                if let Some(old) = was.insert(s.state.id, p) {
                    assert!(old.distance(p) < 2.0, "{} jumped {:.1} m", s.kind.file(), old.distance(p));
                }
            }
            for (body, _, w) in animals.wild() {
                for a in w.animals.iter().filter(|a| a.kind == kind) {
                    assert!(animals.fits(&g.world, body, a), "{a:?}");
                    let group = w.groups.iter().find(|g| g.id == a.group).unwrap();
                    if i % 30 == 0 {
                        seen += 1;
                        blocked += u32::from(a.blocked);
                        far = far.max(a.pos.distance(group.home));
                        *acts.entry(format!("{:?}", a.act)).or_default() += 1;
                        deaths += u32::from(!a.alive());
                    }
                }
            }
        }
        println!("{:12} blocked {:.1}%, furthest {far:.0} m from home, {:.1} messages a second, dead {deaths}, {acts:?}", kind.file(), 100.0 * f64::from(blocked) / f64::from(seen), news as f64 / 600.0);
    }
}
