//! Ships that fly themselves keep clear of stations, hills, each other and rocks.

use glam::{DQuat, DVec3};
use tl_core::{ship::{FlightMode, PilotInput}, FrameId, Pose, Tick};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::{balls, cabin::ship_spec, dock_target, fits, pad_fits, pad_target, pads, ports, pad_list, room_round, scene, step_ship, AllDoors, Other};
use tl_world::{body, data::Kind, World};

/// Landings on the moons.
const RUNS: usize = 160;

/// The turning rim of Corrin has no boxes, so a ship could fly through it and not feel a thing:
/// how far out it reaches, and how far up and down. Metres.
const RIM: (f64, f64) = (236.0, 12.0);

/// The same spread of starts every time: evenly over a ball.
fn round(n: usize, of: usize) -> DVec3 {
    let y = 1.0 - 2.0 * (n as f64 + 0.5) / of as f64;
    let (s, c) = (n as f64 * 2.399_963_23).sin_cos();
    let flat = (1.0 - y * y).sqrt();
    DVec3::new(flat * c, y, flat * s)
}

/// The world with its outposts. One switch for the whole program.
fn open() -> World {
    tl_world::set_outposts(true);
    World::current()
}

fn autopilot() -> PilotInput {
    let mut i = PilotInput { mode: FlightMode::Work, ..Default::default() };
    i.assists.autoland = true;
    i
}

fn outside_rim(pos: DVec3, spec: &ShipSpec) -> f64 {
    let out = pos.x.hypot(pos.z) - RIM.0;
    out.max(pos.y.abs() - RIM.1) - spec.size.y / 2.0
}

#[test]
fn nothing_at_corrin_is_touched_on_the_way_in() {
    let world = open();
    let bad: Vec<String> = std::thread::scope(|all| {
        let world = &world;
        let runs: Vec<_> = (0..4).map(|part| all.spawn(move || {
            let mut bad = Vec::new();
            for n in (part..48).step_by(4) {
                let spec = ship_spec(["tern", "wren", "magpie", "evensong"][n / 4 % 4]).unwrap();
                assert!(pad_fits(body::CORRIN, spec));
                let all: Vec<_> = (0..pads(body::CORRIN).len()).filter(|p| fits(body::CORRIN, *p as u16, spec)).collect();
                let hangar = all[n % all.len()];
                let home = pads(body::CORRIN)[hangar];
                let mut doors = AllDoors::default();
                doors.0[hangar].put(&scene()[hangar].place, "door_main_1", true);
                let way = round(n, 48);
                let start = way * [330.0, 600.0, 1_500.0][n % 3];
                let mut s = ShipState::new(Pose { pos: start, rot: DQuat::from_rotation_y(n as f64), ..home }, spec);
                // Some are already on their way to the middle of it.
                s.vel.linear = if n % 2 == 0 { DVec3::ZERO } else { -way * start.length() / 30.0 };
                s.landing = pad_target(world, body::CORRIN, hangar as u16);
                let (mut least, mut t) = (f64::INFINITY, 0);
                while !(s.on_ground() && s.vel.linear.length() < 0.05) && t < 30 * 400 {
                    t += 1;
                    step_ship(&mut s, &autopilot(), spec, world, &doors, Tick(t));
                    // The doorway itself is narrow.
                    let off = home.rot.inverse() * (s.pose.pos - home.pos);
                    let door = s.landing.unwrap().door + 40.0;
                    if off.z < -(door + spec.size.x / 2.0) || off.x.abs() > 8.0 || off.z > 0.0 {
                        if t % 5 == 0 {
                            least = least.min(room_round(world, &doors, &s.pose, spec, 50.0, Tick(t)));
                        }
                        least = least.min(outside_rim(s.pose.pos, spec));
                    }
                }
                let miss = s.pose.pos.distance(home.pos);
                if least < 4.0 || !s.on_ground() || miss > spec.standing_height() + 2.0 || s.hull < 0.999 {
                    bad.push(format!("{} from {start:.0} to {hangar}: {least:.1} m clear, down {} after {} s, {miss:.1} off, hull {:.3}", spec.name, s.on_ground(), t / 30, s.hull));
                }
            }
            bad
        })).collect();
        runs.into_iter().flat_map(|r| r.join().unwrap()).collect()
    });
    assert!(bad.is_empty(), "{} of 48\n{}", bad.len(), bad.join("\n"));
}

