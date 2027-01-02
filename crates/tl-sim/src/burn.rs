//! Where a long burn to a place ends, and whether the way there is clear.

use crate::{change_ship_frame, meet::Other};
use glam::{DQuat, DVec3};
use tl_core::{FrameId, Pose, Tick, Velocity, TICK_DT, TICK_HZ};
use tl_flight::{
    burn::{duration, line_meets, Obstacle, PlotError, SHORT, STRAY},
    Burn, ShipSpec, ShipState,
};
use tl_world::{body, data::{Body, Kind}, Environment, World};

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
    plot_burn_over(world, ship, spec, to, None, lane, tick)
}

/// The same to a moon, ending over a spot of its ground that is given in the moon's own frame.
pub fn plot_burn_over(world: &World, ship: &mut ShipState, spec: &ShipSpec, to: u16, spot: Option<DVec3>, lane: u64, tick: Tick) -> Result<(), PlotError> {
    plot_across(world, ship, spec, to, spot, lane, tick).map(|_| ())
}

/// The same, and gives the two directions in which the lanes lie side by side at its end.
fn plot_across(world: &World, ship: &mut ShipState, spec: &ShipSpec, to: u16, spot: Option<DVec3>, lane: u64, tick: Tick) -> Result<(DVec3, DVec3), PlotError> {
    let still = Velocity::default();
    let place = world.body(to).filter(|b| b.id != body::TAMBER).ok_or(PlotError::TooClose)?;
    let (here, vel) = world.change_frame(&ship.pose, &ship.vel, FrameId::System, tick).ok_or(PlotError::TooClose)?;
    // A town means the moon it stands on.
    let town = world.body_pose(to, tick).pos;
    let under = world.nearest_body(town, tick).filter(|m| town.distance(world.body_pose(*m, tick).pos) < world.body(*m).map_or(0.0, solid));
    let moon = under.and_then(|m| world.body(m)).unwrap_or(place);
    let away = here.pos.distance(world.body_pose(moon.id, tick).pos);
    let arrive = Tick(tick.0 + (duration(away, spec.drive.speed) * f64::from(TICK_HZ)) as u64);
    let centre = world.body_pose(moon.id, arrive).pos;
    let back = (here.pos - centre).normalize_or(DVec3::Y);
    let (mut way, mut reach) = (back, solid(moon) + ABOVE_AIR);
    let spot = spot.map(|p| world.body_pose(moon.id, arrive).rot * p);
    let town = (moon.id != place.id).then(|| world.body_pose(place.id, arrive).pos - centre);
    if let Some(over) = spot.or(town) {
        let over = over.normalize_or(back);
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

    let moons = in_the_way(world, here.pos, Some(moon.id), tick);
    let mut burn = Burn::plot(here.pos, vel.linear, end.pos, end_vel.linear, spec, ship.fuel, &moons)?;
    bend_clear(world, &mut burn, &moons, &[], tick);
    change_ship_frame(world, ship, FrameId::System, tick);
    ship.burn = Some(burn);
    Ok((x, y))
}

/// Takes a route round the stations and the belt as well as round `moons`, if there is a way.
fn bend_clear(world: &World, burn: &mut Burn, moons: &[Obstacle], more: &[Obstacle], tick: Tick) {
    let ends = |pos: DVec3| burn.from.distance(pos).min(burn.to.distance(pos)) - 100.0;
    let stations = world.bodies().iter().filter(|b| b.kind == Kind::Station).map(|b| {
        let pos = world.body_pose(b.id, tick).pos;
        Obstacle { pos, radius: (b.radius + PASSING).min(ends(pos)).max(0.0) }
    });
    let solid: Vec<Obstacle> = moons.iter().chain(more).copied().chain(stations).collect();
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
    bend_round(world, ship, &[], tick);
}

/// Lays a course, or one that has just begun, round `more` as well if it would run into any of it. Each is
/// made smaller where an end of the course lies in it. Says whether there was anything to go round.
pub fn bend_past(world: &World, ship: &mut ShipState, more: &[Obstacle], tick: Tick) -> bool {
    const PIECES: usize = 48;
    let Some(burn) = ship.burn else { return false };
    let more: Vec<_> = more.iter().map(|o| Obstacle { radius: o.radius.min(burn.from.distance(o.pos).min(burn.to.distance(o.pos)) - 1.0), ..*o }).filter(|o| o.radius > 0.0).collect();
    let at = |i: usize| burn.at(burn.duration * i as f64 / PIECES as f64).0;
    let meets = (0..PIECES).any(|i| more.iter().any(|o| line_meets(at(i), at(i + 1), o)));
    if meets {
        bend_round(world, ship, &more, tick);
    }
    meets
}

fn bend_round(world: &World, ship: &mut ShipState, more: &[Obstacle], tick: Tick) {
    let Some(mut burn) = ship.burn else { return };
    let moons: Vec<_> = world.bodies().iter().filter(|b| b.gravity.is_some()).map(|b| {
        let pos = world.body_pose(b.id, tick).pos;
        let solid = b.radius + b.air.map_or(0.0, |a| a.top);
        Obstacle { pos, radius: (solid + ABOVE_AIR / 2.0).min(burn.from.distance(pos).min(burn.to.distance(pos)) - 1.0) }
    }).collect();
    bend_clear(world, &mut burn, &moons, more, tick);
    ship.burn = Some(burn);
}

/// What a ship must not burn through: the radius of a body, with its air.
fn solid(b: &Body) -> f64 {
    b.radius + b.air.map_or(0.0, |a| a.top)
}

/// Whatever is round and could be flown into, in the order that `PlotError::Blocked` counts them.
fn round(world: &World) -> impl Iterator<Item = &Body> {
    world.bodies().iter().filter(|b| b.gravity.is_some() || b.id == body::TAMBER)
}

fn in_the_way(world: &World, from: DVec3, to: Option<u16>, tick: Tick) -> Vec<Obstacle> {
    round(world)
        .map(|b| {
            let pos = world.body_pose(b.id, tick).pos;
            // Room to wander while lining up, except round the two ends, which are close on purpose.
            let room = (from.distance(pos) - solid(b) - 1.0).min(if Some(b.id) == to { ABOVE_AIR / 2.0 } else { STRAY });
            Obstacle { pos, radius: solid(b) + room.max(0.0) }
        })
        .collect()
}

/// A way to somewhere, as `plot_course` found it. The first burn of it is the ship's.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Course {
    /// All its burns together.
    pub seconds: f64,
    /// Where the first burn ends, in the frame of the body that it goes round. From there the course has to be
    /// plotted again. `None` when one burn is enough.
    pub round: Option<(u16, DVec3)>,
    /// The two directions in which the lanes lie side by side where the first burn ends.
    pub across: (DVec3, DVec3),
}

