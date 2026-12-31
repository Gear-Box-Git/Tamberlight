//! The long burn: plot, line up, unfold the heat panels, go.
//!
//! The drive carries a shell of space along with the ship, so nobody aboard is thrown about and the
//! ship keeps its own ordinary speed underneath. Dropping out early leaves you where you are, moving
//! as you would have been without the drive.

use glam::{DQuat, DVec3};
use serde::{Deserialize, Serialize};

pub const MIN_SECONDS: f64 = 120.0;
pub const MAX_SECONDS: f64 = 540.0;
/// Nearer than this, fly there.
pub const MIN_DISTANCE: f64 = 100_000.0;
/// The ship must point this close to the route before the drive lights, radians.
pub const LINE_UP: f64 = 0.035;
/// Seconds the turn-over takes in the middle of the trip.
const FLIP_SECONDS: f64 = 12.0;

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Burn {
    /// Position and velocity where the drive lights, set when it does.
    pub from: DVec3,
    pub from_vel: DVec3,
    /// Position and velocity on arrival.
    pub to: DVec3,
    pub to_vel: DVec3,
    /// Seconds.
    pub duration: f64,
    /// Seconds since the drive lit. `None` while lining up.
    pub elapsed: Option<f64>,
}

/// A body the route must not pass through.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Obstacle {
    pub pos: DVec3,
    /// Include the air and a margin.
    pub radius: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum PlotError {
    TooClose,
    /// Index into the obstacles given.
    Blocked(usize),
    NotEnoughFuel,
}

/// How long a trip takes. Two minutes at 1,000 km, nine at 100 million km, evenly by powers of ten.
/// Call this first, look up where the target will be then, and pass that to [`Burn::plot`].
pub fn duration(distance: f64, drive_speed: f64) -> f64 {
    let decades = (distance.max(1.0) / 1.0e6).log10() / 5.0;
    let secs = MIN_SECONDS + (MAX_SECONDS - MIN_SECONDS) * decades.clamp(0.0, 1.0);
    (secs / drive_speed.max(0.1)).clamp(MIN_SECONDS, MAX_SECONDS)
}

impl Burn {
    /// All positions in one non-rotating frame, normally `FrameId::System`.
    pub fn plot(
        from: DVec3,
        from_vel: DVec3,
        to: DVec3,
        to_vel: DVec3,
        spec: &crate::ShipSpec,
        fuel: f64,
        obstacles: &[Obstacle],
    ) -> Result<Burn, PlotError> {
        let distance = from.distance(to);
        if distance < MIN_DISTANCE {
            return Err(PlotError::TooClose);
        }
        let burn =
            Burn { from, from_vel, to, to_vel, duration: duration(distance, spec.drive.speed), elapsed: None };
        if burn.fuel(spec) > fuel {
            return Err(PlotError::NotEnoughFuel);
        }
        for (i, o) in obstacles.iter().enumerate() {
            if burn.passes_through(o) {
                return Err(PlotError::Blocked(i));
            }
        }
        Ok(burn)
    }

    pub fn fuel(&self, spec: &crate::ShipSpec) -> f64 {
        self.duration * spec.drive.fuel_rate
    }

    pub fn direction(&self) -> DVec3 {
        (self.to - self.from).normalize_or(DVec3::NEG_Z)
    }

    /// Where the ship is and how fast, `t` seconds after the drive lit.
    pub fn at(&self, t: f64) -> (DVec3, DVec3) {
        let x = (t / self.duration).clamp(0.0, 1.0);
        let (x2, x3) = (x * x, x * x * x);
        // Quintic with zero acceleration at both ends and in the middle, where the ship turns over.
        let s = x3 * (10.0 - 15.0 * x + 6.0 * x2);
        let ds = 30.0 * x2 * (1.0 - x) * (1.0 - x);
        let a = x - x3 * (6.0 - 8.0 * x + 3.0 * x2);
        let da = 1.0 - x2 * (18.0 - 32.0 * x + 15.0 * x2);
        let b = x3 * (-4.0 + 7.0 * x - 3.0 * x2);
        let db = x2 * (-12.0 + 28.0 * x - 15.0 * x2);
        let (v0, v1) = (self.from_vel * self.duration, self.to_vel * self.duration);
        let step = self.to - self.from;
        (self.from + step * s + v0 * a + v1 * b, (step * ds + v0 * da + v1 * db) / self.duration)
    }

    /// Ordinary speed under the shell: what the ship is left with if the drive stops now.
    pub fn drift(&self, t: f64) -> DVec3 {
        self.from_vel.lerp(self.to_vel, (t / self.duration).clamp(0.0, 1.0))
    }

    /// Nose first, then tail first after the middle.
    pub fn attitude(&self, start: DQuat, t: f64) -> DQuat {
        let half = std::f64::consts::PI;
        let x = ((t - self.duration / 2.0) / FLIP_SECONDS + 0.5).clamp(0.0, 1.0);
        start * DQuat::from_rotation_x(half * x * x * (3.0 - 2.0 * x))
    }

    fn passes_through(&self, o: &Obstacle) -> bool {
        let line = self.to - self.from;
        let x = ((o.pos - self.from).dot(line) / line.length_squared()).clamp(0.0, 1.0);
        (self.from + line * x).distance(o.pos) < o.radius
    }
}
