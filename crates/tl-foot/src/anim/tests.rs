//! Checks on the finished pose, joint by joint, never on what the animator thinks it is doing.

use super::{bodies, AnimInput, Animator, Bone, Footfall, Grip, Posed, Rig, ToolPose};
use crate::Ladder;
use glam::{DQuat, DVec3, Quat, Vec3};
use std::f64::consts::TAU;
use tl_core::person::Stance;

/// Gathers every fault in a sweep, so one run shows them all.
#[derive(Default)]
struct Faults(Vec<String>);

impl Faults {
    fn check(&mut self, ok: bool, what: impl FnOnce() -> String) {
        if !ok {
            self.0.push(what());
        }
    }
    fn done(mut self) {
        self.0.dedup();
        let shown = self
            .0
            .iter()
            .take(12)
            .cloned()
            .collect::<Vec<_>>()
            .join("\n  ");
        assert!(self.0.is_empty(), "{} faults:\n  {shown}", self.0.len());
    }
}

const DT: f64 = 1.0 / 60.0;
const FEET: [(Bone, Bone); 2] = [(Bone::FootL, Bone::BallL), (Bone::FootR, Bone::BallR)];

fn rigs() -> [(&'static str, Rig); 3] {
    [
        ("man", &bodies::MAN),
        ("tall heavy man", &bodies::TALL_HEAVY_MAN),
        ("short woman", &bodies::SHORT_WOMAN),
    ]
    .map(|(n, r)| {
        (
            n,
            Rig::new(r.iter().map(|p| Vec3::from_array(*p)).collect()).unwrap(),
        )
    })
}

fn standing() -> AnimInput {
    AnimInput {
        pos: DVec3::ZERO,
        rot: DQuat::IDENTITY,
        vel: DVec3::ZERO,
        floor_vel: DVec3::ZERO,
        stance: Stance::Stand,
        look_yaw: 0.0,
        look_pitch: 0.0,
        ladder: None,
        flat_hands: false,
        left_hand: None,
        right_hand: None,
        seat_height: 0.45,
        tool: ToolPose::None,
        reading: false,
        gun: None,
        down: super::Down::Up,
        hurt: super::Hurt::default(),
        manner: super::Manner::default(),
    }
}

fn floor(from: DVec3, reach: DVec3) -> Option<(DVec3, DVec3)> {
    (from.y >= 0.0 && from.y + reach.y <= 0.0)
        .then_some((DVec3::new(from.x, 0.0, from.z), DVec3::Y))
}

struct Frame {
    input: AnimInput,
    pose: Posed,
}

impl Frame {
    fn at(&self, b: Bone) -> Vec3 {
        self.pose.pos[b as usize]
    }
    fn world(&self, local: Vec3) -> DVec3 {
        self.input.pos + self.input.rot * local.as_dvec3()
    }
    fn turn(&self, b: Bone) -> Quat {
        self.pose.rot[b as usize]
    }
    /// World points under the heel and the ball of a foot, at the height of the sole.
    fn sole(&self, rig: &Rig, foot: usize) -> [DVec3; 2] {
        let (ankle, ball) = FEET[foot];
        let h = rig.at(ankle).y;
        let heel = self.at(ankle)
            + self.turn(ankle) * Vec3::new(0.0, -h, 0.05 * rig.at(Bone::ThighL).y / 0.93);
        let toe = self.at(ball) + self.turn(ball) * Vec3::new(0.0, -rig.at(ball).y, 0.0);
        [self.world(heel), self.world(toe)]
    }
}

/// Plays `path(t)` and returns every frame.
fn play(
    rig: &Rig,
    seconds: f64,
    ground: super::Ground,
    path: impl Fn(f64) -> AnimInput,
) -> Vec<Frame> {
    let mut a = Animator::new(rig.clone());
    (0..(seconds / DT) as usize)
        .map(|i| {
            let input = path(i as f64 * DT);
            Frame {
                pose: a.update(&input, ground, DT as f32),
                input,
            }
        })
        .collect()
}

/// Largest change of pace of any joint between frames, metres: a visible jump shows up here.
fn worst_pop(frames: &[Frame]) -> (f64, usize, usize) {
    let mut worst = (0.0, 0, 0);
    for (n, w) in frames.windows(3).enumerate() {
        for b in 0..w[0].pose.pos.len() {
            let p = |i: usize| w[i].world(w[i].pose.pos[b]);
            let d = (p(2) - p(1) * 2.0 + p(0)).length();
            if d > worst.0 {
                worst = (d, b, n + 1);
            }
        }
    }
    worst
}

fn sane(frames: &[Frame], rig: &Rig, what: &str) {
    for (n, f) in frames.iter().enumerate() {
        assert!(
            f.pose.pos.iter().all(|p| p.is_finite()) && f.pose.rot.iter().all(|q| q.is_finite()),
            "{what}: broken numbers in frame {n}"
        );
        for [a, b, c] in [
            [Bone::ThighL, Bone::CalfL, Bone::FootL],
            [Bone::ThighR, Bone::CalfR, Bone::FootR],
        ] {
            // The knee bends forward: seen from the shin, the calf muscle side is the inside of the bend.
            let (thigh, shin) = (f.at(b) - f.at(a), f.at(c) - f.at(b));
            let bend = thigh.angle_between(shin);
            if bend > 0.25 {
                let hinge = f.turn(a) * Vec3::NEG_X;
                assert!(
                    thigh.cross(shin).normalize().dot(hinge) > 0.5,
                    "{what}: knee bends backwards in frame {n}"
                );
            }
            assert!(bend < 2.75, "{what}: knee folded flat in frame {n}: {bend}");
        }
        for [a, b, c] in [
            [Bone::UpperArmL, Bone::LowerArmL, Bone::HandL],
            [Bone::UpperArmR, Bone::LowerArmR, Bone::HandR],
        ] {
            let (upper, fore) = (f.at(b) - f.at(a), f.at(c) - f.at(b));
            if upper.angle_between(fore) > 0.25 {
                let rest = (rig.at(b) - rig.at(a))
                    .cross(rig.at(c) - rig.at(b))
                    .normalize();
                assert!(
                    upper.cross(fore).normalize().dot(f.turn(a) * rest) > 0.5,
                    "{what}: elbow bends backwards in frame {n}: {} {}",
                    upper.angle_between(fore),
                    upper.cross(fore).normalize().dot(f.turn(a) * rest)
                );
            }
        }
    }
}

fn heading(deg: f64) -> DVec3 {
    DQuat::from_rotation_y(deg.to_radians()) * DVec3::NEG_Z
}

fn walking(speed: f64, deg: f64, stance: Stance) -> impl Fn(f64) -> AnimInput {
    move |t| {
        let vel = heading(deg) * speed;
        AnimInput {
            pos: vel * t,
            vel,
            stance,
            ..standing()
        }
    }
}

/// Speeds the mover allows in each direction, plus slow and in-between ones from an analogue stick.
fn gaits() -> Vec<(f64, f64, Stance)> {
    let mut out = vec![];
    for step in 0..16 {
        let deg = step as f64 * 22.5;
        let top = 3.3 + 1.1 * (1.0 + deg.to_radians().cos());
        for speed in [0.35, 0.8, 1.5, 2.2, 3.0, top] {
            out.push((speed, deg, Stance::Stand));
        }
        out.push((0.5, deg, Stance::Crouch));
        out.push((1.0, deg, Stance::Crouch));
    }
    out
}

#[test]
fn a_model_facing_the_wrong_way_is_refused() {
    let good = rigs()[0].1.clone();
    let turned = good
        .rest
        .iter()
        .map(|p| Vec3::new(-p.x, p.y, -p.z))
        .collect();
    assert!(Rig::new(turned).is_err());
    let mirrored = good
        .rest
        .iter()
        .map(|p| Vec3::new(-p.x, p.y, p.z))
        .collect();
    assert!(Rig::new(mirrored).is_err());
}

#[test]
fn planted_feet_never_slide_and_move_back_past_the_body() {
    let mut faults = Faults::default();
    for (name, rig) in rigs() {
        for (speed, deg, stance) in gaits() {
            let what = format!("{name}, {speed:.1} m/s at {deg} degrees, {stance:?}");
            let frames = play(&rig, 4.0, &floor, walking(speed, deg, stance));
            let steady = &frames[90..];
            sane(steady, &rig, &what);
            let mut touching = 0;
            for w in steady.windows(2) {
                for foot in 0..2 {
                    let (a, b) = (w[0].sole(&rig, foot), w[1].sole(&rig, foot));
                    let down = [0, 1].map(|k| a[k].y < 0.003 && b[k].y < 0.003);
                    faults.check(a[0].y > -0.012 && a[1].y > -0.012, || {
                        format!("{what}: foot {:.3} below the floor", a[0].y.min(a[1].y))
                    });
                    for k in 0..2 {
                        if down[k] {
                            touching += 1;
                            let slide = (b[k] - a[k]).reject_from(DVec3::Y).length() / DT;
                            faults.check(slide < 0.05 + 0.02 * speed, || {
                                format!("{what}: slides at {slide:.2} m/s")
                            });
                            let past = ((b[k] - w[1].input.pos) - (a[k] - w[0].input.pos))
                                .dot(heading(deg))
                                / DT;
                            faults.check(past < -0.9 * speed + 0.05, || {
                                format!("{what}: planted foot moves forward past the body")
                            });
                        }
                    }
                }
            }
            faults.check(touching > 30, || {
                format!("{what}: feet hardly touch the floor")
            });
            let pop = worst_pop(steady);
            faults.check(pop.0 < 0.04 + 0.015 * speed, || {
                format!(
                    "{what}: joint {} jumps {:.3} m in frame {}",
                    super::BONES[pop.1].1,
                    pop.0,
                    pop.2
                )
            });
        }
    }
    faults.done();
}

#[test]
fn feet_step_in_turn_and_swing_forwards() {
    let mut faults = Faults::default();
    for (name, rig) in rigs() {
        for (speed, deg, stance) in gaits() {
            let what = format!("{name}, {speed:.1} m/s at {deg} degrees, {stance:?}");
            let frames = play(&rig, 5.0, &floor, walking(speed, deg, stance));
            let steady = &frames[90..];
            let falls: Vec<Footfall> = steady
                .iter()
                .flat_map(|f| f.pose.footfalls.clone())
                .collect();
            faults.check(falls.len() >= 4, || {
                format!("{what}: only {} steps", falls.len())
            });
            faults.check(falls.windows(2).all(|w| w[0].left != w[1].left), || {
                format!("{what}: the same foot steps twice")
            });
            for foot in 0..2 {
                // Faster than the body whenever clearly off the floor, so it cannot be playing backwards.
                let mut gain = 0.0;
                for w in steady.windows(2) {
                    let (a, b) = (w[0].sole(&rig, foot), w[1].sole(&rig, foot));
                    if a[1].y > 0.01 && b[1].y > 0.01 && a[0].y > 0.01 {
                        gain +=
                            ((b[1] - a[1]) - (w[1].input.pos - w[0].input.pos)).dot(heading(deg));
                    }
                }
                faults.check(gain > 0.0, || {
                    format!("{what}: swinging foot goes backwards")
                });
            }
            // Contact, down, passing, up: at contact the landing foot is ahead of the other one.
            // Not so when stepping sideways, where feet draw together.
            for f in steady {
                for fall in &f.pose.footfalls {
                    let (l, r) = (f.at(Bone::FootL), f.at(Bone::FootR));
                    let ahead = if fall.left { l - r } else { r - l }
                        .as_dvec3()
                        .dot(heading(deg));
                    faults.check(ahead > 0.0 || heading(deg).x.abs() > 0.6, || {
                        format!("{what}: lands behind the other foot")
                    });
                }
            }
        }
    }
    faults.done();
}

#[test]
fn walk_is_lowest_after_contact_and_highest_passing() {
    let rig = &rigs()[0].1;
    let frames = play(rig, 5.0, &floor, walking(1.5, 0.0, Stance::Stand));
    let steady = &frames[90..];
    let gap = |f: &Frame| (f.at(Bone::FootL).z - f.at(Bone::FootR).z).abs();
    let mean = |pick: &dyn Fn(f32) -> bool| {
        let y: Vec<f32> = steady
            .iter()
            .filter(|f| pick(gap(f)))
            .map(|f| f.at(Bone::Pelvis).y)
            .collect();
        y.iter().sum::<f32>() / y.len() as f32
    };
    let widest = steady.iter().map(gap).fold(0.0, f32::max);
    assert!(mean(&|g| g < widest * 0.25) > mean(&|g| g > widest * 0.85) + 0.015);
    // The opposite arm goes with each leg.
    let together: f32 = steady
        .iter()
        .map(|f| {
            (f.at(Bone::FootL).z - f.at(Bone::FootR).z)
                * (f.at(Bone::HandL).z - f.at(Bone::HandR).z)
        })
        .sum();
    assert!(together < 0.0, "arms swing with the leg on the same side");
}

#[test]
fn chest_and_toes_face_forward_whatever_the_direction() {
    let mut faults = Faults::default();
    for (name, rig) in rigs() {
        for (speed, deg, stance) in gaits() {
            for f in &play(&rig, 2.0, &floor, walking(speed, deg, stance))[60..] {
                let chest = f.turn(Bone::Spine3) * Vec3::NEG_Z;
                faults.check(chest.z < -0.7, || {
                    format!("{name} {speed} {deg}: chest turned away")
                });
                for (ankle, ball) in FEET {
                    let toe = f.at(ball) - f.at(ankle);
                    let flat = Vec3::new(toe.x, 0.0, toe.z);
                    if flat.length() > 0.06 {
                        faults.check(flat.normalize().z < -0.45, || {
                            format!("{name} {speed} {deg}: toes point backwards")
                        });
                    }
                }
            }
        }
    }
    faults.done();
}

#[test]
fn starting_stopping_and_turning_never_slide() {
    let mut faults = Faults::default();
    for (name, rig) in rigs() {
        // Speeds up, turns while walking, reverses, stops, turns on the spot.
        let path = |t: f64| -> (DVec3, f64) {
            let speed = if t < 0.5 {
                0.0
            } else if t < 2.5 {
                ((t - 0.5) * 8.0).min(4.5)
            } else if t < 4.0 {
                1.4
            } else if t < 5.5 {
                -1.1
            } else {
                0.0
            };
            let yaw = if t < 1.5 {
                0.0
            } else if t < 4.0 {
                (t - 1.5) * 1.2
            } else if t < 6.5 {
                3.0
            } else {
                3.0 + (t.min(7.8) - 6.5) * 2.0
            };
            (DQuat::from_rotation_y(yaw) * DVec3::NEG_Z * speed, yaw)
        };
        let mut a = Animator::new(rig.clone());
        let (mut pos, mut vel) = (DVec3::ZERO, DVec3::ZERO);
        let frames: Vec<Frame> = (0..510)
            .map(|i| {
                let (want, yaw) = path(i as f64 * DT);
                vel += (want - vel).clamp_length_max(20.0 * DT);
                pos += vel * DT;
                let input = AnimInput {
                    pos,
                    vel,
                    rot: DQuat::from_rotation_y(yaw),
                    ..standing()
                };
                Frame {
                    pose: a.update(&input, &floor, DT as f32),
                    input,
                }
            })
            .collect();
        sane(&frames, &rig, name);
        for (n, w) in frames.windows(2).enumerate() {
            for foot in 0..2 {
                let (a, b) = (w[0].sole(&rig, foot), w[1].sole(&rig, foot));
                for k in 0..2 {
                    if a[k].y < 0.003 && b[k].y < 0.003 {
                        let slide = (b[k] - a[k]).reject_from(DVec3::Y).length() / DT;
                        faults.check(slide < 0.25, || {
                            format!(
                                "{name}: slides at {slide:.2} m/s, {:.2} s in",
                                n as f64 * DT
                            )
                        });
                    }
                }
            }
        }
        let pop = worst_pop(&frames);
        faults.check(pop.0 < 0.14, || {
            format!(
                "{name}: joint {} jumps {:.3} m at {:.2} s",
                super::BONES[pop.1].1,
                pop.0,
                pop.2 as f64 * DT
            )
        });
        let last = frames.last().unwrap();
        faults.check(
            (last.at(Bone::FootL).x - last.at(Bone::FootR).x).abs() > 0.1,
            || format!("{name}: feet end up crossed"),
        );
    }
    faults.done();
}

#[test]
fn stairs_are_stepped_on_not_through() {
    let mut faults = Faults::default();
    // 0.17 m high, 0.28 m deep, going up along -Z.
    let height = |z: f64| ((-z / 0.28).floor() * 0.17).clamp(0.0, 5.0);
    let stairs = |from: DVec3, reach: DVec3| {
        let y = height(from.z);
        (from.y >= y && from.y + reach.y <= y).then_some((DVec3::new(from.x, y, from.z), DVec3::Y))
    };
    for (name, rig) in rigs() {
        for (speed, up) in [
            (0.8, 1.0),
            (1.5, 1.0),
            (3.5, 1.0),
            (0.8, -1.0),
            (1.5, -1.0),
            (3.5, -1.0),
        ] {
            let what = format!(
                "{name} at {speed} m/s going {}",
                if up > 0.0 { "up" } else { "down" }
            );
            let slope = 0.17 / 0.28;
            let frames = play(&rig, 2.6, &stairs, |t| {
                let z = if up > 0.0 {
                    -speed * t - 0.28
                } else {
                    -9.5 + speed * t
                };
                let rot = DQuat::from_rotation_y(if up > 0.0 { 0.0 } else { TAU / 2.0 });
                AnimInput {
                    pos: DVec3::new(0.0, (-z - 0.14) * slope, z),
                    rot,
                    vel: DVec3::new(0.0, speed * slope * up, -speed * up),
                    ..standing()
                }
            });
            let steady = &frames[40..];
            sane(steady, &rig, &what);
            for w in steady.windows(2) {
                for foot in 0..2 {
                    let (a, b) = (w[0].sole(&rig, foot), w[1].sole(&rig, foot));
                    let k = 1;
                    if (a[k].y - height(a[k].z)).abs() < 0.003
                        && (b[k].y - height(b[k].z)).abs() < 0.003
                    {
                        let slide = (b[k] - a[k]).reject_from(DVec3::Y).length() / DT;
                        faults.check(slide < 0.05 + 0.05 * speed, || {
                            format!("{what}: slides at {slide:.2}")
                        });
                    }
                }
            }
        }
    }
    faults.done();
}

/// What the server sends on stairs: the speed stays level while the position climbs, and the shown
/// position catches up with it as in `PersonRig`.
#[test]
fn stairs_and_ramps_need_no_climbing_speed() {
    let mut faults = Faults::default();
    for (kind, rise, run, solid) in [
        ("ramp", 0.19, 0.275, false),
        ("stairs", 0.19, 0.275, true),
        ("steep steps", 0.225, 0.275, true),
    ] {
        // Level ground, ten steps, level ground; up along -Z.
        let tread = |z: f64| (-z / run).clamp(0.0, 10.0);
        let height = |z: f64| if solid { tread(z).ceil() } else { tread(z) } * rise;
        let normal = |z: f64| {
            if solid || !(-10.0 * run..0.0).contains(&z) {
                DVec3::Y
            } else {
                DVec3::new(0.0, run, rise).normalize()
            }
        };
        let ground = |from: DVec3, reach: DVec3| {
            let y = height(from.z);
            (from.y >= y && from.y + reach.y <= y)
                .then_some((DVec3::new(from.x, y, from.z), normal(from.z)))
        };
        for (name, rig) in rigs() {
            for (speed, up) in [
                (0.78, 1.0),
                (1.4, 1.0),
                (3.0, 1.0),
                (0.78, -1.0),
                (1.4, -1.0),
                (3.0, -1.0),
            ] {
                let way = if up > 0.0 { "up" } else { "down" };
                let what = format!("{name}, {kind}, {speed} m/s {way}");
                let start = if up > 0.0 { 1.5 } else { -10.0 * run - 1.5 };
                let lag = std::cell::Cell::new(super::Lag::default());
                let frames = play(&rig, (10.0 * run + 3.0) / speed, &ground, |t| {
                    let z = start - speed * up * t;
                    // The body is round underneath, so it goes over edges a little early.
                    let y = height(z - 0.1 * up.max(0.0)).max(height(z + 0.1 * up.min(0.0)));
                    let mut shown: super::Lag = lag.get();
                    shown.step(DVec3::new(0.0, y, z), DVec3::new(0.0, 0.0, -speed * up), DVec3::Y, DT as f32);
                    lag.set(shown);
                    AnimInput {
                        pos: DVec3::new(0.0, y, z) + shown.off,
                        rot: DQuat::from_rotation_y(if up > 0.0 { 0.0 } else { TAU / 2.0 }),
                        vel: DVec3::new(0.0, 0.0, -speed * up),
                        ..standing()
                    }
                });
                let steady = &frames[30..];
                sane(steady, &rig, &what);
                let pop = worst_pop(steady);
                // Legs are quick on stairs; a knee turned inside out jumps half a metre and more.
                faults.check(pop.0 < 0.1 + 0.053 * speed, || {
                    format!(
                        "{what}: joint {} jumps {:.3} m in frame {}",
                        super::BONES[pop.1].1,
                        pop.0,
                        pop.2 + 30
                    )
                });
                let mut sunk = (0.0, 0);
                for (n, f) in steady.iter().enumerate() {
                    for foot in 0..2 {
                        let toe = f.sole(&rig, foot)[1];
                        let deep = height(toe.z) - toe.y;
                        if deep > sunk.0 {
                            sunk = (deep, n + 30);
                        }
                    }
                }
                // Running up steps this steep, toes may still brush an edge.
                faults.check(sunk.0 < if speed > 2.0 { 0.15 } else { 0.035 }, || {
                    format!(
                        "{what}: a sole is {:.3} m under in frame {}",
                        sunk.0, sunk.1
                    )
                });
            }
        }
    }
    faults.done();
}

const LADDER: Ladder = Ladder {
    bottom: DVec3::ZERO,
    up: DVec3::Y,
    out: DVec3::Z,
    length: 6.0,
};

fn climbing(speed: f64, from: f64) -> impl Fn(f64) -> AnimInput {
    move |t| AnimInput {
        pos: DVec3::new(0.0, from + speed * t, Ladder::STAND_OFF),
        vel: DVec3::Y * speed,
        stance: Stance::Climb,
        ladder: Some(LADDER),
        ..standing()
    }
}

#[test]
fn hands_hold_rungs_on_a_ladder() {
    let mut faults = Faults::default();
    for (name, rig) in rigs() {
        for (speed, from) in [
            (0.0, 1.0),
            (0.45, 0.6),
            (0.9, 0.6),
            (-0.45, 3.6),
            (-0.9, 3.6),
        ] {
            let what = format!("{name} climbing at {speed} m/s");
            let frames = play(&rig, 3.0, &floor, climbing(speed, from));
            let steady = &frames[30..];
            sane(steady, &rig, &what);
            let mut held = [0; 2];
            for w in steady.windows(2) {
                let mut holding = 0;
                for (i, hand) in [Bone::HandL, Bone::HandR].into_iter().enumerate() {
                    let v = (w[1].world(w[1].at(hand)) - w[0].world(w[0].at(hand))) / DT;
                    // Still in the world, or on its way in the direction of the climb.
                    if v.length() < 0.03 {
                        held[i] += 1;
                        holding += 1;
                    } else {
                        faults.check(v.y * speed > -0.02, || {
                            format!("{what}: hand moves against the climb")
                        });
                    }
                }
                faults.check(holding >= 1, || format!("{what}: lets go with both hands"));
            }
            faults.check(held.iter().all(|h| *h > steady.len() / 3), || {
                format!("{what}: hands slide on the ladder")
            });
            faults.check(worst_pop(steady).0 < 0.04, || {
                format!("{what}: jumps {:?}", worst_pop(steady))
            });
        }
    }
    faults.done();
}

fn directions() -> Vec<DVec3> {
    let mut out = vec![];
    for x in -1..=1 {
        for y in -1..=1 {
            for z in -1..=1 {
                if (x, y, z) != (0, 0, 0) {
                    out.push(DVec3::new(x as f64, y as f64, z as f64).normalize());
                }
            }
        }
    }
    out
}

#[test]
fn swimmers_go_head_first_and_push_water_back() {
    let mut faults = Faults::default();
    for (name, rig) in rigs() {
        for dir in directions() {
            for speed in [0.7, 1.2, 1.8] {
                let what = format!("{name} swimming {dir:.1} at {speed} m/s");
                let frames = play(&rig, 5.0, &|_, _| None, |t| AnimInput {
                    pos: dir * speed * t,
                    vel: dir * speed,
                    stance: Stance::Swim,
                    ..standing()
                });
                let steady = &frames[120..];
                sane(steady, &rig, &what);
                let d = dir.as_vec3();
                for f in steady {
                    let body = (f.at(Bone::Head) - f.at(Bone::Pelvis)).normalize();
                    faults.check(body.dot(d) > 0.8, || format!("{what}: head does not lead"));
                }
                for (hand, shoulder) in [
                    (Bone::HandL, Bone::UpperArmL),
                    (Bone::HandR, Bone::UpperArmR),
                ] {
                    // Wide going back, close coming forward.
                    let (mut back, mut forward) = ((0.0, 0), (0.0, 0));
                    for w in steady.windows(2) {
                        let rel = |f: &Frame| f.at(hand) - f.at(shoulder);
                        let v = (rel(&w[1]) - rel(&w[0])).dot(d) / DT as f32;
                        let chest = w[1].turn(Bone::Spine3).inverse()
                            * (w[1].at(hand) - w[1].at(Bone::Spine3));
                        let side = if v < -0.4 {
                            &mut back
                        } else if v > 0.4 {
                            &mut forward
                        } else {
                            continue;
                        };
                        *side = (side.0 + chest.x.abs(), side.1 + 1);
                    }
                    faults.check(back.1 > 10 && forward.1 > 10, || {
                        format!("{what}: no strokes")
                    });
                    faults.check(
                        back.0 / back.1 as f32 > forward.0 / forward.1 as f32 + 0.1,
                        || format!("{what}: the stroke is played backwards"),
                    );
                }
                for (foot, hip) in [(Bone::FootL, Bone::ThighL), (Bone::FootR, Bone::ThighR)] {
                    let v: Vec<f32> = steady
                        .windows(2)
                        .map(|w| {
                            ((w[1].at(foot) - w[1].at(hip)) - (w[0].at(foot) - w[0].at(hip))).dot(d)
                                / DT as f32
                        })
                        .collect();
                    let (kick, draw) = (
                        v.iter().copied().fold(0.0, f32::min),
                        v.iter().copied().fold(0.0, f32::max),
                    );
                    faults.check(-kick > draw * 1.3, || {
                        format!("{what}: legs draw up faster than they kick")
                    });
                }
                faults.check(worst_pop(steady).0 < 0.03 + 0.02 * speed, || {
                    format!("{what}: jumps {:?}", worst_pop(steady))
                });
            }
        }
    }
    faults.done();
}

#[test]
fn floating_people_lean_towards_where_they_go() {
    let mut faults = Faults::default();
    for (name, rig) in rigs() {
        for dir in directions() {
            for speed in [0.5, 1.5, 3.0] {
                let frames = play(&rig, 4.0, &|_, _| None, |t| AnimInput {
                    pos: dir * speed * t,
                    vel: dir * speed,
                    stance: Stance::Float,
                    ..standing()
                });
                sane(&frames, &rig, name);
                let f = frames.last().unwrap();
                let body = (f.at(Bone::Head) - f.at(Bone::Pelvis)).normalize();
                let still = Vec3::new(0.0, 1.0, -0.1).normalize();
                // Straight down is the one way they go feet first: nobody turns a somersault to sink a metre.
                faults.check(
                    body.dot(dir.as_vec3()) > still.dot(dir.as_vec3()) - 0.08,
                    || format!("{name} floating {dir:.1}: leans away"),
                );
                faults.check(worst_pop(&frames[2..]).0 < 0.03, || {
                    format!("{name} floating {dir:.1}: jumps")
                });
            }
        }
    }
    faults.done();
}

#[test]
fn every_change_of_stance_is_smooth_whenever_it_happens() {
    let mut faults = Faults::default();
    let all = [
        Stance::Stand,
        Stance::Crouch,
        Stance::Fall,
        Stance::Climb,
        Stance::Swim,
        Stance::Float,
        Stance::Seated,
    ];
    for (name, rig) in rigs() {
        for from in all {
            for to in all {
                for speed in [0.0, 1.5] {
                    for (when, waver) in [1.0, 1.25, 1.45, 1.7]
                        .into_iter()
                        .flat_map(|w| [(w, false), (w, true)])
                    {
                        // Changing back and again part way through the first change is rougher, but still no snap.
                        let stance = |t: f64| {
                            if t < when || (waver && t > when + 0.12 && t < when + 0.24) {
                                from
                            } else {
                                to
                            }
                        };
                        let mut a = Animator::new(rig.clone());
                        let mut pos = DVec3::ZERO;
                        let frames: Vec<Frame> = (0..150)
                            .map(|i| {
                                let stance = stance(i as f64 * DT);
                                let still = matches!(stance, Stance::Seated | Stance::Climb);
                                let vel = if still {
                                    DVec3::ZERO
                                } else {
                                    DVec3::NEG_Z * speed
                                };
                                pos += vel * DT;
                                let ladder = Ladder {
                                    bottom: DVec3::new(0.0, -1.0, pos.z - Ladder::STAND_OFF),
                                    ..LADDER
                                };
                                let input = AnimInput {
                                    pos,
                                    vel,
                                    stance,
                                    ladder: (stance == Stance::Climb).then_some(ladder),
                                    ..standing()
                                };
                                Frame {
                                    pose: a.update(&input, &floor, DT as f32),
                                    input,
                                }
                            })
                            .collect();
                        let what = format!(
                            "{name}, {from:?} to {to:?} at {speed} m/s, {when} s{}",
                            if waver { ", wavering" } else { "" }
                        );
                        sane(&frames, &rig, &what);
                        let pop = worst_pop(&frames[40..]);
                        faults.check(pop.0 < if waver { 0.30 } else { 0.17 }, || {
                            format!(
                                "{what}: joint {} jumps {:.3} m at {:.2} s",
                                super::BONES[pop.1].1,
                                pop.0,
                                (pop.2 + 40) as f64 * DT
                            )
                        });
                    }
                }
            }
        }
    }
    faults.done();
}

#[test]
fn hands_reach_what_they_hold() {
    let mut faults = Faults::default();
    let grip = |x: f32| Grip {
        pos: Vec3::new(x, 1.0, -0.33),
        fingers: Vec3::NEG_Z,
        palm: Vec3::new(-x, 0.0, 0.0).normalize(),
    };
    for (name, rig) in rigs() {
        let scale = rig.at(Bone::ThighL).y / 0.93;
        let mut grips = [grip(-0.21), grip(0.21)];
        for g in &mut grips {
            g.pos *= scale;
        }
        let frames = play(&rig, 3.0, &floor, |t| {
            let on = t > 0.5;
            AnimInput {
                left_hand: on.then_some(grips[0]),
                right_hand: on.then_some(grips[1]),
                ..walking(1.4, 0.0, Stance::Stand)(t)
            }
        });
        sane(&frames, &rig, name);
        for f in &frames[70..] {
            for (hand, finger, g) in [
                (Bone::HandL, Bone::Middle1L, grips[0]),
                (Bone::HandR, Bone::Middle1R, grips[1]),
            ] {
                let palm = f.at(hand) + (f.at(finger) - f.at(hand)) * 0.75;
                faults.check(palm.distance(g.pos) < 0.02, || {
                    format!("{name}: hand misses by {:.3} m", palm.distance(g.pos))
                });
                faults.check(
                    (f.at(finger) - f.at(hand)).normalize().dot(g.fingers) > 0.9,
                    || format!("{name}: hand turned wrong"),
                );
            }
        }
        faults.check(worst_pop(&frames).0 < 0.07, || {
            format!("{name}: {:?}", worst_pop(&frames))
        });
    }
    faults.done();
}

#[test]
fn boarding_a_ship_leaves_the_feet_where_they_are() {
    let rig = &rigs()[0].1;
    let (turn, shift) = (DQuat::from_rotation_y(2.0), DVec3::new(500.0, 0.0, -90.0));
    let path = walking(1.4, 0.0, Stance::Stand);
    let (mut a, mut b) = (Animator::new(rig.clone()), Animator::new(rig.clone()));
    for i in 0..200 {
        let input = path(i as f64 * DT);
        let plain = a.update(&input, &floor, DT as f32);
        let mut other = input;
        if i >= 90 {
            if i == 90 {
                b.rebase(turn, shift);
            }
            other = AnimInput {
                pos: turn * input.pos + shift,
                rot: turn * input.rot,
                vel: turn * input.vel,
                ..input
            };
        }
        let moved = b.update(&other, &floor, DT as f32);
        assert!(
            plain
                .pos
                .iter()
                .zip(&moved.pos)
                .all(|(p, q)| p.distance(*q) < 1e-3),
            "frame {i}"
        );
    }
}

#[test]
fn a_tram_does_not_make_its_passengers_walk() {
    let rig = &rigs()[0].1;
    let v = DVec3::new(12.0, 0.0, 0.0);
    let frames = play(rig, 3.0, &floor, |t| AnimInput {
        pos: v * t,
        vel: v,
        floor_vel: v,
        ..standing()
    });
    assert!(frames.iter().all(|f| f.pose.footfalls.is_empty()));
    assert!((frames[179].at(Bone::FootL) - frames[10].at(Bone::FootL)).length() < 0.02);
}

/// Seen at Vantry's port: after a slow frame, a passer-by stood in the floor to the thighs.
/// One long step dips the hips a little by itself. However long the pause, it may be no worse than that.
#[test]
fn a_hitch_does_not_pull_a_walker_into_the_floor() {
    for (name, rig) in &rigs() {
        let lowest = |pause: f64| {
            let mut a = Animator::new(rig.clone());
            let go = walking(1.25, 0.0, Stance::Stand);
            let (mut t, mut low) = (0.0, f32::MAX);
            for i in 0..600 {
                let dt = if i >= 120 && i % 5 == 0 { pause } else { 1.0 / 60.0 };
                t += dt;
                let hips = a.update(&go(t), &floor, dt as f32).pos[Bone::Pelvis as usize].y;
                if i >= 120 {
                    low = low.min(hips);
                }
            }
            low
        };
        let (smooth, step) = (lowest(1.0 / 60.0), lowest(0.119));
        assert!(step > smooth - 0.08, "{name}: one long step takes the hips from {smooth:.2} to {step:.2}");
        for pause in [0.2, 0.5, 1.0, 2.5] {
            let low = lowest(pause);
            assert!(low > step - 0.01, "{name}, {pause} s: hips at {low:.2} instead of {step:.2}");
        }
    }
}

/// Who stops or turns a corner during the pause is not going the way they went when it ends, and
/// residents go on from where they were. Godot tells of 0.14 s at most. Again: no worse than the same in one long step.
#[test]
fn a_hitch_round_a_corner_or_to_a_stop_leaves_no_foot_behind() {
    for (name, rig) in &rigs() {
        // Every moment of a stride.
        let (mut a, mut strides) = (Animator::new(rig.clone()), vec![]);
        let go = walking(1.25, 0.0, Stance::Stand);
        for i in 0..172 {
            let input = go(i as f64 / 60.0);
            a.update(&input, &floor, 1.0 / 60.0);
            if i >= 100 && i % 3 == 0 {
                strides.push((a.clone(), input));
            }
        }
        for after in [DVec3::ZERO, DVec3::X * 1.25, DVec3::Z * 1.25, DVec3::NEG_Z * 1.25] {
            // How far the feet get from under the hips, at worst over a stride, when `old` seconds the
            // old way and `new` the new go by in a frame said to last `told`.
            let out = |old: f64, new: f64, told: f32| {
                let mut worst = 0.0f32;
                for (a, input) in &strides {
                    let (mut a, mut input) = (a.clone(), *input);
                    input.pos += input.vel * old + after * new;
                    input.vel = after;
                    let pose = a.update(&input, &floor, told);
                    for f in [Bone::FootL, Bone::FootR] {
                        let off = pose.pos[f as usize] - pose.pos[Bone::Pelvis as usize];
                        worst = worst.max(off.with_y(0.0).length());
                    }
                }
                worst
            };
            let step = out(0.0, 0.119, 0.119).max(out(0.06, 0.06, 0.119));
            for pause in [0.5, 1.0, 2.5] {
                for (moved, told) in [(pause, pause), (pause, 0.14), (0.1, pause), (0.1, 0.14)] {
                    let off = out(moved * 0.5, moved * 0.5, told as f32);
                    assert!(off < step + 0.06, "{name}, {moved} of {pause} s told as {told}, then {after}: a foot {off:.2} m out, not {step:.2}");
                }
            }
        }
    }
}

#[test]
fn low_frame_rates_and_hitches_do_no_harm() {
    let rig = &rigs()[0].1;
    for step in [0.004, 0.033, 0.1, 0.4] {
        let mut a = Animator::new(rig.clone());
        let path = walking(3.0, 30.0, Stance::Stand);
        for i in 0..60 {
            let input = path(i as f64 * step);
            let pose = a.update(&input, &floor, step as f32);
            let f = Frame { input, pose };
            sane(std::slice::from_ref(&f), rig, "slow frames");
        }
    }
}

/// Runs standing, walking, crouching and floating people looking about, with something in hand.
fn holding(tool: ToolPose, reading: bool, check: impl Fn(&Frame, &Rig, &str)) {
    for (name, rig) in &rigs() {
        for stance in [Stance::Stand, Stance::Crouch, Stance::Float] {
            for (yaw, pitch) in [
                (0.0, 0.0),
                (0.7, 0.3),
                (-0.7, -0.6),
                (0.0, -0.9),
                (0.2, 0.6),
            ] {
                let frames = play(rig, 1.5, &floor, |t| AnimInput {
                    tool,
                    reading,
                    look_yaw: yaw,
                    look_pitch: pitch,
                    ..walking(1.0, 0.0, stance)(t)
                });
                for f in &frames[60..] {
                    check(
                        f,
                        rig,
                        &format!("{name}, {stance:?}, looking {yaw} {pitch}"),
                    );
                }
            }
        }
    }
}

#[test]
fn the_tool_points_where_the_person_looks_and_stays_in_hand() {
    holding(ToolPose::Aim, false, |f, _, what| {
        let look = f.pose.rot[Bone::Head as usize] * Vec3::NEG_Z;
        let off = (f.pose.tool.rot * Vec3::NEG_Z).angle_between(look);
        assert!(off < 0.12, "{what}: tool points {off:.2} rad away");
        let top = f.pose.tool.rot * Vec3::Y;
        assert!(
            top.dot(f.pose.rot[Bone::Head as usize] * Vec3::Y) > 0.98,
            "{what}: tool is tilted"
        );
    });
    for tool in [ToolPose::Low, ToolPose::Aim, ToolPose::Patch] {
        holding(tool, false, |f, _, what| {
            let gap = f.pose.tool.pos.distance(f.at(Bone::HandR));
            assert!(
                gap < 0.13,
                "{what}, {tool:?}: tool is {gap:.2} m from the wrist"
            );
        });
    }
}

#[test]
fn patching_points_the_tool_at_the_left_arm() {
    holding(ToolPose::Patch, false, |f, _, what| {
        let (elbow, wrist) = (f.at(Bone::LowerArmL), f.at(Bone::HandL));
        let (from, dir) = (f.pose.tool.pos, f.pose.tool.rot * Vec3::NEG_Z);
        // Closest the line of the tool comes to the forearm and hand.
        let miss = (0..=20)
            .map(|k| elbow.lerp(wrist, k as f32 / 16.0) - from)
            .map(|d| d.reject_from(dir).length())
            .fold(f32::MAX, f32::min);
        assert!(miss < 0.09, "{what}: tool misses the arm by {miss:.2} m");
    });
}

#[test]
fn the_slate_faces_its_reader() {
    holding(ToolPose::None, true, |f, _, what| {
        let head = f.pose.rot[Bone::Head as usize];
        let eye = f.at(Bone::Head) + head * Vec3::new(0.0, 0.06, -0.08);
        // Middle of the open screen.
        let to = f.pose.slate.pos + f.pose.slate.rot * Vec3::Y * 0.08 - eye;
        let off = to.angle_between(head * Vec3::NEG_Z);
        assert!(
            off < 0.7,
            "{what}: screen is {off:.2} rad off the middle of the view"
        );
        // The open screen leans back on its hinge.
        let faces = f.pose.slate.rot * Quat::from_rotation_x(-0.21) * Vec3::Z;
        let turned = faces.angle_between(-to);
        assert!(
            turned < 0.8,
            "{what}: screen is turned {turned:.2} rad away"
        );
    });
}

#[test]
fn taking_out_and_raising_things_is_smooth() {
    use ToolPose::*;
    let kinds = [
        (None, false),
        (Low, false),
        (Aim, false),
        (Patch, false),
        (None, true),
        (Low, true),
    ];
    let mut faults = Faults::default();
    for (name, rig) in &rigs() {
        for a in kinds {
            for b in kinds {
                let frames = play(rig, 2.5, &floor, |t| {
                    let (tool, reading) = if t < 1.3 { a } else { b };
                    AnimInput {
                        tool,
                        reading,
                        ..walking(1.2, 0.0, Stance::Stand)(t)
                    }
                });
                let pop = worst_pop(&frames[60..]);
                faults.check(pop.0 < 0.06, || {
                    let joint = super::BONES[pop.1].1;
                    format!(
                        "{name}, {a:?} to {b:?}: joint {joint} jumps {:.3} m in frame {}",
                        pop.0, pop.2
                    )
                });
            }
        }
    }
    faults.done();
}

const RIFLE: super::Gun = super::Gun {
    left: Vec3::new(0.0, 0.062, -0.32),
    eye: Vec3::new(0.0, 0.137, 0.15),
    raised: 1.0,
    aimed: 1.0, loading: None, work: None,
};
const PISTOL: super::Gun = super::Gun {
    left: Vec3::new(-0.012, -0.014, -0.012),
    eye: Vec3::new(0.0, 0.078, 0.5),
    raised: 1.0,
    aimed: 1.0, loading: None, work: None,
};

#[test]
fn sights_meet_the_eyes_of_every_face() {
    let (_, rig) = &rigs()[0];
    let eye = Vec3::new(0.0, 0.035, -0.09);
    let mut a = super::Animator::new(rig.clone());
    a.set_eye(eye);
    let input = AnimInput { gun: Some(super::Gun { raised: 1.0, aimed: 1.0, ..PISTOL }), ..walking(1.0, 0.0, Stance::Stand)(0.0) };
    let still = AnimInput { vel: glam::DVec3::ZERO, ..input };
    let pose = (0..120).map(|_| a.update(&still, &floor, 1.0 / 60.0)).last().unwrap();
    let head = pose.rot[Bone::Head as usize];
    let at = pose.tool.pos + pose.tool.rot * PISTOL.eye;
    let off = (head.inverse() * (at - pose.pos[Bone::Head as usize]) - eye).truncate().length();
    assert!(off < 0.006, "sights {off:.3} m off the eye");
}

#[test]
fn whoever_loads_a_gun_looks_at_it_and_the_gun_stays_where_it_was() {
    let (_, rig) = &rigs()[0];
    let pose = |look: f32| {
        let hand = super::Grip { pos: Vec3::new(0.0, -0.1, -0.1), fingers: Vec3::NEG_Z, palm: Vec3::X };
        let loading = super::Loading { turn: Quat::IDENTITY, shift: Vec3::ZERO, hand, away: 1.0, belt: 0.5, grasp: super::Grasp::Wrap, look };
        let frames = play(rig, 1.5, &floor, |t| AnimInput { gun: Some(super::Gun { aimed: 0.0, loading: Some(loading), ..RIFLE }), ..walking(1.0, 0.0, Stance::Stand)(t) });
        frames.last().unwrap().pose.clone()
    };
    let (up, down) = (pose(0.0), pose(1.0));
    let way = |p: &super::Posed| (p.rot[Bone::Head as usize] * Vec3::NEG_Z).y;
    assert!(way(&down) < way(&up) - 0.3, "{} to {}", way(&up), way(&down));
    assert!(up.tool.pos.distance(down.tool.pos) < 1e-4);
}

#[test]
fn guns_stay_in_both_hands_and_the_sights_meet_the_eye() {
    let mut faults = Faults::default();
    for (name, rig) in &rigs() {
        for (kind, gun) in [("rifle", RIFLE), ("pistol", PISTOL)] {
            for (raised, aimed) in [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)] {
                for stance in [Stance::Stand, Stance::Crouch] {
                    for (yaw, pitch) in [(0.0, 0.0), (0.5, 0.4), (-0.5, -0.5), (0.0, -0.9)] {
                        let what = format!(
                            "{name}, {kind} {raised} {aimed}, {stance:?}, looking {yaw} {pitch}"
                        );
                        let frames = play(rig, 1.5, &floor, |t| AnimInput {
                            gun: Some(super::Gun {
                                raised,
                                aimed,
                                ..gun
                            }),
                            look_yaw: yaw,
                            look_pitch: pitch,
                            ..walking(1.0, 0.0, stance)(t)
                        });
                        for f in &frames[70..] {
                            let mount = f.pose.tool;
                            let at = |v: Vec3| mount.pos + mount.rot * v;
                            let palm = f.at(Bone::HandL).lerp(f.at(Bone::Middle1L), 0.75);
                            // Short arms may hold a long gun further back.
                            let off = mount.rot.inverse() * (palm - at(gun.left));
                            let gap = off.truncate().length().max(off.z.abs() - 0.05);
                            faults.check(gap < 0.09, || {
                                format!("{what}: left hand {gap:.4} m off the gun")
                            });
                            if aimed < 1.0 {
                                continue;
                            }
                            let head = f.pose.rot[Bone::Head as usize];
                            let scale = rig.at(Bone::ThighL).y / 0.93;
                            // The right eye behind a long gun, whose stock the head is tipped over to.
                            let long = kind == "rifle";
                            let side = if long { 0.032 } else { 0.0 };
                            let eye =
                                f.at(Bone::Head) + head * Vec3::new(side, 0.06, -0.08) * scale;
                            let head = head * Quat::from_rotation_z(if long { 0.22 } else { 0.0 });
                            // Sideways and up and down matter; nearer or further hardly does.
                            let off = (head.inverse() * (at(gun.eye) - eye)).truncate().length();
                            faults.check(off < 0.012, || {
                                format!("{what}: sights {off:.3} m off the eye")
                            });
                            let line = (mount.rot * Vec3::NEG_Z).angle_between(head * Vec3::NEG_Z);
                            faults.check(line < 0.03, || {
                                format!("{what}: barrel {line:.3} rad off the view")
                            });
                        }
                    }
                }
            }
        }
    }
    faults.done();
}

