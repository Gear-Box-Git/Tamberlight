//! The Wick drive, alone and across the real Tamber system. FLT-019.
use glam::{DQuat, DVec3};
use tl_core::{ship::*, FrameId, Pose, Tick, TICK_DT};
use tl_flight::{
    burn::{self, Obstacle},
    wick::{self, *},
    Env, ShipSpec, ShipState,
};
use tl_world::{body, Environment, World};

const TO: DVec3 = DVec3::new(0.0, 0.0, -2.0e7);

fn load(file: &str) -> ShipSpec {
    let path = format!("{}/../../data/ships/{file}.ron", env!("CARGO_MANIFEST_DIR"));
    ShipSpec::from_ron(&std::fs::read_to_string(&path).unwrap_or_else(|e| panic!("{path}: {e}"))).unwrap()
}

/// A ship holding still in open space, full of fuel and glass, with a crossing plotted.
fn ready(spec: &ShipSpec, drive: &WickSpec, from: DVec3, to: DVec3) -> (Wick, ShipState) {
    let mut s = ShipState::new(Pose { frame: FrameId::System, pos: from, rot: DQuat::from_rotation_y(0.5) }, spec);
    s.visible.gear = 0.0;
    s.cargo.mass = spec.cargo_capacity;
    let mut w = Wick::full(drive);
    w.crossing = Some(Crossing::plot(from, to, s.mass(spec), drive, w.glass, &[]).unwrap());
    (w, s)
}

fn go() -> PilotInput {
    PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() }
}

/// Runs until something happens. Returns it and the seconds taken.
fn until_event(w: &mut Wick, s: &mut ShipState, spec: &ShipSpec, drive: &WickSpec, limit: f64, mut each: impl FnMut(f64, &mut ShipState) -> (PilotInput, Option<Hold>, Env)) -> (Option<Event>, f64) {
    let mut t = 0.0;
    while t < limit {
        let (input, hold, env) = each(t, s);
        t += TICK_DT;
        if let Some(e) = wick::step(w, s, &input, hold, &env, spec, drive, TICK_DT) {
            return (Some(e), t);
        }
    }
    (None, t)
}

fn tern() -> (ShipSpec, WickSpec) {
    (ShipSpec::tern(), fits()["tern"])
}

#[test]
fn it_warms_then_is_there() {
    let (spec, drive) = tern();
    let (mut w, mut s) = ready(&spec, &drive, DVec3::ZERO, TO);
    s.vel.linear = DVec3::new(20.0, 0.0, 0.0);
    let mut coast = go();
    coast.assists.hold_velocity = false;
    let need = w.crossing.unwrap().glass;
    let fuel = s.fuel;
    let (e, t) = until_event(&mut w, &mut s, &spec, &drive, 200.0, |_, _| (coast, None, Env::default()));
    let Some(Event::Crossed(ember)) = e else { panic!("{e:?} after {t}") };
    println!("Tern: {t:.0} s with lining up, {need:.1} kg of glass, {:.0} kg of fuel", fuel - s.fuel);
    assert_eq!(s.pose.pos, TO);
    assert!(ember.to == TO && ember.at.length() < 5_000.0);
    assert!((s.vel.linear - DVec3::new(20.0, 0.0, 0.0)).length() < 1e-6, "it keeps its own speed");
    assert!((drive.glass - w.glass - need).abs() < 1e-6);
    assert!(fuel - s.fuel < 100.0, "it must not drink ordinary fuel");
    assert!((t - 60.0).abs() < 0.5, "a minute in all, not {t}");

    // Dark: no engines, whatever the pilot does.
    let v = s.vel.linear;
    for _ in 0..(DARK_SECONDS / TICK_DT) as u32 - 1 {
        wick::step(&mut w, &mut s, &PilotInput { throttle: 1.0, ..Default::default() }, None, &Env::default(), &spec, &drive, TICK_DT);
    }
    assert!(w.dark > 0.0 && s.vel.linear == v);
    for _ in 0..60 {
        wick::step(&mut w, &mut s, &PilotInput { throttle: 1.0, ..Default::default() }, None, &Env::default(), &spec, &drive, TICK_DT);
    }
    assert!(s.vel.linear.distance(v) > 1.0);

    // Not again straight away.
    w.crossing = Some(Crossing::plot(s.pose.pos, DVec3::ZERO, s.mass(&spec), &drive, w.glass, &[]).unwrap());
    let glass = w.glass;
    let (e, _) = until_event(&mut w, &mut s, &spec, &drive, 40.0, |_, _| (coast, None, Env::default()));
    assert!(e.is_none() && w.glass == glass);
}

