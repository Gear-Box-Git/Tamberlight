//! The long burn: plot, line up, unfold the heat panels, go.
//!
//! The drive carries a shell of space along with the ship, so nobody aboard is thrown about and the
//! ship keeps its own ordinary speed underneath. Dropping out early leaves you where you are, moving
//! as you would have been without the drive.

use crate::{aero::smooth, control::turn_between, state::level, Env, ShipSpec, ShipState};
use glam::{DQuat, DVec3};
use serde::{Deserialize, Serialize};
use tl_core::{
    ship::{FlightMode, PilotInput},
    FrameId,
};

pub const MIN_SECONDS: f64 = 120.0;
pub const MAX_SECONDS: f64 = 540.0;
/// Nearer than this, fly there.
pub const MIN_DISTANCE: f64 = 100_000.0;
/// The ship must point this close to the route before the drive lights, radians.
pub const LINE_UP: f64 = 0.035;
/// A ship that wanders this far from where it plotted, before the drive lights, must plot again.
pub const STRAY: f64 = 30_000.0;
/// How far a route may swing out to go round something, as shares of its length.
const BENDS: [f64; 9] = [3.0e-5, 1.0e-4, 3.0e-4, 1.0e-3, 3.0e-3, 0.01, 0.03, 0.1, 0.25];
/// A burn that ends with less than this left has arrived, seconds.
pub const SHORT: f64 = 4.0;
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
    /// Attitude when the drive lit.
    pub start: DQuat,
    /// How far the route swings out in the middle, to go round what is in the way.
    #[serde(default)]
    pub bend: DVec3,
    /// Flown beside another ship, inside her shell. Its own drive never lights it: whoever flies the two
    /// does, when hers lights (`tl_sim::burn::join_burn`).
    #[serde(default)]
    pub waits: bool,
}

/// A body the route must not pass through.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Obstacle {
    pub pos: DVec3,
    /// Include the air and at least [`STRAY`] more.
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
        spec: &ShipSpec,
        fuel: f64,
        obstacles: &[Obstacle],
    ) -> Result<Burn, PlotError> {
        let distance = from.distance(to);
        if distance < MIN_DISTANCE {
            return Err(PlotError::TooClose);
        }
        let mut burn =
            Burn { from, from_vel, to, to_vel, duration: duration(distance, spec.drive.speed), elapsed: None, start: DQuat::IDENTITY, bend: DVec3::ZERO, waits: false };
        if burn.fuel(spec) > fuel {
            return Err(PlotError::NotEnoughFuel);
        }
        burn.go_round(|a, b| obstacles.iter().position(|o| line_meets(a, b, o))).map_err(PlotError::Blocked)?;
        Ok(burn)
    }

    /// Bends the route as little as it takes for no piece of it to meet anything. `meets` says what a
    /// straight piece runs into. If there is no way round, the route stays as it was and the first thing
    /// in its way comes back.
    pub fn go_round(&mut self, meets: impl Fn(DVec3, DVec3) -> Option<usize>) -> Result<(), usize> {
        // The path bends when either end is moving, so follow it in short straight pieces.
        const PIECES: usize = 48;
        let first = |burn: &Burn| {
            let point = |i: usize| burn.at(burn.duration * i as f64 / PIECES as f64).0;
            (0..PIECES).find_map(|i| meets(point(i), point(i + 1)))
        };
        let was = self.bend;
        self.bend = DVec3::ZERO;
        let Some(blocked) = first(self) else { return Ok(()) };
        let (x, y) = self.direction().any_orthonormal_pair();
        for size in BENDS {
            for turn in 0..8 {
                let (s, c) = (f64::from(turn) * std::f64::consts::FRAC_PI_4).sin_cos();
                self.bend = (x * c + y * s) * size * self.from.distance(self.to);
                if first(self).is_none() {
                    return Ok(());
                }
            }
        }
        self.bend = was;
        Err(blocked)
    }

    /// Which way the route leads at a moment.
    fn tangent(&self, t: f64) -> DVec3 {
        let x = (t / self.duration).clamp(0.0, 1.0);
        // Both parts have a factor x²(1-x)², which is 0 at the ends.
        ((self.to - self.from) * 30.0 + self.bend * 192.0 * (1.0 - 2.0 * x)).normalize_or(self.direction())
    }

    /// A place to point the nose at before setting off.
    pub fn first_mark(&self) -> DVec3 {
        self.from + self.tangent(0.0) * self.from.distance(self.to)
    }

    pub fn fuel(&self, spec: &ShipSpec) -> f64 {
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
        // A bump with no speed or push at either end, 1 in the middle.
        let (y, c) = (1.0 - x, self.bend * 64.0);
        let (bump, dbump) = (x3 * y * y * y, 3.0 * x2 * y * y * (1.0 - 2.0 * x));
        (self.from + step * s + v0 * a + v1 * b + c * bump, (step * ds + v0 * da + v1 * db + c * dbump) / self.duration)
    }

    /// Ordinary speed under the shell: what the ship is left with if the drive stops now.
    pub fn drift(&self, t: f64) -> DVec3 {
        self.from_vel.lerp(self.to_vel, (t / self.duration).clamp(0.0, 1.0))
    }

    /// Nose first, then tail first after the middle.
    pub fn attitude(&self, t: f64) -> DQuat {
        let along = level(self.tangent(t), self.start * DVec3::Y);
        let begun = self.start.slerp(along, smooth(t / 5.0));
        let flip = smooth((t - self.duration / 2.0) / FLIP_SECONDS + 0.5);
        begun * DQuat::from_rotation_x(std::f64::consts::PI * flip)
    }
}