#[test]
fn raising_a_gun_is_smooth_and_leaves_the_feet_alone() {
    let mut faults = Faults::default();
    let kinds = [None, Some((0.0, 0.0)), Some((1.0, 0.0)), Some((1.0, 1.0))];
    for (name, rig) in &rigs() {
        for gun in [RIFLE, PISTOL] {
            for a in kinds {
                for b in kinds {
                    let hold = |k: Option<(f32, f32)>| {
                        k.map(|(raised, aimed)| super::Gun {
                            raised,
                            aimed,
                            ..gun
                        })
                    };
                    let path = |t: f64| AnimInput {
                        gun: hold(if t < 1.3 { a } else { b }),
                        ..walking(1.2, 0.0, Stance::Stand)(t)
                    };
                    let frames = play(rig, 2.3, &floor, path);
                    let pop = worst_pop(&frames[60..]);
                    faults.check(pop.0 < 0.07, || {
                        format!(
                            "{name}, {a:?} to {b:?}: joint {} jumps {:.3} m in frame {}",
                            super::BONES[pop.1].1,
                            pop.0,
                            pop.2
                        )
                    });
                    let bare = play(rig, 2.3, &floor, walking(1.2, 0.0, Stance::Stand));
                    for (f, g) in frames.iter().zip(&bare) {
                        faults.check(f.at(Bone::FootL).distance(g.at(Bone::FootL)) < 0.02, || {
                            format!("{name}: a gun moves the feet")
                        });
                    }
                }
            }
        }
    }
    faults.done();
}

