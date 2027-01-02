//! Buildings standing in the world, from the files their builders write.

use crate::{near::Groups, place::{Block, Doors, Nearest, Place, Point, Spawn, Volume}};
use glam::{DQuat, DVec3};
use std::{f64::consts::FRAC_PI_2, sync::OnceLock};
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_flight::Ground;
use tl_world::{body, Env, Environment, World};

/// One place where it stands. Hangars of one kind share a file.
#[derive(Debug)]
pub struct Built {
    /// File name in `client/assets/places`, for `EntityKind::Place`.
    pub name: &'static str,
    /// Its origin, in the frame of the station or town it belongs to.
    pub pose: Pose,
    pub place: Place,
    /// The number painted in it, if it is one bay of a port's hangars.
    pub bay: Option<u16>,
    /// Height of its highest solid box over its origin.
    pub(crate) top: f64,
    /// Middle and reach of each solid box, where the file has it, to skip most of them quickly.
    pub(crate) round: Vec<(DVec3, f64)>,
    /// The same in groups, to skip whole streets at once.
    groups: Groups,
    /// Boxes that move, by place in `colliders`, each with the point it moves with, by place in `points`.
    moving: Vec<(usize, usize)>,
    /// How far its furthest box is from its origin.
    pub(crate) reach: f64,
    /// Where an outpost never moves from: its moon's frame, or the system's.
    anchor: Option<Pose>,
}

/// A hull this far under a floor's top is under the floor, not on it.
const THICK: f64 = 0.5;
/// Heights at which a berth is checked, metres. Roofs higher up are for the pilot to go round.
const COMING_DOWN: [f64; 4] = [0.2, 1.0, 2.0, 4.0];
/// Higher than this, a floor is lost in the land round it.
const HIGH: f64 = 1_000.0;
/// Weight less than this counts as none, so powered floors take over.
const WEIGHTLESS: f64 = 0.5;

macro_rules! file {
    ($name:literal) => {
        ($name, include_str!(concat!("../../../client/assets/places/", $name, ".ron")))
    };
}

/// The kinds of hangar bay: what the marks for them in a port's file begin with, and their files.
/// docs/HANGARS.md has their sizes.
const BAYS: [(&str, (&str, &str)); 5] = [
    ("hangar_origin_", file!("corrin_hangar")),
    ("small_origin_", file!("bay_small")),
    ("large_origin_", file!("bay_large")),
    ("pitsmall_origin_", file!("pit_small")),
    ("pitmedium_origin_", file!("pit_medium")),
];

/// The hangars a port's file has marks for, by their numbers.
fn bays(port: &Built) -> Vec<Built> {
    let mut all: Vec<(u16, Built)> = port.place.spawns.iter().filter_map(|s| {
        let (n, (name, text)) = BAYS.iter().find_map(|(mark, file)| Some((s.name.strip_prefix(mark)?.parse().ok()?, *file)))?;
        let place = Place::from_ron(text).unwrap_or_else(|e| panic!("{e}"));
        Some((n, Built { bay: Some(n), ..Built::new(name, port.out(s.at, s.rot()), place) }))
    }).collect();
    all.sort_by_key(|b| b.0);
    all.into_iter().map(|b| b.1).collect()
}

/// How far the hose of a pump reaches, metres.
pub const HOSE: f64 = 150.0;
/// What a whole tank costs, in credits.
pub const TANK: f64 = 200.0;
/// A tank with less room in it than this share is full.
pub const FULL: f64 = 0.005;

/// Whether a terminal is a fuel pump. The hangar's own desk for the ship is one too.
pub fn is_pump(name: &str) -> bool {
    name.starts_with("term_fuel") || name == "term_ship"
}

/// Whether the hose of some pump reaches a ship that stands here.
pub fn pump_near(world: &World, ship: &Pose, tick: Tick) -> bool {
    scene().iter().any(|b| {
        let Some((at, _)) = world.change_frame(ship, &Velocity::default(), b.pose.frame, tick) else { return false };
        let at = b.pose.rot.inverse() * (at.pos - b.pose.pos);
        at.length() < b.reach + HOSE && b.place.points.iter().any(|p| is_pump(&p.name) && p.at.distance(at) < HOSE)
    })
}

