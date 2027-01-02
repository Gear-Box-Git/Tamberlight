//! Someone outside a Tern in deep space: her hull stops them, they can hold on however she turns, and
//! the jets take them home.

use glam::{DQuat, DVec3};
use tl_core::{msg::FootInput, person::Stance, EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_foot::{Collision, FootState};
use tl_sim::{
    cabin::{cabin, CabinDoors},
    pressure_at, step_person, Aboard, AllDoors, Around, Suit,
};
use tl_world::World;

const SHIP: EntityId = EntityId(1);

struct Space {
    model: &'static str,
    world: World,
    walls: AllDoors,
    doors: CabinDoors,
    ship: Pose,
    vel: Velocity,
    tick: Tick,
    who: FootState,
}

impl Space {
    /// A Tern far from everything, and someone at a spot in her axes, still beside her.
    fn new(at: DVec3, vel: Velocity) -> Self {
        let ship = Pose { frame: FrameId::System, pos: DVec3::new(2.0e10, 3.0e9, 1.0e9), rot: DQuat::from_euler(glam::EulerRot::XYZ, 0.4, 1.0, -0.3) };
        let mut who = FootState::new(FrameId::System, ship.pos + ship.rot * (at - DVec3::Y * 0.9), DVec3::Y, 0.0);
        who.basis = ship.rot;
        let swung = if at.length() < 40.0 { at } else { DVec3::ZERO };
        who.vel = vel.linear + (ship.rot * vel.angular).cross(ship.rot * swung);
        who.stance = Stance::Float;
        who.grounded = false;
        Self { model: "tern", world: World::tamber(), walls: AllDoors::default(), doors: CabinDoors::default(), ship, vel, tick: Tick(1000), who }
    }
    fn open(mut self, door: &str) -> Self {
        self.doors.set(door, true);
        self.doors.step(cabin(self.model).unwrap(), f64::INFINITY, |_| false);
        self
    }
    fn step(&mut self, input: &FootInput) {
        self.tick.0 += 1;
        // Ships go first, as on the server.
        self.ship.pos += self.vel.linear * TICK_DT;
        self.ship.rot = (self.ship.rot * DQuat::from_scaled_axis(self.vel.angular * TICK_DT)).normalize();
        let ship = Aboard { id: SHIP, model: self.model, pose: self.ship, vel: self.vel, doors: &self.doors, air: None };
        let around = Around { world: &self.world, doors: &self.walls, ships: vec![ship], crates: vec![], tick: self.tick };
        step_person(&mut self.who, input, &around);
    }
    fn local(&self) -> DVec3 {
        if self.who.frame != FrameId::System { self.who.centre() } else { self.ship.rot.inverse() * (self.who.centre() - self.ship.pos) }
    }
    /// How deep the middle of the body is in the hull; below 0 is outside.
    fn depth(&self) -> f64 {
        let at = self.local();
        let deep = |sides: &std::sync::Arc<[(DVec3, f64)]>| sides.iter().map(|(n, d)| d - n.dot(at)).fold(f64::INFINITY, f64::min);
        cabin("tern").unwrap().hull().iter().map(deep).fold(f64::NEG_INFINITY, f64::max)
    }
}

fn drifting() -> Velocity {
    Velocity { linear: DVec3::new(120.0, -40.0, 900.0), angular: DVec3::new(0.05, 0.1, -0.08) }
}

#[test]
fn the_hull_stops_people_from_every_side() {
    let mut n = 0;
    for i in 0..60 {
        // Spread evenly over a ball.
        let y = 1.0 - (f64::from(i) + 0.5) / 30.0;
        let a = f64::from(i) * 2.399_963;
        let way = DVec3::new(a.cos() * (1.0 - y * y).sqrt(), y, a.sin() * (1.0 - y * y).sqrt());
        let mut s = Space::new(way * 30.0, Velocity::default());
        s.who.basis = s.ship.rot * DQuat::from_rotation_arc(DVec3::NEG_Z, -way);
        for _ in 0..30 * 8 {
            s.step(&FootInput { move_dir: DVec3::NEG_Z, run: true, ..Default::default() });
            assert!(s.depth() < 0.02, "from {way}: {} in the hull at {}", s.depth(), s.local());
            assert_eq!(s.who.frame, FrameId::Beside(SHIP), "from {way}: through the wall at {}", s.local());
        }
        n += u32::from(s.local().length() < 24.0);
    }
    assert!(n > 40, "only {n} reached her");
}

#[test]
fn hands_hold_on_however_she_turns() {
    for hold in [true, false] {
        let mut s = Space::new(DVec3::new(0.0, 3.9, 2.0), drifting());
        for _ in 0..30 * 3 {
            s.step(&FootInput { hold, ..Default::default() });
        }
        let at = s.local();
        let nose = s.who.basis;
        for _ in 0..30 * 60 {
            s.step(&FootInput { hold, ..Default::default() });
        }
        let went = s.local().distance(at);
        if hold {
            assert!(s.who.holding && went < 0.3, "slipped {went} m");
            let turned = s.who.basis.angle_between(nose);
            assert!(turned < 0.1, "turned {turned} rad against her");
            // Hand over hand towards the bow.
            for _ in 0..30 * 5 {
                s.step(&FootInput { hold, move_dir: DVec3::NEG_Z, ..Default::default() });
            }
            assert!((3.0..9.0).contains(&(at.z - s.local().z)), "climbed {}", at.z - s.local().z);
        } else {
            assert!(!s.who.holding);
        }
    }
}

#[test]
fn the_jets_go_home_from_anywhere_and_in_at_an_open_door() {
    for from in [DVec3::new(-30.0, 0.0, 0.0), DVec3::new(0.0, -9.0, 5.0), DVec3::new(40.0, 20.0, 60.0), DVec3::new(-3.6, 0.0, -9.0), DVec3::new(0.0, 6.0, 12.0), DVec3::new(-900.0, 300.0, 1500.0)] {
        for vel in [Velocity::default(), drifting()] {
            let mut s = Space::new(from, vel).open("door_side");
            let mut t = 0;
            while s.who.frame != FrameId::Interior(SHIP) {
                s.step(&FootInput { home: true, ..Default::default() });
                assert!(s.depth() < 0.02 || cabin("tern").unwrap().in_doorway(&s.doors, s.local()), "{} in the hull at {}", s.depth(), s.local());
                t += 1;
                assert!(t < 30 * 150, "from {from} still at {} after {} s", s.local(), t / 30);
            }
            // In, on their feet, with the ship's air round them.
            for _ in 0..60 {
                s.step(&FootInput { home: true, ..Default::default() });
            }
            assert!(s.who.grounded && s.who.up().y > 0.99, "{:?}", s.who);
            assert_eq!(cabin("tern").unwrap().room(s.who.centre()).unwrap().name, "airlock");
        }
    }
}

#[test]
fn a_shut_door_is_waited_at() {
    let mut s = Space::new(DVec3::new(-30.0, 0.0, 0.0), drifting());
    for _ in 0..30 * 60 {
        s.step(&FootInput { home: true, ..Default::default() });
    }
    let door = cabin("tern").unwrap().door("door_side").unwrap();
    assert!(s.local().distance(door.middle()) < 1.7, "waits at {}, the door is at {}", s.local(), door.middle());
}

#[test]
fn stepping_out_keeps_the_ships_speed_and_shuts_the_helmet() {
    let mut s = Space::new(DVec3::ZERO, drifting()).open("door_side");
    s.who = FootState::new(FrameId::Interior(SHIP), DVec3::new(1.0, -2.05, -15.2), DVec3::Y, -std::f64::consts::FRAC_PI_2);
    let mut suit = Suit::default();
    let yaw = s.who.last_input_yaw;
    for _ in 0..30 * 6 {
        s.step(&FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() });
        let ship = Aboard { id: SHIP, model: "tern", pose: s.ship, vel: s.vel, doors: &s.doors, air: None };
        let around = Around { world: &s.world, doors: &s.walls, ships: vec![ship], crates: vec![], tick: s.tick };
        suit.step(pressure_at(&around, &s.who), false, 1.0, 0.0);
        assert_eq!(suit.helmet, s.who.frame != FrameId::Interior(SHIP));
    }
    assert_eq!((s.who.frame, s.who.stance), (FrameId::Beside(SHIP), Stance::Float));
    for _ in 0..30 * 10 {
        s.step(&FootInput { yaw, ..Default::default() });
    }
    assert!(s.local().length() < 40.0, "left behind at {}", s.local());
}