/// Down at one second, up again at three. Whoever falls skids to a stop, and stays there.
fn knocked(state: super::Down, stance: Stance, speed: f64) -> impl Fn(f64) -> AnimInput {
    const SKID: f64 = 0.4;
    move |t| {
        let base = walking(speed, 0.0, stance);
        let u = ((t - 1.0) / SKID).clamp(0.0, 1.0);
        let still = base(t.min(1.0));
        AnimInput {
            down: if (1.0..3.0).contains(&t) {
                state
            } else {
                super::Down::Up
            },
            pos: still.pos + still.vel * SKID * (u - u * u * 0.5),
            vel: still.vel * (1.0 - u),
            ..still
        }
    }
}

#[test]
fn people_fall_lie_on_the_floor_and_get_up() {
    use super::Down::*;
    let mut faults = Faults::default();
    for (name, rig) in &rigs() {
        let size = rig.at(Bone::ThighL).y / 0.93;
        for state in [Alive, Pressing, Still] {
            for (stance, speed) in [
                (Stance::Stand, 0.0),
                (Stance::Stand, 1.4),
                (Stance::Stand, 4.5),
                (Stance::Crouch, 0.8),
            ] {
                let what = format!("{name}, {state:?} from {stance:?} at {speed} m/s");
                let frames = play(rig, 6.0, &floor, knocked(state, stance, speed));
                sane(&frames, rig, &what);
                let pop = worst_pop(&frames[50..]);
                // A running leg is stopped short, and that is sudden.
                faults.check(pop.0 < 0.08 + 0.012 * speed, || {
                    format!(
                        "{what}: joint {} jumps {:.3} m in frame {}",
                        super::BONES[pop.1].1,
                        pop.0,
                        pop.2 + 50
                    )
                });
                for (n, f) in frames.iter().enumerate().skip(60) {
                    for (b, p) in f.pose.pos.iter().enumerate().skip(1) {
                        faults.check(p.y > -0.02, || {
                            format!(
                                "{what}: {} is {:.3} m under the floor in frame {n}",
                                super::BONES[b].1,
                                p.y
                            )
                        });
                    }
                }
                for f in &frames[135..175] {
                    let head = f.at(Bone::Head).y;
                    faults.check(
                        head < 0.42 * size && f.at(Bone::Pelvis).y < 0.3 * size,
                        || format!("{what}: not lying down, head at {head:.2} m"),
                    );
                    if state == Pressing {
                        let gap = f.at(Bone::HandR).distance(f.at(Bone::Spine2));
                        faults.check(gap < 0.3 * size, || {
                            format!("{what}: hand {gap:.2} m from the wound")
                        });
                    }
                }
                if state == Still {
                    let moved = frames[175]
                        .at(Bone::Spine3)
                        .distance(frames[150].at(Bone::Spine3));
                    faults.check(moved < 1e-3, || format!("{what}: still moving"));
                }
                let end = frames.last().unwrap().at(Bone::Head).y;
                let fresh = play(rig, 3.0, &floor, walking(0.0, 0.0, stance))
                    .last()
                    .unwrap()
                    .at(Bone::Head)
                    .y;
                faults.check((end - fresh).abs() < 0.03, || {
                    format!("{what}: head ends at {end:.2} m, not {fresh:.2}")
                });
            }
        }
    }
    faults.done();
}

