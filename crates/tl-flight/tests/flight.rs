//! One test per flight requirement in docs/REQUIREMENTS.md that the Tern can show today.
mod common;
use common::*;
use glam::{DQuat, DVec3};
use tl_core::{ship::*, FrameId, Pose, TICK_DT};
use tl_flight::{burn, *};

fn floating(spec: &ShipSpec) -> ShipState {
    let pose = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
    let mut s = ShipState::new(pose, spec);
    s.visible.gear = 0.0;
    s
}

fn standing(spec: &ShipSpec) -> ShipState {
    let mut s = above(spec, spec.standing_height() - 0.1, 0.0, 0.0);
    s.visible.gear = 1.0;
    run(&mut s, spec, oru, 3.0, |_, _| PilotInput { gear_down: true, ..air() });
    s
}

/// Heavy Harrow-like block with no wings, same mass and engines as the Tern.
fn brick() -> ShipSpec {
    let mut b = ShipSpec::tern();
    b.wing = None;
    b.lift.as_mut().unwrap().reserve = 14.0;
    b
}

// FLT-001
#[test]
fn modes_take_time_and_move_the_panels() {
    let spec = ShipSpec::tern();
    let mut s = floating(&spec);
    let travel = PilotInput { mode: FlightMode::Travel, ..Default::default() };
    run(&mut s, &spec, space, 1.0, |_, _| travel);
    assert_eq!(s.visible.mode, FlightMode::Work);
    assert!(s.visible.panels > 0.1 && s.mode_change > 0.0);
    run(&mut s, &spec, space, 5.0, |_, _| travel);
    assert_eq!((s.visible.mode, s.visible.panels), (FlightMode::Travel, 1.0));
    run(&mut s, &spec, space, 6.0, |_, _| air());
    assert_eq!((s.visible.mode, s.visible.panels), (FlightMode::Air, 0.0));

    // In air the panels stay shut and travel mode is refused.
    let mut low = above(&spec, 5000.0, 150.0, 0.0);
    run(&mut low, &spec, oru, 10.0, |_, _| PilotInput { panels_open: true, ..travel });
    assert_eq!((low.visible.mode, low.visible.panels), (FlightMode::Air, 0.0));
}

// FLT-006
#[test]
fn space_keeps_inertia_and_flaps_do_nothing() {
    let spec = ShipSpec::tern();
    let mut s = floating(&spec);
    s.vel.linear = DVec3::new(120.0, -40.0, 300.0);
    let before = s.vel.linear;
    run(&mut s, &spec, space, 60.0, |_, _| PilotInput { assists: no_help(), ..Default::default() });
    assert_eq!(s.vel.linear, before);
    let fuel = s.fuel;
    run(&mut s, &spec, space, 3.0, |_, _| PilotInput { rotate: DVec3::X, assists: no_help(), ..air() });
    assert!(s.vel.angular.x > 0.5, "thrusters turn it: {}", s.vel.angular.x);
    assert_eq!(s.visible.flaps, [0.0; 2]);
    assert!(s.fuel < fuel);
    s.faults.engines_dead = true;
    let spin = s.vel.angular;
    run(&mut s, &spec, space, 3.0, |_, _| PilotInput { rotate: DVec3::NEG_X, ..air() });
    assert!((s.vel.angular.length() - spin.length()).abs() < 1e-3, "no thrusters, no air, no turning");
}

// FLT-010
#[test]
fn rockets_push_the_same_in_vacuum_and_air_but_for_the_nozzle() {
    let spec = ShipSpec::tern();
    let push = |world: fn(DVec3) -> Env| {
        let mut s = above(&spec, 4000.0, 0.0, 0.0);
        s.visible.throttle = 1.0;
        let mut env = world(s.pose.pos);
        env.gravity = DVec3::ZERO;
        step(&mut s, &PilotInput { throttle: 1.0, assists: no_help(), ..air() }, &env, &spec, 0.001);
        -s.vel.linear.z
    };
    let ratio = push(oru) / push(space);
    assert!((0.85..1.0).contains(&ratio), "{ratio}");
}

