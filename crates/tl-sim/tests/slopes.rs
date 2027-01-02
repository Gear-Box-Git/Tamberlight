//! People on rough and sloping ground go as fast as their legs do: they neither catch on it nor keep
//! losing it. Their legs are drawn from their speed, so where the two differ they run on the spot.

use glam::{DQuat, DVec3};
use tl_core::{person::Stance, FrameId, Tick, TICK_DT};
use tl_foot::{FootInput, FootState};
use tl_sim::{scene, step_person, AllDoors, Around};
use tl_world::{body, cave::CaveKind, World};

#[derive(Default)]
struct Seen {
    ticks: u32,
    /// On the ground, with legs going at some speed and the body at much less.
    caught: u32,
    falls: u32,
    /// The most ticks in a row off the ground.
    air: u32,
    gone: f64,
    first: Option<DVec3>,
}

impl Seen {
    fn step(&mut self, was: &FootState, is: &FootState) {
        let up = is.up();
        let level = |v: DVec3| v.reject_from(up).length();
        let (legs, body) = (level(is.vel), level(is.pos - was.pos) / TICK_DT);
        self.ticks += 1;
        self.gone += (is.pos - was.pos).length();
        // On a slope the same speed is a little less on the level.
        if was.grounded && is.grounded && is.stance != Stance::Swim && legs > 0.4 && body < 0.55 * legs {
            self.caught += 1;
            self.first.get_or_insert(is.pos);
        }
        self.falls += u32::from(was.grounded && !is.grounded);
        if !is.grounded {
            self.air += 1;
        }
    }
    fn speed(&self) -> f64 {
        self.gone / (f64::from(self.ticks) * TICK_DT)
    }
}

#[derive(Clone, Copy, Debug)]
struct Gait {
    run: bool,
    crouch: bool,
    /// Metres to the right of the way.
    aside: f64,
}

/// Goes along a way through a place. `to_world` takes its axes to the moon's.
fn go(around: &Around, moon: u16, to_world: &dyn Fn(DVec3) -> DVec3, way: &[DVec3], gait: Gait) -> Result<Seen, String> {
    let start = to_world(way[0] + DVec3::Y * 0.3);
    let up = (to_world(way[0] + DVec3::Y) - to_world(way[0])).normalize();
    let mut me = FootState::new(FrameId::Body(moon), start, up, 0.0);
    (0..40).for_each(|_| step_person(&mut me, &FootInput::default(), around));
    let (mut seen, mut yaw) = (Seen::default(), 0.0);
    for k in 1..way.len() {
        let side = (way[k] - way[k - 1]).with_y(0.0).normalize().cross(DVec3::Y) * gait.aside;
        let goal = to_world(way[k] + side);
        let mut n = 0;
        loop {
            let left = (goal - me.pos).reject_from(up);
            if left.length() < 1.0 {
                break;
            }
            n += 1;
            if n > 2400 {
                return Err(format!("stuck on the way to {:.1}, {:.1} m off", way[k], left.length()));
            }
            let d = me.basis.inverse() * left;
            let off = ((-d.x).atan2(-d.z) - me.look_yaw + 3.0 * std::f64::consts::PI).rem_euclid(std::f64::consts::TAU) - std::f64::consts::PI;
            yaw += off.clamp(-0.15, 0.15);
            let was = me;
            step_person(&mut me, &FootInput { move_dir: DVec3::NEG_Z, run: gait.run, crouch: gait.crouch, yaw, ..Default::default() }, around);
            seen.step(&was, &me);
        }
    }
    Ok(seen)
}

