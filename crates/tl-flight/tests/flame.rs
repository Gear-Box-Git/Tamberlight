//! Tending a Wick's flame, and dampers that fight the pilot for it. FLT-020.
use glam::{DQuat, DVec2, DVec3};
use tl_core::{ship::*, FrameId, Pose, TICK_DT};
use tl_flight::{
    damper::{self, together, CONE},
    flame::{Flame, Pull, Temper},
    wick::{self, *},
    Env, ShipSpec, ShipState,
};

const TO: DVec3 = DVec3::new(0.0, 0.0, -2.0e7);

fn pull(force: f64) -> Option<Pull> {
    Some(Pull { way: DVec2::new(0.6, -0.8), force })
}

/// Tends a flame for `seconds`. Gives how much of it was in the ring, and the grip left.
fn tend(temper: Temper, seed: u32, skill: Option<f64>, damp: Option<Pull>, seconds: f64) -> (f64, f64) {
    let mut f = Flame::new(seed);
    for _ in 0..(seconds / TICK_DT) as u32 {
        let stick = skill.map_or(DVec2::ZERO, |s| f.tend(temper, damp, s));
        assert!(f.at.length() <= 1.0 + 1e-9 && f.at.is_finite());
        if !f.step(temper, stick, damp, TICK_DT) {
            break;
        }
    }
    (f.held / f.tended.max(1e-9), f.grip)
}

/// Somebody at a keyboard: sees things a third of a second late, guesses where the flame is heading,
/// holds keys all the way down or not at all, and looks away at something else now and then.
fn person(temper: Temper, seed: u32, damp: Option<Pull>, seconds: f64) -> (f64, f64) {
    let (mut f, mut seen) = (Flame::new(seed), vec![DVec2::ZERO; 16]);
    for _ in 0..(seconds / TICK_DT) as u32 {
        let (then, before) = (seen[seen.len() - 10], seen[seen.len() - 14]);
        let guess = then + (then - before) / (4.0 * TICK_DT) * 0.3;
        let away = (f.age + f64::from(seed % 7)) % 9.0 < 0.9;
        let key = |x: f64| if away { 0.0 } else if x.abs() > 0.12 { -x.signum() } else { 0.0 };
        let out = !f.step(temper, DVec2::new(key(guess.x), key(guess.y)), damp, TICK_DT);
        seen.push(f.at);
        if out {
            break;
        }
    }
    (f.held / f.tended.max(1e-9), f.grip)
}

#[test]
fn a_person_at_a_keyboard_finds_it_neither_easy_nor_hopeless() {
    for t in Temper::ALL {
        let try_at = |force: f64| {
            let all: Vec<_> = (0..80).map(|s| person(t, s * 104_729, (force > 0.0).then(|| pull(force).unwrap()), 45.0)).collect();
            (all.iter().map(|a| a.0).sum::<f64>() / 80.0, all.iter().filter(|a| a.1 > 0.0).count() as f64 / 80.0, all.iter().filter(|a| a.1 >= 0.5).count() as f64 / 80.0)
        };
        let row = [0.0, 0.55, 0.75, 1.0, 1.3].map(try_at);
        assert!(row[1].1 > 0.95 && row[1].2 > 0.9, "{t:?}: one raider is beaten by paying attention: {row:?}");
        assert!(row[2].2 > 0.4 && row[3].2 < 0.9, "{t:?}: a warship is not: {row:?}");
        assert!(row[4].1 < 0.5, "{t:?}: and a pack less so: {row:?}");
        println!("{t:?}: {}", row.map(|r| format!("{:.2}/{:.2}/{:.2}", r.0, r.1, r.2)).join("  "));
    }
}

fn mean(temper: Temper, skill: Option<f64>, force: f64) -> (f64, f64, f64) {
    const N: u32 = 60;
    let damp = (force > 0.0).then(|| pull(force).unwrap());
    let all: Vec<_> = (0..N).map(|s| tend(temper, s * 7919, skill, damp, 45.0)).collect();
    let n = f64::from(N);
    (all.iter().map(|a| a.0).sum::<f64>() / n, all.iter().map(|a| a.1).sum::<f64>() / n, all.iter().filter(|a| a.1 > 0.0).count() as f64 / n)
}