// FLT-002, each assist on its own
#[test]
fn drift_assist_stops_sideways_drift() {
    let spec = ShipSpec::tern();
    let after = |on: bool| {
        let mut s = floating(&spec);
        s.vel.linear = DVec3::new(20.0, 0.0, -100.0);
        run(&mut s, &spec, space, 15.0, |_, _| PilotInput { assists: Assists { hold_velocity: on, ..no_help() }, ..Default::default() });
        s.vel.linear
    };
    assert_eq!(after(false).x, 20.0);
    let v = after(true);
    assert!(v.x.abs() < 0.1 && (v.z + 100.0).abs() < 0.5, "{v}");
}

#[test]
fn g_limit_caps_the_pull() {
    let spec = ShipSpec::tern();
    let peak = |on: bool| {
        let mut s = above(&spec, 3000.0, 300.0, 0.0);
        let mut most: f64 = 0.0;
        run(&mut s, &spec, oru, 4.0, |s, _| {
            most = most.max(s.telemetry.felt_g.y);
            let assists = Assists { limit_g: on, hold_velocity: false, landing: false, ..Assists::default() };
            PilotInput { rotate: DVec3::X, throttle: 0.5, assists, ..air() }
        });
        most
    };
    let (free, held) = (peak(false), peak(true));
    assert!(held < spec.limits.g * 1.15, "held {held}");
    assert!(free > held * 1.2, "free {free} held {held}");
}

#[test]
fn cruise_holds_speed_and_the_limiter_caps_it() {
    let spec = ShipSpec::tern();
    let fly = |cruise: bool, speed_limit: f64, throttle: f64| {
        let mut s = above(&spec, 3000.0, 180.0, 0.0);
        run(&mut s, &spec, oru, 60.0, |_, _| PilotInput { throttle, assists: Assists { cruise, speed_limit, ..Assists::default() }, ..air() });
        s.telemetry.airspeed
    };
    assert!(fly(false, 0.0, 0.0) < 140.0);
    let held = fly(true, 0.0, 0.0);
    assert!((held - 180.0).abs() < 6.0, "{held}");
    let capped = fly(false, 200.0, 1.0);
    assert!((190.0..204.0).contains(&capped), "{capped}");
    assert!(fly(false, 0.0, 1.0) > 300.0);
}

#[test]
fn boost_pushes_harder_and_drinks_more() {
    let spec = ShipSpec::tern();
    let burn = |boost: bool| {
        let mut s = floating(&spec);
        run(&mut s, &spec, space, 5.0, |_, _| PilotInput { throttle: 1.0, boost, assists: no_help(), ..Default::default() });
        (-s.vel.linear.z, spec.fuel_capacity - s.fuel)
    };
    let (plain, boosted) = (burn(false), burn(true));
    assert!(boosted.0 > plain.0 * 1.4 && boosted.1 > plain.1 * 1.4);
}

#[test]
fn landing_assist_softens_a_full_stick_drop() {
    let spec = ShipSpec::tern();
    let drop = |landing: bool| {
        let mut s = above(&spec, 80.0, 0.0, 0.0);
        s.visible.gear = 1.0;
        run(&mut s, &spec, oru, 40.0, |_, _| PilotInput {
            translate: DVec3::NEG_Y,
            lift_engines: true,
            gear_down: true,
            assists: Assists { landing, ..Assists::default() },
            ..air()
        });
        assert!(height(&s) < 5.0);
        (s.telemetry.touchdown, s.hull)
    };
    let (soft, whole) = drop(true);
    assert!(soft < 1.5 && whole == 1.0, "{soft} {whole}");
    let (hard, hurt) = drop(false);
    assert!(hard > 8.0 && hurt < 0.95, "{hard} {hurt}");
}