/// Turn that would point the nose at `to`, in the ship's own axes.
pub(crate) fn off_line(state: &ShipState, to: DVec3) -> DVec3 {
    let to = (state.pose.rot.inverse() * (to - state.pose.pos)).normalize_or(DVec3::NEG_Z);
    // Straight behind, either way round will do.
    let axis = DVec3::NEG_Z.cross(to).try_normalize().unwrap_or(DVec3::Y);
    axis * DVec3::NEG_Z.angle_between(to)
}

/// With the stick centred, the computer turns the ship, slowing in time to stop on the line whatever
/// this ship's thrusters can do.
pub(crate) fn turn_to_line(input: &mut PilotInput, off: DVec3, spec: &ShipSpec) {
    if input.rotate.abs().max_element() < 0.02 {
        input.rotate = (off * 0.8 / spec.limits.turn_rate).clamp(DVec3::NEG_ONE, DVec3::ONE);
    }
}

/// Whether the straight line between two points passes within `radius` of `o`.
pub fn line_meets(a: DVec3, b: DVec3, o: &Obstacle) -> bool {
    let line = b - a;
    let x = ((o.pos - a).dot(line) / line.length_squared().max(1e-9)).clamp(0.0, 1.0);
    (a + line * x).distance(o.pos) < o.radius
}

