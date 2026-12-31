mod common;
use common::*;
use glam::DVec3;
use tl_flight::*;

fn autoland(mut s: ShipState, range: f64, seconds: f64) -> (ShipState, f64, f64) {
    let spec = ShipSpec::tern();
    s.landing = Some(pad_ahead(range));
    let mut input = air();
    input.assists.autoland = true;
    let t = until_down(&mut s, &spec, oru, seconds, input);
    let miss = s.pose.pos.distance(auto::parked(&s.landing.unwrap(), &spec).pos);
    (s, t, miss)
}

#[test]
fn autoland_from_space_lands_unharmed_on_the_pad() {
    let spec = ShipSpec::tern();
    for (h, v, climb, range) in [(100_000.0, 0.0, 0.0, 150_000.0), (80_000.0, 900.0, -100.0, 250_000.0), (60_000.0, 0.0, 0.0, 500.0)] {
        let mut s = above(&spec, h, v, climb);
        s.cargo = Load { mass: 2_000.0, at: DVec3::new(0.0, 0.0, 3.0) };
        let (s, t, miss) = autoland(s, range, 1800.0);
        println!("from {h} m: {t} s, missed by {miss:.2} m, touchdown {:.2} m/s, fuel left {:.0}", s.telemetry.touchdown, s.fuel);
        assert!(miss < 3.0, "missed by {miss} after {t} s");
        assert!(s.hull > 0.999, "hull {}", s.hull);
        assert!(s.telemetry.touchdown < 2.0);
        assert!(s.fuel > spec.fuel_capacity * 0.2, "fuel {}", s.fuel);
    }
}

#[test]
fn dead_engine_glides_reach_the_ground_intact() {
    let spec = ShipSpec::tern();
    for range in [8_000.0, 20_000.0, 35_000.0, 45_000.0] {
        for cargo in [0.0, 20_000.0] {
            let mut s = above(&spec, 10_000.0, 150.0, 0.0);
            s.cargo.mass = cargo;
            s.faults.engines_dead = true;
            let fuel = s.fuel;
            let (s, t, miss) = autoland(s, range, 1200.0);
            println!("range {range} cargo {cargo}: {t} s, stopped {miss:.0} m from the pad, touchdown {:.2} m/s, hull {:.2}", s.telemetry.touchdown, s.hull);
            assert!(s.on_ground() && s.hull > 0.99, "hull {} touchdown {}", s.hull, s.telemetry.touchdown);
            assert!(!s.faults.gear_lost);
            assert!(miss < 4_000.0, "stopped {miss} m away");
            assert_eq!(s.fuel, fuel);
        }
    }
}

/// Different starts in gusty wind. `RUNS=100` for the long version.
#[test]
fn autoland_copes_with_wind_and_odd_starts() {
    use glam::DQuat;
    use tl_core::{ship::PilotInput, TICK_DT};
    let spec = ShipSpec::tern();
    let runs: u32 = std::env::var("RUNS").ok().and_then(|r| r.parse().ok()).unwrap_or(6);
    let mut worst: (f64, f64, f64) = (0.0, 0.0, 0.0);
    for i in 0..runs {
        // Evenly spread but unrelated numbers in 0..1.
        let r = |k: f64| (i as f64 * (0.618 + 0.137 * k) + 0.31 * k).fract();
        let mut s = above(&spec, 1_000.0 + r(1.0) * 79_000.0, r(2.0) * 400.0, 0.0);
        s.pose.rot = DQuat::from_rotation_z(r(3.0) * 1.2 - 0.6);
        s.cargo.mass = r(4.0) * spec.cargo_capacity;
        s.fuel *= 0.6 + 0.4 * r(5.0);
        s.landing = Some(pad_ahead(5_000.0 + r(6.0) * 150_000.0));
        let mut input: PilotInput = air();
        input.assists.autoland = true;
        let mut t: f64 = 0.0;
        while t < 1800.0 && !(s.on_ground() && s.vel.linear.length() < 0.05 && s.visible.lift == 0.0) {
            let mut env = oru(s.pose.pos);
            let gust = (t * 0.7).sin() + (t * 1.9 + 1.0).sin() * 0.6;
            env.wind = DVec3::new(7.0 + 4.0 * gust, gust, 3.0 * (t * 0.43).cos()).reject_from_normalized(s.pose.pos.normalize());
            step(&mut s, &input, &env, &spec, TICK_DT);
            t += TICK_DT;
        }
        let miss = s.pose.pos.distance(auto::parked(&s.landing.unwrap(), &spec).pos);
        worst = (worst.0.max(t), worst.1.max(miss), worst.2.max(s.telemetry.touchdown));
        assert!(s.on_ground() && s.hull > 0.999 && miss < 4.0, "run {i}: {t:.0} s, hull {:.3}, missed by {miss:.1} m, fuel {:.0}", s.hull, s.fuel);
    }
    println!("{runs} landings: slowest {:.0} s, worst miss {:.2} m, hardest touch {:.2} m/s", worst.0, worst.1, worst.2);
}
