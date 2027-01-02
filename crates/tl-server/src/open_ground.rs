//! "Land for me" away from any port. A pilot over a moon who has no pad from a tower gets level
//! ground below the ship, and the autopilot flies there as it would to a pad. Near a base of their own, or on
//! the way to one, that is its landing pad, or else level ground beside it.

use super::*;
use tl_flight::{auto, LandingTarget};
use tl_sim::base::HOME_REACH;

/// How far to look for level ground, metres, and how much further when there is none.
const LOOK: [f64; 2] = [3_000.0, 12_000.0];
/// Places tried each time.
const TRIES: usize = 1_500;
/// Ground this far round the middle of the ship should be level, metres: room for her and a first base.
const ROOM: f64 = 60.0;
/// Rise and fall within that, metres, that is as good as level, and the most to settle for close by.
const LEVEL: f64 = 1.5;
const ROUGH: f64 = 4.0;
/// Rise from one foot to another, as a share of how far apart they are, that a ship stands well on.
const TILT: f64 = 0.06;
/// A ship drifts a little on her way down: how far round each foot to look for an edge or a rock, metres,
/// and how much higher or lower the ground may be there.
const DRIFT: f64 = 4.0;
const EDGE: f64 = 1.0;
/// Kept from ports and outposts, metres. A little more than a base must be, so that one can be built here.
const PORTS: f64 = 3_300.0;
/// Kept from the middle of each plot of a base, on top of half the ship, metres: its corners are 57 off.
const BASES: f64 = 66.0;
/// How far from a base to look for level ground, metres, before looking as anywhere else. Drones and people
/// carry from a ship this near.
const BESIDE_HOME: f64 = 105.0;
/// No ship longer than this sets down on a base's pad, metres.
const PAD: f64 = 45.0;
/// A ship this near the middle of a pad is on it, metres.
const ON_PAD: f64 = 14.0;
/// Share of a tank that must be missing before a base fills it up.
const WORTH: f64 = 0.02;
/// A glide without engines needs a long run of smooth ground. How far to look for it, metres.
const GLIDE: f64 = 4_000.0;

/// Somewhere to keep clear of: its middle on the moon, and how far, metres.
type Kept = (DVec3, f64);

impl<S: Storage> Game<S> {
    /// Once a second: finds ground for whoever has the landing computer on and no pad, and forgets
    /// it when they switch the computer off or are down.
    pub(super) fn find_open_ground(&mut self) {
        let promised = |s: &Ship| self.stations.iter().any(|st| st.tower.pad(s.item).is_some());
        let alone: Vec<EntityId> = self.ships.iter().filter(|(_, s)| s.state.docking.is_none() && !promised(s)).map(|(id, _)| *id).collect();
        for id in alone {
            let s = &self.ships[&id];
            let wanted = s.levers.assists.autoland && s.pilot.is_some() && !s.state.is_down();
            if wanted == s.state.landing.is_some() {
                continue;
            }
            let found = if wanted { self.open_ground(id) } else { None };
            let Some(s) = self.ships.get_mut(&id) else { continue };
            if s.state.is_down() {
                s.bound = None; // arrived
            }
            match found {
                Some((pad, frame)) => {
                    give_pad(&self.world, &mut s.state, pad, frame, self.tick);
                }
                None => s.state.landing = None,
            }
        }
    }

