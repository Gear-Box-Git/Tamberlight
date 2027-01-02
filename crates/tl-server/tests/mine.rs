//! Serving time in the Hale mine, and getting out of it, in the real game with the network left out.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{fight::*, msg::*, test::TestAsk, AccountId, EntityId, FrameId, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Built, Own};
use tl_world::body;

const ANN: AccountId = AccountId(2000);
type G = Game<MemoryStorage>;

fn built() -> &'static Built {
    scene().iter().find(|b| b.name == "hale_prison").unwrap()
}
fn foot(g: &G, who: AccountId) -> FootState {
    match g.snapshot(who).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    }
}
/// Where she is, in the mine's own axes.
fn at(g: &G) -> DVec3 {
    built().pose.rot.inverse() * (foot(g, ANN).pos - built().pose.pos)
}
fn rest(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::None);
    }
}
fn put(g: &mut G, to: DVec3) {
    g.move_person(ANN, built().out(to, DQuat::IDENTITY));
}
fn heard(g: &mut G) -> Vec<FightEvent> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == ANN);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(e)) = m { Some(e) } else { None }).collect()
}
fn jail(g: &mut G, at: &str) {
    g.request(ANN, TxId(rand::random()), Action::Test(TestAsk::Jail { at: at.into() })).unwrap();
}
/// Locked up at this mark. `now` decides which vent is loose and, with the tick, how the warders walk.
fn locked_up(now: u64, mark: &str) -> (G, EntityId) {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, now).unwrap();
    g.start = Start::Flat;
    g.allow_tests();
    g.turn_on(Preview::Fight).unwrap();
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 5);
    jail(&mut g, mark);
    rest(&mut g, 35);
    let mine = g.take_out().into_iter().find_map(|(_, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "hale_prison" => Some(id),
        _ => None,
    });
    (g, mine.expect("she sees the mine"))
}
fn labour(g: &mut G, target: EntityId, point: &str) -> Result<(), Refusal> {
    put(g, built().place.point(point).unwrap().at);
    rest(g, 2);
    g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Labour { target, point: point.into() }))
}
fn warders(g: &G) -> Vec<(DVec3, DVec3, bool)> {
    g.warders()
}

/// Three walk the old workings, go from mark to mark, stay on the floor, and never the same way twice.
#[test]
fn warders_walk_rounds_that_change() {
    let walk = |now: u64| {
        let (mut g, _) = locked_up(now, "cell_1");
        let mut went = vec![DVec3::splat(f64::MAX); 3];
        let mut far = [0.0; 3];
        let mut log = Vec::new();
        for _ in 0..90 {
            rest(&mut g, 30);
            let all = warders(&g);
            assert_eq!(all.len(), 3);
            log.push(all.iter().map(|a| (a.0.x as i32, a.0.z as i32)).collect::<Vec<_>>());
            for (i, (p, _, after)) in all.into_iter().enumerate() {
                assert!((-15.6..-14.2).contains(&p.y) && !after, "{p}");
                if went[i].x < 1e9 {
                    far[i] += went[i].distance(p);
                }
                went[i] = p;
            }
        }
        assert!(far.iter().all(|f| *f > 14.0), "someone hardly moved: {far:?} {log:?}");
        went
    };
    let (a, b) = (walk(1_000_000), walk(1_000_777));
    assert!(a.iter().zip(&b).any(|(a, b)| a.distance(*b) > 3.0), "both times they ended up at {a:?}");
}