#[test]
fn a_good_hand_holds_every_drive_and_no_hand_holds_none() {
    for t in Temper::ALL {
        // Without a damper anybody who tries does well, and a good hand does very well.
        assert!(mean(t, Some(0.4), 0.0).0 > 0.6, "{t:?}");
        assert!(mean(t, Some(1.0), 0.0).0 > 0.95, "{t:?}");
        // Against one raider a fair hand gets away, mostly whole. Leaving it alone never does.
        let fair = mean(t, Some(0.7), 0.55);
        assert!(fair.2 > 0.9 && fair.1 > 0.5, "{t:?}: {fair:?}");
        assert_eq!(mean(t, None, 0.5).2, 0.0, "{t:?}");
        // A careless one loses it to a warship.
        assert!(mean(t, Some(0.0), 1.0).2 < 0.5, "{t:?}");
        // A perfect one can hold against several, so nobody is ever beaten before it starts.
        assert!(mean(t, Some(1.0), 1.3).2 > 0.9, "{t:?}");
    }
}

#[test]
#[ignore = "prints how hands of each skill do against a damper, for balance"]
fn table() {
    for t in Temper::ALL {
        let row = [0.0, 0.15, 0.3, 0.45, 0.6].map(|k| [0.4, 0.55, 0.75].map(|f| mean(t, Some(k), f).2));
        println!("{t:?}: {row:.2?}");
    }
}

#[test]
fn there_is_time_to_notice_a_damper() {
    for t in Temper::ALL {
        for seed in 0..40 {
            assert!(tend(t, seed, None, pull(1.0), 5.0).1 > 0.0, "{t:?} {seed}: gone within five seconds");
        }
    }
}

#[test]
fn drives_of_different_makers_ask_for_different_hands() {
    // What holds one steady does not hold another: the same stick, drawn from one drive, on the rest.
    for a in Temper::ALL {
        for b in Temper::ALL.into_iter().filter(|b| *b != a) {
            let (mut own, mut other) = (Flame::new(5), Flame::new(5));
            for _ in 0..40 * 30 {
                let stick = own.tend(a, None, 1.0);
                own.step(a, stick, None, TICK_DT);
                other.step(b, stick, None, TICK_DT);
            }
            assert!(own.held / own.tended > other.held / other.tended + 0.1, "{a:?} flown like {b:?}");
        }
    }
    let fits = fits();
    assert!(Temper::ALL.iter().all(|t| fits.values().any(|f| f.temper == *t)), "every temper is in some ship");
}

fn ready(model: &str) -> (ShipSpec, WickSpec, Wick, ShipState) {
    let path = format!("{}/../../data/ships/{model}.ron", env!("CARGO_MANIFEST_DIR"));
    let (spec, drive) = (ShipSpec::from_ron(&std::fs::read_to_string(path).unwrap()).unwrap(), fits()[model]);
    let mut s = ShipState::new(Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::from_rotation_y(0.5) }, &spec);
    s.visible.gear = 0.0;
    let mut w = Wick::full(&drive);
    w.crossing = Some(Crossing::plot(DVec3::ZERO, TO, s.mass(&spec), &drive, w.glass, &[]).unwrap());
    (spec, drive, w, s)
}

/// Warms to the end with a hand of this skill, damped from `from` seconds on. Gives the time as well.
fn cross(model: &str, skill: Option<f64>, damp: impl Fn(f64) -> Option<Pull>) -> (Event, Wick, ShipState, f64) {
    let (spec, drive, mut w, mut s) = ready(model);
    for n in 0..30 * 100 {
        let t = f64::from(n) * TICK_DT;
        let damp = damp(t);
        let stick = w.crossing.and_then(|c| c.flame).zip(skill).map_or(DVec2::ZERO, |(f, k)| f.tend(drive.temper, damp, k));
        let input = PilotInput { mode: FlightMode::Travel, throttle: 1.0, rotate: DVec3::new(stick.y, -stick.x, 0.0), ..Default::default() };
        if let Some(e) = wick::step(&mut w, &mut s, &input, None, damp, &Env::default(), &spec, &drive, TICK_DT) {
            return (e, w, s, t);
        }
    }
    panic!("{model} never came to an end");
}

#[test]
fn tending_it_well_pays_and_never_changes_the_minute() {
    for model in fits().keys() {
        let (e, idle, s, took) = cross(model, None, |_| None);
        assert!(matches!(e, Event::Crossed(_)) && s.pose.pos == TO && (took - 60.0).abs() < 0.5, "{model}: {e:?} {took}");
        assert_eq!(idle.dark, DARK_SECONDS, "{model}: the computer earns nothing");
        let (e, well, s, took) = cross(model, Some(1.0), |_| None);
        assert!(matches!(e, Event::Crossed(_)) && s.pose.pos == TO && (took - 60.0).abs() < 0.5, "{model}: {e:?} {took}");
        assert!(well.glass > idle.glass && well.dark < DARK_SECONDS * 0.6 && well.rest < idle.rest * 0.7, "{model}: {well:?}");
        assert!(well.glass <= fits()[model].glass);
        // Trying and doing badly costs nothing.
        let (e, badly, ..) = cross(model, Some(0.0), |_| None);
        assert!(matches!(e, Event::Crossed(_)) && badly.glass >= idle.glass - 1e-9, "{model}");
    }
}