#[test]
fn anything_wrong_puts_it_out_and_the_glass_is_lost() {
    let (spec, drive) = tern();
    type Break = fn(&mut ShipState, &mut PilotInput, &mut Option<Hold>, &mut Env);
    let cases: [(&str, Option<Trouble>, Break); 13] = [
        ("let go", None, |_, i, _, _| i.throttle = 0.0),
        ("steered away", None, |_, i, _, _| i.rotate = DVec3::Y),
        ("left travel mode", None, |_, i, _, _| i.mode = FlightMode::Work),
        ("hit", Some(Trouble::Held(Hold::Fight)), |_, _, h, _| *h = fight_hold(Some(0.0))),
        ("net", Some(Trouble::Held(Hold::Net)), |_, _, h, _| *h = Some(Hold::Net)),
        ("tether", Some(Trouble::Held(Hold::Tether)), |_, _, h, _| *h = Some(Hold::Tether)),
        ("drive damaged", Some(Trouble::Broken), |s, _, _, _| s.condition.drive_ready = false),
        ("engines dead", Some(Trouble::Broken), |s, _, _, _| s.faults.engines_dead = true),
        ("pull", Some(Trouble::TooDeep), |_, _, _, e| e.gravity = DVec3::Y * -3.0),
        ("air", Some(Trouble::TooDeep), |_, _, _, e| e.air_density = 1e-9),
        ("pushed", Some(Trouble::TooFast), |s, _, _, _| s.vel.linear.x = 400.0),
        ("dragged off", Some(Trouble::Strayed), |s, _, _, _| s.pose.pos.z = 50_000.0),
        ("loaded cargo", Some(Trouble::TooHeavy), |s, _, _, _| s.cargo.mass += 10_000.0),
    ];
    for (name, why, fault) in cases {
        let (mut w, mut s) = ready(&spec, &drive, DVec3::ZERO, TO);
        let (e, t) = until_event(&mut w, &mut s, &spec, &drive, 300.0, |t, s| {
            let (mut input, mut hold, mut env) = (go(), None, Env::default());
            if t > 45.0 {
                fault(s, &mut input, &mut hold, &mut env);
            }
            (input, hold, env)
        });
        assert_eq!(e, Some(Event::Snuffed(why)), "{name} after {t}");
        assert!(t < 50.0 && w.crossing.is_none() && s.pose.pos.length() < 60_000.0, "{name}");
        assert!(w.glass < drive.glass - 1.0, "{name} gave the glass back");
    }
}

#[test]
fn nobody_leaves_a_fight_with_it() {
    let spec = load("relay");
    let drive = fits()["relay"]; // The quickest.
    let (mut w, mut s) = ready(&spec, &drive, DVec3::ZERO, TO);
    let (e, t) = until_event(&mut w, &mut s, &spec, &drive, 400.0, |t, _| (go(), fight_hold(Some(t)), Env::default()));
    assert!(matches!(e, Some(Event::Crossed(_))) && t >= FIGHT_SECONDS + drive.warm - 0.1, "{e:?} at {t}");
    // One hit every minute holds it for good, and it wastes no glass before it is free.
    let (mut w, mut s) = ready(&spec, &drive, DVec3::ZERO, TO);
    let (e, _) = until_event(&mut w, &mut s, &spec, &drive, 900.0, |t, _| (go(), fight_hold(Some(t % 60.0)), Env::default()));
    assert!(e.is_none() && w.glass == drive.glass);
    assert!(Ember::seconds(true) > Ember::seconds(false));
}

