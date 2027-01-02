use crate::avoid;
use crate::frames::{change_ship_frame, frame_for_ship};
use crate::hull::{stop_at_boulders, stop_at_rocks, stop_at_walls, AllDoors};
use crate::scene::{indoors, inside};
use glam::DVec3;
use tl_core::{ship::PilotInput, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{Ground, ShipSpec, ShipState};
use tl_world::{data::Kind, Env, Environment, World};

/// Moves a ship from the tick before `tick` to `tick`.
pub fn step_ship(ship: &mut ShipState, input: &PilotInput, spec: &ShipSpec, world: &World, doors: &AllDoors, tick: Tick) {
    step_with(ship, input, spec, world, doors, tick, |ship, env| {
        tl_flight::step(ship, input, env, spec, TICK_DT);
        false
    });
}

/// One tick with everything round the ship. `fly` moves it, and says whether it has a plot of its own
/// that only means something in the system's frame.
pub(crate) fn step_with(ship: &mut ShipState, input: &PilotInput, spec: &ShipSpec, world: &World, doors: &AllDoors, tick: Tick, fly: impl FnOnce(&mut ShipState, &Env) -> bool) {
    let mut env = world.sample(&ship.pose, tick);
    env.ground = land_under(world, &ship.pose, tick);
    let land = env.ground;
    indoors(world, &ship.pose, &mut env, tick);
    inside(doors.1.iter().map(|s| &*s.built), world, &ship.pose, &mut env, tick);
    if env.ground == land {
        env.ground = land.map(|g| if spec.size.x < LONG { under_feet(world, &ship.pose, spec, g, tick) } else { land_below(world, &ship.pose, spec, tick).unwrap_or(g) });
    }
    env.crowded = crowded(world, ship, &env, spec, tick);
    if input.assists.autoland && !ship.held && (ship.landing.is_some() || ship.docking.is_some()) {
        env.around = avoid::look(world, doors, ship, spec, env.rest, tick);
    }
    crate::burn::stop_short(world, ship, spec, &doors.2, tick);
    let from = ship.pose;
    let waiting = ship.burn.is_some_and(|b| b.elapsed.is_none());
    let plotted = fly(ship, &env);
    if waiting && ship.burn.is_some_and(|b| b.elapsed.is_some()) {
        crate::burn::bend_again(world, ship, tick);
    }
    stop_at_walls(world, doors, ship, from, spec, tick);
    // A crossing ignores the rocks, as a long burn does.
    if !plotted {
        stop_at_rocks(world, ship, from.pos, spec, tick);
        stop_at_boulders(world, doors, ship, from.pos, spec, land.map(|g| g.height), tick);
    }
    let to = frame_for_ship(world, ship, plotted, tick);
    change_ship_frame(world, ship, to, tick);
}

/// Room to leave round a station's own size before a ship turns by itself, metres.
const ELBOW_ROOM: f64 = 200.0;

/// Whether the computer will not turn the ship here, for want of room.
pub fn no_room_to_turn(world: &World, ship: &ShipState, spec: &ShipSpec, tick: Tick) -> bool {
    let env = Env { ground: ground_under(world, &ship.pose, tick), ..Env::default() };
    crowded(world, ship, &env, spec, tick)
}

/// Whether the ship could hit something by turning on the spot.
fn crowded(world: &World, ship: &ShipState, env: &Env, spec: &ShipSpec, tick: Tick) -> bool {
    let length = spec.size.max_element();
    if env.ground.is_some_and(|g| g.height < length) {
        return true;
    }
    let Some((here, _)) = world.change_frame(&ship.pose, &Velocity::default(), FrameId::System, tick) else { return false };
    let mut stations = world.bodies().iter().filter(|b| b.kind == Kind::Station);
    stations.any(|b| world.body_pose(b.id, tick).pos.distance(here.pos) < b.radius + length + ELBOW_ROOM)
}

/// Higher than this and nobody needs to know what is below.
const NEAR: f64 = 5_000.0;

/// What is below a pose, in the pose's own frame: a floor if there is one, else the ground.
pub fn ground_under(world: &World, pose: &Pose, tick: Tick) -> Option<Ground> {
    let mut env = Env { ground: land_under(world, pose, tick), ..Env::default() };
    indoors(world, pose, &mut env, tick);
    env.ground
}

/// The land, as the same triangles the client draws.
pub(crate) fn land_under(world: &World, pose: &Pose, tick: Tick) -> Option<Ground> {
    land_at(world, pose, tick).map(|l| l.0)
}

/// The land and the spot on it straight under a pose, in the pose's frame.
fn land_at(world: &World, pose: &Pose, tick: Tick) -> Option<(Ground, DVec3)> {
    let still = Velocity::default();
    let (sys, _) = world.change_frame(pose, &still, FrameId::System, tick)?;
    let id = world.nearest_body(sys.pos, tick)?;
    let moon = world.body(id)?;
    let (here, _) = world.change_frame(pose, &still, FrameId::Body(id), tick)?;
    let altitude = here.pos.length() - moon.radius;
    // No land is this tall, so skip the slow lookup.
    if moon.ground.is_none() || altitude > NEAR * 4.0 {
        return None;
    }
    let inside = world.caves().and_then(|c| c.inside(world, id, here.pos));
    let (height, normal) = match inside.and_then(|c| Some((c, c.floor(c.local(here.pos))?))) {
        Some((c, (floor, normal))) => (c.local(here.pos).y - floor.y, c.turn() * normal),
        None => {
            // A ship is too big for a cave's mouth, and rests on the rim.
            let (land, normal) = world.surface_over_caves(id, here.pos)?;
            (altitude - land, normal)
        }
    };
    let turn = pose.rot * here.rot.inverse();
    let spot = pose.pos - turn * here.pos.normalize_or(DVec3::Y) * height;
    (height < NEAR).then(|| (Ground { height, normal: (turn * normal).normalize() }, spot))
}

/// Below this the whole of what a ship stands on counts, and above the first only what is under her middle.
const FEEL: (f64, f64) = (45.0, 30.0);
/// A foot further than this off the ground under the middle hangs over a drop or is against a wall.
const UNEVEN: f64 = 4.0;

/// The flat surface that fits the land under all the feet best, and how far off it the ship is. The
/// one triangle under her middle can be metres off at the nose.
fn under_feet(world: &World, pose: &Pose, spec: &ShipSpec, middle: Ground, tick: Tick) -> Ground {
    if middle.height > FEEL.0 {
        return middle;
    }
    let Some((_, spot)) = land_at(world, pose, tick) else { return middle };
    let up = middle.normal;
    let (x, z) = up.any_orthonormal_pair();
    // Where the land is under each foot, along the triangle and out of it.
    let feet: Vec<DVec3> = spec.gear.feet.iter().filter_map(|f| {
        let foot = Pose { pos: pose.pos + pose.rot * *f, ..*pose };
        let at = land_at(world, &foot, tick)?.1 - spot;
        Some(DVec3::new(at.dot(x), at.dot(up).clamp(-UNEVEN, UNEVEN), at.dot(z)))
    }).collect();
    let mean = feet.iter().sum::<DVec3>() / feet.len().max(1) as f64;
    let (mut xx, mut xz, mut zz, mut xy, mut zy) = (0.0, 0.0, 0.0, 0.0, 0.0);
    for p in feet.iter().map(|p| *p - mean) {
        (xx, xz, zz, xy, zy) = (xx + p.x * p.x, xz + p.x * p.z, zz + p.z * p.z, xy + p.x * p.y, zy + p.z * p.y);
    }
    let det = xx * zz - xz * xz;
    if feet.len() < 3 || det < 1.0 {
        return middle;
    }
    let (a, b) = ((xy * zz - zy * xz) / det, (zy * xx - xy * xz) / det);
    let normal = (up - x * a - z * b).normalize();
    let on = spot + x * mean.x + up * mean.y + z * mean.z;
    let height = (pose.pos - on).dot(normal);
    let near = ((FEEL.0 - middle.height) / (FEEL.0 - FEEL.1)).min(1.0);
    Ground { height: middle.height + (height - middle.height) * near, normal: up.lerp(normal, near).normalize() }
}

/// Ships at least this long stand on the lie of the land under all their feet, metres.
const LONG: f64 = 60.0;

/// The land under a ship. The slope at its middle says little about what is 150 m off, and carried
/// on that far it would strike a carrier crossing a hill with plenty of room.
fn land_below(world: &World, pose: &Pose, spec: &ShipSpec, tick: Tick) -> Option<Ground> {
    let near = land_under(world, pose, tick)?;
    let half = spec.gear.feet.iter().fold(DVec3::ZERO, |a, f| a.max(f.abs()));
    if half.x < 1.0 || half.z < 1.0 {
        return Some(near);
    }
    let still = Velocity::default();
    let (sys, _) = world.change_frame(pose, &still, FrameId::System, tick)?;
    let (here, _) = world.change_frame(pose, &still, FrameId::Body(world.nearest_body(sys.pos, tick)?), tick)?;
    let up = here.rot.inverse() * here.pos.normalize();
    let ways = [DVec3::X * half.x, DVec3::Z * half.z].map(|w| w.reject_from_normalized(up));
    let drop = |way: DVec3| {
        let there = Pose { pos: pose.pos + pose.rot * way, ..*pose };
        Some(way - up * land_under(world, &there, tick)?.height)
    };
    let (right, left) = (drop(ways[0])?, drop(-ways[0])?);
    let (back, front) = (drop(ways[1])?, drop(-ways[1])?);
    let normal = (back - front).cross(right - left).normalize();
    Some(Ground { height: -(right + left + back + front).dot(up) / 4.0, normal: pose.rot * normal })
}

/// What a ship does with nobody at the controls: levers stay where they were, sticks centre
/// and the main engines stop.
pub fn coasting(last: &PilotInput) -> PilotInput {
    PilotInput { translate: DVec3::ZERO, rotate: DVec3::ZERO, throttle: 0.0, aim: DVec3::ZERO, trigger: 0, ..*last }
}

/// Close enough that the client's guess can stand.
pub fn ships_agree(a: &ShipState, b: &ShipState) -> bool {
    a.pose.frame == b.pose.frame
        && a.pose.pos.distance(b.pose.pos) < 0.01
        && a.vel.linear.distance(b.vel.linear) < 0.01
        && a.vel.angular.distance(b.vel.angular) < 0.001
        && a.pose.rot.dot(b.pose.rot).abs() > 1.0 - 1.0e-7
        && (a.fuel - b.fuel).abs() < 1.0
        && (a.hull - b.hull).abs() < 0.001
        && a.faults == b.faults
        && a.visible.mode == b.visible.mode
        && a.landing.is_some() == b.landing.is_some()
        && a.docking.map(|d| d.let_go) == b.docking.map(|d| d.let_go)
        && a.held == b.held
        && match (&a.burn, &b.burn) {
            // Another course may have been set meanwhile.
            (Some(a), Some(b)) => a.to.distance(b.to) < 100.0 && a.elapsed.is_some() == b.elapsed.is_some(),
            (None, None) => true,
            _ => false,
        }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{frame_for, pad_target};
    use crate::scene;
    use glam::DQuat;
    use tl_flight::LandingTarget;
    use tl_world::body;

    fn ship(frame: FrameId, pos: DVec3) -> ShipState {
        ShipState::new(Pose { frame, pos, rot: DQuat::from_rotation_y(0.7) }, &ShipSpec::tern())
    }
    fn in_system(world: &World, s: &ShipState, tick: Tick) -> (Pose, Velocity) {
        world.change_frame(&s.pose, &s.vel, FrameId::System, tick).unwrap()
    }

    /// A player who changed the course from Hale to Oru was shown the way to Hale.
    #[test]
    fn another_course_is_not_the_same_ship() {
        let (world, spec) = (World::current(), ShipSpec::tern());
        let to = |body: u16| {
            let mut s = ship(FrameId::Body(body::CORRIN), DVec3::Z * 9_000.0);
            crate::plot_burn(&world, &mut s, &spec, body, Tick(0)).unwrap();
            s
        };
        assert!(ships_agree(&to(body::HALE), &to(body::HALE)));
        assert!(!ships_agree(&to(body::HALE), &to(body::VANTRY)));
    }

    #[test]
    fn crossing_frames_never_moves_the_ship() {
        let (world, spec) = (World::tamber(), ShipSpec::tern());
        // From open space down towards Oru, past the edge of its frame.
        let start = Tick(1000);
        let moon = world.body_pose(body::ORU, start);
        let mut s = ship(FrameId::System, moon.pos + DVec3::X * 2.966e5);
        s.vel.linear = DVec3::NEG_X * 3000.0;
        s.landing = Some(LandingTarget::open(moon.pos, DVec3::X, DVec3::Y));
        let mut frames = vec![s.pose.frame];
        for t in 1001..1200 {
            let before = in_system(&world, &s, Tick(t - 1));
            step_ship(&mut s, &PilotInput::default(), &spec, &world, &AllDoors::default(), Tick(t));
            let after = in_system(&world, &s, Tick(t));
            let moved = after.0.pos - before.0.pos;
            assert!((moved - before.1.linear * TICK_DT).length() < 2.0, "tick {t} moved {moved}");
            if *frames.last().unwrap() != s.pose.frame {
                frames.push(s.pose.frame);
            }
        }
        assert_eq!(frames, [FrameId::System, FrameId::Body(body::ORU)]);
        // The pad came along: still at Oru's centre.
        assert!(s.landing.unwrap().pos.length() < 0.01);
    }

    #[test]
    fn a_plotted_ship_does_not_turn_or_light_inside_a_station() {
        let (world, spec) = (World::tamber(), ShipSpec::tern());
        let home = crate::pads(body::CORRIN)[0];
        let out = home.pos.normalize();
        for (pose, free) in [
            (Pose { pos: home.pos + home.up() * spec.standing_height(), ..home }, false),
            (Pose { pos: home.pos + home.up() * 8.0, ..home }, false),
            (Pose { pos: out * 400.0, ..home }, false),
            (Pose { pos: out * 1_500.0, ..home }, true),
        ] {
            let mut s = ShipState::new(pose, &spec);
            crate::plot_burn(&world, &mut s, &spec, body::VANTRY, Tick(0)).unwrap();
            let start = s.pose.rot;
            let input = PilotInput { mode: tl_core::ship::FlightMode::Travel, panels_open: true, throttle: 1.0, gear_down: true, ..Default::default() };
            for t in 1..=30 * 30 {
                step_ship(&mut s, &input, &spec, &world, &AllDoors::default(), Tick(t));
            }
            let turned = start.angle_between(s.pose.rot);
            assert_eq!(s.burn.unwrap().elapsed.is_some(), free, "{}: turned {turned}", pose.pos);
            assert!(s.hull > 0.999 && (free || turned < 0.05), "{}: hull {}, turned {turned}", pose.pos, s.hull);
        }
    }

    #[test]
    fn autoland_comes_down_on_the_deck_at_vantry() {
        let (world, spec) = (World::tamber(), ShipSpec::tern());
        let mut tick = Tick(9_000);
        let up = pad_target(&world, body::VANTRY, 1).unwrap();
        let start = up.pos + up.up * 3_000.0 + up.heading * -6_000.0;
        let mut s = ShipState::new(Pose { frame: FrameId::Body(body::ORU), pos: start, rot: up.attitude() }, &spec);
        s.vel.linear = up.heading * 120.0;
        s.visible.mode = tl_core::ship::FlightMode::Air;
        s.landing = Some(up);
        let mut input = PilotInput { mode: s.visible.mode, gear_down: true, lift_engines: true, ..Default::default() };
        input.assists.autoland = true;
        for _ in 0..30 * 400 {
            tick.0 += 1;
            step_ship(&mut s, &input, &spec, &world, &AllDoors::default(), tick);
            if s.on_ground() && s.vel.linear.length() < 0.05 {
                break;
            }
        }
        assert!(s.on_ground(), "still flying at {}", s.pose.pos.distance(up.pos));
        assert!(s.pose.pos.distance(up.pos) < 6.0, "missed by {}", s.pose.pos.distance(up.pos));
        assert!(s.hull > 0.999);
    }

    /// Stands for a while, lifts off and flies straight ahead. Gives how far it got, in the
    /// hangar's axes.
    fn leave(home: Pose, doors: &AllDoors) -> (DVec3, ShipState) {
        let (world, spec) = (World::tamber(), ShipSpec::tern());
        let stand = Pose { pos: home.pos + home.up() * spec.standing_height(), ..home };
        let mut s = ShipState::new(stand, &spec);
        let mut tick = Tick(0);
        let mut fly = |s: &mut ShipState, secs: f64, input: PilotInput| {
            for _ in 0..(secs * 30.0) as u32 {
                tick.0 += 1;
                step_ship(s, &input, &spec, &world, doors, tick);
            }
        };
        let legs = PilotInput { gear_down: true, ..Default::default() };
        fly(&mut s, 20.0, legs);
        assert!(s.on_ground() && s.pose.pos.distance(stand.pos) < 0.3, "slid to {}", s.pose.pos);
        // A resting ship is frozen with its legs a little further in than its weight asks.
        assert!((s.telemetry.felt_g.y - 1.0).abs() < 0.15, "{}", s.telemetry.felt_g);
        let up = |y| PilotInput { translate: DVec3::Y * y, lift_engines: true, ..legs };
        fly(&mut s, 1.0, up(0.12));
        let high = (s.pose.pos - stand.pos).dot(home.up());
        assert!(!s.on_ground() && (0.1..2.0).contains(&high), "{high}");
        fly(&mut s, 30.0, PilotInput { translate: DVec3::NEG_Z * 0.3, ..up(0.0) });
        (home.rot.inverse() * (s.pose.pos - stand.pos), s)
    }

    #[test]
    fn ships_leave_the_hangar_only_through_the_open_door() {
        let fits = |p: &(usize, tl_core::Pose)| crate::fits(body::CORRIN, p.0 as u16, &ShipSpec::tern());
        for (i, home) in crate::pads(body::CORRIN).into_iter().enumerate().filter(fits) {
            let mut doors = AllDoors::default();
            let (gone, s) = leave(home, &doors);
            let door = crate::pad_target(&World::tamber(), body::CORRIN, i as u16).unwrap().door;
            assert!((15.0 - door..-5.0).contains(&gone.z), "hangar {i}: went {gone} with the door shut");
            assert!(s.hull > 0.8);

            let place = &scene()[i].place;
            doors.0[i].use_point(place, "door_main_1");
            (0..30 * 25).for_each(|_| drop(doors.0[i].step(place, TICK_DT, |_| false)));
            let (gone, s) = leave(home, &doors);
            assert!(gone.z < -60.0 && gone.x.abs() < 1.0 && gone.y > 0.0, "hangar {i}: went {gone}");
            assert!(s.hull > 0.999, "scraped: {}", s.hull);
        }
    }

    #[test]
    fn a_fast_ship_does_not_go_through_a_wall() {
        let (world, spec) = (World::tamber(), ShipSpec::tern());
        let home = crate::pads(body::CORRIN)[0];
        for speed in [5.0, 60.0, 400.0] {
            let mut s = ShipState::new(Pose { pos: home.pos + home.forward() * 300.0 + home.up() * 8.0, ..home }, &spec);
            s.vel.linear = home.forward() * -speed;
            let coast = PilotInput { assists: tl_core::ship::Assists { hold_velocity: false, ..Default::default() }, ..Default::default() };
            let mut nearest = f64::MAX;
            for t in 0..30 * 20 {
                step_ship(&mut s, &coast, &spec, &world, &AllDoors::default(), Tick(t));
                nearest = nearest.min((s.pose.pos - home.pos).dot(home.forward()));
            }
            assert!(nearest > 34.0, "at {speed} m/s it got to {nearest}");
            assert!(speed < 100.0 || s.hull < 0.2, "a hard crash hurts: {}", s.hull);
        }
    }

    #[test]
    fn a_pad_can_be_given_from_high_above_its_moon() {
        let world = World::tamber();
        let (pad, oru) = (pad_target(&world, body::VANTRY, 0).unwrap(), FrameId::Body(body::ORU));
        let up = |r: f64| Pose { frame: FrameId::System, pos: world.body_pose(body::ORU, Tick(0)).pos + DVec3::X * r, rot: DQuat::IDENTITY };
        // Where a crossing ends is far outside the air.
        let mut s = ShipState::new(up(391_000.0), &ShipSpec::tern());
        assert_eq!(frame_for(&world, &s.pose, false, Tick(0)), FrameId::System);
        assert!(crate::give_pad(&world, &mut s, pad, oru, Tick(0)));
        assert_eq!((s.pose.frame, s.landing.is_some()), (oru, true));
        assert_eq!(frame_for_ship(&world, &s, false, Tick(0)), oru);
        // A plot for somewhere else, or no pad any more, lets it go.
        assert_eq!(frame_for_ship(&world, &s, true, Tick(0)), FrameId::System);
        s.landing = None;
        assert_eq!(frame_for_ship(&world, &s, false, Tick(0)), FrameId::System);
        let mut far = ShipState::new(up(2_000_000.0), &ShipSpec::tern());
        assert!(!crate::give_pad(&world, &mut far, pad, oru, Tick(0)) && far.landing.is_none());
    }

    #[test]
    fn hovering_on_an_edge_does_not_flicker() {
        let world = World::tamber();
        let near = |frame, r: f64| Pose { frame, pos: DVec3::X * r, rot: DQuat::IDENTITY };
        let hub = FrameId::Body(body::CORRIN);
        assert_eq!(frame_for(&world, &near(hub, 7_000.0), false, Tick(0)), hub);
        assert_eq!(frame_for(&world, &near(hub, 9_000.0), false, Tick(0)), FrameId::System);
        assert_eq!(frame_for(&world, &near(hub, 100.0), true, Tick(0)), FrameId::System);
        let hub_pos = world.body_pose(body::CORRIN, Tick(0)).pos;
        let outside = Pose { frame: FrameId::System, pos: hub_pos + DVec3::X * 7_000.0, rot: DQuat::IDENTITY };
        assert_eq!(frame_for(&world, &outside, false, Tick(0)), FrameId::System);
    }

    #[test]
    fn the_ground_is_the_same_from_any_frame() {
        let (world, tick) = (World::tamber(), Tick(5000));
        let above = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(900.0, 1500.0, -400.0), rot: DQuat::IDENTITY };
        let here = ground_under(&world, &above, tick).unwrap();
        for frame in [FrameId::Body(body::ORU), FrameId::System] {
            let (p, _) = world.change_frame(&above, &Velocity::default(), frame, tick).unwrap();
            let there = ground_under(&world, &p, tick).unwrap();
            assert!((here.height - there.height).abs() < 0.01, "{} {}", here.height, there.height);
            let turned = p.rot.inverse() * there.normal;
            assert!(turned.distance(here.normal) < 1e-3, "{turned} {}", here.normal);
        }
        assert!(here.normal.y > 0.3);
    }
}