    fn open_ground(&self, id: EntityId) -> Option<(LandingTarget, FrameId)> {
        let s = &self.ships[&id].state;
        if s.burn.is_some() || self.wicks.as_ref().and_then(|w| w.get(id)).is_some_and(|f| f.wick.crossing.is_some()) {
            return None;
        }
        let frame = pad_frame(&self.world, &s.pose, self.tick)?;
        let FrameId::Body(moon) = frame else { return None };
        let radius = self.world.body(moon)?.radius;
        let (here, vel) = self.world.change_frame(&s.pose, &s.vel, frame, self.tick)?;
        let up = here.pos.normalize();
        let land = |at: DVec3| self.world.height(moon, at.normalize());
        let long = |s: &Ship| self.specs[&s.model].size.max_element();

        let ports = self.world.bodies().iter().filter_map(|b| self.world.anchor(b.id)).filter(|a| a.frame == frame).map(|a| (a.pos, PORTS));
        let own = long(&self.ships[&id]);
        let feet = &self.specs[&self.ships[&id].model].gear.feet;
        let homes = self.making.as_ref().and_then(|m| m.homes());
        let bases = homes.iter().flat_map(|h| h.plots(moon)).map(|at| (at, BASES + own * 0.5));
        // Others standing here, and where they are about to.
        let ships = self.ships.iter().filter(|(other, s)| **other != id && s.state.pose.frame == frame).flat_map(|(_, s)| {
            let gap = own + long(s);
            [Some(s.state.pose.pos), s.state.landing.map(|l| l.pos)].into_iter().flatten().map(move |p| (p, gap))
        });
        let (ports, ships): (Vec<Kept>, Vec<Kept>) = (ports.collect(), ships.collect());
        let kept: Vec<Kept> = ports.iter().copied().chain(bases).chain(ships.iter().copied()).collect();
        let powered = !s.faults.engines_dead && s.fuel > 0.0;
        let pilot = self.ships[&id].pilot.filter(|_| powered);
        let home = pilot.zip(homes).and_then(|(who, h)| {
            let over = here.pos.normalize();
            let far = |b: &tl_bases::Base| over.angle_between(b.spot.turn() * DVec3::Y) * radius;
            let mut all: Vec<_> = h.homes_of(who, moon).map(|(base, b)| (self.ships[&id].bound != Some(base), far(b), b)).filter(|(other, far, _)| !other || *far < HOME_REACH).collect();
            all.sort_by(|a, b| a.0.cmp(&b.0).then(a.1.total_cmp(&b.1)));
            all.first().map(|(_, _, b)| (h, *b))
        });
        let with_room = |mut pad: LandingTarget| {
            let bottom = pad.pos.length() - radius;
            pad.clearance = auto::clearance(&pad, |at| land(at) - bottom);
            Some((pad, frame))
        };
        if let Some((h, b)) = home {
            let free = |at: DVec3| !ships.iter().any(|(s, _)| s.distance(at) < PAD);
            if let Some((at, nose, _)) = h.pads(b).into_iter().find(|p| own <= PAD && free(p.0)) {
                return with_room(LandingTarget::open(at, at.normalize(), nose));
            }
            let middle = b.spot.turn() * DVec3::Y * radius;
            // Nose away from the buildings, to leave without flying over them.
            let nose = |spot: DVec3| level_way(spot - middle, spot.normalize());
            let spot = level_ground(middle, &[BESIDE_HOME + own * 0.5, LOOK[0]], &kept, land, |at| unsteady(at, nose(at), feet, land));
            let (up, nose) = (spot.normalize(), nose(spot));
            return with_room(LandingTarget::open(up * (radius + land(spot)), up, nose));
        }

        // A fast ship needs room to stop, so look ahead of it.
        let level = vel.linear.reject_from_normalized(up);
        let ahead = if powered { level * level.length() / 10.0 } else { level * 20.0 };
        let mut near = (here.pos.normalize() * radius + ahead.clamp_length_max(60_000.0)).normalize() * radius;
        let reach = if powered { LOOK[0] } else { GLIDE };
        for (port, apart) in &ports {
            let port = port.normalize() * radius;
            let off = near - port;
            if off.length() < apart + reach {
                let away = off.reject_from_normalized(port.normalize()).try_normalize().unwrap_or(port.any_orthonormal_vector());
                near = (port + away * (apart + reach)).normalize() * radius;
            }
        }
        with_room(if powered {
            let nose = |spot: DVec3| level_way(here.forward(), spot.normalize());
            let spot = level_ground(near, &LOOK, &kept, land, |at| unsteady(at, nose(at), feet, land));
            let (up, nose) = (spot.normalize(), nose(spot));
            LandingTarget::open(up * (radius + land(spot)), up, nose)
        } else {
            auto::smoothest(near.normalize() * (radius + land(near)), GLIDE, land)
        })
    }

