//! Rovers on the moons, in caves and in and out of ships.

use glam::{DQuat, DVec3};
use tl_core::{rover::DriveInput, EntityId, FrameId, Pose, Tick, Velocity};
use tl_flight::ShipState;
use tl_sim::{
    cabin::{cabin, ship_spec, CabinDoors},
    rover::*,
    Aboard, AllDoors, Around,
};
use tl_world::{Environment, World};

const ORU: u16 = 2;
const SILL: u16 = 3;
const HALE: u16 = 4;
const GO: DriveInput = DriveInput { throttle: 1.0, steer: 0.0, brake: false, lamps: 0 };

struct Ride<'a> {
    world: &'a World,
    doors: AllDoors,
    ship: Option<(&'static str, Pose, CabinDoors)>,
    tick: u64,
    s: RoverState,
    what: &'static str,
    load: f64,
    worst: f64,
}

/// Standing on a moon at a direction from its middle, nose along `heading` degrees.
fn on(world: &World, moon: u16, dir: DVec3, heading: f64) -> Pose {
    let up = dir.normalize();
    let r = world.body(moon).unwrap().radius + world.height(moon, up) + 0.3;
    let rot = DQuat::from_rotation_arc(DVec3::Y, up) * DQuat::from_rotation_y(heading.to_radians());
    Pose { frame: FrameId::Body(moon), pos: up * r, rot }
}

impl<'a> Ride<'a> {
    fn new(world: &'a World, pose: Pose) -> Self {
        Self { world, doors: AllDoors::default(), ship: None, tick: 1, what: "cob", load: 90.0, s: RoverState::new(pose), worst: 0.0 }
    }
    fn step(&mut self, input: Option<DriveInput>) {
        self.tick += 1;
        let ships = self.ship.iter().map(|(model, pose, doors)| Aboard { id: EntityId(1), model, pose: *pose, vel: Velocity::default(), doors, air: None }).collect();
        let around = Around { world: self.world, doors: &self.doors, ships, crates: vec![], tick: Tick(self.tick) };
        step_rover(&mut self.s, input.as_ref(), rover_spec(self.what).unwrap(), self.load, &around, &[]);
        self.worst = self.worst.max(self.s.knock);
        assert!(self.s.pose.pos.is_finite() && self.s.vel.linear.length() < 60.0, "{:?}", self.s);
    }
    fn go(&mut self, secs: f64, input: DriveInput) {
        (0..(secs * 30.0) as u32).for_each(|_| self.step(Some(input)));
    }
    fn rest(&mut self, secs: f64) {
        (0..(secs * 30.0) as u32).for_each(|_| self.step(None));
    }
    fn upright(&self) -> f64 {
        let up = if let FrameId::Interior(_) = self.s.pose.frame { DVec3::Y } else { self.s.pose.pos.normalize() };
        self.s.pose.up().dot(up)
    }
}

/// Fairly level spots, spread out.
fn spots(world: &World, moon: u16, n: usize) -> Vec<DVec3> {
    let golden = 2.399963;
    (0..400)
        .map(|i| {
            let y = 1.0 - 2.0 * (f64::from(i) + 0.5) / 400.0;
            let r = (1.0 - y * y).sqrt();
            DVec3::new(r * (golden * f64::from(i)).cos(), y, r * (golden * f64::from(i)).sin())
        })
        .filter(|d| world.surface(moon, *d * 1e5).is_some_and(|(_, n)| n.dot(*d) > 0.97))
        .step_by(7)
        .take(n)
        .collect()
}

#[test]
fn each_stands_still_on_every_moon() {
    let world = World::current();
    for (what, moon) in ROVERS.iter().flat_map(|w| [ORU, SILL, HALE].map(|m| (*w, m))) {
        for dir in spots(&world, moon, 8) {
            let mut r = Ride::new(&world, on(&world, moon, dir, 40.0));
            r.what = what;
            r.rest(6.0);
            let was = r.s.pose.pos;
            assert!(r.s.asleep && r.upright() > 0.9, "{what}, moon {moon} at {dir}: {:?}", r.s);
            assert!(r.s.wheels.iter().all(|w| w.abs() < 0.1), "{what}, moon {moon}: stands at {:?}", r.s.wheels);
            r.rest(10.0);
            assert!(r.s.pose.pos.distance(was) < 0.02, "crept {}", r.s.pose.pos.distance(was));
        }
    }
}

#[test]
fn each_drives_over_every_moon_on_its_wheels() {
    let world = World::current();
    // A full load is two people, or the driver and four crates.
    let all = [("cob", 180.0, 9.0), ("ox", 90.0, 7.0), ("ox", 1290.0, 6.0), ("wisp", 90.0, 14.0), ("wisp", 180.0, 14.0)];
    for ((what, load, quick), moon) in all.into_iter().flat_map(|w| [ORU, SILL, HALE].map(|m| (w, m))) {
        let (mut fastest, mut over, mut went) = (0.0f64, 0, 0);
        let all = spots(&world, moon, 10);
        for (i, dir) in all.iter().enumerate() {
            let mut r = Ride::new(&world, on(&world, moon, *dir, 73.0 * i as f64));
            (r.what, r.load) = (what, load);
            r.rest(2.0);
            let from = r.s.pose.pos;
            for k in 0..40 {
                r.go(1.0, DriveInput { steer: (f64::from(k) * 0.9).sin() * 0.5, ..GO });
                fastest = fastest.max(r.s.speed());
            }
            let (high, _) = world.surface(moon, r.s.pose.pos).unwrap();
            let above = r.s.pose.pos.length() - world.body(moon).unwrap().radius - high;
            assert!(above > -0.4, "moon {moon}: {above} under the ground");
            over += usize::from(r.upright() < 0.5);
            went += usize::from(r.s.pose.pos.distance(from) > 100.0);
        }
        println!("{what} with {load} kg, moon {moon}: fastest {fastest:.1}, overturned {over}, went far {went} of {}", all.len());
        assert!(fastest > quick, "{what}, moon {moon}: only {fastest}");
        assert!(over <= 1, "{what}, moon {moon}: {over} overturned");
        assert!(went >= all.len() * 7 / 10, "{what}, moon {moon}: {went} got anywhere");
    }
}

