//! Ships against walls, roofs and doors. Floors are `tl-flight`'s: legs stand on them.

use crate::{
    docks::{slack, Slack},
    meet::Other,
    place::{Block, Doors, Nearest},
    rough::{boulders_at, rocks_at, Rough},
    scene::{nearby, scene, Built},
    taxi::Cabs,
};
use glam::{DQuat, DVec3};
use std::sync::Arc;
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity};
use tl_flight::{ShipSpec, ShipState};
use tl_world::{body, World};

/// Everything that ships meet and that changes: the doors of every building in [`scene`], in the same
/// order; whatever players have built; the ships about, as they were at the end of the last tick,
/// for those that fly themselves to keep clear of; and Vantry's taxis.
#[derive(Clone, Debug)]
pub struct AllDoors(pub Vec<Doors>, pub Vec<Standing>, pub Vec<Other>, pub Cabs);

/// A base standing in the world.
#[derive(Clone, Debug)]
pub struct Standing {
    pub id: EntityId,
    pub built: Arc<Built>,
    pub doors: Doors,
}

impl Default for AllDoors {
    fn default() -> Self {
        Self(vec![Doors::default(); scene().len()], Vec::new(), Vec::new(), Cabs::default())
    }
}

impl AllDoors {
    pub fn buildings(&self) -> impl Iterator<Item = (&Built, &Doors)> {
        scene().iter().zip(&self.0).chain(self.1.iter().map(|s| (&*s.built, &s.doors)))
    }
    /// By place in [`AllDoors::buildings`].
    pub fn get(&self, i: usize) -> Option<(&Built, &Doors)> {
        self.0.get(i).map(|d| (&scene()[i], d)).or_else(|| self.1.get(i.checked_sub(self.0.len())?).map(|s| (&*s.built, &s.doors)))
    }
    pub fn get_mut(&mut self, i: usize) -> Option<(&Built, &mut Doors)> {
        let towns = self.0.len();
        match self.0.get_mut(i) {
            Some(d) => Some((&scene()[i], d)),
            None => self.1.get_mut(i.checked_sub(towns)?).map(|s| (&*s.built, &mut s.doors)),
        }
    }
    /// Puts up a base, or puts it up again with other walls. Its doors stay as they were.
    pub fn stand(&mut self, id: EntityId, built: Built) {
        let built = Arc::new(built);
        match self.1.iter_mut().find(|s| s.id == id) {
            Some(s) => {
                s.doors.forget_all_but(&built.place);
                s.built = built;
            }
            None => self.1.push(Standing { id, built, doors: Doors::default() }),
        }
    }
}

/// Bumps slower than this leave no mark, m/s.
const SAFE: f64 = 6.0;
/// A bump this much faster than that wrecks a whole ship, m/s.
const WRECK: f64 = 100.0;
/// The most anyone does by mistake in and round a hangar, m/s. Bumps up to this never wreck a ship:
/// they stop at `SCRAPED`.
const CLUMSY: f64 = 45.0;
const SCRAPED: f64 = 0.25;
/// Boxes shorter than this each way from their middle, metres, and smaller than this, m³, are rails,
/// steps and furniture. They would hook a wing tip and hold a whole ship.
const FITTING: f64 = 2.5;
const SMALL: f64 = 2.0;
/// A ship deeper than this in a wall cannot stay there, metres.
const WEDGED: f64 = 0.05;
/// Slower than this, m/s, a ship pushing at an edge slides round it if one of these distances to one
/// side would clear it, metres, by this much a tick.
const CREEP: f64 = 3.0;
const ROUND: [f64; 3] = [1.5, 3.0, 5.0];
const SLIP: f64 = 0.08;

/// The hull left after hitting something at this speed.
pub(crate) fn dented(hull: f64, into: f64) -> f64 {
    let left = hull - ((into - SAFE).max(0.0) / WRECK).powf(1.5);
    if into <= CLUMSY { left.max(hull.min(SCRAPED)) } else { left.max(0.0) }
}
/// Fast ships are checked at least this often along their way, metres.
pub(crate) const STRIDE: f64 = 2.0;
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

/// What walls meet: the balls, and how far under the ship's middle its belly is. The balls of a flat
/// ship hang below that.
struct Outline {
    balls: Vec<(DVec3, f64)>,
    belly: f64,
}

