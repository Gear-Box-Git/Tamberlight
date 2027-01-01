//! Where a long burn to a place ends, and whether the way there is clear.

use crate::change_ship_frame;
use glam::{DQuat, DVec3};
use tl_core::{FrameId, Pose, Tick, Velocity, TICK_HZ};
use tl_flight::{
    burn::{duration, line_meets, Obstacle, PlotError, STRAY},
    Burn, ShipSpec, ShipState,
};
use tl_world::{body, data::Kind, Environment, World};

/// Metres above the top of the air at which a burn ends: near enough to be in the moon's frame.
const ABOVE_AIR: f64 = 4_000.0;
/// A burn to a station ends this far from it.
const OFF_STATION: f64 = 5_000.0;
/// The ship arrives over the town it asked for, unless that is further round the moon than this
/// from where it comes from. Then it ends as near as it can without going through the moon.
const ROUND: f64 = 80.0;

/// A burn passes stations no nearer than this to their edge, metres.
const PASSING: f64 = 2_000.0;

/// Ships in neighbouring lanes arrive this far apart, metres, and there are this many lanes.
const LANE: f64 = 300.0;
const LANES: u64 = 512;

/// Where a lane ends, seen along the way in: sunflower seeds, evenly spread over a few kilometres.
fn lane_end(lane: u64) -> (f64, f64) {
    let n = (lane % LANES) as f64;
    let (sin, cos) = (n * 2.399_963_229_728_653).sin_cos();
    (sin * LANE * n.sqrt(), cos * LANE * n.sqrt())
}

/// Plots a burn from where the ship is to a body, town or station, and gives it to the ship.
/// The pilot then lines up and opens the throttle. On an error nothing changes.
pub fn plot_burn(world: &World, ship: &mut ShipState, spec: &ShipSpec, to: u16, tick: Tick) -> Result<(), PlotError> {
    plot_burn_in(world, ship, spec, to, 0, tick)
}

/// The same for one ship among many. Friends set off together, and without a `lane` for each, any
/// number of its own, they would all stop at one point in the sky.
pub fn plot_burn_in(world: &World, ship: &mut ShipState, spec: &ShipSpec, to: u16, lane: u64, tick: Tick) -> Result<(), PlotError> {
    let still = Velocity::default();
    let place = world.body(to).filter(|b| b.id != body::TAMBER).ok_or(PlotError::TooClose)?;
    let (here, vel) = world.change_frame(&ship.pose, &ship.vel, FrameId::System, tick).ok_or(PlotError::TooClose)?;
    // What a ship must not burn through.
    let solid = |id: u16| world.body(id).map_or(0.0, |b| b.radius + b.air.map_or(0.0, |a| a.top));
    // A town means the moon it stands on.
    let spot = world.body_pose(to, tick).pos;
    let under = world.nearest_body(spot, tick).filter(|m| spot.distance(world.body_pose(*m, tick).pos) < solid(*m));
    let moon = under.and_then(|m| world.body(m)).unwrap_or(place);
    let away = here.pos.distance(world.body_pose(moon.id, tick).pos);
    let arrive = Tick(tick.0 + (duration(away, spec.drive.speed) * f64::from(TICK_HZ)) as u64);
    let centre = world.body_pose(moon.id, arrive).pos;
    let back = (here.pos - centre).normalize_or(DVec3::Y);
    let (mut way, mut reach) = (back, solid(moon.id) + ABOVE_AIR);
    if moon.id != place.id {
        let over = (world.body_pose(place.id, arrive).pos - centre).normalize_or(back);
        let angle = back.angle_between(over);
        let held = angle.min(ROUND.to_radians());
        way = DQuat::from_axis_angle(back.cross(over).normalize_or(back.any_orthonormal_vector()), held) * back;
    } else if moon.gravity.is_none() {
        reach = OFF_STATION;
    }
    let (x, y) = way.any_orthonormal_pair();
    let over = |lane: u64| {
        let (a, b) = lane_end(lane);
        centre + way * reach + x * a + y * b
    };
    // The next lane along if a station hangs in this one.
    let stations: Vec<_> = world.bodies().iter().filter(|b| b.kind == Kind::Station).map(|b| (world.body_pose(b.id, arrive).pos, b.radius + PASSING)).collect();
    let empty = |at: DVec3| stations.iter().all(|(s, r)| s.distance(at) > *r);
    let pos = (lane..lane + LANES).map(over).find(|at| empty(*at)).unwrap_or_else(|| over(lane));
    // Left standing over the ground, which turns with the moon.
    let end = Pose { frame: FrameId::System, pos, rot: DQuat::IDENTITY };
    let frame = FrameId::Body(moon.id);
    let (at, _) = world.change_frame(&end, &still, frame, arrive).ok_or(PlotError::TooClose)?;
    let (_, end_vel) = world.change_frame(&at, &still, FrameId::System, arrive).ok_or(PlotError::TooClose)?;

    let round = world.bodies().iter().filter(|b| b.gravity.is_some() || b.id == body::TAMBER);
    let obstacles: Vec<Obstacle> = round
        .map(|b| {
            let pos = world.body_pose(b.id, tick).pos;
            // Room to wander while lining up, except round the two ends, which are close on purpose.
            let room = (here.pos.distance(pos) - solid(b.id) - 1.0).min(if b.id == moon.id { ABOVE_AIR / 2.0 } else { STRAY });
            Obstacle { pos, radius: solid(b.id) + room.max(0.0) }
        })
        .collect();
    let mut burn = Burn::plot(here.pos, vel.linear, end.pos, end_vel.linear, spec, ship.fuel, &obstacles)?;
    bend_clear(world, &mut burn, &obstacles, tick);
    change_ship_frame(world, ship, FrameId::System, tick);
    ship.burn = Some(burn);
    Ok(())
}

