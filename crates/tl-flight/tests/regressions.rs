//! One test for each fault that has been found and fixed.
mod common;
use common::*;
use glam::{DQuat, DVec3};
use tl_core::{ship::*, FrameId, Pose, TICK_DT};
use tl_flight::*;

fn windy(p: DVec3) -> Env {
    Env { wind: DVec3::X * 10.0, ..oru(p) }
}

fn auto_input() -> PilotInput {
    PilotInput { assists: Assists { autoland: true, ..Assists::default() }, ..air() }
}

fn landed(spec: &ShipSpec) -> ShipState {
    let mut s = above(spec, spec.standing_height() + 0.05, 0.0, 0.0);
    s.visible.gear = 1.0;
    run(&mut s, spec, oru, 3.0, |_, _| PilotInput { gear_down: true, ..air() });
    s
}

fn cruising(spec: &ShipSpec, height: f64, speed: f64, roll: f64) -> ShipState {
    let mut s = above(spec, height, speed, 0.0);
    s.pose.rot = DQuat::from_rotation_z(roll);
    s
}

#[test]
fn a_crosswind_does_not_throw_a_landed_ship() {
    let spec = ShipSpec::tern();
    let mut s = landed(&spec);
    let (place, fuel) = (s.pose.pos, s.fuel);
    run(&mut s, &spec, windy, 120.0, |_, _| PilotInput { gear_down: true, ..air() });
    assert!(s.on_ground() && s.hull == 1.0 && s.pose.pos.distance(place) < 0.5, "{}", s.pose.pos.distance(place));
    assert!(fuel - s.fuel < 20.0, "burned {}", fuel - s.fuel);

    let mut s = above(&spec, 300.0, 0.0, 0.0);
    s.landing = Some(pad_ahead(100.0));
    let t = until_down(&mut s, &spec, windy, 400.0, auto_input());
    assert!(s.on_ground() && s.hull == 1.0 && t < 200.0, "{t} s, hull {}", s.hull);
}

#[test]
fn a_trace_of_air_ends_a_burn_without_harm() {
    let spec = ShipSpec::tern();
    let pose = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
    let mut s = ShipState::new(pose, &spec);
    s.burn = Some(Burn::plot(DVec3::ZERO, DVec3::ZERO, DVec3::NEG_Z * 1.0e8, DVec3::ZERO, &spec, s.fuel, &[]).unwrap());
    let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
    run(&mut s, &spec, space, 120.0, |_, _| go);
    assert!(s.vel.linear.length() > 100_000.0);
    run(&mut s, &spec, |_| Env { air_density: 1e-6, temperature: 200.0, ..Env::default() }, 1.0, |_, _| go);
    assert!(s.burn.is_none() && s.hull == 1.0 && !s.faults.panels_lost && s.visible.skin_temp < 400.0);
}

#[test]
fn upside_down_with_lift_engines_does_not_dive_into_the_ground() {
    let spec = ShipSpec::tern();
    for roll in [3.1, std::f64::consts::PI] {
        let mut s = cruising(&spec, 1500.0, 150.0, roll);
        run(&mut s, &spec, oru, 8.0, |_, _| PilotInput { lift_engines: true, ..air() });
        assert!(climb(&s) > -60.0, "wings, roll {roll}: {}", climb(&s));

        let mut s = cruising(&spec, 500.0, 0.0, roll);
        run(&mut s, &spec, oru, 15.0, |_, _| PilotInput { lift_engines: true, ..air() });
        assert!(s.pose.up().y > 0.98 && climb(&s).abs() < 1.0 && s.hull == 1.0, "hover, roll {roll}: {} at {}", climb(&s), height(&s));
    }
}

#[test]
fn switching_the_lift_engines_off_in_a_hover_is_recoverable() {
    let spec = ShipSpec::tern();
    let mut s = above(&spec, 1500.0, 0.0, 0.0);
    run(&mut s, &spec, oru, 5.0, |_, _| PilotInput { lift_engines: true, ..air() });
    let mut steepest: f64 = 0.0;
    run(&mut s, &spec, oru, 32.0, |s, t| {
        if t > 28.0 {
            steepest = steepest.min(climb(s) / s.vel.linear.length());
        }
        air()
    });
    assert!(s.hull == 1.0 && steepest > -0.45, "path {steepest}, height {}", height(&s));
}

