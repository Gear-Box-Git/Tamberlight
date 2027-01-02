//! Looks round for ships that fly themselves: other ships, rocks, the land and roofs ahead, and the way
//! round a station to the front of a hangar. What they do about it is `tl_flight::clear`.

use crate::{
    hull::{balls, AllDoors},
    meet::Other,
    pads::{pad_list, Pad},
    place::{Doors, Nearest},
    rough::rocks_at,
    scene::{nearby, Built},
};
use glam::{DQuat, DVec3};
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_flight::{
    auto::door_gate,
    clear::{around, Ahead, Around, Near, Roof, Via, LOOKS, MOST},
    LandingTarget, ShipSpec, ShipState,
};
use tl_world::{body, data::Kind, Environment, World};

/// How far off another ship matters, metres: two fast ones need kilometres to stop in.
const SHIPS: f64 = 15_000.0;
/// The same for rocks, which are only worked out where someone looks.
const ROCKS: f64 = 600.0;
/// The same for walls.
const WALLS: f64 = 500.0;
/// The same for whole stations.
const STATIONS: f64 = 5_000.0;
/// Nearer than this many times their sizes, the shapes of two ships count, not just how far they reach.
const SHAPES: f64 = 3.0;
/// Slower than this a ship stands still, m/s.
const STILL: f64 = 0.5;
/// A ship this high over its moon's mean ground has no hill ahead of it, metres.
const OVER_HILLS: f64 = 12_000.0;
/// A ship this near to its pad on the ground looks whether the roof over it is open, metres.
const ROOFS: f64 = 2_000.0;
/// Seconds of flight ahead to look at the land, and the least and most metres.
const LOOK: f64 = 20.0;
const LOOK_FAR: (f64, f64) = (600.0, 6_000.0);
/// Room to leave round a station, metres, and how far the turning rim of Corrin reaches up and down.
/// The rim has no boxes of its own.
const STATION: f64 = 20.0;
const RIM: f64 = 13.0;

/// What a ship that is about to fly itself for a tick has round it.
pub(crate) fn look(world: &World, doors: &AllDoors, ship: &ShipState, spec: &ShipSpec, rest: DVec3, tick: Tick) -> Around {
    let mut all = Around { land: land(world, doors, ship, spec, tick), ..Around::default() };
    let pad = ship.landing.filter(|p| p.door > 0.0 && ship.docking.is_none());
    let mut near: Vec<(f64, Near)> = ships(world, &doors.2, ship, spec, rest, tick);
    all.via = pad.and_then(|p| {
        let bay = bay_of(&p, ship.pose.frame)?;
        let taken = near.iter().any(|(_, n)| bay.has_in_it(&Pose { pos: ship.pose.pos + n.at, ..ship.pose }));
        via(doors, ship, spec, &p, bay, taken)
    });
    all.roof = ship.landing.filter(|p| p.door <= 0.0).and_then(|p| roof(world, doors, ship, &p, &near, tick));
    near.extend(rocks(world, ship, spec, tick));
    near.sort_by(|a, b| a.0.total_cmp(&b.0));
    let mut near = near.into_iter().take(MOST).map(|n| n.1);
    all.near = std::array::from_fn(|_| near.next());
    all
}

/// What a ship run by the server has round it in a fight or on a trip: other ships, rocks, the walls of
/// stations and the ground.
pub fn round_about(world: &World, doors: &AllDoors, ship: &ShipState, spec: &ShipSpec, tick: Tick) -> Around {
    let rest = world.sample(&ship.pose, tick).rest;
    let mut near = ships(world, &doors.2, ship, spec, rest, tick);
    near.extend(rocks(world, ship, spec, tick));
    near.extend(station(world, ship, spec, rest, tick).or_else(|| wall(world, doors, ship, spec, rest, tick)));
    if let Some(g) = crate::ground_under(world, &ship.pose, tick) {
        let own = spec.size.length() / 2.0;
        let n = Near { away: g.normal, gap: g.height - own, vel: rest, at: -g.normal * (g.height + own), size: own, still: true };
        near.push((pressing(ship, &n), n));
    }
    near.sort_by(|a, b| a.0.total_cmp(&b.0));
    let mut near = near.into_iter().take(MOST).map(|n| n.1);
    Around { near: std::array::from_fn(|_| near.next()), ..Around::default() }
}