#[test]
fn only_big_enough_ships_carry_one() {
    let fits = fits();
    assert!(fits.values().any(|f| f.fit == Fit::Stock) && fits["tern"].fit == Fit::Extra);
    for (file, f) in &fits {
        let s = load(file);
        assert!(s.size.x >= 28.0, "{file}");
        let full = s.dry_mass + s.fuel_capacity + s.cargo_capacity;
        let trips = f.glass / f.cost(full, 2.0e7);
        println!("{file}: {:.0} kg a crossing, {trips:.1} crossings", f.cost(full, 2.0e7));
        assert!((2.8..5.5).contains(&trips), "{file} {trips}");
        // The ship must not wander out of its plot while it warms.
        assert!(f.warm * MAX_SPEED <= burn::STRAY && f.warm >= 30.0, "{file}");
        assert!(f.glass < full * 0.01, "{file}");
    }
}

fn wells(world: &World) -> Vec<(u16, Obstacle)> {
    let gravity = |id: u16, r: f64, up: f64| {
        let pose = Pose { frame: FrameId::Body(id), pos: DVec3::Y * (r + up), rot: DQuat::IDENTITY };
        world.sample(&pose, Tick(0)).gravity.length()
    };
    world
        .bodies()
        .iter()
        .filter(|b| b.gravity.is_some() || b.id == body::TAMBER)
        .map(|b| {
            let r = well(b.radius, b.air.map_or(0.0, |a| a.top), |up| gravity(b.id, b.radius, up));
            (b.id, Obstacle { pos: world.body_pose(b.id, Tick(0)).pos, radius: r })
        })
        .collect()
}

#[test]
fn every_ship_reaches_every_moon_and_can_leave_again() {
    let world = World::tamber();
    let wells = wells(&world);
    let all: Vec<Obstacle> = wells.iter().map(|w| w.1).collect();
    let near = |id: u16, from: DVec3, roll: f64| match wells.iter().find(|w| w.0 == id) {
        Some((_, o)) => arrival(o.pos, o.radius, from, None, [roll, -roll]),
        None => arrival(world.body_pose(id, Tick(0)).pos, 40_000.0, from, None, [roll, -roll]),
    };
    let places = [body::CORRIN, body::ORU, body::SILL, body::HALE, body::ONDRA];
    for (id, o) in &wells {
        let b = world.body(*id).unwrap();
        println!("{}: arrive {:.0} km up", b.name, (o.radius + 1000.0 - b.radius) / 1000.0);
    }
    let fits = fits();
    let (mut direct, mut blocked) = (0, 0);
    for a in places {
        for b in places {
            if a == b {
                continue;
            }
            let from = near(a, world.body_pose(b, Tick(0)).pos, 1.0);
            let to = near(b, from, -1.0);
            for (file, drive) in &fits {
                let spec = load(file);
                let full = spec.dry_mass + spec.fuel_capacity + spec.cargo_capacity;
                match Crossing::plot(from, to, full, drive, drive.glass, &all) {
                    Ok(_) => direct += 1,
                    Err(PlotError::Blocked(i)) => {
                        assert_eq!(wells[i].0, body::ONDRA, "{a} to {b}");
                        blocked += 1;
                    }
                    Err(e) => panic!("{file} {a} to {b}: {e:?}"),
                }
            }
            // Where it comes out, nothing but the rest stops the next crossing.
            let pose = Pose { frame: FrameId::System, pos: to, rot: DQuat::IDENTITY };
            let env = world.sample(&pose, Tick(0));
            let s = ShipState::new(pose, &ShipSpec::tern());
            assert_eq!(Wick::full(&fits["tern"]).trouble(&s, &env, &ShipSpec::tern(), None), None, "at {b}: {env:?}");
            // Worth the glass: quicker than burning the same way.
            let burn = burn::duration(from.distance(to), 1.0);
            assert!(fits["tern"].warm + DARK_SECONDS < burn * 0.6, "{a} to {b}: burn {burn}");
        }
    }
    println!("{direct} direct, {blocked} blocked by Ondra");
    assert!(direct > blocked * 4);
}