#[test]
fn a_ray_meets_the_hull_where_it_is() {
    let mut world = tl_foot::testworld::TestWorld::new(tl_foot::testworld::Gravity::None);
    let rot = DQuat::from_rotation_y(0.7);
    let hull = cabin("tern").unwrap().hull();
    world.convex = hull.iter().map(|sides| tl_foot::testworld::Convex { sides: sides.clone(), centre: DVec3::X * 100.0, rot, vel: DVec3::ZERO, spin: DVec3::ZERO }).collect();
    let hit = world.ray(DVec3::X * 100.0 + DVec3::Y * 20.0, DVec3::Y * -40.0).unwrap();
    assert!((hit.point.y - 3.2).abs() < 0.3 && hit.normal.y > 0.9, "{hit:?}");
}

/// Every ship there is: in through each of her outside doors by the jets, wherever someone starts, and out again on foot.
#[test]
fn every_ship_lets_people_out_and_home() {
    let mut faults = Vec::new();
    for model in tl_sim::cabin::SHIPS {
        let c = cabin(model).unwrap();
        for door in c.doors.iter().filter(|d| d.is_outer()) {
            let way = c.way_out(door).unwrap();
            let mut s = Space::new(DVec3::ZERO, Velocity::default());
            s.model = model;
            s = s.open(&door.name);
            // Out: from just inside, straight on.
            let floor = c.deck_under(way.at - way.out * 0.9).unwrap_or(door.pos.y);
            s.who = FootState::new(FrameId::Interior(SHIP), DVec3 { y: floor + 0.02, ..way.at - way.out * 0.9 }, DVec3::Y, 0.0);
            s.who.basis = DQuat::from_rotation_arc(DVec3::NEG_Z, way.out);
            s.step(&FootInput::default());
            for _ in 0..30 * 8 {
                s.step(&FootInput { move_dir: DVec3::NEG_Z, ..Default::default() });
            }
            if s.who.frame != FrameId::Beside(SHIP) {
                faults.push(format!("{model} {}: does not get out, at {:.1} from {:.1}", door.name, s.local(), way.at));
            }
        }
        // Home, with the door she is flown to open, whichever it is.
        let reach = c.extent().0.abs().max(c.extent().1.abs());
        for i in 0..54 {
            // From every side and corner, near and far.
            let from = DVec3::new(f64::from(i % 3) - 1.0, f64::from(i / 3 % 3) - 1.0, f64::from(i / 9 % 3) - 1.0);
            if from == DVec3::ZERO {
                continue;
            }
            let mut from = if i < 27 { from.normalize() * (reach.length() + 20.0) } else { from * (reach + 1.5) };
            // Not in the lattice of a crane, where nobody fits in or out.
            while c.solid_near(&CabinDoors::default(), None, from, 0.7).any(|b| ((b.rot.inverse() * (from - b.at)).abs() - b.half).max(DVec3::ZERO).length() < 0.7) {
                from += from.normalize() * 0.5;
            }
            let mut s = Space::new(from, Velocity::default());
            s.model = model;
            for d in c.doors.iter().filter(|d| d.is_outer()) {
                s = s.open(&d.name);
            }
            let mut left = 30 * 90;
            while !matches!(s.who.frame, FrameId::Interior(_)) && left > 0 {
                s.step(&FootInput { home: true, ..Default::default() });
                left -= 1;
            }
            if left == 0 {
                faults.push(format!("{model}: from {from}, not home but at {:.1} {:?} {:?}", s.local(), s.who.stance, s.who.frame));
            }
        }
    }
    assert!(faults.is_empty(), "{} faults:\n{}", faults.len(), faults.join("\n"));
}