#[test]
fn a_whisper_of_gravity_does_not_tip_a_station_pad_over() {
    let spec = ShipSpec::tern();
    let pad = |p: DVec3| Env { gravity: DVec3::X * 1e-6, ground: Some(Ground { height: p.y, normal: DVec3::Y }), ..Env::default() };
    let mut s = ShipState::new(Pose { frame: FrameId::System, pos: DVec3::Y * 30.0, rot: DQuat::IDENTITY }, &spec);
    s.landing = Some(LandingTarget::open(DVec3::new(40.0, 0.0, -60.0), DVec3::Y, DVec3::X));
    run(&mut s, &spec, pad, 90.0, |_, _| PilotInput { mode: FlightMode::Work, ..auto_input() });
    assert!(s.on_ground() && s.pose.up().y > 0.99);
}

#[test]
fn a_pad_that_moves_up_or_down_keeps_its_ship() {
    let spec = ShipSpec::tern();
    for rest in [DVec3::Y * -900.0, DVec3::Y * 900.0, DVec3::new(500.0, 300.0, 0.0)] {
        let mut s = ShipState::new(Pose { frame: FrameId::System, pos: DVec3::Y * (spec.standing_height() - 0.1), rot: DQuat::IDENTITY }, &spec);
        s.vel.linear = rest;
        let mut pad = DVec3::ZERO;
        for _ in 0..300 {
            let ground = Ground { height: (s.pose.pos - pad).y, normal: DVec3::Y };
            let env = Env { rest, gravity: DVec3::Y * -6.0, ground: Some(ground), ..Env::default() };
            step(&mut s, &PilotInput { gear_down: true, ..Default::default() }, &env, &spec, TICK_DT);
            pad += rest * TICK_DT;
        }
        let gap = (s.pose.pos - pad).y;
        assert!(s.on_ground() && (gap - spec.standing_height()).abs() < 0.3, "rest {rest}: {gap}");
    }
}

#[test]
fn the_line_works_all_the_way_round_a_moon() {
    let spec = ShipSpec::tern();
    for degrees in [60.0_f64, 120.0, 170.0, 180.0] {
        let mut s = above(&spec, 80_000.0, 900.0, 0.0);
        let range = degrees.to_radians() * RADIUS;
        s.landing = Some(pad_ahead(range));
        let env = oru(s.pose.pos);
        let d = auto::descent(&s, &env, &spec).unwrap();
        assert!((d.range - range).abs() < 1.0 && (d.height - 80_000.0).abs() < 1.0, "{degrees}: {d:?}");
        let line = auto::guide_line(&s, &env, 50);
        assert!(line.iter().all(|p| p.is_finite() && p.length() > RADIUS - 1.0));
        assert!(line.last().unwrap().distance(s.landing.unwrap().pos) < 1.0);
    }
}

#[test]
fn slowing_onto_the_lift_engines_does_not_porpoise() {
    let spec = ShipSpec::tern();
    for (throttle, gear_down) in [(0.04, false), (0.08, true)] {
        let mut s = cruising(&spec, 500.0, 70.0, 0.0);
        let (mut swaps, mut was) = (0, true);
        let mut low: f64 = 500.0;
        run(&mut s, &spec, oru, 60.0, |s, _| {
            if s.on_wings != was {
                swaps += 1;
                was = s.on_wings;
            }
            low = low.min(height(s));
            PilotInput { lift_engines: true, throttle, gear_down, ..air() }
        });
        assert!(swaps <= 3 && low > 485.0, "throttle {throttle}: {swaps} swaps, lowest {low}");
    }
}

#[test]
fn the_reserve_is_not_free_fuel() {
    let mut spec = ShipSpec::tern();
    spec.wing = None;
    spec.lift.as_mut().unwrap().reserve = 14.0;
    let mut s = ShipState::new(Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, &spec);
    s.fuel = 0.0;
    run(&mut s, &spec, space, 600.0, |_, t| PilotInput { translate: DVec3::NEG_Z, rotate: DVec3::X * (t * 0.5).sin(), ..Default::default() });
    assert!(s.vel.linear.length() < 0.1 && s.reserve < 14.0, "{} {}", s.vel.linear, s.reserve);
}