/// Standing in front of a warder ends in the cell, with a minute more to serve; the player is warned first.
#[test]
fn a_warder_sees_runs_and_brings_back() {
    let (mut g, _) = locked_up(1_000_000, "cell_1");
    // Once the warder looks along a tunnel, and not at the rock beside it, where she would fall through the world.
    let front = (0..600).find_map(|_| {
        rest(&mut g, 1);
        let (p, way, _) = warders(&g)[0];
        let floor = |far: f64| {
            let at = (p + way.with_y(0.0).normalize() * far).with_y(-14.95);
            let under = tl_sim::ground_under(&g.world, &built().out(at, DQuat::IDENTITY), g.tick());
            under.is_some_and(|f| (-0.3..0.6).contains(&f.height)).then_some(at)
        };
        floor(1.5).and(floor(3.0)).and(floor(5.0)).and(floor(4.0))
    });
    put(&mut g, front.expect("a warder looks along a tunnel"));
    let mut told = Vec::new();
    for _ in 0..30 {
        rest(&mut g, 15);
        told.extend(heard(&mut g));
        if told.iter().any(|e| matches!(e, FightEvent::Caught { .. })) {
            break;
        }
    }
    let first = told.iter().position(|e| matches!(e, FightEvent::Watched { how, after: false, .. } if *how < 1.0));
    let after = told.iter().position(|e| matches!(e, FightEvent::Watched { after: true, .. }));
    let caught = told.iter().position(|e| matches!(e, FightEvent::Caught { more: 60 }));
    assert!(first.is_some() && first < after && after < caught, "{told:?}");
    rest(&mut g, 40);
    assert!(at(&g).y.abs() < 0.3, "she is in her cell: {}", at(&g));
    told.extend(heard(&mut g));
    let left = told.into_iter().filter_map(|e| if let FightEvent::Prison { left, .. } = e { left } else { None }).next_back();
    assert!(left.is_some_and(|l| l > 900), "{left:?}");
    assert!(warders(&g).iter().all(|w| !w.2));
}

/// Nobody minds an inmate at the lift, in the great chamber or anywhere up in the street.
#[test]
fn warders_leave_those_who_work_alone() {
    let (mut g, _) = locked_up(1_000_000, "cell_1");
    for p in ["below", "watch_g1", "post_hall_1", "post_lift_1"] {
        put(&mut g, built().place.spawn(p).unwrap().at + DVec3::X * 1.5);
        rest(&mut g, 240);
        let told = heard(&mut g);
        assert!(!told.iter().any(|e| matches!(e, FightEvent::Watched { .. } | FightEvent::Caught { .. })), "at {p}: {told:?}");
    }
}

/// Running behind a warder's back is heard and makes them call out. Creeping there is not.
#[test]
fn running_is_heard_and_creeping_is_not() {
    let marks: Vec<DVec3> = built().place.spawns.iter().filter(|s| s.name.starts_with("watch_q")).map(|s| s.at).collect();
    for run in [true, false] {
        let (mut g, _) = locked_up(1_000_000, "cell_1");
        // Once one of them is on the way from a mark with the others far off, she is put there.
        let mark = (0..6000).find_map(|_| {
            rest(&mut g, 1);
            let all = warders(&g);
            (0..3).find_map(|i| {
            let (p, way, _) = all[i];
            let behind = |m: &&DVec3| (6.0..10.0).contains(&m.distance(p)) && (p - **m).normalize().dot(way) > 0.9;
            marks.iter().find(behind).filter(|m| (0..3).all(|o| o == i || all[o].0.distance(**m) > 16.0))
            })
        }).expect("a warder who walks away from a mark");
        put(&mut g, *mark);
        g.take_out();
        let mut who = false;
        for i in 0..75u32 {
            let c = FootInput { move_dir: if i / 15 % 2 == 0 { DVec3::X } else { DVec3::NEG_X }, run, crouch: !run, ..Default::default() };
            g.step(|_, _| Control::Foot(c));
            who |= heard(&mut g).iter().any(|e| matches!(e, FightEvent::Shout { what: Shout::Who | Shout::Halt, .. }));
        }
        assert_eq!(who, run, "running {run}");
    }
}

/// One vent of the three is loose. Each of them gets its turn, and the other two only cost time.
#[test]
fn one_vent_is_loose_and_it_is_another_one_next_time() {
    let mut been = HashMap::<String, u32>::new();
    for now in 0..40 {
        let (g, _) = locked_up(1_000_000 + now * 61, "cell_1");
        *been.entry(g.fighting().unwrap().way_out(ANN).unwrap()).or_default() += 1;
        if been.len() == 3 {
            break;
        }
    }
    assert_eq!(been.len(), 3, "{been:?}");

    let (mut g, mine) = locked_up(1_000_000, "cell_1");
    let loose = g.fighting().unwrap().way_out(ANN).unwrap();
    for point in ["vent_1", "vent_2", "vent_3"].into_iter().filter(|p| **p != *loose) {
        labour(&mut g, mine, point).unwrap();
        rest(&mut g, 30 * 4);
        assert!(heard(&mut g).iter().any(|e| matches!(e, FightEvent::Fast)), "{point} should not move");
        assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::HALE));
    }
    labour(&mut g, mine, &loose).unwrap();
    rest(&mut g, 30 * 4);
    assert!(heard(&mut g).iter().any(|e| matches!(e, FightEvent::Draught { point } if *point == loose)), "air moves at the loose one");
    rest(&mut g, 30 * 9);
    assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::VANTRY));
    assert!(g.fighting().unwrap().is_wanted(ANN));
}

