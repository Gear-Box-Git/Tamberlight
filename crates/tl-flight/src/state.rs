use crate::{burn::Burn, spec::ShipSpec};
use glam::{DMat3, DQuat, DVec3};
use serde::{Deserialize, Serialize};
use tl_core::{ship::ShipVisible, FrameId, Pose, Velocity};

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
    /// Lift engine thrust now, 0..=1.
    pub lift: f64,
    /// Seconds of emergency lift burn left.
    pub reserve: f64,
    /// Seconds left of the present mode change. 0 when settled.
    pub mode_change: f64,
    /// 1 is whole, 0 is wrecked. Ships are disabled at 0, not deleted.
    pub hull: f64,
    pub faults: Faults,
    /// Speed held by the cruise assist.
    pub cruise: Option<f64>,
    /// Where to land. The server sets it when the tower gives a pad.
    pub landing: Option<LandingTarget>,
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

/// A pad, in the same frame as the ship's pose.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct LandingTarget {
    pub pos: DVec3,
    pub up: DVec3,
    /// Which way the nose should point when down.
    pub heading: DVec3,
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
    /// Downward speed at the last touchdown.
    pub touchdown: f64,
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
            lift: 0.0,
            reserve: spec.lift.as_ref().map_or(0.0, |l| l.reserve),
            mode_change: 0.0,
            hull: 1.0,
            faults: Faults::default(),
            cruise: None,
            landing: None,
            burn: None,
            telemetry: Telemetry::default(),
        }
    }

    pub fn mass(&self, spec: &ShipSpec) -> f64 {
        spec.dry_mass + self.fuel + self.cargo.mass
    }

    /// Centre of mass in ship axes. Tanks sit on the empty ship's centre, so only cargo moves it.
    pub fn balance(&self, spec: &ShipSpec) -> DVec3 {
        self.cargo.at * (self.cargo.mass / self.mass(spec))
    }

    pub fn on_ground(&self) -> bool {
        self.telemetry.feet_down >= 2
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
        self.burn = None;
    }
}

impl LandingTarget {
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
