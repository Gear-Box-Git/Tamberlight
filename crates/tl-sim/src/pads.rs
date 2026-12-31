use crate::scene::scene;
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_flight::{auto, LandingTarget};
use tl_world::{body, Environment, World};

/// Where ships stand, on the floor and facing out, in the station's own frame: the home hangars
/// at Corrin, the pads at Vantry.
pub fn pads(station: u16) -> Vec<Pose> {
    let here = scene().iter().filter(|b| b.pose.frame == FrameId::Body(station));
    let spots = here.flat_map(|b| {
        let pads = b.place.spawns.iter().filter(|s| s.name.starts_with("pad_") || s.name == "ship_tern");
        pads.map(|s| b.out(s.at, s.rot()))
    });
    spots.collect()
}

/// A pad as the autopilot wants it, in the frame ships there use. Slow: work it out once.
pub fn pad_target(world: &World, station: u16, pad: u16) -> Option<LandingTarget> {
    let there = *pads(station).get(usize::from(pad))?;
    if station != body::VANTRY {
        return Some(LandingTarget::open(there.pos, there.up(), there.forward()));
    }
    // Vantry turns with Oru, so any tick gives the same answer.
    let still = Velocity::default();
    let (p, _) = world.change_frame(&there, &still, FrameId::Body(body::ORU), Tick(0))?;
    let mut target = LandingTarget::open(p.pos, p.up(), p.forward());
    let (radius, level) = (world.body(body::ORU)?.radius, p.pos.length());
    target.clearance = auto::clearance(&target, |at| {
        let land = radius + world.height(body::ORU, at.normalize()) - level;
        let spot = Pose { pos: at, ..p };
        let town = world.change_frame(&spot, &still, there.frame, Tick(0)).map(|(s, _)| s.pos);
        let roofs = scene().iter().filter(|b| b.pose.frame == there.frame);
        roofs.filter_map(|b| b.roof(town?)).map(|y| y - there.pos.y).fold(land, f64::max)
    });
    Some(target)
}