/// The whole of a station, arms and all, for a ship that is outside it: a ball is easier to go round
/// than what is in it.
fn station(world: &World, ship: &ShipState, spec: &ShipSpec, rest: DVec3, tick: Tick) -> Option<(f64, Near)> {
    let own = spec.size.length() / 2.0;
    let close = nearby(world, ship.pose, STATIONS, tick).filter_map(|(_, b)| {
        let FrameId::Body(id) = b.pose.frame else { return None };
        world.body(id).filter(|b| b.kind == Kind::Station)?;
        Some((b.pose.frame, b.pose.pos.length() + b.reach))
    });
    let (frame, reach) = close.fold(None, |far: Option<(FrameId, f64)>, b| match far {
        Some(f) if f.0 != b.0 || f.1 > b.1 => Some(f),
        _ => Some(b),
    })?;
    let (here, _) = world.change_frame(&ship.pose, &Velocity::default(), frame, tick)?;
    let reach = reach.max(rim(frame)) + STATION;
    let far = here.pos.length();
    if far < reach + own || far > reach + own + STATIONS {
        return None;
    }
    let way = ship.pose.rot * here.rot.inverse() * here.pos;
    let n = Near { away: way / far, gap: far - reach - own, vel: rest, at: -way, size: reach + own, still: true };
    Some((pressing(ship, &n), n))
}

/// The nearest wall of any building close by.
fn wall(world: &World, doors: &AllDoors, ship: &ShipState, spec: &ShipSpec, rest: DVec3, tick: Tick) -> Option<(f64, Near)> {
    let own = spec.size.length() / 2.0;
    let mut best: Option<(f64, DVec3)> = None;
    for b in nearby(world, ship.pose, WALLS + own, tick).map(|(_, b)| b).chain(doors.1.iter().map(|s| &*s.built)) {
        let Some((here, _)) = world.change_frame(&ship.pose, &Velocity::default(), b.pose.frame, tick) else { continue };
        let local = b.pose.rot.inverse() * (here.pos - b.pose.pos);
        if local.length() > b.reach + own + WALLS {
            continue;
        }
        let turn = ship.pose.rot * here.rot.inverse() * b.pose.rot;
        if let Some((far, way)) = b.nearest(local, best.map_or(own + WALLS, |b| b.0)) {
            best = Some((far, turn * way));
        }
    }
    // The rim has no boxes, but nobody should fly through it.
    let hub = FrameId::Body(body::CORRIN);
    if let Some((here, _)) = world.change_frame(&ship.pose, &Velocity::default(), hub, tick) {
        let p = here.pos;
        let flat = DVec3::new(p.x, 0.0, p.z).clamp_length_max(rim(hub));
        let way = p - DVec3 { y: p.y.clamp(-RIM, RIM), ..flat };
        if way.length() < best.map_or(own + WALLS, |b| b.0) {
            best = Some((way.length(), ship.pose.rot * here.rot.inverse() * way));
        }
    }
    let (far, way) = best?;
    let away = way.normalize_or(DVec3::Y);
    let n = Near { away, gap: far - own, vel: rest, at: -away * far, size: own, still: true };
    Some((pressing(ship, &n), n))
}

/// Seconds, more or less, until the two meet.
fn pressing(ship: &ShipState, n: &Near) -> f64 {
    n.gap.max(0.0) / (1.0 + (n.vel - ship.vel.linear).dot(n.away).max(0.0))
}