/// Plots a burn, or when a moon or a planet is in the way, the first of two that go round it. Without this a
/// ship on the far side of a moon would have to fly half way round it before it could go anywhere.
pub fn plot_course(world: &World, ship: &mut ShipState, spec: &ShipSpec, to: u16, spot: Option<DVec3>, lane: u64, tick: Tick) -> Result<Course, PlotError> {
    let blocked = match plot_across(world, ship, spec, to, spot, lane, tick) {
        Ok(across) => return Ok(Course { seconds: ship.burn.map_or(0.0, |b| b.duration), round: None, across }),
        Err(PlotError::Blocked(n)) => n,
        Err(e) => return Err(e),
    };
    let still = Velocity::default();
    let around = round(world).nth(blocked).ok_or(PlotError::Blocked(blocked))?;
    let (here, vel) = world.change_frame(&ship.pose, &ship.vel, FrameId::System, tick).ok_or(PlotError::TooClose)?;
    let centre = world.body_pose(around.id, tick).pos;
    let size = solid(around) + STRAY;
    let ahead = (world.body_pose(to, tick).pos - centre).normalize_or(DVec3::Y);
    // Sideways out of its shadow, first towards the side on which the ship is already.
    let x = (here.pos - centre).reject_from(ahead).normalize_or(ahead.any_orthonormal_vector());
    let y = ahead.cross(x);
    let (a, b) = lane_end(lane);
    let (mut best, mut short) = (None::<(Course, Burn)>, false);
    for (out, back) in [(1.6, 0.0), (1.6, 1.5), (3.0, 0.0), (3.0, 1.5)] {
        for turn in 0..8 {
            let (sin, cos) = (f64::from(turn) * std::f64::consts::FRAC_PI_4).sin_cos();
            let side = x * cos + y * sin;
            let aside = side * (size * out + a) - ahead * (size * back + b);
            let secs = duration(here.pos.distance(centre + aside), spec.drive.speed);
            let then = Tick(tick.0 + (secs * f64::from(TICK_HZ)) as u64);
            let end = Pose { frame: FrameId::System, pos: world.body_pose(around.id, then).pos + aside, rot: DQuat::IDENTITY };
            let Some((at, _)) = world.change_frame(&end, &still, FrameId::Body(around.id), then) else { continue };
            let Some((_, end_vel)) = world.change_frame(&at, &still, FrameId::System, then) else { continue };
            let obstacles = in_the_way(world, here.pos, None, tick);
            let first = match Burn::plot(here.pos, vel.linear, end.pos, end_vel.linear, spec, ship.fuel, &obstacles) {
                Ok(mut b) => {
                    bend_clear(world, &mut b, &obstacles, &[], tick);
                    b
                }
                Err(e) => {
                    short |= e == PlotError::NotEnoughFuel;
                    continue;
                }
            };
            let mut next = ShipState { pose: at, vel: still, fuel: ship.fuel - first.fuel(spec), burn: None, ..ship.clone() };
            match plot_burn_over(world, &mut next, spec, to, spot, lane, then) {
                Ok(()) => {
                    let seconds = first.duration + next.burn.map_or(0.0, |b| b.duration);
                    if best.is_none_or(|(c, _)| seconds < c.seconds) {
                        best = Some((Course { seconds, round: Some((around.id, at.pos)), across: (side, -ahead) }, first));
                    }
                }
                Err(e) => short |= e == PlotError::NotEnoughFuel,
            }
        }
    }
    let (mut course, mut first) = best.ok_or(if short { PlotError::NotEnoughFuel } else { PlotError::Blocked(blocked) })?;
    let straight = first.duration;
    bend_clear(world, &mut first, &in_the_way(world, here.pos, None, tick), &[], tick);
    course.seconds += first.duration - straight;
    change_ship_frame(world, ship, FrameId::System, tick);
    ship.burn = Some(first);
    Ok(course)
}