    /// Once a second: a ship that stands on a base's pad is filled up from the base's store.
    pub(super) fn fill_on_pads(&mut self) {
        let Some(homes) = self.making.as_ref().and_then(|m| m.homes()) else { return };
        let mut due = vec![];
        for (id, s) in &self.ships {
            let empty = 1.0 - s.state.fuel / self.specs[&s.model].fuel_capacity;
            let (FrameId::Body(moon), Some(who)) = (s.state.pose.frame, s.pilot) else { continue };
            if s.lent || empty < WORTH || !s.state.on_ground() {
                continue;
            }
            let on = |b: &tl_bases::Base| homes.pads(b).iter().any(|(at, _, fills)| *fills && at.distance(s.state.pose.pos) < ON_PAD);
            due.extend(homes.homes_of(who, moon).find(|(_, b)| on(b)).map(|(base, _)| (*id, who, base, empty)));
        }
        for (id, who, base, empty) in due {
            let now = self.making.as_ref().map_or(0, |m| m.minute(self.tick));
            let Some((kg, share)) = self.making.as_ref().and_then(|m| m.pad_fuel(&self.jobs, now, who, base, empty)) else { continue };
            let Some(s) = self.ships.get_mut(&id) else { continue };
            let (had, had_reserve, spec) = (s.state.fuel, s.state.reserve, &self.specs[&s.model]);
            s.state.fuel = (had + share * spec.fuel_capacity).min(spec.fuel_capacity);
            s.state.reserve = had_reserve.max(spec.lift.as_ref().map_or(0.0, |l| l.reserve));
            let record = self.ship_record(&self.ships[&id]);
            if let Some(Err(e)) = self.with_making(|m, jobs, _, _, _| m.fill_ship(jobs, now, who, base, kg, record)) {
                if let Some(s) = self.ships.get_mut(&id) {
                    (s.state.fuel, s.state.reserve) = (had, had_reserve);
                }
                log("filling up at a base", e);
            }
        }
    }
}

/// A direction laid flat on the ground.
fn level_way(way: DVec3, up: DVec3) -> DVec3 {
    way.reject_from_normalized(up).normalize_or(up.any_orthonormal_vector())
}

/// How badly a ship would stand with her middle over a place and her nose that way: up to 1 is well.
/// A narrow ship tips over on a side slope that is nothing over the whole length of a long one.
fn unsteady(at: DVec3, nose: DVec3, feet: &[DVec3], land: impl Fn(DVec3) -> f64) -> f64 {
    let right = nose.cross(at.normalize());
    let stand: Vec<_> = feet.iter().map(|f| at + right * f.x - nose * f.z).map(|p| (p, land(p))).collect();
    let mut worst: f64 = 0.0;
    for (i, (a, high)) in stand.iter().enumerate() {
        for (b, other) in &stand[i + 1..] {
            worst = worst.max((high - other).abs() / (TILT * a.distance(*b)).max(0.1));
        }
        for k in 0..8 {
            worst = worst.max((land(beside(*a, DRIFT, k as f64 * std::f64::consts::FRAC_PI_4)) - high).abs() / EDGE);
        }
    }
    worst
}

