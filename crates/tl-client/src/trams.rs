//! Where Vantry's trams and taxis are, for `client/places/tram.gd` and `taxis.gd` to draw.

use crate::people::{quat, vec};
use crate::view::View;
use glam::{DQuat, DVec3};
use godot::prelude::*;
use tl_core::{EntityId, FrameId, Pose};
use tl_sim::taxi::air;
use tl_sim::tram::{line, At};
use tl_world::body::VANTRY;

fn drawn(at: At) -> Transform3D {
    Transform3D::new(Basis::from_quaternion(quat(at.rot)), vec(at.pos))
}

/// `cabs` are in the town's axes, +X ahead: `at`, `door` from 0 to 1 and `flies`. `gates` go from 0 to 1.
pub fn taxis(view: &View) -> VarDictionary {
    let (t, cabs) = (view.tram_time(), view.cabs());
    let each = |c: &tl_sim::taxi::Trip| vdict! { "at" => drawn(c.place(t)), "door" => c.doors(t), "flies" => c.stands(t).is_none() }.to_variant();
    let gates: PackedFloat32Array = (0..air().bays.len()).map(|b| cabs.gate(b, t) as f32).collect();
    vdict! { "cabs" => &cabs.0.iter().map(each).collect::<VarArray>(), "gates" => &gates }
}

pub fn taxi_list(view: &View, you: EntityId) -> VarArray {
    let (t, air) = (view.tram_time(), air());
    let Some(pose) = view.pose(you).filter(|p| p.frame == FrameId::Body(VANTRY)) else { return VarArray::new() };
    let Some(cab) = view.cabs().riding(pose.pos, t).map(|n| &view.cabs().0[n]) else { return VarArray::new() };
    let (Some(from), at) = (cab.waits(t), cab.place(t)) else { return VarArray::new() };
    let [x, y, z] = air.panel;
    let row = |(i, b): (usize, &tl_sim::taxi::Bay)| {
        let fare = air.fare(from, i)?;
        let line = at.pos + at.rot * DVec3::new(x, y + (air.bays.len() as f64 / 2.0 - 0.5 - i as f64) * air.row, z);
        let (pos, _) = view.draw_pose(Pose { frame: pose.frame, pos: line, rot: DQuat::IDENTITY })?;
        Some(vdict! { "at" => vec(pos), "name" => b.name.as_str(), "point" => format!("taxi_go_{}", i + 1), "fare" => fare }.to_variant())
    };
    air.bays.iter().enumerate().filter_map(row).collect()
}

pub fn taxi_due(view: &View, stand: i64) -> i64 {
    let t = view.tram_time();
    let to = view.cabs().0.iter().find(|c| c.to as i64 + 1 == stand);
    to.map_or(-1, |c| if c.waits(t).is_some() { 0 } else { c.left(t).ceil().max(1.0) as i64 })
}

#[derive(GodotClass)]
#[class(no_init, base = RefCounted)]
pub struct TramLine {}

#[godot_api]
impl TramLine {
    /// Each car at a moment of the world's clock, in the town's axes: its grip on the cable, +X ahead.
    #[func]
    fn cars(seconds: f64) -> Array<Transform3D> {
        (0..line().cars.len())
            .map(|n| drawn(line().car_at(n, seconds)))
            .collect()
    }

    /// How far the doors of each car are open, 0 to 1.
    #[func]
    fn doors(seconds: f64) -> PackedFloat32Array {
        (0..line().cars.len()).map(|n| line().doors(n, seconds) as f32).collect()
    }

    /// How far the gates of each stop are open: x on the way out from the port, y on the way back.
    #[func]
    fn gates(seconds: f64) -> PackedVector2Array {
        (0..line().stops.len()).map(|n| line().gates(n, seconds)).map(|[out, back]| Vector2::new(out as f32, back as f32)).collect()
    }
}