/// Ships in and round a home hangar, flown badly.
#[cfg(test)]
mod hangar_tests {
    use super::*;
    use crate::scene::scene;
    use glam::DQuat;
    use tl_core::Tick;
    use tl_world::body;

    const OUT: DVec3 = DVec3::NEG_Z;

    struct Yard {
        world: World,
        spec: ShipSpec,
        doors: AllDoors,
        home: Pose,
        moving: bool,
        tick: Tick,
    }

    /// The hangar with its door shut, just asked to open, or fully open.
    fn yard(asked: bool, open: bool) -> Yard {
        let mut doors = AllDoors::default();
        let place = &scene()[0].place;
        if asked {
            doors.0[0].set(place, "door_main_1", true);
        }
        if open {
            doors.0[0].put(place, "door_main_1", true);
        }
        Yard { world: World::tamber(), spec: ShipSpec::tern(), doors, home: crate::pads(body::CORRIN)[0], moving: asked, tick: Tick(0) }
    }

    impl Yard {
        /// A Tern this far from the middle of the pad, turned this much, in the hangar's axes.
        fn tern(&self, at: DVec3, yaw: f64) -> ShipState {
            let rot = self.home.rot * DQuat::from_rotation_y(yaw);
            ShipState::new(Pose { pos: self.home.pos + self.home.rot * at, rot, ..self.home }, &self.spec)
        }
        fn at(&self, s: &ShipState) -> DVec3 {
            self.home.rot.inverse() * (s.pose.pos - self.home.pos)
        }
        /// Pushes one way in the hangar's axes.
        fn fly(&mut self, s: &mut ShipState, way: DVec3, throttle: f64, seconds: f64) {
            for _ in 0..(seconds / TICK_DT) as u32 {
                let translate = s.pose.rot.inverse() * self.home.rot * way;
                self.steer(s, &PilotInput { translate, throttle, ..PilotInput::default() });
            }
        }
        fn steer(&mut self, s: &mut ShipState, i: &PilotInput) {
            self.tick.0 += 1;
            if self.moving {
                self.doors.0[0].step(&scene()[0].place, TICK_DT, |_| false);
            }
            let i = PilotInput { gear_down: true, lift_engines: true, ..*i };
            step_ship(s, &i, &self.spec, &self.world, &self.doors, self.tick);
        }
    }

