//! "Land for me" away from any port. A pilot over a moon who has no pad from a tower gets level
//! ground below the ship, and the autopilot flies there as it would to a pad.

use super::*;
use tl_flight::{auto, LandingTarget};

/// How far to look for level ground, metres, and how much further when there is none.
const LOOK: [f64; 2] = [3_000.0, 12_000.0];
/// Places tried each time.
const TRIES: usize = 1_500;
/// Ground this far round the middle of the ship should be level, metres: room for her and a first base.
const ROOM: f64 = 60.0;
/// Rise and fall within that, metres, that is as good as level, and the most to settle for close by.
const LEVEL: f64 = 1.5;
const ROUGH: f64 = 4.0;
/// Kept from ports and outposts, metres. A little more than a base must be, so that one can be built here.
const PORTS: f64 = 3_300.0;
/// Kept from the buildings of a base, on top of the length of the ship, metres.
const BASES: f64 = 60.0;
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
        let bases = self.doors.1.iter().filter(|b| b.built.pose.frame == frame).map(|b| (b.built.pose.pos, BASES + own));
        // Others standing here, and where they are about to.
        let ships = self.ships.iter().filter(|(other, s)| **other != id && s.state.pose.frame == frame).flat_map(|(_, s)| {
            let gap = own + long(s);
            [Some(s.state.pose.pos), s.state.landing.map(|l| l.pos)].into_iter().flatten().map(move |p| (p, gap))
        });
        let ports: Vec<Kept> = ports.collect();
        let kept: Vec<Kept> = ports.iter().copied().chain(bases).chain(ships).collect();

        // A fast ship needs room to stop, so look ahead of it.
        let level = vel.linear.reject_from_normalized(up);
        let powered = !s.faults.engines_dead && s.fuel > 0.0;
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
        let mut pad = if powered {
            let spot = level_ground(near, &kept, land);
            let up = spot.normalize();
            let nose = here.forward().reject_from_normalized(up).normalize_or(up.any_orthonormal_vector());
            LandingTarget::open(up * (radius + land(spot)), up, nose)
        } else {
            auto::smoothest(near.normalize() * (radius + land(near)), GLIDE, land)
        };
        let bottom = pad.pos.length() - radius;
        pad.clearance = auto::clearance(&pad, |at| land(at) - bottom);
        Some((pad, frame))
    }
}

/// The nearest level ground to a place on a moon, or the most level there is. `land` is the height of
/// the ground at a position.
fn level_ground(near: DVec3, kept: &[Kept], land: impl Fn(DVec3) -> f64) -> DVec3 {
    let mut best = (f64::INFINITY, near);
    for reach in LOOK {
        for i in 0..TRIES {
            // An even spread, from the middle outwards.
            let spot = beside(near, reach * (i as f64 / TRIES as f64).sqrt(), i as f64 * 2.399_963);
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
                best = (rough, spot);
                if rough < LEVEL {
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
        let spot = level_ground(near, &[], land);
        assert!(spot.x < -500.0 - ROOM * 0.8 && spot.distance(near) < 800.0, "{spot}");
        let kept = [(spot, 400.0)];
        let other = level_ground(near, &kept, land);
        assert!(other.x < -500.0 && other.distance(spot) >= 399.0, "{other}");
    }

    #[test]
    fn takes_the_best_there_is_on_broken_ground() {
        let near = DVec3::Y * 200_000.0;
        let land = |at: DVec3| (at.x * 0.01).sin() * 60.0;
        assert!(level_ground(near, &[], land).is_finite());
    }
}
