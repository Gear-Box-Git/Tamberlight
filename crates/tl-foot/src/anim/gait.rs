//! Where the feet go. Each foot is either planted, and then does not move in the world, or swinging
//! towards the place the body will need it.

use super::animator::SIDE;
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
    /// How the ground faces there, which it follows smoothly too: beside the foot of a bank it can change each frame.
    normal: DVec3,
    /// The part of the goal which keeps the foot off the edges of steps.
    nudge: DVec3,
    /// 1 to go up to a step, -1 down to one, 0 on the level.
    over: f32,
    pub t: f32,
    /// Seconds it takes when no stride sets the time.
    last: f32,
    /// How far it turns on the way, radians to the left. Kept, so that half a turn never changes its mind.
    twist: f64,
    /// Extra height in the middle, to clear the edges of steps on the way.
    hump: f32,
    /// How steep it was at the start: how long it goes straight up first.
    steep: f32,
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
    /// How fast the body goes up, metres a second, and where it last was. Measured, because on
    /// stairs the speed it is told is often level.
    climb: f32,
    was: DVec3,
    /// 0 on the level, 1 on stairs or a steep slope.
    pub steep: f32,
    /// How bad each leg is, 0..1.
    pub limp: [f32; 2],
    /// Where each foot rests: further out, ahead, and turned out, for a body of ordinary size.
    pub rest: [Vec3; 2],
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

const OUT: f32 = 0.12;
const OVER: f32 = 0.15;
/// How far feet turn out, radians.
pub const TOES_OUT: f32 = 0.1;

/// How far the heel is behind the ankle, for legs of 0.92 m.
const HEEL: f64 = 0.075;

/// Where a foot stands if its ankle is to be over `at`: on the highest of the floors under its
/// heel, ankle and ball, so that it stands on a step and never in it.
fn tread(at: DVec3, dir: DVec3, up: DVec3, size: f64, ground: Ground) -> Option<(DVec3, DVec3)> {
    // A point inside something solid is a wall there, and no floor.
    let look = |p: DVec3| ground(p + up * 0.6, up * -1.5).filter(|(q, _)| (*q - p).dot(up) < 0.6 - 1e-4);
    let (mut p, mut n) = look(at)?;
    // How far the floor under some part of the foot is above the floor under the ankle.
    let above = |p: DVec3, n: DVec3, ahead: f64| {
        let q = p + dir.reject_from(n).normalize_or(dir) * ahead * size;
        look(q).map(|(h, m)| ((h - q).dot(up), m)).filter(|a| a.0 < HIGH * size)
    };
    // The ball, and where it is on short feet: a low sill can lie between the two.
    let ball = [0.12, 0.165].map(|far| above(p, n, far));
    match ball
        .into_iter()
        .flatten()
        .max_by(|a, b| a.0.total_cmp(&b.0))
    {
        // Along a slope that goes on up, but level over an edge that falls away again.
        Some((high, m)) if high > 0.02 => {
            (p, n) = (p + up * high, if m.dot(dir) < 0.0 { m } else { up });
        }
        // Toes against the next step: stand further back.
        _ if above(p, n, 0.22).is_some_and(|a| a.0 > 0.03) => {
            if let Some((q, m)) = look(at - dir * 0.07 * size) {
                if (q - p).dot(up).abs() < 0.03 {
                    (p, n) = (q, m);
                }
            }
        }
        _ => {}
    }
    // Heel in the step behind, on the way down: stand further out, or else on that step.
    if let Some((high, m)) = above(p, n, -HEEL).filter(|a| a.0 > 0.02) {
        // The bottom of a slope is no edge: the foot stays along it.
        let level = match () {
            () if n.dot(dir) < -0.01 => n,
            () if m.dot(dir) > 0.01 => m,
            () => up,
        };
        let out = look(p + dir * 0.07 * size).filter(|(q, m)| {
            (*q - p).dot(up).abs() < 0.03 && above(*q, *m, -HEEL).is_none_or(|a| a.0 < 0.03)
        });
        (p, n) = out.unwrap_or((p + up * high, level));
    }
    Some((p, ankle(n, dir, up)))
}