/// Every building, built into the program so that server and client can never disagree.
pub fn scene() -> &'static [Built] {
    static SCENES: [OnceLock<Vec<Built>>; 2] = [const { OnceLock::new() }; 2];
    let outposts = tl_world::outposts_open();
    SCENES[usize::from(outposts)].get_or_init(|| {
        let at = |(name, text): (&'static str, &str), station, pos, rot| {
            let place = Place::from_ron(text).unwrap_or_else(|e| panic!("{e}"));
            Built::new(name, Pose { frame: FrameId::Body(station), pos, rot }, place)
        };
        let hub = at(file!("corrin_hub"), body::CORRIN, DVec3::ZERO, DQuat::IDENTITY);
        let mut all = bays(&hub);
        all.push(hub);
        // On the wheel, where its floor is 224 m out, a twelfth of a turn on from a spoke. Its +Y
        // points in, and its +X along the axle.
        let (s, c) = std::f64::consts::FRAC_PI_6.sin_cos();
        let round = glam::DMat3::from_cols(DVec3::Y, DVec3::new(-c, 0.0, s), DVec3::new(s, 0.0, c));
        all.push(at(file!("corrin_hall"), body::CORRIN_RIM, DVec3::new(c * 224.0, -2.5, -s * 224.0), DQuat::from_mat3(&round)));
        // The wheel itself: its rim, its spokes and the collar they turn on.
        all.push(at(file!("corrin_rim"), body::CORRIN_RIM, DVec3::ZERO, DQuat::IDENTITY));
        // On the floor of the gorge beside the street.
        all.push(at(file!("gorge_camp"), body::VANTRY, DVec3::new(84.0, -0.5, 124.0), DQuat::IDENTITY));
        // In the rock of the mine that was cut for it, which has the same axes.
        let (moon, pos, rot) = tl_world::cave::stands("Hale Mine").expect("the mine is in caves.ron");
        all.push(at(file!("hale_prison"), moon, pos, rot));
        // On the floor of the gorge behind the street, clear of the stones there.
        all.push(at(file!("firing_range"), body::VANTRY, DVec3::new(85.0, 0.25, -72.0), DQuat::IDENTITY));
        let town = at(file!("vantry"), body::VANTRY, DVec3::ZERO, DQuat::IDENTITY);
        all.extend(bays(&town));
        all.push(at(file!("vantry_hall"), body::VANTRY, DVec3::ZERO, DQuat::IDENTITY));
        all.push(town);
        if outposts {
            let world = World::with_sites();
            all.extend(crate::outposts::FILES.iter().flat_map(|&(name, text)| {
                let site = world.site(name).unwrap_or_else(|| panic!("{name} is not in sites.ron")).id;
                let port = at((name, text), site, DVec3::ZERO, DQuat::IDENTITY);
                let here = bays(&port).into_iter().chain([port]);
                here.map(|b| Built { anchor: world.anchor(site), ..b }).collect::<Vec<_>>()
            }));
        }
        all
    })
}

