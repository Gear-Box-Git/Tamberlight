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
        suit.step(pressure_at(&around, &s.who), false, false);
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
