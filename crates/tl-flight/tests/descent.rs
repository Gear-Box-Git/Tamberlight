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
