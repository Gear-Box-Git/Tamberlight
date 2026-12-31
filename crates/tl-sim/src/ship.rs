use crate::frames::{change_ship_frame, frame_for};
use crate::hull::{stop_at_rocks, stop_at_walls, AllDoors};
use crate::scene::indoors;
use glam::DVec3;
use tl_core::{ship::PilotInput, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{Ground, ShipSpec, ShipState};
use tl_world::{Env, Environment, World};

/// Moves a ship from the tick before `tick` to `tick`.
pub fn step_ship(ship: &mut ShipState, input: &PilotInput, spec: &ShipSpec, world: &World, doors: &AllDoors, tick: Tick) {
    let mut env = world.sample(&ship.pose, tick);
    env.ground = land_under(world, &ship.pose, tick);
    let land = env.ground;
    indoors(world, &ship.pose, &mut env, tick);
    if env.ground == land {
        env.ground = land.map(|g| under_feet(world, &ship.pose, spec, g, tick));
    }
    let from = ship.pose.pos;
    tl_flight::step(ship, input, &env, spec, TICK_DT);
    stop_at_walls(world, doors, ship, from, spec, tick);
    stop_at_rocks(world, ship, from, spec, tick);
    let to = frame_for(world, &ship.pose, ship.burn.is_some(), tick);
    change_ship_frame(world, ship, to, tick);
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

/// What a ship does with nobody at the controls: levers stay where they were, sticks centre
/// and the main engines stop.
pub fn coasting(last: &PilotInput) -> PilotInput {
    PilotInput { translate: DVec3::ZERO, rotate: DVec3::ZERO, throttle: 0.0, ..*last }
}

/// Close enough that the client's guess can stand.
pub fn ships_agree(a: &ShipState, b: &ShipState) -> bool {
    a.pose.frame == b.pose.frame
        && a.pose.pos.distance(b.pose.pos) < 0.01
        && a.vel.linear.distance(b.vel.linear) < 0.01
        && a.vel.angular.distance(b.vel.angular) < 0.001
        && a.pose.rot.dot(b.pose.rot).abs() > 1.0 - 1.0e-7
        && (a.fuel - b.fuel).abs() < 1.0
        && a.visible.mode == b.visible.mode
        && a.landing.is_some() == b.landing.is_some()
        && a.docking.map(|d| d.let_go) == b.docking.map(|d| d.let_go)
        && a.held == b.held
        && a.burn.is_some() == b.burn.is_some()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::pad_target;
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
        for (i, home) in crate::pads(body::CORRIN).into_iter().enumerate() {
            let mut doors = AllDoors::default();
            let (gone, s) = leave(home, &doors);
            assert!((-20.0..-5.0).contains(&gone.z), "hangar {i}: went {gone} with the door shut");
            assert!(s.hull > 0.8);

            let place = &scene()[i].place;
            doors.0[i].use_point(place, "door_main_1");
            (0..30 * 15).for_each(|_| drop(doors.0[i].step(place, TICK_DT, |_| false)));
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