/// Ways spread evenly over a ball.
fn ways(n: u32) -> impl Iterator<Item = DVec3> {
    (0..n).map(move |i| {
        let y = 1.0 - (f64::from(i) + 0.5) * 2.0 / f64::from(n);
        let a = f64::from(i) * 2.399_963;
        DVec3::new(a.cos() * (1.0 - y * y).sqrt(), y, a.sin() * (1.0 - y * y).sqrt())
    })
}

/// Someone floating in a frame, with their jets full on towards a spot until they stop or time runs out.
/// `check` gets the middle of their body, in that frame, at every step.
fn jet(world: &World, frame: FrameId, from: DVec3, to: DVec3, seconds: f64, check: impl Fn(DVec3, Tick)) {
    let mut tick = Tick(1000);
    let mut who = FootState::new(frame, from, DVec3::Y, 0.0);
    who.basis = DQuat::from_rotation_arc(DVec3::NEG_Z, (to - from).normalize());
    who.stance = Stance::Float;
    who.grounded = false;
    let doors = AllDoors::default();
    let middle = |who: &FootState, tick| {
        let pose = Pose { frame: who.frame, pos: who.centre(), rot: DQuat::IDENTITY };
        world.change_frame(&pose, &Velocity::default(), frame, tick).unwrap().0.pos
    };
    for _ in 0..(seconds * 30.0) as u32 {
        tick.0 += 1;
        step_person(&mut who, &FootInput { move_dir: DVec3::NEG_Z, run: true, ..Default::default() }, &Around { world, doors: &doors, ships: vec![], crates: vec![], tick });
        check(middle(&who, tick), tick);
    }
}

