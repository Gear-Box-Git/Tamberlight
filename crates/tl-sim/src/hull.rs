//! Ships against walls, roofs and doors. Floors are `tl-flight`'s: legs stand on them.

use crate::{
    docks::{slack, Slack},
    place::{Block, Doors, Nearest},
    rough::rocks_at,
    scene::{nearby, scene, Built},
};
use glam::{DQuat, DVec3};
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_flight::{ShipSpec, ShipState};
use tl_world::World;

/// The doors of every building in [`scene`], in the same order.
#[derive(Clone, Debug)]
pub struct AllDoors(pub Vec<Doors>);

impl Default for AllDoors {
    fn default() -> Self {
        Self(vec![Doors::default(); scene().len()])
    }
}

/// Bumps slower than this leave no mark, m/s.
const SAFE: f64 = 2.0;
/// Hull lost for each m/s past that.
const DENT: f64 = 0.02;
/// Fast ships are checked at least this often along their way, metres.
const STRIDE: f64 = 2.0;
/// A surface facing up more than this is a floor.
const FLOOR: f64 = 0.7;

/// A ship's outline as balls in its own axes: middle and radius.
pub fn balls(spec: &ShipSpec) -> Vec<(DVec3, f64)> {
    let (long, high, wide) = (spec.size.x / 2.0, spec.size.y / 2.0, spec.size.z / 2.0);
    let body = high * 0.8;
    let mut out: Vec<_> = (0..7).map(|i| (DVec3::Z * (long - body) * (i as f64 / 3.0 - 1.0), body)).collect();
    // Widest a third of the way from the middle to the tail, as in `tl-flight`.
    let tip = high * 0.25;
    for side in [-1.0, 1.0] {
        for reach in [0.5, 0.75, 1.0] {
            let x = (wide * reach - tip).max(0.0);
            out.push((DVec3::new(side * x, 0.0, long * 0.3), tip));
        }
    }
    out
}

struct Touch {
    normal: DVec3,
    depth: f64,
}

/// The deepest a ball goes into one box, leaving out floors.
fn touch(b: &Block, ball: DVec3, radius: f64) -> Option<Touch> {
    let t = match b.nearest(ball) {
        Nearest::Outside(p) => {
            let off = ball - p;
            let far = off.length();
            Touch { normal: off / far.max(1e-9), depth: radius - far }
        }
        Nearest::Inside { normal, depth } => Touch { normal, depth: depth + radius },
    };
    (t.depth > 0.0 && t.normal.y < FLOOR).then_some(t)
}

/// The deepest the outline goes into a building, with `pose` in the building's own axes.
fn deepest(built: &Built, doors: &Doors, outline: &[(DVec3, f64)], pos: DVec3, rot: DQuat, slack: Option<&Slack>) -> Option<Touch> {
    let reach = outline.iter().map(|(at, r)| at.length() + r).fold(0.0, f64::max);
    let mut worst: Option<Touch> = None;
    for (i, block) in built.place.colliders.iter().enumerate() {
        let moved = block.point.as_ref().and_then(|n| built.place.point(n)).map(|p| p.moved(block, doors.open(&p.name)));
        let b = moved.as_ref().unwrap_or(block);
        let (_, size) = built.round[i];
        if b.at.distance_squared(pos) > (reach + size).powi(2) {
            continue;
        }
        let give = slack.map_or(0.0, |s| s.of(b.at));
        for (at, r) in outline {
            let ball = pos + rot * *at;
            let r = &(r - give);
            if b.at.distance_squared(ball) > (r + size).powi(2) {
                continue;
            }
            if let Some(t) = touch(b, ball, *r).filter(|t| worst.as_ref().is_none_or(|w| t.depth > w.depth)) {
                worst = Some(t);
            }
        }
    }
    worst
}