// FLT-003, wings
#[test]
fn wings_stall_and_nose_down_recovers() {
    let spec = ShipSpec::tern();
    let mut s = above(&spec, 4000.0, 90.0, 0.0);
    let (mut warned, mut most): (bool, f64) = (false, 0.0);
    // Held much longer than this, the ship goes over backwards and it is no longer only a stall.
    run(&mut s, &spec, oru, 2.5, |s, _| {
        warned |= s.telemetry.warnings.stall;
        most = most.max(s.telemetry.attack);
        PilotInput { rotate: DVec3::X, assists: no_help(), ..air() }
    });
    assert!(warned, "stall warning");
    assert!(most > 0.35, "attack {most}");
    run(&mut s, &spec, oru, 4.0, |_, _| PilotInput { assists: no_help(), ..air() });
    let sinking = climb(&s);
    assert!(sinking < -5.0, "a stalled ship falls: {sinking}");
    run(&mut s, &spec, oru, 3.0, |_, _| PilotInput { rotate: DVec3::X * -0.4, throttle: 0.4, assists: no_help(), ..air() });
    run(&mut s, &spec, oru, 10.0, |_, _| PilotInput { rotate: DVec3::X * 0.2, throttle: 0.4, ..air() });
    assert!(!s.telemetry.warnings.stall && s.telemetry.attack < 0.3);
    assert!(climb(&s) > 0.0, "flies again: {} at {}", climb(&s), s.telemetry.airspeed);

    let mut safe = above(&spec, 4000.0, 90.0, 0.0);
    run(&mut safe, &spec, oru, 12.0, |s, _| {
        assert!(!s.telemetry.warnings.stall);
        PilotInput { rotate: DVec3::X, assists: Assists { prevent_stall: true, ..no_help() }, ..air() }
    });
}

// FLT-003 and FLT-015, lift engines
#[test]
fn hover_holds_height_and_costs_far_more_than_wings() {
    let spec = ShipSpec::tern();
    let mut hover = above(&spec, 500.0, 0.0, 0.0);
    run(&mut hover, &spec, oru, 60.0, |s, _| {
        assert!(!s.telemetry.warnings.stall);
        PilotInput { lift_engines: true, ..air() }
    });
    assert!((height(&hover) - 500.0).abs() < 2.0, "{}", height(&hover));
    let mut wings = above(&spec, 500.0, 120.0, 0.0);
    run(&mut wings, &spec, oru, 60.0, |_, _| PilotInput { assists: Assists { cruise: true, ..Assists::default() }, ..air() });
    let used = |s: &ShipState| spec.fuel_capacity - s.fuel;
    println!("one minute: hovering {:.0} kg, on wings {:.0} kg", used(&hover), used(&wings));
    assert!(used(&hover) > used(&wings) * 5.0);
}

#[test]
fn a_wingless_ship_uses_more_fuel_over_the_same_trip() {
    let trip = |spec: &ShipSpec| {
        let mut s = above(spec, 2000.0, 100.0, 0.0);
        s.landing = Some(pad_ahead(30_000.0));
        let t = until_down(&mut s, spec, oru, 900.0, PilotInput { assists: Assists { autoland: true, ..Assists::default() }, ..air() });
        assert!(s.on_ground() && s.hull > 0.999, "hull {} after {t}", s.hull);
        assert!(s.pose.pos.distance(auto::parked(&s.landing.unwrap(), spec).pos) < 3.0);
        spec.fuel_capacity - s.fuel
    };
    let (winged, wingless) = (trip(&ShipSpec::tern()), trip(&brick()));
    println!("30 km: winged {winged:.0} kg, wingless {wingless:.0} kg");
    assert!(wingless > winged * 1.5);
}

#[test]
fn gusts_move_both_kinds() {
    for spec in [ShipSpec::tern(), brick()] {
        let mut s = above(&spec, 500.0, 0.0, 0.0);
        let gusty = |p: DVec3| Env { wind: DVec3::X * 18.0, ..oru(p) };
        run(&mut s, &spec, gusty, 2.0, |_, _| PilotInput { lift_engines: true, assists: no_help(), ..air() });
        assert!(s.vel.linear.x > 0.5, "{}: {}", spec.name, s.vel.linear);
    }
}