    /// Stephen flew at the door while it was still opening, and four bumps wrecked his ship.
    #[test]
    fn a_beginner_who_flies_at_the_door_only_scrapes_the_ship() {
        for (what, asked, way, throttle) in [
            ("door still opening", true, OUT, 0.0),
            ("main engine, door still opening", true, OUT, 1.0),
            ("door shut", false, OUT, 0.0),
            ("main engine, door shut", false, OUT, 1.0),
            ("into the roof", false, DVec3::Y, 0.0),
            ("into the side", false, DVec3::X, 0.0),
        ] {
            let mut y = yard(asked, false);
            let mut s = y.tern(DVec3::Y * 8.0, 0.0);
            y.fly(&mut s, way, throttle, 8.0);
            assert!(s.hull > 0.7, "{what}: hull {}", s.hull);
        }
    }

    #[test]
    fn a_ship_that_rose_too_little_or_too_much_still_gets_out() {
        for up in [0.2, 0.5, 0.8, 1.2, 2.0] {
            let mut y = yard(false, true);
            let mut s = y.tern(DVec3::Y * (y.spec.standing_height() - 0.05), 0.0);
            y.fly(&mut s, DVec3::ZERO, 0.0, 1.0);
            y.fly(&mut s, DVec3::Y, 0.0, up);
            y.fly(&mut s, OUT, 0.0, 14.0);
            assert!(y.at(&s).z < -80.0 && s.hull > 0.9, "rose for {up} s: at {}, hull {}", y.at(&s), s.hull);
        }
    }