#[test]
fn belt_rocks_stop_people_from_every_side() {
    tl_world::set_outposts(true);
    let world = World::current();
    let belt = world.belt().unwrap();
    let home = belt.station().0;
    for (k, size) in belt.data().sizes.iter().enumerate().filter(|(_, s)| s.least < 500.0) {
        let rock = belt.rocks_of_size(k, home, 40.0 * size.least + 16_000.0).into_iter().next().unwrap();
        let mut met = 0;
        for way in ways(24) {
            let gap = |p: DVec3, tick: Tick| {
                let pose = rock.pose(tick.0 as f64 * TICK_DT);
                rock.distance(pose.rot.inverse() * (p - pose.pos)).0
            };
            // From 12 m over the rock on this side.
            let mut far = rock.radius * 2.5;
            while gap(rock.centre + way * far, Tick(1000)) > 12.0 {
                far -= 0.5;
            }
            // They meet it, and may slide off round the side.
            let least = std::cell::Cell::new(f64::MAX);
            jet(&world, FrameId::System, rock.centre + way * far, rock.centre, 12.0, |p, tick| {
                let gap = gap(p, tick);
                least.set(least.get().min(gap));
                assert!(gap > 0.0, "a rock of {:.0} m from {way:.2}: {:.2} m inside", rock.radius, -gap);
            });
            met += u32::from(least.get() < 1.5);
        }
        println!("{:.0} m: {met} of 24 meet the rock", rock.radius);
        assert!(met > 12, "only {met} reached the rock of {:.0} m", rock.radius);
    }
}

#[test]
fn the_outsides_of_stations_stop_people_from_every_side() {
    use tl_sim::{place::Nearest, scene};
    use tl_world::data::Kind;
    tl_world::set_outposts(true);
    let world = World::current();
    let world = &world;
    std::thread::scope(|s| {
        for b in scene() {
            let FrameId::Body(id) = b.pose.frame else { continue };
            let Some(body) = world.body(id).filter(|b| b.kind == Kind::Station) else { continue };
            s.spawn(move || {
                let walls: Vec<_> = b.place.colliders.iter().filter(|c| c.point.is_none()).collect();
                let mut met = 0;
                for way in ways(16) {
                    let least = std::cell::Cell::new(f64::MAX);
                    jet(world, b.pose.frame, b.out(way * body.radius, DQuat::IDENTITY).pos, b.out(DVec3::ZERO, DQuat::IDENTITY).pos, 40.0, |p, _| {
                        let at = b.pose.rot.inverse() * (p - b.pose.pos);
                        for c in &walls {
                            match c.nearest(at) {
                                Nearest::Inside { .. } => panic!("{} from {way:.2}: in a wall at {at:.1}", b.name),
                                Nearest::Outside(p) => least.set(least.get().min(p.distance(at))),
                            }
                        }
                    });
                    met += u32::from(least.get() < 1.5);
                }
                println!("{}: {met} of 16 meet a wall", b.name);
            });
        }
    });
}

