use crate::{burn::Burn, dock::Dock, spec::ShipSpec};
use glam::{DMat3, DQuat, DVec3};
use serde::{Deserialize, Serialize};
use tl_core::{ship::{FlightMode, ShipOwn, ShipVisible}, FrameId, Pose, Velocity};

/// Everything about a ship that changes in flight. The server owns it; the client predicts it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ShipState {
    pub pose: Pose,
    /// In the frame of `pose`, angular part included.
    pub vel: Velocity,
    /// What everyone nearby can see. `step` keeps it up to date.
    pub visible: ShipVisible,
    /// kg.
    pub fuel: f64,
    pub cargo: Load,
    /// Seconds of emergency lift burn left.
    pub reserve: f64,
    /// Seconds left of the present mode change. 0 when settled.
    pub mode_change: f64,
    /// The mode that change is towards.
    pub mode_wanted: FlightMode,
    /// The wings, not the lift engines, are in charge of holding the ship up.
    pub on_wings: bool,
    /// 1 is whole, 0 is wrecked. Ships are disabled at 0, not deleted.
    pub hull: f64,
    pub faults: Faults,
    /// Written by the ship systems before each step.
    pub condition: Condition,
    /// Speed held by the cruise assist.
    pub cruise: Option<f64>,
    /// Where to land. The server sets it when the tower gives a pad.
    pub landing: Option<LandingTarget>,
    /// The port to dock at, and the one the ship is held at. The server sets it, as above.
    #[serde(default)]
    pub docking: Option<Dock>,
    /// Docked: nothing moves the ship until its pilot pushes off.
    #[serde(default)]
    pub held: bool,
    /// The long burn, from plotting to arrival.
    pub burn: Option<Burn>,
    pub telemetry: Telemetry,
}

/// Cargo, seen as one lump.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Load {
    /// kg.
    pub mass: f64,
    /// Centre of the load in ship axes.
    pub at: DVec3,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Faults {
    /// Main, lift and thruster engines all out.
    pub engines_dead: bool,
    pub gear_lost: bool,
    pub panels_lost: bool,
    /// Left and right flaps stuck at this angle, radians.
    pub flap_jam: [Option<f64>; 2],
}

/// How power, damage and crew change the way a ship flies. The default is a healthy ship.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Condition {
    /// Thrust available: 0 dead, 1 normal, up to 1.2 with extra power.
    pub main: f64,
    pub lift: f64,
    pub thrusters: f64,
    /// The long drive can light.
    pub drive_ready: bool,
    /// Extra drag area on the left and right from lost armour plates, m².
    pub side_drag: [f64; 2],
    /// Share of belly tiles missing, 0..=1.
    pub tiles_lost: f64,
    /// kg/s.
    pub fuel_leak: f64,
    /// Multiplies fuel burned.
    pub fuel_use: f64,
    /// Shift of the centre of mass from pumping fuel, metres, ship axes.
    pub trim: DVec3,
}

impl Default for Condition {
    fn default() -> Self {
        Self {
            main: 1.0,
            lift: 1.0,
            thrusters: 1.0,
            drive_ready: true,
            side_drag: [0.0; 2],
            tiles_lost: 0.0,
            fuel_leak: 0.0,
            fuel_use: 1.0,
            trim: DVec3::ZERO,
        }
    }
}

/// A pad, in the same frame as the ship's pose.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct LandingTarget {
    pub pos: DVec3,
    pub up: DVec3,
    /// Which way the nose should point when down.
    pub heading: DVec3,
    /// Height above the pad that clears everything round it, metres. See `auto::clearance`.
    #[serde(default)]
    pub clearance: f64,
    /// Metres from the middle of the pad, along `heading`, to the door of the hangar it is in. Such a
    /// pad can only be reached through that door. 0 for a pad in the open.
    #[serde(default)]
    pub door: f64,
}

/// Numbers worked out by the last `step`, for the HUD, sound and tests.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Telemetry {
    /// Speed through the air, m/s.
    pub airspeed: f64,
    /// Angle between nose and airflow, radians. Positive nose-high.
    pub attack: f64,
    /// Sideways slip, radians. Positive sliding to the right.
    pub slip: f64,
    /// Pushing force of the air, Pa. Drives roar and shake.
    pub air_push: f64,
    /// What the pilot feels, in Earth g, ship axes. (0, 1, 0) sitting on Earth.
    pub felt_g: DVec3,
    /// kg/s.
    pub fuel_rate: f64,
    /// Feet carrying weight.
    pub feet_down: u8,
    /// Hardest downward speed of this landing. 0 once clear of the ground.
    pub touchdown: f64,
    /// How close the wings are to stalling: 0 far from it, 1 there.
    #[serde(default)]
    pub stall_near: f64,
    /// Seconds until the emergency burn has to be lit to land on it. `None` with nothing to light or no need.
    #[serde(default)]
    pub reserve_in: Option<f64>,
    pub warnings: Warnings,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Warnings {
    pub stall: bool,
    pub overheat: bool,
    pub gear_speed: bool,
    pub sink_rate: bool,
    pub low_fuel: bool,
}