/// How far the toes reach ahead of the ankle, and the rest of the foot to any side, for legs of 0.92 m.
const TOE_ROOM: f64 = 0.16;
const SIDE_ROOM: f64 = 0.075;

/// How far a foot moves aside to keep this much from the other: nothing once it is clear, and never at once.
fn apart(far: f64, room: f64) -> f64 {
    let short = (room - far).max(0.0);
    short * short / (short + 0.02)
}

/// Where a foot goes if walls are in the way: short of them, never into them or through to the other side.
/// `from` is between the feet, and nobody's middle is ever in a wall.
fn short_of_walls(from: DVec3, mut at: DVec3, dir: DVec3, up: DVec3, size: f64, ground: Ground) -> DVec3 {
    for _ in 0..2 {
        // Above the edge of anything a person steps up to.
        let way = (at - from).reject_from(up);
        let Some(ahead) = way.try_normalize() else { break };
        let start = from + up * 0.6;
        let Some((p, n)) = ground(start, way + ahead * (TOE_ROOM + SIDE_ROOM) * size) else { break };
        let Some(out) = n.reject_from(up).try_normalize().filter(|_| n.dot(up).abs() < 0.6 && p.distance(start) > 1e-4) else { break };
        let room = (SIDE_ROOM + TOE_ROOM * (-dir.dot(out)).max(0.0)) * size;
        let short = room - (at - p).dot(out);
        if short <= 0.0 {
            break;
        }
        at += out * short;
    }
    // Nor up on the side of a bank or on anything higher than a step: nearer, where a foot can stand.
    let most = (at - from).dot(up).max(0.0) + HIGH * size;
    let steep = |p: DVec3| {
        ground(p + up * 0.6, up * -1.5).is_some_and(|(q, n)| n.dot(up) < BANK || (q - from).dot(up) > most || (q - p).dot(up) > 0.6 - 1e-4)
    };
    let way = (at - from).reject_from(up);
    if steep(at) {
        let nearer = [0.75, 0.5, 0.25].map(|k| at - way * (1.0 - k));
        at = nearer.into_iter().find(|p| !steep(*p)).unwrap_or(at);
    }
    at
}

/// Upward part of the normal of ground that a foot keeps off if there is better close by.
const BANK: f64 = 0.8;
/// Higher than this over the body's own place is no step, for legs of 0.92 m.
const HIGH: f64 = 0.4;
/// How fast a foot goes up or down at the most, standing, metres a second.
const QUICK: f32 = 5.0;
/// How far an ankle gives to lay the foot along the ground, radians: toes up or down, and onto its side.
const ANKLE: (f64, f64) = (0.8, 0.3);