/// Whether a ship has come to the end of the first burn of a course, and can go on with the next.
pub fn is_round(world: &World, ship: &ShipState, round: (u16, DVec3), tick: Tick) -> bool {
    let here = world.change_frame(&ship.pose, &ship.vel, FrameId::Body(round.0), tick);
    here.is_some_and(|(p, _)| p.pos.distance(round.1) < 5_000.0)
}

/// Room between a ship that arrives and one that stands where it is going, metres.
const ARRIVING: f64 = 40.0;
/// How far ahead it looks for that, seconds.
const AHEAD: f64 = 0.3;

/// Ends a burn that is almost over just short of a ship that stands in the way. Otherwise the drive
/// would put one inside the other.
pub(crate) fn stop_short(world: &World, ship: &mut ShipState, spec: &ShipSpec, others: &[Other], tick: Tick) {
    let Some((burn, t)) = ship.burn.and_then(|b| Some((b, b.elapsed?))) else { return };
    if burn.duration - t >= SHORT {
        return;
    }
    let (here, next) = (burn.at(t).0, burn.at(t + AHEAD).0);
    let in_way = |o: &Other| {
        let Some((there, _)) = world.change_frame(&o.pose, &o.vel, FrameId::System, tick) else { return false };
        let room = (spec.size.length() + o.spec.size.length()) / 2.0 + ARRIVING;
        // One it is leaving behind does not count.
        (there.pos - here).dot(next - here) > 0.0 && line_meets(here, next, &Obstacle { pos: there.pos, radius: room })
    };
    if others.iter().any(in_way) {
        ship.burn = None;
        ship.vel.linear = burn.to_vel;
        ship.vel.angular = DVec3::ZERO;
    }
}

/// Least room between two ships under way, metres.
const LANE_ROOM: f64 = 400.0;
/// How far a route may swing out further to leave that, metres. Less than the room it keeps from moons and stations.
const ASIDE: [f64; 3] = [600.0, 1_200.0, 1_800.0];
/// Two are looked at this many seconds apart, and closer where they come this near to each other, metres.
const LOOKS: f64 = 2.0;
const NEAR: f64 = 20_000.0;