/// The nearest level ground to a place on a moon, or the most level there is. `land` is the height of
/// the ground at a position, and `unsteady` how badly the ship would stand there: up to 1 is well.
fn level_ground(near: DVec3, look: &[f64], kept: &[Kept], land: impl Fn(DVec3) -> f64, unsteady: impl Fn(DVec3) -> f64) -> DVec3 {
    let mut best = (f64::INFINITY, near);
    for reach in look {
        for i in 0..TRIES {
            // An even spread, from the middle outwards.
            let spot = beside(near, *reach * (i as f64 / TRIES as f64).sqrt(), i as f64 * 2.399_963);
            let here = land(spot);
            let real = spot.normalize() * (near.length() + here);
            if kept.iter().any(|(at, apart)| at.distance_squared(real) < apart * apart) {
                continue;
            }
            // Stops counting as soon as somewhere else is better.
            let mut rough: f64 = 0.0;
            'round: for ring in 1..=3 {
                for k in 0..8 {
                    let off = land(beside(spot, ROOM * ring as f64 / 3.0, k as f64 * std::f64::consts::FRAC_PI_4)) - here;
                    rough = rough.max(off.abs());
                    if rough >= best.0 {
                        break 'round;
                    }
                }
            }
            if rough < best.0 {
                rough = rough.max(unsteady(spot) * LEVEL);
            }
            if rough < best.0 {
                best = (rough, spot);
                if rough <= LEVEL {
                    return spot;
                }
            }
        }
        if best.0 < ROUGH {
            break;
        }
    }
    best.1
}

/// So many metres over the ground from a place, in a direction.
fn beside(from: DVec3, far: f64, turn: f64) -> DVec3 {
    let up = from.normalize();
    let ahead = up.any_orthonormal_vector();
    (from + (ahead * turn.cos() + up.cross(ahead) * turn.sin()) * far).normalize() * from.length()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn picks_level_ground_close_by_and_keeps_off_what_is_there() {
        let near = DVec3::Y * 200_000.0;
        // A steep hillside to the east of a line 500 m away, and level to the west of it.
        let land = |at: DVec3| (at.x + 500.0).max(0.0) * 0.5;
        let spot = level_ground(near, &LOOK, &[], land, |_| 0.0);
        assert!(spot.x < -500.0 - ROOM * 0.8 && spot.distance(near) < 800.0, "{spot}");
        let kept = [(spot, 400.0)];
        let other = level_ground(near, &LOOK, &kept, land, |_| 0.0);
        assert!(other.x < -500.0 && other.distance(spot) >= 399.0, "{other}");
    }

    #[test]
    fn takes_the_best_there_is_on_broken_ground() {
        let near = DVec3::Y * 200_000.0;
        let land = |at: DVec3| (at.x * 0.01).sin() * 60.0;
        assert!(level_ground(near, &LOOK, &[], land, |_| 0.0).is_finite());
    }

    /// The Relay's two main feet are 3.4 m apart. On ground that passed for level she rolled over on her side.
    #[test]
    fn every_ship_stands_well_where_it_sets_her_down_on_oru() {
        let world = World::tamber();
        let moon = tl_world::body::ORU;
        let radius = world.body(moon).unwrap().radius;
        let land = |at: DVec3| world.height(moon, at.normalize());
        let mut before = 0;
        for (i, model) in ["relay", "tern", "fry", "gannet"].iter().enumerate() {
            let feet = &tl_sim::cabin::ship_spec(model).unwrap().gear.feet;
            for k in 0..15 {
                let near = beside(DVec3::Y * radius, 20_000.0 + 9_000.0 * k as f64, k as f64 * 2.4 + i as f64);
                let way = |at: DVec3| level_way(DVec3::new(1.0, 0.3, 0.2), at.normalize());
                let bad = |at: DVec3| unsteady(at, way(at), feet, land);
                let old = bad(level_ground(near, &LOOK, &[], land, |_| 0.0));
                before += usize::from(old > 1.25);
                let spot = level_ground(near, &LOOK, &[], land, bad);
                // A little over 1 is the best there is within 3 km.
                assert!(bad(spot) <= 1.25, "{model} at {spot}: {}", bad(spot));
            }
        }
        assert!(before > 0, "the old way was good enough here: this tests nothing");
    }
}