/// What an inmate carries is told, so the game can say what to do next.
#[test]
fn digging_says_what_is_carried() {
    let (mut g, mine) = locked_up(1_000_000, "cell_1");
    labour(&mut g, mine, "ore_2").unwrap();
    rest(&mut g, 30 * 8);
    assert!(heard(&mut g).iter().any(|e| matches!(e, FightEvent::Prison { ore: 10_000, .. })));
    labour(&mut g, mine, "weigh_1").unwrap();
    rest(&mut g, 30 * 2);
    let e = heard(&mut g);
    assert!(e.iter().any(|e| matches!(e, FightEvent::Prison { ore: 0, dug, .. } if dug.iter().sum::<i64>() == 10_000)), "{e:?}");
}

/// The mine holds air everywhere, and nothing in it harms anyone who only stands there.
#[test]
fn nobody_needs_a_helmet_anywhere_in_the_mine() {
    let (mut g, _) = locked_up(1_000_000, "cell_1");
    let own = |g: &G| g.snapshot(ANN).unwrap().0.own_person.unwrap();
    let marks = ["arrive_1", "cell_3", "below", "post_hall_1", "post_lift_1"].map(|n| built().place.spawn(n).unwrap().at);
    let points = ["ore_2", "ore_13", "cook_1", "mend_1", "vent_1", "vent_2", "vent_3"].map(|n| built().place.point(n).unwrap().at);
    for to in marks.into_iter().chain(points) {
        put(&mut g, to);
        rest(&mut g, 45);
        let p = own(&g);
        assert_eq!(p.outside, tl_core::person::Outside::Safe, "at {to}");
        assert!(p.limbs.iter().all(|l| *l > 0.999) && p.air > 0.99, "at {to}: {p:?}");
    }
}

/// Four of the nine lamps burn in the old workings. She is told which, and it is not always the same four.
#[test]
fn other_lamps_burn_next_time() {
    let mut seen = std::collections::HashSet::new();
    for now in 0..5 {
        let (mut g, _) = locked_up(1_000_000 + now * 61, "cell_1");
        jail(&mut g, "cell_1");
        rest(&mut g, 10);
        let told = heard(&mut g).into_iter().filter_map(|e| if let FightEvent::Lamps { lit } = e { Some(lit) } else { None }).next_back().expect("she is told");
        let all = g.fighting().unwrap().mine_lamps();
        assert_eq!(all.len(), 9);
        assert_eq!(told, all.iter().filter(|l| l.2).map(|l| l.0).collect::<Vec<_>>());
        assert_eq!(told.len(), 4);
        seen.insert(told);
    }
    assert!(seen.len() > 2, "{seen:?}");
}