/// Low over the hills to every port there is on the moons, where a cliff can come up faster than a ship climbs.
#[test]
fn hills_and_cliffs_on_the_way_to_a_pad_are_cleared() {
    let world = open();
    let sites: Vec<u16> = world.bodies().iter().filter(|b| b.kind == Kind::Site && !pads(b.id).is_empty()).map(|b| b.id).collect();
    assert!(sites.len() > 30);
    let bad: Vec<String> = std::thread::scope(|all| {
        let (world, sites) = (&world, &sites);
        let runs: Vec<_> = (0..4).map(|part| all.spawn(move || {
            let mut bad = Vec::new();
            for n in (part..RUNS).step_by(4) {
                let spec = ship_spec(["tern", "stray", "mastiff", "arc_44"][n / 4 % 4]).unwrap();
                let site = sites[n % sites.len()];
                let pad = pad_target(world, site, 0).unwrap();
                let Some(frame @ FrameId::Body(moon)) = world.anchor(site).map(|a| a.frame) else { unreachable!() };
                let way = DQuat::from_axis_angle(pad.up, n as f64 * 2.4) * pad.heading;
                let radius = world.body(moon).unwrap().radius;
                let out = (pad.pos + way * [6_000.0, 12_000.0, 20_000.0][n % 3]).normalize();
                let speed = [60.0, 150.0, 220.0][n / 3 % 3];
                // 250 m over the highest land of the first five seconds: nobody can miss a cliff they start against.
                let ahead = (-way).reject_from_normalized(out).normalize();
                let land = (0..=20).map(|k| world.surface(moon, (out * radius + ahead * speed * f64::from(k) / 4.0).normalize() * radius).unwrap().0).fold(f64::MIN, f64::max);
                let rot = tl_flight::state::level(-way, out);
                let mut s = ShipState::new(Pose { frame, pos: out * (radius + land + 250.0), rot }, spec);
                s.vel.linear = (-way).reject_from_normalized(out).normalize() * speed;
                s.visible.mode = FlightMode::Air;
                s.visible.gear = 0.0;
                s.landing = Some(pad);
                let input = PilotInput { mode: FlightMode::Air, lift_engines: true, ..autopilot() };
                let (mut least, mut at, mut t) = (f64::INFINITY, 0.0, 0);
                while !(s.on_ground() && s.vel.linear.length() < 0.05) && t < 30 * 500 {
                    t += 1;
                    step_ship(&mut s, &input, spec, world, &AllDoors::default(), Tick(t));
                    let range = (s.pose.pos - pad.pos).reject_from_normalized(pad.up).length();
                    if range > 60.0 && t % 3 == 0 {
                        let p = s.pose.pos;
                        let land = p.length() - radius - world.surface(moon, p).unwrap().0 - spec.size.y / 2.0;
                        let room = land.min(room_round(world, &AllDoors::default(), &s.pose, spec, 50.0, Tick(t)));
                        if room < least {
                            (least, at) = (room, range);
                        }
                    }
                }
                let miss = s.pose.pos.distance(pad.pos);
                if least < 15.0 || !s.on_ground() || miss > spec.standing_height() + 4.0 || s.hull < 0.999 {
                    let name = &world.body(site).unwrap().name;
                    bad.push(format!("{} {n} to {name} at {speed} m/s: {least:.0} m clear {at:.0} m out, down {} after {} s, {miss:.0} off, hull {:.3}", spec.name, s.on_ground(), t / 30, s.hull));
                }
            }
            bad
        })).collect();
        runs.into_iter().flat_map(|r| r.join().unwrap()).collect()
    });
    assert!(bad.is_empty(), "{} of {RUNS}\n{}", bad.len(), bad.join("\n"));
}

