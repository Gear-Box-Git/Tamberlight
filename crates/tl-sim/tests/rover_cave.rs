//! A rover driven right through the largest cave, in at one mouth and out at the other (WLD-011).

use glam::{DMat3, DQuat, DVec3};
use tl_core::{rover::DriveInput, FrameId, Pose, Tick};
use tl_sim::{rover::*, AllDoors, Around};
use tl_world::cave::{Cave, CaveData, CaveKind};
use tl_world::World;

const HALE: u16 = 4;
/// Fastest the driver means to go, m/s.
const SANE: f64 = 6.0;

#[derive(serde::Deserialize)]
struct Caves {
    caves: Vec<CaveData>,
}

/// About how much room there is in every tunnel of a cave, cubic metres.
fn room(c: &CaveData) -> f64 {
    let node = |name: &str| c.nodes.iter().find(|n| n.0 == name).unwrap();
    let pairs = c.tunnels.iter().flat_map(|t| t.windows(2));
    pairs
        .map(|w| {
            let (a, b) = (node(&w[0]), node(&w[1]));
            let long = DVec3::from(a.1).distance(DVec3::from(b.1));
            long * (a.2 + b.2) * (a.3 + b.3) / 2.0
        })
        .sum()
}

struct Ride<'a> {
    world: &'a World,
    doors: AllDoors,
    tick: u64,
    s: RoverState,
    worst: f64,
    worst_at: DVec3,
}

impl Ride<'_> {
    fn step(&mut self, input: Option<DriveInput>) {
        self.tick += 1;
        let around = Around { world: self.world, doors: &self.doors, ships: vec![], crates: vec![], tick: Tick(self.tick) };
        step_rover(&mut self.s, input.as_ref(), rover_spec("cob").unwrap(), 90.0, &around, &[]);
        if self.s.knock > self.worst {
            (self.worst, self.worst_at) = (self.s.knock, self.s.pose.pos);
        }
        assert!(self.s.pose.pos.is_finite() && self.s.vel.linear.length() < 60.0, "{:?}", self.s);
    }
    fn upright(&self) -> f64 {
        self.s.pose.up().dot(self.s.pose.pos.normalize())
    }
    /// Metres above the ground as if no mouth had been cut in it.
    fn above(&self, pos: DVec3) -> f64 {
        let ground = self.world.surface_over_caves(HALE, pos).unwrap().0;
        pos.length() - self.world.body(HALE).unwrap().radius - ground
    }
    /// No part of it is in the rock or under the land.
    fn check(&self, cave: &Cave) {
        let at = cave.local(self.s.pose.pos);
        assert!(self.upright() > 0.8, "tipped to {:.2} at {at}", self.upright());
        for (centre, _) in rover_spec("cob").unwrap().balls(&self.s.pose) {
            let above = self.above(centre);
            if above < -0.1 {
                let field = cave.field(cave.local(centre));
                assert!(field < 0.1, "{field:.2} m into rock, {above:.1} m under the land, at {}", cave.local(centre));
            }
        }
    }
}

