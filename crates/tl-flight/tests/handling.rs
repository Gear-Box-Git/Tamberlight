//! How weight, balance, damage and each moon's air change the way ships fly. These are measurements:
//! nothing here says how it feels.

mod common;
use common::*;
use glam::{DQuat, DVec3};
use tl_core::{ship::*, FrameId, Pose, Tick, TICK_DT};
use tl_flight::*;
use tl_world::{body, World};

const VTOL: [&str; 9] = ["pick", "drudge", "slow_lorry", "mastiff", "patience", "gannet", "nocturne", "stray", "commons"];
const MOONS: [(u16, &str); 3] = [(body::ORU, "Oru"), (body::SILL, "Sill"), (body::HALE, "Hale")];

fn load(file: &str) -> ShipSpec {
    let path = format!("{}/../../data/ships/{file}.ron", env!("CARGO_MANIFEST_DIR"));
    ShipSpec::from_ron(&std::fs::read_to_string(path).unwrap()).unwrap()
}

/// A moon with its real weight and air and no wind, its ground a smooth ball.
struct Moon {
    world: World,
    id: u16,
    radius: f64,
}

impl Moon {
    fn new(id: u16) -> Self {
        let world = World::tamber();
        let radius = world.body(id).unwrap().radius;
        Self { world, id, radius }
    }

    fn env(&self, s: &ShipState) -> Env {
        let height = self.height(s);
        let ground = (height < 5000.0).then(|| Ground { height, normal: s.pose.pos.normalize() });
        Env { ground, ..self.world.calm(&s.pose, Tick(0)) }
    }

    fn height(&self, s: &ShipState) -> f64 {
        s.pose.pos.length() - self.radius
    }

    fn above(&self, spec: &ShipSpec, height: f64, speed: f64) -> ShipState {
        let mut s = above(spec, 0.0, speed, 0.0);
        s.pose = Pose { frame: FrameId::Body(self.id), pos: DVec3::Y * (self.radius + height), rot: DQuat::IDENTITY };
        s
    }

    fn fly(&self, s: &mut ShipState, spec: &ShipSpec, seconds: f64, mut pilot: impl FnMut(&ShipState) -> PilotInput) {
        for _ in 0..(seconds / TICK_DT).round() as u32 {
            let input = pilot(s);
            let env = self.env(s);
            step(s, &input, &env, spec, TICK_DT);
        }
    }

    /// Slowest speed at which the wings hold the ship level, by letting her slow down until she sinks.
    fn stall(&self, spec: &ShipSpec) -> f64 {
        let mut s = self.above(spec, 1000.0, 300.0);
        for _ in 0..(400.0 / TICK_DT) as u32 {
            self.fly(&mut s, spec, TICK_DT, |s| {
                let sink = -s.vel.linear.dot(s.pose.pos.normalize());
                PilotInput { rotate: DVec3::X * (sink * 0.05).clamp(-0.3, 0.3), ..air() }
            });
            if s.vel.linear.dot(s.pose.pos.normalize()) < -4.0 {
                return s.telemetry.airspeed;
            }
        }
        panic!("never sank");
    }
}

// FLT-014
#[test]
fn three_airs_stall_the_same_tern_at_three_speeds() {
    let spec = ShipSpec::tern();
    let [oru, sill, hale] = MOONS.map(|(id, _)| Moon::new(id).stall(&spec));
    println!("stalls at {oru:.0} on Oru, {sill:.0} on Sill, {hale:.0} on Hale");
    assert!(sill > oru * 1.15 && hale > sill * 2.0, "{oru} {sill} {hale}");
}

// FLT-014
#[test]
fn hale_can_only_be_landed_on_with_the_lift_engines() {
    let spec = ShipSpec::tern();
    let down = |id: u16, lift: bool| {
        let moon = Moon::new(id);
        let mut s = moon.above(&spec, 2000.0, 150.0);
        // Without lift engines "Land for me" glides in on the wings.
        s.condition.lift = if lift { 1.0 } else { 0.0 };
        if !lift {
            s.faults.engines_dead = true;
        }
        let turn = 8000.0 / moon.radius;
        let up = DVec3::new(0.0, turn.cos(), -turn.sin());
        s.landing = Some(LandingTarget::open(up * moon.radius, up, state::level(DVec3::NEG_Z, up) * DVec3::NEG_Z));
        let mut touch = 0.0;
        for _ in 0..600 {
            moon.fly(&mut s, &spec, 1.0, |s| {
                if touch == 0.0 && s.telemetry.feet_down > 0 {
                    touch = s.vel.linear.length();
                }
                PilotInput { assists: Assists { autoland: true, ..Assists::default() }, ..air() }
            });
            if s.hull <= 0.0 || s.on_ground() && s.vel.linear.length() < 0.1 {
                break;
            }
        }
        println!("{id} lift {lift}: touched at {touch:.0} m/s, hull {:.2}, gear lost {}", s.hull, s.faults.gear_lost);
        (touch, s.hull)
    };
    for (id, name) in MOONS {
        assert!(down(id, true).1 > 0.99, "{name}");
    }
    assert!(down(body::ORU, false).1 > 0.99);
    let (touch, hull) = down(body::HALE, false);
    assert!(touch > 120.0 || hull < 0.5, "the wings landed her on Hale at {touch} m/s, hull {hull}");
}

