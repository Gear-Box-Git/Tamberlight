//! The autopilot over uneven land outside the 3 km that a pad's clearance looks at.

mod common;
use common::*;
use glam::DVec3;
use tl_core::ship::*;
use tl_flight::*;

/// A ring of hills round a pad 6 km ahead: flat out to 3.2 km, 900 m high at 5.5 km, flat again at 7.8.
fn land(p: DVec3) -> f64 {
    let away = p.normalize().angle_between(pad_ahead(6_000.0).pos.normalize()) * RADIUS;
    let off = (away - 5_500.0) / 2_300.0;
    if off.abs() < 1.0 { 900.0 * (1.0 - off * off).powi(2) } else { 0.0 }
}

fn hilly(p: DVec3) -> Env {
    let up = p.normalize();
    let (a, b) = (up.any_orthonormal_vector(), up.cross(up.any_orthonormal_vector()));
    let slope = |d: DVec3| (land(p + d * 5.0) - land(p - d * 5.0)) / 10.0;
    let mut env = oru(p);
    let height = p.length() - RADIUS - land(p);
    env.ground = (height < 5000.0).then_some(Ground { height, normal: (up - a * slope(a) - b * slope(b)).normalize() });
    env
}

#[test]
fn autoland_that_overshoots_clears_the_hills_around() {
    let spec = ShipSpec::tern();
    let mut hit = vec![];
    for (height, speed) in [(1500.0, 200.0), (2000.0, 120.0), (3000.0, 120.0), (3000.0, 250.0), (4500.0, 200.0)] {
        let mut s = above(&spec, height, speed, 0.0);
        let mut pad = pad_ahead(6_000.0);
        pad.clearance = auto::clearance(&pad, land);
        s.landing = Some(pad);
        let (mut lowest, mut farthest): (f64, f64) = (f64::INFINITY, 0.0);
        let input = PilotInput { assists: Assists { autoland: true, ..Assists::default() }, ..air() };
        let mut t = 0.0;
        while t < 900.0 && !(s.on_ground() && s.vel.linear.length() < 0.05) {
            run(&mut s, &spec, hilly, 0.5, |s, _| {
                let off = s.pose.pos.distance(pad.pos);
                farthest = farthest.max(off);
                if off > 1_500.0 {
                    lowest = lowest.min(hilly(s.pose.pos).ground.map_or(f64::INFINITY, |g| g.height));
                }
                input
            });
            t += 0.5;
        }
        let miss = s.pose.pos.distance(auto::parked(&pad, &spec).pos);
        println!("{height} m at {speed}: {t:.0} s, clearance {:.0}, went out to {farthest:.0}, lowest {lowest:.0}, hull {:.2}, missed {miss:.1}", pad.clearance, s.hull);
        if s.hull < 1.0 || miss > 4.0 || lowest < 60.0 {
            hit.push((height, speed));
        }
    }
    assert!(hit.is_empty(), "{hit:?}");
}

/// Flat land with a slope of one in twelve, which is 4.8 degrees.
fn sloping(p: DVec3) -> Env {
    let mut env = oru(p);
    let (up, fall) = (DVec3::Y, DVec3::new(0.6, 0.0, 0.8));
    let normal = (up + fall / 12.0).normalize();
    let height = p.y - RADIUS + fall.dot(p) / 12.0;
    env.ground = (height < 5000.0).then_some(Ground { height, normal });
    env
}

#[test]
fn ships_set_down_on_a_slope_come_to_rest_on_it_unharmed() {
    for file in ["tern", "meridian", "gannet", "patience", "commons"] {
        let path = format!("{}/../../data/ships/{file}.ron", env!("CARGO_MANIFEST_DIR"));
        let spec = ShipSpec::from_ron(&std::fs::read_to_string(&path).unwrap()).unwrap();
        let mut s = above(&spec, spec.standing_height() + 12.0, 0.0, 0.0);
        s.visible.mode = FlightMode::Air;
        s.visible.gear = 1.0;
        run(&mut s, &spec, sloping, 60.0, |_, _| PilotInput { translate: DVec3::Y * -0.05, gear_down: true, lift_engines: true, ..air() });
        run(&mut s, &spec, sloping, 20.0, |_, _| PilotInput { gear_down: true, lift_engines: true, ..air() });
        assert!(s.telemetry.feet_down >= 3, "{file} stands on {} feet", s.telemetry.feet_down);
        assert!(s.vel.linear.length() < 0.05, "{file} still moves at {}", s.vel.linear);
        assert!(s.hull > 0.999, "{file} came down with hull {}", s.hull);
    }
}