// FLT-004
#[test]
fn entry_too_steep_burns_too_shallow_skips_and_the_line_is_safe() {
    let spec = ShipSpec::tern();
    let enter = |speed: f64, angle: f64| {
        let mut s = above(&spec, 75_000.0, speed * angle.cos(), -speed * angle.sin());
        s.pose.rot = DQuat::from_rotation_x(0.6 - angle);
        let (mut hottest, mut top): (f64, f64) = (0.0, 0.0);
        let mut dipped = false;
        run(&mut s, &spec, oru, 260.0, |s, _| {
            hottest = hottest.max(s.visible.skin_temp as f64);
            dipped |= climb(s) > 5.0;
            if dipped {
                top = top.max(height(s));
            }
            air()
        });
        println!("{speed} m/s at {:.0} degrees: {hottest:.0} K, hull {:.2}, climbs back to {top:.0} m, ends at {:.0} m", angle.to_degrees(), s.hull, height(&s));
        (hottest, s.hull, top)
    };
    let steep = enter(1500.0, 0.9);
    assert!(steep.0 > spec.heat.limit && steep.1 < 0.95, "{steep:?}");
    let shallow = enter(1500.0, 0.06);
    assert!(shallow.2 > 80_000.0, "{shallow:?}");

    let mut s = above(&spec, 75_000.0, 1100.0, -130.0);
    s.landing = Some(pad_ahead(220_000.0));
    let mut hottest: f64 = 0.0;
    run(&mut s, &spec, oru, 1200.0, |s, _| {
        hottest = hottest.max(s.visible.skin_temp as f64);
        assert_ne!(auto::descent(s, &oru(s.pose.pos), &ShipSpec::tern()).unwrap().verdict, auto::Verdict::TooSteep, "h {} v {} climb {} T {}", height(s), s.vel.linear.length(), climb(s), s.visible.skin_temp);
        PilotInput { assists: Assists { autoland: true, ..Assists::default() }, ..air() }
    });
    println!("on the line: {hottest:.0} K, hull {:.2}", s.hull);
    assert!(s.on_ground() && s.hull == 1.0 && hottest > 600.0, "{s:?}");
}

// FLT-005
#[test]
fn a_wingless_ship_survives_dead_engines_on_its_reserve() {
    let spec = brick();
    let mut s = above(&spec, 3000.0, 0.0, 0.0);
    s.faults.engines_dead = true;
    s.landing = Some(pad_ahead(0.0));
    let fall = PilotInput { assists: Assists { autoland: true, ..Assists::default() }, ..air() };
    until_down(&mut s, &spec, oru, 200.0, fall);
    println!("reserve landing: touchdown {:.1} m/s, hull {:.2}, {:.1} s of reserve left", s.telemetry.touchdown, s.hull, s.reserve);
    assert!(s.on_ground() && s.hull > 0.5);

    let mut late = above(&spec, 3000.0, 0.0, 0.0);
    late.faults.engines_dead = true;
    until_down(&mut late, &spec, oru, 200.0, air());
    assert_eq!(late.hull, 0.0, "no burn, no ship");
}

// FLT-007
#[test]
fn a_long_burn_arrives_where_it_said() {
    let spec = ShipSpec::tern();
    let mut s = floating(&spec);
    s.pose.pos = DVec3::new(4.0e9, 1.0e7, -3.0e9);
    s.vel.linear = DVec3::new(30.0, 0.0, 10.0);
    let (to, to_vel) = (s.pose.pos + DVec3::new(1.2e7, -2.0e6, 7.0e6), DVec3::new(-50.0, 20.0, 400.0));
    let plan = Burn::plot(s.pose.pos, s.vel.linear, to, to_vel, &spec, s.fuel, &[]).unwrap();
    s.burn = Some(plan);
    let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
    let (mut waited, mut burned) = (0.0, 0.0);
    let mut last = s.pose;
    let mut turn: f64 = 0.0;
    while s.burn.is_some() {
        step(&mut s, &go, &Env::default(), &spec, TICK_DT);
        if s.burn.is_some_and(|b| b.elapsed.is_none()) { waited += TICK_DT } else { burned += TICK_DT }
        turn = turn.max(last.rot.angle_between(s.pose.rot));
        last = s.pose;
        assert!(waited < 60.0, "never lined up");
    }
    println!("lined up in {waited:.1} s, burned {burned:.0} s");
    assert!((burn::MIN_SECONDS..=burn::MAX_SECONDS + 1.0).contains(&burned));
    assert!(s.pose.pos.distance(to + to_vel * waited) < 50.0, "{}", s.pose.pos.distance(to + to_vel * waited));
    assert!((s.vel.linear - to_vel).length() < 1e-6);
    assert!(turn < 0.05, "no snapping: {turn} rad in a tick");
    assert!(s.fuel > 0.0);
}