fn ships(world: &World, others: &[Other], ship: &ShipState, spec: &ShipSpec, rest: DVec3, tick: Tick) -> Vec<(f64, Near)> {
    let own = spec.size.length() / 2.0;
    let near = |o: &Other| {
        // The list has every ship in it, this one too.
        if o.pose == ship.pose {
            return None;
        }
        let (there, vel) = if o.pose.frame == ship.pose.frame { (o.pose, o.vel) } else { world.change_frame(&o.pose, &o.vel, ship.pose.frame, tick)? };
        let (at, size) = (there.pos - ship.pose.pos, o.spec.size.length() / 2.0);
        let far = at.length();
        if far > SHIPS {
            return None;
        }
        let (gap, away) = if far < (own + size) * SHAPES {
            let (ours, theirs) = (balls(spec), balls(o.spec));
            let pairs = ours.iter().flat_map(|(p, r)| theirs.iter().map(move |(q, s)| (ship.pose.rot * *p - at - there.rot * *q, r + s)));
            pairs.map(|(d, r)| (d.length() - r, d)).min_by(|a, b| a.0.total_cmp(&b.0))?
        } else {
            (far - own - size, -at)
        };
        let n = Near { away: away.normalize_or(DVec3::Y), gap, vel: vel.linear, at, size: size + own, still: (vel.linear - rest).length() < STILL };
        Some((pressing(ship, &n), n))
    };
    others.iter().filter_map(near).collect()
}

fn rocks(world: &World, ship: &ShipState, spec: &ShipSpec, tick: Tick) -> Vec<(f64, Near)> {
    let own = spec.size.length() / 2.0;
    let Some((sys, _)) = world.change_frame(&ship.pose, &Velocity::default(), FrameId::System, tick) else { return Vec::new() };
    if world.belt().is_none_or(|b| b.gap(sys.pos) > ROCKS) {
        return Vec::new();
    }
    let near = |r: crate::rough::Rough| {
        let gaps = balls(spec).into_iter().map(|(at, size)| {
            let (gap, away) = r.gap(ship.pose.pos + ship.pose.rot * at);
            (gap - size, away)
        });
        let (gap, away) = gaps.min_by(|a, b| a.0.total_cmp(&b.0)).expect("a ship has an outline");
        let at = r.middle() - ship.pose.pos;
        let n = Near { away, gap, vel: r.speed(ship.pose.pos - away * gap), at, size: (at.length() - gap).max(0.0) + own, still: true };
        (pressing(ship, &n), n)
    };
    rocks_at(world, &ship.pose, ROCKS, tick).into_iter().map(near).filter(|n| n.1.gap < ROCKS).collect()
}

/// The heights of the land and the roofs along the way the ship is moving, as far as its pad.
fn land(world: &World, doors: &AllDoors, ship: &ShipState, spec: &ShipSpec, tick: Tick) -> Option<Ahead> {
    let (pad, FrameId::Body(id)) = (ship.landing?, ship.pose.frame) else { return None };
    let moon = world.body(id).filter(|m| m.ground.is_some())?;
    let pos = ship.pose.pos;
    let (high, up) = (pos.length(), pos.normalize());
    if high - moon.radius > OVER_HILLS {
        return None;
    }
    let to_pad = (pad.pos - pos).reject_from_normalized(up);
    let range = to_pad.length() - spec.size.max_element();
    let level = ship.vel.linear.reject_from_normalized(up);
    let speed = level.length();
    let way = if speed > 3.0 { level / speed } else { to_pad.normalize_or_zero() };
    // Past the pad it does not go, if that is where it is heading.
    let far = (speed * LOOK).clamp(LOOK_FAR.0, LOOK_FAR.1);
    let far = if way.dot(to_pad) > 0.9 * to_pad.length() { far.min(range) } else { far };
    if far < 20.0 || way == DVec3::ZERO {
        return None;
    }
    let step = far / LOOKS as f64;
    let close: Vec<_> = nearby(world, ship.pose, far, tick).map(|(_, b)| b).chain(doors.1.iter().map(|s| &*s.built)).filter_map(|b| {
        let (here, _) = world.change_frame(&ship.pose, &Velocity::default(), b.pose.frame, tick)?;
        // Turns the ship's frame into the building's.
        (here.pos.distance(b.pose.pos) < far + b.reach).then(|| (b, here.pos, here.rot * ship.pose.rot.inverse()))
    }).collect();
    let tops = std::array::from_fn(|i| {
        let off = way * (step * (i + 1) as f64);
        let out = (pos + off).normalize();
        let land = world.surface(id, out * moon.radius).map_or(0.0, |s| s.0);
        let roof = |(b, at, turn): &(&Built, DVec3, DQuat)| {
            let spot = *at + *turn * off;
            (spot.distance(b.pose.pos) < b.reach).then(|| b.roof(spot).map(|y| y - at.y))?
        };
        close.iter().filter_map(roof).fold(moon.radius + land - high, f64::max)
    });
    Some(Ahead { step, tops })
}

