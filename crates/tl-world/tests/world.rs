use glam::{DQuat, DVec3};
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_world::{body, ground, Environment, World};

fn at(frame: FrameId, pos: DVec3) -> Pose {
    Pose { frame, pos, rot: DQuat::IDENTITY }
}
const ORU: FrameId = FrameId::Body(body::ORU);
const VANTRY: FrameId = FrameId::Body(body::VANTRY);

#[test]
fn positions_and_speeds_survive_a_round_trip_through_every_frame() {
    let w = World::tamber();
    let tick = Tick(1_234_567);
    let start = at(VANTRY, DVec3::new(12.0, 3.0, -40.0));
    let vel = Velocity { linear: DVec3::new(5.0, -1.0, 80.0), angular: DVec3::new(0.0, 0.2, 0.0) };
    let (mut p, mut v) = (start, vel);
    for to in [FrameId::System, ORU, FrameId::Body(body::CORRIN_RIM), VANTRY] {
        (p, v) = w.change_frame(&p, &v, to, tick).unwrap();
    }
    assert!((p.pos - start.pos).length() < 1e-5, "{:?}", p.pos);
    assert!((v.linear - vel.linear).length() < 1e-6, "{:?}", v.linear);
}

#[test]
fn velocity_from_change_frame_matches_the_movement_it_describes() {
    let w = World::tamber();
    let still = Velocity::default();
    let p = at(VANTRY, DVec3::new(10.0, 900.0, 20.0));
    for frame in [FrameId::System, FrameId::Body(body::CORRIN_RIM)] {
        let (a, v) = w.change_frame(&p, &still, frame, Tick(5_000)).unwrap();
        let (b, _) = w.change_frame(&p, &still, frame, Tick(5_001)).unwrap();
        let (c, _) = w.change_frame(&p, &still, frame, Tick(4_999)).unwrap();
        let measured = (b.pos - c.pos) / (2.0 * TICK_DT);
        assert!((measured - v.linear).length() / v.linear.length() < 1e-3, "{frame:?} {measured} {} at {}", v.linear, a.pos);
    }
}

#[test]
fn both_frames_describe_the_same_air_and_pull() {
    let w = World::tamber();
    let tick = Tick(40_000);
    let ship = at(ORU, ground::direction(10.0, 33.0) * 206_000.0);
    let vel = Velocity { linear: DVec3::new(50.0, 20.0, -90.0), ..Default::default() };
    let local = w.sample(&ship, tick);
    let (sp, sv) = w.change_frame(&ship, &vel, FrameId::System, tick).unwrap();
    let outer = w.sample(&sp, tick);
    assert!((local.air_density - outer.air_density).abs() < 1e-9);
    assert!(((vel.linear - local.wind).length() - (sv.linear - outer.wind).length()).abs() < 1e-6);
    // The turning frame feels real gravity plus the outward push, which is small but not nothing.
    let gap = (local.gravity.length() - outer.gravity.length()).abs();
    assert!(gap > 0.01 && gap < 0.2, "{gap}");
    assert_eq!(local.rest, DVec3::ZERO);
    let (_, resting) = w.change_frame(&ship, &Velocity::default(), FrameId::System, tick).unwrap();
    assert!((outer.rest - resting.linear).length() < 1e-6);
}

#[test]
fn the_rim_feels_like_normal_weight_and_the_hub_like_none() {
    let w = World::tamber();
    let floor = at(FrameId::Body(body::CORRIN_RIM), DVec3::new(224.0, 0.0, 0.0));
    for t in [0, 77, 9_999_999] {
        let g = w.sample(&floor, Tick(t)).gravity;
        assert!((g.x - 9.82).abs() < 0.05 && g.y.abs() < 1e-6 && g.z.abs() < 1e-6, "{g}");
    }
    let hub = w.sample(&at(FrameId::Body(body::CORRIN), DVec3::new(0.0, 100.0, 30.0)), Tick(9));
    assert_eq!((hub.gravity, hub.air_density, hub.wind), (DVec3::ZERO, 0.0, DVec3::ZERO));
}

#[test]
fn open_space_has_no_pull_so_a_drifting_ship_keeps_its_speed() {
    let w = World::tamber();
    let near_corrin = w.body_pose(body::CORRIN, Tick(0)).pos + DVec3::new(3_000.0, 0.0, 0.0);
    assert_eq!(w.sample(&at(FrameId::System, near_corrin), Tick(0)).gravity, DVec3::ZERO);
}