impl Outline {
    fn of(spec: &ShipSpec) -> Self {
        Self { balls: balls(spec), belly: spec.lying_height() }
    }
}

struct Touch {
    normal: DVec3,
    depth: f64,
}

/// The deepest a ball goes into one box.
fn touch(b: &Block, ball: DVec3, radius: f64) -> Option<Touch> {
    let t = match b.nearest(ball) {
        Nearest::Outside(p) => {
            let off = ball - p;
            let far = off.length();
            Touch { normal: off / far.max(1e-9), depth: radius - far }
        }
        Nearest::Inside { normal, depth } => Touch { normal, depth: depth + radius },
    };
    (t.depth > 0.0).then_some(t)
}

/// Corrin Ring's wheel and what stands on it, which turn past ships.
fn wheel(built: &Built) -> bool {
    built.pose.frame == FrameId::Body(body::CORRIN_RIM)
}

/// The deepest the outline goes into a building, with `pose` in the building's own axes.
fn deepest(built: &Built, doors: &Doors, outline: &Outline, pos: DVec3, rot: DQuat, slack: Option<&Slack>) -> Option<Touch> {
    let turns = wheel(built);
    let reach = outline.balls.iter().map(|(at, r)| at.length() + r).fold(0.0, f64::max);
    let mut worst: Option<Touch> = None;
    for i in built.near_or_moving(pos, reach) {
        let block = &built.place.colliders[i];
        // The end of a docking arm is thin boxes too, but ships rest against that.
        let collar = slack.and_then(|s| s.of(block.at));
        if collar.is_none() && block.half.max_element() < FITTING && 8.0 * block.half.element_product() < SMALL {
            continue;
        }
        let moved = block.point.as_ref().and_then(|n| built.place.point(n)).map(|p| p.moved(block, doors.open(&p.name)));
        let b = moved.as_ref().unwrap_or(block);
        let (_, size) = built.round[i];
        if b.at.distance_squared(pos) > (reach + size).powi(2) {
            continue;
        }
        let give = collar.unwrap_or(0.0);
        for (at, r) in &outline.balls {
            let ball = pos + rot * *at;
            let r = &(r - give);
            if b.at.distance_squared(ball) > (r + size).powi(2) {
                continue;
            }
            // A wing tip through the floor must not pull a ship lying on its side down after it.
            let under = |t: &Touch| t.normal.y < -FLOOR && pos.y > b.at.y;
            // The edge of a slab or a slot in the floor she lies on is floor, not wall. Her weight sinks her into it a little.
            let floor = |t: &Touch| t.normal.y > 0.0 && t.depth < *r && (rot.inverse() * (ball + t.normal * (t.depth - r) - pos)).y < 0.2 - outline.belly;
            // No ship stands on what turns, so there all of it is wall.
            let wall = |t: &Touch| turns || t.normal.y < FLOOR && !under(t) && !floor(t);
            if let Some(t) = touch(b, ball, *r).filter(wall).filter(|t| worst.as_ref().is_none_or(|w| t.depth > w.depth)) {
                worst = Some(t);
            }
        }
    }
    worst
}

/// Metres from a ship's outline to the nearest solid box of any building within `far`, floors and all,
/// or `far` if there is none. Less than 0 inside one.
pub fn room_round(world: &World, doors: &AllDoors, ship: &Pose, spec: &ShipSpec, far: f64, tick: Tick) -> f64 {
    let (outline, reach) = (balls(spec), spec.size.length() / 2.0);
    let close = nearby(world, *ship, far + reach, tick).map(|(i, b)| (b, &doors.0[i]));
    let mut least = far;
    for (built, doors) in close.chain(doors.1.iter().map(|s| (&*s.built, &s.doors))) {
        let Some((here, _)) = world.change_frame(ship, &Velocity::default(), built.pose.frame, tick) else { continue };
        let inv = built.pose.rot.inverse();
        let (pos, rot) = (inv * (here.pos - built.pose.pos), inv * here.rot);
        if pos.length() > built.reach + reach + least {
            continue;
        }
        for i in built.near(pos, reach + least + 20.0) {
            let block = &built.place.colliders[i];
            let (at, size) = built.round[i];
            if at.distance(pos) > size + reach + least + 20.0 {
                continue;
            }
            let moved = block.point.as_ref().and_then(|n| built.place.point(n)).map(|p| p.moved(block, doors.open(&p.name)));
            let b = moved.as_ref().unwrap_or(block);
            for (at, r) in &outline {
                let ball = pos + rot * *at;
                let gap = match b.nearest(ball) {
                    Nearest::Outside(p) => ball.distance(p) - r,
                    Nearest::Inside { depth, .. } => -depth - r,
                };
                least = least.min(gap);
            }
        }
    }
    least
}