#[test]
fn getting_up_is_not_the_fall_played_backwards() {
    let rig = &rigs()[0].1;
    let frames = play(
        rig,
        6.0,
        &floor,
        knocked(super::Down::Alive, Stance::Stand, 0.0),
    );
    // Compare the two moves where the head passes the same height.
    let head = |f: &Frame| f.at(Bone::Head).y;
    let at = |r: std::ops::Range<usize>, y: f32| {
        frames[r]
            .iter()
            .min_by(|a, b| (head(a) - y).abs().total_cmp(&(head(b) - y).abs()))
            .unwrap()
    };
    let apart = [0.9, 1.05, 1.2].map(|y| {
        let (a, b) = (at(60..120, y), at(180..300, y));
        [Bone::HandL, Bone::HandR, Bone::Pelvis, Bone::Head]
            .iter()
            .map(|j| a.at(*j).distance(b.at(*j)))
            .fold(0.0, f32::max)
    });
    assert!(apart.iter().all(|d| *d > 0.12), "{apart:?}");
}

#[test]
fn knocked_down_again_while_getting_up_is_smooth() {
    let mut faults = Faults::default();
    for (name, rig) in &rigs() {
        for again in [3.1, 3.5, 4.0, 4.6, 5.0] {
            let frames = play(rig, 7.0, &floor, |t| AnimInput {
                down: if (1.0..3.0).contains(&t) || t > again {
                    super::Down::Alive
                } else {
                    super::Down::Up
                },
                ..standing()
            });
            let pop = worst_pop(&frames[50..]);
            faults.check(pop.0 < 0.09, || {
                format!(
                    "{name}, again at {again}: joint {} jumps {:.3} m in frame {}",
                    super::BONES[pop.1].1,
                    pop.0,
                    pop.2 + 50
                )
            });
            faults.check(frames.last().unwrap().at(Bone::Head).y < 0.45, || {
                format!("{name}: not down again")
            });
        }
    }
    faults.done();
}