fn glide_to(spec: &ShipSpec, cargo: Load, from: f64, range: f64) -> (ShipState, f64, f64, f64) {
    let mut s = above(spec, from, 110.0, 0.0);
    s.faults.engines_dead = true;
    s.cargo = cargo;
    s.landing = Some(pad_ahead(range));
    let (mut touch, mut at, mut unfold) = (0.0, DVec3::ZERO, 0.0);
    for _ in 0..900 {
        run(&mut s, spec, oru, 1.0, |s, _| {
            if s.visible.gear > 0.0 && s.visible.gear < 1.0 {
                unfold += TICK_DT;
            }
            if touch == 0.0 && s.telemetry.feet_down > 0 {
                (touch, at) = (s.vel.linear.length(), s.pose.pos);
            }
            PilotInput { assists: Assists { autoland: true, ..Assists::default() }, ..air() }
        });
        if s.on_ground() && s.vel.linear.length() < 0.1 {
            break;
        }
    }
    let roll = s.pose.pos.distance(at);
    (s, touch, roll, unfold)
}

// FLT-005
#[test]
fn a_tern_with_dead_engines_glides_to_a_pad_and_lowers_her_legs_by_hand() {
    let spec = ShipSpec::tern();
    for (from, range) in [(3000.0, 9_000.0), (6000.0, 20_000.0)] {
        let (s, touch, _, unfold) = glide_to(&spec, Load::default(), from, range);
        let miss = s.pose.pos.distance(s.landing.unwrap().pos);
        println!("from {from} m and {range} m: {miss:.0} m from the pad, touched at {touch:.0} m/s, legs took {unfold:.1} s, hull {:.2}", s.hull);
        assert!(s.on_ground() && s.hull > 0.99 && miss < 600.0, "{miss} m off, hull {}", s.hull);
        assert!((unfold - spec.gear.time_by_hand).abs() < 1.0, "{unfold}");
    }
}

/// Falls from `height` with dead engines. A person presses the key for the lift engines `late` seconds after
/// the cue, and nothing else. Less than nothing: they were on all along.
fn burn_by_hand(file: &str, moon: &Moon, height: f64, late: f64) -> ShipState {
    let spec = load(file);
    let mut s = moon.above(&spec, height, 0.0);
    s.cargo.mass = spec.cargo_capacity;
    s.faults.engines_dead = true;
    let mut since: Option<f64> = None;
    for _ in 0..300 {
        moon.fly(&mut s, &spec, 1.0, |s| {
            if s.telemetry.reserve_in == Some(0.0) || since.is_some() {
                since = Some(since.unwrap_or(0.0) + TICK_DT);
            }
            let lit = late < 0.0 || since.is_some_and(|t| t > late);
            PilotInput { gear_down: true, lift_engines: lit, ..air() }
        });
        if s.hull <= 0.0 || s.telemetry.feet_down > 0 && s.vel.linear.length() < 0.1 {
            break;
        }
    }
    s
}

// FLT-005
#[test]
fn the_emergency_burn_lit_by_hand_on_the_cue_saves_every_ship_that_cannot_glide() {
    std::thread::scope(|scope| {
        for (id, name) in MOONS {
            for file in VTOL {
                scope.spawn(move || {
                    let moon = Moon::new(id);
                    for (height, late) in [(800.0, 0.4), (4500.0, 0.4), (800.0, -1.0), (4500.0, -1.0)] {
                        let s = burn_by_hand(file, &moon, height, late);
                        println!("{file}, {name}, {height}, {late}: hull {:.2}, {:.1} m/s, reserve {:.1}", s.hull, s.telemetry.touchdown, s.reserve);
                        assert!(s.hull > 0.9 && s.telemetry.feet_down > 2, "{file} on {name} from {height} m: hull {}, reserve {}", s.hull, s.reserve);
                    }
                    // Nothing lit, or far too late, and she is wrecked.
                    let s = burn_by_hand(file, &moon, 4500.0, 1000.0);
                    assert!(s.hull < 0.5, "{file} on {name} fell {} and lived", s.hull);
                });
            }
        }
    });
}

