//! How each kind decides. `group` sets the shared mood once a step; `one` moves one animal.

mod floater;
mod giant;
mod herd;
mod lurker;
mod pack;
mod swimmer;

use crate::drive::{flat, Wish};
use crate::wildlife::View;
use crate::{Act, Animal, AnimalId, Event, Group, Mind, Presence, PresenceKind, Spec};
use glam::{DQuat, DVec3};
use tl_core::EntityId;

pub(crate) type Bites = Vec<(AnimalId, f64)>;

pub(crate) fn group(g: &mut Group, spec: &Spec, v: &View, members: &[usize]) {
    match &spec.mind {
        Mind::Herd { .. } => herd::group(g, spec, v, members),
        Mind::Pack { .. } => pack::group(g, spec, v, members),
        Mind::Lurker { .. } => {}
        Mind::Swimmer { .. } => swimmer::group(g, spec, v, members),
        Mind::Floater { .. } => floater::group(g, spec, v, members),
        Mind::Giant { .. } => {}
    }
}

#[allow(clippy::too_many_arguments)]
pub(crate) fn one(a: &mut Animal, rank: usize, count: usize, g: &mut Group, spec: &Spec, v: &View, bites: &mut Bites, ev: &mut Vec<Event>) {
    match &spec.mind {
        Mind::Herd { .. } => herd::one(a, rank, g, spec, v, ev),
        Mind::Pack { .. } => pack::one(a, rank, count, g, spec, v, bites, ev),
        Mind::Lurker { .. } => lurker::one(a, g, spec, v, ev),
        Mind::Swimmer { .. } => swimmer::one(a, g, spec, v, ev),
        Mind::Floater { .. } => floater::one(a, rank, g, spec, v, ev),
        Mind::Giant { .. } => giant::one(a, g, spec, v, ev),
    }
}

/// How far away this animal can tell something is there.
fn carries(spec: &Spec, p: &Presence) -> f64 {
    spec.notice * (1.0 + p.vel.length().min(12.0) / 4.0 + p.noise.max(0.0).sqrt() * 1.5)
}

fn nearest<'a>(v: &View<'a>, pos: DVec3, kind: Option<PresenceKind>) -> Option<(&'a Presence, f64)> {
    v.around
        .iter()
        .filter(|p| kind.is_none_or(|k| k == p.kind))
        .map(|p| (p, p.pos.distance(pos)))
        .min_by(|a, b| a.1.total_cmp(&b.1))
}

fn presence<'a>(v: &View<'a>, id: EntityId) -> Option<&'a Presence> {
    v.around.iter().find(|p| p.entity == id)
}

/// Push away from group members that are too close.
fn spread(a: &Animal, v: &View, gap: f64) -> DVec3 {
    v.all
        .iter()
        .filter(|b| b.id != a.id && b.group == a.group)
        .map(|b| {
            let d = a.pos - b.pos;
            let r = d.length();
            if r > gap || r < 1e-6 { DVec3::ZERO } else { d / r * (1.0 - r / gap) }
        })
        .sum()
}

/// A stable place in the group: sunflower spacing around the shared goal.
fn slot(g: &Group, v: &View, rank: usize, gap: f64) -> DVec3 {
    let up = v.hab.up(g.goal);
    let side = up.any_orthonormal_vector();
    g.goal + DQuat::from_axis_angle(up, rank as f64 * 2.399_963) * side * gap * (rank as f64).sqrt()
}

/// Every so often the group picks somewhere else in its range.
fn roam(g: &mut Group, v: &View, seconds: f64) {
    if g.rng.every(seconds, v.dt) {
        let up = v.hab.up(g.home);
        let (turn, r) = (g.rng.unit() * std::f64::consts::TAU, g.rng.unit().sqrt() * g.range);
        let mut p = g.home + DQuat::from_axis_angle(up, turn) * up.any_orthonormal_vector() * r;
        if crate::wildlife::on_solid(g.kind) {
            if let Some(s) = v.hab.ground(p) {
                p = s.point;
            }
        }
        if v.hab.allowed(g.kind, p) {
            g.goal = p;
        }
    }
}

/// Go to a point, slowing to a stop on arrival.
fn walk_to(a: &Animal, v: &View, to: DVec3, speed: f64, arrive: f64) -> Wish {
    let d = flat(to - a.pos, v.hab.up(a.pos));
    if d.length() < arrive { Wish::default() } else { Wish { vel: d.normalize() * speed, ..Wish::default() } }
}

/// Did the clip reach its hit moment this step? True once per attack.
fn lands(a: &mut Animal, act: Act, at: f64) -> bool {
    let now = a.act == act && a.act_for >= at && !a.hit_done;
    if now {
        a.hit_done = true;
    }
    now
}

/// Ask for a call or warning, and report the voice when it starts.
fn speak(a: &mut Animal, act: Act, ev: &mut Vec<Event>) {
    let was = a.act;
    if a.request(act) && was != act {
        ev.push(Event::Voice { by: a.id, act });
    }
}

/// Bend a course round walls and drops: the smallest turn whose next few metres are free.
fn clear_way(a: &Animal, spec: &Spec, v: &View, vel: DVec3) -> DVec3 {
    let up = v.hab.up(a.pos);
    let Some(dir) = vel.try_normalize() else { return vel };
    let far = spec.radius * 2.0 + a.speed.max(a.slip.abs()) * 0.8;
    let free = |d: DVec3| [0.4, 1.0].iter().all(|k| v.hab.allowed(a.kind, a.pos + d * far * *k));
    // keep going round the side it is already turning to, so it does not dither
    let first = if drive_side(a, dir, up) { 1.0 } else { -1.0 };
    [0.0, 0.45, -0.45, 0.9, -0.9, 1.35, -1.35, 1.8, -1.8, 2.3, -2.3]
        .iter()
        .map(|t| DQuat::from_axis_angle(up, t * first) * dir)
        .find(|d| free(*d))
        .unwrap_or(-dir)
        * vel.length()
}

/// True if the animal already points to the left of `dir`.
fn drive_side(a: &Animal, dir: DVec3, up: DVec3) -> bool {
    crate::drive::angle(dir, a.heading, up) > 0.0
}
