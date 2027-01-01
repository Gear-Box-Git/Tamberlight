//! People in caves, and ships against the rocks of the belt, in the world that is played in.

use glam::{DQuat, DVec3};
use tl_core::{person::Stance, ship::PilotInput, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{ShipSpec, ShipState};
use tl_foot::{FootInput, FootState};
use tl_sim::{ground_under, step_person, step_ship, AllDoors, Around};
use tl_world::{
    cave::{Cave, CaveKind},
    rock::Rock,
    World,
};

struct Walker<'a> {
    world: &'a World,
    cave: &'a Cave,
    me: FootState,
    tick: u64,
    doors: AllDoors,
}

impl<'a> Walker<'a> {
    fn new(world: &'a World, cave: &'a Cave, at: DVec3) -> Self {
        let pos = cave.body(at);
        Self { world, cave, me: FootState::new(FrameId::Body(cave.on), pos, pos.normalize(), 0.0), tick: 0, doors: AllDoors::default() }
    }
    fn at(&self) -> DVec3 {
        self.cave.local(self.me.pos)
    }
    fn step(&mut self, input: &FootInput) {
        self.tick += 1;
        step_person(&mut self.me, input, &Around { world: self.world, doors: &self.doors, ships: vec![], crates: vec![], tick: Tick(self.tick) });
    }
    /// Walks towards a place in the cave's frame, round what is in the way.
    fn walk(&mut self, to: DVec3, close: f64) -> Result<(), String> {
        let (mut best, mut since) = (f64::MAX, 0);
        for _ in 0..30 * 40 {
            let way = (to - self.at()).with_y(0.0);
            if way.length() < close {
                return Ok(());
            }
            if way.length() < best - 0.05 {
                (best, since) = (way.length(), 0);
            }
            since += 1;
            // Along the wall for a while, first one way and then the other.
            let aside = if since > 20 { [1.0, -1.0][since / 60 % 2] } else { 0.0 };
            let there = self.me.basis.inverse() * (self.cave.turn() * (way.normalize() + way.normalize().cross(DVec3::Y) * aside));
            // Held up for ten seconds, people hop. The Long Crack has a bump as steep as anybody can walk.
            let jump = since > 300 && since % 30 < 10;
            self.step(&FootInput { move_dir: DVec3::NEG_Z, yaw: (-there.x).atan2(-there.z), jump, ..Default::default() });
            let (gap, _) = self.cave.solid(self.world, self.at() + DVec3::Y * 0.4);
            if gap > 0.0 {
                return Err(format!("in the rock at {:.1}", self.at()));
            }
        }
        Err(format!("stuck at {:.1} on the way to {to:.1}", self.at()))
    }
}

#[test]
fn people_walk_through_every_dry_cave_on_its_floor() {
    let world = World::current();
    for cave in world.caves().unwrap().all().iter().filter(|c| c.kind != CaveKind::Flooded && !c.mouths.is_empty()) {
        let mut w = Walker::new(&world, cave, cave.mouths[0].at + cave.mouths[0].out * 3.0 + DVec3::Y * 2.0);
        // Down to the ground outside.
        (0..90).for_each(|_| w.step(&FootInput::default()));
        assert!(w.me.grounded, "{}: nothing to stand on outside", cave.name);
        for to in cave.way_through() {
            w.walk(to, 0.8).unwrap_or_else(|e| panic!("{}: {e}", cave.name));
            for _ in 0..25 {
                w.step(&FootInput { yaw: w.me.last_input_yaw, ..Default::default() });
            }
            // Boots on what is drawn, give or take the roundness of a sole.
            let (rock, _) = cave.solid(&world, w.at());
            assert!(w.me.stance == Stance::Stand && (-0.25..0.02).contains(&rock), "{}: {:?} {rock} in the floor at {:.1}", cave.name, w.me.stance, w.at());
        }
    }
}

/// Feet on what is drawn wherever someone comes down, not only along the way through. One place in
/// The Long Crack had them 4 cm in the ice.
#[test]
fn nobody_sinks_into_the_floor_of_a_cave() {
    let world = World::current();
    let drop = |cave: &Cave, at: DVec3| {
        let mut w = Walker::new(&world, cave, at);
        (0..40).for_each(|_| w.step(&FootInput::default()));
        let (rock, _) = cave.solid(&world, w.at());
        assert!(!w.me.grounded || rock < 0.02, "{}: {rock:.3} m in the floor at {:.2}", cave.name, w.at());
    };
    let round = |k: i32, n: i32| DVec3::new(f64::from(k % n) - f64::from(n - 1) / 2.0, 0.0, f64::from(k / n) - f64::from(n - 1) / 2.0);
    for cave in world.caves().unwrap().all().iter().filter(|c| c.kind != CaveKind::Flooded && !c.mouths.is_empty()) {
        if cave.name == "The Long Crack" {
            (0..400).for_each(|k| drop(cave, DVec3::new(10.3, -5.7, -8.1) + round(k, 20) * 0.05));
        }
        for at in cave.way_through() {
            (0..9).for_each(|k| drop(cave, at + DVec3::Y * 0.5 + round(k, 3) * 0.4));
        }
    }
}

