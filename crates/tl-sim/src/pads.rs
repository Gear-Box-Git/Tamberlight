use crate::docks::ports;
use crate::scene::scene;
use glam::DQuat;
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_flight::{auto, LandingTarget, ShipSpec};
use tl_world::{body, Environment, World};

/// Where ships stand, on the floor and facing out, in the station's own frame: the home hangars
/// at Corrin, the pads at Vantry, and the pads of outposts.
pub fn pads(station: u16) -> Vec<Pose> {
    let here = scene().iter().filter(|b| b.pose.frame == FrameId::Body(station));
    if station > body::VANTRY {
        return here.flat_map(|b| b.place.volumes("pad").map(|v| b.berth(v))).collect();
    }
    let spots = here.flat_map(|b| {
        let pads = b.place.spawns.iter().filter(|s| s.name.starts_with("pad_") || s.name == "ship_tern");
        pads.map(|s| b.out(s.at, s.rot()))
    });
    spots.collect()
}

/// From the hangar door's switch to its outermost leaf, metres.
const DOOR_DEEP: f64 = 5.0;
/// The longest and widest ship that goes into a home hangar, metres.
const HANGAR: (f64, f64) = (55.0, 40.0);
/// From one pad at Vantry to the next. A longer ship stands on two, or against the buildings.
const VANTRY_PAD: f64 = 64.0;

/// Whether the pads of a station are big enough for a ship.
pub fn pad_fits(station: u16, spec: &ShipSpec) -> bool {
    match station {
        body::CORRIN => spec.size.x <= HANGAR.0 && spec.size.z <= HANGAR.1,
        body::VANTRY => spec.size.x.max(spec.size.z) <= VANTRY_PAD,
        _ => true,
    }
}

/// Everywhere a tower can send a ship: the pads, then the docking ports, which face out.
pub fn berths(station: u16) -> Vec<Pose> {
    let mut all = pads(station);
    all.extend(ports().iter().map(|p| p.pose).filter(|p| p.frame == FrameId::Body(station)));
    all
}

/// A pad as the autopilot wants it, in the frame ships there use. Slow: work it out once.
pub fn pad_target(world: &World, station: u16, pad: u16) -> Option<LandingTarget> {
    let there = *pads(station).get(usize::from(pad))?;
    // Stations stand still in their own frame. Towns are flown to in their moon's.
    let host = world.anchor(station).map(|a| a.frame);
    let Some(FrameId::Body(moon)) = host else {
        let mut target = LandingTarget::open(there.pos, there.up(), there.forward());
        target.door = way_out(&there);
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
fn way_out(pad: &Pose) -> f64 {
    let here = scene().iter().filter(|b| b.pose.frame == pad.frame);
    let Some(house) = here.min_by(|a, b| a.pose.pos.distance(pad.pos).total_cmp(&b.pose.pos.distance(pad.pos))) else { return 0.0 };
    let door = house.place.point("door_main_1").map(|p| house.out(p.at, DQuat::IDENTITY).pos - pad.pos);
    door.map_or(0.0, |d| d.dot(pad.forward()) + DOOR_DEEP)
}