/// The nearest two burns under way come to each other from now on.
fn nearest(a: &Burn, b: &Burn) -> f64 {
    let (Some(ta), Some(tb)) = (a.elapsed, b.elapsed) else { return f64::INFINITY };
    let left = (a.duration - ta).min(b.duration - tb).max(0.0);
    let apart = |s: f64| a.at(ta + s).0 - b.at(tb + s).0;
    // Over a short time each goes by the other in a straight line.
    let pass = |from: DVec3, to: DVec3| {
        let step = to - from;
        (from + step * (-from.dot(step) / step.length_squared().max(1e-9)).clamp(0.0, 1.0)).length()
    };
    let steps = (left / LOOKS).ceil().max(1.0) as u32;
    let (mut least, mut was) = (f64::INFINITY, apart(0.0));
    for i in 1..=steps {
        let (end, start) = (left * f64::from(i) / f64::from(steps), left * f64::from(i - 1) / f64::from(steps));
        let now = apart(end);
        let mut near = pass(was, now);
        if near < NEAR {
            let parts = (0..=20).map(|k| apart(start + (end - start) * f64::from(k) / 20.0)).collect::<Vec<_>>();
            near = parts.windows(2).map(|w| pass(w[0], w[1])).fold(f64::INFINITY, f64::min);
        }
        least = least.min(near);
        was = now;
    }
    least
}

/// Ships whose drives have just lit swing out a little if they would meet one that is under way.
/// Call it after every ship has moved for the tick.
pub fn part_burns<'a>(ships: impl Iterator<Item = &'a mut ShipState>) {
    let mut under_way: Vec<_> = ships.filter(|s| s.burn.is_some_and(|b| b.elapsed.is_some())).collect();
    for i in 0..under_way.len() {
        let Some(mine) = under_way[i].burn.filter(|b| b.elapsed.is_some_and(|t| t < TICK_DT * 1.5)) else { continue };
        let others: Vec<Burn> = under_way.iter().enumerate().filter(|(j, _)| *j != i).filter_map(|(_, s)| s.burn).collect();
        let room = |b: &Burn| others.iter().map(|o| nearest(b, o)).fold(f64::INFINITY, f64::min);
        let (mut best, mut most) = (mine, room(&mine));
        let (x, y) = mine.direction().any_orthonormal_pair();
        for (aside, turn) in ASIDE.into_iter().flat_map(|a| (0..8).map(move |k| (a, k))) {
            if most >= LANE_ROOM {
                break;
            }
            let (s, c) = (f64::from(turn) * std::f64::consts::FRAC_PI_4).sin_cos();
            let other = Burn { bend: mine.bend + (x * c + y * s) * aside, ..mine };
            let r = room(&other);
            if r > most + 1.0 {
                (best, most) = (other, r);
            }
        }
        under_way[i].burn = Some(best);
    }
}

/// Ships in one shell arrive no further apart than this, metres.
pub const TOGETHER: f64 = 800.0;
/// Least room between them on the way, however small they are, metres.
const SHELL_ROOM: f64 = 150.0;

/// A ship in the same shell, as seen from the one that leads: where it is, where it will arrive, and the room
/// it needs to ours. The leader is the first of them, with nothing for both.
#[derive(Clone, Copy, Debug)]
pub struct Beside {
    pub from: DVec3,
    pub to: DVec3,
    pub room: f64,
}

/// Room between the middles of two ships that fly in one shell, metres.
pub fn shell_room(a: &ShipSpec, b: &ShipSpec) -> f64 {
    ((a.size.length() + b.size.length()) / 2.0 + ARRIVING + 20.0).max(SHELL_ROOM)
}

