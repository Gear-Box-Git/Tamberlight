//! Ships against each other.

use crate::hull::{balls, dented, stop_at_walls, AllDoors, STRIDE};
use glam::DVec3;
use tl_core::{FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{ShipSpec, ShipState};
use tl_world::World;

/// A ship slower than this on its legs is parked, m/s.
const PARKED: f64 = 0.5;
/// Ships that are already inside each other, as after loading, drift apart by this much a tick, metres.
const APART: f64 = 0.02;

/// Another ship, as far as bumping into it goes.
#[derive(Clone, Debug)]
pub struct Other {
    pub pose: Pose,
    pub vel: Velocity,
    pub spec: &'static ShipSpec,
}

/// Nobody can push a parked or docked ship about, or hurt it by flying into it.
fn parked(s: &ShipState) -> bool {
    s.held || s.on_ground() && s.vel.linear.length() < PARKED
}

/// On a plotted course, where a tick covers kilometres, or inside another ship.
fn elsewhere(s: &ShipState) -> bool {
    s.burn.is_some_and(|b| b.elapsed.is_some()) || matches!(s.pose.frame, FrameId::Interior(_))
}

/// Where `a` has to go to be clear of `b`, and which way it was pushed, in the frame of `a`.
struct Contact {
    by: DVec3,
    normal: DVec3,
    /// How fast they came together, m/s.
    into: f64,
}

/// Both in the same frame, having moved for a tick.
fn contact(a: (&Pose, DVec3, &ShipSpec), b: (&Pose, DVec3, &ShipSpec)) -> Option<Contact> {
    let speed = a.1 - b.1;
    let went = speed * TICK_DT;
    let off = a.0.pos - b.0.pos;
    let reach = (a.2.size.length() + b.2.size.length()) / 2.0;
    if off.length() > reach + went.length() {
        return None;
    }
    let place = |s: &(&Pose, DVec3, &ShipSpec)| balls(s.2).into_iter().map(|(at, r)| (s.0.rot * at, r)).collect::<Vec<_>>();
    let (ours, theirs) = (place(&a), place(&b));
    // The deepest any two balls are in each other with the middles this far apart.
    let deepest = |off: DVec3| {
        let pairs = ours.iter().flat_map(|(p, r)| theirs.iter().map(move |(q, s)| (off + *p - *q, r + s)));
        pairs.map(|(d, r)| (r - d.length(), d.normalize_or(DVec3::Y))).max_by(|x, y| x.0.total_cmp(&y.0)).filter(|t| t.0 > 0.0)
    };
    let start = off - went;
    if let Some((depth, _)) = deepest(start).filter(|t| t.0 > APART) {
        // Straight away from each other: the nearest way out of one part can lead into the next.
        let normal = off.normalize_or(DVec3::Y);
        return Some(Contact { by: normal * depth.min(APART), normal, into: 0.0f64.max(-speed.dot(normal)) });
    }
    let steps = (went.length() / STRIDE).ceil().clamp(1.0, 500.0);
    let (mut at, first) = (1..=steps as u32).find_map(|i| {
        let at = start + went * (f64::from(i) / steps);
        deepest(at).map(|t| (at, t))
    })?;
    let mut t = first;
    let mut clear = false;
    for _ in 0..8 {
        at += t.1 * t.0;
        match deepest(at) {
            Some(next) if next.0 > 1e-3 => t = next,
            _ => {
                clear = true;
                break;
            }
        }
    }
    // Between a wing and a hull there may be no way out but back.
    if !clear {
        at = start;
    }
    Some(Contact { by: at - off, normal: first.1, into: 0.0f64.max(-speed.dot(first.1)) })
}

/// Moves a ship by its share of the push, and dents it. Walls have the last word.
fn knock(world: &World, doors: &AllDoors, tick: Tick, (s, spec): (&mut ShipState, &ShipSpec), by: DVec3, normal: DVec3, into: f64) {
    let from = s.pose;
    s.pose.pos += by;
    if into > 0.0 {
        s.vel.linear += normal * into * 1.1;
        s.vel.angular *= 0.8;
        s.hull = dented(s.hull, into);
    }
    stop_at_walls(world, doors, s, from, spec, tick);
}

/// Where a ship is in the whole system, to rule out quickly that two are touching.
pub struct Whereabouts {
    at: DVec3,
    vel: DVec3,
    reach: f64,
}

impl Whereabouts {
    pub fn of(world: &World, s: &ShipState, spec: &ShipSpec, tick: Tick) -> Option<Self> {
        let (p, v) = world.change_frame(&s.pose, &s.vel, FrameId::System, tick)?;
        Some(Self { at: p.pos, vel: v.linear, reach: spec.size.length() / 2.0 })
    }

    /// Whether [`keep_apart`] could find these two touching. The metre is for rounding, and the
    /// hundredth for speeds measured from ground that turns.
    pub fn may_meet(&self, other: &Self) -> bool {
        let room = self.reach + other.reach + 1.0 + self.vel.distance(other.vel) * TICK_DT;
        self.at.distance_squared(other.at) * 0.98 < room * room
    }
}

/// Keeps two ships that have both just moved out of each other. The lighter one is thrown further.
pub fn keep_apart(world: &World, doors: &AllDoors, a: (&mut ShipState, &ShipSpec), b: (&mut ShipState, &ShipSpec), tick: Tick) {
    let ((a, sa), (b, sb)) = (a, b);
    let share = match (parked(a), parked(b)) {
        (true, true) => return,
        (true, false) => 0.0,
        (false, true) => 1.0,
        _ => b.mass(sb) / (a.mass(sa) + b.mass(sb)),
    };
    let (fa, fb) = (a.pose.frame, b.pose.frame);
    // Two different places are never close to each other.
    if elsewhere(a) || elsewhere(b) || fa != fb && fa != FrameId::System && fb != FrameId::System {
        return;
    }
    let Some((there, vel)) = world.change_frame(&b.pose, &b.vel, a.pose.frame, tick) else { return };
    let Some(c) = contact((&a.pose, a.vel.linear, sa), (&there, vel.linear, sb)) else { return };
    let back = b.pose.rot * there.rot.inverse();
    if share > 0.0 {
        knock(world, doors, tick, (a, sa), c.by * share, c.normal, c.into * share);
    }
    if share < 1.0 {
        knock(world, doors, tick, (b, sb), back * -c.by * (1.0 - share), back * -c.normal, c.into * (1.0 - share));
    }
}

/// [`keep_apart`] for the client, which knows of other ships only where they are. Those that stand
/// still are as good as walls, and the server settles the rest.
pub fn stop_at_ships(world: &World, doors: &AllDoors, ship: &mut ShipState, spec: &ShipSpec, others: &[Other], tick: Tick) {
    if parked(ship) || elsewhere(ship) {
        return;
    }
    for o in others.iter().filter(|o| o.vel.linear.length() < PARKED) {
        let Some((there, vel)) = world.change_frame(&o.pose, &o.vel, ship.pose.frame, tick) else { continue };
        if let Some(c) = contact((&ship.pose, ship.vel.linear, spec), (&there, vel.linear, o.spec)) {
            knock(world, doors, tick, (ship, spec), c.by, c.normal, c.into);
        }
    }
}