// FLT-011
#[test]
fn legs_left_out_too_fast_shake_her_harder_and_harder() {
    let spec = ShipSpec::tern();
    let shake = |speed: f64, gear: bool| {
        let mut s = above(&spec, 1000.0, speed / (1.6f64 * (-1000.0f64 / 8000.0).exp() / 1.225).sqrt(), 0.0);
        let (mut last, mut most) = (None::<f64>, 0.0f64);
        s.visible.gear = if gear { 1.0 } else { 0.0 };
        run(&mut s, &spec, oru, 2.0, |s, t| {
            let g = s.telemetry.felt_g.y;
            if let Some(l) = last.filter(|_| t > 1.0) {
                most = most.max((g - l).abs());
            }
            last = Some(g);
            PilotInput { gear_down: gear, ..air() }
        });
        most
    };
    let (slow, over, fast) = (shake(100.0, true), shake(155.0, true), shake(185.0, true));
    println!("g from one tick to the next: {slow:.3} slow, {over:.3} over, {fast:.3} far over, {:.3} folded", shake(185.0, false));
    assert!(slow < 0.02 && shake(185.0, false) < 0.02);
    assert!(over > 0.03 && fast > over * 1.5);
}

// FLT-012
#[test]
fn a_jammed_flap_rolls_every_winged_ship_until_the_stick_is_held() {
    for file in ["stoat", "stoat_crew", "fry", "conger", "shoal", "wren", "tern", "linnet", "evensong", "arc_44", "relay", "meridian", "magpie"] {
        let spec = load(file);
        let roll = |jam: f64, stick: f64| {
            let mut s = above(&spec, 2000.0, 110.0, 0.0);
            s.faults.flap_jam[0] = Some(jam);
            let mut rates = vec![];
            // Before she has rolled so far that gravity joins in.
            let long = if spec.size.x > 80.0 { 4.0 } else { 1.6 };
            run(&mut s, &spec, oru, long, |s, t| {
                if t > long / 2.0 {
                    rates.push(-s.vel.angular.dot(s.pose.forward()));
                }
                PilotInput { rotate: DVec3::Z * stick, throttle: 0.15, ..air() }
            });
            let mean = rates.iter().sum::<f64>() / rates.len() as f64;
            let steady = rates.iter().all(|r| (r - mean).abs() < 0.3 * mean.abs().max(0.02));
            (mean, steady)
        };
        let (rate, steady) = roll(0.2, 0.0);
        assert!(rate > 0.015 && steady, "{file} {rate} {steady}");
        assert!(roll(-0.2, 0.0).0 < -0.015, "{file}");
        // Some steady push of the stick, short of the end stop, keeps her level.
        let held = (1..=80).map(|i| roll(0.2, f64::from(i) * -0.01).0).min_by(|a, b| a.abs().total_cmp(&b.abs())).unwrap();
        println!("{file}: rolls {:.1} degrees a second, {:.1} with the stick held", rate.to_degrees(), held.to_degrees());
        assert!(held.abs() < rate * 0.25, "{file} {rate} {held}");
    }
}

// FLT-012
#[test]
fn lost_tiles_make_the_belly_hotter_on_the_same_way_down() {
    let spec = ShipSpec::tern();
    let hottest = |tiles_lost: f64| {
        let mut s = above(&spec, 80_000.0, 1400.0, -60.0);
        s.condition.tiles_lost = tiles_lost;
        // Belly first, as she should come in.
        s.pose.rot *= DQuat::from_rotation_x(0.5);
        s.landing = Some(pad_ahead(200_000.0));
        let mut most = 0.0f32;
        run(&mut s, &spec, oru, 120.0, |s, _| {
            most = most.max(s.visible.skin_temp);
            PilotInput { assists: Assists { autoland: true, ..Assists::default() }, ..air() }
        });
        most
    };
    let [whole, some, bare] = [0.0, 0.3, 1.0].map(hottest);
    println!("{whole:.0} K whole, {some:.0} K with 3 in 10 gone, {bare:.0} K bare");
    assert!(some > whole + 20.0 && bare > some + 40.0);
}