#[test]
fn a_tern_crosses_from_the_ring_to_oru_for_real() {
    let world = World::tamber();
    let (spec, drive) = tern();
    let all: Vec<_> = wells(&world);
    let oru = all.iter().find(|w| w.0 == body::ORU).unwrap().1;
    let from = arrival(world.body_pose(body::CORRIN, Tick(0)).pos, 20_000.0, oru.pos, None, [0.0, 0.0]);
    let to = arrival(oru.pos, oru.radius, from, None, [0.3, -0.8]);
    let (mut w, mut s) = ready(&spec, &drive, from, to);
    let obstacles: Vec<_> = all.iter().map(|w| w.1).collect();
    w.crossing = Some(Crossing::plot(from, to, s.mass(&spec), &drive, w.glass, &obstacles).unwrap());
    let (e, t) = until_event(&mut w, &mut s, &spec, &drive, 300.0, |_, s| (go(), None, world.sample(&s.pose, Tick(0))));
    assert!(matches!(e, Some(Event::Crossed(_))), "{e:?}");
    println!("Ring to Oru: {t:.0} s, out {:.0} km up", (s.pose.pos.distance(oru.pos) - 200_000.0) / 1000.0);
    // It falls a little while dark, then holds.
    let (e, _) = until_event(&mut w, &mut s, &spec, &drive, 60.0, |_, s| (PilotInput::default(), None, world.sample(&s.pose, Tick(0))));
    assert!(e.is_none() && s.hull == 1.0 && s.pose.pos.distance(to) < 2_000.0, "{}", s.pose.pos.distance(to));
}

#[test]
fn plots_are_refused_when_they_must_be() {
    let (_, d) = tern();
    let plot = |to: DVec3, glass: f64, wells: &[Obstacle]| Crossing::plot(DVec3::ZERO, to, 9.0e4, &d, glass, wells);
    assert_eq!(plot(DVec3::X * 9.0e5, 90.0, &[]), Err(PlotError::TooClose));
    assert_eq!(plot(DVec3::X * f64::NAN, 90.0, &[]), Err(PlotError::TooClose));
    assert_eq!(plot(DVec3::X * f64::INFINITY, 90.0, &[]), Err(PlotError::TooClose));
    assert_eq!(plot(TO, 3.0, &[]), Err(PlotError::NotEnoughGlass));
    let far = Obstacle { pos: DVec3::X * 1e7, radius: 1e6 };
    let ahead = Obstacle { pos: TO * 0.5, radius: 1e6 };
    assert_eq!(plot(TO, 90.0, &[far, ahead]), Err(PlotError::Blocked(1)));
    // Low over a moon: away from it is fine, through it is not.
    let under = |pos: DVec3| [Obstacle { pos, radius: 3e5 }];
    assert!(plot(TO, 90.0, &under(DVec3::Z * 2.5e5)).is_ok());
    assert_eq!(plot(TO, 90.0, &under(DVec3::Z * -2.5e5)), Err(PlotError::Blocked(0)));
}