/// Ships that fly at once, each with the others in its list, as on the server.
struct Sky {
    world: World,
    doors: AllDoors,
    ships: Vec<(ShipState, &'static ShipSpec, PilotInput)>,
    tick: Tick,
    /// Least room there has been between any two, metres.
    least: f64,
}

impl Sky {
    fn new(ships: Vec<(ShipState, &'static ShipSpec, PilotInput)>) -> Self {
        Self { world: open(), doors: AllDoors::default(), ships, tick: Tick(0), least: f64::INFINITY }
    }
    fn step(&mut self) {
        self.tick.0 += 1;
        self.doors.2 = self.ships.iter().map(|(s, spec, _)| Other { pose: s.pose, vel: s.vel, spec }).collect();
        for (s, spec, input) in &mut self.ships {
            step_ship(s, input, spec, &self.world, &self.doors, self.tick);
        }
        for i in 0..self.ships.len() {
            for j in 0..i {
                let (a, b) = (&self.ships[i], &self.ships[j]);
                self.least = self.least.min(between((&a.0.pose, a.1), (&b.0.pose, b.1)));
            }
        }
    }
    fn down(&self, i: usize) -> bool {
        let s = &self.ships[i].0;
        s.on_ground() && s.vel.linear.length() < 0.05
    }
    fn until_down(&mut self, seconds: u32) -> bool {
        (0..seconds * 30).any(|_| {
            self.step();
            (0..self.ships.len()).all(|i| self.down(i))
        })
    }
}

fn between(a: (&Pose, &ShipSpec), b: (&Pose, &ShipSpec)) -> f64 {
    let place = |(p, spec): (&Pose, &ShipSpec)| balls(spec).into_iter().map(|(at, r)| (p.pos + p.rot * at, r)).collect::<Vec<_>>();
    let (a, b) = (place(a), place(b));
    a.iter().flat_map(|(p, r)| b.iter().map(move |(q, s)| p.distance(*q) - r - s)).fold(f64::INFINITY, f64::min)
}

/// A ship at a place given in a pad's own axes, about to land on it.
fn coming(world: &World, port: u16, pad: u16, model: &str, at: DVec3, vel: DVec3) -> (ShipState, &'static ShipSpec, PilotInput) {
    let (spec, to) = (ship_spec(model).unwrap(), pad_target(world, port, pad).unwrap());
    let frame = world.anchor(port).map_or(FrameId::Body(port), |a| if matches!(a.frame, FrameId::Body(_)) { a.frame } else { FrameId::Body(port) });
    let rot = to.attitude();
    let mut s = ShipState::new(Pose { frame, pos: to.pos + rot * at, rot }, spec);
    s.vel.linear = rot * vel;
    s.landing = Some(to);
    let mut input = autopilot();
    if port == body::VANTRY {
        (input.mode, input.lift_engines, s.visible.mode) = (FlightMode::Air, true, FlightMode::Air);
    }
    (s, spec, input)
}

/// One standing on a pad with its engines off.
fn standing(world: &World, port: u16, pad: u16, model: &str) -> (ShipState, &'static ShipSpec, PilotInput) {
    let (mut s, spec, _) = coming(world, port, pad, model, DVec3::ZERO, DVec3::ZERO);
    s.pose.pos += s.pose.up() * spec.standing_height();
    s.landing = None;
    let idle = PilotInput { mode: s.visible.mode, gear_down: true, ..Default::default() };
    (s, spec, idle)
}

#[test]
fn ships_that_cross_at_corrin_miss_each_other() {
    let world = open();
    let mut bad = Vec::new();
    for n in 0..8 {
        let models = ["tern", "magpie", "wren", "evensong"];
        // From all round to the hangar on the far side, so that the ways cross.
        let ships = (0..4u16).map(|i| {
            let far = 700.0 + 150.0 * f64::from((i + n) % 3);
            let at = DVec3::new(f64::from(n) * 40.0 - 140.0, 40.0, if n % 2 == 0 { far } else { -far });
            coming(&world, body::CORRIN, i, models[usize::from((i + n) % 4)], at, if n % 2 == 0 { DVec3::NEG_Z * 60.0 } else { DVec3::Z * 60.0 })
        });
        let mut sky = Sky::new(ships.collect());
        for (doors, built) in sky.doors.0.iter_mut().zip(scene()).take(4) {
            doors.put(&built.place, "door_main_1", true);
        }
        let down = sky.until_down(400);
        if !down || sky.least < 8.0 || sky.ships.iter().any(|s| s.0.hull < 0.999) {
            bad.push(format!("{n}: down {:?}, {:.1} m between two", (0..4).map(|i| sky.down(i)).collect::<Vec<_>>(), sky.least));
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

#[test]
fn a_ship_that_hangs_in_the_way_is_passed() {
    let world = open();
    let mut bad = Vec::new();
    for (port, what, at, block) in [
        (body::CORRIN, "in front of the hangar", DVec3::new(0.0, 5.0, -900.0), DVec3::new(0.0, 8.0, -300.0)),
        (body::CORRIN, "a little to one side", DVec3::new(0.0, 5.0, -900.0), DVec3::new(15.0, 8.0, -400.0)),
        (body::VANTRY, "over the town", DVec3::new(0.0, 900.0, 2_300.0), DVec3::new(0.0, 820.0, 900.0)),
    ] {
        let mut there = coming(&world, port, 1, "magpie", block, DVec3::ZERO);
        there.0.landing = None;
        there.2.assists.autoland = false;
        there.2.lift_engines = true;
        let mut sky = Sky::new(vec![coming(&world, port, 1, "tern", at, DVec3::ZERO), there]);
        sky.doors.0[1].put(&scene()[1].place, "door_main_1", true);
        let down = (0..300 * 30).any(|_| {
            sky.step();
            sky.down(0)
        });
        if !down || sky.least < 8.0 || sky.ships[0].0.hull < 0.999 {
            bad.push(format!("{what}: down {down}, {:.1} m between, at {:.0}", sky.least, sky.ships[0].0.landing.map_or(DVec3::ZERO, |p| p.attitude().inverse() * (sky.ships[0].0.pose.pos - p.pos))));
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

/// It waits clear of the one that stands there, and comes down once that has gone.
#[test]
fn a_pad_with_a_ship_on_it_is_waited_for() {
    let world = open();
    for (port, at) in [(body::CORRIN, DVec3::new(30.0, 20.0, -600.0)), (body::VANTRY, DVec3::new(0.0, 1_200.0, 2_000.0)), (body::VANTRY, DVec3::new(0.0, 4_000.0, 100.0)), (body::VANTRY, DVec3::new(0.0, 1_500.0, 300.0))] {
        let mut other = standing(&world, port, 0, "wren");
        if at.y == 1_500.0 {
            // This one hangs in the air over the pad.
            other.0.pose.pos += other.0.pose.up() * 500.0;
            other.2.lift_engines = true;
        }
        let mut sky = Sky::new(vec![coming(&world, port, 0, "tern", at, DVec3::ZERO), other]);
        sky.doors.0[0].put(&scene()[0].place, "door_main_1", true);
        (0..150 * 30).for_each(|_| sky.step());
        let (s, far) = (&sky.ships[0].0, sky.ships[0].0.pose.pos.distance(sky.ships[1].0.pose.pos));
        assert!(sky.least > 15.0 && !s.on_ground() && far < 600.0 && s.vel.linear.length() < 2.0, "{port} from {at}: {:.1} m between, {far:.0} m off, {} m/s", sky.least, s.vel.linear.length());
        sky.ships.pop();
        assert!(sky.until_down(200) && sky.ships[0].0.hull > 0.999, "{port} from {at}: never came down after that");
    }
}

#[test]
fn ships_on_their_wings_that_meet_head_on_pass_each_other() {
    let world = open();
    let mut bad = Vec::new();
    for (n, (up, aside)) in [(0.0, 0.0), (20.0, 0.0), (-20.0, 10.0), (0.0, -40.0)].into_iter().enumerate() {
        let mut a = coming(&world, body::VANTRY, 0, "tern", DVec3::new(0.0, 3_000.0, 22_000.0), DVec3::NEG_Z * 220.0);
        // The other one flies for a pad far behind the first.
        let mut b = coming(&world, body::VANTRY, 1, "arc_44", DVec3::new(aside, 3_000.0 + up, 12_000.0), DVec3::Z * 220.0);
        b.0.pose.rot *= DQuat::from_rotation_y(std::f64::consts::PI);
        let mut far = b.0.landing.unwrap();
        far.pos = (far.pos - far.heading * 45_000.0).normalize() * far.pos.length();
        b.0.landing = Some(far);
        for s in [&mut a, &mut b] {
            s.0.visible.gear = 0.0;
        }
        let mut sky = Sky::new(vec![a, b]);
        (0..60 * 30).for_each(|_| sky.step());
        if sky.least < 40.0 || sky.ships.iter().any(|s| s.0.hull < 0.999) {
            bad.push(format!("{n}: {:.0} m between", sky.least));
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

/// "Dock for me" with a ship hanging between her and the port, and from behind the station.
#[test]
fn a_ship_in_the_way_to_a_docking_port_is_passed() {
    open();
    let port = &ports()[0];
    let spec = ship_spec("tern").unwrap();
    let d = dock_target(port, spec).unwrap();
    for (n, from) in [d.gate() + d.out * 500.0, d.middle - d.out * 900.0 + d.up * 50.0].into_iter().enumerate() {
        let mut s = ShipState::new(Pose { pos: from, rot: d.attitude(), ..port.pose }, spec);
        s.docking = Some(d);
        let between = d.gate() + d.out * if n == 0 { 220.0 } else { 60.0 };
        let other = ShipState::new(Pose { pos: between, ..port.pose }, ship_spec("magpie").unwrap());
        let mut sky = Sky::new(vec![(s, spec, autopilot()), (other, ship_spec("magpie").unwrap(), PilotInput::default())]);
        let docked = (0..400 * 30).any(|_| {
            sky.step();
            sky.ships[0].0.held
        });
        assert!(docked && sky.least > 8.0 && sky.ships[0].0.hull > 0.999, "{n}: docked {docked}, {:.1} m between, {:.0} m off", sky.least, sky.ships[0].0.pose.pos.distance(d.berth()));
    }
}

/// Ships on the pads beside theirs are not in the way, and those that arrive together do not hold each
/// other up in the air until the tanks are dry.
#[test]
fn a_full_port_costs_no_more_fuel() {
    let world = open();
    // The open pads. The rest are in hangars, each with walls of its own.
    let count = pad_list(body::VANTRY).iter().filter(|p| p.bay.is_none()).count() as u16;
    // One alone uses about 0.4 of a tank from up there.
    let high = DVec3::new(0.0, 90_000.0, 15_000.0);
    let runs: Vec<(&str, Vec<DVec3>)> = vec![
        ("all from high up", (0..count.min(4)).map(|i| high + round(i.into(), 4) * 400.0).collect()),
        ("all from far off", (0..count.min(4)).map(|i| DVec3::new(f64::from(i) * 150.0, 4_000.0, 25_000.0)).collect()),
        ("one, the rest standing", vec![DVec3::new(0.0, 3_000.0, 9_000.0)]),
        ("one from straight above, the rest standing", vec![DVec3::new(3.0, 30_000.0, 0.0)]),
    ];
    let bad: Vec<String> = std::thread::scope(|all| {
        let world = &world;
        let runs: Vec<_> = runs.into_iter().map(|(what, from)| all.spawn(move || {
            let flying = from.len();
            let mut ships: Vec<_> = from.iter().enumerate().map(|(i, at)| {
                let mut c = coming(world, body::VANTRY, i as u16, "tern", *at, DVec3::ZERO);
                c.0.visible.gear = 0.0;
                c
            }).collect();
            ships.extend((flying as u16..count).map(|i| standing(world, body::VANTRY, i, "tern")));
            let full = ships[0].0.fuel;
            let mut sky = Sky::new(ships);
            let down = sky.until_down(600);
            let used = sky.ships[..flying].iter().map(|s| 1.0 - s.0.fuel / full).fold(0.0, f64::max);
            let whole = sky.ships.iter().all(|s| s.0.hull > 0.999);
            (!down || !whole || sky.least < 8.0 || used > 0.6).then(|| {
                format!("{what}: down {down} after {} s, whole {whole}, {:.1} m between two, {:.0}% of a tank", sky.tick.0 / 30, sky.least, used * 100.0)
            })
        })).collect();
        runs.into_iter().filter_map(|r| r.join().unwrap()).collect()
    });
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

/// A ship comes out of a burn any way up, and far out nothing but the autopilot turns it upright. Ones
/// that stayed on their backs hung there, a few kilometres from the station, until the tank was dry.
#[test]
fn a_ship_that_ends_a_burn_upside_down_still_comes_home() {
    let world = open();
    let bad: Vec<String> = std::thread::scope(|all| {
        let world = &world;
        let runs: Vec<_> = (0..4).map(|part| all.spawn(move || {
            let mut bad = Vec::new();
            for n in (part..24).step_by(4) {
                let spec = ship_spec(["wren", "stray", "tern", "relay"][n % 4]).unwrap();
                let hangar = (0..pads(body::CORRIN).len()).find(|p| fits(body::CORRIN, *p as u16, spec)).unwrap();
                let home = pads(body::CORRIN)[hangar];
                let mut doors = AllDoors::default();
                doors.0[pad_list(body::CORRIN)[hangar].bay.unwrap()].put(&scene()[pad_list(body::CORRIN)[hangar].bay.unwrap()].place, "door_main_1", true);
                let start = DVec3::new(1_724.0, 1_551.0, 4_432.0);
                // Exactly upside down each way round first, then every other way up.
                let rot = match n / 4 {
                    0 => DQuat::from_rotation_z(std::f64::consts::PI),
                    1 => DQuat::from_rotation_x(std::f64::consts::PI),
                    _ => DQuat::from_rotation_arc(DVec3::Y, round(n, 24)) * DQuat::from_rotation_y(n as f64),
                };
                let mut s = ShipState::new(Pose { pos: start, rot, ..home }, spec);
                s.landing = pad_target(world, body::CORRIN, hangar as u16);
                let mut t = 0;
                while !(s.on_ground() && s.vel.linear.length() < 0.05) && t < 30 * 600 {
                    t += 1;
                    step_ship(&mut s, &autopilot(), spec, world, &doors, Tick(t));
                }
                let miss = s.pose.pos.distance(home.pos);
                if !s.on_ground() || miss > spec.standing_height() + 2.0 || s.hull < 0.999 {
                    bad.push(format!("{} start {n}: down {} after {} s, {miss:.1} off, hull {:.3}, fuel {:.0}", spec.name, s.on_ground(), t / 30, s.hull, s.fuel));
                }
            }
            bad
        })).collect();
        runs.into_iter().flat_map(|r| r.join().unwrap()).collect()
    });
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}
