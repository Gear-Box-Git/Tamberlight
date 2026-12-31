//! What the air does to a ship: lift, drag, stall, weathercocking.

use crate::{Env, ShipSpec, ShipState};
use glam::DVec3;

/// Density of air at sea level on Earth. Gear and flap speed limits are quoted for it.
const EARTH_AIR: f64 = 1.225;

/// The air as the ship meets it.
#[derive(Clone, Copy, Debug)]
pub struct Flow {
    /// Ship's velocity through the air, ship axes.
    pub vel: DVec3,
    pub speed: f64,
    /// Radians. Positive nose-high.
    pub attack: f64,
    /// Radians. Positive sliding right.
    pub slip: f64,
    /// Half rho v squared, Pa.
    pub q: f64,
    pub mach: f64,
}

impl Flow {
    pub fn new(state: &ShipState, env: &Env) -> Self {
        // With no air, "through the air" means past the nearest body, so nothing jumps at the edge.
        let still = if env.air_density > 0.0 { env.wind } else { env.rest };
        let vel = state.pose.rot.inverse() * (state.vel.linear - still);
        let speed = vel.length();
        let moving = speed > 0.1;
        Self {
            vel,
            speed,
            attack: if moving { (-vel.y).atan2(-vel.z) } else { 0.0 },
            slip: if moving { (vel.x / speed).clamp(-1.0, 1.0).asin() } else { 0.0 },
            q: 0.5 * env.air_density * speed * speed,
            mach: speed / env.sound_speed(),
        }
    }

    /// The speed that would push as hard in Earth sea-level air.
    pub fn felt_speed(&self) -> f64 {
        (2.0 * self.q / EARTH_AIR).sqrt()
    }

    /// Ship-axes direction in which wings lift: square to the airflow, in the ship's up plane.
    pub fn lift_dir(&self) -> DVec3 {
        let (s, c) = self.attack.sin_cos();
        DVec3::new(0.0, c, -s)
    }
}

/// How far each moving part is out, 0..=1.
#[derive(Clone, Copy, Debug, Default)]
pub struct Shape {
    pub landing_flaps: f64,
    pub brake: f64,
    pub gear: f64,
    pub panels: f64,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct AirForces {
    pub force: DVec3,
    pub torque: DVec3,
}

pub fn forces(flow: &Flow, spin: DVec3, shape: &Shape, env: &Env, spec: &ShipSpec) -> AirForces {
    if env.air_density <= 0.0 || flow.speed < 1e-6 {
        return AirForces::default();
    }
    let half_rho = 0.5 * env.air_density;
    let v = flow.vel;
    let h = &spec.hull;
    // Drag rises near the speed of sound, then eases.
    let wave = 1.0 + 1.2 * smooth((flow.mach - 0.85) / 0.3) - 0.6 * smooth((flow.mach - 1.5) / 3.0);
    let front = h.drag_front * wave
        + h.drag_gear * shape.gear
        + h.drag_panels * shape.panels
        + h.drag_brake * shape.brake;
    // A wing's belly drag is part of the wing model below.
    let belly = if spec.wing.is_some() { 0.0 } else { h.drag_belly };
    let mut force = -half_rho * DVec3::new(h.drag_side * v.x.abs() * v.x, belly * v.y.abs() * v.y, front * v.z.abs() * v.z);

    if let Some(w) = &spec.wing {
        let (cl, cd) = wing(w, flow.attack, shape.landing_flaps);
        // Only air crossing the wing front to back or top to bottom makes lift.
        let q = half_rho * (v.y * v.y + v.z * v.z);
        let (s, c) = flow.attack.sin_cos();
        let back = DVec3::new(0.0, s, c);
        force += q * w.area * (cl * flow.lift_dir() + cd * back);
    }

    let volume = spec.size.x * spec.size.x * spec.size.z / 10.0;
    let facing = flow.q * volume * h.weathercock;
    let slow = 0.5 * half_rho * flow.speed * volume * h.damping;
    // Straight towards the airflow, by the shortest way, so that a tumbling ship gains no spin from it.
    let torque = DVec3::new(-facing * flow.attack.sin() * flow.slip.cos(), -facing * flow.slip.sin(), 0.0)
        - slow * spin * DVec3::new(spec.size.x, spec.size.x, spec.size.z);
    AirForces { force, torque }
}

/// Lift and drag coefficients of the wing alone. Past the stall it acts like a flat board.
pub fn wing(w: &crate::spec::Wing, attack: f64, flaps: f64) -> (f64, f64) {
    let cl = w.lift_zero + w.lift_slope * attack + w.flap_lift * flaps;
    let cd = w.induced * cl * cl + w.flap_drag * flaps;
    let board = 1.8 * attack.sin();
    let torn = smooth((attack.abs() - w.stall) / 0.09 + 0.5);
    (
        cl * (1.0 - torn) + board * attack.cos() * torn,
        cd * (1.0 - torn) + board * attack.sin() * torn,
    )
}

/// 0 below 0, 1 above 1, smooth between.
pub fn smooth(x: f64) -> f64 {
    let x = x.clamp(0.0, 1.0);
    x * x * (3.0 - 2.0 * x)
}