#[test]
fn air_holds_itself_up_and_ends_exactly() {
    let w = World::tamber();
    let up = ground::direction(-5.0, 100.0);
    let env = |h: f64| w.sample(&at(ORU, up * (200_000.0 + h)), Tick(0));
    assert!((env(0.0).air_density - 1.6).abs() < 0.15, "{}", env(0.0).air_density);
    let mut last = f64::MAX;
    for h in (0..95).map(|k| k as f64 * 1000.0) {
        let e = env(h);
        assert!(e.air_density <= last, "thicker at {h}");
        last = e.air_density;
        if (5_000.0..65_000.0).contains(&h) {
            // Pressure falls by the weight of the air in between.
            let drop = env(h - 10.0).pressure - env(h + 10.0).pressure;
            let weight = 20.0 * e.air_density * 6.0;
            assert!((drop / weight - 1.0).abs() < 0.12, "{h}: {drop} {weight}");
        }
    }
    assert_eq!(env(90_000.0).air_density, 0.0);
    assert_eq!(env(200_000.0).air_density, 0.0);
}

#[test]
fn vantry_matches_the_shape_the_city_is_built_to() {
    let w = World::tamber();
    let pad = w.body_pose(body::VANTRY, Tick(0));
    let oru = w.body_pose(body::ORU, Tick(0));
    // Height of the ground straight below or above a point given in the Vantry frame.
    let ground_y = |x: f64, z: f64| {
        let mut y = 0.0;
        for _ in 0..4 {
            let p = Pose { frame: VANTRY, pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY };
            let on_oru = oru.rot.inverse() * ((pad.pos - oru.pos) + pad.rot * p.pos);
            y += 200_000.0 + w.height(body::ORU, on_oru.normalize()) - on_oru.length();
        }
        y
    };
    let middle = |z: f64| -236.0 + 110.0 * (1.0 - (z / 800.0f64).cos());
    // The working area is exact.
    for z in [-125.0f64, -60.0, 0.0, 60.0, 125.0] {
        for d in [265.0, 280.0, 300.0, 320.0, 328.0] {
            for side in [-1.0, 1.0] {
                let want = -3.0 + 3.0 * (d - 262.0) / 68.0;
                // Across from the pads a gully splits the wall from z = 110 on.
                let z = if side < 0.0 { z.min(109.0) } else { z };
                let got = ground_y(middle(z) + side * d, z);
                assert!((got - want).abs() < 0.05, "d {d} z {z}: {got} not {want}");
            }
        }
    }
    // Other terraces are close.
    for z in [-1_000.0, -400.0, 300.0, 1_000.0] {
        for (d, want) in [(172.0, -157.07), (228.0, -89.07), (296.0, -1.5), (365.0, 65.0), (415.0, 132.5)] {
            let got = ground_y(middle(z) + d, z);
            assert!((got - want).abs() < 0.5, "d {d} z {z}: {got} not {want}");
        }
    }
    assert!((ground_y(middle(0.0), 0.0) + 262.0).abs() < 0.5);
}

#[test]
fn ondra_stands_still_over_vantry_and_the_sun_does_not() {
    let w = World::tamber();
    let day = (9_000.0 / TICK_DT) as u64;
    let look = |id: u16, t: u64| {
        let pad = w.body_pose(body::VANTRY, Tick(t));
        pad.rot.inverse() * (w.body_pose(id, Tick(t)).pos - pad.pos).normalize()
    };
    let (mut lowest, mut highest) = (1.0f64, -1.0f64);
    for k in 0..24 {
        let t = day * k / 24;
        let ondra = look(body::ONDRA, t);
        // Low enough to be framed by the canyon, with its rings clear of the peaks at the north end.
        assert!((ondra.y.asin().to_degrees() - 12.5).abs() < 1.5, "{ondra}");
        assert!(ondra.z > 0.9, "Ondra hangs at the north end of the canyon: {ondra}");
        let sun = look(body::TAMBER, t).y;
        (lowest, highest) = (lowest.min(sun), highest.max(sun));
    }
    assert!(lowest < -0.8 && highest > 0.8, "{lowest} {highest}");
    // A new server opens mid-morning, with the sun in the east, climbing.
    let (now, later) = (look(body::TAMBER, 0), look(body::TAMBER, 3_000));
    assert!((25.0..45.0).contains(&now.y.asin().to_degrees()) && now.x < 0.0 && later.y > now.y, "{now}");
}

#[test]
fn trips_between_places_do_not_pass_through_ondra() {
    let w = World::tamber();
    let ondra = w.body_pose(body::ONDRA, Tick(0)).pos;
    let stops = [body::ORU, body::SILL, body::HALE, body::CORRIN];
    for a in stops {
        for b in stops.into_iter().filter(|b| *b > a) {
            let (p, q) = (w.body_pose(a, Tick(0)).pos, w.body_pose(b, Tick(0)).pos);
            let way = (q - p).normalize();
            let miss = (ondra - p - way * (ondra - p).dot(way)).length();
            assert!(miss > 2.5e6, "{a} to {b} passes {miss} m from the middle of Ondra");
        }
    }
}