/// The way the top of a foot faces on ground with this normal: no further over than an ankle gives.
fn ankle(n: DVec3, dir: DVec3, up: DVec3) -> DVec3 {
    let Some(ahead) = dir.reject_from(up).try_normalize() else { return n };
    let side = ahead.cross(up);
    let high = n.dot(up).max(0.05);
    let (pitch, roll) = ((n.dot(ahead) / high).atan(), (n.dot(side) / high).atan());
    let soft = |a: f64, most: f64| a.clamp(-most, most).tan();
    (up + ahead * soft(pitch, ANKLE.0) + side * soft(roll, ANKLE.1)).normalize()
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
            climb: 0.0,
            was: input.pos,
            steep: 0.0,
            limp: [0.0; 2],
            rest: [Vec3::ZERO; 2],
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
        let rest = if self.moving { Vec3::ZERO } else { self.rest[i] * (build.leg / 0.92) };
        let local = DQuat::from_rotation_y(self.hips as f64)
            * DVec3::new(
                (side * (build.track * (1.0 + 0.35 * crouch) + rest.x)) as f64,
                0.0,
                (ahead - rest.y) as f64,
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
            let at = short_of_walls(input.pos, at, dir, up, leg as f64 / 0.92, ground);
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
            } else if let Some((p, n)) = tread(at, dir, up, leg as f64 / 0.92, ground) {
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
        let rise = ((input.pos - self.was).dot(up) / dt as f64 - input.floor_vel.dot(up)) as f32;
        self.climb += (rise.clamp(-3.0, 3.0) - self.climb) * ease(0.08, dt);
        self.was = input.pos;
        let want = ramp(0.12, 0.4, self.climb.abs() / speed.max(0.4));
        self.steep += (want - self.steep) * ease(0.15, dt);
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
        // Quicker, shorter steps on stairs, and all the more at a run.
        let steep = self.steep;
        let f = f * size * (1.0 + steep * (0.49 + 0.33 * ramp(1.5, 3.0, self.pace)));
        if self.moving {
            if !was_moving {
                // A foot all but down from a shuffle is down: it must not be dragged along.
                for f in &mut self.feet {
                    if let Some(Swing {
                        t: 0.8..,
                        goal: Some(goal),
                        ..
                    }) = f.swing
                    {
                        (f.at, f.swing, f.stance) = (goal, None, 0.0);
                    }
                }
                self.start(input, duty);
            }
            self.phase = (self.phase + f * self.hurry(self.phase, duty) * dt).fract();
        }

        let stature = build.leg as f64 / 0.92;
        let mut falls = vec![];
        for i in 0..2 {
            let p = (self.phase + 0.5 * i as f32).fract();
            let middle = self.home(input, build, crouch, i);
            let out = if self.moving { 0.0 } else { self.rest[i].z };
            let dir = turn(input.rot * DVec3::NEG_Z, up, self.hips - SIDE[i] * out);
            // Which way the drawn foot points, with its toes a little out.
            let toes = turn(dir, up, -SIDE[i] * TOES_OUT);
            // People who stand at a wall keep their feet out of it.
            let home = if self.moving { middle } else { short_of_walls(input.pos, middle, toes, up, stature, ground) };
            // Middle of the coming stance, as seen from the body, is home; so land ahead of it.
            // Runners land closer under themselves and push off further behind.
            let ahead = (input.vel - input.floor_vel).reject_from(up) + up * self.climb as f64;
            let mut foot = self.feet[i];
            if self.moving {
                // Left far behind, by a sudden start or a turn: go early.
                let twisted = foot.yaw_dir.angle_between(dir) > 1.0;
                let stretched = twisted || (foot.at - home).reject_from(up).length() > 0.66 * build.leg as f64;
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
                if self.moving {
                    goal = short_of_walls(input.pos, goal, toes, up, stature, ground);
                }
                // Not on top of the foot that stands.
                let aside = input.rot * DQuat::from_rotation_y(self.hips as f64) * DVec3::X * SIDE[i] as f64;
                let stood = self.feet[1 - i].swing.is_none().then_some(self.feet[1 - i].at);
                let clear_of = |p: DVec3, room: f64| stood.map_or(DVec3::ZERO, |o| aside * apart((p - o).reject_from(up).length(), room * stature));
                goal += clear_of(goal, 0.13);
                let mut normal = up;
                let fresh = s.goal.is_none();
                // On steps it makes up its mind early, as the next step is another height.
                if s.goal.is_none() {
                    s.steep = steep;
                }
                let settle = 0.06 / (1.02 - s.t) * (1.0 + 5.0 * steep * ramp(0.25, 0.5, s.t));
                let old = s.goal.map(|g| g - s.nudge);
                if let Some(old) = old {
                    goal = old
                        + (goal - old).reject_from(up) * ease(settle, dt) as f64
                        + up * (goal - old).dot(up);
                }
                if let Some((mut q, mut n)) = tread(goal, toes, up, stature, ground) {
                    // Too late to change to another step: stay with the one it was going for.
                    if let (Some(old), true) = (old, s.t > 0.4) {
                        if (q - old).dot(up).abs() > 0.08 {
                            (q, n) = tread(old, toes, up, stature, ground).unwrap_or((q, n));
                        }
                    }
                    let nudge = (q - goal).reject_from(up);
                    s.nudge = match s.goal {
                        None => nudge,
                        Some(_) => s.nudge + (nudge - s.nudge) * ease(0.05, dt) as f64,
                    };
                    goal += s.nudge + up * (q - goal).dot(up);
                    normal = n;
                }
                if let (Some(old), true) = (s.goal, s.t < 1.0) {
                    goal -= up * (goal - old).dot(up) * (1.0 - ease(0.04, dt)) as f64;
                }
                s.goal = Some(goal);
                if !fresh {
                    normal = s.normal.lerp(normal, ease(0.05, dt) as f64).normalize_or(up);
                }
                s.normal = normal;
                let rise = (goal - s.from).dot(up);
                let over = ramp(0.02, 0.12, rise.abs() as f32) * rise.signum() as f32;
                s.over = if s.t <= step {
                    over
                } else {
                    s.over + (over - s.over) * ease(OVER, dt)
                };
                // A runner's foot is already being drawn back under the body when it lands: it must
                // not wait at the landing place while the body is still far behind.
                let onward = (input.rot.inverse() * dir)
                    .as_vec3()
                    .dot(self.vel.normalize_or_zero());
                let running = ramp(1.9, 3.2, self.pace) * ramp(0.6, 0.95, onward) * (1.0 - steep);
                // How far along at some moment, and how far up: up before going over a step, and over
                // before going down.
                let along = |t: f32| {
                    // Straight up first, if a step is in the way.
                    let wait = 0.35 * s.steep * s.over.max(0.0);
                    // On the way down, out past the edge first.
                    let early = OUT * (-s.over).max(0.0);
                    let e = gentle(((t - wait) / (1.0 - wait - early)).clamp(0.0, 1.0)) as f64;
                    let to_go = 1.0 - t;
                    // Its last speed goes in the final instant, so that it touches down at rest.
                    let rest = (1.0 - t.powf(2.4) * (3.0 - 2.0 * t)) * to_go / to_go.hypot(0.121);
                    let e = e + ((1.0 - rest) as f64 - e) * running as f64;
                    let climb = if rise > 0.0 {
                        smooth(t * 1.92)
                    } else {
                        smooth(((t - 0.05 - early * 1.4) / (0.95 - early * 1.4)).max(0.0))
                    };
                    (e, climb as f64)
                };
                let from = s.from;
                let path = |t: f32| {
                    let (e, climb) = along(t);
                    let flat = from.lerp(goal, e);
                    flat - up * (flat - from).dot(up) + up * (rise * climb)
                };
                let arc = |t: f32| (PI * t).sin();
                // Only an uneven floor has edges to look for.
                let mut hump = 0.0f32;
                if rise.abs() > 0.02 {
                    for t in [0.15, 0.3, 0.45, 0.6, 0.75, 0.88] {
                        let q = path(t);
                        if let Some((h, _)) = tread(q, toes, up, stature, ground) {
                            hump = hump.max(((h - q).dot(up) as f32 + 0.01) / arc(t));
                        }
                    }
                }
                s.hump += (hump.min(0.22 * build.leg) - s.hump) * ease(0.057, dt);
                let e = along(s.t).0;
                foot.at = path(s.t) + up * (s.hump * arc(s.t)) as f64;
                foot.at += clear_of(foot.at, 0.12) * f64::from(arc(s.t));
                // Where the ground breaks off or starts high the way changes at once, and no foot does.
                let rose = (foot.at - self.feet[i].at).dot(up);
                let most = f64::from((QUICK + 2.0 * self.pace) * dt);
                if rose.abs() > most {
                    foot.at -= up * (rose - rose.clamp(-most, most));
                    s.t = s.t.min(0.97);
                }
                let flat = s.from_dir.reject_from(up).normalize_or(dir);
                let twist = flat.cross(dir).dot(up).atan2(flat.dot(dir));
                s.twist = twist + TAU as f64 * ((s.twist - twist) / TAU as f64).round();
                foot.yaw_dir = turn(flat, up, (s.twist * e) as f32);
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
        self.was = turn * self.was + shift;
        for f in &mut self.feet {
            f.at = turn * f.at + shift;
            f.yaw_dir = turn * f.yaw_dir;
            f.normal = turn * f.normal;
            if let Some(s) = &mut f.swing {
                s.from = turn * s.from + shift;
                s.goal = s.goal.map(|g| turn * g + shift);
                s.nudge = turn * s.nudge;
                s.normal = turn * s.normal;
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
            normal: f.normal,
            nudge: DVec3::ZERO,
            over: 0.0,
            t: 0.0,
            last: 0.34,
            twist: 0.0,
            hump: 0.0,
            steep: 0.0,
            arriving: false,
        }
    }
}