/// A place beside the ship that leads, for one that is `from` off her now: its lane, and how far off her it
/// arrives. The nearest lane that nobody has, if on the way there it comes too near none of `others`.
/// It slides over as the burn goes on, in a straight line as seen from the leader.
pub fn place_beside(from: DVec3, across: (DVec3, DVec3), leads: u64, taken: &[u64], others: &[Beside]) -> Option<(u64, DVec3)> {
    let (a, b) = lane_end(leads);
    let off = |lane: u64| {
        let (x, y) = lane_end(lane);
        across.0 * (x - a) + across.1 * (y - b)
    };
    let mut free: Vec<_> = (0..LANES).filter(|l| *l != leads % LANES && !taken.contains(l)).map(|l| (l, off(l))).filter(|(_, o)| o.length() <= TOGETHER).collect();
    free.sort_by(|p, q| p.1.length().total_cmp(&q.1.length()));
    free.into_iter().find(|(_, to)| others.iter().all(|o| {
        let (start, end) = (from - o.from, *to - o.to);
        let step = end - start;
        let least = (start + step * (-start.dot(step) / step.length_squared().max(1e-9)).clamp(0.0, 1.0)).length();
        // Those that are close already may stay as close at first.
        end.length() >= o.room && least >= o.room.min(start.length() * 0.9)
    }))
}

/// Gives a ship its part in a burn that another has plotted: the same route in the same time, `off` beside
/// it at the end. It waits until hers is lit.
pub fn wait_beside(world: &World, ship: &mut ShipState, lead: &Burn, off: DVec3, tick: Tick) {
    change_ship_frame(world, ship, FrameId::System, tick);
    ship.burn = Some(Burn { from: ship.pose.pos, from_vel: ship.vel.linear, to: lead.to + off, elapsed: None, start: DQuat::IDENTITY, waits: true, ..*lead });
}