#[test]
fn leaving_travel_mode_drops_out_of_the_burn_gently() {
    let spec = ShipSpec::tern();
    let mut s = floating(&spec);
    s.burn = Some(Burn::plot(DVec3::ZERO, DVec3::ZERO, DVec3::NEG_Z * 2.0e7, DVec3::X * 100.0, &spec, s.fuel, &[]).unwrap());
    let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
    run(&mut s, &spec, space, 60.0, |_, _| go);
    assert!(s.vel.linear.length() > 10_000.0);
    let there = s.pose.pos;
    run(&mut s, &spec, space, TICK_DT, |_, _| PilotInput::default());
    assert!(s.burn.is_none() && s.vel.linear.length() < 101.0 && s.pose.pos.distance(there) < 10.0);
}

#[test]
fn plots_are_refused_when_they_must_be() {
    let spec = ShipSpec::tern();
    let far = DVec3::X * 1.0e8;
    let plot = |to, fuel, o: &[burn::Obstacle]| Burn::plot(DVec3::ZERO, DVec3::ZERO, to, DVec3::ZERO, &spec, fuel, o);
    assert_eq!(plot(DVec3::X * 1000.0, 1e5, &[]), Err(burn::PlotError::TooClose));
    assert_eq!(plot(far, 10.0, &[]), Err(burn::PlotError::NotEnoughFuel));
    let moon = burn::Obstacle { pos: far / 2.0 + DVec3::Y * 1.0e5, radius: 3.0e5 };
    let round = plot(far, 1e5, &[moon]).unwrap();
    assert!((0..=1000).all(|i| round.at(round.duration * f64::from(i) / 1000.0).0.distance(moon.pos) > moon.radius));
    // It still starts and ends where it should, standing still.
    for (t, at) in [(0.0, DVec3::ZERO), (round.duration, far)] {
        let (pos, vel) = round.at(t);
        assert!(pos.distance(at) < 1e-3 && vel.length() < 1e-3);
    }
    // There is no way round what the trip ends in.
    let there = burn::Obstacle { pos: far, radius: 3.0e5 };
    assert_eq!(plot(far, 1e5, &[there]), Err(burn::PlotError::Blocked(0)));
    for d in [1.0e5, 1.43e7, 4.3e7, 1.0e9, 1.0e12] {
        assert!((120.0..=540.0).contains(&burn::duration(d, 1.0)));
    }
}

// FLT-011
#[test]
fn legs_left_out_in_fast_air_drag_warn_and_tear_off() {
    let spec = ShipSpec::tern();
    let glide = |gear_down: bool| {
        let mut s = above(&spec, 3000.0, 100.0, 0.0);
        s.visible.gear = if gear_down { 1.0 } else { 0.0 };
        run(&mut s, &spec, oru, 10.0, |_, _| PilotInput { gear_down, ..air() });
        s.telemetry.airspeed
    };
    assert!(glide(true) < glide(false) - 3.0);
    let mut s = above(&spec, 1000.0, 150.0, 0.0);
    s.visible.gear = 1.0;
    let mut warned = false;
    run(&mut s, &spec, oru, 40.0, |s, _| {
        warned |= s.telemetry.warnings.gear_speed && !s.faults.gear_lost;
        PilotInput { gear_down: true, throttle: 1.0, ..air() }
    });
    assert!(warned && s.faults.gear_lost && s.visible.gear == 0.0);
}

// Ground handling
#[test]
fn a_parked_ship_stays_put_even_on_a_weightless_pad() {
    let spec = ShipSpec::tern();
    let mut s = standing(&spec);
    let place = s.pose;
    run(&mut s, &spec, oru, 60.0, |_, _| PilotInput { gear_down: true, ..air() });
    assert!(s.on_ground() && s.pose.pos.distance(place.pos) < 0.02 && s.hull == 1.0);

    let pad = |p: DVec3| Env { ground: Some(Ground { height: p.y, normal: DVec3::Y }), ..Env::default() };
    let mut s = floating(&spec);
    s.pose.pos.y = 30.0;
    s.landing = Some(LandingTarget::open(DVec3::new(40.0, 0.0, -60.0), DVec3::Y, DVec3::X));
    run(&mut s, &spec, pad, 90.0, |_, _| PilotInput { assists: Assists { autoland: true, ..Assists::default() }, ..Default::default() });
    let want = auto::parked(&s.landing.unwrap(), &spec);
    assert!(s.on_ground() && s.vel.linear.length() < 0.05, "{:?}", s);
    assert!(s.pose.pos.distance(want.pos) < 2.0 && s.pose.forward().x > 0.98, "{:?}", s.pose);
}