#[test]
fn a_limp_favours_the_good_leg_without_sliding() {
    let mut faults = Faults::default();
    for (name, rig) in &rigs() {
        for bad in 0..2 {
            for speed in [0.6, 1.2, 2.0] {
                let what = format!("{name}, bad leg {bad}, {speed} m/s");
                let mut hurt = super::Hurt::default();
                hurt.legs[bad] = 1.0;
                hurt.arms[bad] = 1.0;
                let frames = play(rig, 6.0, &floor, |t| AnimInput {
                    hurt,
                    ..walking(speed, 0.0, Stance::Stand)(t)
                });
                let steady = &frames[120..];
                sane(steady, rig, &what);
                let mut down = [0; 2];
                for w in steady.windows(2) {
                    for (foot, down) in down.iter_mut().enumerate() {
                        let (a, b) = (w[0].sole(rig, foot), w[1].sole(rig, foot));
                        if (0..2).any(|k| a[k].y < 0.003 && b[k].y < 0.003) {
                            *down += 1;
                        }
                        for k in 0..2 {
                            if a[k].y < 0.003 && b[k].y < 0.003 {
                                let slide = (b[k] - a[k]).reject_from(DVec3::Y).length() / DT;
                                faults.check(slide < 0.05 + 0.02 * speed, || {
                                    format!("{what}: slides at {slide:.2} m/s")
                                });
                            }
                        }
                    }
                }
                faults.check((down[bad] as f32) < 0.93 * down[1 - bad] as f32, || {
                    format!("{what}: no limp, {down:?} frames down")
                });
                let pop = worst_pop(steady);
                faults.check(pop.0 < 0.045 + 0.015 * speed, || {
                    format!(
                        "{what}: joint {} jumps {:.3} m",
                        super::BONES[pop.1].1,
                        pop.0
                    )
                });
            }
        }
    }
    faults.done();
}