#[test]
fn a_damper_puts_it_out_pulls_it_short_or_loses() {
    // Nobody tending: out, and the glass is gone.
    let (e, w, s, t) = cross("tern", None, |t| (t > 20.0).then(|| pull(0.6).unwrap()));
    assert_eq!(e, Event::Snuffed(Some(Trouble::Damped)));
    assert!(w.crossing.is_none() && w.glass < fits()["tern"].glass && s.pose.pos.length() < 5_000.0 && (25.0..40.0).contains(&t), "{t}");
    // The same a few seconds before the end: short of where it was going, and dark for longer.
    let (e, w, s, _) = cross("tern", None, |t| (t > 54.0).then(|| pull(0.6).unwrap()));
    let Event::Short(ember) = e else { panic!("{e:?}") };
    let part = s.pose.pos.length() / TO.length();
    assert!(ember.to == s.pose.pos && (0.3..0.8).contains(&part) && w.dark == SHORT_DARK_SECONDS, "{part}");
    assert!(s.pose.pos.normalize().dot(TO.normalize()) > 0.999_99, "on the line");
    // A good hand crosses all the same, in the same minute.
    let (e, _, s, t) = cross("tern", Some(0.9), |t| (t > 20.0).then(|| pull(0.6).unwrap()));
    assert!(matches!(e, Event::Crossed(_)) && s.pose.pos == TO && (t - 60.0).abs() < 0.5, "{e:?}");
    // One that lets go in time has done nothing.
    let (e, ..) = cross("tern", None, |t| (20.0..23.0).contains(&t).then(|| pull(0.9).unwrap()));
    assert!(matches!(e, Event::Crossed(_)), "{e:?}");
}

#[test]
fn the_stick_moves_the_flame_and_not_the_ship() {
    let (spec, drive, mut w, mut s) = ready("tern");
    for _ in 0..30 * 50 {
        let lit = w.crossing.unwrap().flame.is_some();
        let input = PilotInput { mode: FlightMode::Travel, throttle: 1.0, rotate: if lit { DVec3::new(1.0, 1.0, 1.0) } else { DVec3::ZERO }, ..Default::default() };
        assert_eq!(wick::step(&mut w, &mut s, &input, None, None, &Env::default(), &spec, &drive, TICK_DT), None);
    }
    let f = w.crossing.unwrap().flame.unwrap();
    // Nose up moves it up, and nose left moves it left.
    assert!(f.at.x < -0.5 && f.at.y > 0.5, "{f:?}");
    assert!(s.pose.forward().angle_between(TO) < 0.02);
}

#[test]
fn a_damper_reaches_what_it_is_pointed_at() {
    let fits = damper::fits();
    let d = fits["tern"];
    let me = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
    let near = d.force_on(&me, DVec3::NEG_Z * 1_000.0).unwrap();
    let far = d.force_on(&me, DVec3::NEG_Z * (d.range - 1.0)).unwrap();
    assert!(near > far && far > near * 0.5);
    assert_eq!(d.force_on(&me, DVec3::NEG_Z * (d.range + 1.0)), None);
    assert!(d.force_on(&me, DQuat::from_rotation_y(CONE - 0.01) * DVec3::NEG_Z * 900.0).is_some());
    assert_eq!(d.force_on(&me, DQuat::from_rotation_y(CONE + 0.01) * DVec3::NEG_Z * 900.0), None);
    // The flame leans to the side the other ship is on, wherever she herself points.
    let turned = Pose { rot: DQuat::from_rotation_z(std::f64::consts::FRAC_PI_2), ..me };
    assert!(together(&me, &[(0.5, DVec3::X * 100.0)]).unwrap().way.x > 0.99);
    assert!(together(&turned, &[(0.5, DVec3::X * 100.0)]).unwrap().way.y < -0.99);
    // A crowd pulls harder than one, but never without limit.
    let crowd = together(&me, &[(1.0, DVec3::X); 30]).unwrap().force;
    assert!(crowd > 1.0 && crowd <= 1.3 && together(&me, &[]).is_none());
    for (model, d) in &fits {
        let path = format!("{}/../../data/ships/{model}.ron", env!("CARGO_MANIFEST_DIR"));
        assert!(std::path::Path::new(&path).exists(), "{model}");
        assert!((10_000.0..=30_000.0).contains(&d.range) && (0.4..=1.0).contains(&d.force), "{model}");
    }
}
