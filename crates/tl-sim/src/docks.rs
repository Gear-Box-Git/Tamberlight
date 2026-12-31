//! Stations' docking ports and the ship doors that fit them.

use crate::{cabin::{cabin, ship_spec, SHIPS}, place::Block, scene::{scene, Built}};
use glam::{DQuat, DVec3};
use serde::Deserialize;
use std::sync::OnceLock;
use tl_core::{FrameId, Pose};
use tl_flight::{dock, state::level, Dock, ShipSpec};

/// A docking port in its building's own axes. Its door is a door of the building.
struct PortSpec {
    place: &'static str,
    door: &'static str,
    /// Middle of the sill at the port's outer end, and which way is out.
    pos: DVec3,
    out: DVec3,
}

/// Every port there is. The sill is the outer end of the collar that the builder made.
const PORTS: [PortSpec; 1] = [PortSpec { place: "ostrell_picket", door: "door_dock", pos: DVec3::new(0.0, 0.0, -35.1), out: DVec3::NEG_Z }];

/// A ship's door that fits a port: an entry of `docks` in the ship model's file.
#[derive(Clone, Debug, PartialEq, Deserialize)]
pub struct ShipDock {
    pub name: String,
    /// Middle of the sill on the outside of the hull.
    pub pos: DVec3,
    pub faces: DVec3,
    /// Width and height.
    pub size: [f64; 2],
    pub door: String,
}

/// For ship files that do not have `docks` yet. A file's own always win.
/// Two more have side doors, but the Drudge's leads on to a walkway that sticks out past it, and the
/// Patience's has no floor in its doorway.
pub(crate) fn not_in_file(model: &str) -> Vec<ShipDock> {
    match model {
        // The door is set back 0.4 m between the fenders, which are what rests on a port.
        "gannet" => vec![ShipDock { name: "right".into(), pos: DVec3::new(8.85, -4.3, -5.0), faces: DVec3::X, size: [1.4, 2.1], door: "door_dock_right".into() }],
        _ => Vec::new(),
    }
}

impl ShipDock {
    /// Whether someone's feet are on [`Self::lip`], and well past the port.
    pub(crate) fn on_lip(&self, feet: DVec3) -> bool {
        let off = feet - self.pos;
        let (ahead, side) = (off.dot(self.faces), off.dot(self.faces.cross(DVec3::Y)));
        (-0.8..-0.1).contains(&ahead) && side.abs() < self.size[0] / 2.0 && (-0.1..0.3).contains(&off.y)
    }
    /// Floor from the door to the port, where a door is set back in the hull.
    pub(crate) fn lip(&self) -> Block {
        const DEEP: f64 = 0.05;
        let half = DVec3::new(self.size[0] / 2.0, DEEP, 0.4);
        Block { at: self.pos - self.faces * half.z - DVec3::Y * DEEP, half, rot: level(self.faces, DVec3::Y), point: None }
    }
}

/// The doors of a ship model that fit a port, best first.
pub fn ship_docks(model: &str) -> &'static [ShipDock] {
    cabin(model).map_or(&[], |c| &c.docks)
}

/// The model a flight file is for.
fn model_of(spec: &ShipSpec) -> &'static str {
    SHIPS.iter().find(|m| ship_spec(m).is_some_and(|s| s.name == spec.name)).copied().unwrap_or_default()
}

/// A port, where it stands.
#[derive(Clone, Copy, Debug)]
pub struct Port {
    /// Its building, by place in `scene`.
    pub built: usize,
    pub door: &'static str,
    /// Middle of its sill, facing out, in the station's frame.
    pub pose: Pose,
}

/// Every port in the world as it is now, with or without outposts.
pub fn ports() -> &'static [Port] {
    static ALL: [OnceLock<Vec<Port>>; 2] = [const { OnceLock::new() }; 2];
    ALL[usize::from(tl_world::outposts_open())].get_or_init(|| {
        let find = |(i, b): (usize, &Built)| {
            let p = PORTS.iter().find(|p| p.place == b.name)?;
            Some(Port { built: i, door: p.door, pose: b.out(p.pos, level(p.out, DVec3::Y)) })
        };
        scene().iter().enumerate().filter_map(find).collect()
    })
}

