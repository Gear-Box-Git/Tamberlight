use crate::{
    parts::PartKind,
    rng,
    spec::{off_line, Bay, SystemsSpec},
    state::*,
};
use glam::DVec3;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Damage {
    /// Some gets through shields, and armour stops less of it. Runs out of rounds.
    Shell,
    /// Stopped dead by a shield, and wears armour away. Runs hot.
    Beam,
    /// Drains shields and blows fuses. Hardly marks the hull.
    Stunner,
    /// Missiles, torpedoes, collisions.
    Blast,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Hit {
    /// Where on the hull, ship axes.
    pub at: DVec3,
    /// Which way it is going, ship axes.
    pub dir: DVec3,
    pub damage: f64,
    pub kind: Damage,
    /// The attacker's scanner has called out weak spots.
    pub weak_spots: bool,
}

/// Where the damage went. The law forgives stray fire that only touched the shield.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct HitResult {
    pub shield: f64,
    pub plate: f64,
    pub hull: f64,
}

/// Seconds a collapsed side stays down at normal power.
pub const COLLAPSED: f64 = 14.0;

/// Lands one hit: shield, then plate, then hull, then whatever was behind it.
pub fn hit(s: &mut Systems, spec: &SystemsSpec, h: &Hit, events: &mut Vec<Event>) -> HitResult {
    let mut res = HitResult::default();
    if s.structure <= 0.0 || !h.damage.is_finite() || h.damage <= 0.0 {
        return res;
    }
    let before = s.status(spec);
    let dir = h.dir.normalize_or(-h.at.normalize_or(DVec3::Y));
    let mut left = h.damage;

    let side = spec.side(h.at);
    let (stopped, drain) = match h.kind {
        Damage::Shell => (0.75, 1.0),
        Damage::Beam => (1.0, 1.0),
        Damage::Stunner => (1.0, 1.6),
        Damage::Blast => (1.0, 1.0),
    };
    let up = if s.dark { 0.0 } else { s.shield.sides[side] };
    if up > 0.0 {
        let soaked = (left * stopped).min(up / drain);
        s.shield.sides[side] -= soaked * drain;
        res.shield = soaked;
        left -= soaked;
        if s.shield.sides[side] <= 1.0e-9 {
            s.shield.sides[side] = 0.0;
            s.shield.down[side] = COLLAPSED;
            events.push(Event::ShieldDown { side });
        }
    }
    if left <= 0.0 {
        return res;
    }

    let room = pick_room(s, spec, h.at, dir);
    if h.kind == Damage::Stunner {
        let bay = spec.bays.iter().filter(|b| b.room == room).min_by(|a, b| {
            off_line(a.at, h.at, dir).total_cmp(&off_line(b.at, h.at, dir))
        });
        if let Some(kind) = bay.map(|b| b.part) {
            if rng::chance(&mut s.seed, left / 60.0) {
                s.blow_fuse(kind, events);
            }
        }
        left *= 0.1;
    }

    let nearest = (0..spec.plates.len())
        .min_by(|&a, &b| spec.plates[a].at.distance(h.at).total_cmp(&spec.plates[b].at.distance(h.at)));
    if let Some(i) = nearest.filter(|&i| s.plates[i] > 0.0) {
        let (stops, wear) = match h.kind {
            Damage::Shell => (0.75, 1.0),
            Damage::Beam => (1.0, 1.35),
            _ => (0.9, 1.0),
        };
        // A called weak spot is a seam between plates.
        let seam = if h.weak_spots { 0.3 } else { 1.0 };
        let soaked = (left * spec.plates[i].stops * stops * seam).min(s.plates[i] / wear);
        s.plates[i] -= soaked * wear;
        res.plate = soaked;
        left -= soaked;
        if s.plates[i] <= 1.0e-9 {
            s.plates[i] = 0.0;
            events.push(Event::PlateLost { plate: i });
        }
    }

    res.hull = left;
    wound(s, spec, left);
    outside_parts(s, spec, h.at, left, events);
    inside(s, spec, h, dir, room, left, events);
    crate::step::report(before, s, spec, events);
    res
}

/// Takes damage off the hull, and off the wreck once the hull is gone. One ordinary hit cannot do
/// both, so a ship is dead in space before it blows up unless the blow was enormous.
pub fn wound(s: &mut Systems, spec: &SystemsSpec, damage: f64) {
    if s.hull > 0.0 {
        s.hull -= damage;
        if s.hull <= 0.0 {
            if -s.hull > spec.structure * 1.5 {
                s.structure = 0.0;
            }
            s.hull = 0.0;
        }
    } else {
        s.structure = (s.structure - damage).max(0.0);
    }
}

/// A shot often goes through one room into the next.
fn pick_room(s: &mut Systems, spec: &SystemsSpec, at: DVec3, dir: DVec3) -> usize {
    let line = spec.rooms_on_line(at, dir);
    line.iter().copied().find(|_| rng::chance(&mut s.seed, 0.45)).unwrap_or(line[0])
}

/// Any part in the room may be hit, those close to the line most of all.
fn pick_part(s: &mut Systems, spec: &SystemsSpec, at: DVec3, dir: DVec3, room: usize) -> Option<PartKind> {
    let near = |b: &Bay| 1.0 / (0.3 + off_line(b.at, at, dir));
    let bays = || spec.bays.iter().filter(|b| b.room == room);
    let mut left = rng::unit(&mut s.seed) * bays().map(near).sum::<f64>();
    bays()
        .find(|b| {
            left -= near(b);
            left <= 0.0
        })
        .map(|b| b.part)
}

/// Flaps and heat tiles, which are reached from outside.
fn outside_parts(s: &mut Systems, spec: &SystemsSpec, at: DVec3, damage: f64, events: &mut Vec<Event>) {
    let v = at / spec.half;
    if v.y < -0.4 {
        s.tiles_lost = (s.tiles_lost + 0.4 * damage / spec.hull).min(1.0);
    }
    let i = (v.x > 0.0) as usize;
    if spec.flaps.is_some() && v.x.abs() > 0.55 && v.z > 0.0 && s.flap_jam[i].is_none() && rng::chance(&mut s.seed, 2.0 * damage / spec.hull) {
        s.flap_jam[i] = Some((rng::unit(&mut s.seed) - 0.5) * 0.5);
        events.push(Event::FlapJammed { right: i == 1 });
    }
}

fn inside(s: &mut Systems, spec: &SystemsSpec, h: &Hit, dir: DVec3, room: usize, damage: f64, events: &mut Vec<Event>) {
    if rng::chance(&mut s.seed, if h.weak_spots { 0.85 } else { 0.55 }) {
        if let Some(kind) = pick_part(s, spec, h.at, dir, room) {
            s.hurt_part(kind, damage * 1.5, events);
        }
    }
    // Big blows hole the hull and start fires; a peppering of small ones seldom does.
    if rng::chance(&mut s.seed, damage / 120.0) {
        s.rooms[room].breach = (s.rooms[room].breach + 0.002).min(0.5);
        events.push(Event::Holed { room });
    }
    if rng::chance(&mut s.seed, damage / 500.0) {
        s.ignite(room, 0.1, events);
    }
    for i in 0..s.people.len() {
        let p = &s.people[i];
        if p.room == room && rng::chance(&mut s.seed, damage / 500.0) {
            let who = p.id;
            events.push(Event::PersonHit { who, damage: 25.0 + 0.5 * damage.min(100.0) });
        }
    }
}