impl ShipState {
    /// Fuelled, empty, standing still, legs down.
    pub fn new(pose: Pose, spec: &ShipSpec) -> Self {
        Self {
            pose,
            vel: Velocity::default(),
            visible: ShipVisible { gear: 1.0, skin_temp: 290.0, ..Default::default() },
            fuel: spec.fuel_capacity,
            cargo: Load::default(),
            reserve: spec.lift.as_ref().map_or(0.0, |l| l.reserve),
            mode_change: 0.0,
            mode_wanted: FlightMode::Work,
            on_wings: false,
            hull: 1.0,
            faults: Faults::default(),
            condition: Condition::default(),
            cruise: None,
            landing: None,
            docking: None,
            held: false,
            burn: None,
            telemetry: Telemetry::default(),
        }
    }

    pub fn mass(&self, spec: &ShipSpec) -> f64 {
        spec.dry_mass + self.fuel + self.cargo.mass
    }

    /// Centre of mass in ship axes. Tanks sit on the empty ship's centre, so only cargo and pumping
    /// fuel about move it.
    pub fn balance(&self, spec: &ShipSpec) -> DVec3 {
        self.cargo.at * (self.cargo.mass / self.mass(spec)) + self.condition.trim
    }

    /// The part of this that is sent to whoever is flying.
    pub fn own(&self, spec: &ShipSpec) -> ShipOwn {
        let reserve_rate = spec.lift.as_ref().map_or(0.0, |l| l.engine.thrust / l.engine.exhaust);
        ShipOwn {
            fuel: self.fuel as f32,
            fuel_max: spec.fuel_capacity as f32,
            reserve: (self.reserve * reserve_rate) as f32,
            heat: 0.0, // The server fills it from the ship systems.
            stalling: self.telemetry.warnings.stall,
        }
    }

    pub fn on_ground(&self) -> bool {
        self.telemetry.feet_down >= 2
    }

    /// Standing on its legs, or held at a dock.
    pub fn is_down(&self) -> bool {
        self.on_ground() || self.held
    }

    /// Moves the ship from its present frame into `frame`, a body or station whose pose and velocity
    /// are given in the present frame. Nothing about the ship's real motion changes.
    pub fn enter_frame(&mut self, frame: FrameId, body: &Pose, body_vel: &Velocity) {
        let inv = body.rot.inverse();
        let offset = self.pose.pos - body.pos;
        let turning = |v: DVec3| inv * v;
        self.vel.linear = turning(self.vel.linear - body_vel.linear - body_vel.angular.cross(offset));
        self.vel.angular = turning(self.vel.angular - body_vel.angular);
        self.pose = self.pose.into_frame(body, frame);
        self.leave_plans_behind();
    }

    /// The reverse of [`ShipState::enter_frame`], with the same arguments.
    pub fn leave_frame(&mut self, body: &Pose, body_vel: &Velocity) {
        self.pose = self.pose.out_of(body);
        let offset = self.pose.pos - body.pos;
        self.vel.linear = body.rot * self.vel.linear + body_vel.linear + body_vel.angular.cross(offset);
        self.vel.angular = body.rot * self.vel.angular + body_vel.angular;
        self.leave_plans_behind();
    }

    /// Pads and burns are plotted in one frame and mean nothing in another.
    fn leave_plans_behind(&mut self) {
        self.landing = None;
        self.docking = None;
        self.held = false;
        self.burn = None;
    }
}

impl LandingTarget {
    /// A pad with nothing tall round it.
    pub fn open(pos: DVec3, up: DVec3, heading: DVec3) -> Self {
        Self { pos, up, heading, clearance: 0.0, door: 0.0 }
    }

    /// The attitude of a ship standing on the pad.
    pub fn attitude(&self) -> DQuat {
        level(self.heading, self.up)
    }
}

/// Nose towards `forward` as far as `up` allows. Any inputs give a valid rotation.
pub fn level(forward: DVec3, up: DVec3) -> DQuat {
    let up = up.normalize_or(DVec3::Y);
    let fwd = forward.reject_from_normalized(up).try_normalize().unwrap_or_else(|| up.any_orthonormal_vector());
    let right = fwd.cross(up);
    DQuat::from_mat3(&DMat3::from_cols(right, up, -fwd)).normalize()
}
