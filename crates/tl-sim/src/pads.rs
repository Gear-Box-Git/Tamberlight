use crate::docks::ports;
use crate::scene::scene;
use glam::DQuat;
use std::{collections::HashMap, sync::OnceLock};
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_flight::{auto, LandingTarget, ShipSpec};
use tl_world::{body, Environment, World};

/// How big a ship a pad is for. Every ship fits a pad of its own size and all larger ones.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum Size {
    Small,
    Medium,
    Large,
    /// Too big for any hangar. Some open pads and docking ports take these.
    Huge,
}

impl Size {
    /// The longest, widest and highest ship for each, metres. docs/HANGARS.md.
    const MOST: [(Size, [f64; 3]); 3] = [(Size::Small, [24.0, 17.0, 6.0]), (Size::Medium, [55.0, 40.0, 12.0]), (Size::Large, [210.0, 58.0, 43.0])];

    pub fn of(spec: &ShipSpec) -> Self {
        let fits = |most: &[f64; 3]| spec.size.x <= most[0] && spec.size.z <= most[1] && spec.size.y <= most[2];
        Self::MOST.iter().find(|(_, most)| fits(most)).map_or(Size::Huge, |s| s.0)
    }

    /// What an open pad takes, by half its sides. The builders' usual pad is made for a Tern, and the longest ships of
    /// her size may stand out over its ends.
    fn on(a: f64, b: f64) -> Self {
        let (long, wide) = (a.max(b) * 2.0, a.min(b) * 2.0);
        match () {
            _ if long >= 210.0 && wide >= 58.0 => Size::Large,
            _ if long >= 40.0 && wide >= 24.0 => Size::Medium,
            _ => Size::Small,
        }
    }
}

/// Somewhere a ship can stand.
#[derive(Clone, Debug)]
pub struct Pad {
    /// On the floor, facing out, in the station's own frame.
    pub pose: Pose,
    pub size: Size,
    /// The hangar it is in, by place in [`scene`]. None for one under the open sky.
    pub bay: Option<usize>,
    /// The open deck of a station that has hangars. It lies among masts and roofs, for those who fly in by hand: no tower
    /// sends a ship there.
    pub by_hand: bool,
}

impl Pad {
    /// Whether a ship or person at a pose in the station's frame is in this pad's hangar.
    pub fn has_in_it(&self, at: &Pose) -> bool {
        let Some(b) = self.bay.map(|i| &scene()[i]) else { return false };
        let local = b.pose.rot.inverse() * (at.pos - b.pose.pos);
        at.frame == b.pose.frame && b.place.volumes("interior").any(|v| v.holds(local))
    }
    /// Whether its way out is through a roof.
    pub fn is_pit(&self) -> bool {
        self.bay.is_some_and(|i| scene()[i].name.starts_with("pit"))
    }
    /// The number painted on it and said by the tower.
    pub fn number(&self, place: usize) -> u16 {
        self.bay.and_then(|i| scene()[i].bay).unwrap_or(place as u16 + 1)
    }
}

/// Every pad of a station, by its number less one: open pads first, then hangars. At outposts the
/// pads their builders marked.
pub fn pad_list(station: u16) -> &'static [Pad] {
    type All = HashMap<u16, Vec<Pad>>;
    static ALL: [OnceLock<All>; 2] = [const { OnceLock::new() }; 2];
    let all = ALL[usize::from(tl_world::outposts_open())].get_or_init(|| {
        let mut all = All::new();
        // Hangars stand before their port in the scene, so they are put aside until it has been.
        let (bays, rest): (Vec<_>, Vec<_>) = scene().iter().enumerate().partition(|(_, b)| b.bay.is_some());
        let decks: Vec<u16> = bays.iter().filter(|(_, b)| !b.name.starts_with("pit")).filter_map(|(_, b)| if let FrameId::Body(id) = b.pose.frame { Some(id) } else { None }).collect();
        for (i, b) in rest.into_iter().chain(bays) {
            let FrameId::Body(id) = b.pose.frame else { continue };
            let list = all.entry(id).or_default();
            let marked = || b.place.spawns.iter().filter(|s| s.name.starts_with("pad_") || s.name == "ship_tern").map(|s| b.out(s.at, s.rot()));
            if b.bay.is_some() {
                let size = match b.name {
                    "bay_small" | "pit_small" => Size::Small,
                    "bay_large" => Size::Large,
                    _ => Size::Medium,
                };
                list.extend(marked().take(1).map(|pose| Pad { pose, size, bay: Some(i), by_hand: false }));
            } else if id > body::VANTRY {
                list.extend(b.place.volumes("pad").map(|v| Pad { pose: b.berth(v), size: Size::on(v.half.x, v.half.z), bay: None, by_hand: decks.contains(&id) }));
            } else {
                list.extend(marked().map(|pose| Pad { pose, size: Size::Medium, bay: None, by_hand: false }));
            }
        }
        all
    });
    all.get(&station).map_or(&[], Vec::as_slice)
}