impl Built {
    pub fn new(name: &'static str, pose: Pose, place: Place) -> Self {
        let round: Vec<(DVec3, f64)> = place.colliders.iter().map(|b| (b.at, b.half.length())).collect();
        // Room for doors, which slide.
        let reach = round.iter().map(|(at, r)| at.length() + r).fold(0.0, f64::max) + 20.0;
        let own = |(k, p): (usize, &Point)| {
            let parts = place.colliders.iter().enumerate().filter(|(_, b)| b.point.as_ref() == Some(&p.name));
            parts.map(|(i, _)| (i, k)).collect::<Vec<_>>()
        };
        let moving = place.points.iter().enumerate().filter(|(_, p)| p.moves()).flat_map(own).collect();
        let top = place.colliders.iter().map(|c| {
            let side = |way: DVec3, half: f64| (c.rot * way).y.abs() * half;
            c.at.y + side(DVec3::X, c.half.x) + side(DVec3::Y, c.half.y) + side(DVec3::Z, c.half.z)
        }).fold(0.0, f64::max);
        let groups = Groups::new(&round);
        Self { name, pose, place, bay: None, top, round, groups, moving, reach, anchor: None }
    }
    pub fn is_outpost(&self) -> bool {
        self.anchor.is_some()
    }
    /// How far from its middle the ground was cleared of boulders to build it.
    pub fn clear_of(&self) -> f64 {
        self.reach - 15.0
    }
    /// The boxes that may come within `reach` of a spot in the building's own axes, and some more: take a
    /// closer look at each. By place in `colliders`, in that order, those of doors and lifts as if shut.
    pub(crate) fn near(&self, at: DVec3, reach: f64) -> impl Iterator<Item = usize> {
        self.groups.near(at, reach).into_iter().map(|i| i as usize)
    }
    /// The same, and every box of a door or lift, wherever it is now.
    pub(crate) fn near_or_moving(&self, at: DVec3, reach: f64) -> Vec<usize> {
        let mut all: Vec<usize> = self.near(at, reach).chain(self.moving.iter().map(|m| m.0)).collect();
        all.sort_unstable();
        all.dedup();
        all
    }
    /// The boxes that never move whose ball comes within `reach` of a spot.
    pub(crate) fn still(&self, at: DVec3, reach: f64) -> impl Iterator<Item = &Block> {
        self.near(at, reach).map(|i| (&self.place.colliders[i], &self.round[i])).filter(move |(c, (b, r))| c.point.is_none() && b.distance(at) < reach + r).map(|(c, _)| c)
    }
    /// The boxes that never move and may touch the line from `from` to `from + along`, and some more.
    pub(crate) fn still_along(&self, from: DVec3, along: DVec3) -> impl Iterator<Item = &Block> {
        self.groups.line(from, along).into_iter().map(|i| &self.place.colliders[i as usize]).filter(|c| c.point.is_none())
    }
    /// The way to a spot from the nearest solid box less than `most` metres from it, doors and lifts as if shut,
    /// and how far that is.
    pub(crate) fn nearest(&self, at: DVec3, most: f64) -> Option<(f64, DVec3)> {
        let look = |i: u32| match self.place.colliders[i as usize].nearest(at) {
            Nearest::Outside(p) => (at.distance(p), at - p),
            Nearest::Inside { normal, .. } => (0.0, normal),
        };
        self.groups.nearest(at, most, |i| look(i).0).map(|(_, i)| look(i))
    }
    /// The boxes of doors and lifts, where they are now, each with the point it moves with.
    pub(crate) fn leaves<'a>(&'a self, doors: &'a Doors) -> impl Iterator<Item = (Block, &'a Point)> + 'a {
        self.moving.iter().map(|&(i, k)| {
            let p = &self.place.points[k];
            (p.moved(&self.place.colliders[i], doors.open(&p.name)), p)
        })
    }
    /// Something of this place's, in the frame of its station or town.
    pub fn out(&self, at: DVec3, rot: DQuat) -> Pose {
        Pose { frame: self.pose.frame, pos: self.pose.pos + self.pose.rot * at, rot: self.pose.rot * rot }
    }
    /// The highest solid top above or below a spot in the station's or town's frame.
    pub(crate) fn roof(&self, at: DVec3) -> Option<f64> {
        let at = self.pose.rot.inverse() * (at - self.pose.pos);
        self.floor(DVec3 { y: HIGH - THICK, ..at }).map(|h| HIGH - THICK - h + self.pose.pos.y)
    }
    /// Where a ship stands on an outpost's pad, in the frame of its station or town: where the
    /// builder marked it, or in the middle. Turned a quarter at a time until a Tern can come straight
    /// down without touching anything: some pads are shorter than she is.
    pub(crate) fn berth(&self, pad: &Volume) -> Pose {
        let within = |s: &&Spawn| pad.holds(DVec3 { y: pad.at.y, ..s.at }) && (s.name.starts_with("ship_") || s.name.starts_with("pad_"));
        let (at, rot) = match self.place.spawns.iter().find(within) {
            Some(s) => (s.at, s.rot()),
            None => (pad.at, DQuat::from_rotation_y(if pad.half.x > pad.half.z { FRAC_PI_2 } else { 0.0 })),
        };
        let top = DVec3 { y: pad.at.y + pad.half.y, ..at };
        let deep = 2.0 * pad.half.y;
        let down = self.floor(top).filter(|h| *h < deep + THICK).unwrap_or(deep);
        let at = top - DVec3::Y * down;
        let clear = |rot: &DQuat| COMING_DOWN.into_iter().all(|h| !crate::hull::touches(self, at + DVec3::Y * h, *rot));
        let turns = [0.0, 1.0, 3.0, 2.0].map(|q| rot * DQuat::from_rotation_y(q * FRAC_PI_2));
        self.out(at, turns.into_iter().find(clear).unwrap_or(rot))
    }
    /// How high a spot in the station's or town's frame is over the floor of this building beneath it.
    pub fn above_floor(&self, at: DVec3) -> Option<f64> {
        self.floor(self.pose.rot.inverse() * (at - self.pose.pos))
    }
    /// Height of `pos` above the highest solid top under it. Doors and lifts do not count.
    fn floor(&self, pos: DVec3) -> Option<f64> {
        let top = pos.y + THICK;
        let over = |i: u32| {
            let (b, (at, reach)) = (&self.place.colliders[i as usize], &self.round[i as usize]);
            let (dx, dz) = (pos.x - at.x, pos.z - at.z);
            if b.point.is_some() || dx * dx + dz * dz > reach * reach {
                return None;
            }
            b.top(pos.x, pos.z)
        };
        let tops = self.groups.column(pos.x, pos.z).into_iter().filter_map(over);
        tops.filter(|y| *y <= top && pos.y - y < HIGH).max_by(f64::total_cmp).map(|y| pos.y - y)
    }
}

