//! Every ship in `data/ships`, flown the way its design calls for.

mod common;
use common::*;
use glam::{DQuat, DVec3};
use tl_core::{ship::*, FrameId, Pose};
use tl_flight::*;

/// (file, length in metres from the roster, has wings)
const FLEET: [(&str, f64, bool); 25] = [
    ("pick", 12.0, false),
    ("drudge", 37.0, false),
    ("slow_lorry", 205.0, false),
    ("stoat", 17.0, true),
    ("stoat_crew", 24.0, true),
    ("mastiff", 34.0, false),
    ("patience", 300.0, false),
    ("fry", 17.0, true),
    ("conger", 30.0, true),
    ("shoal", 140.0, true),
    ("wren", 14.0, true),
    ("tern", 40.0, true),
    ("tern_cargo", 40.0, true),
    ("tern_medical", 40.0, true),
    ("tern_escort", 40.0, true),
    ("gannet", 120.0, false),
    ("linnet", 15.0, true),
    ("evensong", 43.0, true),
    ("nocturne", 180.0, false),
    ("arc_44", 19.0, true),
    ("relay", 30.0, true),
    ("meridian", 90.0, true),
    ("stray", 10.0, false),
    ("magpie", 35.0, true),
    ("commons", 160.0, false),
];

fn load(file: &str) -> ShipSpec {
    let path = format!("{}/../../data/ships/{file}.ron", env!("CARGO_MANIFEST_DIR"));
    ShipSpec::from_ron(&std::fs::read_to_string(&path).unwrap_or_else(|e| panic!("{path}: {e}"))).unwrap()
}

/// Flies every ship at once and reports every failure, not only the first.
fn each(test: impl Fn(&str, &ShipSpec) + Sync) {
    let only = std::env::var("SHIP").ok();
    let test = &test;
    let bad: Vec<&str> = std::thread::scope(|s| {
        let runs: Vec<_> = FLEET
            .iter()
            .filter(|(f, ..)| only.as_deref().is_none_or(|o| o == *f))
            .map(|&(f, ..)| (f, s.spawn(move || test(f, &load(f)))))
            .collect();
        runs.into_iter().filter_map(|(f, r)| r.join().is_err().then_some(f)).collect()
    });
    assert!(bad.is_empty(), "failed: {bad:?}");
}

fn auto() -> PilotInput {
    PilotInput { assists: Assists { autoland: true, ..Assists::default() }, ..air() }
}

fn miss(s: &ShipState, spec: &ShipSpec) -> f64 {
    s.pose.pos.distance(auto::parked(&s.landing.unwrap(), spec).pos)
}