#[test]
fn takes_off_from_the_pad_and_climbs_to_space() {
    let spec = ShipSpec::tern();
    let mut s = standing(&spec);
    run(&mut s, &spec, oru, 20.0, |_, _| PilotInput { translate: DVec3::Y, lift_engines: true, gear_down: true, ..air() });
    assert!(height(&s) > 100.0 && s.pose.up().y > 0.99);
    run(&mut s, &spec, oru, 25.0, |_, _| PilotInput { throttle: 1.0, lift_engines: true, ..air() });
    run(&mut s, &spec, oru, 200.0, |s, _| {
        let nose = s.pose.forward().dot(s.pose.pos.normalize()).asin();
        let throttle = if height(s) < 65_000.0 { 0.8 } else { 0.0 };
        PilotInput { throttle, rotate: DVec3::X * ((0.7 - nose) * 2.0).clamp(-0.4, 0.4), ..air() }
    });
    println!("height {:.0}, fuel {:.0}, {:.0} K", height(&s), s.fuel, s.visible.skin_temp);
    assert!(height(&s) > 95_000.0 && s.hull == 1.0 && s.fuel > spec.fuel_capacity * 0.6);
}

// The livelier engine once melted a third of the hull off on a full-throttle climb.
#[test]
fn full_throttle_from_the_ground_to_space_does_not_melt_the_ship() {
    let spec = ShipSpec::tern();
    for boost in [false, true] {
        for angle in [0.15, 0.7, 1.3] {
            let mut s = above(&spec, 1500.0, 250.0, 0.0);
            let mut hottest: f64 = 0.0;
            run(&mut s, &spec, oru, 240.0, |s, _| {
                hottest = hottest.max(s.visible.skin_temp as f64);
                let nose = s.pose.forward().dot(s.pose.pos.normalize()).asin();
                PilotInput { throttle: 1.0, boost, rotate: DVec3::X * ((angle - nose) * 2.0).clamp(-0.4, 0.4), ..air() }
            });
            println!("boost {boost}, {angle}: {hottest:.0} K, {:.0} m, {:.0} m/s", height(&s), s.telemetry.airspeed);
            assert!(s.hull == 1.0 && height(&s) > 20_000.0, "boost {boost}, {angle}: hull {}, {hottest} K, {}", s.hull, height(&s));
        }
    }
}

// An engine from a strong maker once carried the quick ships past what their hulls stand, with every assist on.
#[test]
fn a_stronger_engine_does_not_melt_any_ship() {
    let mut melted = vec![];
    for file in std::fs::read_dir(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships")).unwrap() {
        let path = file.unwrap().path();
        if path.extension().is_none_or(|e| e != "ron") {
            continue;
        }
        let spec = ShipSpec::from_ron(&std::fs::read_to_string(&path).unwrap()).unwrap();
        let name = path.file_stem().unwrap().to_string_lossy().into_owned();
        for main in [1.0, 1.2] {
            for angle in [0.15, 0.7, 1.3] {
                let mut s = above(&spec, 1500.0, 250.0, 0.0);
                s.condition.main = main;
                let mut hottest: f64 = 0.0;
                run(&mut s, &spec, oru, 240.0, |s, _| {
                    hottest = hottest.max(s.visible.skin_temp as f64 / spec.heat.limit);
                    let nose = s.pose.forward().dot(s.pose.pos.normalize()).asin();
                    PilotInput { throttle: 1.0, boost: true, rotate: DVec3::X * ((angle - nose) * 2.0).clamp(-0.4, 0.4), ..air() }
                });
                println!("{name} {main} {angle}: {hottest:.2} of the limit, {:.0} m, {:.0} m/s", height(&s), s.telemetry.airspeed);
                if s.hull < 1.0 && hottest > 1.0 {
                    melted.push(format!("{name}, push {main}, nose {angle}: hull {:.3}, {hottest:.2} of the limit", s.hull));
                }
            }
        }
    }
    assert!(melted.is_empty(), "{}", melted.join("\n"));
}