#[test]
fn wind_is_steady_enough_to_fly_in_and_keeps_to_the_canyon() {
    let w = World::tamber();
    let (mut along, mut across, mut worst, mut jump) = (0.0, 0.0, 0.0f64, 0.0f64);
    let mut last: Option<DVec3> = None;
    for t in 0..3_000u64 {
        let v = w.sample(&at(VANTRY, DVec3::new(-236.0, -60.0, 0.0)), Tick(t * 3)).wind;
        along += v.z.abs();
        across += v.x.abs();
        worst = worst.max(v.length());
        if let Some(l) = last {
            jump = jump.max((v - l).length());
        }
        last = Some(v);
    }
    assert!(along > across, "along {along} across {across}");
    assert!(worst < 25.0 && jump < 2.0, "worst {worst} jump {jump}");
}

#[test]
fn the_basin_storm_moves_and_vantry_starts_clear() {
    let w = World::tamber();
    let (centre, radius) = w.storm_tracks(body::ORU, Tick(0))[0];
    assert!(radius > 1_000.0);
    assert!(w.weather(body::ORU, centre * 200_500.0, Tick(0)).dust > 0.9);
    assert!(w.weather(body::ORU, centre * 200_500.0, Tick(30 * 7_200)).dust < 0.1);
    assert_eq!(w.weather(body::ORU, ground::direction(ground::vantry::LAT, 0.0) * 199_900.0, Tick(0)).dust, 0.0);
}

#[test]
fn a_storm_is_drawn_from_outside_where_it_blows() {
    let w = World::tamber();
    for tick in [Tick(0), Tick(30 * 7_200)] {
        let far = ground::direction(0.0, 0.0) * 200_300.0;
        assert_eq!(w.weather(body::ORU, far, tick).dust, 0.0);
        let storm = w.nearest_storm(body::ORU, far, tick).expect("Oru has a storm");
        assert!(w.weather(body::ORU, storm.centre * 1.002, tick).dust > 0.9, "its middle is in the dust");
        assert!(storm.radius > 1_000.0 && storm.top > 1_000.0 && storm.dust > 0.5);
    }
    assert_eq!(w.nearest_storm(body::CORRIN, DVec3::X, Tick(0)), None);
}

#[test]
fn answers_repeat_exactly_and_odd_questions_are_safe() {
    let (a, b) = (World::tamber(), World::tamber());
    let p = at(ORU, ground::direction(22.1, 0.05) * 200_300.0);
    assert_eq!(a.sample(&p, Tick(555)), b.sample(&p, Tick(555)));
    for frame in [FrameId::Interior(EntityId(1)), FrameId::Body(999)] {
        assert_eq!(a.sample(&at(frame, DVec3::X), Tick(1)), tl_world::Env::default());
    }
    for pos in [DVec3::ZERO, DVec3::Y * 200_000.0, DVec3::NEG_Y * 200_000.0] {
        let e = a.sample(&at(ORU, pos), Tick(1));
        assert!(e.gravity.is_finite() && e.wind.is_finite() && e.air_density.is_finite());
    }
    assert_eq!(a.height(body::CORRIN, DVec3::Y), 0.0);
}

#[test]
fn nothing_jumps_on_the_way_down_from_orbit_to_the_pad() {
    let w = World::tamber();
    let from = DVec3::new(-90_000.0, 320_000.0, -120_000.0);
    let started = std::time::Instant::now();
    let (n, mut last) = (12_000u64, None::<tl_world::Env>);
    for k in 0..=n {
        // Quick high up, slow near the ground, like a real approach.
        let left = (1.0 - k as f64 / n as f64).powi(3);
        let pos = from * left + DVec3::new(-200.0 * left.sqrt(), 40.0, 0.0);
        let speed = (from.length() * 3.0 * (1.0 - k as f64 / n as f64).powi(2) / n as f64).max(1.0);
        let e = w.sample(&at(VANTRY, pos), Tick(k));
        if let Some(l) = last {
            assert!((e.gravity - l.gravity).length() < 0.004 * speed.max(1.0), "pull jumps at {pos}");
            assert!((e.air_density - l.air_density).abs() < 0.001 * speed.max(1.0), "air jumps at {pos}");
            // Wind starts at the top of the air, where there is nothing to feel it with.
            assert!(l.air_density == 0.0 || (e.wind - l.wind).length() < 2.0 + 0.05 * speed, "wind jumps by {} at {pos}", (e.wind - l.wind).length());
        }
        last = Some(e);
    }
    println!("{:.1} µs a sample", started.elapsed().as_secs_f64() * 1e6 / n as f64);
}