#[test]
fn a_cob_drives_through_the_largest_cave() {
    let options = ron::Options::default().with_default_extension(ron::extensions::Extensions::IMPLICIT_SOME);
    let data: Caves = options.from_str(include_str!("../../../data/world/caves.ron")).unwrap();
    // The mine was cut by people and is no cave of the four kinds.
    let largest = data.caves.iter().filter(|c| c.kind != CaveKind::Mine).max_by(|a, b| room(a).total_cmp(&room(b))).unwrap();
    assert_eq!((largest.name.as_str(), largest.body), ("Cinder Way", HALE));

    let world = World::current();
    let cave = world.caves().unwrap().all().iter().find(|c| c.name == largest.name).unwrap();
    assert_eq!(cave.mouths.len(), 2);
    let (west, east) = (&cave.mouths[0], &cave.mouths[1]);
    assert_eq!((west.name.as_str(), east.name.as_str()), ("west", "east"));

    // The way: from open ground, down the middle of the main tunnel, to open ground.
    let mut way = vec![west.at + west.out * 14.0, west.at + west.out * 7.0, west.at];
    // The tunnel starts at a node just outside the west mouth and ends at one outside the east.
    let buried = cave.way_through().filter(|p| (*p - west.at).dot(west.out) < -1.0 || p.distance(west.at) > 20.0);
    way.extend(buried.filter(|p| (*p - east.at).dot(east.out) < -1.0 || p.distance(east.at) > 20.0));
    way.extend([east.at, east.at + east.out * 7.0, east.at + east.out * 14.0, east.at + east.out * 20.0]);
    way.dedup_by(|a, b| a.distance(*b) < 0.5);
    let way: Vec<DVec3> = way.into_iter().map(|p| cave.body(p)).collect();

    let start = way[0].normalize();
    let radius = world.body(HALE).unwrap().radius;
    let pos = start * (radius + world.surface_over_caves(HALE, way[0]).unwrap().0 + 0.3);
    let nose = (way[2] - pos).reject_from_normalized(start).normalize();
    let rot = DQuat::from_mat3(&DMat3::from_cols(nose.cross(start), start, -nose)).normalize();
    let pose = Pose { frame: FrameId::Body(HALE), pos, rot };
    let mut r = Ride { world: &world, doors: AllDoors::default(), tick: 1, s: RoverState::new(pose), worst: 0.0, worst_at: pos };

    (0..60).for_each(|_| r.step(None));
    assert!(r.above(r.s.pose.pos) > -0.5 && r.upright() > 0.9, "did not start on open ground: {:?}", r.s);
    // Only knocks from the drive count, not setting it down.
    r.worst = 0.0;

    let (mut next, mut far, mut top, mut deepest, mut ticks) = (1, 0.0, 0.0_f64, 0.0_f64, 0);
    let mut last = r.s.pose.pos;
    while next < way.len() - 1 || r.s.pose.pos.distance(way[next]) > 3.0 {
        // Aims a few metres ahead along the way.
        while next < way.len() - 1 && r.s.pose.pos.distance(way[next]) < 4.5 {
            next += 1;
        }
        let aim = r.s.pose.rot.inverse() * (way[next] - r.s.pose.pos);
        let turn = (-aim.x).atan2(-aim.z);
        let speed = r.s.speed();
        let want = SANE * (1.0 - turn.abs()).clamp(0.4, 1.0);
        let input = DriveInput { throttle: (want - speed).clamp(0.0, 1.0), steer: (turn * 2.5).clamp(-1.0, 1.0), brake: speed > want + 1.0, lamps: 1 };
        r.step(Some(input));
        r.check(cave);
        far += r.s.pose.pos.distance(last);
        last = r.s.pose.pos;
        top = top.max(r.s.speed());
        deepest = deepest.max(cave.depth(cave.local(r.s.pose.pos)));
        ticks += 1;
        assert!(ticks < 30 * 150, "stuck on the way to point {next} of {}, at {} heading for {}: {:?}", way.len(), cave.local(r.s.pose.pos), cave.local(way[next]), r.s);
    }
    // Brakes on, until it stands: weak gravity makes for a long stop.
    let mut stopping = 0;
    while !r.s.asleep && stopping < 30 * 15 {
        r.step(None);
        r.check(cave);
        stopping += 1;
    }
    println!("stopped in {:.1} s", f64::from(stopping) / 30.0);
    r.check(cave);

    let out = cave.local(r.s.pose.pos);
    println!("{far:.0} m in {:.1} s, top {top:.2} m/s, worst knock {:.2} m/s at {}, deepest {deepest:.0} m, ended at {out}", f64::from(ticks) / 30.0, r.worst, cave.local(r.worst_at));
    println!("west mouth {} {:.1} x {:.1}, east mouth {} {:.1} x {:.1}", west.at, west.width, west.height, east.at, east.width, east.height);
    assert!((out - east.at).dot(east.out) > 10.0 && r.above(r.s.pose.pos) > -0.5 && !cave.inside(&world, out), "not out of the east mouth: {out}");
    assert!(deepest > 60.0, "never went deep: {deepest}");
    assert!(r.upright() > 0.9 && r.s.asleep, "{:?}", r.s);
    assert!(r.worst < 4.0, "knocked at {} m/s at {}", r.worst, cave.local(r.worst_at));
}