/// The wheel of Corrin Ring used to be a picture only: people and ships went straight through it.
#[test]
fn the_wheel_of_corrin_ring_is_solid_to_people_and_ships() {
    use tl_core::ship::{Assists, PilotInput};
    use tl_flight::{ShipSpec, ShipState};
    use tl_sim::{place::Nearest, scene, step_ship};
    use tl_world::body;
    let world = World::current();
    let wheel = scene().iter().find(|b| b.name == "corrin_rim").unwrap();
    let (still, turning) = (FrameId::Body(body::CORRIN), FrameId::Body(body::CORRIN_RIM));
    // How deep in the wheel, and how far from it, a spot by the still hub is.
    let wheel_at = |p: DVec3, tick: Tick| {
        let p = world.change_frame(&Pose { frame: still, pos: p, rot: DQuat::IDENTITY }, &Velocity::default(), turning, tick).unwrap().0.pos;
        wheel.place.colliders.iter().fold((0.0f64, f64::MAX), |(deep, far), c| match c.nearest(p) {
            Nearest::Inside { depth, .. } => (deep.max(depth), 0.0),
            Nearest::Outside(near) => (deep, far.min(near.distance(p))),
        })
    };
    let mut met = 0;
    for k in 0..12 {
        let (s, c) = (f64::from(k) * std::f64::consts::FRAC_PI_6).sin_cos();
        let rim = DVec3::new(c * 216.0, 0.0, s * 216.0);
        for from in [rim + DVec3::Y * 25.0, rim - DVec3::Y * 25.0, rim * 1.12] {
            let least = std::cell::Cell::new(f64::MAX);
            jet(&world, still, from, rim, 12.0, |p, tick| {
                let (deep, far) = wheel_at(p, tick);
                least.set(least.get().min(far));
                assert!(deep < 0.3, "a person from {from:.0} is {deep:.2} m in the wheel at {p:.1}");
            });
            met += u32::from(least.get() < 1.5);
        }
    }
    println!("{met} of 36 people meet the wheel");
    assert!(met > 30);

    let spec = ShipSpec::from_ron(&std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships/tern.ron")).unwrap()).unwrap();
    for (k, speed, throttle) in (0..8).flat_map(|k| [(k, 15.0, 0.2), (k, 3.0, 0.0)]) {
        let (s, c) = (f64::from(k) * 0.785).sin_cos();
        let rim = DVec3::new(c * 216.0, 0.0, s * 216.0);
        let pose = Pose { frame: still, pos: rim + DVec3::Y * if speed > 10.0 { 60.0 } else { 38.0 }, rot: DQuat::from_rotation_arc(DVec3::NEG_Z, DVec3::NEG_Y) };
        let mut ship = ShipState::new(pose, &spec);
        ship.vel.linear = DVec3::NEG_Y * speed;
        let mut tick = Tick(1000);
        for _ in 0..30 * 10 {
            tick.0 += 1;
            step_ship(&mut ship, &PilotInput { throttle, assists: Assists { hold_velocity: false, ..Assists::default() }, ..PilotInput::default() }, &spec, &world, &AllDoors::default(), tick);
            let here = world.change_frame(&ship.pose, &Velocity::default(), still, tick).unwrap().0.pos;
            let (deep, _) = wheel_at(here, tick);
            assert!(deep == 0.0, "a Tern's middle is {deep:.2} m in the wheel at {here:.1}");
        }
        let here = world.change_frame(&ship.pose, &Velocity::default(), still, tick).unwrap().0.pos;
        println!("a Tern at {speed} m/s ends at {here:.0}, hull {:.2}", ship.hull);
        assert!(speed > 10.0 || ship.hull > 0.5, "a gentle touch left {:.2} of her hull", ship.hull);
    }
}
