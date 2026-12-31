//! Walking into a player's base and flying to it.

use glam::{DQuat, DVec3};
use std::sync::Arc;
use tl_core::{make::ModuleLook, person::Stance, ship::PilotInput, EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{ShipSpec, ShipState};
use tl_foot::{FootInput, FootState};
use tl_sim::{base, step_person, step_ship, AllDoors, Around, Standing};
use tl_world::{body, World};

fn part(id: u32, kind: &str, x: i32, z: i32, turn: u8, level: u8) -> ModuleLook {
    ModuleLook { id, kind: kind.into(), x, z, turn, level, running: true, health: 10 }
}

/// A base on fairly flat ground on Oru, its floor just clear of the ground.
fn put_up(world: &World, modules: &[ModuleLook]) -> AllDoors {
    let r = world.body(body::ORU).unwrap().radius;
    let (pose, _) = (0..200)
        .map(|i| {
            let up = DVec3::new((f64::from(i) * 0.03).cos(), 0.2, (f64::from(i) * 0.03).sin()).normalize();
            let rot = DQuat::from_rotation_arc(DVec3::Y, up);
            let mut pose = Pose { frame: FrameId::Body(body::ORU), pos: up * r, rot };
            let deep = |pose: &Pose| (0..81).map(|k| base::depth(world, pose, f64::from(k % 9 - 4) * 10.0, f64::from(k / 9 - 4) * 10.0).unwrap()).collect::<Vec<_>>();
            let d = deep(&pose);
            let (lo, hi) = (d.iter().copied().fold(f64::MAX, f64::min), d.iter().copied().fold(f64::MIN, f64::max));
            pose.pos += up * (0.6 - lo);
            (pose, hi - lo)
        })
        .min_by(|a, b| a.1.total_cmp(&b.1))
        .unwrap();
    let built = Arc::new(base::put_up(world, pose, modules));
    AllDoors(AllDoors::default().0, vec![Standing { id: EntityId(9), built, doors: Default::default() }])
}

struct Walk {
    world: World,
    doors: AllDoors,
    who: FootState,
    tick: Tick,
}

impl Walk {
    /// Someone on the ground outside.
    fn new(modules: &[ModuleLook], x: f64, z: f64) -> Self {
        let world = World::tamber();
        let doors = put_up(&world, modules);
        let pose = doors.1[0].built.pose;
        let at = pose.pos + pose.rot * DVec3::new(x, 0.2 - base::depth(&world, &pose, x, z).unwrap(), z);
        let mut who = FootState::new(pose.frame, at, DVec3::Y, 0.0);
        who.basis = pose.rot;
        let mut s = Self { world, doors, who, tick: Tick(5000) };
        s.wait(30);
        s
    }
    fn at(&self) -> DVec3 {
        let pose = self.doors.1[0].built.pose;
        pose.rot.inverse() * (self.who.pos - pose.pos)
    }
    fn step(&mut self, input: &FootInput) {
        self.tick.0 += 1;
        let s = &mut self.doors.1[0];
        s.doors.step(&s.built.place, TICK_DT, |_| false);
        step_person(&mut self.who, input, &Around { world: &self.world, doors: &self.doors, ships: vec![], crates: vec![], tick: self.tick });
    }
    fn wait(&mut self, ticks: u32) {
        (0..ticks).for_each(|_| self.step(&FootInput { yaw: self.who.last_input_yaw, ..Default::default() }));
    }
    fn walk(&mut self, x: f64, z: f64) -> bool {
        let turn = self.doors.1[0].built.pose.rot;
        for _ in 0..30 * 15 {
            let way = (DVec3::new(x, 0.0, z) - self.at()).with_y(0.0);
            if way.length() < 0.15 {
                return true;
            }
            let way = self.who.basis.inverse() * turn * way;
            let yaw = self.who.last_input_yaw + (-way.x).atan2(-way.z) - self.who.look_yaw;
            self.step(&FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() });
        }
        false
    }
}

