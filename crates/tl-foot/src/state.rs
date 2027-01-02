use crate::{Capsule, Ladder};
use glam::{DQuat, DVec3};
use serde::{Deserialize, Serialize};
use tl_core::{
    person::{PersonVisible, Stance},
    EntityId, FrameId, Pose, Velocity,
};

/// Everything needed to carry on moving a person from here. Sent to the owning client for correction.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct FootState {
    pub frame: FrameId,
    /// Between the feet, on the floor. In zero-g and water it is still the soles, not the middle.
    pub pos: DVec3,
    pub vel: DVec3,
    /// Local up and a heading reference, before `yaw`. Turns by the smallest amount when gravity changes
    /// direction. When floating it holds the whole body's attitude.
    pub basis: DQuat,
    /// Which way the body faces, about local up, relative to `basis`.
    pub body_yaw: f64,
    /// View angles, relative to `basis`.
    pub look_yaw: f64,
    pub look_pitch: f64,
    pub stance: Stance,
    /// Current capsule height: shrinks in a crouch, grows back only where there is room.
    pub height: f64,
    /// Standing on something.
    pub grounded: bool,
    /// Velocity of the floor underfoot, already included in `vel`.
    pub floor_vel: DVec3,
    /// Seconds since leaving the ground: allows a slightly late jump.
    pub air_time: f64,
    pub jump_held: bool,
    /// Last raw view angles from the player, for turning by differences when floating.
    pub last_input_yaw: f64,
    pub last_input_pitch: f64,
    pub climb: Option<Climb>,
    /// How the ship moved last tick, for someone in [`FrameId::Beside`]: when she speeds up, they do not.
    pub carrier: Option<(FrameId, Velocity)>,
    /// Hands on a hull or a rail, in zero-g.
    pub holding: bool,
    pub carrying: Option<EntityId>,
    /// What they carry is heavy: no running, ladders or pulling up, and slow to float, swim and jump with.
    pub laden: bool,
    /// 1 for a healthy person in a skin suit; lower when hurt or in armour. A crate does not change it.
    pub speed_scale: f64,
    /// Share of a jump they have under what is on their back. 1 with little.
    #[serde(default = "whole")]
    pub spring: f64,
    /// Speed at which the feet last hit the floor, for landing sounds and injuries. Zero on other ticks.
    pub landed_at: f64,
}

fn whole() -> f64 {
    1.0
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum Climb {
    Ladder(Ladder),
    /// Pulling up over a ledge. `t` runs 0 to 1.
    Mantle {
        from: DVec3,
        to: DVec3,
        t: f64,
    },
}

/// Where a person gets out of a seat or off a ladder.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Exit {
    pub pos: DVec3,
    pub yaw: f64,
}

impl FootState {
    pub const STAND_HEIGHT: f64 = 1.80;
    pub const CROUCH_HEIGHT: f64 = 1.20;
    pub const RADIUS: f64 = 0.30;

    /// Standing still at `pos`, upright along `up`. `yaw` is also taken as the player's first raw view angle.
    pub fn new(frame: FrameId, pos: DVec3, up: DVec3, yaw: f64) -> Self {
        Self {
            frame,
            pos,
            vel: DVec3::ZERO,
            basis: DQuat::from_rotation_arc(DVec3::Y, up.try_normalize().unwrap_or(DVec3::Y)),
            body_yaw: yaw,
            look_yaw: yaw,
            look_pitch: 0.0,
            stance: Stance::Stand,
            height: Self::STAND_HEIGHT,
            grounded: true,
            floor_vel: DVec3::ZERO,
            air_time: 0.0,
            jump_held: false,
            last_input_yaw: yaw,
            last_input_pitch: 0.0,
            climb: None,
            carrier: None,
            holding: false,
            carrying: None,
            laden: false,
            speed_scale: 1.0,
            spring: 1.0,
            landed_at: 0.0,
        }
    }

    pub fn capsule(&self) -> Capsule {
        Capsule {
            radius: Self::RADIUS,
            height: self.height,
        }
    }

    /// Middle of the body.
    pub fn centre(&self) -> DVec3 {
        self.pos + self.up() * (self.height * 0.5)
    }

    pub fn up(&self) -> DVec3 {
        self.basis * DVec3::Y
    }

    /// Rotation of the body: -Z is where the chest points.
    pub fn body_rot(&self) -> DQuat {
        self.basis * DQuat::from_rotation_y(self.body_yaw)
    }

    /// Rotation of the view.
    pub fn view_rot(&self) -> DQuat {
        self.basis * DQuat::from_rotation_y(self.look_yaw) * DQuat::from_rotation_x(self.look_pitch)
    }

    pub fn pose(&self) -> Pose {
        Pose {
            frame: self.frame,
            pos: self.pos,
            rot: self.body_rot(),
        }
    }

    pub fn velocity(&self) -> Velocity {
        Velocity {
            linear: self.vel,
            angular: DVec3::ZERO,
        }
    }

    /// The server adds the hand tool.
    pub fn visible(&self, helmet_on: bool) -> PersonVisible {
        let turn = (self.look_yaw - self.body_yaw + std::f64::consts::PI)
            .rem_euclid(std::f64::consts::TAU)
            - std::f64::consts::PI;
        PersonVisible {
            stance: self.stance,
            look_yaw: turn as f32,
            look_pitch: self.look_pitch as f32,
            helmet_on,
            holding: self.holding,
            carrying: self.carrying,
            ..Default::default()
        }
    }
}