/// The pad an autopilot has been shown, if it is in a hangar. Only stations in space have any it must go round.
fn bay_of(to: &LandingTarget, frame: FrameId) -> Option<&'static Pad> {
    let FrameId::Body(id) = frame else { return None };
    pad_list(id).iter().filter(|p| p.bay.is_some()).min_by(|a, b| a.pose.pos.distance(to.pos).total_cmp(&b.pose.pos.distance(to.pos)))
}

/// The bay on the ground that a pad is in, and whether the way down into it is free.
fn roof(world: &World, doors: &AllDoors, ship: &ShipState, pad: &LandingTarget, near: &[(f64, Near)], tick: Tick) -> Option<Roof> {
    if ship.pose.pos.distance(pad.pos) > ROOFS {
        return None;
    }
    let inside = |pos: DVec3, frame| world.change_frame(&Pose { pos, ..ship.pose }, &Velocity::default(), frame, tick).map(|p| p.0);
    let (bay, home) = nearby(world, ship.pose, ROOFS, tick).filter(|(_, b)| b.bay.is_some()).find_map(|(_, b)| {
        let FrameId::Body(id) = b.pose.frame else { return None };
        let there = inside(pad.pos, b.pose.frame)?;
        let bay = pad_list(id).iter().find(|p| p.bay.is_some() && p.pose.pos.distance(there.pos) < 2.0)?;
        Some((bay, bay.bay?))
    })?;
    let (built, leaves) = doors.get(home)?;
    let shut = built.place.point("door_main_1").is_some_and(|p| leaves.open(&p.name) < 0.99);
    let taken = || near.iter().filter_map(|(_, n)| inside(ship.pose.pos + n.at, built.pose.frame)).any(|p| bay.has_in_it(&p));
    Some(Roof { top: built.pose.pos.y + built.top - bay.pose.pos.y, shut: shut || taken() })
}