/// In the middle of some passages whoever hopped was thrown up to two metres, through a wall if need be:
/// the nearest rock was looked for in two directions, and found from behind.
#[test]
fn nobody_in_the_open_is_thrown_about_in_a_cave() {
    let world = World::current();
    let (mut tried, mut thrown) = (0, vec![]);
    for cave in world.caves().unwrap().all().iter().filter(|c| c.kind != CaveKind::Flooded && c.name != "Hale Mine") { // full of things to stand in: `scramble.rs` does it
        for way in cave.way_through() {
            for k in 0..7 * 7 * 7 {
                let at = way + DVec3::new(f64::from(k % 7) - 3.0, f64::from(k / 49) * 0.5 - 0.5, f64::from(k / 7 % 7) - 3.0) * 0.8;
                let up = cave.turn().inverse() * cave.body(at).normalize();
                if ![0.3, 0.9, 1.5].iter().all(|h| cave.solid(&world, at + up * *h).0 < -0.5) {
                    continue;
                }
                let mut w = Walker::new(&world, cave, at);
                let from = w.me.pos;
                w.step(&FootInput::default());
                tried += 1;
                let gone = w.me.pos.distance(from);
                if gone > 0.5 {
                    thrown.push(format!("{} {at:.1}: {gone:.2} m", cave.name));
                }
            }
        }
    }
    println!("{tried} places");
    assert!(tried > 1000, "only {tried} places");
    assert!(thrown.is_empty(), "{} of {tried} places throw people about:\n{}", thrown.len(), thrown[..thrown.len().min(12)].join("\n"));
}

/// Keeping feet out of the floor must not make them catch on it: the tightest cave, from other starts.
#[test]
fn nobody_catches_on_the_walls_of_the_tightest_cave() {
    let world = World::current();
    let cave = world.caves().unwrap().all().iter().find(|c| c.name == "The Long Crack").unwrap();
    for k in 0..12 {
        let aside = DVec3::new(f64::from(k) * 0.052, 2.0, f64::from(k * 7 % 12) * 0.044);
        let mut w = Walker::new(&world, cave, cave.mouths[0].at + cave.mouths[0].out * 3.0 + aside);
        (0..90).for_each(|_| w.step(&FootInput::default()));
        for to in cave.way_through() {
            w.walk(to, 0.8).unwrap_or_else(|e| panic!("start {k}: {e}"));
        }
    }
}

#[test]
fn people_swim_in_the_flooded_cave_and_not_in_the_valley_outside() {
    let world = World::current();
    let cave = world.caves().unwrap().all().iter().find(|c| c.kind == CaveKind::Flooded).unwrap();
    let mut w = Walker::new(&world, cave, DVec3::new(-20.0, cave.water.unwrap() + 0.5, -38.0));
    (0..90).for_each(|_| w.step(&FootInput::default()));
    assert_eq!(w.me.stance, Stance::Swim, "{:.1}", w.at());
    assert!(cave.inside(&world, w.at() + DVec3::Y));
    let m = &cave.mouths[0];
    let mut w = Walker::new(&world, cave, m.at + m.out * 4.0 + DVec3::Y * 2.0);
    (0..120).for_each(|_| w.step(&FootInput::default()));
    assert!(w.me.grounded && w.me.stance == Stance::Stand);
}

#[test]
fn what_is_under_someone_in_a_cave_is_its_floor() {
    let world = World::current();
    let cave = &world.caves().unwrap().all()[0];
    let at = cave.lampstones[0].at + cave.lampstones[0].out;
    let pose = Pose { frame: FrameId::Body(cave.on), pos: cave.body(at), rot: DQuat::IDENTITY };
    let g = ground_under(&world, &pose, Tick(1)).unwrap();
    assert!((0.0..8.0).contains(&g.height), "{g:?}");
    // And a ship over a mouth rests on the rim.
    let up = pose.pos.normalize();
    let over = Pose { pos: cave.body(cave.mouths[0].at - cave.mouths[0].out * 2.0) + up * 40.0, ..pose };
    assert!((20.0..60.0).contains(&ground_under(&world, &over, Tick(1)).unwrap().height));
}

