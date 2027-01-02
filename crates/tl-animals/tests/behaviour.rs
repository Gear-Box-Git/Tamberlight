//! Plays each animal on a small round moon and watches what it does.

use glam::DVec3;
use tl_animals::*;
use tl_core::EntityId;

const R: f64 = 200_000.0;
const DT: f64 = 1.0 / 30.0;

/// A smooth moon. Eels get a pool below the surface, drifters a windy sky above it.
struct Moon {
    wall: Option<(DVec3, f64)>,
    wind: DVec3,
}

impl Habitat for Moon {
    fn up(&self, p: DVec3) -> DVec3 {
        p.normalize()
    }
    fn ground(&self, p: DVec3) -> Option<Ground> {
        let n = p.normalize();
        Some(Ground { point: n * R, normal: n })
    }
    fn flow(&self, _: DVec3) -> DVec3 {
        self.wind
    }
    fn allowed(&self, kind: Kind, p: DVec3) -> bool {
        let clear = self.wall.is_none_or(|(c, r)| p.distance(c) > r);
        clear
            && match kind {
                Kind::IceEel => p.length() < R - 5.0 && p.length() > R - 90.0,
                Kind::GasDrifter => p.length() > R + 100.0,
                _ => true,
            }
    }
}

const CALM: Moon = Moon { wall: None, wind: DVec3::ZERO };