    #[test]
    fn a_dead_ship_on_its_side_stays_on_the_floor() {
        for (roll, pitch) in [(0.6, 0.0), (-0.9, 0.0), (1.4, 0.0), (3.0, 0.0), (0.0, 0.5), (0.5, -0.4)] {
            let mut y = yard(false, false);
            let mut s = y.tern(DVec3::Y * 6.0, 0.0);
            s.pose.rot *= DQuat::from_euler(glam::EulerRot::XYZ, pitch, 0.0, roll);
            (s.hull, s.fuel) = (0.0, 0.0);
            y.fly(&mut s, DVec3::ZERO, 0.0, 10.0);
            assert!(y.at(&s).y > 0.5 && y.at(&s).length() < 25.0, "rolled {roll}, nose {pitch}: at {}", y.at(&s));
        }
    }

    #[test]
    fn sliding_along_a_wall_and_leaning_on_it_costs_next_to_nothing() {
        let mut y = yard(false, false);
        let mut s = y.tern(DVec3::Y * 8.0, 0.0);
        s.vel.linear += y.home.rot * DVec3::new(10.0, 0.0, -3.0);
        y.fly(&mut s, DVec3::X, 0.0, 10.0);
        assert!(s.hull > 0.95, "hull {}", s.hull);
        let was = s.hull;
        y.fly(&mut s, DVec3::X, 0.0, 10.0);
        assert!(s.hull > was - 0.001, "leaning on it took {}", was - s.hull);
        let at = y.at(&s);
        y.fly(&mut s, DVec3::NEG_X, 0.0, 3.0);
        assert!(y.at(&s).distance(at) > 5.0, "cannot back away");
    }