/// A port of a station, as the autopilot wants it for this ship. `None` if she has no door that fits.
pub fn dock_target(port: &Port, spec: &ShipSpec) -> Option<Dock> {
    let own = ship_docks(model_of(spec)).first()?;
    let b = &scene()[port.built];
    let corners = b.place.colliders.iter().flat_map(|c| {
        (0..8).map(move |i| c.at + c.rot * (c.half * DVec3::new(sign(i & 1), sign(i & 2), sign(i & 4))))
    });
    let (low, high) = corners.fold((DVec3::INFINITY, DVec3::NEG_INFINITY), |(l, h), p| (l.min(p), h.max(p)));
    let middle = (low + high) / 2.0;
    // Boxes, so that the empty corners of the box round them all do not count.
    let reach = b.place.colliders.iter().map(|c| c.at.distance(middle) + c.half.length()).fold(0.0, f64::max);
    Some(Dock {
        port: port.pose.pos,
        out: port.pose.forward(),
        up: port.pose.up(),
        door: own.pos,
        faces: own.faces,
        middle: b.out(middle, DQuat::IDENTITY).pos,
        room: reach + spec.size.length() / 2.0,
        let_go: false,
    })
}

fn sign(bit: u32) -> f64 {
    if bit == 0 { -1.0 } else { 1.0 }
}

/// A ship at a port.
#[derive(Clone, Copy, Debug)]
pub struct Mated {
    pub port: &'static Port,
    /// The ship's door that is on it.
    pub door: &'static str,
}

/// The port that a ship's door is on, going only by where she is. Ships are held when they are nearer
/// than this, so everyone who sees one agrees.
pub fn mated(model: &str, ship: &Pose) -> Option<Mated> {
    let FrameId::Body(_) = ship.frame else { return None };
    ports().iter().filter(|p| p.pose.frame == ship.frame).find_map(|port| {
        let fits = |d: &&ShipDock| {
            let sill = ship.pos + ship.rot * d.pos;
            sill.distance(port.pose.pos) < dock::NEAR + 0.05
                && (ship.rot * d.faces).dot(-port.pose.forward()) > 0.995
                && ship.up().dot(port.pose.up()) > 0.995
        };
        ship_docks(model).iter().find(fits).map(|d| Mated { port, door: &d.door })
    })
}

/// How much further out of a hull her outline in balls reaches than her door does, for a ship whose
/// door faces this port. The end of the collar does not feel that much of her: it is where the outline
/// is not true, and a docked ship's skin rests on it.
pub(crate) fn slack(built: usize, pos: DVec3, rot: DQuat, spec: &ShipSpec) -> Option<Slack> {
    let p = ports().iter().find(|p| p.built == built)?;
    let own = ship_docks(model_of(spec)).first()?;
    let b = &scene()[built];
    let (inv, port) = (b.pose.rot.inverse(), p.pose);
    let (at, out) = (inv * (port.pos - b.pose.pos), inv * port.forward());
    if at.distance_squared(pos) > spec.size.length_squared() {
        return None;
    }
    let skin = own.pos.dot(own.faces);
    let bulge = crate::hull::balls(spec).iter().filter(|(c, _)| c.x == 0.0).map(|(_, r)| r - skin).fold(0.0, f64::max);
    // Less and less of it as she turns away, so that nothing jumps.
    let off = (rot * own.faces).angle_between(-out);
    let by = (bulge + 0.02) * (1.5 - off / 0.5).clamp(0.0, 1.0);
    Some(Slack { at, out, by })
}

pub(crate) struct Slack {
    at: DVec3,
    out: DVec3,
    by: f64,
}

impl Slack {
    /// How much deeper than it looks something may go into a box here, if it is part of the collar.
    pub(crate) fn of(&self, middle: DVec3) -> Option<f64> {
        let from = middle - self.at;
        let behind = -from.dot(self.out);
        // The collar, which is what sticks out past the wall that the port's door is in.
        ((0.0..1.6).contains(&behind) && from.length() < 3.0).then_some(self.by)
    }
}