/// Runs a plotted burn. Returns true when the drive moved the ship this step.
///
/// While lining up, a centred stick lets the computer turn the ship onto the route. The drive lights
/// when the ship is in travel mode with its panels open, lined up, and the throttle is past half.
/// Leaving travel mode, losing fuel, engines or panels, or meeting any air drops the ship out. The
/// drive will not light in air, however thin. Close to a station it neither turns nor lights. One that
/// waits for another ship only lines up.
pub(crate) fn run(state: &mut ShipState, input: &mut PilotInput, env: &Env, spec: &ShipSpec, dt: f64) -> bool {
    let Some(mut burn) = state.burn else { return false };
    let broken = state.faults.engines_dead || state.fuel <= 0.0 || state.faults.panels_lost || !state.condition.drive_ready;
    let ready = state.visible.mode == FlightMode::Travel && state.visible.panels >= 1.0;

    if burn.elapsed.is_none() {
        if broken {
            state.burn = None;
            return false;
        }
        // The destination keeps moving while the pilot gets ready.
        burn.to += burn.to_vel * dt;
        burn.from += burn.from_vel * dt;
        if burn.from.distance(state.pose.pos) > STRAY {
            state.burn = None;
            return false;
        }
        let off = off_line(state, burn.first_mark());
        if !burn.waits && ready && !env.crowded && env.air_density <= 0.0 && input.throttle > 0.5 && off.length() < LINE_UP {
            burn.from = state.pose.pos;
            burn.from_vel = state.vel.linear;
            burn.start = state.pose.rot;
            burn.elapsed = Some(0.0);
        } else if input.mode == FlightMode::Travel {
            if !env.crowded {
                turn_to_line(input, off, spec);
            }
            // Throttle means "go when ready" here, not the ordinary engines.
            input.throttle = 0.0;
        }
        if burn.elapsed.is_none() {
            state.burn = Some(burn);
            return false;
        }
    }
    let t = burn.elapsed.unwrap_or(0.0);

    if broken || env.air_density > 0.0 || !ready || input.mode != FlightMode::Travel {
        state.vel.linear = burn.drift(t);
        state.vel.angular = DVec3::ZERO;
        state.visible.throttle = 0.0;
        state.burn = None;
        return false;
    }
    let t = (t + dt).min(burn.duration);
    let before = state.pose.rot;
    (state.pose.pos, state.vel.linear) = burn.at(t);
    state.pose.rot = burn.attitude(t);
    state.vel.angular = before * turn_between(before, state.pose.rot) / dt;
    let used = (spec.drive.fuel_rate * state.condition.fuel_use + state.condition.fuel_leak).max(0.0) * dt;
    let used = used.min(state.fuel);
    state.fuel -= used;
    state.visible.lift = 0.0;
    state.visible.flaps = [0.0; 2];
    // Engines ease off for the turn-over in the middle.
    let middle = (t / burn.duration - 0.5).abs() * 2.0;
    state.visible.throttle = (smooth(middle * 8.0) * smooth((1.0 - middle) * 20.0)) as f32;
    state.telemetry = crate::state::Telemetry { fuel_rate: used / dt, ..Default::default() };
    state.telemetry.warnings.low_fuel = state.fuel < spec.fuel_capacity * 0.15;
    if t >= burn.duration {
        state.vel.linear = burn.to_vel;
        state.vel.angular = DVec3::ZERO;
        state.visible.throttle = 0.0;
        state.burn = None;
    } else {
        burn.elapsed = Some(t);
        state.burn = Some(burn);
    }
    true
}

/// Why a plotted burn is no longer there.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BurnEnd {
    Arrived,
    NoFuel,
    /// Engines, drive or panels gave out.
    Broken,
    /// It met air.
    Air,
    /// The pilot dropped out, or shut the panels.
    Dropped,
    /// Never lit, and the ship drifted too far from where it was plotted.
    Strayed,
}

/// What became of a burn between one tick and the next. `None` when nothing did, or when the pilot
/// cleared one that was not lit.
pub fn ended(before: &ShipState, after: &ShipState) -> Option<BurnEnd> {
    let burn = before.burn.filter(|_| after.burn.is_none())?;
    let broken = after.faults.engines_dead || after.faults.panels_lost || !after.condition.drive_ready;
    let left = burn.elapsed.map(|t| burn.duration - t);
    Some(match left {
        // It may stop a little short of a ship that stands there, see `tl_sim`.
        Some(left) if left < SHORT => BurnEnd::Arrived,
        _ if after.fuel <= 0.0 => BurnEnd::NoFuel,
        _ if broken => BurnEnd::Broken,
        Some(_) if after.pose.frame != FrameId::System => BurnEnd::Air,
        Some(_) => BurnEnd::Dropped,
        None if burn.from.distance(before.pose.pos) > STRAY * 0.98 => BurnEnd::Strayed,
        None => return None,
    })
}