/// Anything at any moment, with frames of any length, must still give whole rotations: Godot stops
/// the game over one that is not.
#[test]
fn no_mixture_of_poses_breaks_the_numbers() {
    let mut seed = 7u32;
    let mut roll = move || {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        seed as f32 / u32::MAX as f32
    };
    let mut faults = Faults::default();
    for (name, rig) in &rigs() {
        for run in 0..40 {
            let mut a = Animator::new(rig.clone());
            let mut input = standing();
            // Uneven, now and then missing or as steep as a wall.
            let ground = |from: DVec3, reach: DVec3| {
                let (x, z) = (from.x * 1.7, from.z * 2.3);
                let y = from.y + reach.y * (0.5 + 0.4 * (x.sin() * z.cos()));
                let n = DVec3::new(x.cos() * 2.0, (x + z).sin().abs() + 0.01, z.sin() * 2.0);
                ((x * 3.0).sin() > -0.7).then_some((DVec3::new(from.x, y, from.z), n.normalize()))
            };
            for n in 0..250 {
                let dt = [1.0 / 60.0, 1e-5, 0.1, 3.0 * roll()][(roll() * 4.0) as usize % 4];
                if roll() < 0.2 {
                    input.stance = [
                        Stance::Stand,
                        Stance::Crouch,
                        Stance::Fall,
                        Stance::Swim,
                        Stance::Float,
                        Stance::Seated,
                        Stance::Climb,
                    ][(roll() * 7.0) as usize % 7];
                }
                if roll() < 0.2 {
                    use super::Down::*;
                    input.down = [Up, Alive, Pressing, Still][(roll() * 4.0) as usize % 4];
                }
                if roll() < 0.2 {
                    let gun = if roll() < 0.5 { RIFLE } else { PISTOL };
                    input.gun = (roll() < 0.6).then_some(super::Gun {
                        raised: roll(),
                        aimed: roll(),
                        ..gun
                    });
                }
                if roll() < 0.2 {
                    input.hurt.legs = [roll(), roll()];
                    input.hurt.arms = [roll().round(), roll()];
                }
                if roll() < 0.2 {
                    let speed = 6.0 * roll() * roll().round();
                    input.vel =
                        (DQuat::from_rotation_y(roll() as f64 * 6.3) * DVec3::NEG_Z) * speed as f64;
                    input.tool = [
                        ToolPose::None,
                        ToolPose::Low,
                        ToolPose::Aim,
                        ToolPose::Patch,
                    ][(roll() * 4.0) as usize % 4];
                    input.reading = roll() < 0.3;
                    (input.look_yaw, input.look_pitch) = (3.0 * roll() - 1.5, 3.0 * roll() - 1.5);
                    let grip = |r: f32| Grip {
                        pos: Vec3::new(r - 0.5, 0.3 + r, -0.4 * r),
                        fingers: Vec3::NEG_Z,
                        palm: Vec3::NEG_Y,
                    };
                    input.left_hand = (roll() < 0.3).then(|| grip(0.3));
                    input.right_hand = (roll() < 0.3).then(|| grip(0.8));
                    input.ladder = (roll() < 0.5).then_some(LADDER);
                    input.floor_vel = DVec3::X * (roll().round() * 3.0) as f64;
                    if roll() < 0.3 {
                        let turn = [0; 3].map(|_| roll() as f64 * 6.3);
                        input.rot =
                            DQuat::from_euler(glam::EulerRot::XYZ, turn[0], turn[1], turn[2]);
                    }
                    if roll() < 0.1 {
                        a.rebase(DQuat::from_rotation_x(roll() as f64 * 6.3), DVec3::X * 50.0);
                    }
                    if roll() < 0.3 {
                        input.rot = DQuat::from_rotation_y(roll() as f64 * 6.3);
                    }
                }
                input.pos += input.vel * dt as f64;
                let pose = a.update(&input, &ground, dt);
                let bad = pose
                    .rot
                    .iter()
                    .position(|q| !q.is_finite() || (q.length_squared() - 1.0).abs() > 1e-4);
                let what = || {
                    format!(
                        "run {run} frame {n}, dt {dt}, {:?}, {:?}",
                        input.stance, input.down
                    )
                };
                faults.check(bad.is_none(), || {
                    let b = bad.unwrap();
                    format!(
                        "{name}, {}: {} is {:?}",
                        what(),
                        super::BONES[b].1,
                        pose.rot[b]
                    )
                });
                for m in [&pose.tool, &pose.slate] {
                    faults.check(
                        m.pos.is_finite() && (m.rot.length_squared() - 1.0).abs() < 1e-4,
                        || format!("{name}, {}: a mount is {:?}", what(), m.rot),
                    );
                }
                faults.check(pose.pos.iter().all(|p| p.is_finite()), || {
                    format!("{name}, {}: a joint is nowhere", what())
                });
                if bad.is_some() {
                    break;
                }
            }
        }
    }
    faults.done();
}

/// Every body in thin clothes, and in a suit that is a good deal thicker.
fn dressed() -> Vec<(String, Rig)> {
    let mut out = vec![];
    for (name, rig) in rigs() {
        let mut suit = rig.clone();
        for part in super::Part::ALL {
            let points: Vec<Vec3> = rig.shells.outline(&rig, part, 1.2);
            suit.shells.measure(&rig, part, &points);
        }
        out.push((name.to_string(), rig));
        out.push((format!("{name} in a suit"), suit.on_soles(0.022)));
    }
    out
}

/// Tips and joints of the fingers and thumb of one hand, and the wrist.
fn hand_points(rig: &Rig, f: &Frame, i: usize) -> Vec<Vec3> {
    let first = Bone::Thumb1L as usize + 15 * i;
    let mut p = vec![f.at([Bone::HandL, Bone::HandR][i])];
    for k in 0..5 {
        let j = |n: usize| f.pose.pos[first + 3 * k + n];
        let last = first + 3 * k + 2;
        let tip = f.pose.rot[last] * (rig.rest[last] - rig.rest[last - 1]) * 0.9;
        p.extend([j(0), j(1), j(2), j(2) + tip]);
    }
    p
}

/// How far a point is from the nearest of the trunk and thighs; negative inside.
fn off_body(rig: &Rig, f: &Frame, p: Vec3) -> f32 {
    let s = &rig.shells;
    [&s.trunk, &s.thighs[0], &s.thighs[1]]
        .map(|shell| shell.near(rig, &f.pose.rot, &f.pose.pos, p).gap)
        .into_iter()
        .fold(f32::MAX, f32::min)
}

#[test]
fn free_hands_stay_out_of_the_body() {
    let mut faults = Faults::default();
    for (name, rig) in dressed() {
        for (speed, deg, stance) in gaits() {
            // Once under way: smoothness comes first in the first strides of a sprint from nothing.
            let frames = play(&rig, 4.0, &floor, walking(speed, deg, stance));
            for (n, f) in frames.iter().enumerate().skip(110) {
                for i in 0..2 {
                    let gap = hand_points(&rig, f, i)
                        .into_iter()
                        .map(|p| off_body(&rig, f, p))
                        .fold(f32::MAX, f32::min);
                    faults.check(gap > 0.0, || {
                        format!("{name}, {speed} m/s at {deg}, {stance:?}: hand {i} is {gap:.3} m in the body in frame {n}")
                    });
                }
            }
        }
    }
    faults.done();
}

#[test]
fn seated_hands_lie_on_the_thighs() {
    let mut faults = Faults::default();
    for (name, rig) in dressed() {
        let size = rig.at(Bone::ThighL).y / 0.93;
        for seat in [0.36, 0.45, 0.55] {
            let frames = play(&rig, 1.5, &floor, |t| AnimInput {
                stance: Stance::Seated,
                seat_height: seat * size,
                look_yaw: (t * 2.0).sin() as f32,
                ..standing()
            });
            for f in &frames[40..] {
                for i in 0..2 {
                    let thigh = &rig.shells.thighs[i];
                    let gaps: Vec<f32> = hand_points(&rig, f, i)
                        .into_iter()
                        .map(|p| thigh.near(&rig, &f.pose.rot, &f.pose.pos, p).gap)
                        .collect();
                    let least = gaps.iter().copied().fold(f32::MAX, f32::min);
                    faults.check(least > 0.0, || {
                        let at = gaps.iter().position(|g| *g == least).unwrap();
                        format!("{name}, seat {seat}: point {at} of hand {i} is {least:.3} m in the thigh")
                    });
                    // Index to little finger: the tips touch.
                    for tip in [8, 12, 16, 20] {
                        faults.check(gaps[tip] < 0.03, || {
                            format!("{name}, seat {seat}: a finger hovers {:.3} m up", gaps[tip])
                        });
                    }
                }
            }
        }
    }
    faults.done();
}

#[test]
fn idle_fingers_are_a_little_bent_and_side_by_side() {
    for (name, rig) in rigs() {
        let frames = play(&rig, 2.0, &floor, walking(1.4, 0.0, Stance::Stand));
        for f in &frames[60..] {
            for i in 0..2 {
                let at = |k: usize| f.pose.pos[Bone::Thumb1L as usize + 15 * i + k];
                let way = |k: usize| (at(k + 1) - at(k)).normalize();
                for finger in 1..5 {
                    let bend = way(3 * finger).angle_between(way(3 * finger + 1));
                    assert!((0.25..1.3).contains(&bend), "{name}: finger bent {bend:.2}");
                }
                let fan = way(3).angle_between(way(12));
                assert!(fan < 0.45, "{name}: fingers spread {fan:.2} rad");
                let thumb = way(1).angle_between(way(3));
                assert!(thumb < 0.9, "{name}: thumb sticks out {thumb:.2} rad");
            }
        }
    }
}

#[test]
fn the_folded_slate_lies_along_the_arm_and_clear_of_the_body() {
    let mut faults = Faults::default();
    for (name, rig) in dressed() {
        // The lid is as long as a small person's whole forearm.
        if name.starts_with("short") {
            continue;
        }
        let mut poses = vec![(
            "sitting",
            play(&rig, 1.5, &floor, |_| AnimInput {
                stance: Stance::Seated,
                ..standing()
            }),
        )];
        for (what, speed) in [("standing", 0.0), ("walking", 1.4)] {
            poses.push((
                what,
                play(&rig, 2.0, &floor, walking(speed, 0.0, Stance::Stand)),
            ));
        }
        for (what, frames) in poses {
            for f in &frames[60..] {
                let m = f.pose.slate;
                let along = (f.at(Bone::HandL) - f.at(Bone::LowerArmL)).normalize();
                let off = along.angle_between(m.rot * Vec3::X);
                faults.check(off < 0.3, || {
                    format!("{name}, {what}: slate {off:.2} rad off the arm")
                });
                for x in [-0.12, 0.0, 0.12] {
                    for z in [0.0, 0.08, 0.17] {
                        let gap = off_body(&rig, f, m.pos + m.rot * Vec3::new(x, 0.0, z));
                        faults.check(gap > -0.01, || {
                            format!("{name}, {what}: slate is {gap:.3} m in the body")
                        });
                    }
                }
            }
        }
    }
    faults.done();
}

/// How far a runner's elbows go into a box on the back, `half` wide to each side, and the worst jump between frames.
fn elbow_in_pack(rig: &Rig, told: f32, half: f32) -> (f32, f64) {
    let mut a = Animator::new(rig.clone());
    a.set_pack(told);
    let path = walking(5.5, 0.0, Stance::Stand);
    let frames: Vec<Frame> = (0..(4.0 / DT) as usize)
        .map(|i| {
            let input = path(i as f64 * DT);
            let pose = a.update(&input, &floor, DT as f32);
            Frame { pose, input }
        })
        .collect();
    let chest = Bone::Spine3;
    let deep = frames[110..]
        .iter()
        .flat_map(|f| {
            [Bone::LowerArmL, Bone::LowerArmR]
                .map(|b| f.turn(chest).inverse() * (f.at(b) - f.at(chest)))
        })
        // Packs begin 9 cm behind the joint, and a sleeve is 5 cm thick from bone to cloth.
        .map(|p| (half + 0.05 - p.x.abs()).min(p.z + 0.05 - 0.09))
        .fold(f32::MIN, f32::max);
    (deep, worst_pop(&frames[110..]).0)
}

#[test]
fn a_runners_elbows_go_round_a_wide_pack() {
    let mut faults = Faults::default();
    for (name, rig) in rigs() {
        let (before, pop) = elbow_in_pack(&rig, 0.0, 0.25);
        let (deep, wide_pop) = elbow_in_pack(&rig, 0.25, 0.25);
        println!("{name}: {before:.3} m in, now {deep:.3}; {pop:.4} {wide_pop:.4}");
        faults.check(deep < 0.015, || {
            format!("{name}: an elbow is {deep:.3} m in a wide pack")
        });
        faults.check(
            elbow_in_pack(&rig, 0.12, 0.12) == elbow_in_pack(&rig, 0.0, 0.12),
            || format!("{name}: a narrow pack changes the run"),
        );
        faults.check(wide_pop < pop * 1.2, || {
            format!("{name}: jerky, {wide_pop:.4} m against {pop:.4}")
        });
    }
    faults.done();
}