/// The burn of a ship that goes along as another's drive lights, and whether its own way is clear: it starts
/// from somewhere else. The shell brings both to the speed of the one that leads.
pub fn join_burn(world: &World, ship: &mut ShipState, lead: &Burn, off: DVec3, tick: Tick) -> bool {
    change_ship_frame(world, ship, FrameId::System, tick);
    let t = lead.elapsed.unwrap_or(0.0);
    let burn = Burn { from: ship.pose.pos - lead.from_vel * t, to: lead.to + off, start: ship.pose.rot, waits: true, ..*lead };
    let solid: Vec<_> = round(world).chain(world.bodies().iter().filter(|b| b.kind == Kind::Station)).map(|b| {
        Obstacle { pos: world.body_pose(b.id, tick).pos, radius: solid(b) + SHELL_ROOM }
    }).collect();
    const PIECES: u32 = 200;
    let at = |i: u32| burn.at(burn.duration * f64::from(i) / f64::from(PIECES)).0;
    if (0..PIECES).any(|i| solid.iter().any(|o| line_meets(at(i), at(i + 1), o))) {
        return false;
    }
    ship.burn = Some(burn);
    true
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
    fn a_burn_over_a_spot_of_ground_ends_there_however_far_the_moon_turns() {
        let world = World::tamber();
        let radius = world.body(body::ORU).unwrap().radius;
        for hour in 0..5 {
            let mut tick = Tick(hour * 9_000 * 30 / 5);
            let mut s = leaving_corrin(&world);
            plot_burn_over(&world, &mut s, &ShipSpec::tern(), body::ORU, Some(DVec3::X), 0, tick).unwrap();
            burn(&world, &mut s, &mut tick);
            let off = s.pose.pos.angle_between(DVec3::X);
            let back = s.pose.pos.length();
            println!("hour {hour}: {:.0} km off", off * radius / 1000.0);
            assert!(back < radius + 1.0e5);
            // The far side cannot be reached in one go, so then it only comes nearer.
            assert!(off < 0.6, "hour {hour}: {off}");
        }
    }

    /// From anywhere above a moon there is a way to everywhere else, round it if need be.
    #[test]
    fn nobody_is_stuck_behind_a_moon() {
        let world = World::tamber();
        let spec = ShipSpec::tern();
        let (mut went_round, mut tick) = (0, Tick(50_000));
        for (moon, up) in [body::ORU, body::SILL, body::HALE].into_iter().flat_map(|m| [DVec3::X, DVec3::NEG_X, DVec3::Y, DVec3::NEG_Y, DVec3::Z, DVec3::NEG_Z].map(|u| (m, u))) {
            let b = world.body(moon).unwrap();
            let pose = Pose { frame: FrameId::Body(moon), pos: up * (solid(b) + 1_000.0), rot: DQuat::IDENTITY };
            for to in [body::CORRIN, body::ORU, body::SILL, body::HALE].into_iter().filter(|t| *t != moon) {
                let mut s = ShipState::new(pose, &spec);
                let course = plot_course(&world, &mut s, &spec, to, None, 0, tick).unwrap_or_else(|e| panic!("from {up} over {} to {to}: {e:?}", b.name));
                let used = course.seconds * spec.drive.fuel_rate / spec.fuel_capacity;
                assert!(used < 0.35, "{used} of the tank");
                let Some(round) = course.round else { continue };
                went_round += 1;
                if to != body::CORRIN {
                    continue; // one place is enough to fly to
                }
                let was = tick;
                burn(&world, &mut s, &mut tick);
                assert!(is_round(&world, &s, round, tick), "stopped short");
                assert_eq!(plot_course(&world, &mut s, &spec, to, None, 0, tick).unwrap().round, None, "the rest is one burn");
                burn(&world, &mut s, &mut tick);
                let ring = world.body_pose(to, tick).pos;
                let far = world.change_frame(&s.pose, &s.vel, FrameId::System, tick).unwrap().0.pos.distance(ring);
                assert!(far < 20_000.0, "{far} m off");
                println!("{} {up}: round in {:.0} s, {:.0}% of the tank", b.name, (tick.0 - was.0) as f64 / 30.0, used * 100.0);
            }
        }
        // The rest bend round the moon in one burn.
        assert!(went_round > 4, "{went_round}");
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

    /// From every side and at every distance that is allowed: beside her all the way, and never through her.
    #[test]
    fn a_ship_that_goes_along_keeps_its_place_in_the_shell() {
        let world = World::tamber();
        let (spec, tick) = (ShipSpec::tern(), Tick(0));
        let mut lead = leaving_corrin(&world);
        let course = plot_course(&world, &mut lead, &spec, body::VANTRY, None, 3, tick).unwrap();
        lead.burn.as_mut().unwrap().elapsed = Some(TICK_DT);
        let hers = lead.burn.unwrap();
        let (x, y) = hers.direction().any_orthonormal_pair();
        let room = shell_room(&spec, &spec);
        for way in [x, -x, y, -y, hers.direction(), -hers.direction(), (x + y).normalize()] {
            for far in [160.0, 700.0, 1_900.0] {
                let her = Beside { from: DVec3::ZERO, to: DVec3::ZERO, room };
                let (lane, off) = place_beside(way * far, course.across, 3, &[0, 1, 2], &[her]).unwrap();
                assert!(lane > 3 && off.length() <= TOGETHER);
                let mut s = lead.clone();
                s.burn = None;
                s.pose.pos += way * far;
                s.vel.linear += way * 20.0;
                wait_beside(&world, &mut s, &hers, off, tick);
                // Whatever its pilot does, it does not light by itself.
                let (mut alone, mut then) = (s.clone(), tick);
                let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
                for _ in 0..30 * 30 {
                    then.0 += 1;
                    step_ship(&mut alone, &go, &spec, &world, &AllDoors::default(), then);
                }
                assert!(alone.burn.is_some_and(|b| b.elapsed.is_none()));
                let at = s.pose.pos;
                assert!(join_burn(&world, &mut s, &hers, off, tick), "{way} {far}");
                let mine = s.burn.unwrap();
                assert!(mine.at(TICK_DT).0.distance(at) < 0.1, "no jump");
                for i in 0..=1_000 {
                    let t = hers.duration * f64::from(i) / 1_000.0;
                    let gap = mine.at(t).0.distance(hers.at(t).0);
                    assert!(gap > 140.0 && gap < far.max(TOGETHER) + 5.0, "{way} {far}: {gap:.0} m apart");
                }
            }
        }
        // Somebody else has the nearest place, so it takes another.
        let her = Beside { from: DVec3::ZERO, to: DVec3::ZERO, room };
        let (lane, off) = place_beside(x * 500.0, course.across, 3, &[], &[her]).unwrap();
        let other = Beside { from: y * 500.0, to: off, room };
        assert_ne!(place_beside(x * 500.0, course.across, 3, &[], &[her, other]).unwrap().0, lane);
        assert_ne!(place_beside(x * 500.0, course.across, 3, &[lane], &[her]).unwrap().0, lane);
    }

    /// The leader's way is clear and the other's is not, because it sets off from the far side of a station.
    #[test]
    fn nobody_is_taken_along_through_a_station() {
        let world = World::tamber();
        let ring = world.bodies().iter().find(|b| b.id == body::CORRIN).unwrap();
        let hub = world.body_pose(body::CORRIN, Tick(0)).pos;
        let mut lead = leaving_corrin(&world);
        plot_burn(&world, &mut lead, &ShipSpec::tern(), body::VANTRY, Tick(0)).unwrap();
        let mut hers = lead.burn.unwrap();
        hers.elapsed = Some(0.0);
        let mut s = lead.clone();
        s.burn = None;
        s.pose.pos = hub - hers.direction() * (ring.radius + 400.0);
        assert!(!join_burn(&world, &mut s, &hers, DVec3::X * 300.0, Tick(0)) && s.burn.is_none());
    }

    /// Head on along one line, and one that follows another: the two worst.
    #[test]
    fn burns_under_way_do_not_go_through_each_other() {
        let (a, b) = (DVec3::new(4.0e8, 0.0, 0.0), DVec3::new(4.0e8, 1.0e6, 1.6e7));
        let spec = ShipSpec::tern();
        let lit = |from: DVec3, to: DVec3, since: f64| {
            let mut s = ShipState::new(Pose { frame: FrameId::System, pos: from, rot: DQuat::IDENTITY }, &spec);
            let mut burn = Burn::plot(from, DVec3::ZERO, to, DVec3::ZERO, &spec, 1.0e9, &[]).unwrap();
            burn.elapsed = Some(since);
            s.burn = Some(burn);
            s
        };
        for (what, mut ships) in [
            ("head on", vec![lit(a, b, 0.0), lit(b, a, 0.0)]),
            ("later", vec![lit(a, b, 60.0), lit(b, a, 0.0)]),
            ("crossing", vec![lit(a, b + DVec3::X * 8.0e6, 0.0), lit(a + DVec3::X * 8.0e6, b, 0.0)]),
        ] {
            let before: Vec<Burn> = ships.iter().filter_map(|s| s.burn).collect();
            assert!(nearest(&before[0], &before[1]) < 50.0, "{what}: they do not meet at all");
            part_burns(ships.iter_mut());
            let after: Vec<Burn> = ships.iter().filter_map(|s| s.burn).collect();
            assert!(nearest(&after[0], &after[1]) > 390.0, "{what}: {:.0} m", nearest(&after[0], &after[1]));
            assert!(after.iter().zip(&before).all(|(a, b)| a.to == b.to && a.duration == b.duration));
            // What is settled stays settled.
            part_burns(ships.iter_mut());
            assert_eq!(after, ships.iter().filter_map(|s| s.burn).collect::<Vec<_>>());
        }
    }

    #[test]
    fn a_burn_stops_short_of_a_ship_that_stands_at_its_end() {
        let world = World::tamber();
        for off in [DVec3::ZERO, DVec3::X * 30.0, DVec3::Y * 400.0] {
            let mut tick = Tick(0);
            let mut s = leaving_corrin(&world);
            plot_burn(&world, &mut s, &ShipSpec::tern(), body::SILL, tick).unwrap();
            let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
            let (mut doors, mut before) = (AllDoors::default(), s.clone());
            while let Some(b) = s.burn {
                let left = b.duration - b.elapsed.unwrap_or(0.0);
                let there = Pose { frame: FrameId::System, pos: b.to - b.to_vel * left + off, rot: DQuat::IDENTITY };
                doors.2 = vec![Other { pose: there, vel: Velocity { linear: b.to_vel, ..Default::default() }, spec: crate::cabin::ship_spec("mastiff").unwrap() }];
                before = s.clone();
                tick.0 += 1;
                step_ship(&mut s, &go, &ShipSpec::tern(), &world, &doors, tick);
                assert!(tick.0 < 30 * 700);
            }
            assert_eq!(tl_flight::burn::ended(&before, &s), Some(tl_flight::burn::BurnEnd::Arrived));
            let (here, _) = world.change_frame(&s.pose, &s.vel, FrameId::System, tick).unwrap();
            let far = here.pos.distance(doors.2[0].pose.pos);
            assert!(far > 60.0 && far < 1_000.0, "{off}: {far:.0} m from it");
        }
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
                assert!((120.0..=540.0).contains(&b.duration), "{} to {}: {} s", from.name, to.name, b.duration);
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