/// Keeps a ship that has just moved from `from` out of walls and shut doors.
pub(crate) fn stop_at_walls(world: &World, doors: &AllDoors, ship: &mut ShipState, from: DVec3, spec: &ShipSpec, tick: Tick) {
    if ship.burn.is_some_and(|b| b.elapsed.is_some()) {
        return;
    }
    for (i, built) in nearby(world, ship.pose, spec.size.max_element(), tick) {
        let doors = &doors.0[i];
        let Some((here, _)) = world.change_frame(&ship.pose, &Velocity::default(), built.pose.frame, tick) else { continue };
        let inv = built.pose.rot.inverse();
        let pos = inv * (here.pos - built.pose.pos);
        let near = built.reach + spec.size.max_element();
        if pos.length_squared() > near * near {
            continue;
        }
        let rot = inv * here.rot;
        // Turns the building's axes into the ship's frame.
        let turn = ship.pose.rot * rot.inverse();
        let outline = balls(spec);
        let slack = slack(i, pos, rot, spec);
        let went = turn.inverse() * (ship.pose.pos - from);
        let steps = (went.length() / STRIDE).ceil().clamp(1.0, 200.0);
        let hit = (1..=steps as u32).find_map(|i| {
            let at = pos - went * (1.0 - f64::from(i) / steps);
            deepest(built, doors, &outline, at, rot, slack.as_ref()).map(|t| (at, t))
        });
        let Some((mut at, mut t)) = hit else { continue };
        // In a corner, getting out of one wall can mean going into another.
        for _ in 0..4 {
            at += t.normal * t.depth;
            let normal = turn * t.normal;
            let into = -ship.vel.linear.dot(normal);
            if into > 0.0 {
                bump(ship, normal, into);
            }
            match deepest(built, doors, &outline, at, rot, slack.as_ref()) {
                Some(next) if next.depth > 1e-3 => t = next,
                _ => break,
            }
        }
        ship.pose.pos += turn * (at - pos);
    }
}

/// Keeps a ship that has just moved from `from` out of the rocks of the belt.
pub(crate) fn stop_at_rocks(world: &World, ship: &mut ShipState, from: DVec3, spec: &ShipSpec, tick: Tick) {
    let Some(belt) = world.belt() else { return };
    if ship.burn.is_some_and(|b| b.elapsed.is_some()) {
        return;
    }
    let went = ship.pose.pos - from;
    let size = spec.size.length() / 2.0;
    let Some((sys, _)) = world.change_frame(&ship.pose, &Velocity::default(), FrameId::System, tick) else { return };
    // Most of space is not near the belt, and that is quick to find out.
    if belt.gap(sys.pos) > size + went.length() {
        return;
    }
    let middle = Pose { pos: ship.pose.pos - went / 2.0, ..ship.pose };
    let outline = balls(spec);
    for rock in rocks_at(world, &middle, size + went.length() / 2.0, tick) {
        // How far the part of her that is deepest in the rock is from getting out.
        let deepest = |pos: DVec3| {
            let gaps = outline.iter().map(|(at, r)| {
                let ball = pos + ship.pose.rot * *at;
                let (gap, out) = rock.gap(ball);
                (gap - r, out, ball - out * gap)
            });
            gaps.min_by(|a, b| a.0.total_cmp(&b.0)).filter(|t| t.0 < 0.0)
        };
        let steps = (went.length() / STRIDE).ceil().clamp(1.0, 500.0);
        let hit = (1..=steps as u32).map(|i| from + went * (f64::from(i) / steps)).find_map(|at| deepest(at).map(|t| (at, t)));
        let Some((mut at, mut t)) = hit else { continue };
        let mut knocks = Vec::new();
        for _ in 0..4 {
            at -= t.1 * t.0;
            knocks.push(t);
            match deepest(at) {
                Some(next) if next.0 < -1e-3 => t = next,
                _ => break,
            }
        }
        for (_, normal, point) in knocks {
            let into = -(ship.vel.linear - rock.speed(point)).dot(normal);
            if into > 0.0 {
                bump(ship, normal, into);
            }
        }
        ship.pose.pos = at;
    }
}

/// Takes the speed `into` a surface away, with a little bounce, and dents the hull if it was much.
fn bump(ship: &mut ShipState, normal: DVec3, into: f64) {
    ship.vel.linear += normal * into * 1.1;
    ship.vel.linear *= 0.98;
    ship.vel.angular *= 0.8;
    ship.hull = (ship.hull - (into - SAFE).max(0.0) * DENT).max(0.0);
}

/// Whether a Tern standing with her legs out `foot` in a building's own axes would touch it.
pub(crate) fn touches(built: &Built, foot: DVec3, rot: DQuat) -> bool {
    let spec = ShipSpec::tern();
    deepest(built, &Doors::default(), &balls(&spec), foot + rot * DVec3::Y * spec.standing_height(), rot, None).is_some()
}

/// Whether a ship is where a box of this building is about to be.
pub fn ship_in_way(world: &World, built: &Built, block: &Block, ship: &Pose, spec: &ShipSpec, tick: Tick) -> bool {
    if matches!(ship.frame, FrameId::Interior(_)) {
        return false;
    }
    let Some((here, _)) = world.change_frame(ship, &Velocity::default(), built.pose.frame, tick) else { return false };
    let inv = built.pose.rot.inverse();
    let (pos, rot) = (inv * (here.pos - built.pose.pos), inv * here.rot);
    balls(spec).iter().any(|(at, r)| touch(block, pos + rot * *at, *r).is_some())
}