/// Who crouches in the dark, beside a warder's beam, is missed where the same under a lamp is not.
#[test]
fn the_dark_hides_who_crouches_and_a_lamp_does_not() {
    // Out of so many moments 8.5 m off and well to one side of where a warder looks, with nothing between, she is seen in this many.
    const MOMENTS: usize = 6;
    let seen = |bright: bool, low: bool| {
        let (mut count, mut tried) = (0, 0);
        for now in 0..40 {
            let (mut g, _) = locked_up(1_000_000 + now * 61, "cell_1");
            let lamps = g.fighting().unwrap().mine_lamps();
            let mut was = warders(&g);
            let crossings: Vec<DVec3> = built().place.spawns.iter().filter(|s| s.name.starts_with("watch_q")).map(|s| s.at).collect();
            let place = (0..1500).find_map(|_| {
                rest(&mut g, 1);
                let all = warders(&g);
                let before = std::mem::replace(&mut was, all.clone());
                // One who walks between crossings looks ahead. One who stands turns, and may look away.
                all.iter().zip(before).filter(|(w, b)| w.0.distance(b.0) > 0.02 && crossings.iter().all(|c| c.distance(w.0) > 2.0)).find_map(|((p, way, _), _)| {
                    [-46.0_f64, -40.0, 40.0, 46.0].into_iter().find_map(|t| {
                        let at = *p + DQuat::from_rotation_y(t.to_radians()) * way.with_y(0.0).normalize() * 8.5;
                        let far = lamps.iter().filter(|l| l.2).map(|l| l.1.distance(at)).fold(f64::MAX, f64::min);
                        let out = |p: DVec3, up: f64| built().out(p + DVec3::Y * up, DQuat::IDENTITY).pos;
                        let sees = |up: f64| g.is_clear(FrameId::Body(body::HALE), out(*p, 1.5), out(at, up));
                        let alone = all.iter().filter(|o| o.0.distance(at) < 20.0).count() == 1;
                        (if bright { far < 5.0 } else { far > 7.0 } && alone && sees(0.5) && sees(1.2)).then_some(at)
                    })
                })
            });
            let Some(at) = place else { continue };
            put(&mut g, at);
            g.take_out();
            // Before they have turned much.
            for _ in 0..12 {
                let c = FootInput { crouch: low, ..Default::default() };
                g.step(|_, _| Control::Foot(c));
            }
            tried += 1;
            count += usize::from(heard(&mut g).iter().any(|e| matches!(e, FightEvent::Watched { .. })));
            if tried == MOMENTS {
                return count;
            }
        }
        panic!("only {tried} such moments");
    };
    let (dark, lit, standing) = (seen(false, true), seen(true, true), seen(false, false));
    println!("seen in the dark {dark}, under a lamp {lit}, with her own lamp {standing}, of {MOMENTS}");
    assert!(dark <= 1 && lit >= MOMENTS - 1 && standing >= MOMENTS - 1, "in the dark {dark}, under a lamp {lit}, with her own lamp {standing}");
}

/// The loose way shows at its hatch too, to whoever comes close. At the others nothing stirs.
#[test]
fn air_moves_at_the_right_hatch() {
    let (mut g, _) = locked_up(1_000_000, "cell_1");
    let loose = g.fighting().unwrap().way_out(ANN).unwrap();
    for n in 1..=3 {
        let hatch = format!("door_hatch_{n}");
        // A warder may come by and take her away first, so she comes back a few times.
        let felt = (0..6).any(|_| {
            put(&mut g, built().place.spawn("cell_1").unwrap().at);
            rest(&mut g, 90);
            put(&mut g, built().place.point(&hatch).unwrap().at);
            g.take_out();
            for _ in 0..95 {
                g.step(|_, _| Control::Foot(FootInput { crouch: true, ..Default::default() }));
            }
            heard(&mut g).iter().any(|e| matches!(e, FightEvent::Draught { point } if *point == hatch))
        });
        assert_eq!(felt, loose == format!("vent_{n}"), "{hatch}, and {loose} is loose");
    }
}

/// The game tells a tester which vent is loose once a sentence. It knows a new one by its lamps, so those
/// come first, even when nothing else has changed since the last.
#[test]
fn a_new_sentence_tells_of_its_lamps_before_its_vent() {
    let (mut g, _) = locked_up(1_000_000, "below");
    for _ in 0..3 {
        rest(&mut g, 3);
        heard(&mut g);
        jail(&mut g, "below");
        rest(&mut g, 1);
        let told = heard(&mut g);
        let lamps = told.iter().position(|e| matches!(e, FightEvent::Lamps { lit } if !lit.is_empty()));
        let vent = told.iter().position(|e| matches!(e, FightEvent::Draught { .. }));
        assert!(lamps.is_some() && lamps < vent, "{told:?}");
    }
}