fn busy(doing: super::Doing, seed: u32) -> AnimInput {
    AnimInput {
        manner: super::Manner { seed, doing, calm: 0.0 },
        ..standing()
    }
}

/// How far a joint gets from where it is on average, metres.
fn roams(frames: &[Frame], b: Bone) -> f32 {
    let middle = frames.iter().map(|f| f.at(b)).sum::<Vec3>() / frames.len() as f32;
    frames.iter().map(|f| f.at(b).distance(middle)).fold(0.0, f32::max)
}

#[test]
fn nobody_who_stands_is_frozen_slides_or_puts_a_hand_in_their_body() {
    let mut faults = Faults::default();
    for (name, rig) in dressed() {
        for doing in super::Doing::ALL {
            for seed in [3, 77] {
                let what = format!("{name}, {doing:?} {seed}");
                let frames = play(&rig, 16.0, &floor, |_| busy(doing, seed));
                sane(&frames, &rig, &what);
                faults.check(frames[90..].iter().all(|f| f.pose.footfalls.is_empty()), || format!("{what}: steps are heard from somebody who stands"));
                let pop = worst_pop(&frames[30..]);
                // A foot that is put down somewhere else is the quickest thing they do.
                let leg = super::BONES[pop.1].1.starts_with("calf") || super::BONES[pop.1].1.starts_with("ball") || super::BONES[pop.1].1.starts_with("foot");
                faults.check(pop.0 < if leg { 0.033 } else { 0.02 }, || {
                    format!("{what}: joint {} jumps {:.3} m in frame {}", super::BONES[pop.1].1, pop.0, pop.2)
                });
                for (k, part) in frames.chunks(480).enumerate() {
                    let far = roams(part, Bone::Head);
                    faults.check(far > 0.004, || format!("{what}: the head moves {far:.4} m in 8 seconds, part {k}"));
                }
                for (n, w) in frames.windows(2).enumerate() {
                    for foot in 0..2 {
                        let (a, b) = (w[0].sole(&rig, foot), w[1].sole(&rig, foot));
                        // Flat on the floor: a foot that steps is off it at one end.
                        if a.iter().chain(&b).all(|p| p.y < 0.002) {
                            let slide = (b[0] - a[0]).reject_from(DVec3::Y).length() / DT;
                            faults.check(slide < 0.05, || format!("{what}: foot {foot} slides at {slide:.2} m/s in frame {n}"));
                        }
                    }
                }
                for (n, f) in frames.iter().enumerate().skip(60).step_by(6) {
                    for i in 0..2 {
                        let gap = hand_points(&rig, f, i).into_iter().map(|p| off_body(&rig, f, p)).fold(f32::MAX, f32::min);
                        // On the way from one place to another they may brush the cloth.
                        let moving = [f, &frames[n - 12]].map(|f| f.at([Bone::HandL, Bone::HandR][i]));
                        let least = if moving[0].distance(moving[1]) > 0.02 { -0.032 } else { -0.015 };
                        faults.check(gap > least, || format!("{what}, {:?}: hand {i} is {gap:.3} m in the body in frame {n}", arms(doing, seed, n)));
                    }
                }
            }
        }
    }
    faults.done();
}

#[test]
fn what_people_do_changes_without_a_jump() {
    let mut faults = Faults::default();
    let rig = &rigs()[0].1;
    for a in super::Doing::ALL {
        for b in super::Doing::ALL {
            // And off for a walk in the middle of it.
            let frames = play(rig, 7.0, &floor, |t| {
                let doing = if t < 2.3 { a } else { b };
                let walk = walking(1.2, 0.0, Stance::Stand)((t - 4.5).max(0.0));
                AnimInput {
                    vel: if t < 4.5 { DVec3::ZERO } else { walk.vel },
                    manner: busy(doing, 5).manner,
                    ..walk
                }
            });
            let pop = worst_pop(&frames[2..260]);
            faults.check(pop.0 < 0.024, || format!("{a:?} to {b:?}: joint {} jumps {:.3} m in frame {}", super::BONES[pop.1].1, pop.0, pop.2));
            let pop = worst_pop(&frames[260..]);
            faults.check(pop.0 < 0.06, || format!("{a:?} to {b:?}, then off: joint {} jumps {:.3} m in frame {}", super::BONES[pop.1].1, pop.0, pop.2));
        }
    }
    faults.done();
}

#[test]
fn two_people_never_move_together() {
    let rig = &rigs()[0].1;
    for doing in super::Doing::ALL {
        let [a, b] = [1, 2].map(|seed| play(rig, 20.0, &floor, |_| busy(doing, seed)));
        let apart = a.iter().zip(&b).filter(|(a, b)| a.at(Bone::Head).distance(b.at(Bone::Head)) > 0.005).count();
        assert!(apart > a.len() / 3, "{doing:?}: the same for {} of {} frames", a.len() - apart, a.len());
    }
}

#[test]
fn the_player_who_looks_through_the_eyes_stands_steady() {
    let rig = &rigs()[0].1;
    let frames = play(rig, 30.0, &floor, |_| AnimInput {
        manner: super::Manner { seed: 9, calm: 1.0, ..Default::default() },
        ..standing()
    });
    let far = roams(&frames[120..], Bone::Head);
    assert!(far < 0.02, "the eyes wander {far:.3} m");
}

#[test]
fn a_runner_is_highest_in_the_air() {
    let rig = &rigs()[0].1;
    let frames = play(rig, 5.0, &floor, walking(5.0, 0.0, Stance::Stand));
    let (mut air, mut ground) = (vec![], vec![]);
    for f in &frames[120..] {
        let up = [0, 1].map(|i| f.sole(rig, i).iter().map(|p| p.y).fold(f64::MAX, f64::min) > 0.01);
        if up == [true; 2] { &mut air } else { &mut ground }.push(f.at(Bone::Pelvis).y);
    }
    assert!(air.len() > 10, "never in the air");
    let mean = |v: &[f32]| v.iter().sum::<f32>() / v.len() as f32;
    let lowest = ground.iter().copied().fold(f32::MAX, f32::min);
    assert!(mean(&air) > lowest + 0.02 && mean(&air) > mean(&ground), "{:.3} in the air, {lowest:.3} at the lowest, {:.3} on the ground", mean(&air), mean(&ground));
}

/// What the arms are at, for the messages.
fn arms(doing: super::Doing, seed: u32, frame: usize) -> String {
    let m = busy(doing, seed).manner;
    let mut it = super::manner::Idle::new(&m);
    (0..frame).for_each(|_| it.step(&m, true, true, 0.0, DT as f32));
    format!("{:?}", it.arms)
}

/// People who do one thing after another at random, moved by the game's own mover and drawn as the game draws
/// them: each tick of the server is two frames, and steps up are smoothed.
mod live {
    use super::*;
    use crate::testworld::{Gravity, TestWorld, Water};
    use crate::{Collision, FootInput, FootState};
    use tl_core::{FrameId, TICK_DT};

    pub struct Seen {
        pub what: String,
        /// What changed last, and how many frames ago.
        pub last: String,
        pub since: usize,
        pub frame: Frame,
    }

    struct Dice(u32);
    impl Dice {
        fn roll(&mut self) -> f64 {
            self.0 ^= self.0 << 13;
            self.0 ^= self.0 >> 17;
            self.0 ^= self.0 << 5;
            f64::from(self.0) / f64::from(u32::MAX)
        }
        fn one<T: Copy>(&mut self, of: &[T]) -> T {
            of[((self.roll() * of.len() as f64) as usize).min(of.len() - 1)]
        }
    }

    pub fn world(kind: &str) -> TestWorld {
        let mut w = TestWorld::flat();
        match kind {
            "land" => {
                w.stairs(DVec3::new(0.0, 0.0, -6.0), 8, 0.18, 0.28, 3.0);
                w.ramp(DVec3::new(6.0, 0.0, -4.0), 0.35, 8.0, 3.0);
                w.block(DVec3::new(-6.0, 0.3, -4.0), DVec3::new(1.5, 0.3, 1.5));
                w.block(DVec3::new(-6.0, 0.8, 4.0), DVec3::new(1.5, 0.8, 1.5));
                w.room(DVec3::new(0.0, 5.0, 0.0), DVec3::new(12.0, 5.0, 12.0));
            }
            "water" => {
                w.room(DVec3::new(0.0, 5.0, 0.0), DVec3::new(12.0, 5.0, 12.0));
                w.ramp(DVec3::new(0.0, 0.0, 5.0), 0.35, 14.0, 24.0);
                w.water.push(Water { centre: DVec3::new(0.0, 1.5, 0.0), half: DVec3::new(12.0, 1.5, 12.0), rot: DQuat::IDENTITY, flow: DVec3::ZERO });
            }
            "hills" => {
                // Slabs tipped every way, half in the ground, at the weight of a small moon.
                w.room(DVec3::new(0.0, 5.0, 0.0), DVec3::new(12.0, 5.0, 12.0));
                for k in 0..90 {
                    let k = f64::from(k);
                    let at = DVec3::new((k * 7.31) % 22.0 - 11.0, -0.35 - 0.1 * (k * 0.7).sin(), (k * 4.17) % 22.0 - 11.0);
                    let tip = DQuat::from_rotation_y(k * 2.4) * DQuat::from_rotation_x(0.12 + 0.4 * ((k * 0.37) % 1.0));
                    w.turned_block(at, DVec3::new(2.2, 0.5, 2.2), tip);
                }
                w.gravity = Gravity::Uniform(DVec3::NEG_Y * 3.0);
            }
            _ => {
                w.room(DVec3::new(0.0, 5.0, 0.0), DVec3::new(8.0, 5.0, 8.0));
                w.gravity = Gravity::None;
            }
        }
        w
    }