/// Takes a route round the stations and the belt as well as round `moons`, if there is a way.
fn bend_clear(world: &World, burn: &mut Burn, moons: &[Obstacle], tick: Tick) {
    let ends = |pos: DVec3| burn.from.distance(pos).min(burn.to.distance(pos)) - 100.0;
    let stations = world.bodies().iter().filter(|b| b.kind == Kind::Station).map(|b| {
        let pos = world.body_pose(b.id, tick).pos;
        Obstacle { pos, radius: (b.radius + PASSING).min(ends(pos)).max(0.0) }
    });
    let solid: Vec<Obstacle> = moons.iter().copied().chain(stations).collect();
    let meets = |a, b| solid.iter().position(|o| line_meets(a, b, o));
    // No way round the belt for one who sets off from inside it, or goes there.
    let belt = world.belt().filter(|b| b.gap(burn.from) > 0.0 && b.gap(burn.to) > 0.0);
    let past_belt = |a, b| meets(a, b).or_else(|| belt.is_some_and(|r| r.meets(a, b)).then_some(solid.len()));
    if burn.go_round(past_belt).is_err() {
        // Then past the rest at least. On an error the route stays clear of the moons.
        let _ = burn.go_round(meets);
    }
}

/// Once the drive has lit: the ship may have moved a good way since the route was plotted.
pub(crate) fn bend_again(world: &World, ship: &mut ShipState, tick: Tick) {
    let Some(mut burn) = ship.burn else { return };
    let moons: Vec<_> = world.bodies().iter().filter(|b| b.gravity.is_some()).map(|b| {
        let pos = world.body_pose(b.id, tick).pos;
        let solid = b.radius + b.air.map_or(0.0, |a| a.top);
        Obstacle { pos, radius: (solid + ABOVE_AIR / 2.0).min(burn.from.distance(pos).min(burn.to.distance(pos)) - 1.0) }
    }).collect();
    bend_clear(world, &mut burn, &moons, tick);
    ship.burn = Some(burn);
}