/// A corner to go round, if the front of the hangar cannot be reached straight from here.
fn via(doors: &AllDoors, ship: &ShipState, spec: &ShipSpec, pad: &LandingTarget, bay: &Pad, taken: bool) -> Option<Via> {
    let pos = ship.pose.pos;
    let gate = door_gate(pad, spec);
    let off = pos - gate;
    let out = off.dot(pad.heading);
    let aside = (off - pad.heading * out).length();
    let here = |(b, _): &(&Built, &Doors)| b.pose.frame == ship.pose.frame;
    let half = spec.size.x.max(spec.size.z) / 2.0;
    if out < 0.0 && aside < 3.0 && (pos - pad.pos).dot(pad.heading) > 0.0 {
        return None; // on the way in
    }
    if aside < 12.0 + out.max(0.0) * 0.15 && out > -half {
        // In front of it. Nobody flies into a door that is still shut, or a hangar with a ship in it.
        let (home, leaves) = doors.buildings().nth(bay.bay?)?;
        let shut = home.place.point("door_main_1").is_some_and(|p| leaves.open(&p.name) < 0.99);
        return (shut || taken).then_some(Via { to: gate, most: f64::INFINITY });
    }
    let own = spec.size.length() / 2.0;
    let station: Vec<_> = doors.buildings().filter(here).collect();
    let reach = station.iter().map(|(b, _)| b.pose.pos.length() + b.reach).fold(rim(ship.pose.frame), f64::max);
    let room = reach + own + STATION;
    if pos.length() > room {
        let edge = (room * room - gate.reject_from_normalized(pad.heading).length_squared()).max(0.0).sqrt();
        let goal = gate + pad.heading * (edge - gate.dot(pad.heading) + 10.0).max(10.0);
        let way = around(DVec3::ZERO, room, pad.up, pos, goal);
        return Some(Via { to: pos + way, most: 8.0 + (pos.length() - room) * 0.2 });
    }
    // Out from among the arms and hangars first, by the clearest way that leads towards the front.
    let front = (gate + pad.heading * room - pos).normalize_or(pad.heading);
    let best = pos.normalize_or(front) + front * 0.5;
    let mut ways: Vec<DVec3> = (0..26).map(|n| {
        let y = 1.0 - (n as f64 + 0.5) / 13.0;
        let (s, c) = (n as f64 * 2.399_963_229_728_653).sin_cos();
        let flat = (1.0 - y * y).sqrt();
        DVec3::new(flat * c, y, flat * s)
    }).chain([pos.normalize_or(front)]).collect();
    ways.sort_by(|a, b| b.dot(best).total_cmp(&a.dot(best)));
    // With room to spare if it can be had. In a narrow place, slowly and with less.
    [(own + 4.0, 1.0), (spec.size.max_element() / 2.0 + 1.0, 0.5)].into_iter().find_map(|(radius, slow)| {
        let free = |to: DVec3| is_free(&station, rim(ship.pose.frame), pos, to, radius);
        if free(gate) {
            return Some(Via { to: gate, most: 15.0 * slow });
        }
        let way = ways.iter().find(|w| {
            let along = pos.dot(**w);
            free(pos + **w * ((along * along + room * room - pos.length_squared()).sqrt() - along))
        })?;
        Some(Via { to: pos + *way * room, most: 12.0 * slow })
    })
}

/// How far the rim that turns round a station reaches. 0 for one without.
pub(crate) fn rim(station: FrameId) -> f64 {
    if station == FrameId::Body(body::CORRIN) { 245.0 } else { 0.0 }
}

/// Whether a ball can go straight from one place to another in a station's frame.
fn is_free(station: &[(&Built, &Doors)], rim: f64, from: DVec3, to: DVec3, radius: f64) -> bool {
    let way = to - from;
    let steps = (way.length() / (radius * 0.5)).ceil().max(1.0) as u32;
    let off_rim = |at: DVec3| (at.y.abs() - RIM).max(at.x.hypot(at.z) - rim);
    // One that is already close under the rim may leave it, but not go any nearer.
    let least = radius.min(off_rim(from) - 0.1);
    (0..=steps).map(|i| from + way * (f64::from(i) / f64::from(steps))).all(|at| {
        if rim > 0.0 && off_rim(at) < least {
            return false;
        }
        station.iter().all(|(b, _)| {
            let local = b.pose.rot.inverse() * (at - b.pose.pos);
            if local.length() > b.reach + radius {
                return true;
            }
            b.near(local, radius).all(|i| {
                let (c, (middle, size)) = (&b.place.colliders[i], &b.round[i]);
                middle.distance_squared(local) > (size + radius).powi(2) || matches!(c.nearest(local), Nearest::Outside(p) if p.distance(local) > radius)
            })
        })
    })
}
