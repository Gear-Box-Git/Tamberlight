use glam::{DQuat, DVec3};
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_flight::{auto, Ground, LandingTarget};
use tl_world::{body, Environment, World};

/// Where ships stand, in the station's own frame. Grey-box positions, until the places' own
/// files give them.
pub fn pads(station: u16) -> &'static [DVec3] {
    match station {
        // Corrin's berths float outside the hub until there is a hangar with a floor.
        body::CORRIN => &CORRIN,
        body::VANTRY => &VANTRY,
        _ => &[],
    }
}

const CORRIN: [DVec3; 8] = {
    let mut p = [DVec3::ZERO; 8];
    let mut i = 0;
    while i < 8 {
        p[i] = DVec3::new((i % 4) as f64 * 60.0 - 90.0, (i / 4) as f64 * 40.0, 700.0);
        i += 1;
    }
    p
};
const VANTRY: [DVec3; 4] = [DVec3::ZERO, DVec3::new(60.0, 0.0, 0.0), DVec3::new(0.0, 0.0, 60.0), DVec3::new(60.0, 0.0, 60.0)];

/// Half the width of the solid square round each pad at Vantry, which stands high above the land.
const DECK: f64 = 30.0;
/// A hull this far under the deck's top has gone past its edge and is no longer over it.
const THICK: f64 = 3.0;
/// Higher than this, the deck is lost in the land round it.
const NEAR: f64 = 1_000.0;

/// A pad as the autopilot wants it, in the frame ships there use. Slow: work it out once.
pub fn pad_target(world: &World, station: u16, pad: u16) -> Option<LandingTarget> {
    let pos = *pads(station).get(usize::from(pad))?;
    let there = Pose { frame: FrameId::Body(station), pos, rot: DQuat::IDENTITY };
    if station != body::VANTRY {
        return Some(LandingTarget::open(pos, there.up(), there.forward()));
    }
    // Vantry turns with Oru, so any tick gives the same answer.
    let (p, _) = world.change_frame(&there, &Velocity::default(), FrameId::Body(body::ORU), Tick(0))?;
    let mut target = LandingTarget::open(p.pos, p.up(), p.forward());
    let (radius, level) = (world.body(body::ORU)?.radius, p.pos.length());
    target.clearance = auto::clearance(&target, |at| radius + world.height(body::ORU, at.normalize()) - level);
    Some(target)
}

/// The built deck below a pose, if it is over one.
pub(crate) fn above_deck(world: &World, pose: &Pose, tick: Tick) -> Option<Ground> {
    let (here, _) = world.change_frame(pose, &Velocity::default(), FrameId::Body(body::VANTRY), tick)?;
    let over = |p: &&DVec3| {
        let off = here.pos - **p;
        off.x.abs() <= DECK && off.z.abs() <= DECK && (-THICK..NEAR).contains(&off.y)
    };
    let deck = VANTRY.iter().find(over)?;
    Some(Ground { height: here.pos.y - deck.y, normal: (pose.rot * here.rot.inverse() * DVec3::Y).normalize() })
}
