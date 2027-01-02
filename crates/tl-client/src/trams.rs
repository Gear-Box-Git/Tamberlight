//! Where Vantry's trams are, for `client/places/tram.gd` to draw.

use crate::people::vec;
use godot::prelude::*;
use tl_sim::tram::line;

#[derive(GodotClass)]
#[class(no_init, base = RefCounted)]
pub struct TramLine {}

#[godot_api]
impl TramLine {
    /// Each car at a moment of the world's clock, in the town's axes: its grip on the cable, +X ahead.
    #[func]
    fn cars(seconds: f64) -> Array<Transform3D> {
        (0..line().cars.len())
            .map(|n| {
                let at = line().car_at(n, seconds);
                Transform3D::new(Basis::from_quaternion(crate::people::quat(at.rot)), vec(at.pos))
            })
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