/// Somebody who creeps to the hatch that leads out, waits for a clear lane and keeps still at the wall while a
/// warder goes by, is caught at times and gets through at others. Once nobody did, however careful.
#[test]
fn the_way_out_is_a_risk_and_not_a_wall() {
    const RUNS: u64 = 12;
    let through = |now: u64| {
        let (mut g, _) = locked_up(1_000_000 + now * 61, "below");
        let mut way = vec![[-20., 50.], [-27., 49.6], [-34., 44.], [-47., 38.]];
        way.extend_from_slice(match g.fighting().unwrap().way_out(ANN).unwrap().as_str() {
            "vent_1" => &[[-48.4, 31.], [-47., 24.], [-54., 22.7], [-61., 24.], [-71., 24.], [-76.8, 22.]],
            "vent_2" => &[[-61., 38.], [-60., 45.], [-61., 52.], [-66., 53.6], [-70., 53.4], [-75., 52.6], [-77., 54.6]],
            _ => &[[-61., 38.], [-60., 45.], [-61., 52.], [-60.4, 54.4]][..],
        });
        put(&mut g, DVec3::new(-20., -14.9, 50.));
        g.take_out();
        let mut next = 0;
        let (mut hold, mut back, mut hug) = (false, false, None::<DVec3>);
        for t in 0..30 * 180 {
            let here = at(&g).with_y(0.);
            let spot = |n: usize| DVec3::new(way[n][0], 0., way[n][1]);
            if t % 10 == 0 {
                let out = |p: DVec3, up: f64| built().out(p.with_y(-14.9 + up), DQuat::IDENTITY).pos;
                let known: Vec<_> = warders(&g).into_iter().map(|w| (w.0.with_y(0.), w.1.with_y(0.).normalize_or_zero(), w.2)).filter(|w| {
                    w.0.distance(here) < 14. || w.0.distance(here) < 28. && g.is_clear(FrameId::Body(body::HALE), out(w.0, 1.6), out(here, 1.))
                }).collect();
                let comes = known.iter().filter(|w| w.0.distance(here) < 14. && (w.1.dot((here - w.0).normalize_or_zero()) > 0.6 || w.0.distance(here) < 4.)).map(|w| w.0).next();
                let ahead = known.iter().any(|w| w.0.distance(spot(next)) < 7. || w.0.distance((spot(next) + here) / 2.) < 7.);
                back = comes.is_some_and(|w| next > 0 && w.distance(here) > 7. && spot(next - 1).distance(w) > here.distance(w) + 1.);
                if back && here.distance(spot(next - 1)) < 1. && next > 1 { next -= 1; }
                let side = comes.map(|w| DQuat::from_rotation_y(1.57) * (here - w).normalize_or(DVec3::X));
                if side.is_none() || back { hug = None; } else if hug.is_none() { hug = side; }
                hold = ahead || comes.is_some();
            }
            if hold {
                let to = if back { spot(next.max(1) - 1) - here } else { hug.unwrap_or_default() * 2. };
                // Pushing at the wall with nothing gained is standing still.
                let still = to.length() < 0.5 || (hug.is_some() && !back && t % 60 > 25);
                g.step(|_, _| Control::Foot(FootInput { move_dir: if still { DVec3::ZERO } else { to.normalize() }, crouch: true, ..Default::default() }));
                if heard(&mut g).iter().any(|e| matches!(e, FightEvent::Caught { .. })) {
                    return false;
                }
                continue;
            }
            let to = DVec3::new(way[next][0], 0., way[next][1]) - at(&g).with_y(0.);
            if to.length() < 0.7 {
                next += 1;
                if next == way.len() {
                    return true;
                }
                continue;
            }
            g.step(|_, _| Control::Foot(FootInput { move_dir: to.normalize(), crouch: true, ..Default::default() }));
            if heard(&mut g).iter().any(|e| matches!(e, FightEvent::Caught { .. })) {
                return false;
            }
        }
        false
    };
    let out = std::thread::scope(|s| {
        let all: Vec<_> = (0..4).map(|k| s.spawn(move || (k..RUNS).step_by(4).filter(|n| through(*n)).count())).collect();
        all.into_iter().map(|t| t.join().unwrap()).sum::<usize>()
    });
    assert!((2..=10).contains(&out), "{out} of {RUNS} got through");
}

/// Nobody creeps past a warder who is caught on something, so none may be for long, wherever somebody hides.
#[test]
fn no_warder_stands_about_for_minutes() {
    let trial = |now: u64, hides: DVec3| {
        let (mut g, _) = locked_up(now, "cell_1");
        put(&mut g, hides);
        let low = FootInput { crouch: true, ..Default::default() };
        let (mut spot, mut since) = ([DVec3::splat(f64::MAX); 3], [0; 3]);
        for t in 0..330 {
            (0..15).for_each(|_| g.step(|_, _| Control::Foot(low)));
            for (i, (p, _, _)) in warders(&g).into_iter().enumerate() {
                if p.distance(spot[i]) > 2.0 {
                    (spot[i], since[i]) = (p, t);
                }
                assert!(t - since[i] < 90, "warder {i} has stood at {:.1} for {} s", spot[i], (t - since[i]) / 2);
            }
        }
    };
    std::thread::scope(|s| {
        s.spawn(|| trial(1_001_500, DVec3::new(-60.0, -15.0, 45.0)));
        s.spawn(|| trial(1_002_900, DVec3::new(-34.0, -15.0, 44.0)));
    });
}