/// Every port with a tower: Corrin and Vantry, then wherever there is a ship desk (`term_call`) or ships dock.
pub fn towers() -> &'static [u16] {
    static ALL: [OnceLock<Vec<u16>>; 2] = [const { OnceLock::new() }; 2];
    ALL[usize::from(tl_world::outposts_open())].get_or_init(|| {
        let mut all = vec![body::CORRIN, body::VANTRY];
        let desks = scene().iter().filter(|b| b.place.points.iter().any(|p| p.name.starts_with("term_call"))).map(|b| b.pose.frame);
        for f in desks.chain(ports().iter().map(|p| p.pose.frame)) {
            if let FrameId::Body(id) = f {
                if id > body::VANTRY && !all.contains(&id) {
                    all.push(id);
                }
            }
        }
        all
    })
}

/// Where ships stand, as [`pad_list`] has them.
pub fn pads(station: u16) -> Vec<Pose> {
    pad_list(station).iter().map(|p| p.pose).collect()
}

/// Half the thickness of a hangar door's leaf and some room, metres.
const LEAF: f64 = 0.3;
/// A door whose leaves lie higher than this is a roof that slides open, metres.
const ROOF: f64 = 5.0;

/// Whether any pad of a station is big enough for a ship.
pub fn pad_fits(station: u16, spec: &ShipSpec) -> bool {
    (0..pad_list(station).len()).any(|p| fits(station, p as u16, spec))
}

/// Whether one pad is.
pub fn fits(station: u16, pad: u16, spec: &ShipSpec) -> bool {
    pad_list(station).get(usize::from(pad)).is_some_and(|p| Size::of(spec) <= p.size)
}

/// Everywhere a tower can send a ship: the pads, then the docking ports, which face out.
pub fn berths(station: u16) -> Vec<Pose> {
    let mut all = pads(station);
    all.extend(ports().iter().map(|p| p.pose).filter(|p| p.frame == FrameId::Body(station)));
    all
}

/// A pad as the autopilot wants it, in the frame ships there use. Slow: work it out once.
pub fn pad_target(world: &World, station: u16, pad: u16) -> Option<LandingTarget> {
    let pad = pad_list(station).get(usize::from(pad))?;
    let there = pad.pose;
    // Stations stand still in their own frame. Towns are flown to in their moon's.
    let host = world.anchor(station).map(|a| a.frame);
    let Some(FrameId::Body(moon)) = host else {
        let mut target = LandingTarget::open(there.pos, there.up(), there.forward());
        target.door = way_out(pad);
        return Some(target);
    };
    // It turns with its moon, so any tick gives the same answer.
    let still = Velocity::default();
    let (p, _) = world.change_frame(&there, &still, FrameId::Body(moon), Tick(0))?;
    let mut target = LandingTarget::open(p.pos, p.up(), p.forward());
    let (radius, level) = (world.body(moon)?.radius, p.pos.length());
    target.clearance = auto::clearance(&target, |at| {
        let land = radius + world.height(moon, at.normalize()) - level;
        let spot = Pose { pos: at, ..p };
        let town = world.change_frame(&spot, &still, there.frame, Tick(0)).map(|(s, _)| s.pos);
        let roofs = scene().iter().filter(|b| b.pose.frame == there.frame);
        roofs.filter_map(|b| b.roof(town?)).map(|y| y - there.pos.y).fold(land, f64::max)
    });
    Some(target)
}

/// How far in front of a pad the door of its hangar is, metres. 0 without one.
fn way_out(pad: &Pad) -> f64 {
    let Some(house) = pad.bay.map(|i| &scene()[i]) else { return 0.0 };
    let Some(door) = house.place.point("door_main_1") else { return 0.0 };
    // Its leaves stand one behind the other. Its switch may be anywhere.
    let out = |l: &crate::place::Point| (house.out(l.origin, DQuat::IDENTITY).pos - pad.pose.pos).dot(pad.pose.forward());
    let roof = door.origin.y > ROOF;
    if roof { 0.0 } else { house.place.leaves(door).map(out).fold(0.0, f64::max) + LEAF }
}