// FLT-013
#[test]
fn where_the_load_lies_trims_the_nose_and_only_the_computer_that_lands_makes_up_for_it() {
    for file in ["tern", "wren", "conger", "magpie", "meridian"] {
        let spec = load(file);
        let path = |at: DVec3| {
            let mut s = above(&spec, 2000.0, 120.0, 0.0);
            s.cargo = Load { mass: spec.cargo_capacity, at };
            run(&mut s, &spec, oru, 20.0, |_, _| PilotInput { assists: Assists { cruise: true, ..Assists::default() }, ..air() });
            let right = s.pose.rot * DVec3::X;
            (climb(&s), right.dot(s.pose.pos.normalize()).asin().to_degrees())
        };
        let arm = spec.size.x * 0.08;
        let [tail, middle, nose] = [DVec3::Z, DVec3::ZERO, DVec3::NEG_Z].map(|d| path(d * arm).0);
        println!("{file}: climbs {tail:.1} m/s tail-heavy, {middle:.1} level, {nose:.1} nose-heavy");
        assert!(tail > middle + 0.2 && nose < middle - 0.2, "{file}");
        let lean = path(DVec3::X).1;
        assert!(lean.abs() < 2.0, "{file} leans {lean}");
    }
}

// FLT-013
#[test]
fn a_full_hold_lands_faster_and_rolls_farther() {
    let spec = ShipSpec::tern();
    let (a, light, short, _) = glide_to(&spec, Load::default(), 3000.0, 9000.0);
    let (b, heavy, long, _) = glide_to(&spec, Load { mass: spec.cargo_capacity, at: DVec3::ZERO }, 3000.0, 9000.0);
    println!("empty {light:.0} m/s and {short:.0} m, full {heavy:.0} m/s and {long:.0} m");
    assert!(a.hull > 0.99 && b.hull > 0.99);
    assert!(heavy > light * 1.05 && long > short * 1.05);
}

/// Seconds from pressing to nine tenths of full yaw, in space.
fn bite(file: &str) -> f64 {
    let spec = load(file);
    let mut s = ShipState::new(Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, &spec);
    let mut t = 0.0;
    while s.vel.angular.length() < spec.limits.turn_rate.y * 0.9 && t < 10.0 {
        step(&mut s, &PilotInput { rotate: DVec3::Y, ..Default::default() }, &Env::default(), &spec, TICK_DT);
        t += TICK_DT;
    }
    t
}

// FLT-016
#[test]
fn each_maker_answers_the_stick_in_its_own_way() {
    // Racers and fighters first, then the all-rounder, then haulers of about the same size.
    for order in [["relay", "tern", "drudge"], ["arc_44", "wren", "pick"], ["stoat", "linnet", "stray"]] {
        let all = order.map(bite);
        println!("{order:?} {all:.2?}");
        assert!(all.is_sorted() && all[2] > all[0] * 1.2, "{order:?} {all:?}");
    }
}

// FLT-016
#[test]
fn ships_held_up_by_thrust_ride_gusts_steadier_than_winged_ones() {
    /// How much the nose and wings swing about in gusts while going along at 90 m/s.
    fn swing(file: &str) -> f64 {
        let spec = load(file);
        let winged = spec.wing.is_some();
        let mut s = above(&spec, 800.0, 90.0, 0.0);
        let (mut t, mut sum) = (0.0f64, 0.0);
        for i in 0..600 {
            t += TICK_DT;
            let gust = DVec3::new((t * 1.9).sin(), (t * 2.7).sin(), 0.0) * 9.0;
            let env = Env { wind: gust, ..oru(s.pose.pos) };
            let input = PilotInput { lift_engines: !winged, assists: Assists { cruise: true, landing: false, ..Assists::default() }, ..air() };
            step(&mut s, &input, &env, &spec, TICK_DT);
            if i > 150 {
                sum += s.vel.angular.length_squared() + ((s.telemetry.felt_g.y - 0.61) * 0.5).powi(2);
            }
        }
        (sum / 450.0).sqrt()
    }
    for (vtol, winged) in [("stray", "wren"), ("pick", "fry"), ("drudge", "tern"), ("mastiff", "conger"), ("gannet", "meridian")] {
        let (v, w) = (swing(vtol), swing(winged));
        println!("{vtol} {v:.3}, {winged} {w:.3}");
        assert!(v < w * 0.7, "{vtol} {v}, {winged} {w}");
    }
}

// FLT-016
#[test]
fn volt_and_reefwright_glide_farther_than_harrow() {
    let far = |file: &str| {
        let spec = load(file);
        let mut s = above(&spec, 3000.0, 120.0, 0.0);
        s.faults.engines_dead = true;
        let from = s.pose.pos;
        let mut t = 0.0;
        while height(&s) > 50.0 && t < 900.0 {
            run(&mut s, &spec, oru, 1.0, |_, _| air());
            t += 1.0;
        }
        s.pose.pos.distance(from)
    };
    let harrow = ["pick", "drudge", "slow_lorry"].map(far).into_iter().fold(0.0, f64::max);
    for file in ["arc_44", "relay", "meridian", "fry", "conger", "shoal"] {
        let d = far(file);
        println!("{file} {d:.0} m, Harrow at most {harrow:.0} m");
        assert!(d > harrow * 2.0, "{file} {d} {harrow}");
    }
}
