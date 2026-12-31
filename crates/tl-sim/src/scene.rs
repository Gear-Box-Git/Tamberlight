//! Buildings standing in the world, from the files their builders write.

use crate::place::{Block, Place};
use glam::{DQuat, DVec3};
use std::sync::OnceLock;
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_flight::Ground;
use tl_world::{body, Env, World};

/// One place where it stands. Four hangars share one file.
pub struct Built {
    /// File name in `client/assets/places`, for `EntityKind::Place`.
    pub name: &'static str,
    /// Its origin, in the frame of the station or town it belongs to.
    pub pose: Pose,
    pub place: Place,
    /// Middle and reach of each solid box, to skip most of them quickly.
    pub(crate) round: Vec<(DVec3, f64)>,
    /// How far its furthest box is from its origin.
    pub(crate) reach: f64,
}

/// A hull this far under a floor's top is under the floor, not on it.
const THICK: f64 = 0.5;
/// Higher than this, a floor is lost in the land round it.
const HIGH: f64 = 1_000.0;
/// Weight less than this counts as none, so powered floors take over.
const WEIGHTLESS: f64 = 0.5;

/// Every building, built into the program so that server and client can never disagree.
pub fn scene() -> &'static [Built] {
    static SCENE: OnceLock<Vec<Built>> = OnceLock::new();
    SCENE.get_or_init(|| {
        macro_rules! file {
            ($name:literal) => {
                ($name, include_str!(concat!("../../../client/assets/places/", $name, ".ron")))
            };
        }
        let at = |(name, text): (&'static str, &str), station, pos, rot| {
            let place = Place::from_ron(text).unwrap_or_else(|e| panic!("{e}"));
            let round: Vec<(DVec3, f64)> = place.colliders.iter().map(|b| (b.at, b.half.length())).collect();
            // Room for doors, which slide.
            let reach = round.iter().map(|(at, r)| at.length() + r).fold(0.0, f64::max) + 20.0;
            Built { name, pose: Pose { frame: FrameId::Body(station), pos, rot }, place, round, reach }
        };
        let hub = at(file!("corrin_hub"), body::CORRIN, DVec3::ZERO, DQuat::IDENTITY);
        let homes: Vec<_> = (1..=4).filter_map(|i| hub.place.spawn(&format!("hangar_origin_{i}"))).map(|s| (s.at, s.rot())).collect();
        let mut all: Vec<_> = homes.into_iter().map(|(pos, rot)| at(file!("corrin_hangar"), body::CORRIN, pos, rot)).collect();
        all.push(hub);
        // On level ground, half a metre clear of the highest of it.
        let (lon, lat) = (2.7222_f64, 0.36_f64);
        let up = DVec3::new(lat.cos() * lon.cos(), lat.sin(), lat.cos() * lon.sin());
        all.push(at(file!("hale_prison"), body::HALE, up * 90_168.62, DQuat::from_rotation_arc(DVec3::Y, up)));
        all.push(at(file!("vantry"), body::VANTRY, DVec3::ZERO, DQuat::IDENTITY));
        all
    })
}

impl Built {
    /// Something of this place's, in the frame of its station or town.
    pub fn out(&self, at: DVec3, rot: DQuat) -> Pose {
        Pose { frame: self.pose.frame, pos: self.pose.pos + self.pose.rot * at, rot: self.pose.rot * rot }
    }
    /// The highest solid top above or below a spot in the station's or town's frame.
    pub(crate) fn roof(&self, at: DVec3) -> Option<f64> {
        let at = self.pose.rot.inverse() * (at - self.pose.pos);
        self.floor(DVec3 { y: HIGH - THICK, ..at }).map(|h| HIGH - THICK - h + self.pose.pos.y)
    }
    /// Height of `pos` above the highest solid top under it. Doors and lifts do not count.
    fn floor(&self, pos: DVec3) -> Option<f64> {
        let top = pos.y + THICK;
        let over = |(b, (at, reach)): (&Block, &(DVec3, f64))| {
            let (dx, dz) = (pos.x - at.x, pos.z - at.z);
            if b.point.is_some() || dx * dx + dz * dz > reach * reach {
                return None;
            }
            b.top(pos.x, pos.z)
        };
        let tops = self.place.colliders.iter().zip(&self.round).filter_map(over);
        tops.filter(|y| *y <= top && pos.y - y < HIGH).max_by(f64::total_cmp).map(|y| pos.y - y)
    }
}

/// What the buildings round a pose change about its surroundings: a floor to stand on, and weight
/// from powered floors.
pub fn indoors(world: &World, pose: &Pose, env: &mut Env, tick: Tick) {
    let mut frame = None;
    for b in scene() {
        // Most ships are nowhere near most buildings. Those at one station come together.
        if frame.is_none_or(|(f, _)| f != b.pose.frame) {
            frame = world.change_frame(pose, &Velocity::default(), b.pose.frame, tick).map(|(p, _)| (b.pose.frame, p));
        }
        let Some((_, here)) = frame else { continue };
        if here.pos.distance_squared(b.pose.pos) > HIGH * HIGH {
            continue;
        }
        let local = b.pose.rot.inverse() * (here.pos - b.pose.pos);
        // Turns the building's axes into the pose's.
        let turn = pose.rot * here.rot.inverse() * b.pose.rot;
        if let Some(height) = b.floor(local) {
            if env.ground.is_none_or(|g| height < g.height) {
                env.ground = Some(Ground { height, normal: (turn * DVec3::Y).normalize() });
            }
        }
        if env.gravity.length() < WEIGHTLESS {
            if let Some(v) = b.place.volumes("gravity").find(|v| v.holds(local)) {
                env.gravity = turn * v.down;
            }
        }
    }
}