/// Forgets a plotted burn, or drops out of one under way.
pub fn clear_burn(ship: &mut ShipState) {
    if let Some(t) = ship.burn.take().and_then(|b| b.elapsed.map(|t| b.drift(t))) {
        ship.vel.linear = t;
        ship.vel.angular = DVec3::ZERO;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{step_ship, AllDoors};
    use tl_core::ship::{FlightMode, PilotInput};

    fn leaving_corrin(world: &World) -> ShipState {
        let hub = world.body_pose(body::CORRIN, Tick(0));
        let mut s = ShipState::new(Pose { frame: FrameId::System, pos: hub.pos + DVec3::Z * 9_000.0, rot: DQuat::IDENTITY }, &ShipSpec::tern());
        s.vel.linear = DVec3::new(30.0, 0.0, 60.0);
        s
    }

    /// Flies a plotted burn the way a pilot would, and gives the ticks it took.
    fn burn(world: &World, s: &mut ShipState, tick: &mut Tick) -> u64 {
        let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
        let start = tick.0;
        while s.burn.is_some() {
            tick.0 += 1;
            step_ship(s, &go, &ShipSpec::tern(), world, &AllDoors::default(), *tick);
            assert!(tick.0 - start < 30 * 700, "never arrived");
        }
        tick.0 - start
    }

    #[test]
    fn a_burn_from_corrin_ends_over_oru_and_another_comes_back() {
        let world = World::tamber();
        // Vantry goes round with Oru, so try all through a day.
        for hour in 0..5 {
            let mut tick = Tick(hour * 9_000 * 30 / 5);
            let mut s = leaving_corrin(&world);
            plot_burn(&world, &mut s, &ShipSpec::tern(), body::VANTRY, tick).unwrap();
            let took = burn(&world, &mut s, &mut tick);
            assert!(took > 30 * 120);
            assert_eq!(s.pose.frame, FrameId::Body(body::ORU), "hour {hour}");
            let oru = world.body(body::ORU).unwrap();
            let up = s.pose.pos.length() - oru.radius;
            assert!((9.0e4..9.6e4).contains(&up), "hour {hour}: ended {up} up");
            assert!(s.vel.linear.length() < 5.0, "hour {hour}: moving {} over the ground", s.vel.linear);
            assert!(s.hull > 0.999);

            plot_burn(&world, &mut s, &ShipSpec::tern(), body::CORRIN, tick).unwrap();
            burn(&world, &mut s, &mut tick);
            assert_eq!(s.pose.frame, FrameId::Body(body::CORRIN), "hour {hour}");
            assert!((s.pose.pos.length() - OFF_STATION).abs() < 100.0);
        }
    }

    #[test]
    fn ships_that_set_off_together_arrive_apart() {
        let world = World::tamber();
        for to in [body::VANTRY, body::CORRIN, body::SILL] {
            let mut start = leaving_corrin(&world);
            if to == body::CORRIN {
                start.pose.pos = world.body_pose(body::ORU, Tick(0)).pos - DVec3::X * 6.0e5;
            }
            let ends: Vec<DVec3> = (0..LANES).map(|lane| {
                let mut s = start.clone();
                plot_burn_in(&world, &mut s, &ShipSpec::tern(), to, lane, Tick(0)).unwrap();
                s.burn.unwrap().to
            }).collect();
            for (i, a) in ends.iter().enumerate() {
                let near = ends[..i].iter().map(|b| b.distance(*a)).fold(f64::INFINITY, f64::min);
                assert!(near > 200.0, "to {to}: lane {i} ends {near:.0} m from another");
                assert!(a.distance(ends[0]) < 8_000.0);
            }
        }
    }

    #[test]
    fn burns_that_cannot_work_are_refused_and_change_nothing() {
        let world = World::tamber();
        let mut s = leaving_corrin(&world);
        let before = s.clone();
        let plot = |s: &mut ShipState, to| plot_burn(&world, s, &ShipSpec::tern(), to, Tick(0));
        assert_eq!(plot(&mut s, body::CORRIN), Err(PlotError::TooClose));
        assert_eq!(plot(&mut s, body::TAMBER), Err(PlotError::TooClose));
        assert_eq!(plot(&mut s, 999), Err(PlotError::TooClose));
        s.fuel = 10.0;
        assert_eq!(plot(&mut s, body::VANTRY), Err(PlotError::NotEnoughFuel));
        s.fuel = before.fuel;
        assert_eq!(s, before);
        // Behind Oru, its own moon is in the way to Corrin, too close to go round.
        let (oru, hub) = (world.body_pose(body::ORU, Tick(0)).pos, world.body_pose(body::CORRIN, Tick(0)).pos);
        s.pose.pos = oru + (oru - hub).normalize() * 3.0e5;
        assert!(matches!(plot(&mut s, body::CORRIN), Err(PlotError::Blocked(_))));
    }

    /// From everywhere a ship may set off, to everywhere, with the ship drifting before the drive lights.
    #[test]
    fn burns_go_round_moons_stations_and_the_belt() {
        let world = World::with_sites();
        world.open_belt();
        let belt = world.belt().unwrap();
        let spec = ShipSpec::tern();
        let places: Vec<_> = world.bodies().iter().filter(|b| matches!(b.kind, Kind::Moon | Kind::Station) && b.id != body::CORRIN_RIM).collect();
        let (mut bad, mut bent, mut all) = (Vec::new(), 0, 0);
        for (n, from) in places.iter().enumerate() {
            let out = DQuat::from_rotation_y(n as f64) * DVec3::new(0.7, 0.3, 0.6).normalize();
            let at = world.body_pose(from.id, Tick(0)).pos + out * (from.radius + from.air.map_or(1_500.0, |a| a.top + 9_000.0));
            for to in &places {
                let mut s = ShipState::new(Pose { frame: FrameId::System, pos: at, rot: DQuat::IDENTITY }, &spec);
                s.fuel = 1.0e9;
                match plot_burn(&world, &mut s, &spec, to.id, Tick(0)) {
                    // Refused is safe too: the moon it hangs over is in the way.
                    Err(PlotError::TooClose) => continue,
                    Err(PlotError::Blocked(_)) if from.kind == Kind::Moon => continue,
                    Err(e) => bad.push(format!("{} to {}: {e:?}", from.name, to.name)),
                    Ok(()) => {}
                }
                let Some(mut b) = s.burn else { continue };
                // Lit a few kilometres from where it was plotted.
                b.from += out * 4_000.0;
                s.burn = Some(b);
                bend_again(&world, &mut s, Tick(0));
                let b = s.burn.unwrap();
                all += 1;
                bent += usize::from(b.bend != DVec3::ZERO);
                let path: Vec<_> = (0..=3000).map(|i| b.at(b.duration * f64::from(i) / 3000.0).0).collect();
                for o in world.bodies().iter().filter(|o| matches!(o.kind, Kind::Moon | Kind::Station)) {
                    let (pos, solid) = (world.body_pose(o.id, Tick(0)).pos, o.radius + o.air.map_or(200.0, |a| a.top));
                    if path.windows(2).any(|w| line_meets(w[0], w[1], &Obstacle { pos, radius: solid })) {
                        bad.push(format!("{} to {} goes through {}", from.name, to.name, o.name));
                    }
                }
                if belt.gap(b.from) > 0.0 && belt.gap(b.to) > 0.0 && path.windows(2).any(|w| belt.meets(w[0], w[1])) {
                    bad.push(format!("{} to {} goes through the belt", from.name, to.name));
                }
            }
        }
        println!("{bent} of {all} bent");
        assert!(bad.is_empty() && bent > 0, "{} of {all}\n{}", bad.len(), bad.join("\n"));
    }

    #[test]
    fn dropping_out_leaves_ordinary_speed() {
        let world = World::tamber();
        let mut tick = Tick(0);
        let mut s = leaving_corrin(&world);
        let slow = s.vel.linear.length();
        plot_burn(&world, &mut s, &ShipSpec::tern(), body::ORU, tick).unwrap();
        let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
        for _ in 0..30 * 90 {
            tick.0 += 1;
            step_ship(&mut s, &go, &ShipSpec::tern(), &world, &AllDoors::default(), tick);
        }
        assert!(s.vel.linear.length() > 1.0e4, "under way");
        clear_burn(&mut s);
        assert!(s.burn.is_none() && s.vel.linear.length() < slow + 200.0, "{}", s.vel.linear);
    }
}