// SHP-005, FLT-003
#[test]
fn the_fleet_matches_the_roster() {
    let mut files: Vec<_> = std::fs::read_dir(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships"))
        .unwrap()
        .filter_map(|f| f.unwrap().file_name().to_str()?.strip_suffix(".ron").map(String::from))
        .collect();
    files.sort();
    let mut named: Vec<_> = FLEET.iter().map(|f| f.0).collect();
    named.sort();
    assert_eq!(files, named);
    for (file, length, winged) in FLEET {
        let s = load(file);
        assert!((s.size.x - length).abs() < length * 0.02, "{file} is {} m", s.size.x);
        assert_eq!(s.wing.is_some(), winged, "{file}");
        let l = s.lift.as_ref().unwrap();
        // Lifts itself full, on the heaviest moon, and has a landing reserve if it cannot glide.
        let full = s.dry_mass + s.fuel_capacity + s.cargo_capacity;
        assert!(l.engine.thrust > full * 6.0 * 1.4, "{file}");
        assert!(winged || l.reserve >= 8.0, "{file}");
        let middle = l.nozzles.iter().sum::<DVec3>() / l.nozzles.len() as f64;
        assert!(middle.x.abs() < 0.01 && middle.z.abs() < 0.01, "{file} lift is off balance");
        assert!(s.gear.feet.iter().any(|f| f.z < 0.0) && s.gear.feet.iter().any(|f| f.z > 0.0), "{file}");
    }
}

// FLT-006
#[test]
fn all_drift_turn_and_stop_in_space() {
    each(|file, spec| {
        let pose = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
        let mut s = ShipState::new(pose, spec);
        s.visible.gear = 0.0;
        s.cargo.mass = spec.cargo_capacity;
        let coast = PilotInput { assists: no_help(), ..Default::default() };
        run(&mut s, spec, space, 10.0, |_, _| PilotInput { throttle: 1.0, ..coast });
        let v = s.vel.linear;
        assert!(v.length() > 20.0, "{file} {v}");
        run(&mut s, spec, space, 5.0, |_, _| coast);
        let v = s.vel.linear;
        run(&mut s, spec, space, 20.0, |_, _| coast);
        assert!(s.vel.linear.distance(v) < 1e-9, "{file} does not coast");
        // About a radian in the time the turn rate promises, with a third of a second to get going, then steady.
        for axis in [DVec3::X, DVec3::Y, DVec3::Z] {
            let rate = spec.limits.turn_rate.dot(axis);
            let from = s.pose.rot;
            run(&mut s, spec, space, 1.0 / rate + 0.33, |_, _| PilotInput { rotate: axis, ..Default::default() });
            let turned = from.angle_between(s.pose.rot);
            assert!((0.4..2.2).contains(&turned), "{file} turned {turned} about {axis}");
            run(&mut s, spec, space, 8.0, |_, _| PilotInput::default());
            assert!(s.vel.angular.length() < 0.02 * rate, "{file} still turning {}", s.vel.angular);
        }
        assert_eq!(s.hull, 1.0);
    });
}

// FLT-003, FLT-015
#[test]
fn all_hover_full_and_take_off() {
    each(|file, spec| {
        let mut s = above(spec, spec.standing_height(), 0.0, 0.0);
        s.visible.gear = 1.0;
        s.cargo.mass = spec.cargo_capacity;
        run(&mut s, spec, oru, 5.0, |_, _| PilotInput { gear_down: true, ..air() });
        assert!(s.on_ground() && s.hull == 1.0, "{file} does not stand: hull {}", s.hull);
        run(&mut s, spec, oru, 40.0, |_, _| PilotInput { translate: DVec3::Y, lift_engines: true, gear_down: true, ..air() });
        assert!(height(&s) > 150.0 && s.pose.up().y > 0.99, "{file} at {}", height(&s));
        run(&mut s, spec, oru, 15.0, |_, _| PilotInput { lift_engines: true, ..air() });
        let (h, fuel) = (height(&s), s.fuel);
        run(&mut s, spec, oru, 30.0, |_, _| PilotInput { lift_engines: true, ..air() });
        assert!((height(&s) - h).abs() < 1.0 && s.vel.linear.length() < 0.5, "{file} wanders");
        let minutes = fuel / (fuel - s.fuel) / 2.0;
        println!("{file}: hovers full for {minutes:.1} min");
        assert!(minutes > 6.0, "{file} hovers {minutes} min");
    });
}

// FLT-004, SHP-001
#[test]
fn all_land_from_space_on_autopilot() {
    each(|file, spec| {
        let mut s = above(spec, 100_000.0, 0.0, 0.0);
        s.landing = Some(pad_ahead(150_000.0));
        s.cargo.mass = spec.cargo_capacity * 0.5;
        let mut hottest: f64 = 0.0;
        let mut t = 0.0;
        while t < 1800.0 && !(height(&s) < spec.standing_height() + 1.0 && s.vel.linear.length() < 0.1) {
            run(&mut s, spec, oru, 5.0, |s, _| {
                hottest = hottest.max(s.visible.skin_temp as f64);
                auto()
            });
            t += 5.0;
        }
        let left = s.fuel / spec.fuel_capacity;
        println!("{file}: {t:.0} s, missed {:.2} m, touch {:.2}, hull {:.2}, {hottest:.0} K, fuel {:.0}%", miss(&s, spec), s.telemetry.touchdown, s.hull, left * 100.0);
        assert!(s.on_ground() && s.hull > 0.999 && miss(&s, spec) < 4.0 && left > 0.2, "{file}: hull {} at {t}", s.hull);
    });
}

// Where a long burn or a crossing ends, right above the town.
#[test]
fn coming_straight_down_leaves_fuel_to_go_home() {
    each(|file, spec| {
        let mut s = above(spec, 94_000.0, 0.0, 0.0);
        s.landing = Some(pad_ahead(0.0));
        s.cargo.mass = spec.cargo_capacity * 0.5;
        let took = until_down(&mut s, spec, oru, 1_500.0, auto());
        let used = 1.0 - s.fuel / spec.fuel_capacity;
        println!("{file}: {took:.0} s, missed {:.2} m, hull {:.2}, used {:.0}%", miss(&s, spec), s.hull, used * 100.0);
        assert!(s.on_ground() && s.hull > 0.999 && miss(&s, spec) < 4.0, "{file}: hull {}", s.hull);
        assert!(used < auto::LANDING_FUEL, "{file} used {used}");
    });
}

// FLT-004: in from orbit at speed, through gusts, on the guide line.
#[test]
fn all_re_enter_fast_in_gusty_wind() {
    each(|file, spec| {
        let mut s = above(spec, 75_000.0, 1100.0, -130.0);
        s.landing = Some(pad_ahead(220_000.0));
        s.cargo.mass = spec.cargo_capacity;
        s.fuel *= 0.7;
        let (mut hottest, mut t): (f64, f64) = (0.0, 0.0);
        while t < 1800.0 && !(s.on_ground() && s.vel.linear.length() < 0.05 && s.visible.lift == 0.0) {
            let gust = (t * 0.7).sin() + (t * 1.9 + 1.0).sin() * 0.6;
            let mut env = oru(s.pose.pos);
            env.wind = DVec3::new(7.0 + 4.0 * gust, gust, 3.0 * (t * 0.43).cos()).reject_from_normalized(env.up());
            step(&mut s, &auto(), &env, spec, tl_core::TICK_DT);
            hottest = hottest.max(s.visible.skin_temp as f64);
            t += tl_core::TICK_DT;
        }
        let left = s.fuel / spec.fuel_capacity;
        println!("{file}: {t:.0} s, missed {:.2} m, hull {:.2}, {hottest:.0} K, fuel {:.0}%", miss(&s, spec), s.hull, left * 100.0);
        assert!(s.on_ground() && s.hull > 0.999 && miss(&s, spec) < 4.0 && left > 0.1, "{file}: hull {} at {t}", s.hull);
        assert!(hottest > 450.0 && hottest < spec.heat.limit * 0.9, "{file}: {hottest} K");
    });
}

// FLT-004
#[test]
fn all_burn_when_they_dive_in() {
    each(|file, spec| {
        let (speed, angle): (f64, f64) = (1900.0, 1.0);
        let mut s = above(spec, 75_000.0, speed * angle.cos(), -speed * angle.sin());
        s.pose.rot = DQuat::from_rotation_x(-angle);
        let mut hottest: f64 = 0.0;
        run(&mut s, spec, oru, 60.0, |s, _| {
            hottest = hottest.max(s.visible.skin_temp as f64);
            air()
        });
        println!("{file}: {hottest:.0} K, hull {:.2}", s.hull);
        assert!(hottest > spec.heat.limit && s.hull < 0.95, "{file}: {hottest} K, hull {}", s.hull);
    });
}

// FLT-003
#[test]
fn wings_carry_every_winged_ship_cheaply() {
    each(|file, spec| {
        if spec.wing.is_none() {
            return;
        }
        let used = |input: PilotInput, speed: f64| {
            let mut s = above(spec, 1500.0, speed, 0.0);
            s.cargo.mass = spec.cargo_capacity;
            run(&mut s, spec, oru, 15.0, |_, _| input);
            let (h, fuel) = (height(&s), s.fuel);
            run(&mut s, spec, oru, 60.0, |s, _| {
                assert!(!s.telemetry.warnings.stall, "{file} stalls");
                input
            });
            // Hands off holds the path, not the height: flatter than 1 in 50.
            assert!((height(&s) - h).abs() < (speed * 60.0 / 50.0).max(1.0), "{file} from {h} to {}", height(&s));
            fuel - s.fuel
        };
        let cruise = PilotInput { assists: Assists { cruise: true, ..Assists::default() }, ..air() };
        let (wings, hover) = (used(cruise, 130.0), used(PilotInput { lift_engines: true, ..air() }, 0.0));
        println!("{file}: hovering burns {:.0} times as much", hover / wings);
        assert!(hover > wings * 5.0, "{file}: {hover} and {wings}");
    });
}

/// Metres flown forwards for each metre lost, engines dead, at the best speed.
fn glide_ratio(spec: &ShipSpec) -> f64 {
    let mut best: f64 = 0.0;
    for speed in [70.0, 90.0, 110.0, 130.0, 160.0] {
        let mut s = above(spec, 6000.0, speed, 0.0);
        s.faults.engines_dead = true;
        // Hold the speed by easing the nose up or down.
        let mut mark = (0.0, 0.0);
        let mut run_level = 0.0;
        run(&mut s, spec, oru, 90.0, |s, t| {
            if t < 40.0 {
                mark = (height(s), 0.0);
            } else {
                run_level += s.vel.linear.length() * tl_core::TICK_DT;
            }
            let pull = (s.vel.linear.length() - speed) * 0.02;
            PilotInput { rotate: DVec3::X * pull.clamp(-0.2, 0.2), ..air() }
        });
        best = best.max(run_level / (mark.0 - height(&s)).max(1.0));
    }
    best
}

// FLT-016
#[test]
fn slim_ships_glide_farther() {
    let ratio = |f: &str| glide_ratio(&load(f));
    let all: Vec<_> = FLEET.iter().filter(|f| f.2).map(|f| (f.0, ratio(f.0))).collect();
    println!("{all:.1?}");
    let of = |f: &str| all.iter().find(|a| a.0 == f).unwrap().1;
    for slim in ["fry", "conger", "linnet", "evensong", "relay"] {
        assert!(of(slim) > of("tern") * 1.1 && of(slim) > of("magpie"), "{slim}");
    }
}

// FLT-005
#[test]
fn all_survive_dead_engines() {
    each(|file, spec| {
        let winged = spec.wing.is_some();
        let mut s = above(spec, if winged { 10_000.0 } else { 3000.0 }, if winged { 150.0 } else { 0.0 }, 0.0);
        s.faults.engines_dead = true;
        s.cargo.mass = spec.cargo_capacity;
        s.landing = Some(pad_ahead(if winged { 20_000.0 } else { 0.0 }));
        let mut t = 0.0;
        while t < 1500.0 && !(s.on_ground() && s.vel.linear.length() < 0.1) {
            run(&mut s, spec, oru, 5.0, |_, _| auto());
            t += 5.0;
        }
        println!("{file}: {t:.0} s, {:.0} m from the pad, touch {:.2}, hull {:.2}, reserve {:.1}", miss(&s, spec), s.telemetry.touchdown, s.hull, s.reserve);
        assert!(s.on_ground() && s.hull > if winged { 0.99 } else { 0.5 }, "{file}: hull {}", s.hull);
    });
}

// FLT-016
#[test]
fn big_ships_hardly_notice_a_gust() {
    let pushed = |f: &str| {
        let spec = load(f);
        let mut s = above(&spec, 500.0, 0.0, 0.0);
        let gusty = |p: DVec3| Env { wind: DVec3::X * 18.0, ..oru(p) };
        run(&mut s, &spec, gusty, 2.0, |_, _| PilotInput { lift_engines: true, assists: no_help(), ..air() });
        s.vel.linear.x
    };
    for sizes in [["pick", "drudge", "slow_lorry"], ["stoat", "mastiff", "patience"], ["fry", "conger", "shoal"], ["wren", "tern", "gannet"], ["linnet", "evensong", "nocturne"], ["arc_44", "relay", "meridian"], ["stray", "magpie", "commons"]] {
        let [small, medium, large] = sizes.map(pushed);
        println!("{sizes:?}: {small:.2} {medium:.2} {large:.2} m/s");
        assert!(small > medium && medium > large && large > 0.0, "{sizes:?}");
    }
}

/// What may be wrong with a ship when "Land for me" is pressed.
type Trouble = (&'static str, fn(&mut ShipState, &ShipSpec));
const TROUBLES: &[Trouble] = &[
    ("fine", |_, _| ()),
    ("lift 60%", |s, _| s.condition.lift = 0.6),
    ("main 30%", |s, _| s.condition.main = 0.3),
    ("main dead", |s, _| s.condition.main = 0.0),
    ("thrusters 40%", |s, _| s.condition.thrusters = 0.4),
    ("flap jam", |s, _| s.faults.flap_jam[0] = Some(0.3)),
    ("side drag", |s, sp| s.condition.side_drag[1] = sp.hull.drag_front),
    ("tiles 30%", |s, _| s.condition.tiles_lost = 0.3),
    ("leak", |s, sp| s.condition.fuel_leak = sp.fuel_capacity / 1200.0),
    ("fuel 20%", |s, sp| s.fuel = sp.fuel_capacity * 0.2),
    ("gear lost", |s, _| s.faults.gear_lost = true),
    ("full cargo aft", |s, sp| { s.cargo.mass = sp.cargo_capacity; s.cargo.at = DVec3::Z * sp.size.x * 0.05; }),
    ("upside down", |s, _| s.pose.rot *= DQuat::from_rotation_z(3.1)),
    ("spinning", |s, _| s.vel.angular = DVec3::new(0.8, 0.5, 1.0)),
    ("sideways 150", |s, _| s.vel.linear += s.pose.rot * DVec3::X * 150.0),
    ("backwards 150", |s, _| s.vel.linear += s.pose.rot * DVec3::Z * 150.0),
    ("falling 250", |s, _| s.vel.linear += -s.pose.pos.normalize() * 250.0),
];
/// Vantry in the dust season.
fn storm(p: DVec3) -> Env {
    let e = oru(p);
    Env { wind: p.normalize().any_orthonormal_vector() * 24.0 * e.air_density.min(1.0), ..e }
}
#[test]
fn all_land_with_something_wrong() {
    each(|file, spec| {
        for (name, harm) in TROUBLES {
            for (h, range, world) in [(94_000.0, 0.0, oru as fn(DVec3) -> Env), (6_000.0, 20_000.0, oru), (3_000.0, 1_000.0, storm)] {
                let mut s = above(spec, h, 0.0, 0.0);
                s.landing = Some(pad_ahead(range));
                harm(&mut s, spec);
                let mut t = 0.0;
                // Without legs it lies on its belly with everything off.
                let down = |s: &ShipState| s.telemetry.feet_down > 0 || s.faults.gear_lost && s.visible.lift < 0.01 && height(s) < 60.0;
                while t < 1500.0 && s.hull > 0.0 && !(down(&s) && s.vel.linear.length() < 0.3) {
                    run(&mut s, spec, world, 2.0, |_, _| auto());
                    t += 2.0;
                }
                // Short of fuel it may put down elsewhere, but never hard.
                let near = miss(&s, spec) < 6.0 || s.fuel < spec.fuel_capacity * 0.04;
                assert!(s.hull > 0.98 && near && t < 1500.0, "{file}, {name}, from {h}: hull {:.2}, missed {:.0} m, {t} s, fuel {:.0}", s.hull, miss(&s, spec), s.fuel);
            }
        }
    });
}

// Out of fuel and tumbling through thin air, its spin once grew until the numbers broke.
#[test]
fn all_tumble_without_spinning_up() {
    each(|file, spec| {
        let mut s = above(spec, 80_000.0, 0.0, 0.0);
        s.fuel = 0.0;
        s.reserve = 0.0;
        s.vel.linear = s.pose.rot * DVec3::new(300.0, 200.0, 400.0);
        s.vel.angular = DVec3::new(1.0, 2.0, 1.5);
        let mut most: f64 = 0.0;
        run(&mut s, spec, oru, 120.0, |s, _| {
            most = most.max(s.vel.angular.length());
            air()
        });
        println!("{file}: {most:.1} rad/s");
        assert!(most < 4.0, "{file} {most}");
    });
}

// SHP-006
#[test]
fn each_fit_of_the_tern_flies_as_the_yard_says() {
    let [tern, cargo, medical, escort] = ["tern", "tern_cargo", "tern_medical", "tern_escort"].map(load);
    // Metres along a level runway, full, with flaps down and no lift engines, until the wings could carry her.
    let run_up = |spec: &ShipSpec| {
        let w = spec.wing.as_ref().unwrap();
        let full = spec.dry_mass + spec.fuel_capacity + spec.cargo_capacity;
        let air = oru(DVec3::Y * (RADIUS + 4.0));
        let slope = 0.5 * air.air_density * w.area * (w.lift_zero + w.lift_slope * w.stall + w.flap_lift);
        let (mut v, mut x) = (0.0, 0.0);
        while slope * v * v < full * air.gravity.length() {
            v += spec.main.thrust / full * 0.05;
            x += v * 0.05;
        }
        x
    };
    for s in [&tern, &medical, &escort] {
        assert!(run_up(&cargo) > run_up(s) * 1.1 && cargo.cargo_capacity > s.cargo_capacity, "{}: {} against {}", s.name, run_up(s), run_up(&cargo));
    }
    assert!((escort.limits.turn_rate.x / tern.limits.turn_rate.x - 0.86).abs() < 0.001 && (escort.limits.turn_rate.y / tern.limits.turn_rate.y - 0.86).abs() < 0.001);
    // Nothing bolted on comes free.
    for s in [&cargo, &medical, &escort] {
        assert!(s.dry_mass > tern.dry_mass && s.hull.drag_front > tern.hull.drag_front && s.limits.turn_rate.x < tern.limits.turn_rate.x, "{}", s.name);
    }
    assert!(escort.hull.drag_front > medical.hull.drag_front, "turrets drag");
}
