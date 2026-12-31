//! Where the feet go. Each foot is either planted, and then does not move in the world, or swinging
//! towards the place the body will need it.

use super::ik::{ease, gentle, ramp, smooth};
use super::{AnimInput, Footfall, Ground};
use glam::{DQuat, DVec3, Vec3};
use std::f32::consts::{PI, TAU};

/// The feet can point this far from the chest before the person counts as walking backwards.
const HIP_TURN: f32 = 0.85;

#[derive(Clone, Copy, Debug)]
pub struct Foot {
    /// Point on the floor under the ankle, in the world.
    pub at: DVec3,
    pub yaw_dir: DVec3,
    pub normal: DVec3,
    pub swing: Option<Swing>,
    /// 0 at touchdown, 1 at lift-off.
    pub stance: f32,
}

#[derive(Clone, Copy, Debug)]
pub struct Swing {
    from: DVec3,
    from_dir: DVec3,
    from_normal: DVec3,
    /// Where it is heading; follows changes of mind smoothly. `None` until first aimed.
    goal: Option<DVec3>,
    pub t: f32,
    /// Seconds it takes when no stride sets the time.
    last: f32,
    /// Coming down from a fall or a swim: takes its own time, whatever the stride.
    pub arriving: bool,
}

#[derive(Clone, Debug)]
pub struct Gait {
    pub feet: [Foot; 2],
    /// 0..1, left foot touchdown at 0, right at a half.
    pub phase: f32,
    /// Way the hips and feet turn from the chest, radians, positive left.
    pub hips: f32,
    pub back: bool,
    pub moving: bool,
    /// Smoothed ground velocity in character space.
    pub vel: Vec3,
    /// Smoothed speed for a body of ordinary size.
    pub pace: f32,
    /// How bad each leg is, 0..1.
    pub limp: [f32; 2],
}

/// Body measurements the gait needs.
#[derive(Clone, Copy, Debug)]
pub struct Build {
    /// Hip joint height.
    pub leg: f32,
    /// Half the distance between the feet.
    pub track: f32,
}

fn table(x: f32, points: &[(f32, f32)]) -> f32 {
    let i = points.iter().position(|p| p.0 > x).unwrap_or(points.len());
    match i {
        0 => points[0].1,
        i if i == points.len() => points[i - 1].1,
        i => {
            let (a, b) = (points[i - 1], points[i]);
            a.1 + (b.1 - a.1) * (x - a.0) / (b.0 - a.0)
        }
    }
}

/// Strides per second, and the share of a stride each foot spends on the ground.
pub fn cadence(pace: f32, crouch: f32) -> (f32, f32) {
    let f = table(
        pace,
        &[
            (0.0, 0.55),
            (0.5, 0.72),
            (1.5, 1.06),
            (2.5, 1.36),
            (4.0, 1.55),
            (5.5, 1.75),
            (8.0, 2.0),
        ],
    );
    let duty = table(
        pace,
        &[
            (0.0, 0.68),
            (1.5, 0.62),
            (2.2, 0.52),
            (3.5, 0.37),
            (5.5, 0.28),
            (8.0, 0.22),
        ],
    );
    (f * (1.0 + 0.25 * crouch), duty + 0.05 * crouch)
}

fn turn(v: DVec3, up: DVec3, angle: f32) -> DVec3 {
    DQuat::from_axis_angle(up, angle as f64) * v
}

impl Gait {
    pub fn new(input: &AnimInput, build: Build) -> Self {
        let mut g = Self {
            feet: [Foot {
                at: input.pos,
                yaw_dir: input.rot * DVec3::NEG_Z,
                normal: input.rot * DVec3::Y,
                swing: None,
                stance: 0.5,
            }; 2],
            phase: 0.0,
            hips: 0.0,
            back: false,
            moving: false,
            vel: Vec3::ZERO,
            pace: 0.0,
            limp: [0.0; 2],
        };
        for i in 0..2 {
            g.feet[i].at = g.home(input, build, 0.0, i);
        }
        g
    }

    /// Where a foot rests when standing still.
    fn home(&self, input: &AnimInput, build: Build, crouch: f32, i: usize) -> DVec3 {
        let side = if i == 0 { -1.0 } else { 1.0 };
        // Standing people do not line their toes up.
        let ahead = if self.moving {
            0.0
        } else {
            side * (0.03 + 0.1 * crouch)
        };
        let local = DQuat::from_rotation_y(self.hips as f64)
            * DVec3::new(
                (side * build.track * (1.0 + 0.35 * crouch)) as f64,
                0.0,
                ahead as f64,
            );
        input.pos + input.rot * local
    }

