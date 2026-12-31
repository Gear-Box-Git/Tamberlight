//! Hull temperature: air rubbing heats it, glowing and slow thick air cool it.

use crate::{aero::Flow, Env, ShipSpec};

const GLOW: f64 = 0.85 * 5.670_374e-8;

/// Hull temperature after `dt`, kelvin.
pub fn hull(now: f64, flow: &Flow, env: &Env, spec: &ShipSpec, tiles_lost: f64, dt: f64) -> f64 {
    let s = &spec.heat;
    let air = if env.air_density > 0.0 { env.temperature } else { 3.0 };
    let rho = env.air_density;
    // How squarely the airflow meets the belly tiles: full from 15 degrees nose-high.
    let belly = if flow.speed > 1.0 { (-flow.vel.y / flow.speed / 0.26).clamp(0.0, 1.0) } else { 1.0 };
    let exposed = s.off_belly - (s.off_belly - 1.0) * belly * (1.0 - tiles_lost.clamp(0.0, 1.0));
    // Sutton-Graves shape: square root of density, cube of speed.
    let gain = 1.7415e-4 * rho.sqrt() * flow.speed.powi(3) * s.intake * exposed;
    let wash = 2.0 * rho * flow.speed;
    // Implicit step on the linearised loss, so a hot hull cannot overshoot whatever dt is.
    let loss = GLOW * (now.powi(4) - air.powi(4)) + wash * (now - air);
    let slope = 4.0 * GLOW * now.powi(3) + wash;
    (now + (gain - loss) * dt / (s.capacity + slope * dt)).max(3.0)
}