    #[test]
    fn a_ship_off_centre_and_turned_gets_out_or_can_back_away() {
        std::thread::scope(|all| {
            for yaw in [-20.0f64, 0.0, 10.0, 30.0] {
                all.spawn(move || {
                    for x in [-8.0, -4.0, 0.0, 4.0, 8.0] {
                        let mut y = yard(false, true);
                        let mut s = y.tern(DVec3::new(x, 8.0, 0.0), yaw.to_radians());
                        y.fly(&mut s, OUT * 0.6, 0.0, 10.0);
                        let at = y.at(&s);
                        assert!(s.hull > 0.9, "{x} m off, {yaw} degrees: hull {}", s.hull);
                        if at.z > -80.0 {
                            y.fly(&mut s, DVec3::Z, 0.0, 6.0);
                            let back = y.at(&s).z - at.z;
                            assert!(back > 5.0, "{x} m off, {yaw} degrees: stuck at {at}, backed {back} m");
                        }
                    }
                });
            }
        });
    }

    #[test]
    fn a_ship_shoved_about_in_the_doorway_is_not_wrecked_and_hardly_ever_wedged() {
        // A ship 40 m long can jam itself across a 33 m doorway. That is what `/tow` is for.
        let wedged: usize = std::thread::scope(|all| {
            let parts: Vec<_> = (0..4u64).map(|part| {
                all.spawn(move || {
                    let mut wedged = 0;
                    let mut seed = part + 7;
                    let mut roll = || {
                        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
                        (seed >> 33) as f64 / (1u64 << 31) as f64 * 2.0 - 1.0
                    };
                    for run in 0..8 {
                        let mut y = yard(false, true);
                        let mut s = y.tern(DVec3::new(roll() * 4.0, 8.0, -15.0 + roll() * 5.0), roll() * 0.3);
                        for _ in 0..8 {
                            let translate = DVec3::new(roll(), roll() * 0.5, roll());
                            let i = PilotInput { translate, rotate: DVec3::new(roll() * 0.4, roll(), roll() * 0.3), ..PilotInput::default() };
                            for _ in 0..60 {
                                y.steer(&mut s, &i);
                            }
                        }
                        assert!(s.hull > 0.2, "{part}.{run}: hull {}", s.hull);
                        let at = y.at(&s);
                        let best = [DVec3::Z, OUT, DVec3::X, DVec3::NEG_X, DVec3::Y].into_iter().map(|way| {
                            let mut s = s.clone();
                            y.fly(&mut s, way, 0.0, 6.0);
                            y.at(&s).distance(at)
                        });
                        let best = best.fold(0.0, f64::max);
                        wedged += usize::from(best < 5.0);
                    }
                    wedged
                })
            }).collect();
            parts.into_iter().map(|p| p.join().unwrap()).sum()
        });
        assert!(wedged <= 1, "{wedged} of 32 wedged");
    }