    /// Puts both feet down where the caller says they are, for landing or standing up.
    pub fn place(
        &mut self,
        input: &AnimInput,
        ankles: [Vec3; 2],
        ankle: f32,
        leg: f32,
        ground: Ground,
    ) {
        let up = input.rot * DVec3::Y;
        for (foot, a) in self.feet.iter_mut().zip(ankles) {
            // Legs trailing behind a swimmer start their step from somewhere a leg can step from.
            let flat = Vec3::new(a.x, 0.0, a.z).clamp_length_max(0.5 * leg);
            let at = input.pos + input.rot * flat.as_dvec3();
            let dir = input.rot * DVec3::NEG_Z;
            *foot = Foot {
                at,
                yaw_dir: dir,
                normal: up,
                swing: None,
                stance: 0.3,
            };
            // A foot that is still off the floor steps down from where it is.
            let high = a.y - ankle;
            if high > 0.01 {
                foot.swing = Some(Swing {
                    from: at + up * high.min(0.35 * leg) as f64,
                    last: (0.08 + 0.45 * high + 0.4 * flat.length()).clamp(0.2, 0.55),
                    arriving: true,
                    ..Swing::new(foot)
                });
            } else if let Some((p, n)) = ground(at + up * 0.4, up * -0.8) {
                (foot.at, foot.normal) = (p, n);
            }
        }
    }

    /// How fast the stride runs at a phase, as a share of its average: it hurries off a bad leg
    /// and dwells on the good one.
    fn hurry(&self, phase: f32, duty: f32) -> f32 {
        let hop = self.limp[0] - self.limp[1];
        1.0 + 0.3 * hop * (TAU * (phase - duty * 0.5)).cos()
    }

    /// How long part of a stride takes, in average strides.
    fn time(&self, from: f32, share: f32, duty: f32) -> f32 {
        if self.limp[0] == self.limp[1] {
            return share;
        }
        let d = share / 12.0;
        (0..12)
            .map(|k| d / self.hurry(from + d * (k as f32 + 0.5), duty))
            .sum()
    }

    pub fn update(
        &mut self,
        input: &AnimInput,
        build: Build,
        crouch: f32,
        ground: Ground,
        dt: f32,
    ) -> Vec<Footfall> {
        let up = input.rot * DVec3::Y;
        let mut local = (input.rot.inverse() * (input.vel - input.floor_vel)).as_vec3();
        local.y = 0.0;
        self.vel += (local - self.vel) * ease(0.06, dt);
        let speed = local.length();
        // Short legs take quicker steps: the same gait at the same speed over the root of leg length.
        let size = (0.92 / build.leg).sqrt();
        self.pace += (speed * size - self.pace) * ease(0.08, dt);

        for f in &mut self.feet {
            let drift = input.floor_vel * dt as f64;
            f.at += drift;
            if let Some(s) = &mut f.swing {
                s.from += drift;
                s.goal = s.goal.map(|g| g + drift);
            }
        }

        let was_moving = self.moving;
        self.moving = speed > if was_moving { 0.12 } else { 0.2 };
        self.turn_hips(local, speed, dt);
        let (f, duty) = cadence(self.pace, crouch);
        let f = f * size;
        if self.moving {
            if !was_moving {
                self.start(input, duty);
            }
            self.phase = (self.phase + f * self.hurry(self.phase, duty) * dt).fract();
        }

        let mut falls = vec![];
        for i in 0..2 {
            let p = (self.phase + 0.5 * i as f32).fract();
            let home = self.home(input, build, crouch, i);
            let dir = turn(input.rot * DVec3::NEG_Z, up, self.hips);
            // Middle of the coming stance, as seen from the body, is home; so land ahead of it.
            // Runners land closer under themselves and push off further behind.
            let ahead = input.vel - input.floor_vel;
            let mut foot = self.feet[i];
            if self.moving {
                // Left far behind, by a sudden start or a turn: go early.
                let stretched = (foot.at - home).reject_from(up).length() > 0.66 * build.leg as f64;
                if p < duty && !(stretched && p > 0.4 * duty) {
                    foot.stance = p / duty;
                } else if foot.swing.is_none() && p < duty + (1.0 - duty) * 0.6 {
                    foot.swing = Some(Swing::new(&foot));
                }
            } else {
                foot.stance += (0.4 - foot.stance) * ease(0.1, dt);
                let off = (foot.at - home).reject_from(up).length();
                let twist = foot.yaw_dir.angle_between(dir);
                let far = off > if crouch > 0.5 { 0.16 } else { 0.09 } || twist > 0.45;
                // One foot at a time, the worse one first.
                let other = &self.feet[1 - i];
                let worse = off + 0.25 * twist
                    >= (other.at - self.home(input, build, crouch, 1 - i))
                        .reject_from(up)
                        .length()
                        + 0.25 * other.yaw_dir.angle_between(dir)
                        - 1e-3;
                if foot.swing.is_none() && far && other.swing.is_none() && (worse || i == 1) {
                    foot.swing = Some(Swing::new(&foot));
                }
            }
            if let Some(mut s) = foot.swing {
                let left = if self.moving && p >= duty && !s.arriving {
                    // Finish as the phase comes round, whenever the swing began.
                    self.time(self.phase, 1.0 - p, duty) / f
                } else {
                    (s.last - 0.03 * self.pace).max(0.16) * (1.0 - s.t)
                };
                let step = if left <= dt {
                    1.0
                } else {
                    (1.0 - s.t) * dt / left
                };
                s.t = (s.t + step.min(dt / 0.1)).min(1.0);
                let lead = if self.moving {
                    left + self.time(-0.5 * i as f32, duty, duty) / f
                        * (0.5
                            - 0.09 * ramp(0.4, 1.4, self.pace)
                            - 0.04 * ramp(1.9, 2.8, self.pace))
                } else {
                    0.0
                };
                let mut goal = home + ahead * lead as f64;
                let mut normal = up;
                if let Some(old) = s.goal {
                    goal = old
                        + (goal - old).reject_from(up) * ease(0.06 / (1.02 - s.t), dt) as f64
                        + up * (goal - old).dot(up);
                }
                if let Some((q, n)) = ground(goal + up * 0.6, up * -1.3) {
                    (goal, normal) = (q, n);
                }
                if let (Some(old), true) = (s.goal, s.t < 1.0) {
                    goal -= up * (goal - old).dot(up) * (1.0 - ease(0.04, dt)) as f64;
                }
                s.goal = Some(goal);
                let rise = (goal - s.from).dot(up);
                // A runner's foot is already being drawn back under the body when it lands: it must
                // not wait at the landing place while the body is still far behind.
                let onward = (input.rot.inverse() * dir)
                    .as_vec3()
                    .dot(self.vel.normalize_or_zero());
                let running = ramp(1.9, 3.2, self.pace) * ramp(0.6, 0.95, onward);
                let e = gentle(s.t) as f64;
                let to_go = 1.0 - s.t;
                // Its last speed goes in the final instant, so that it touches down at rest.
                let rest = (1.0 - s.t.powf(2.4) * (3.0 - 2.0 * s.t)) * to_go / to_go.hypot(0.121);
                let e = e + ((1.0 - rest) as f64 - e) * running as f64;
                let flat = s.from.lerp(goal, e);
                // Go up before going over a step, and over before going down.
                let climb = if rise > 0.0 {
                    smooth(s.t * 1.7)
                } else {
                    smooth(s.t * 1.7 - 0.7)
                } as f64;
                foot.at = flat - up * (flat - s.from).dot(up) + up * (rise * climb);
                foot.yaw_dir = s.from_dir.lerp(dir, e).reject_from(up).normalize_or(dir);
                foot.normal = s.from_normal.lerp(normal, e).normalize_or(up);
                foot.swing = Some(s);
                if s.t >= 1.0 {
                    (foot.at, foot.normal, foot.swing, foot.stance) = (goal, normal, None, 0.0);
                    falls.push(Footfall {
                        left: i == 0,
                        pos: (input.rot.inverse() * (goal - input.pos)).as_vec3(),
                        force: (0.15 + self.pace / 6.5).min(1.0) * (1.0 - 0.6 * crouch),
                    });
                }
            }
            self.feet[i] = foot;
        }
        falls
    }