/// Checked by running into a prison mine's road down and crawling along it with running legs.
#[test]
fn the_road_down_the_mine_is_run_and_not_crawled() {
    let world = World::current();
    let built = scene().iter().find(|b| b.name == "hale_prison").unwrap();
    let doors = AllDoors::default();
    let around = Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(1) };
    let way = [(61.0, -0.4, 4.4), (64.0, -0.6, 6.0), (70.0, -3.5, 18.0), (68.0, -7.2, 33.0), (58.0, -10.6, 46.0), (44.0, -13.8, 54.0), (34.0, -15.0, 54.0)];
    let down: Vec<DVec3> = way.iter().map(|w| DVec3::from(*w)).collect();
    let up: Vec<DVec3> = down.iter().rev().copied().collect();
    let to_world = |p: DVec3| built.out(p, DQuat::IDENTITY).pos;
    let mut faults = vec![];
    for (name, way) in [("down", &down), ("up", &up)] {
        for (run, crouch, full) in [(true, false, 5.5), (false, false, 1.5), (false, true, 1.0)] {
            for aside in [0.0, 1.0, -1.0, 1.8, -1.8] {
                let gait = Gait { run, crouch, aside };
                match go(&around, body::HALE, &to_world, way, gait) {
                    Err(e) => faults.push(format!("{name} {gait:?}: {e}")),
                    Ok(s) => {
                        println!("{name} {gait:?}: {:.2} m/s, caught {} of {}, falls {}, air {}", s.speed(), s.caught, s.ticks, s.falls, s.air);
                        let wall = aside.abs() > 1.5;
                        if s.caught > s.ticks / if wall { 30 } else { 200 } || s.falls > u32::from(wall) || s.speed() < full * if wall { 0.8 } else { 0.9 } {
                            faults.push(format!("{name} {gait:?}: {:.2} m/s, caught on {} of {} ticks, fell {} times", s.speed(), s.caught, s.ticks, s.falls));
                        }
                    }
                }
            }
        }
    }
    assert!(faults.is_empty(), "{}", faults.join("\n"));
}

#[test]
fn nobody_catches_on_the_floor_of_a_cave() {
    let world = World::current();
    let doors = AllDoors::default();
    let around = Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(1) };
    let mut faults = vec![];
    for cave in world.caves().unwrap().all().iter().filter(|c| !matches!(c.kind, CaveKind::Flooded | CaveKind::Mine)) {
        let there: Vec<DVec3> = cave.way_through().skip(1).collect();
        let there = &there[..there.len() - 1];
        let back: Vec<DVec3> = there.iter().rev().copied().collect();
        for (way, run) in [(there, true), (&back[..], true), (there, false)] {
            match go(&around, cave.on, &|p| cave.body(p), way, Gait { run, crouch: false, aside: 0.0 }) {
                Err(e) => faults.push(format!("{}, run {run}: {e}", cave.name)),
                Ok(s) => {
                    println!("{}, run {run}: {:.2} m/s, caught {} of {}, falls {}, air {}", cave.name, s.speed(), s.caught, s.ticks, s.falls, s.air);
                    if s.caught > s.ticks / 50 || s.falls > 12 {
                        faults.push(format!("{}, run {run}: caught on {} of {} ticks, first at {:.1}, fell {} times", cave.name, s.caught, s.ticks, cave.local(s.first.unwrap_or_default()), s.falls));
                    }
                }
            }
        }
    }
    assert!(faults.is_empty(), "{}", faults.join("\n"));
}

#[test]
fn nobody_catches_on_open_ground() {
    let world = World::current();
    let doors = AllDoors::default();
    let mut faults = vec![];
    for moon in [body::ORU, body::SILL, body::HALE] {
        let r = world.body(moon).unwrap().radius;
        for run in [true, false] {
            let mut all = Seen::default();
            for k in 0..40u32 {
                // Spread evenly round the moon.
                let (y, a) = (1.0 - (f64::from(k) + 0.5) / 20.0, f64::from(k) * 2.39996);
                let dir = DVec3::new((1.0 - y * y).sqrt() * a.cos(), y, (1.0 - y * y).sqrt() * a.sin());
                let (h, _) = world.surface(moon, dir).unwrap();
                let mut me = FootState::new(FrameId::Body(moon), dir * (r + h + 0.02), dir, 0.0);
                for t in 0..240 {
                    let was = me;
                    let around = Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(t) };
                    step_person(&mut me, &FootInput { move_dir: DVec3::NEG_Z, run, yaw: f64::from(k), ..Default::default() }, &around);
                    if t > 30 {
                        all.step(&was, &me);
                    }
                }
            }
            println!("moon {moon}, run {run}: {:.2} m/s, caught {} of {}, falls {}, air {}", all.speed(), all.caught, all.ticks, all.falls, all.air);
            if all.caught > all.ticks / 100 {
                faults.push(format!("moon {moon}, run {run}: caught on {} of {} ticks, first at {:.1}", all.caught, all.ticks, all.first.unwrap()));
            }
        }
    }
    assert!(faults.is_empty(), "{}", faults.join("\n"));
}
