//! The lifts between a port's hall and its hangars. A car stands in every hangar, and several in the
//! hall. They look the same inside, and have no way to see out but a strip of frosted glass with lamps
//! going by. While the doors are shut and the lamps are moving, the server moves whoever is in a car to
//! the same spot of another. Nobody can tell, and nothing has to load. So no lift needs a shaft, and
//! any car of the hall can take each rider to a hangar of their own.

use crate::{pads::pad_list, scene::{scene, Built}};
use glam::{DQuat, DVec3};
use std::sync::OnceLock;
use tl_core::{FrameId, Pose};
use tl_foot::FootState;
use tl_world::body;

/// One car of a port's lifts.
#[derive(Debug)]
pub struct Car {
    /// The port, whichever frame the car itself stands in.
    pub station: u16,
    /// The pad whose hangar it is in, by place in [`pad_list`]. None in the hall.
    pub pad: Option<u16>,
    /// The building it is in, by place in [`scene`].
    pub built: usize,
    /// The first leaf of its door.
    pub door: String,
    /// The lamps going by, which are also what a rider uses to set off: a point of kind `lift`.
    pub run: String,
    /// The middle of its floor, facing the door.
    pub floor: Pose,
    half: DVec3,
}

/// The building people gather in at each port that has one, by place in [`scene`], and the port it is
/// for, in the order of their ports. An outpost's own building is its hall, if it has lifts for its hangars.
fn ports() -> &'static [(usize, u16)] {
    static ALL: [OnceLock<Vec<(usize, u16)>>; 2] = [const { OnceLock::new() }; 2];
    ALL[usize::from(tl_world::outposts_open())].get_or_init(|| {
        let mut all: Vec<_> = scene().iter().enumerate().filter(|(_, b)| b.bay.is_none() && b.place.spawn("car_1").is_some()).filter_map(|(i, b)| {
            // Corrin's is on the wheel, which turns beside the port.
            let FrameId::Body(id) = b.pose.frame else { return None };
            Some((i, if id == body::CORRIN_RIM { body::CORRIN } else { id }))
        }).collect();
        all.sort_by_key(|h| h.1);
        all
    })
}

impl Car {
    fn new(station: u16, pad: Option<u16>, built: usize, name: &str) -> Option<Self> {
        let b: &Built = &scene()[built];
        let room = b.place.volumes("car").find(|v| v.name == format!("car_{name}"))?;
        let stand = b.place.spawn(&format!("car_{name}"))?;
        Some(Self { station, pad, built, door: format!("door_ride_{name}_a"), run: format!("ride_{name}"), floor: b.out(stand.at, stand.rot()), half: room.half })
    }
    /// Whether someone at a pose is in the car. Never true for a pose measured from anywhere else.
    pub fn holds(&self, pose: &Pose) -> bool {
        let at = self.floor.rot.inverse() * (pose.pos - self.floor.pos);
        // Cars stand square in their places, but may be turned a quarter.
        let wide = self.half.x.max(self.half.z);
        pose.frame == self.floor.frame && at.x.abs() < wide && at.z.abs() < wide && (-0.5..self.half.y * 2.0).contains(&at.y)
    }
}

/// The hall of a port, by place in [`scene`].
pub fn hall(station: u16) -> Option<usize> {
    ports().iter().find(|h| h.1 == station).map(|h| h.0)
}

/// Every hall there is, by place in [`scene`].
pub fn halls() -> impl Iterator<Item = usize> {
    ports().iter().map(|h| h.0)
}

/// The port whose hall or hangar a pose is in, or whose buildings share its frame.
pub fn port_of(frame: FrameId) -> Option<u16> {
    let FrameId::Body(id) = frame else { return None };
    ports().iter().find(|h| scene()[h.0].pose.frame == frame).map(|h| h.1).or_else(|| (!pad_list(id).is_empty()).then_some(id))
}

/// Every car there is: each port's hall cars, then those of its hangars in order.
pub fn cars() -> &'static [Car] {
    static ALL: [OnceLock<Vec<Car>>; 2] = [const { OnceLock::new() }; 2];
    ALL[usize::from(tl_world::outposts_open())].get_or_init(|| {
        let port = |&(h, station): &(usize, u16)| {
            let hall = (1..).map_while(move |n: u16| Car::new(station, None, h, &n.to_string()));
            let bays = pad_list(station).iter().zip(0..).filter_map(move |(p, n)| Car::new(station, Some(n), p.bay?, "ring"));
            hall.chain(bays)
        };
        ports().iter().flat_map(port).collect()
    })
}

/// Puts someone who is in one car into the same spot of the other.
pub fn cross(s: &mut FootState, from: &Car, to: &Car) {
    let turn: DQuat = to.floor.rot * from.floor.rot.inverse();
    s.pos = to.floor.pos + turn * (s.pos - from.floor.pos);
    s.basis = (turn * s.basis).normalize();
    s.vel = turn * s.vel;
    s.floor_vel = DVec3::ZERO;
    s.carrier = None;
    s.frame = to.floor.frame;
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{pads::Size, spots::spots};
    use tl_world::World;

    /// The core of Corrin once reached through the back of sixteen cars, and pushed the riders forward.
    #[test]
    fn no_other_building_reaches_into_a_car() {
        let steps = |far: f64| (-4..=4).map(move |i| f64::from(i) / 4.0 * far);
        for c in cars() {
            for b in scene().iter().enumerate().filter(|(i, b)| *i != c.built && b.pose.frame == c.floor.frame).map(|b| b.1) {
                for (x, z) in steps(c.half.x - 0.05).flat_map(|x| steps(c.half.z - 0.05).map(move |z| (x, z))) {
                    for y in [0.1, 1.0, 1.9] {
                        let p = c.floor.pos + c.floor.rot * DVec3::new(x, y, z);
                        let at = b.pose.rot.inverse() * (p - b.pose.pos);
                        let hit = b.place.colliders.iter().find(|k| matches!(k.nearest(at), crate::place::Nearest::Inside { .. }));
                        assert!(hit.is_none(), "{} reaches into the car of {:?} at port {}: {hit:?}", b.name, c.pad, c.station);
                    }
                }
            }
        }
    }

    /// The client paints hangar n with an n, and the tower and the ship desks say "hangar n".
    #[test]
    fn every_hangar_has_its_own_number_and_a_lift() {
        let named = spots(&World::tamber());
        for (station, open, sizes) in [(body::CORRIN, 0, [16, 8, 2]), (body::VANTRY, 4, [12, 6, 0])] {
            let all = pad_list(station);
            for (size, many) in [Size::Small, Size::Medium, Size::Large].into_iter().zip(sizes) {
                assert_eq!(all.iter().filter(|p| p.bay.is_some() && p.size == size).count(), many, "{station}: {size:?}");
            }
            assert!(cars().iter().filter(|c| c.station == station && c.pad.is_none()).count() >= 4);
            for (i, pad) in all.iter().enumerate() {
                assert_eq!(pad.number(i), i as u16 + 1);
                assert_eq!(pad.bay.is_some(), i >= open);
                let lift = cars().iter().find(|c| (c.station, c.pad) == (station, Some(i as u16)));
                assert_eq!(lift.is_some(), i >= open, "{station}: lift of {}", i + 1);
                assert!(lift.is_none_or(|c| pad.has_in_it(&Pose { pos: c.floor.pos + c.floor.up(), ..c.floor })));
                let word = if i >= open { "Hangar" } else { "Pad" };
                assert!(named.iter().any(|s| s.id == format!("pad/{station}/{i}") && s.name == format!("{word} {}", i + 1)));
            }
        }
    }
}
