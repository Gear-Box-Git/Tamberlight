//! The lifts between the home hangars, on Corrin's still hub, and the arrivals hall, on its turning
//! wheel. Each has a car standing at both ends. They look the same inside, and have no way to see out
//! but a strip of frosted glass with lamps going by. While both are shut and the lamps are moving, the
//! server swaps whoever is in them. Nobody can tell, and nothing has to load.

use crate::scene::{scene, Built};
use glam::{DQuat, DVec3};
use std::sync::OnceLock;
use tl_core::Pose;
use tl_foot::FootState;

/// The car at one end of a ride.
#[derive(Debug)]
pub struct End {
    /// By place in [`scene`].
    pub built: usize,
    /// The first leaf of its door.
    pub door: String,
    /// The lamps going by, which are also what a rider uses to set off: a point of kind `lift`.
    pub run: String,
    /// The middle of its floor, facing the door.
    pub floor: Pose,
    half: DVec3,
}

impl End {
    fn new(built: usize, b: &Built, name: &str) -> Option<Self> {
        let room = b.place.volumes("car").find(|v| v.name == format!("car_{name}"))?;
        let stand = b.place.spawn(&format!("car_{name}"))?;
        Some(Self { built, door: format!("door_ride_{name}_a"), run: format!("ride_{name}"), floor: b.out(stand.at, stand.rot()), half: room.half })
    }
    /// Whether someone at a pose is in the car. Never true for a pose measured from anywhere else.
    pub fn holds(&self, pose: &Pose) -> bool {
        let at = self.floor.rot.inverse() * (pose.pos - self.floor.pos);
        // Cars stand square in their places, but may be turned a quarter.
        let wide = self.half.x.max(self.half.z);
        pose.frame == self.floor.frame && at.x.abs() < wide && at.z.abs() < wide && (-0.5..self.half.y * 2.0).contains(&at.y)
    }
}

/// The two ends of each ride, the hangar's first.
pub fn rides() -> &'static [[End; 2]] {
    static ALL: [OnceLock<Vec<[End; 2]>>; 2] = [const { OnceLock::new() }; 2];
    ALL[usize::from(tl_world::outposts_open())].get_or_init(|| {
        let Some((hall, there)) = scene().iter().enumerate().find(|(_, b)| b.name == "corrin_hall") else { return Vec::new() };
        let homes = scene().iter().enumerate().filter(|(_, b)| b.name == "corrin_hangar");
        homes.zip(1..).filter_map(|((i, b), n)| Some([End::new(i, b, "ring")?, End::new(hall, there, &n.to_string())?])).collect()
    })
}

/// Puts someone who is in one car into the same spot of the other.
pub fn cross(s: &mut FootState, from: &End, to: &End) {
    let turn: DQuat = to.floor.rot * from.floor.rot.inverse();
    s.pos = to.floor.pos + turn * (s.pos - from.floor.pos);
    s.basis = (turn * s.basis).normalize();
    s.vel = turn * s.vel;
    s.floor_vel = DVec3::ZERO;
    s.carrier = None;
    s.frame = to.floor.frame;
}