fn a_rock(world: &World, least: f64, most: f64) -> Rock {
    let b = world.belt().unwrap();
    let size = b.data().sizes.iter().position(|s| s.least <= least && s.most >= most).unwrap();
    let reach = 40.0 * least + 30_000.0;
    b.rocks_of_size(size, b.station().0, reach).into_iter().find(|r| (least..most).contains(&r.radius)).unwrap()
}

#[test]
fn ships_cannot_fly_through_rocks() {
    let world = World::current();
    let spec = ShipSpec::tern();
    for (least, most) in [(6.0, 20.0), (30.0, 100.0), (150.0, 400.0)] {
        let rock = a_rock(&world, least, most);
        for speed in [1.5, 60.0, 900.0] {
            let way = DVec3::new(0.3, -0.2, 1.0).normalize();
            let far = rock.radius + 60.0;
            let pose = Pose { frame: FrameId::System, pos: rock.centre - way * far, rot: DQuat::from_rotation_arc(DVec3::NEG_Z, way) };
            let mut s = ShipState::new(pose, &spec);
            s.vel = Velocity { linear: way * speed, angular: DVec3::ZERO };
            let (whole, mut least) = (s.hull, f64::MAX);
            // The flight computer would stop her on its own.
            let mut hit = false;
            for t in 1..(far * 2.0 / speed / TICK_DT) as u64 {
                if !hit {
                    s.vel.linear = way * speed;
                }
                step_ship(&mut s, &PilotInput::default(), &spec, &world, &AllDoors::default(), Tick(t));
                hit |= s.vel.linear.dot(way) < speed * 0.8;
                let p = rock.pose(t as f64 * TICK_DT);
                least = least.min(rock.distance(p.rot.inverse() * (s.pose.pos - p.pos)).0);
            }
            assert!(least > 1.0, "{speed} m/s into {:.0} m: her middle came within {least:.1}", rock.radius);
            assert!((s.pose.pos - rock.centre).dot(way) < rock.radius * 0.7 || rock.radius < 20.0, "{speed} m/s went through {:.0} m", rock.radius);
            assert_eq!(s.hull < whole, speed > 5.0, "{speed} m/s: hull {}", s.hull);
        }
    }
}

#[test]
fn people_stand_off_from_a_rock_they_drift_into() {
    let world = World::current();
    let rock = a_rock(&world, 30.0, 100.0);
    let way = DVec3::new(0.2, 0.4, 1.0).normalize();
    let mut me = FootState::new(FrameId::System, rock.centre - way * (rock.radius + 8.0), DVec3::Y, 0.0);
    me.vel = way * 2.0;
    let doors = AllDoors::default();
    for t in 1..400 {
        step_person(&mut me, &FootInput::default(), &Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(t) });
        let p = rock.pose(t as f64 * TICK_DT);
        let (gap, _) = rock.distance(p.rot.inverse() * (me.pos - p.pos));
        assert!(gap > -0.1, "{gap} at {t}");
    }
}

/// `cargo test -p tl-sim --test caves --release -- --ignored --nocapture`
#[test]
#[ignore = "prints times"]
fn what_it_costs() {
    let t = std::time::Instant::now();
    let world = World::current();
    println!("first world {:?}", t.elapsed());
    let t = std::time::Instant::now();
    let _ = World::current();
    println!("next world {:?}", t.elapsed());
    let cave = &world.caves().unwrap().all()[0];
    let mut w = Walker::new(&world, cave, cave.lampstones[0].at + cave.lampstones[0].out * 2.0);
    let t = std::time::Instant::now();
    w.step(&FootInput::default());
    println!("first step in a cave {:?}", t.elapsed());
    let t = std::time::Instant::now();
    for i in 0..300 {
        w.step(&FootInput { move_dir: DVec3::NEG_Z, yaw: i as f64 * 0.02, ..Default::default() });
    }
    println!("a step in a cave {:?}", t.elapsed() / 300);
    let (belt, spec) = (world.belt().unwrap(), ShipSpec::tern());
    for (name, pos) in [("in the belt", belt.station().0 + DVec3::Y * 20_000.0), ("far from it", DVec3::splat(3.0e7))] {
        let mut s = ShipState::new(Pose { frame: FrameId::System, pos, rot: DQuat::IDENTITY }, &spec);
        s.vel.linear = DVec3::X * 300.0;
        let t = std::time::Instant::now();
        for i in 0..3000 {
            step_ship(&mut s, &PilotInput::default(), &spec, &world, &AllDoors::default(), Tick(i));
        }
        println!("a ship's step {name} {:?}", t.elapsed() / 3000);
    }
}
