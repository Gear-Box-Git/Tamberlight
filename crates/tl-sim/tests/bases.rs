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
    put_up_over(world, modules, 0.6)
}

/// The same with its floor this far above the highest ground, metres.
fn put_up_over(world: &World, modules: &[ModuleLook], clear: f64) -> AllDoors {
    let r = world.body(body::ORU).unwrap().radius;
    let (pose, _) = (0..200)
        .map(|i| {
            let up = DVec3::new((f64::from(i) * 0.03).cos(), 0.2, (f64::from(i) * 0.03).sin()).normalize();
            let rot = DQuat::from_rotation_arc(DVec3::Y, up);
            let mut pose = Pose { frame: FrameId::Body(body::ORU), pos: up * r, rot };
            let deep = |pose: &Pose| (0..81).map(|k| base::depth(world, pose, f64::from(k % 9 - 4) * 10.0, f64::from(k / 9 - 4) * 10.0).unwrap()).collect::<Vec<_>>();
            let d = deep(&pose);
            let (lo, hi) = (d.iter().copied().fold(f64::MAX, f64::min), d.iter().copied().fold(f64::MIN, f64::max));
            pose.pos += up * (clear - lo);
            (pose, hi - lo)
        })
        .min_by(|a, b| a.1.total_cmp(&b.1))
        .unwrap();
    let built = Arc::new(base::put_up(world, pose, modules));
    AllDoors(AllDoors::default().0, vec![Standing { id: EntityId(9), built, doors: Default::default() }], Vec::new(), Default::default())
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

/// Whether someone can get two metres away from where they are, some way or other.
fn can_move(w: &Walk) -> bool {
    let from = w.who.pos;
    (0..8).any(|k| {
        let mut t = Walk { world: World::tamber(), doors: w.doors.clone(), who: w.who, tick: w.tick };
        (0..90).any(|_| {
            t.step(&FootInput { move_dir: DVec3::NEG_Z, yaw: w.who.last_input_yaw + f64::from(k) * std::f64::consts::FRAC_PI_4, ..Default::default() });
            t.who.pos.distance(from) > 2.0
        })
    })
}

#[test]
fn nobody_is_caught_when_something_is_built_round_them_or_taken_from_under_them() {
    let kinds = ["tent", "living", "greenhouse", "store", "workshop", "rover_bay", "wind_tower", "sun_field", "generator", "water_works", "drill", "landing_pad", "watch_mast", "gun_post", "shield"];
    let world = World::tamber();
    let mut caught = vec![];
    for kind in kinds {
        let first = if kind == "landing_pad" { 3 } else { 7 };
        let site = |level| put_up(&world, &[part(1, kind, first, first, 0, level)]);
        let (none, bones, whole) = (put_up(&world, &[]), site(0), site(1));
        for k in 0..18 {
            let (x, z) = (f64::from(k * 7 % 23) - 7.0, f64::from(k * 5 % 19) - 5.5);
            let mut w = Walk::new(&[], x, z);
            if k % 3 == 0 {
                // On the floor, or on top of whatever is there, and not on the ground below.
                let pose = bones.1[0].built.pose;
                w.who.pos = pose.pos + pose.rot * DVec3::new(x, 0.3, z);
            }
            for (stage, doors) in [("begun", &bones), ("built", &whole), ("gone", &none)] {
                w.doors = doors.clone();
                w.wait(45);
                if !w.who.pos.is_finite() || !can_move(&w) {
                    caught.push(format!("{kind} {stage} at {x} {z}: {:.1} {:?}", w.at(), w.who.stance));
                }
            }
            if !w.who.grounded {
                caught.push(format!("{kind} at {x} {z}: left in the air at {:.1}", w.at()));
            }
        }
    }
    assert!(caught.is_empty(), "{} caught:\n{}", caught.len(), caught.join("\n"));
}

/// Under some floors there is room to stand, under others to crouch, and under the lowest for neither.
#[test]
fn a_floor_at_any_height_lets_go_of_whoever_stood_there() {
    let world = World::tamber();
    for tenths in (0..24).step_by(3) {
        for (kind, x, z) in [("living", -3.0, 3.5), ("greenhouse", 0.0, -0.5), ("greenhouse", 1.0, 11.5)] {
            let site = |level| put_up_over(&world, &[part(1, kind, 7, 7, 0, level)], 0.1 * f64::from(tenths));
            let mut w = Walk::new(&[], x, z);
            let (pose, own) = (site(0).1[0].built.pose, w.doors.1[0].built.pose);
            // On the same ground, which `Walk::new` put under a floor of another height.
            assert!(pose.rot.dot(own.rot).abs() > 1.0 - 1e-9);
            for level in [0, 1] {
                w.doors = site(level);
                w.wait(45);
                assert!(can_move(&w), "{kind} {level}, floor {tenths} tenths up, at {:.2} {:?}", w.at(), w.who.stance);
            }
        }
    }
}

#[test]
fn a_rover_bay_can_be_walked_into_up_its_ramp() {
    let mut w = Walk::new(&[part(1, "rover_bay", 7, 6, 0, 1)], 0.0, -22.0);
    assert!(!w.walk(0.0, -8.0), "through the shut shutter");
    let s = &mut w.doors.1[0];
    s.doors.use_point(&s.built.place, "door_1");
    w.wait(75);
    assert!(w.walk(0.0, -4.0), "stuck at {}", w.at());
    assert!(w.at().y.abs() < 0.1, "{}", w.at());
}

#[test]
fn rooms_nobody_could_get_into_are_found() {
    let shut = |all: &[ModuleLook]| base::shut_in(all, |_, _| 3.0);
    let tent = part(1, "tent", 7, 7, 0, 1);
    assert!(shut(std::slice::from_ref(&tent)).is_empty());
    // Its door faces -z. Something right in front of it, or where the stairs come down, blocks it.
    for (z, blocked) in [(6, true), (5, true), (4, false), (3, false)] {
        assert_eq!(!shut(&[tent.clone(), part(2, "generator", 7, z, 0, 0)]).is_empty(), blocked, "{z}");
    }
    // Joined to something with a door of its own, it may have none.
    let hall = part(3, "living", 8, 7, 0, 1);
    assert!(shut(&[tent.clone(), part(2, "generator", 7, 6, 0, 1), hall.clone()]).is_empty());
    assert_eq!(shut(&[tent, part(2, "generator", 7, 6, 0, 1), hall, part(4, "generator", 8, 6, 0, 1)]), [1, 3]);
    // A rover bay's ramp is long.
    let bay = part(1, "rover_bay", 7, 9, 0, 1);
    assert!(shut(std::slice::from_ref(&bay)).is_empty());
    assert_eq!(shut(&[bay, part(2, "shield", 7, 7, 0, 1)]), [1]);
    // Ground that comes up above the floor outside the door.
    assert_eq!(base::shut_in(&[part(1, "tent", 7, 7, 0, 1)], |_, z| if z < -5.5 { -1.0 } else { 0.5 }), [1]);
}

/// Four plots packed with everything the rules allow. Times are printed, not judged: machines differ.
#[test]
fn the_largest_base_can_be_put_up_and_walked_in() {
    let (mut modules, mut taken) = (vec![], std::collections::HashSet::new());
    let most = [("living", 8, 1, 3), ("store", 8, 2, 3), ("workshop", 1, 2, 3), ("greenhouse", 6, 2, 4), ("rover_bay", 3, 2, 3), ("tent", 2, 1, 1), ("wind_tower", 12, 2, 2), ("sun_field", 12, 2, 2), ("generator", 4, 1, 1), ("water_works", 4, 2, 1), ("drill", 3, 2, 2), ("watch_mast", 4, 1, 1), ("gun_post", 8, 1, 1), ("shield", 1, 1, 1), ("landing_pad", 2, 10, 10)];
    for (kind, n, w, d) in most {
        for _ in 0..n {
            let free = |x: i32, z: i32| (0..w * d).all(|k| !taken.contains(&(x + k % w, z + k / w)));
            let Some((x, z)) = (0..32 * 32).map(|k| (k % 32, k / 32)).find(|&(x, z)| x + w <= 32 && z + d <= 32 && free(x, z)) else { continue };
            taken.extend((0..w * d).map(|k| (x + k % w, z + k / w)));
            modules.push(part(modules.len() as u32 + 1, kind, x, z, 0, 1));
        }
    }
    let world = World::tamber();
    let pose = put_up(&world, &modules[..1]).1[0].built.pose;
    let from = std::time::Instant::now();
    let place = base::put_up(&world, pose, &modules).place;
    let up = from.elapsed();
    let shut = base::shut_in(&modules, |x, z| base::depth(&world, &pose, x, z).unwrap());
    println!("{} modules, {} solid parts, {} doors: put up in {up:?}, ways in checked in {:?}, {} shut in", modules.len(), place.colliders.len(), place.points.len(), from.elapsed() - up, shut.len());
    let tick = |modules: &[ModuleLook]| {
        let mut w = Walk::new(modules, -30.0, -44.0);
        let from = std::time::Instant::now();
        w.wait(300);
        (w, from.elapsed() / 300)
    };
    let ((w, among), (_, alone)) = (tick(&modules), tick(&modules[..1]));
    println!("a person's tick among it takes {among:?}, and by one module {alone:?}");
    assert!(modules.len() > 75 && w.who.pos.is_finite() && can_move(&w));
}

#[test]
fn shut_rooms_keep_people_in_and_out() {
    let (world, mut through) = (World::tamber(), vec![]);
    for (kind, w, d) in [("tent", 1, 1), ("living", 1, 3), ("store", 2, 3), ("workshop", 2, 3), ("greenhouse", 2, 4), ("rover_bay", 2, 3)] {
        let modules = [part(1, kind, 7, 6, 0, 1)];
        let doors = put_up(&world, &modules);
        let (place, pose) = (&doors.1[0].built.place, doors.1[0].built.pose);
        let room = place.volumes.iter().find(|v| v.kind == "room").unwrap();
        for k in 0..16 {
            let way = DQuat::from_rotation_y(f64::from(k) * std::f64::consts::FRAC_PI_8) * DVec3::Z;
            let far = f64::from(w.max(d)) * 5.0;
            for out in [true, false] {
                let (from, to) = (room.at.with_y(0.1), room.at + way * far);
                let mut who = Walk::new(&modules, -30.0, -30.0);
                // Starting outside, from a height where the middle of the wall is, on whatever is there.
                let from = if out { from + way * 0.3 } else { to.with_y(0.1) };
                who.who.pos = pose.pos + pose.rot * from;
                let to = if out { to } else { room.at };
                who.walk(to.x, to.z);
                if base::outside(who.at(), place) == out {
                    through.push(format!("{kind} {} at {:.0} degrees: {:.1}", if out { "out" } else { "in" }, f64::from(k) * 22.5, who.at()));
                }
            }
        }
    }
    assert!(through.is_empty(), "{} through a wall:\n{}", through.len(), through.join("\n"));
}