#[test]
fn autoland_without_lift_engines_lands_on_the_wings() {
    let spec = ShipSpec::tern();
    let mut s = above(&spec, 2000.0, 120.0, 0.0);
    s.condition.lift = 0.0;
    s.landing = Some(pad_ahead(30_000.0));
    let t = until_down(&mut s, &spec, oru, 900.0, auto_input());
    let miss = s.pose.pos.distance(s.landing.unwrap().pos);
    assert!(s.on_ground() && s.hull > 0.99 && miss < 2500.0, "{t} s, hull {}, miss {miss}", s.hull);
}

#[test]
fn autoland_started_fast_and_close_still_lands_soon() {
    let spec = ShipSpec::tern();
    let mut s = above(&spec, 300.0, 250.0, 0.0);
    s.landing = Some(pad_ahead(500.0));
    let t = until_down(&mut s, &spec, oru, 900.0, auto_input());
    assert!(s.on_ground() && s.hull == 1.0 && t < 400.0, "{t} s hull {} height {}", s.hull, height(&s));
}

#[test]
fn lift_fades_smoothly_past_a_steep_bank() {
    let spec = ShipSpec::tern();
    let felt = |degrees: f64| {
        let mut s = cruising(&spec, 3000.0, 150.0, degrees.to_radians());
        run(&mut s, &spec, oru, 1.5, |_, _| air());
        s.telemetry.felt_g.y
    };
    assert!((felt(59.0) - felt(61.0)).abs() < 0.12, "{} {}", felt(59.0), felt(61.0));
}

#[test]
fn a_burn_lights_without_a_jump_and_checks_its_real_path() {
    let spec = ShipSpec::tern();
    let v = DVec3::X * 30_000.0;
    let mut s = ShipState::new(Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, &spec);
    s.vel.linear = v;
    s.burn = Some(Burn::plot(DVec3::ZERO, v, DVec3::NEG_Z * 2.0e7, v, &spec, s.fuel, &[]).unwrap());
    let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
    let env = Env { rest: v, ..Env::default() };
    for _ in 0..600 {
        let before = s.pose.pos;
        step(&mut s, &go, &env, &spec, TICK_DT);
        if s.burn.unwrap().elapsed.is_some_and(|t| t < 1.0) {
            assert!((s.pose.pos - before - v * TICK_DT).length() < 60.0, "{}", s.pose.pos - before - v * TICK_DT);
        }
    }
    assert!(s.burn.unwrap().elapsed.is_some());

    // Both ends moving sideways bends the path away from the straight line, into this moon. The plot has to see that.
    let bend = Burn::plot(DVec3::ZERO, v, DVec3::NEG_Z * 2.0e7, -v, &spec, 1e5, &[]).unwrap().at(60.0).0;
    let moon = burn::Obstacle { pos: bend, radius: 3.0e5 };
    let round = Burn::plot(DVec3::ZERO, v, DVec3::NEG_Z * 2.0e7, -v, &spec, 1e5, &[moon]).unwrap();
    assert!((0..=2000).all(|i| round.at(round.duration * f64::from(i) / 2000.0).0.distance(moon.pos) > moon.radius), "goes round it");

    let mut s = ShipState::new(Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, &spec);
    s.burn = Some(Burn::plot(DVec3::ZERO, DVec3::ZERO, DVec3::NEG_Z * 2.0e7, DVec3::ZERO, &spec, s.fuel, &[]).unwrap());
    s.pose.pos.x += burn::STRAY * 1.1;
    step(&mut s, &go, &Env::default(), &spec, TICK_DT);
    assert!(s.burn.is_none(), "wandered off, must plot again");
}