/// A ship standing on open ground on Oru with her doors open, and a rover in front of each ramp.
fn by_ramp<'a>(world: &'a World, model: &'static str, door: &str, side: f64) -> Ride<'a> {
    let spec = ship_spec(model).unwrap();
    let c = cabin(model).unwrap();
    let flat = spots(world, ORU, 50).into_iter().max_by(|a, b| {
        let flat = |d: &DVec3| world.surface(ORU, *d * 1e5).unwrap().1.dot(*d);
        flat(a).total_cmp(&flat(b))
    });
    let mut at = on(world, ORU, flat.unwrap(), 0.0);
    at.pos += at.up() * (spec.standing_height() - 0.3);
    let _ = ShipState::new(at, spec);
    let d = c.door(door).unwrap();
    let e = c.entries.iter().filter(|e| c.way_in(e).is_some_and(|w| w.name == door)).min_by(|a, b| a.pos.y.total_cmp(&b.pos.y)).unwrap_or_else(|| panic!("no way in by {door} of {model}"));
    let way = (d.pos - e.pos).with_y(0.0).normalize();
    let start = e.pos - way * 4.0 + DVec3::X * side;
    let pos = at.pos + at.rot * start;
    let up = pos.normalize();
    let high = world.body(ORU).unwrap().radius + world.surface(ORU, pos).unwrap().0 + 0.1;
    let rot = at.rot * DQuat::from_rotation_arc(DVec3::NEG_Z, way);
    let mut r = Ride::new(world, Pose { frame: at.frame, pos: up * high, rot });
    r.ship = Some((model, at, c.all_open()));
    r
}

/// Drives up each ramp with a hold behind it that is big enough, stops in the hold, and backs out again. The
/// Drudge's ramp is no trouble, but the room behind it is 2.85 m deep and the rover 3.2 m long.
/// A bed stands by the middle of the Gannet's way in.
#[test]
fn each_fits_up_the_ramps_it_is_made_for() {
    let world = World::current();
    let ramps = [("tern", "door_cargo", 2.3, 0.0), ("relay", "door_cargo", 1.9, 0.0), ("shoal", "bay_ramp", 4.0, 0.0), ("gannet", "door_ramp", 6.0, -0.5), ("commons", "door_ramp", 4.0, 0.0)];
    let all = [("cob", 90.0), ("ox", 90.0), ("ox", 1290.0), ("wisp", 180.0)];
    for ((what, load), (model, door, deep, side)) in all.into_iter().flat_map(|w| ramps.map(|r| (w, r))) {
        let mut r = by_ramp(&world, model, door, side);
        (r.what, r.load) = (what, load);
        let d = cabin(model).unwrap().door(door).unwrap();
        r.rest(2.0);
        let inside = FrameId::Interior(EntityId(1));
        let sill = |r: &Ride| {
            let (_, at, _) = r.ship.as_ref().unwrap();
            let p = if r.s.pose.frame == inside { r.s.pose.pos } else { at.rot.inverse() * (r.s.pose.pos - at.pos) };
            (p - d.pos).with_y(0.0).length()
        };
        let mut way = None;
        for _ in 0..30 * 70 {
            let slow = (1.2 - r.s.speed()).clamp(0.0, 1.0);
            r.step(Some(DriveInput { throttle: slow, ..GO }));
            if r.s.pose.frame == inside && way.is_none() {
                way = Some(());
            }
            if way.is_some() && sill(&r) > deep {
                break;
            }
        }
        assert_eq!(r.s.pose.frame, inside, "{what}, {model}: stuck {:.2} m from the sill, {:?}", sill(&r), r.s);
        assert!(sill(&r) > deep - 0.5, "{what}, {model}: only {:.2} m in, {:?}", sill(&r), r.s);
        r.rest(3.0);
        assert!(r.s.asleep && r.upright() > 0.99, "{what}, {model}: {:?}", r.s);
        for _ in 0..30 * 70 {
            let slow = (1.2 + r.s.speed()).clamp(0.0, 1.0);
            r.step(Some(DriveInput { throttle: -slow, brake: r.s.speed() < -1.5, ..GO }));
            if r.s.pose.frame != inside && sill(&r) > 6.0 {
                break;
            }
        }
        assert!(r.s.pose.frame != inside && r.upright() > 0.85, "{what}, {model}: did not get out again, {:?}", r.s);
        assert!(r.worst < 2.5, "{what}, {model}: knocked at {} m/s", r.worst);
    }
}