/// Keeps a ship that has just moved from `from` out of walls and shut doors. A ship that was free
/// always ends up free, so nothing can wedge it where it cannot back out the way it came.
pub(crate) fn stop_at_walls(world: &World, doors: &AllDoors, ship: &mut ShipState, from: Pose, spec: &ShipSpec, tick: Tick) {
    if ship.burn.is_some_and(|b| b.elapsed.is_some()) {
        return;
    }
    let close = nearby(world, ship.pose, spec.size.max_element(), tick).map(|(i, b)| (Some(i), b, &doors.0[i]));
    for (i, built, doors) in close.chain(doors.1.iter().map(|s| (None, &*s.built, &s.doors))) {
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
        let outline = Outline::of(spec);
        let slack = i.and_then(|i| slack(i, pos, rot, spec));
        let (mut went, mut old_rot, mut wall) = (turn.inverse() * (ship.pose.pos - from.pos), turn.inverse() * from.rot, DVec3::ZERO);
        // Only the wheel moves while the frame of the ship stands still.
        let turns = wheel(built);
        if turns {
            let before = Tick(tick.0.saturating_sub(1));
            let Some((was, _)) = world.change_frame(&from, &Velocity::default(), built.pose.frame, before) else { continue };
            (went, old_rot) = (pos - inv * (was.pos - built.pose.pos), inv * was.rot);
            // How fast the part of it beside the ship goes by.
            let Some((_, vel)) = world.change_frame(&here, &Velocity::default(), ship.pose.frame, tick) else { continue };
            wall = vel.linear;
        }
        let steps = (went.length() / STRIDE).ceil().clamp(1.0, 200.0);
        let hit = (1..=steps as u32).find_map(|i| {
            let at = pos - went * (1.0 - f64::from(i) / steps);
            deepest(built, doors, &outline, at, rot, slack.as_ref()).map(|t| (at, t))
        });
        let Some((at, first)) = hit else { continue };
        // Pushed out of what it hit, turned as it wants to be; if there is no room for that, as it was
        // turned before; and if there is none for that either, back where it came from.
        let free = |at, rot| deepest(built, doors, &outline, at, rot, slack.as_ref()).is_none_or(|t| t.depth < WEDGED);
        let mut hits = Vec::new();
        let start = at;
        let settled = [rot, old_rot].into_iter().find_map(|rot| {
            let (mut at, mut touched) = (start, Vec::new());
            // In a corner, getting out of one wall can mean going into another.
            for _ in 0..8 {
                match deepest(built, doors, &outline, at, rot, slack.as_ref()) {
                    Some(t) if t.depth > 1e-3 => {
                        at += t.normal * t.depth;
                        touched.push(t.normal);
                    }
                    _ => break,
                }
            }
            if hits.is_empty() {
                hits = touched;
            }
            free(at, rot).then_some((at, rot))
        });
        let old = pos - went;
        let (mut at, rot) = settled.unwrap_or(if free(old, old_rot) { (old, old_rot) } else { (start + first.normal * first.depth, rot) });
        ship.pose.rot = (turn * rot).normalize();
        // Pushing slowly against an edge, such as the beam over a hangar door, slides round it.
        if let Some(way) = hits.first().map(|n| -*n).filter(|_| !turns && ship.vel.linear.length() < CREEP) {
            let up = DVec3::Y;
            let side = way.cross(up).normalize_or_zero();
            let clear = |by: f64| [up, -up, side, -side].into_iter().find(|d| free(at + *d * by + way * 0.5, rot));
            if let Some(next) = ROUND.into_iter().find_map(clear).map(|d| at + d * SLIP).filter(|next| free(*next, rot)) {
                at = next;
            }
        }
        let mut hardest = 0.0f64;
        for normal in hits {
            let normal = turn * normal;
            let into = (wall - ship.vel.linear).dot(normal);
            if into > 0.0 {
                ship.vel.linear += normal * into * 1.1;
                ship.vel.linear = wall + (ship.vel.linear - wall) * 0.98;
                ship.vel.angular *= 0.8;
                hardest = hardest.max(into);
            }
        }
        ship.hull = dented(ship.hull, hardest);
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
    stop_at(&rocks_at(world, &middle, size + went.length() / 2.0, tick), ship, from, spec);
}

/// Ships higher over the land than this and their own size meet no boulder, metres.
const OVER_BOULDERS: f64 = 12.0;

/// Keeps a ship that has just moved from `from` out of the boulders on a moon.
pub(crate) fn stop_at_boulders(world: &World, doors: &AllDoors, ship: &mut ShipState, from: DVec3, spec: &ShipSpec, height: Option<f64>, tick: Tick) {
    let went = ship.pose.pos - from;
    let reach = (spec.size.length() + went.length()) / 2.0;
    if height.is_none_or(|h| h > OVER_BOULDERS + reach) {
        return;
    }
    let middle = Pose { pos: ship.pose.pos - went / 2.0, ..ship.pose };
    stop_at(&boulders_at(world, doors, &middle, reach, tick), ship, from, spec);
}

fn stop_at(rocks: &[Rough], ship: &mut ShipState, from: DVec3, spec: &ShipSpec) {
    if rocks.is_empty() {
        return;
    }
    let outline = balls(spec);
    for rock in rocks {
        let went = ship.pose.pos - from;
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
    ship.hull = dented(ship.hull, into);
}

/// Whether a Tern standing with her legs out `foot` in a building's own axes would touch it.
pub(crate) fn touches(built: &Built, foot: DVec3, rot: DQuat) -> bool {
    let spec = ShipSpec::tern();
    deepest(built, &Doors::default(), &Outline::of(&spec), foot + rot * DVec3::Y * spec.standing_height(), rot, None).is_some()
}

/// How deep a ship is in a building's walls, metres.
#[cfg(test)]
pub(crate) fn deep_in(built: &Built, doors: &Doors, ship: &Pose, spec: &ShipSpec) -> f64 {
    let inv = built.pose.rot.inverse();
    deepest(built, doors, &Outline::of(spec), inv * (ship.pos - built.pose.pos), inv * ship.rot, None).map_or(0.0, |t| t.depth)
}

/// A ship this deep in a wall was not flown there, metres.
const CAUGHT: f64 = 0.15;
/// Nearer than this to the middle of a pad, a ship indoors is where ships belong, metres.
const ON_PAD: f64 = 25.0;

/// The body of the outpost a ship is in the walls or shut up in the rooms of. That can only happen when
/// the outpost was not there as she came to rest.
pub fn caught_in(world: &World, doors: &AllDoors, ship: &Pose, spec: &ShipSpec, tick: Tick) -> Option<u16> {
    nearby(world, *ship, spec.size.max_element(), tick).filter(|(_, b)| b.is_outpost()).find_map(|(i, built)| {
        let FrameId::Body(id) = built.pose.frame else { return None };
        let (here, _) = world.change_frame(ship, &Velocity::default(), built.pose.frame, tick)?;
        let deep = deepest(built, &doors.0[i], &Outline::of(spec), here.pos, here.rot, slack(i, here.pos, here.rot, spec).as_ref()).is_some_and(|t| t.depth > CAUGHT);
        let shut_up = || built.place.volumes("interior").any(|v| v.holds(here.pos)) && !crate::pads(id).iter().any(|p| p.pos.distance(here.pos) < ON_PAD);
        (deep || shut_up()).then_some(id)
    })
}

/// Whether a ship is where a box of this building is about to be.
pub fn ship_in_way(world: &World, built: &Built, block: &Block, ship: &Pose, spec: &ShipSpec, tick: Tick) -> bool {
    if matches!(ship.frame, FrameId::Interior(_) | FrameId::Beside(_)) {
        return false;
    }
    let Some((here, _)) = world.change_frame(ship, &Velocity::default(), built.pose.frame, tick) else { return false };
    let inv = built.pose.rot.inverse();
    let (pos, rot) = (inv * (here.pos - built.pose.pos), inv * here.rot);
    balls(spec).iter().any(|(at, r)| touch(block, pos + rot * *at, *r).is_some_and(|t| t.normal.y < FLOOR))
}