    #[test]
    fn two_ships_in_a_hangar_doorway_stay_out_of_the_walls_and_each_other() {
        for (what, x, turn, speed, side) in [
            ("nudged out", 0.0f64, 0.0, 4.0, 0.0f64),
            ("rammed out", 0.0, 0.0, 40.0, 0.0),
            ("against the frame", 6.0, 0.6, 25.0, 0.0),
            ("jammed across", 0.0, 1.5, 40.0, 0.0),
            ("pinned to the wall", 5.0, 1.5, 0.0, 30.0),
        ] {
            let mut y = yard(false, true);
            let mut a = y.tern(DVec3::new(x, 8.0, -28.0), turn);
            let mut b = y.tern(DVec3::new(x - side.min(1.0) * 8.0, 8.0, if side > 0.0 { -28.0 } else { 14.0 }), if side > 0.0 { turn } else { 0.0 });
            let push = y.home.rot * DVec3::new(side, 0.0, -speed);
            b.vel.linear += push;
            for n in 0..240 {
                let go = PilotInput { translate: if n < 120 { b.pose.rot.inverse() * push.normalize() } else { DVec3::ZERO }, ..PilotInput::default() };
                y.steer(&mut a, &PilotInput::default());
                y.steer(&mut b, &go);
                let from = [y.at(&a), y.at(&b)];
                crate::keep_apart(&y.world, &y.doors, (&mut a, &y.spec), (&mut b, &y.spec), y.tick);
                for (s, from) in [&a, &b].into_iter().zip(from) {
                    let frame = scene()[0].pose.frame;
                    let here = y.world.change_frame(&s.pose, &Velocity::default(), frame, y.tick).unwrap().0;
                    let deep = crate::hull::deep_in(&scene()[0], &y.doors.0[0], &here, &y.spec);
                    assert!(deep < 0.3, "{what}: {deep:.2} m into a wall at {} after {n} ticks", y.at(s));
                    assert!(y.at(s).distance(from) < 2.0, "{what}: thrown {:.1} m in a tick", y.at(s).distance(from));
                }
            }
            println!("{what}: {} and {}, hulls {:.2} {:.2}", y.at(&a), y.at(&b), a.hull, b.hull);
            assert!(a.hull > 0.5 && b.hull > 0.5, "{what}: {} {}", a.hull, b.hull);
        }
    }
}