    /// `hands`: also use tools, guns, the slate and crates. One thing changes at a time.
    pub fn play(rig: &Rig, kind: &str, seed: u32, seconds: f64, hands: bool) -> Vec<Seen> {
        let w = world(kind);
        let start = DVec3::new(0.0, 0.01, 9.0).min(DVec3::splat(7.0));
        let mut s = FootState::new(FrameId::System, start, DVec3::Y, 0.0);
        let mut dice = Dice(seed * 7919 + 13);
        let mut i = FootInput::default();
        let mut a = Animator::new(rig.clone());
        let (mut next, mut lag) = (1.0, super::super::Lag::default());
        let (mut last, mut since) = ("start".to_string(), 0);
        let mut more = standing();
        let mut pitch = 0.0;
        let (mut turn, mut doing) = (0.0, "stands".to_string());
        let ground = |from: DVec3, reach: DVec3| w.ray(from, reach).map(|h| (h.point, h.normal));
        let mut out = vec![];
        let ticks = (seconds / TICK_DT) as usize;
        for n in 0..ticks {
            next -= TICK_DT;
            if next < 0.0 {
                next = dice.one(&[0.15, 0.4, 0.9, 1.6]);
                let (was, now);
                was = doing.clone();
                i.jump = false;
                match (dice.roll() * if hands { 8.0 } else { 5.0 }) as usize {
                    0 | 1 => {
                        let k = dice.one(&[0.0, 0.3, 1.0, 1.0]);
                        let deg = dice.one(&[0.0, 0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0]);
                        i.run = dice.roll() < 0.5;
                        i.move_dir = heading(deg) * k;
                        if kind == "water" || kind == "air" {
                            i.move_dir.y = dice.one(&[0.0, 0.0, 0.7, -0.7]);
                            i.move_dir = i.move_dir.clamp_length_max(1.0);
                        }
                        now = if k == 0.0 { "stands".into() } else { format!("{} {k} at {deg}", if i.run { "runs" } else { "walks" }) };
                    }
                    2 => {
                        i.crouch = !i.crouch;
                        now = format!("{doing}, crouch {}", i.crouch);
                    }
                    3 => {
                        i.jump = true;
                        now = format!("{doing}, jump");
                    }
                    4 => {
                        turn = dice.one(&[0.0, 0.0, 1.5, -1.5, 5.0, -5.0]);
                        pitch = dice.roll() * 2.0 - 1.0;
                        now = format!("{doing}, turns {turn}");
                    }
                    5 => {
                        // One gun goes away before another comes out.
                        let gun = match more.gun {
                            Some(g) => dice.one(&[None, Some(g), Some(g)]),
                            None => dice.one(&[Some(RIFLE), Some(PISTOL)]),
                        };
                        let (raised, aimed) = dice.one(&[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]);
                        more.gun = gun.map(|g| super::super::Gun { raised, aimed, ..g });
                        now = format!("{doing}, gun {:?}", more.gun.map(|g| (g.left.z, raised, aimed)));
                    }
                    6 => {
                        more.tool = dice.one(&[ToolPose::None, ToolPose::Low, ToolPose::Aim, ToolPose::Patch]);
                        more.reading = dice.roll() < 0.3;
                        now = format!("{doing}, tool {:?} {}", more.tool, more.reading);
                    }
                    _ => {
                        let on = more.left_hand.is_none();
                        let size = rig.at(Bone::ThighL).y / 0.93;
                        let grip = |x: f32| Grip { pos: Vec3::new(x, 1.0, -0.33) * size, fingers: Vec3::NEG_Z, palm: Vec3::new(-x, 0.0, 0.0).normalize() };
                        more.left_hand = on.then(|| grip(-0.21));
                        more.right_hand = on.then(|| grip(0.21));
                        now = format!("{doing}, crate {on}");
                    }
                }
                last = format!("{was} -> {now}");
                since = 0;
                if now.starts_with("stands") || now.starts_with("runs") || now.starts_with("walks") {
                    doing = now.split(',').next().unwrap().to_string();
                }
            }
            i.yaw += turn * TICK_DT;
            i.pitch += (pitch - i.pitch) * 0.25;
            let old = s;
            crate::step(&mut s, &i, &w, TICK_DT);
            if old.stance != s.stance {
                last = format!("{:?} -> {:?} ({doing})", old.stance, s.stance);
                since = 0;
            }
            for k in [0.5, 1.0] {
                let now = if k < 1.0 { old } else { s };
                let v = s.visible(false);
                let pos = old.pos.lerp(s.pos, k);
                let vel = old.vel.lerp(s.vel, k);
                lag.step(pos, vel, s.up(), DT as f32);
                let input = AnimInput {
                    pos: pos + lag.off,
                    rot: old.body_rot().slerp(s.body_rot(), k),
                    vel,
                    floor_vel: s.floor_vel,
                    stance: now.stance,
                    look_yaw: v.look_yaw,
                    look_pitch: v.look_pitch,
                    ..more
                };
                let frame = Frame { pose: a.update(&input, &ground, DT as f32), input };
                out.push(Seen { what: format!("{kind} {seed}, {:.2} s", (n as f64 + k) * TICK_DT), last: last.clone(), since, frame });
                since += 1;
            }
        }
        out
    }
}

#[test]
fn people_who_do_anything_at_any_moment_never_twist_or_snap() {
    use crate::Collision;
    let mut faults = Faults::default();
    for (rig_no, (name, rig)) in rigs().into_iter().enumerate() {
        for (kind, hands) in [("land", false), ("land", true), ("hills", false), ("hills", true), ("water", false), ("air", false)] {
            let world = live::world(kind);
            // How often, in frames: knees, elbows and feet turn fast now and then, and never often.
            let (mut frames, mut jumps, mut flips, mut inside, mut through) = (0, 0, 0, 0, 0);
            let mut worst = (0.0, String::new());
            for seed in 0..4 {
                let seen = live::play(&rig, kind, seed + 10 * rig_no as u32, 20.0, hands);
                for w in seen[58..].windows(3) {
                    let [a, b, c] = [&w[0].frame, &w[1].frame, &w[2].frame];
                    frames += 1;
                    let mut far = 0.0f64;
                    for k in 1..c.pose.pos.len() {
                        let p = |f: &Frame| f.world(f.pose.pos[k]);
                        far = far.max((p(c) - p(b) * 2.0 + p(a)).length());
                        let q = |f: &Frame| (f.input.rot.as_quat() * f.pose.rot[k]).normalize();
                        let turn = (q(b) * q(a).inverse()).angle_between(q(c) * q(b).inverse()).to_degrees();
                        if turn > worst.0 {
                            worst = (turn, format!("{} in {}, {} frames after {}", super::BONES[k].1, w[2].what, w[2].since, w[2].last));
                        }
                        flips += usize::from(turn > 60.0);
                    }
                    jumps += usize::from(far > 0.2);
                    for i in 0..2 {
                        let gap = hand_points(&rig, c, i).into_iter().map(|p| off_body(&rig, c, p)).fold(f32::MAX, f32::min);
                        inside += usize::from(gap < -0.03);
                        // Feet are in no wall, and under no floor by half a metre.
                        if matches!(c.input.stance, Stance::Stand | Stance::Crouch) {
                            let over = c.sole(&rig, i)[0] + DVec3::Y * 0.5;
                            let hit = world.ray(over, DVec3::NEG_Y).is_some_and(|h| h.point.distance(over) < 1e-6);
                            through += usize::from(hit);
                        }
                    }
                }
            }
            let what = format!("{name}, {kind}{}", if hands { " with things in hand" } else { "" });
            let share = |n: usize| n as f64 / frames as f64;
            // Slabs with edges up to the knee, gone over at a run: a little more.
            let rough = if kind == "hills" { 2.0 } else { 1.0 };
            faults.check(share(flips) < 0.0003 * rough, || format!("{what}: a joint snaps round in {flips} of {frames} frames, by {:.0} degrees at {}", worst.0, worst.1));
            faults.check(share(jumps) < 0.002 * rough, || format!("{what}: a joint jumps in {jumps} of {frames} frames"));
            faults.check(share(inside) < 0.003, || format!("{what}: a hand is in the body in {inside} of {frames} frames"));
            faults.check(share(through) < 0.002, || format!("{what}: a foot is in a wall in {through} of {frames} frames"));
        }
    }
    faults.done();
}

#[test]
fn a_hand_that_works_the_bolt_leaves_the_gun_where_it_is() {
    for (name, rig) in rigs() {
        let bolt = Grip { pos: Vec3::new(0.05, 0.09, -0.02), fingers: Vec3::new(-0.5, 0.0, -0.9), palm: Vec3::new(-0.3, -0.9, 0.0) };
        let work = |away: fn(f64) -> f64| play(&rig, 2.2, &floor, |t| AnimInput {
            gun: Some(super::Gun { work: Some((bolt, away(t) as f32)), ..RIFLE }),
            ..standing()
        });
        let (still, frames) = (work(|_| 0.0), work(|t| ((t - 1.5) * 4.0).clamp(0.0, 1.0)));
        let (before, after) = (still.last().unwrap(), frames.last().unwrap());
        let off = before.pose.tool.pos.distance(after.pose.tool.pos);
        let turned = before.pose.tool.rot.angle_between(after.pose.tool.rot).to_degrees();
        assert!(off < 0.015 && turned < 3.0, "{name}: the gun moves {off:.3} m and turns {turned:.1} degrees");
        let palm = after.at(Bone::HandR) + (after.at(Bone::Middle1R) - after.at(Bone::HandR)) * 0.75;
        let want = after.pose.tool.pos + after.pose.tool.rot * bolt.pos;
        assert!(palm.distance(want) < 0.03, "{name}: the hand misses the bolt by {:.3} m", palm.distance(want));
        assert!(worst_pop(&frames[60..]).0 < 0.03, "{name}: {:?}", worst_pop(&frames[60..]));
    }
}

/// The server's speed is level on a slope, whatever way it goes. Drawn from that alone, people ran a hand's
/// breadth over the way down.
#[test]
fn people_are_drawn_on_a_slope_and_not_above_it() {
    for (speed, fall) in [(5.5, -0.35), (1.5, -0.35), (5.5, 0.35), (5.5, 0.0)] {
        let mut lag = super::Lag::default();
        let (mut worst, mut last) = (0.0f64, 0.0);
        for n in 0..120 {
            // Level, then the slope, then level.
            let far = f64::from(n) * DT * speed;
            let y = (far - 1.0).clamp(0.0, 1.5 * speed) * fall;
            lag.step(DVec3::new(0.0, y, -far), DVec3::new(0.0, 0.0, -speed), DVec3::Y, DT as f32);
            worst = worst.max((lag.off.y - last).abs() / DT);
            last = lag.off.y;
            assert!(lag.off.length() < 0.06, "{speed} m/s, {fall}: {:.3} m off", lag.off.y);
            assert!(!(60..=85).contains(&n) || lag.off.length() < 0.01, "{speed} m/s, {fall}: {:.3} m off well down the slope", lag.off.y);
        }
        assert!(worst < 2.0, "{speed} m/s, {fall}: shown to jump at {worst:.1} m/s");
    }
    // A step is still gone up smoothly, and not past.
    let mut lag = super::Lag::default();
    let (mut shown, mut most) = (vec![], 0.0f64);
    for n in 0..60 {
        let y = if n < 10 { 0.0 } else { 0.19 };
        lag.step(DVec3::Y * y, DVec3::ZERO, DVec3::Y, DT as f32);
        shown.push(y + lag.off.y);
        most = most.max(y + lag.off.y);
    }
    assert!(shown.windows(2).all(|w| w[1] - w[0] < 0.07), "a step of 0.19 m is jumped: {shown:.3?}");
    assert!(most < 0.24, "drawn {most:.3} m up a step of 0.19 m");
}

/// Beside a bank feet stay on the ground next to it, and no ankle lies a boot on its side.
#[test]
fn no_boot_lies_on_its_side_along_a_bank() {
    let mut faults = Faults::default();
    for bank in [0.3, 0.7, 0.9, 1.2f64] {
        // It goes up to the right from close beside the way, all along it.
        let foot = 0.12;
        let height = |x: f64| (x - foot).max(0.0) * bank.tan();
        let ground = |from: DVec3, reach: DVec3| {
            let y = height(from.x);
            let n = if from.x > foot { DVec3::new(-bank.sin(), bank.cos(), 0.0) } else { DVec3::Y };
            (from.y >= y && from.y + reach.y <= y && reach.x.abs() + reach.z.abs() < 1e-9).then_some((DVec3::new(from.x, y, from.z), n))
        };
        for (name, rig) in rigs() {
            for speed in [0.0, 1.4, 3.0, 5.5] {
                let frames = play(&rig, 4.0, &ground, |t| AnimInput { pos: DVec3::new(0.0, 0.0, -speed * t), vel: DVec3::new(0.0, 0.0, -speed), ..standing() });
                let worst = frames[30..].iter().flat_map(|f| [Bone::FootL, Bone::FootR].map(|b| (f.turn(b) * Vec3::X).y.abs().asin())).fold(0.0, f32::max);
                faults.check(worst < 0.4, || format!("{name}, {speed} m/s, bank of {:.0} degrees: a boot is over by {:.0}", bank.to_degrees(), worst.to_degrees()));
            }
        }
    }
    faults.done();
}
