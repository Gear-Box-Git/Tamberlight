use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_flight::ShipState;
use tl_world::data::{Body, Kind};
use tl_world::{body, Environment, World};

/// Metres from a station at which ships start and stop using its frame. The gap keeps a ship on
/// the edge from switching every tick. Towns are not here: near one, ships stay in the moon's
/// frame, because the flight model finds "down" from its centre.
const STATIONS: [(u16, f64, f64); 1] = [(body::CORRIN, 6_000.0, 8_000.0)];
/// The same for outposts in open space, metres past their edge.
const OUTPOST: (f64, f64) = (2_000.0, 3_000.0);
/// The same for moons, metres above the top of the air.
const MOON: (f64, f64) = (5_000.0, 20_000.0);

/// The frame a ship here should use: the station it is at, else the moon whose air it is in or
/// near, else the system. `System` during a long burn, which is plotted there.
pub fn frame_for(world: &World, pose: &Pose, burning: bool, tick: Tick) -> FrameId {
    let still = Velocity::default();
    let Some((sys, _)) = world.change_frame(pose, &still, FrameId::System, tick) else { return pose.frame };
    if burning {
        return FrameId::System;
    }
    let reach = |id: u16, enter: f64, leave: f64| if pose.frame == FrameId::Body(id) { leave } else { enter };
    let distance = |id: u16| world.body_pose(id, tick).pos.distance(sys.pos);
    for (id, enter, leave) in STATIONS {
        if distance(id) < reach(id, enter, leave) {
            return FrameId::Body(id);
        }
    }
    // Outposts in open space: small, and far from any moon.
    let outpost = |b: &&Body| {
        let reach = b.radius + reach(b.id, OUTPOST.0, OUTPOST.1);
        b.scene.is_some() && b.kind == Kind::Station && world.anchor(b.id).is_some_and(|a| a.pos.distance_squared(sys.pos) < reach * reach)
    };
    if let Some(b) = world.bodies().iter().find(outpost) {
        return FrameId::Body(b.id);
    }
    world
        .bodies()
        .iter()
        .filter_map(|b| Some((b, b.air?.top)))
        .find(|(b, top)| distance(b.id) < b.radius + top + reach(b.id, MOON.0, MOON.1))
        .map_or(FrameId::System, |(b, _)| FrameId::Body(b.id))
}

/// Moves a ship to another frame without changing its real motion. A landing pad keeps its real
/// place too; a long burn and a port to dock at are dropped, because they only mean something where they
/// were given.
pub fn change_ship_frame(world: &World, ship: &mut ShipState, to: FrameId, tick: Tick) {
    let from = ship.pose.frame;
    if from == to {
        return;
    }
    let Some((pose, vel)) = world.change_frame(&ship.pose, &ship.vel, to, tick) else { return };
    // Turns old axes into new ones.
    let turn = pose.rot * ship.pose.rot.inverse();
    if let Some(pad) = &mut ship.landing {
        let at = Pose { frame: from, pos: pad.pos, rot: glam::DQuat::IDENTITY };
        if let Some((moved, _)) = world.change_frame(&at, &Velocity::default(), to, tick) {
            pad.pos = moved.pos;
            pad.up = turn * pad.up;
            pad.heading = turn * pad.heading;
        }
    }
    // A port can only be flown to from its station's frame, where it stands still.
    (ship.docking, ship.held) = (None, false);
    ship.burn = None;
    (ship.pose, ship.vel) = (pose, vel);
}