    /// Hips swing towards a sideways walk, so the legs need not cross.
    fn turn_hips(&mut self, local: Vec3, speed: f32, dt: f32) {
        let mut want = 0.0;
        if speed > 0.12 {
            let a = (-local.x).atan2(-local.z);
            let limit = if self.back { 1.45 } else { 1.75 };
            self.back = a.abs() > limit;
            let a = if self.back {
                (a + PI + PI).rem_euclid(TAU) - PI
            } else {
                a
            };
            want = a.clamp(-HIP_TURN, HIP_TURN);
        }
        self.hips += (want - self.hips) * ease(0.12, dt);
    }

    /// Setting off: the foot that is further behind goes first.
    fn start(&mut self, input: &AnimInput, duty: f32) {
        let along = |f: &Foot| (f.at - input.pos).dot(input.vel);
        let first = usize::from(along(&self.feet[1]) < along(&self.feet[0]));
        self.phase = (duty + 0.5 * first as f32).fract();
        if self.feet[1 - first].swing.is_some() {
            self.phase = (duty + 0.5 * (1 - first) as f32 + 0.1).fract();
        }
    }

    pub fn rebase(&mut self, turn: DQuat, shift: DVec3) {
        for f in &mut self.feet {
            f.at = turn * f.at + shift;
            f.yaw_dir = turn * f.yaw_dir;
            f.normal = turn * f.normal;
            if let Some(s) = &mut f.swing {
                s.from = turn * s.from + shift;
                s.goal = s.goal.map(|g| turn * g + shift);
                s.from_dir = turn * s.from_dir;
                s.from_normal = turn * s.from_normal;
            }
        }
    }
}

impl Swing {
    fn new(f: &Foot) -> Self {
        Self {
            from: f.at,
            from_dir: f.yaw_dir,
            from_normal: f.normal,
            goal: None,
            t: 0.0,
            last: 0.34,
            arriving: false,
        }
    }
}
