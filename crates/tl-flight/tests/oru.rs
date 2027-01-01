//! Flights over the real world: Oru's land, air and wind, and Vantry in its canyon.
mod common;
use common::air;
use glam::{DQuat, DVec3};
use tl_core::{ship::*, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{state::level, *};
use tl_world::{body, Environment, World};

/// Vantry's pad, in Oru's frame, with its real clearance.
fn vantry(world: &World) -> LandingTarget {
    let site = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::ZERO, rot: DQuat::IDENTITY };
    let (p, _) = world.change_frame(&site, &Velocity::default(), FrameId::Body(body::ORU), Tick(0)).unwrap();
    let mut pad = LandingTarget::open(p.pos, p.up(), p.forward());
    let level = p.pos.length();
    pad.clearance = auto::clearance(&pad, |at| 200_000.0 + world.height(body::ORU, at.normalize()) - level);
    pad
}

struct Flight {
    ship: ShipState,
    seconds: f64,
    /// Least room under the ship before it is over the pad.
    room: f64,
    /// Hardest push felt before touching down, in g, and the hottest the skin got.
    hardest: f64,
    hottest: f32,
    stalled: bool,
}

fn fly(world: &World, mut s: ShipState, spec: &ShipSpec, start: u64, limit: f64) -> Flight {
    let pad = s.landing.unwrap();
    let mut input = air();
    input.assists.autoland = true;
    let (mut t, mut room, mut hardest, mut hottest) = (0.0, f64::INFINITY, 0.0f64, 0.0f32);
    let mut stalled = false;
    let mut tick = Tick(start);
    while t < limit && !(s.vel.linear.length() < 0.05 && s.telemetry.feet_down > 1) {
        let mut env = world.sample(&s.pose, tick);
        let altitude = s.pose.pos.length() - 200_000.0;
        if altitude < 5_000.0 {
            if let Some((h, normal)) = world.surface(body::ORU, s.pose.pos) {
                env.ground = Some(Ground { height: altitude - h, normal });
                if s.pose.pos.distance(pad.pos) > 400.0 {
                    room = room.min(altitude - h);
                }
            }
        }
        // The pad is a deck built out over the drop, so it stands in for the land below it.
        let off = s.pose.pos - pad.pos;
        if off.reject_from_normalized(pad.up).length() < 35.0 && off.dot(pad.up) > 0.0 {
            env.ground = Some(Ground { height: off.dot(pad.up), normal: pad.up });
        }
        step(&mut s, &input, &env, spec, TICK_DT);
        t += TICK_DT;
        stalled |= s.telemetry.warnings.stall;
        hottest = hottest.max(s.visible.skin_temp);
        if !s.on_ground() {
            hardest = hardest.max(s.telemetry.felt_g.length());
        }
        tick.0 += 1;
        if std::env::var("TRACE").is_ok() && tick.0.is_multiple_of(300) {
            let away = s.pose.pos.distance(pad.pos);
            eprintln!("{t:5.0} h {altitude:8.0} room {:7.0} away {away:8.0} v {:6.1} T {:5.0} hull {:.2} wind {:.0} fuel {:.0} nose {:.2} g {:.1}", env.ground.map_or(-1.0, |g| g.height), s.vel.linear.length(), s.visible.skin_temp, s.hull, env.wind.length(), s.fuel, s.pose.forward().dot(s.pose.pos.normalize()), s.telemetry.felt_g.length());
        }
        if s.hull <= 0.0 {
            break;
        }
    }
    Flight { ship: s, seconds: t, room, hardest, hottest, stalled }
}

/// A Tern somewhere round the pad: compass angle, distance over the ground, height, speed towards it.
fn start(pad: &LandingTarget, spec: &ShipSpec, angle: f64, range: f64, height: f64, speed: f64) -> ShipState {
    let ahead = DQuat::from_axis_angle(pad.up, angle) * pad.heading.reject_from_normalized(pad.up).normalize();
    let turn = range / pad.pos.length();
    let up = pad.up * turn.cos() + ahead * turn.sin();
    let rot = level(pad.pos - up * 200_000.0, up);
    let mut s = ShipState::new(Pose { frame: FrameId::Body(body::ORU), pos: up * (200_000.0 + height), rot }, spec);
    s.vel.linear = s.pose.forward() * speed;
    s.visible.mode = FlightMode::Air;
    s.visible.gear = 0.0;
    s.landing = Some(*pad);
    s
}

#[test]
fn autoland_reaches_vantry_from_every_side() {
    let (world, spec) = (World::tamber(), ShipSpec::tern());
    let pad = vantry(&world);
    println!("clearance {:.0} m", pad.clearance);
    for i in 0..8 {
        let (range, height, speed) = if i % 2 == 0 { (150_000.0, 80_000.0, 600.0) } else { (30_000.0, 6_000.0, 200.0) };
        let mut s = start(&pad, &spec, i as f64 * std::f64::consts::TAU / 8.0, range, height, speed);
        s.cargo.mass = 2_000.0;
        let f = fly(&world, s, &spec, i * 30_000, 1500.0);
        let miss = f.ship.pose.pos.distance(auto::parked(&pad, &spec).pos);
        println!("side {i}: {:.0} s, missed by {miss:.2} m, touchdown {:.1}, hull {:.3}, least room {:.0} m, fuel {:.0}", f.seconds, f.ship.telemetry.touchdown, f.ship.hull, f.room, f.ship.fuel);
        assert!(miss < 4.0 && f.ship.hull > 0.999 && f.room > 40.0);
    }
}