fn cat() -> Catalogue {
    Catalogue::load(&std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data/animals")).unwrap()
}

fn at(x: f64, z: f64) -> DVec3 {
    DVec3::new(x, R, z).normalize() * R
}

fn person(pos: DVec3) -> Presence {
    Presence { entity: EntityId(9), kind: PresenceKind::Person, pos, vel: DVec3::ZERO, noise: 0.0, light: false }
}

fn world(kind: Kind, home: DVec3, n: u32) -> (Catalogue, Wildlife) {
    let c = cat();
    let mut w = Wildlife::default();
    w.add_group(&c, &CALM, kind, home, 200.0, n, 7, vec![]);
    (c, w)
}

fn run(w: &mut Wildlife, c: &Catalogue, hab: &Moon, seconds: f64, mut around: impl FnMut(f64, &Wildlife) -> Vec<Presence>) -> Vec<Event> {
    let mut ev = Vec::new();
    for i in 0..(seconds / DT) as usize {
        let a = around(i as f64 * DT, w);
        w.step(c, hab, &a, DT, &mut ev);
        for x in &w.animals {
            assert!(x.pos.is_finite() && x.speed >= 0.0, "{x:?}");
            assert!((x.heading.length() - 1.0).abs() < 1e-6);
        }
    }
    ev
}

#[test]
fn it_fills_every_home_and_there_is_one_giant() {
    let c = cat();
    let mut seen = std::collections::BTreeMap::new();
    for body in ["oru", "sill", "ondra"] {
        let mut k = 0.0;
        let w = Wildlife::populate(&c, body, &CALM, 1, |s| {
            k += 3000.0;
            Some((at(k, 0.0) + if s.kind == Kind::GasDrifter { DVec3::Y * 500.0 } else if s.kind == Kind::IceEel { DVec3::Y * -40.0 } else { DVec3::ZERO }, vec![]))
        });
        for a in &w.animals {
            *seen.entry(a.kind).or_insert(0) += 1;
        }
    }
    assert_eq!(seen.len(), 6);
    assert_eq!(seen[&Kind::SillGiant], 1);
    assert!(seen[&Kind::DuneGrazer] > 30);
}

#[test]
fn same_seed_same_animals() {
    let go = || {
        let (c, mut w) = world(Kind::DuneGrazer, at(0.0, 0.0), 12);
        run(&mut w, &c, &CALM, 60.0, |t, _| vec![person(at(60.0 - t, 0.0))]);
        w
    };
    assert_eq!(go(), go());
}

#[test]
fn saved_animals_carry_on_exactly() {
    let (c, mut w) = world(Kind::DuneGrazer, at(0.0, 0.0), 6);
    let still = |_: f64, _: &Wildlife| vec![person(at(100.0, 0.0))];
    run(&mut w, &c, &CALM, 20.0, still);
    let mut copy: Wildlife = ron::from_str(&ron::to_string(&w).unwrap()).unwrap();
    run(&mut w, &c, &CALM, 20.0, still);
    run(&mut copy, &c, &CALM, 20.0, still);
    for (a, b) in w.animals.iter().zip(&copy.animals) {
        assert!(a.pos.distance(b.pos) < 1e-3 && a.act == b.act);
    }
}

#[test]
fn nobody_near_means_no_work() {
    let (c, mut w) = world(Kind::DuneGrazer, at(0.0, 0.0), 12);
    let before = w.animals.iter().map(|a| a.pos).collect::<Vec<_>>();
    run(&mut w, &c, &CALM, 60.0, |_, _| vec![person(at(5000.0, 0.0))]);
    assert_eq!(before, w.animals.iter().map(|a| a.pos).collect::<Vec<_>>());
}

/// The rule that keeps feet honest: a body only travels while its clip shows it travelling.
#[test]
fn movement_always_matches_the_act() {
    let c = cat();
    let mut w = Wildlife::default();
    w.add_group(&c, &CALM, Kind::DuneGrazer, at(0.0, 0.0), 200.0, 10, 3, vec![]);
    w.add_group(&c, &CALM, Kind::PackHunter, at(150.0, 0.0), 300.0, 5, 4, vec![]);
    w.add_group(&c, &CALM, Kind::CaveCrab, at(-60.0, 0.0), 30.0, 6, 5, vec![]);
    w.groups[1].hunger = 0.9;
    let mut last: std::collections::BTreeMap<AnimalId, Animal> = Default::default();
    for i in 0..(240.0 / DT) as usize {
        let t = i as f64 * DT;
        let p = Presence { light: true, vel: DVec3::X * 1.4, ..person(at(-90.0 + 0.6 * t, 3.0)) };
        w.step(&c, &CALM, &[p], DT, &mut Vec::new());
        for a in &w.animals {
            if let Some(b) = last.insert(a.id, a.clone()) {
                let moved = a.pos.distance(b.pos) / DT;
                let spec = c.get(a.kind);
                // The dead skid on, as whoever_is_killed_on_the_run_skids_to_a_stop has it.
                if a.alive() && !a.act.is_moving() && !b.act.is_moving() {
                    assert!(moved < 0.05, "{:?} slid at {moved:.2} m/s while {:?}", a.kind, a.act);
                }
                assert!(moved <= spec.top() * 1.02, "{:?} moved at {moved}", a.kind);
                let turned = a.heading.angle_between(b.heading) / DT;
                let most = spec.gaits.iter().map(|g| g.turn).fold(spec.pivot, f64::max);
                assert!(turned <= most * 1.05 + 1e-6, "{:?} turned at {turned}", a.kind);
                if a.kind != Kind::CaveCrab && moved > 0.1 {
                    assert!((a.pos - b.pos).dot(a.heading) > 0.0, "{:?} went backwards", a.kind);
                }
            }
        }
    }
}

#[test]
fn grazers_graze_then_bolt_together_and_settle() {
    let (c, mut w) = world(Kind::DuneGrazer, at(0.0, 0.0), 12);
    let mut grazed = 0;
    run(&mut w, &c, &CALM, 120.0, |_, w| {
        grazed += w.animals.iter().filter(|a| a.act == Act::Graze).count();
        vec![person(at(400.0, 0.0))]
    });
    assert!(grazed > 1000);
    let mid = |w: &Wildlife| w.animals.iter().map(|a| a.pos).sum::<DVec3>() / w.animals.len() as f64;
    let start = mid(&w);
    // someone runs straight at them
    run(&mut w, &c, &CALM, 12.0, |t, _| vec![Presence { vel: DVec3::NEG_X * 6.0, noise: 1.0, ..person(start + DVec3::X * (50.0 - 5.0 * t).max(0.0)) }]);
    assert!(w.animals.iter().all(|a| a.act == Act::Go && a.speed > 5.0), "{:?}", w.animals.iter().map(|a| (a.act, a.speed)).collect::<Vec<_>>());
    assert!(mid(&w).distance(start) > 30.0);
    let far = w.animals.iter().map(|a| a.pos.distance(mid(&w))).fold(0.0, f64::max);
    assert!(far < 80.0, "herd scattered to {far}");
    run(&mut w, &c, &CALM, 90.0, |_, _| vec![person(start)]);
    assert!(matches!(w.groups[0].mode, Mode::Calm));
}

#[test]
fn a_quiet_slow_person_gets_closer_than_a_loud_one() {
    let closest = |speed: f64, noise: f64| {
        let (c, mut w) = world(Kind::DuneGrazer, at(0.0, 0.0), 1);
        let mut d = 0.0;
        for i in 0..100_000 {
            let x = 120.0 - speed * i as f64 * DT;
            let p = Presence { vel: DVec3::NEG_X * speed, noise, ..person(at(x, 0.0)) };
            d = p.pos.distance(w.animals[0].pos);
            w.step(&c, &CALM, &[p], DT, &mut Vec::new());
            if matches!(w.groups[0].mode, Mode::Flee(_)) {
                break;
            }
        }
        d
    };
    let (quiet, loud) = (closest(0.8, 0.0), closest(6.0, 1.0));
    assert!(quiet < 17.0 && loud > 30.0, "{quiet} {loud}");
}

#[test]
fn a_hungry_pack_brings_down_a_grazer_and_eats() {
    let c = cat();
    let mut kills = 0;
    let mut hunts = 0;
    for seed in 0..6 {
        let mut w = Wildlife::default();
        w.add_group(&c, &CALM, Kind::DuneGrazer, at(0.0, 0.0), 100.0, 10, seed, vec![]);
        w.add_group(&c, &CALM, Kind::PackHunter, at(160.0, 0.0), 300.0, 5, seed + 50, vec![]);
        w.groups[1].hunger = 0.9;
        let (mut stalked, mut hunted, mut ate) = (false, false, false);
        let ev = run(&mut w, &c, &CALM, 240.0, |_, w| {
            stalked |= w.animals.iter().any(|a| a.act == Act::Stalk);
            hunted |= matches!(w.groups[1].mode, Mode::Hunt(_));
            ate |= w.animals.iter().any(|a| a.act == Act::Feed);
            vec![person(at(0.0, 500.0))]
        });
        assert!(stalked, "seed {seed} never stalked");
        hunts += i32::from(hunted);
        if ev.iter().any(|e| matches!(e, Event::Died { kind: Kind::DuneGrazer, .. })) {
            println!("{:?} {:?}", w.groups[1], w.animals.iter().filter(|a| a.group.0 == 1).map(|a| (a.act, a.speed, a.act_for)).collect::<Vec<_>>());
            assert!(ate, "seed {seed} killed but did not eat");
            kills += 1;
        }
    }
    assert!(hunts == 6 && kills >= 2, "{hunts} hunts, {kills} kills");
}

#[test]
fn a_pack_warns_first_and_lets_you_leave() {
    let (c, mut w) = world(Kind::PackHunter, at(0.0, 0.0), 5);
    w.groups[0].hunger = 0.0;
    let ev = run(&mut w, &c, &CALM, 20.0, |_, _| vec![person(at(27.0, 0.0))]);
    assert!(ev.iter().any(|e| matches!(e, Event::Voice { act: Act::Threat, .. })));
    assert!(!ev.iter().any(|e| matches!(e, Event::Struck { .. })), "bit without cause");
    let ev = run(&mut w, &c, &CALM, 30.0, |t, _| vec![person(at(27.0 + 2.0 * t, 0.0))]);
    assert!(!ev.iter().any(|e| matches!(e, Event::Struck { .. })));
    assert!(matches!(w.groups[0].mode, Mode::Calm));
}

#[test]
fn a_pack_bites_if_you_walk_in_and_runs_when_beaten() {
    let (c, mut w) = world(Kind::PackHunter, at(0.0, 0.0), 5);
    let ev = run(&mut w, &c, &CALM, 40.0, |t, _| vec![person(at((20.0 - t).max(2.0), 0.0))]);
    assert!(ev.iter().any(|e| matches!(e, Event::Struck { target: EntityId(9), .. })));
    let mut ev = Vec::new();
    for id in w.animals.iter().take(3).map(|a| a.id).collect::<Vec<_>>() {
        w.hurt(&c, id, 999.0, at(2.0, 0.0), Some(EntityId(9)), &mut ev);
    }
    assert_eq!(ev.iter().filter(|e| matches!(e, Event::Died { .. })).count(), 3);
    run(&mut w, &c, &CALM, 15.0, |_, _| vec![person(at(2.0, 0.0))]);
    assert!(w.animals.iter().filter(|a| a.alive()).all(|a| a.pos.distance(at(2.0, 0.0)) > 40.0));
}

#[test]
fn crabs_run_side_on_from_light_and_pinch_when_cornered() {
    let (c, mut w) = world(Kind::CaveCrab, at(0.0, 0.0), 1);
    let lamp = |x| Presence { light: true, ..person(at(x, 0.0)) };
    let from = w.animals[0].pos;
    let mut sideways = false;
    run(&mut w, &c, &CALM, 6.0, |_, w| {
        sideways |= w.animals[0].slip.abs() > 0.9;
        vec![lamp(from.x + 4.0)]
    });
    assert!(sideways && w.animals[0].pos.distance(from) > 2.0);
    let near = w.animals[0].pos;
    let ev = run(&mut w, &c, &CALM, 10.0, |_, _| vec![person(near + DVec3::X * 0.8)]);
    assert!(ev.iter().any(|e| matches!(e, Event::Struck { .. })));
    // a rockfall makes it go flat
    run(&mut w, &c, &CALM, 3.0, |_, _| vec![Presence { noise: 50.0, ..person(at(60.0, 0.0)) }]);
    assert_eq!(w.animals[0].act, Act::Tucked);
}

#[test]
fn eels_circle_then_strike_but_never_leave_the_water() {
    let home = at(0.0, 0.0) - DVec3::Y * 45.0;
    let (c, mut w) = world(Kind::IceEel, home, 1);
    let mut struck_at = None;
    let mut min_len = f64::INFINITY;
    for i in 0..(90.0 / DT) as usize {
        let mut ev = Vec::new();
        w.step(&c, &CALM, &[Presence { vel: DVec3::X, ..person(home + DVec3::X * 12.0) }], DT, &mut ev);
        let a = &w.animals[0];
        min_len = min_len.min(R - a.pos.length());
        if ev.iter().any(|e| matches!(e, Event::Struck { .. })) && struck_at.is_none() {
            struck_at = Some(i as f64 * DT);
        }
    }
    let t = struck_at.expect("never struck");
    assert!(t > 8.0, "no warning: struck after {t} s");
    assert!(min_len >= 5.0);
    // someone on the ice above is safe
    let (c, mut w) = world(Kind::IceEel, home, 1);
    let ev = run(&mut w, &c, &CALM, 60.0, |_, _| vec![person(at(0.0, 0.0))]);
    assert!(ev.is_empty());
}

#[test]
fn drifters_ride_the_wind_and_drop_from_ships() {
    let hab = Moon { wall: None, wind: DVec3::X * 8.0 };
    let home = at(0.0, 0.0) + DVec3::Y * 2000.0;
    let (c, mut w) = world(Kind::GasDrifter, home, 6);
    run(&mut w, &c, &hab, 60.0, |_, _| vec![person(home + DVec3::Y * 1200.0)]);
    let mid = w.animals.iter().map(|a| a.pos).sum::<DVec3>() / 6.0;
    assert!((mid - home).x > 350.0, "{}", (mid - home).x);
    let low = w.animals.iter().map(|a| a.pos.length()).fold(f64::INFINITY, f64::min);
    let ship = Presence { kind: PresenceKind::Ship, noise: 20.0, ..person(w.animals[0].pos + DVec3::Y * 30.0) };
    let ev = run(&mut w, &c, &hab, 12.0, |_, _| vec![ship]);
    assert!(ev.iter().any(|e| matches!(e, Event::Gas { .. })));
    let now = w.animals.iter().map(|a| a.pos.length()).fold(f64::INFINITY, f64::min);
    assert!(low - now > 40.0, "dropped {}", low - now);
}

#[test]
fn the_giant_walks_its_round_and_cannot_be_killed() {
    let c = cat();
    let mut w = Wildlife::default();
    let stops = vec![at(0.0, -90.0), at(120.0, 0.0)];
    w.add_group(&c, &CALM, Kind::SillGiant, at(0.0, 0.0), 4000.0, 1, 1, stops);
    let (mut drank, mut left) = (false, false);
    let ev = run(&mut w, &c, &CALM, 900.0, |_, w| {
        drank |= w.animals[0].act == Act::Drink;
        left |= drank && w.groups[0].stop == 1;
        vec![person(at(200.0, 200.0))]
    });
    assert!(drank && left);
    let steps: Vec<DVec3> = ev.iter().filter_map(|e| if let Event::Footfall { at, .. } = e { Some(*at) } else { None }).collect();
    assert!(steps.len() > 20 && steps.iter().all(|p| (p.length() - R).abs() < 0.01));
    let mut ev = Vec::new();
    let id = w.animals[0].id;
    for _ in 0..1000 {
        w.hurt(&c, id, 1e6, at(0.0, 0.0), Some(EntityId(9)), &mut ev);
    }
    assert!(w.animals[0].alive() && !ev.iter().any(|e| matches!(e, Event::Died { .. })));
}

#[test]
fn herds_go_round_walls() {
    let hab = Moon { wall: Some((at(-60.0, 0.0), 25.0)), wind: DVec3::ZERO };
    let (c, mut w) = world(Kind::DuneGrazer, at(0.0, 0.0), 8);
    run(&mut w, &c, &hab, 40.0, |t, _| vec![Presence { vel: DVec3::NEG_X * 5.0, noise: 1.0, ..person(at((30.0 - 4.0 * t).max(0.0), 0.0)) }]);
    assert!(w.animals.iter().all(|a| hab.allowed(a.kind, a.pos)));
    assert!(w.animals.iter().all(|a| a.pos.distance(at(0.0, 0.0)) > 70.0), "{:?}", w.animals.iter().map(|a| a.pos.distance(at(0.0, 0.0)) as i32).collect::<Vec<_>>());
}

#[test]
fn losses_grow_back_out_of_sight() {
    let (c, mut w) = world(Kind::DuneGrazer, at(0.0, 0.0), 5);
    let mut ev = Vec::new();
    let id = w.animals[0].id;
    w.hurt(&c, id, 1e4, at(5.0, 0.0), None, &mut ev);
    w.groups[0].regrow = 2.0;
    // watched: the body stays and nothing appears
    w.step(&c, &CALM, &[person(at(50.0, 0.0))], DT, &mut ev);
    assert_eq!(w.animals.iter().filter(|a| a.alive()).count(), 4);
    w.step(&c, &CALM, &[], DT, &mut ev);
    assert_eq!(w.animals.iter().filter(|a| a.alive()).count(), 5);
    for _ in 0..100 {
        w.step(&c, &CALM, &[], 10.0, &mut ev);
    }
    assert_eq!(w.animals.len(), 5, "body cleared, herd no bigger than before");
}

#[test]
fn every_animal_can_be_scanned_and_filmed() {
    let c = cat();
    for kind in Kind::ALL {
        let spec = c.get(kind);
        let seen = |act| Visible { kind, act, act_for: 0.0, speed: 0.0, slip: 0.0, climb: 0.0, turn: 0.0 };
        let mut n = FieldNotes::default();
        assert_eq!(n.scan(&c, &seen(Act::Stand), spec.scan_range * 1.01, true, 1.0), Err(ScanError::TooFar));
        assert_eq!(n.scan(&c, &seen(Act::Stand), 1.0, false, 1.0), Err(ScanError::Blocked));
        assert_eq!(n.scan(&c, &seen(Act::Stand), f64::NAN, true, 1.0), Err(ScanError::TooFar));
        let mut lines = Vec::new();
        for _ in 0..(spec.scan_seconds / DT).ceil() as usize + 1 {
            lines.extend(n.scan(&c, &seen(Act::Stand), spec.scan_range * 0.4, true, DT).unwrap());
        }
        assert_eq!(lines, spec.notes.iter().map(|l| l.text.as_str()).collect::<Vec<_>>(), "each line once, in order");
        assert!(!n.complete(&c, kind));
        for &act in &spec.film {
            assert!(n.film(&c, &seen(act)) && !n.film(&c, &seen(act)));
        }
        assert!(!n.film(&c, &seen(Act::Stand)));
        assert!(n.complete(&c, kind));
    }
}

#[test]
fn bad_damage_is_ignored() {
    let (c, mut w) = world(Kind::DuneGrazer, at(0.0, 0.0), 1);
    let before = w.clone();
    let id = w.animals[0].id;
    for d in [f64::NAN, -5.0, 0.0] {
        w.hurt(&c, id, d, at(1.0, 0.0), None, &mut Vec::new());
    }
    assert_eq!(w, before);
}

/// A body that falls on the run skids on and slows all the way, without going where the living may not.
#[test]
fn whoever_is_killed_on_the_run_skids_to_a_stop() {
    let wall = Moon { wall: Some((at(-60.0, 0.0), 25.0)), wind: DVec3::ZERO };
    for (kind, hab) in [(Kind::DuneGrazer, &CALM), (Kind::PackHunter, &CALM), (Kind::CaveCrab, &CALM), (Kind::DuneGrazer, &wall)] {
        let (c, mut w) = world(kind, if std::ptr::eq(hab, &wall) { at(-30.0, 0.0) } else { at(0.0, 0.0) }, 1);
        let up = hab.up(w.animals[0].pos);
        w.animals[0].heading = DVec3::NEG_X;
        let fast = if kind == Kind::CaveCrab { 1.5 } else { 8.0 };
        if kind == Kind::CaveCrab { w.animals[0].slip = fast } else { w.animals[0].speed = fast }
        let (id, way) = (w.animals[0].id, w.animals[0].velocity(up).normalize());
        w.hurt(&c, id, 1e4, at(5.0, 0.0), None, &mut Vec::new());
        let (from, mut was, mut pace) = (w.animals[0].pos, w.animals[0].pos, fast);
        for _ in 0..90 {
            w.step(&c, hab, &[], DT, &mut Vec::new());
            let a = &w.animals[0];
            let now = a.pos.distance(was) / DT;
            assert!(now < pace + 0.01 && hab.allowed(kind, a.pos), "{kind:?}: {pace} then {now}");
            (was, pace) = (a.pos, now);
        }
        let gone = (was - from).dot(way);
        assert!(pace == 0.0 && gone > fast * fast / 40.0 && gone < 5.0, "{kind:?} went {gone} m and ends at {pace} m/s");
    }
}

/// Two hundred animals awake at once should cost a small part of a 33 ms server tick.
#[test]
fn a_crowd_is_cheap() {
    let c = cat();
    let mut w = Wildlife::default();
    for i in 0..10 {
        w.add_group(&c, &CALM, Kind::DuneGrazer, at(i as f64 * 120.0, 0.0), 100.0, 20, i, vec![]);
    }
    let around: Vec<Presence> = (0..50).map(|i| person(at(i as f64 * 25.0, 60.0))).collect();
    let t = std::time::Instant::now();
    for _ in 0..90 {
        w.step(&c, &CALM, &around, DT, &mut Vec::new());
    }
    let ms = t.elapsed().as_secs_f64() * 1000.0 / 90.0;
    println!("{ms:.2} ms a tick for {} animals", w.animals.len());
    assert!(ms < 60.0, "{ms} ms (unoptimised build)");
}

/// A crab that has finished feeding stands a moment. Standing for one step only, it showed as a hitch.
#[test]
fn a_crab_does_not_stop_and_start_feeding_in_one_breath() {
    let (c, mut w) = world(Kind::CaveCrab, at(0.0, 0.0), 6);
    let mut stood: std::collections::BTreeMap<AnimalId, (bool, f64)> = Default::default();
    let mut again = 0;
    for _ in 0..(600.0 / DT) as usize {
        w.step(&c, &CALM, &[person(at(60.0, 0.0))], DT, &mut Vec::new());
        for a in &w.animals {
            let s = stood.entry(a.id).or_insert((false, 0.0));
            match a.act {
                Act::Stand => s.1 += DT,
                Act::Feed => {
                    if s.0 && s.1 > 0.0 {
                        assert!(s.1 > 0.5, "fed again after {:.2} s", s.1);
                        again += 1;
                    }
                    *s = (true, 0.0);
                }
                _ => *s = (false, 0.0),
            }
        }
    }
    assert!(again > 10, "only {again}");
}