// Cargo and frames
#[test]
fn cargo_changes_stall_speed() {
    let spec = ShipSpec::tern();
    let slowest = |cargo: Load| {
        let mut s = above(&spec, 1500.0, 90.0, 0.0);
        s.cargo = cargo;
        run(&mut s, &spec, oru, 60.0, |_, _| PilotInput { rotate: DVec3::X * 0.1, ..air() });
        s.telemetry.airspeed
    };
    assert!(slowest(heavy()) > slowest(Load::default()) + 3.0);
}

#[test]
fn changing_frames_changes_nothing_real() {
    let spec = ShipSpec::tern();
    let mut s = floating(&spec);
    s.pose.pos = DVec3::new(4.0e8, 2.0e5, 1.0e5);
    s.vel.linear = DVec3::new(10.0, 300.0, -40.0);
    s.vel.angular = DVec3::new(0.1, 0.2, 0.3);
    let moon = Pose { frame: FrameId::System, pos: DVec3::X * 4.0e8, rot: DQuat::from_rotation_y(0.7) };
    let moving = tl_core::Velocity { linear: DVec3::Z * 900.0, angular: DVec3::Y * 0.0007 };
    let before = s.clone();
    s.enter_frame(FrameId::Body(3), &moon, &moving);
    assert_eq!(s.pose.frame, FrameId::Body(3));
    assert!(s.vel.linear.distance(before.vel.linear) > 100.0);
    s.leave_frame(&moon, &moving);
    assert!(s.pose.pos.distance(before.pose.pos) < 1e-5 && s.vel.linear.distance(before.vel.linear) < 1e-8);
    assert!(s.vel.angular.distance(before.vel.angular) < 1e-12);
}

// Never trust the network
#[test]
fn hostile_input_cannot_break_or_cheat() {
    let spec = ShipSpec::tern();
    let bad = PilotInput {
        translate: DVec3::new(f64::NAN, f64::INFINITY, -1e300),
        rotate: DVec3::new(1e300, f64::NEG_INFINITY, f64::NAN),
        throttle: 1e9,
        assists: Assists { speed_limit: f64::NAN, ..Assists::default() },
        ..air()
    };
    for (h, mode) in [(3000.0, FlightMode::Air), (60_000.0, FlightMode::Work), (10.0, FlightMode::Travel)] {
        for lift_engines in [false, true] {
            for autoland in [false, true] {
                let mut s = above(&spec, h, 200.0, 0.0);
                s.landing = Some(pad_ahead(5000.0));
                let mut input = PilotInput { mode, lift_engines, ..bad };
                input.assists.autoland = autoland;
                run(&mut s, &spec, oru, 30.0, |_, _| input);
                assert!(s.vel.linear.length() < 3000.0);
            }
        }
    }
}

#[test]
fn every_ship_file_loads() {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let mut n = 0;
    for f in std::fs::read_dir(dir).unwrap() {
        let path = f.unwrap().path();
        if path.extension().is_some_and(|e| e == "ron") {
            ShipSpec::from_ron(&std::fs::read_to_string(&path).unwrap()).unwrap_or_else(|e| panic!("{path:?}: {e}"));
            n += 1;
        }
    }
    assert!(n > 0);
}

/// Models and other crews draw flaps from these numbers, so the direction must not change.
#[test]
fn positive_flaps_are_trailing_edge_up() {
    let spec = ShipSpec::tern();
    let flaps = |rotate: DVec3| {
        let mut s = above(&spec, 1500.0, 150.0, 0.0);
        run(&mut s, &spec, oru, 0.1, |_, _| PilotInput { rotate, assists: no_help(), ..air() });
        s.visible.flaps
    };
    let [l, r] = flaps(DVec3::X);
    assert!(l > 0.0 && r > 0.0, "nose up needs both trailing edges up: {l} {r}");
    let [l, r] = flaps(DVec3::Z);
    assert!(l > r, "rolling left needs the left one up: {l} {r}");
}