/// Salt flats are smooth enough to put down on at speed. Dunes and broken ground are not: about half
/// of the glides that end there lose their legs or worse, so pilots must pick their spot.
/// Not every salt flat is flat all over either, so the search looks 4 km round.
#[test]
fn dead_engine_glides_end_well_on_a_salt_flat() {
    let (world, spec) = (World::tamber(), ShipSpec::tern());
    let oru = world.body(body::ORU).unwrap();
    let land = |at: DVec3| world.height(body::ORU, at.normalize());
    let salt = |at: DVec3| tl_world::ground::land(oru.ground.unwrap(), oru.radius, at.normalize(), 10.0).1.salt;
    let flats = (0..4000)
        .map(|i| tl_world::ground::direction(-70.0 + 0.035 * i as f64, 137.5 * i as f64))
        .filter(|d| {
            let (a, b) = tl_world::ground::compass(*d);
            [a, -a, b, -b, DVec3::ZERO].iter().all(|o| salt(*d + *o * 0.01) > 0.99)
        })
        .take(4);
    let mut tried = 0;
    for (i, dir) in flats.enumerate() {
        let pad = auto::smoothest(dir * (oru.radius + land(dir)), 4_000.0, land);
        let level = land(pad.pos);
        let side = pad.heading.cross(pad.up);
        let bank = (-20..=20).flat_map(|a| (-20..=20).map(move |b| (a as f64 * 50.0, b as f64 * 50.0)));
        println!("flat {i}: tallest thing within a kilometre {:.0} m", bank.map(|(a, b)| land(pad.pos + pad.heading * a + side * b) - level).fold(0.0, f64::max));
        let mut s = start(&pad, &spec, i as f64 * 1.7, 25_000.0, 10_000.0 + land(dir), 150.0);
        s.faults.engines_dead = true;
        let f = fly(&world, s, &spec, i as u64 * 9_000, 1500.0);
        let away = f.ship.pose.pos.distance(pad.pos);
        println!("flat {i}: {:.0} s, {away:.0} m from the mark, touchdown {:.1}, hull {:.2}", f.seconds, f.ship.telemetry.touchdown, f.ship.hull);
        assert!(f.ship.hull > 0.95 && !f.ship.faults.gear_lost && away < 2_000.0);
        tried += 1;
    }
    assert_eq!(tried, 4, "not enough salt flats found");
}

#[test]
fn from_the_end_of_a_burn_to_the_pad_is_quick() {
    let world = World::tamber();
    let pad = vantry(&world);
    let spec = ShipSpec::tern();
    // Where the burn from the ring lets go: high above the town, or to one side of it.
    for (range, limit) in [(0.0, 200.0), (30_000.0, 300.0), (80_000.0, 380.0)] {
        let f = fly(&world, start(&pad, &spec, 0.6, range, 94_000.0, 0.0), &spec, 0, 1500.0);
        let miss = f.ship.pose.pos.distance(pad.pos);
        println!("{range}: {:.0} s, miss {miss:.1}, fuel {:.0}, {:.1} g, {:.0} K", f.seconds, f.ship.fuel, f.hardest, f.hottest);
        assert!(f.seconds < limit && miss < 4.0 && f.ship.hull > 0.999);
        assert!(f.hardest < 4.0, "{} g", f.hardest);
        assert!(!f.stalled, "a stall warning on the way down");
    }
}

#[test]
fn from_where_the_wick_lets_go_to_the_pad() {
    let (world, spec) = (World::tamber(), ShipSpec::tern());
    let pad = vantry(&world);
    for (range, limit) in [(0.0, 400.0), (200_000.0, 700.0), (600_000.0, 1400.0)] {
        let f = fly(&world, start(&pad, &spec, 0.6, range, 191_000.0, 0.0), &spec, 0, 3000.0);
        let miss = f.ship.pose.pos.distance(pad.pos);
        println!("{range}: {:.0} s, miss {miss:.1}, fuel {:.0}, {:.1} g, {:.0} K, hull {:.2}", f.seconds, f.ship.fuel, f.hardest, f.hottest, f.ship.hull);
        assert!(f.seconds < limit && miss < 4.0 && f.ship.hull > 0.999);
    }
}

/// A Tern that came to a stop above its pad with a twentieth of a tank used to leave it for a glide.
#[test]
fn the_last_of_the_tank_goes_into_landing_when_over_the_pad() {
    let (world, spec) = (World::tamber(), ShipSpec::tern());
    let pad = vantry(&world);
    for (up, fuel) in [(1_400.0, 1_200.0), (1_000.0, 1_200.0), (94_000.0, 6_000.0)] {
        let mut s = start(&pad, &spec, 0.6, 5.0, up - 190.0, 0.0);
        s.fuel = fuel;
        let f = fly(&world, s, &spec, 0, 1500.0);
        let miss = f.ship.pose.pos.distance(pad.pos);
        println!("from {up} m with {fuel} kg: {:.0} s, miss {miss:.1}, fuel {:.0}, hull {:.2}", f.seconds, f.ship.fuel, f.ship.hull);
        assert!(miss < 4.0 && f.ship.hull > 0.999);
    }
}

/// Issue #113: three quarters of a tank went between the end of a burn and the pad.
#[test]
fn landing_from_above_the_pad_leaves_most_of_the_tank() {
    let (world, spec) = (World::tamber(), ShipSpec::tern());
    let pad = vantry(&world);
    let used = |up: f64| {
        let f = fly(&world, start(&pad, &spec, 0.6, 0.0, up - 190.0, 0.0), &spec, 0, 1500.0);
        (spec.fuel_capacity - f.ship.fuel) / spec.fuel_capacity
    };
    let (all, last) = (used(92_000.0), used(1_400.0));
    println!("from space {all:.3} of a tank, from 1400 m {last:.3}");
    assert!(all < 0.27 && last < 0.07);
}