/// The buildings within `far` metres of a pose, by place in [`scene`]. Quick for outposts, so that a
/// ship passing one moon does not pay for sixty of them; the others always count as near.
pub(crate) fn nearby<'a>(world: &'a World, pose: Pose, far: f64, tick: Tick) -> impl Iterator<Item = (usize, &'static Built)> + 'a {
    let place = move |frame: FrameId| match frame {
        FrameId::System => Some((DVec3::ZERO, DQuat::IDENTITY)),
        FrameId::Body(id) if world.body(id).is_some() => Some(world.body_pose(id, tick)).map(|p| (p.pos, p.rot)),
        _ => None,
    };
    // Only where it is matters here, which is less work than changing frames.
    let from = place(pose.frame).map(|(pos, rot)| (pos, rot * pose.pos));
    let mut host: Option<(FrameId, DVec3)> = None;
    scene().iter().enumerate().filter(move |(_, b)| {
        let Some(anchor) = b.anchor else { return true };
        if host.is_none_or(|h| h.0 != anchor.frame) {
            // Origins first, to keep precision.
            host = from.zip(place(anchor.frame)).map(|((at, arm), (pos, rot))| (anchor.frame, rot.inverse() * ((at - pos) + arm)));
        }
        host.is_some_and(|h| h.1.distance_squared(anchor.pos) < (far + b.reach).powi(2))
    })
}

/// What the buildings round a pose change about its surroundings: a floor to stand on, and weight
/// from powered floors.
pub fn indoors(world: &World, pose: &Pose, env: &mut Env, tick: Tick) {
    inside(nearby(world, *pose, HIGH, tick).map(|(_, b)| b), world, pose, env, tick);
}

pub(crate) fn inside<'a>(all: impl Iterator<Item = &'a Built>, world: &World, pose: &Pose, env: &mut Env, tick: Tick) {
    let mut frame = None;
    for b in all {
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