#[test]
fn level_flight_follows_the_ground_round() {
    let spec = ShipSpec::tern();
    let mut s = above(&spec, 1500.0, 150.0, 0.0);
    run(&mut s, &spec, oru, 300.0, |_, _| PilotInput { assists: Assists { cruise: true, ..Assists::default() }, ..air() });
    assert!((height(&s) - 1500.0).abs() < 400.0, "{}", height(&s));

    // In orbit the drift assist leaves the orbit alone.
    let speed = (6.0 * RADIUS * RADIUS / (RADIUS + 120_000.0)).sqrt();
    let mut s = above(&spec, 120_000.0, speed, 0.0);
    s.visible.mode = FlightMode::Work;
    run(&mut s, &spec, oru, 600.0, |_, _| PilotInput::default());
    println!("orbit: height {:.0}, used {:.0} kg", height(&s), spec.fuel_capacity - s.fuel);
    assert!((height(&s) - 120_000.0).abs() < 20_000.0, "{}", height(&s));
}

#[test]
fn hitting_the_ground_fast_hurts_and_does_not_bounce() {
    let spec = ShipSpec::tern();
    let mut s = above(&spec, 10.0, 120.0, -3.0);
    run(&mut s, &spec, oru, 60.0, |_, _| PilotInput { assists: no_help(), ..air() });
    assert!(s.hull < 0.7, "belly slide: {}", s.hull);
    let mut s = above(&spec, 100.0, 0.0, -150.0);
    s.faults.engines_dead = true;
    let mut peak: f64 = 0.0;
    run(&mut s, &spec, oru, 15.0, |s, t| {
        if t > 1.5 {
            peak = peak.max(height(s));
        }
        air()
    });
    assert!(s.hull == 0.0 && peak < 25.0, "bounced to {peak}");
}

#[test]
fn a_refused_mode_change_does_not_shorten_the_next() {
    let spec = ShipSpec::tern();
    let mut s = ShipState::new(Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, &spec);
    s.faults.panels_lost = true;
    run(&mut s, &spec, space, 10.0, |_, _| PilotInput { mode: FlightMode::Travel, ..Default::default() });
    assert_eq!(s.visible.mode, FlightMode::Work);
    run(&mut s, &spec, space, 1.0, |_, _| air());
    assert_eq!(s.visible.mode, FlightMode::Work);
    run(&mut s, &spec, space, 5.0, |_, _| air());
    assert_eq!(s.visible.mode, FlightMode::Air);
}

#[test]
fn small_thrusters_do_not_carry_the_ship_in_air_mode() {
    // Strong thrusters once held a ship up for nothing, so it never settled on its legs.
    let mut spec = ShipSpec::tern();
    spec.thrusters.push *= 4.0;
    let mut s = above(&spec, 50.0, 0.0, 0.0);
    s.visible.gear = 1.0;
    run(&mut s, &spec, oru, 3.0, |_, _| PilotInput { gear_down: true, ..air() });
    assert!(climb(&s) < -10.0, "held up at {} m", height(&s));
    let mut s = above(&spec, spec.standing_height(), 0.0, 0.0);
    s.visible.gear = 1.0;
    run(&mut s, &spec, oru, 3.0, |_, _| PilotInput { gear_down: true, ..air() });
    assert!(s.on_ground());
}

#[test]
fn the_landing_spot_search_sees_lone_banks() {
    // Steep blocks 80 m across, scattered over flat land, with one clear stretch.
    let near = DVec3::Y * RADIUS;
    let clear = (1200.0, -600.0);
    for seed in 0..12 {
        let blocks: Vec<(f64, f64)> = (0..60)
            .map(|i| {
                let r = |k: f64| ((i * 61 + seed * 17) as f64 * (0.618 + 0.137 * k)).fract() * 7000.0 - 3500.0;
                (r(1.0), r(2.0))
            })
            .filter(|b| (b.0 - clear.0).hypot(b.1 - clear.1) > 1300.0)
            .collect();
        let hit = |p: DVec3, room: f64| blocks.iter().any(|b| (p.x - b.0).abs() < 40.0 + room && (p.z - b.1).abs() < 40.0 + room);
        let pad = auto::smoothest(near, 2_000.0, |p| if hit(p, 0.0) { 60.0 } else { 0.0 });
        assert!(!hit(pad.pos, 600.0), "seed {seed}: a bank stands near {}", pad.pos);
    }
}