#[test]
fn a_ship_that_is_not_crossing_flies_as_it_always_did() {
    let (spec, drive) = tern();
    let (_, start) = ready(&spec, &drive, DVec3::ZERO, TO);
    let (mut a, mut b, mut w) = (start.clone(), start, Wick::full(&drive));
    for i in 0..600 {
        let input = PilotInput { throttle: (i as f64 * 0.01).fract(), rotate: DVec3::new(0.2, -0.1, 0.3), ..Default::default() };
        tl_flight::step(&mut a, &input, &Env::default(), &spec, TICK_DT);
        assert!(wick::step(&mut w, &mut b, &input, Some(Hold::Fight), &Env::default(), &spec, &drive, TICK_DT).is_none());
    }
    assert_eq!(a, b);
}

#[test]
fn a_stumble_does_not_cost_the_crossing_but_letting_go_does() {
    let (spec, drive) = tern();
    for (gap, crosses) in [(0.5, true), (2.0, false)] {
        let (mut w, mut s) = ready(&spec, &drive, DVec3::ZERO, DVec3::NEG_Z * 5.0e7);
        let env = Env::default();
        // Half a second without the pilot, every ten.
        let (e, t) = until_event(&mut w, &mut s, &spec, &drive, 200.0, |t, _| {
            let held = t % 10.0 >= gap || t < 9.0;
            (PilotInput { throttle: if held { 1.0 } else { 0.0 }, ..go() }, None, env)
        });
        assert_eq!(matches!(e, Some(Event::Crossed(_))), crosses, "{gap}: {e:?} after {t}");
    }
}

// Stephen, 31 December 2026: sixty seconds, lining up included.
#[test]
fn every_ship_takes_a_minute_whichever_way_it_faced() {
    for (file, drive) in fits() {
        let spec = load(&file);
        let (mut w, mut s) = ready(&spec, &drive, DVec3::ZERO, TO);
        s.pose.rot = DQuat::from_axis_angle(DVec3::new(0.6, 0.8, 0.0), 3.1);
        s.visible.panels = 0.0;
        s.visible.mode = FlightMode::Work;
        let input = PilotInput { panels_open: true, ..go() };
        let (e, t) = until_event(&mut w, &mut s, &spec, &drive, 300.0, |_, _| (input, None, Env::default()));
        assert!(matches!(e, Some(Event::Crossed(_))) && t < 60.5, "{file}: {e:?} after {t}");
        assert!(drive.rest < 90.0, "{file} only moves the wait");
    }
}

#[test]
fn a_ship_that_is_too_fast_slows_itself_and_then_goes() {
    let (spec, drive) = tern();
    for v in [DVec3::NEG_Z * 450.0, DVec3::new(300.0, 200.0, 100.0)] {
        let (mut w, mut s) = ready(&spec, &drive, DVec3::ZERO, TO);
        s.vel.linear = v;
        let (e, t) = until_event(&mut w, &mut s, &spec, &drive, 200.0, |_, _| (go(), None, Env::default()));
        println!("{v}: {t:.0} s");
        assert!(matches!(e, Some(Event::Crossed(_))) && t < 60.0 + 35.0, "{e:?} after {t}");
    }
}

#[test]
fn a_ship_comes_out_over_the_town_or_as_near_as_it_can_see() {
    let (moon, from) = (DVec3::new(1.0e7, 0.0, 0.0), DVec3::ZERO);
    let well = Obstacle { pos: moon, radius: 390_000.0 };
    for degrees in (0..=180).step_by(10) {
        let a = f64::from(degrees).to_radians();
        let town = moon + DVec3::new(-a.cos(), a.sin(), 0.0) * 200_000.0;
        for scatter in [[0.0, 0.0], [1.0, 1.0], [-1.0, 1.0], [1.0, -1.0]] {
            let end = arrival(moon, well.radius, from, Some(town), scatter);
            let round = (end - moon).angle_between(town - moon);
            assert!(round < (a - 1.3).max(0.0) + 0.1, "{degrees}: {round}");
            Crossing::plot(from, end, 60_000.0, &tern().1, f64::INFINITY, &[well]).expect("a clear line");
        }
    }
}