#[test]
fn up_the_stairs_in_at_the_door_and_through_to_the_next_module() {
    for turn in 0..4 {
        // The living drum with a workshop against its side, turned together about the middle.
        let homes: [&[ModuleLook]; 4] = [
            &[part(1, "living", 7, 7, 0, 1), part(2, "workshop", 8, 7, 0, 1)],
            &[part(1, "living", 7, 8, 1, 1), part(2, "workshop", 7, 6, 1, 1)],
            &[part(1, "living", 8, 6, 2, 1), part(2, "workshop", 6, 6, 2, 1)],
            &[part(1, "living", 6, 7, 3, 1), part(2, "workshop", 6, 8, 3, 1)],
        ];
        let q = DQuat::from_rotation_y(f64::from(turn) * std::f64::consts::FRAC_PI_2);
        let spot = |x: f64, z: f64| q * DVec3::new(x, 0.0, z);
        // At turn 0 the drum is 5 m wide from -5 to 0 and from -5 to 10, its door in the -z end.
        let start = spot(-2.5, -14.0);
        let mut w = Walk::new(homes[turn as usize], start.x, start.z);
        assert!(w.who.grounded && w.who.stance == Stance::Stand, "turn {turn}: {:?}", w.who);
        let (porch, inside) = (spot(-2.5, -5.8), spot(-2.5, -3.0));
        assert!(w.walk(porch.x, porch.z), "turn {turn}: stuck on the stairs at {}", w.at());
        assert!(w.at().y.abs() < 0.05, "on the landing: {}", w.at());
        assert!(!w.walk(inside.x, inside.z), "turn {turn}: went through a shut door");
        let s = &mut w.doors.1[0];
        let names: Vec<_> = s.built.place.points.iter().map(|p| p.name.clone()).collect();
        assert_eq!(names.len(), 2, "one door each: {names:?}");
        s.doors.use_point(&s.built.place, &names[0]);
        w.wait(40);
        assert!(w.walk(inside.x, inside.z), "turn {turn}: stuck at the door at {}", w.at());
        // The way through is in the middle of the wall they share.
        for (x, z) in [(-2.5, 2.5), (-1.0, 2.5), (2.0, 2.5)] {
            let p = spot(x, z);
            assert!(w.walk(p.x, p.z), "turn {turn}: stuck on the way to {x}, {z} at {}", w.at());
        }
        assert!(w.at().y.abs() < 0.05 && w.who.grounded);
        // Nobody walks out through a wall.
        let p = spot(14.0, 0.5);
        assert!(!w.walk(p.x, p.z), "turn {turn}: walked through the wall to {}", w.at());
    }
}

#[test]
fn a_ship_stands_on_the_pad_and_stops_at_a_wall() {
    let (world, spec) = (World::tamber(), ShipSpec::tern());
    let doors = put_up(&world, &[part(1, "landing_pad", 0, 0, 0, 1), part(2, "store", 11, 3, 0, 1)]);
    let base = doors.1[0].built.pose;
    let from = |x: f64, y: f64, z: f64| ShipState::new(Pose { pos: base.pos + base.rot * DVec3::new(x, y, z), ..base }, &spec);
    let at = |s: &ShipState| base.rot.inverse() * (s.pose.pos - base.pos);
    let fly = |s: &mut ShipState, secs: u32, input: PilotInput| (0..secs * 30).for_each(|t| step_ship(s, &input, &spec, &world, &doors, Tick(u64::from(t))));

    let legs = PilotInput { gear_down: true, ..Default::default() };
    let mut s = from(-15.0, spec.standing_height(), -15.0);
    fly(&mut s, 15, legs);
    assert!(s.on_ground() && (at(&s).y - spec.standing_height()).abs() < 0.4 && s.hull > 0.99, "{} {}", at(&s), s.hull);

    // The store's side is 15 m along x.
    let mut s = from(-5.0, 3.0, -17.0);
    s.vel = Velocity { linear: base.rot * DVec3::X * 40.0, ..Default::default() };
    fly(&mut s, 3, PilotInput { lift_engines: true, ..legs });
    assert!(at(&s).x < 15.0 && s.hull < 0.9, "{} {}", at(&s), s.hull);
}

#[test]
fn only_the_bones_stand_until_it_is_built() {
    let world = World::tamber();
    let walls = |level| put_up(&world, &[part(1, "living", 7, 7, 0, level)]).1[0].built.place.clone();
    let (site, home) = (walls(0), walls(1));
    assert!(site.points.is_empty() && !site.colliders.is_empty() && site.colliders.len() * 4 < home.colliders.len());
    assert!(base::in_the_way(&part(1, "living", 7, 7, 0, 1), DVec3::new(-2.5, 0.0, 0.0), 1.0));
    assert!(!base::in_the_way(&part(1, "living", 7, 7, 0, 1), DVec3::new(4.0, 0.0, 0.0), 1.0));
}
