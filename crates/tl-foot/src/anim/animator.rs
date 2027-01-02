use super::gait::{Build, Gait, TOES_OUT};
use super::hand::{Hand, Shape};
use super::ik::{across, aim, ease, gentle, ramp, smooth, two_bone};
use super::manner::{Arms, Idle, WALL};
use super::{AnimInput, Bone, Down, Grasp, Grip, Ground, Gun, Hurt, Mount, Posed, Rig, Sleeve, ToolPose, BONES};
use crate::Ladder;
use glam::{DQuat, DVec3, Mat3, Quat, Vec3};
use std::f32::consts::{PI, TAU};
use tl_core::person::Stance;

/// One person's animation. Keep one per drawn person and call `update` every frame.
#[derive(Clone, Debug)]
pub struct Animator {
    rig: Rig,
    m: Measures,
    mem: Option<Memory>,
    helmet: bool,
    /// Between the eyes, from the head's joint.
    eye: Vec3,
    /// Half the width of the pack on the back, in metres. 0 without one.
    pack: f32,
    sleeve: Sleeve,
}

/// What carries over from frame to frame.
#[derive(Clone, Debug)]
struct Memory {
    mode: Mode,
    gait: Gait,
    /// Last pose shown, with where the person was.
    last: (DVec3, DQuat, Posed),
    /// How fast each bone was turning from its parent, and the hips moving, radians and metres a second.
    spin: Vec<Vec3>,
    drift: Vec3,
    /// The pose being left behind: turns from the parent, and the hips.
    left: (Vec<Quat>, Vec3),
    /// `spin` and `drift` when it was left.
    held: (Vec<Vec3>, Vec3),
    since: f32,
    fade: f32,
    clock: f32,
    crouch: f32,
    /// 0 walking style, 1 running style.
    run: f32,
    /// How far the left foot leads, smoothed: arms have weight and follow the legs late.
    apart: f32,
    /// Knees giving on landing: height and speed.
    dip: (f32, f32),
    /// How far the hips are down so that both feet reach the floor.
    sink: f32,
    /// Standing with straight legs, 0..1.
    still: f32,
    fall: f32,
    roll: [f32; 2],
    lift_roll: [f32; 2],
    lean: Vec3,
    grip: [(f32, Option<Grip>); 2],
    /// They lie on what they hold.
    flat: bool,
    /// How far each arm is out from the body to be clear of it, and its elbow round.
    spread: [Option<f32>; 2],
    elbow: [Option<f32>; 2],
    /// How each hand is turned on its forearm.
    wrist: [Option<Quat>; 2],
    /// The same in the body's space, and if it is still on its way from something they did.
    palms: [(Quat, bool); 2],
    /// How far each wrist goes round the body on its way, and the side its elbow is on.
    detour: [Vec3; 2],
    side: [Option<Vec3>; 2],
    tools: Tools,
    /// Last gun held, and how far it is out, 0..1.
    gun: (f32, Option<Gun>),
    hurt: Hurt,
    /// Progress of falling down or getting up, 0..1.
    lying: f32,
    /// Hand to a wound, and strength to hold themselves up, 0..1.
    pressing: f32,
    able: f32,
    dead: bool,
    /// Where the feet were when a fall began, for a body of ordinary size; `None` if already down.
    stood: Option<[(Vec3, Quat); 2]>,
    look: (f32, f32),
    /// Direction from feet to head when swimming or floating.
    axis: Vec3,
    /// How the whole body is turned to lie along it. Kept, because somebody head down could face any way.
    tilt: Quat,
    stroke: f32,
    vel: Vec3,
    ledge: Option<[DVec3; 2]>,
    idle: Idle,
    /// `apart` again, later still: forearms and hands come last.
    trail: f32,
    /// Seconds since they last went anywhere or turned.
    stays: f32,
    /// How much the arms swing: less going backwards.
    swings: f32,
    /// How far the chest has followed the eyes round.
    turned: f32,
    /// How the head is turned on the chest in water or floating, where what they look at can be right behind them.
    neck: Option<Quat>,
    /// Which way each knee points from the hips on the ground, radians to the left.
    knee: [Option<f32>; 2],
}

/// How far each pose of the arms has come in, 0..1.
#[derive(Clone, Copy, Debug, Default)]
struct Tools {
    /// Tool in hand at all.
    out: f32,
    aim: f32,
    patch: f32,
    read: f32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Mode {
    Ground,
    Fall,
    Ladder,
    Ledge,
    Swim,
    Float,
    Seated,
    /// Falling over, then lying.
    Down,
    /// Getting up again.
    Rise,
}

/// Sizes and rest axes read from the rig.
#[derive(Clone, Debug)]
struct Measures {
    build: Build,
    size: f32,
    height: f32,
    thigh: f32,
    calf: f32,
    upper: f32,
    fore: f32,
    ankle: f32,
    ball: [Vec3; 2],
    heel: Vec3,
    elbow_hinge: [Vec3; 2],
    hand: [Hand; 2],
    palm: [Vec3; 2],
}

struct FootPlan {
    ankle: Vec3,
    rot: Quat,
    toe: Quat,
    knee: Vec3,
}

struct ArmPlan {
    upper: Vec3,
    lower: Vec3,
    hinge: Vec3,
    /// Palm target, its orientation if it matters, and how firmly it holds, 0..1.
    hold: Option<(Vec3, Option<Quat>, f32)>,
    shape: Shape,
    /// How far the shoulder goes forward with the arm, radians.
    shoulder: f32,
    /// The fingers follow the thigh under them.
    on_thigh: bool,
}

/// A pose described by what matters: where the hips, feet and hands are and where things point.
struct Plan {
    hips: Vec3,
    hips_rot: Quat,
    chest: Quat,
    head: Quat,
    feet: [FootPlan; 2],
    arms: [ArmPlan; 2],
}

/// One moment of falling down or getting up, for a body of ordinary size. The feet start at the origin.
#[derive(Clone)]
struct Key {
    hips: Vec3,
    hips_rot: Quat,
    chest: Quat,
    head: Quat,
    /// Ankle, turn, and the way the knee points.
    feet: [(Vec3, Quat, Vec3); 2],
    /// Palm, fingers, the way the palm faces, and how firmly it is there.
    hands: [(Vec3, Vec3, Vec3, f32); 2],
}

impl Key {
    fn blend(&self, to: &Key, u: f32) -> Key {
        Key {
            hips: self.hips.lerp(to.hips, u),
            hips_rot: self.hips_rot.slerp(to.hips_rot, u),
            chest: self.chest.slerp(to.chest, u),
            head: self.head.slerp(to.head, u),
            feet: [0, 1].map(|i| {
                let (a, b) = (self.feet[i], to.feet[i]);
                (a.0.lerp(b.0, u), a.1.slerp(b.1, u), a.2.lerp(b.2, u))
            }),
            hands: [0, 1].map(|i| {
                let (a, b) = (self.hands[i], to.hands[i]);
                (
                    a.0.lerp(b.0, u),
                    a.1.lerp(b.1, u),
                    a.2.lerp(b.2, u),
                    a.3 + (b.3 - a.3) * u,
                )
            }),
        }
    }
}

/// Hip to ankle with the knee bent as far as it goes, as a share of the leg.
const FOLDED: f32 = 0.45;

const LEG: [[Bone; 4]; 2] = [
    [Bone::ThighL, Bone::CalfL, Bone::FootL, Bone::BallL],
    [Bone::ThighR, Bone::CalfR, Bone::FootR, Bone::BallR],
];
const ARM: [[Bone; 4]; 2] = [
    [
        Bone::ClavicleL,
        Bone::UpperArmL,
        Bone::LowerArmL,
        Bone::HandL,
    ],
    [
        Bone::ClavicleR,
        Bone::UpperArmR,
        Bone::LowerArmR,
        Bone::HandR,
    ],
];
/// Share of its full length a leg uses before it starts to run out of reach.
const EASY_REACH: f32 = 0.982;
/// The same for a leg somebody stands still on.
const STANDING: f32 = 0.996;
/// Where that leg starts to ease off.
const EASE: f32 = 0.995;
/// How much lower than a player somebody who works on a slate holds it, metres.
const READS_LOWER: f32 = 0.17;
/// From the head joint to between the eyes, for a body of ordinary size.
const EYE: Vec3 = Vec3::new(0.0, 0.06, -0.08);
/// From there to the right eye.
const EYE_SIDE: Vec3 = Vec3::new(0.034, 0.0, 0.0);
/// How far the head tips over to a stock.
const CHEEK_ROLL: f32 = 0.36;
/// From the palm to the middle of a grip held in it.
const GRIP_DEPTH: f32 = 0.03;
/// From the bones of the palm to its skin, or a glove over it.
const PALM_DEPTH: f32 = 0.031;
/// Its hinge above the sleeve, and behind the middle of the arm, metres.
pub const SLATE_RISE: f32 = 0.017;
pub const SLATE_BACK: f32 = 0.072;
pub const SIDE: [f32; 2] = [-1.0, 1.0];

impl Measures {
    fn new(r: &Rig) -> Self {
        use Bone::*;
        let hip = r.at(ThighL).y;
        let size = hip / 0.93;
        let ankle = r.at(FootL).y;
        Self {
            build: Build {
                leg: hip,
                track: 0.105 * size,
            },
            size,
            height: r.at(Head).y + 0.17 * size,
            thigh: r.len(ThighL, CalfL),
            calf: r.len(CalfL, FootL),
            upper: r.len(UpperArmL, LowerArmL),
            fore: r.len(LowerArmL, HandL),
            ankle,
            ball: [(BallL, FootL), (BallR, FootR)].map(|(b, f)| r.at(b) - r.at(f)),
            heel: Vec3::new(0.0, -ankle, 0.05 * size),
            elbow_hinge: ARM.map(|a| {
                let (u, f) = (r.at(a[2]) - r.at(a[1]), r.at(a[3]) - r.at(a[2]));
                u.cross(f).try_normalize().unwrap_or(Vec3::X)
            }),
            palm: [(HandL, Middle1L), (HandR, Middle1R)].map(|(h, m)| (r.at(m) - r.at(h)) * 0.75),
            hand: [Hand::new(r, 0), Hand::new(r, 1)],
        }
    }

    fn leg(&self) -> f32 {
        self.thigh + self.calf
    }

    fn arm(&self) -> f32 {
        self.upper + self.fore
    }
}

fn yaw(a: f32) -> Quat {
    Quat::from_rotation_y(a)
}

fn pitch(a: f32) -> Quat {
    Quat::from_rotation_x(a)
}

/// Turn that tips the top of the body towards `to` by `a` radians.
fn tip(to: Vec3, a: f32) -> Quat {
    Vec3::Y
        .cross(to)
        .try_normalize()
        .map_or(Quat::IDENTITY, |axis| Quat::from_axis_angle(axis, a))
}

/// Closed smooth curve through (time, point) keys covering 0..1.
fn curve(keys: &[(f32, Vec3)], t: f32) -> Vec3 {
    let n = keys.len();
    let i = (0..n).rev().find(|&i| keys[i].0 <= t).unwrap_or(n - 1);
    let k = |j: isize| {
        let w = (i as isize + j).rem_euclid(n as isize) as usize;
        (
            keys[w].0 + (i as isize + j).div_euclid(n as isize) as f32,
            keys[w].1,
        )
    };
    let (a, b, c, d) = (k(-1), k(0), k(1), k(2));
    let h = c.0 - b.0;
    let u = (t - b.0) / h;
    let (m0, m1) = ((c.1 - a.1) / (c.0 - a.0) * h, (d.1 - b.1) / (d.0 - b.0) * h);
    let (u2, u3) = (u * u, u * u * u);
    b.1 * (2.0 * u3 - 3.0 * u2 + 1.0)
        + m0 * (u3 - 2.0 * u2 + u)
        + c.1 * (3.0 * u2 - 2.0 * u3)
        + m1 * (u3 - u2)
}

/// An arm hanging from the chest: `swing` forward, `out` to the side, elbow bent by `flex`,
/// forearm turned inward by `inward`.
fn hang(
    chest: Quat,
    side: f32,
    swing: f32,
    out: f32,
    flex: f32,
    inward: f32,
    shape: Shape,
) -> ArmPlan {
    let q = chest * Quat::from_rotation_z(side * out) * pitch(swing);
    let upper = q * Vec3::NEG_Y;
    let hinge = Quat::from_axis_angle(upper, -side * inward) * (q * Vec3::X);
    ArmPlan {
        upper,
        lower: Quat::from_axis_angle(hinge, flex) * upper,
        hinge,
        hold: None,
        shape,
        shoulder: 0.0,
        on_thigh: false,
    }
}

fn limit(from: Quat, to: Quat, most: f32) -> Quat {
    let a = from.angle_between(to);
    if a > most {
        from.slerp(to, most / a)
    } else {
        to
    }
}

/// The right hand on a gun, in the gun's own space: on the grip, or at what it works.
fn right_hand(gun: Gun) -> Grip {
    let grip = Grip { pos: Vec3::X * GRIP_DEPTH, fingers: Vec3::NEG_Z, palm: Vec3::NEG_X };
    gun.work.map_or(grip, |(to, away)| grip.towards(to, away))
}

/// `x` above 0 and nothing below it, with a bend `width` wide instead of a corner.
fn soft(x: f32, width: f32) -> f32 {
    width * (x / width).min(40.0).exp().ln_1p().max(x / width)
}

/// Brings an angle that is kept from frame to frame to where it is wanted, soon but never at once:
/// time constant and most radians a second.
fn follow(kept: &mut Option<f32>, want: f32, (tau, most): (f32, f32), dt: f32) -> f32 {
    let was = kept.unwrap_or(want);
    let now = was + ((want - was) * ease(tau, dt)).clamp(-most * dt, most * dt);
    *kept = Some(now);
    now
}

/// Each bone's turn from its parent.
fn bone_turns(rot: &[Quat]) -> Vec<Quat> {
    BONES
        .iter()
        .map(|&(b, _, parent)| {
            parent.map_or(rot[b as usize], |p| {
                rot[p as usize].inverse() * rot[b as usize]
            })
        })
        .collect()
}

impl Mode {
    fn of(i: &AnimInput, mem: Option<&Memory>) -> Self {
        let up = match mem {
            Some(m) => m.mode == Self::Down || m.mode == Self::Rise && m.lying < 1.0,
            None => false,
        };
        match i.stance {
            Stance::Stand | Stance::Crouch if i.down != Down::Up => Self::Down,
            Stance::Stand | Stance::Crouch if up => Self::Rise,
            Stance::Stand | Stance::Crouch => Self::Ground,
            Stance::Fall => Self::Fall,
            Stance::Climb if i.ladder.is_some() => Self::Ladder,
            Stance::Climb => Self::Ledge,
            Stance::Swim => Self::Swim,
            Stance::Float => Self::Float,
            Stance::Seated => Self::Seated,
        }
    }
}

/// Metres in one frame, past what their speed explains, that are a hitch and not a step or a shove.
const HITCH: f64 = 0.06;

impl Animator {
    pub fn new(rig: Rig) -> Self {
        let m = Measures::new(&rig);
        Self {
            eye: EYE * m.size,
            m,
            sleeve: Sleeve::usual(&rig, &rig.shells.forearm),
            rig,
            mem: None,
            helmet: false,
            pack: 0.0,
        }
    }

    /// Faces differ. Sights and slates are held up to where this one's eyes are.
    pub fn set_eye(&mut self, eye: Vec3) {
        self.eye = eye;
    }

    /// Elbows go round a wide pack in a run. `half`: half its width, in metres.
    pub fn set_pack(&mut self, half: f32) {
        self.pack = half.max(0.0);
    }

    /// A helmet keeps the cheek off a stock, so the head stays upright beside it.
    pub fn set_helmet(&mut self, on: bool) {
        self.helmet = on;
    }

    /// Call when the person's `FrameId` changes (boarding a ship): `turn` and `shift` take old
    /// coordinates to new ones, so planted feet stay where they were.
    pub fn rebase(&mut self, turn: DQuat, shift: DVec3) {
        if let Some(m) = &mut self.mem {
            m.gait.rebase(turn, shift);
            m.last.0 = turn * m.last.0 + shift;
            m.last.1 = turn * m.last.1;
            for p in m.ledge.iter_mut().flatten() {
                *p = turn * *p + shift;
            }
        }
    }

    /// What is on the left forearm now, for the slate and its straps.
    pub fn wear_sleeve(&mut self, it: Sleeve) {
        self.sleeve = it;
    }

    pub fn sleeve(&self) -> &Sleeve {
        &self.sleeve
    }

    /// On the floor, or on the way there or back.
    pub fn is_down(&self) -> bool {
        self.mem
            .as_ref()
            .is_some_and(|m| matches!(m.mode, Mode::Down | Mode::Rise))
    }

    /// How far the eye is behind a gun's sights, 0..1.
    pub fn aimed(&self) -> f32 {
        self.mem.as_ref().map_or(0.0, |m| {
            smooth(m.gun.0) * m.gun.1.map_or(0.0, |g| smooth(g.aimed))
        })
    }

    /// From between the eyes to the one that looks down the gun, in the head's axes.
    pub fn eye_shift(&self) -> Vec3 {
        EYE_SIDE * self.m.size * self.mem.as_ref().map_or(0.0, Memory::cheek)
    }

    /// Forgets the past: the next pose starts fresh wherever the person is.
    pub fn reset(&mut self) {
        self.mem = None;
    }

    pub fn update(&mut self, input: &AnimInput, ground: Ground, dt: f32) -> Posed {
        let whole = dt.max(1e-4);
        let dt = whole.min(0.12);
        let mode = Mode::of(input, self.mem.as_ref());
        let jumped = self.mem.as_ref().is_some_and(|m| {
            m.last.0.distance(input.pos) > 2.0 + input.vel.length() * whole as f64 * 2.0
        });
        if let Some(m) = &self.mem {
            // After a hitch they take one step, not all those they missed, so the feet come along for
            // whatever this step cannot explain. Left behind, they would pull the person into the floor.
            // Only the way itself tells: Godot calls no frame longer than 0.15 s, however long it was.
            let went = input.pos - m.last.0;
            let missed = went - input.vel * dt as f64;
            let aside = missed.reject_from(input.rot * DVec3::Y).length();
            if aside > HITCH && went.length() > input.vel.length() * dt as f64 {
                self.rebase(DQuat::IDENTITY, missed);
            }
        }
        let mut mem = match self.mem.take() {
            Some(m) if !jumped => m,
            _ => {
                let mut fresh = Memory::new(input, &self.m, &self.rig, mode);
                // The floor has not moved yet.
                fresh
                    .gait
                    .rebase(DQuat::IDENTITY, input.floor_vel * -dt as f64);
                fresh
            }
        };
        let changed = mem.mode != mode;
        if changed {
            self.enter(&mut mem, mode, input, ground);
        }
        mem.clock += dt;
        mem.since += dt;
        mem.sense(input, dt);

        let mut falls = vec![];
        mem.still = 0.0;
        let mut plan = match mode {
            Mode::Ground => {
                let g = mem.gait.update(input, self.m.build, mem.crouch, ground, dt);
                falls = g;
                self.on_ground(&mut mem, input, dt)
            }
            Mode::Fall => self.in_air(&mem),
            Mode::Ladder => self.on_ladder(&mem, input, input.ladder.unwrap()),
            Mode::Ledge => self.on_ledge(&mem, input),
            Mode::Swim => self.swimming(&mut mem, dt),
            Mode::Float => self.floating(&mut mem, dt),
            Mode::Seated => self.seated(&mem, input),
            Mode::Down => self.on_the_floor(&mut mem, dt),
            Mode::Rise => self.getting_up(&mut mem, dt),
        };
        if !matches!(mode, Mode::Down | Mode::Rise) {
            plan.sag(1.0 - mem.able, mem.look);
        }
        // Arms in use bring the shoulders round to where the eyes are.
        let t = mem.tools;
        let busy = 1.0
            - [t.read, t.aim, t.patch]
                .iter()
                .fold(1.0 - smooth(mem.gun.0), |k, v| k * (1.0 - smooth(*v)));
        plan.chest = yaw(mem.look.0.clamp(-1.0, 1.0) * 0.7 * busy) * plan.chest;
        // A long gun needs the left shoulder forward.
        if let (0.0.., Some(g)) = mem.gun {
            let long = ramp(0.1, 0.2, g.left.length());
            plan.chest *= yaw(-0.58 / self.m.size.min(1.0) * long * smooth(mem.gun.0));
            // And leans in behind the sights.
            plan.chest = plan.chest * yaw(-0.36 * mem.cheek()) * pitch(-0.12 * mem.cheek());
        }
        let mut out = self.solve(&plan, &mut mem, dt);
        if changed {
            mem.leave(input);
        }
        self.fade(&mut out, &plan, &mem, mode);
        if matches!(mode, Mode::Down | Mode::Rise) {
            // Halfway between two poses the feet can be lower than in either.
            let feet = [Bone::FootL, Bone::FootR, Bone::BallL, Bone::BallR];
            let low = feet
                .map(|b| out.pos[b as usize].y)
                .into_iter()
                .fold(0.0, f32::min);
            out.pos.iter_mut().skip(1).for_each(|p| p.y -= low);
        }
        self.mount(&mut out, smooth(mem.tools.read));
        if let Some(g) = mem.gun.1.filter(|g| mem.gun.0 > 0.0 && g.work.is_some()) {
            // The hand is at the bolt, and the gun where it was.
            let hand = right_hand(g);
            let turn = aim(Vec3::NEG_Z, Vec3::NEG_X, hand.fingers, hand.palm);
            let rot = (out.tool.rot * turn.inverse()).normalize();
            out.tool = Mount { pos: out.tool.pos - rot * (hand.pos - turn * Vec3::X * GRIP_DEPTH), rot };
        }
        // Somebody who only eases their feet puts them down without a sound.
        let turns = input.rot.angle_between(mem.last.1) as f32;
        mem.stays = if mem.gait.moving || mem.gait.pace > 0.05 || turns > 0.1 * dt { 0.0 } else { mem.stays + dt };
        out.footfalls = if mem.stays > 1.0 { vec![] } else { falls };
        mem.remember(&out, input, dt);
        self.mem = Some(mem);
        out
    }

    fn enter(&self, mem: &mut Memory, mode: Mode, input: &AnimInput, ground: Ground) {
        let shown = |b: Bone| {
            let world = mem.last.0 + mem.last.1 * mem.last.2.pos[b as usize].as_dvec3();
            (input.rot.inverse() * (world - input.pos)).as_vec3()
        };
        if mode == Mode::Ground {
            mem.knee = [None; 2];
            let ankles = [Bone::FootL, Bone::FootR].map(shown);
            mem.gait
                .place(input, ankles, self.m.ankle, self.m.leg(), ground);
            mem.roll = [0.0; 2];
            mem.lift_roll = [0.0; 2];
            mem.gait.moving = false;
            mem.sink = 0.0;
            if mem.mode == Mode::Rise {
                mem.crouch = 1.0;
            }
            if mem.mode == Mode::Fall {
                mem.dip.1 = mem.fall.clamp(-4.5, 0.0) * 0.8;
            }
        }
        if matches!(mode, Mode::Swim | Mode::Float) && !matches!(mem.mode, Mode::Swim | Mode::Float)
        {
            mem.axis = Vec3::Y;
            mem.tilt = Quat::IDENTITY;
        }
        mem.ledge = (mode == Mode::Ledge).then(|| {
            let up = input.rot * DVec3::Y;
            [-0.22, 0.22].map(|x| {
                let over = input.pos + input.rot * DVec3::new(x, 2.4, -0.5);
                ground(over, up * -2.4).map_or(over - up * 0.9, |h| h.0)
            })
        });
        mem.stood = (mode == Mode::Down && mem.mode == Mode::Ground).then(|| {
            let turn = (input.rot.inverse() * mem.last.1).as_quat();
            [Bone::FootL, Bone::FootR]
                .map(|b| (shown(b) / self.m.size, turn * mem.last.2.rot[b as usize]))
        });
        if matches!(mode, Mode::Down | Mode::Rise) {
            // Knocked down half way up: most of the fall is already done.
            mem.lying = if mode == Mode::Down && mem.mode == Mode::Rise {
                0.6 * (1.0 - mem.lying)
            } else {
                0.0
            };
        }
        let old = std::mem::replace(&mut mem.mode, mode);
        if !matches!(old, Mode::Swim | Mode::Float) {
            mem.neck = None;
        }
        mem.since = 0.0;
        let deep = |m: Mode| matches!(m, Mode::Swim | Mode::Float);
        mem.fade = if mode == Mode::Fall || mem.stood.is_some() {
            0.2
        } else if deep(old) != deep(mode) {
            0.6
        } else {
            0.32
        };
    }

    // ------------------------------------------------------------------ poses

    fn on_ground(&self, mem: &mut Memory, input: &AnimInput, dt: f32) -> Plan {
        let m = &self.m;
        let g = &mem.gait;
        let (pace, crouch) = (g.pace, mem.crouch);
        let go = ramp(0.1, 0.9, pace);
        mem.still = (1.0 - go) * (1.0 - g.steep.min(1.0)) * (1.0 - mem.crouch);
        let run = mem.run;
        // On stairs or a steep slope.
        let steep = g.steep;
        let (_, duty) = super::gait::cadence(pace, crouch);

        // Feet: planted ones roll over heel and ball, swinging ones lift.
        let inv = input.rot.inverse();
        let local = |v: DVec3| (inv * v).as_vec3();
        let mut feet: Vec<FootPlan> = Vec::with_capacity(2);
        for i in 0..2 {
            let f = &g.feet[i];
            let n = local(f.normal);
            let dir = across(yaw(-SIDE[i] * TOES_OUT) * local(f.yaw_dir), n, Vec3::NEG_Z);
            let along = g.vel.normalize_or_zero().dot(dir) * go;
            let strike = if along >= 0.0 { 0.34 - 0.24 * run } else { 0.3 } * along;
            let push = if along >= 0.0 { -0.85 } else { -0.25 } * along;
            let want = match f.swing {
                None => {
                    mem.lift_roll[i] = mem.roll[i];
                    strike * (1.0 - ramp(0.0, 0.2, f.stance)) + push * ramp(0.45, 1.0, f.stance)
                }
                Some(s) => {
                    mem.lift_roll[i] + (strike - mem.lift_roll[i]) * smooth(s.t)
                        - run * 0.5 * along.max(0.0) * (PI * s.t).sin().powi(2)
                }
            };
            mem.roll[i] += (want - mem.roll[i]).clamp(-14.0 * dt, 14.0 * dt);
            let roll = mem.roll[i];
            let side = dir.cross(n);
            let flat = Quat::from_mat3(&Mat3::from_cols(side, side.cross(dir), -dir));
            let rot = flat * pitch(roll);
            let pivot = if roll < 0.0 { m.ball[i] } else { m.heel };
            let mut ankle =
                local(f.at - input.pos) + flat * (Vec3::Y * m.ankle + pivot) - rot * pivot;
            if let Some(s) = f.swing {
                let arc = (PI * s.t).sin();
                ankle += n
                    * m.size
                    * (arc * (0.05 + 0.02 * go)
                        + (PI * s.t.powf(0.8)).sin().powi(2) * 0.17 * run * (1.0 - 0.8 * steep));
            }
            let toe = if roll < 0.0 && f.swing.is_none_or(|s| s.t < 0.3 || s.t > 0.7) {
                let bent = f.swing.map_or(1.0, |s| ramp(0.2, 0.5, (s.t - 0.5).abs()));
                rot.slerp(flat, bent)
            } else {
                rot
            };
            // Between the way the foot points and the way the hips face. A foot left pointing backwards would
            // change that from one side to the other at once; knees come round by the front.
            let knee = yaw(-g.hips) * dir + Vec3::new(SIDE[i] * (0.12 + 0.3 * crouch), 0.0, -1.0);
            let want = (-knee.x).atan2(-knee.z);
            let was = mem.knee[i].unwrap_or(want);
            let now = was + (want - was).clamp(-10.0 * dt, 10.0 * dt);
            mem.knee[i] = Some(now);
            let knee = yaw(g.hips + now) * Vec3::new(0.0, knee.y / knee.with_y(0.0).length().max(0.5), -1.0).normalize();
            feet.push(FootPlan {
                ankle,
                rot,
                toe,
                knee,
            });
        }
        let mut feet: [FootPlan; 2] = feet.try_into().ok().unwrap();

        // How far the left foot is ahead of the right, in leg lengths, along the hips.
        let ahead = yaw(g.hips) * Vec3::NEG_Z;
        let apart = ((feet[0].ankle - feet[1].ankle).dot(ahead) / m.leg()).clamp(-1.4, 1.4);
        mem.apart += (apart - mem.apart) * ease(0.045 + 0.035 * run, dt);
        let follow = mem.apart;
        mem.trail += (follow - mem.trail) * ease(0.07 - 0.055 * run, dt);
        mem.swings += (if g.back { 0.5 } else { 1.0 } - mem.swings) * ease(0.15, dt);
        let weight = mem.idle.weight() * (1.0 - crouch);
        let leaning = mem.idle.leaning();
        // With a gun up, the body keeps still under it.
        let freely = 1.0 - smooth(mem.gun.0);

        let low = (duty - 0.5).max(0.0) * 0.5 * (1.0 - run) + duty * 0.5 * run;
        let bob = -(TAU * 2.0 * (g.phase - low)).cos() * (0.017 + 0.02 * run) * go;
        let middle = duty * 0.5;
        let over = (TAU * (g.phase - middle)).cos() * go * (1.0 - 0.6 * run);

        // Give at the knees on landing.
        let (y, v) = mem.dip;
        let v = v + (-130.0 * y - 17.0 * v) * dt;
        mem.dip = ((y + v * dt).max(-0.42), v);

        // A bad leg gives under the weight, and the body tips over it to take the load off the hip.
        let gives = [0, 1].map(|i| {
            let on = (TAU * (g.phase - middle - 0.5 * i as f32)).cos().max(0.0);
            mem.hurt.legs[i] * (0.25 * (1.0 - go) + on * go)
        });
        let tilt = gives[0] - gives[1];
        let stand = m.ankle
            + m.leg()
                * (0.985 + 0.015 * mem.still
                    - 0.030 * run
                    - 0.40 * crouch
                    - 0.06 * (gives[0] + gives[1]));
        // Runners lean the way they go, on top of leaning into any push.
        let lean =
            mem.lean + g.vel.normalize_or_zero() * 0.12 * run * ramp(0.5, 2.0, g.vel.length());
        let mut hips = Vec3::new(
            (weight * 0.034 - over * (0.020 + 0.004 * freely)) * m.size,
            stand + (bob + mem.dip.0 * 0.8) * m.size,
            (0.10 * crouch + (WALL - 0.13) * leaning) * m.size,
        ) + lean * -0.05;
        let hips_rot = yaw(g.hips - apart * (0.15 + 0.1 * run) - 0.05 * weight)
            * tip(lean, lean.length() * 0.65)
            * pitch(-0.25 * crouch)
            * Quat::from_rotation_z(0.055 * weight - over * (0.045 + 0.005 * freely));

        // Hips come down until every loaded foot reaches the floor: a soft minimum, so a leg taking
        // or losing weight never snaps straight.
        // Standing still, the knees are all but straight, and the minimum is sharp enough to leave them so.
        let soft = (0.02 - 0.017 * mem.still) * m.size;
        let reach = m.leg() * (EASY_REACH + (STANDING - EASY_REACH) * mem.still);
        // A runner leaves the floor for good; going aside or back, the feet stay near it.
        let onward = run * ramp(0.75, 0.98, -g.vel.normalize_or_zero().z);
        let mut sum = 1.0;
        for (i, f) in feet.iter().enumerate() {
            let loaded = g.feet[i].swing.map_or(1.0, |s| {
                (1.0 - smooth(s.t / (0.35 - 0.15 * onward))).max(ramp(0.55 + 0.18 * run + 0.07 * onward, 1.0, s.t))
            });
            let joint = hips + self.hip_offset(i, hips_rot);
            let flat = Vec3::new(joint.x - f.ankle.x, 0.0, joint.z - f.ankle.z)
                .length()
                .min(reach * 0.93);
            let most = f.ankle.y + (reach * reach - flat * flat).sqrt();
            let over = ((joint.y - most) / soft).min(40.0);
            sum += loaded * (over * if over > 0.0 { loaded } else { 1.0 }).exp();
        }
        let sink = (soft * sum.ln()).min(0.27 * m.leg());
        // Hips have weight: small changes follow the feet at once, big ones, on steps, take a moment.
        mem.sink += (sink - mem.sink) * ease(0.055, dt);
        let free = 0.02 * m.size;
        let late = mem.sink + free * ((sink - mem.sink) / free).tanh();
        hips.y -= sink + (late - sink) * steep;
        // A swinging foot comes no nearer to the hip than the knee folds, however high the next step.
        for (i, f) in feet.iter_mut().enumerate() {
            if g.feet[i].swing.is_some() {
                let joint = hips + self.hip_offset(i, hips_rot);
                let near = (1.0 + 0.08 * steep) * FOLDED * m.leg();
                let flat = (f.ankle - joint).with_y(0.0).length();
                let below = (near * near - flat * flat)
                    .max(0.0)
                    .sqrt()
                    .hypot(0.2 * m.leg());
                let over = f.ankle.y - (joint.y - below);
                let soft = (0.008 + 0.022 * steep) * m.size;
                f.ankle.y -= soft * (over / soft).min(40.0).exp().ln_1p().max(over / soft);
                // Reaching down for a step it stays over its place, and does not swing back under
                // the hip into the step behind.
                let far = 0.99 * m.leg();
                let flat = flat.min(far * 0.93);
                let short = joint.y - (far * far - flat * flat).sqrt() - f.ankle.y;
                f.ankle.y +=
                    steep * soft * (short / soft).min(40.0).exp().ln_1p().max(short / soft);
            }
        }

        // Whoever aims holds theirs, all but.
        let breath = mem.idle.breath() * 0.012 * (1.0 - 0.8 * smooth(mem.gun.0));
        let look = mem.look;
        // The chest comes round after the eyes: a little for a glance, more for a long look.
        let round = mem.turned;
        let extra = 0.16 * round * freely + (round.abs() - 0.8).max(0.0).copysign(round) * 0.5;
        let chest = yaw(follow * (0.10 + 0.07 * go * freely + 0.07 * run) + extra + 0.03 * weight)
            * tip(lean, lean.length())
            // The shoulders tip the other way from the hips.
            * Quat::from_rotation_z(0.13 * tilt - 0.045 * weight + 0.022 * over * freely)
            * pitch(
                -0.32 * crouch + 0.15 * look.1.min(0.0) + breath
                    - 0.03
                    - 0.015 * go * freely
                    - 0.06 * mem.idle.puffed
                    - 0.16 * mem.idle.share(Arms::Bench)
                    + 0.07 * leaning,
            );
        // Going sideways, the legs swing out to where the hands would be.
        let aside = go * g.vel.x.abs() / g.vel.length().max(0.5);
        let arms = [0, 1].map(|i| {
            let s = SIDE[i];
            // Each arm swings with the opposite leg.
            let swing = s * follow * (0.50 + 0.25 * run) * mem.swings;
            // With a wide pack on, elbows swing less far back, and a little further out, to pass beside it.
            let shoulder = self.rig.at(ARM[i][1]);
            let elbow = shoulder.x.abs() + 0.36 * shoulder.distance(self.rig.at(ARM[i][2]));
            let short = run * ramp(0.0, 0.05, self.pack + 0.05 - elbow);
            let out = 0.045 + 0.05 * go + 0.17 * run + 0.06 * crouch + 0.10 * crouch + 0.14 * aside;
            let out = out + 0.2 * short * ramp(0.05, -0.30, swing);
            let swing = swing - 0.7 * short * swing.min(0.0);
            // The elbow bends as the arm comes forward, a moment after it, and is all but straight behind.
            let late = s * mem.trail * (0.50 + 0.25 * run) * mem.swings;
            let arm = hang(
                chest,
                s,
                // Crouching, the hands are up in front, over the knees and not beside them.
                swing * (1.0 - 0.62 * crouch) + 0.10 * mem.still - 0.03 * go - 0.06 * run + 0.42 * crouch,
                out,
                0.17 + 1.2 * run + (0.38 - 0.25 * run) * (late + late.hypot(0.12)) + 1.15 * crouch,
                0.25 + 0.2 * run + 0.3 * mem.still,
                Shape::LOOSE.lerp(Shape::RUNNER, run),
            );
            ArmPlan {
                shoulder: 0.22 * swing * (1.0 - short) * freely,
                ..arm
            }
        });
        Plan {
            hips,
            hips_rot,
            chest,
            head: self.gaze(mem, chest),
            feet,
            arms,
        }
    }

    fn hip_offset(&self, i: usize, hips_rot: Quat) -> Vec3 {
        let middle = (self.rig.at(Bone::ThighL) + self.rig.at(Bone::ThighR)) * 0.5;
        hips_rot * (self.rig.at(LEG[i][0]) - middle)
    }

    fn gaze(&self, mem: &Memory, chest: Quat) -> Quat {
        limit(chest, yaw(mem.look.0) * pitch(mem.look.1), 1.35)
    }

    /// Feet given from the hip joints, in leg lengths: x outward, y up, z back.
    fn legs(&self, hips: Vec3, rot: Quat, to: [Vec3; 2], point: f32, spread: f32) -> [FootPlan; 2] {
        [0, 1].map(|i| {
            let d = to[i] * Vec3::new(SIDE[i], 1.0, 1.0) * self.m.leg();
            let shin = pitch(point - 0.6 * to[i].z.max(0.0));
            let foot = rot * shin;
            FootPlan {
                ankle: hips + self.hip_offset(i, rot) + rot * d,
                rot: foot,
                toe: foot,
                knee: rot * Vec3::new(SIDE[i] * spread, 0.0, -1.0).normalize(),
            }
        })
    }

    fn in_air(&self, mem: &Memory) -> Plan {
        let m = &self.m;
        let down = ramp(0.5, -3.5, mem.fall);
        let run = ramp(1.0, 4.0, mem.gait.pace);
        // The leg that pushed off trails.
        let lead = if mem.gait.phase < 0.5 { 1 } else { 0 };
        let hips = Vec3::Y * (m.ankle + m.leg() * 0.985);
        let hips_rot = pitch(-0.08);
        let mut to = [Vec3::new(0.02, -0.80 - 0.12 * down, 0.22 * (1.0 - 0.6 * down)); 2];
        to[lead] = Vec3::new(0.02, -0.72 - 0.20 * down, -0.12 - 0.15 * run * (1.0 - down));
        let chest = pitch(-0.14);
        let arms = SIDE.map(|s| {
            hang(
                chest,
                s,
                0.35 + 0.25 * down,
                0.35 + 0.45 * down,
                0.7,
                0.1,
                Shape::LOOSE,
            )
        });
        Plan {
            hips,
            hips_rot,
            chest,
            head: self.gaze(mem, chest),
            feet: self.legs(hips, hips_rot, to, -0.35 + 0.3 * down, 0.15),
            arms,
        }
    }

    /// Hands and feet hold rungs, which do not move, and let go two at a time: left hand with right foot.
    fn on_ladder(&self, mem: &Memory, input: &AnimInput, l: Ladder) -> Plan {
        let m = &self.m;
        let inv = input.rot.inverse();
        let to_local = |p: DVec3| (inv * (p - input.pos)).as_vec3();
        let (up, out) = ((inv * l.up).as_vec3(), (inv * l.out).as_vec3());
        let side = up.cross(out);
        let rung = Ladder::RUNG as f32;
        let h = (input.pos - l.bottom).dot(l.up) as f32;
        let top = (l.length / Ladder::RUNG).floor() as f32 * rung;
        // Where a limb is at height `h` of the climb, and how far it is from the rung.
        let limb = |base: f32, offset: f32| {
            let u = h / (2.0 * rung) + offset;
            let (k, f) = (u.floor(), u - u.floor());
            let go = ramp(0.62, 1.0, f);
            let height = 2.0 * rung * (k + go - offset) + base;
            (height.clamp(0.0, top), (PI * go).sin().max(0.0))
        };
        let shoulder = self.rig.at(Bone::UpperArmL).y;
        let hand_base = ((shoulder + 0.20 * m.size) / rung).round() * rung;
        let point = |height: f32| to_local(l.bottom + l.up * height as f64);
        let hips = up * (m.ankle + m.leg() * 0.80) - out * 0.12;
        let face = Quat::from_mat3(&Mat3::from_cols(side, up, out));
        let lift = |i: usize| 0.5 * i as f32;
        let feet = [0, 1].map(|i| {
            let (y, off) = limb(rung, lift(i));
            let rot = face * pitch(0.12 - 0.25 * off);
            FootPlan {
                ankle: point(y) + side * SIDE[i] * 0.12 + up * (m.ankle + 0.015)
                    - rot * Vec3::new(0.0, 0.0, m.ball[i].z)
                    + out * (0.05 * off - 0.01),
                rot,
                toe: rot,
                knee: face * Vec3::new(SIDE[i] * 0.55, 0.1, -1.0),
            }
        });
        // They lean out to look down past themselves.
        let chest = face * pitch(0.04 - 0.14 * mem.look.1.min(0.0));
        let arms = [0, 1].map(|i| {
            let (y, off) = limb(hand_base, 0.5 - lift(i));
            let hold = self.hand_turn(i, up * 0.75 - out * 0.65, -out * 0.75 - up * 0.65);
            ArmPlan {
                hold: Some((
                    point(y) + side * SIDE[i] * 0.2 + out * (0.03 + 0.07 * off),
                    Some(hold),
                    1.0,
                )),
                shape: Shape::BAR.lerp(Shape::LOOSE, off),
                ..hang(chest, SIDE[i], 1.0, 0.3, 1.0, 0.0, Shape::BAR)
            }
        });
        Plan {
            hips,
            hips_rot: face * pitch(-0.05),
            chest,
            head: self.gaze(mem, chest),
            feet,
            arms,
        }
    }

    fn on_ledge(&self, mem: &Memory, input: &AnimInput) -> Plan {
        let m = &self.m;
        let hips = Vec3::Y * (m.ankle + m.leg() * 0.86);
        let hips_rot = pitch(-0.25);
        let chest = pitch(-0.35);
        let hands = mem
            .ledge
            .unwrap_or([input.pos; 2])
            .map(|p| (input.rot.inverse() * (p - input.pos)).as_vec3());
        // The higher the body gets, the more the front leg comes up to step on.
        let up = ramp(1.5, 0.5, hands[0].y);
        let to = [
            Vec3::new(0.03, -0.85, 0.18),
            Vec3::new(0.06, -0.85 + 0.40 * up, -0.05 - 0.38 * up),
        ];
        let arms = [0, 1].map(|i| {
            let hold = self.hand_turn(i, Vec3::new(0.0, 0.1, -1.0), Vec3::NEG_Y);
            let w = ramp(0.25, 0.75, hands[i].y);
            ArmPlan {
                hold: Some((hands[i] + Vec3::Y * 0.02, Some(hold), w)),
                ..hang(chest, SIDE[i], 0.3, 0.25, 0.6, 0.1, Shape::FLAT)
            }
        });
        Plan {
            hips,
            hips_rot,
            chest,
            head: self.gaze(mem, chest),
            feet: self.legs(hips, hips_rot, to, -0.1, 0.2),
            arms,
        }
    }

    /// Breaststroke. Travelling on the back it becomes the backstroke that uses the same movements,
    /// because the whole body turns until the head leads.
    fn swimming(&self, mem: &mut Memory, dt: f32) -> Plan {
        let m = &self.m;
        let speed = mem.vel.length();
        let effort = ramp(0.15, 0.7, speed);
        mem.point_axis(
            Vec3::Y.lerp(mem.vel.normalize_or(Vec3::Y), ramp(0.2, 0.9, speed)),
            0.22,
            dt,
        );
        mem.stroke = (mem.stroke + dt * (0.5 + 0.35 * speed).min(1.15)).fract();
        let t = mem.stroke;

        // From the shoulder in arm lengths, and the hip in leg lengths: x outward, y towards the head, z back.
        const HANDS: [(f32, Vec3); 7] = [
            (0.0, Vec3::new(-0.10, 0.94, -0.10)),
            (0.14, Vec3::new(0.18, 0.88, -0.18)),
            (0.27, Vec3::new(0.62, 0.48, -0.34)),
            (0.40, Vec3::new(0.50, -0.12, -0.50)),
            (0.52, Vec3::new(0.02, -0.26, -0.56)),
            (0.68, Vec3::new(-0.09, 0.12, -0.53)),
            (0.85, Vec3::new(-0.11, 0.74, -0.28)),
        ];
        const FEET: [(f32, Vec3); 6] = [
            (0.0, Vec3::new(0.0, -0.98, 0.06)),
            (0.26, Vec3::new(0.0, -0.98, 0.06)),
            (0.47, Vec3::new(0.05, -0.80, 0.30)),
            (0.67, Vec3::new(0.16, -0.58, 0.42)),
            (0.74, Vec3::new(0.34, -0.66, 0.30)),
            (0.86, Vec3::new(0.16, -0.94, 0.08)),
        ];
        let tread = TAU * mem.clock * 0.9;
        let hips = Vec3::Y * (m.ankle + m.leg() * 0.97);
        let to = [0.0, PI].map(|o| {
            let idle = Vec3::new(
                0.12 + 0.05 * (tread + o).cos(),
                -0.80 + 0.10 * (tread + o).sin(),
                0.02 + 0.16 * (tread + o).cos(),
            );
            idle.lerp(curve(&FEET, t), effort)
        });
        let hips_rot = pitch(-0.1 * (1.0 - effort));
        let chest = pitch(0.10 * effort * (TAU * (t - 0.45)).cos().max(0.0));
        let mut feet = self.legs(
            hips,
            hips_rot,
            to,
            -0.25 - 0.65 * effort * (1.0 - ramp(0.4, 0.6, t) * (1.0 - ramp(0.8, 0.95, t))),
            0.15 + 0.5 * effort * ramp(0.4, 0.66, t) * (1.0 - ramp(0.74, 0.95, t)),
        );
        let arms = [0, 1].map(|i| {
            let s = SIDE[i];
            let scull = Vec3::new(
                0.55 + 0.18 * (tread * 1.1).sin(),
                -0.30 + 0.05 * (tread * 1.1).cos(),
                -0.52,
            );
            let p = scull.lerp(curve(&HANDS, t), effort) * Vec3::new(s, 1.0, 1.0) * m.arm();
            let (u, l, h) = two_bone(
                Vec3::ZERO,
                chest * p,
                chest * Vec3::new(s * 0.9, -0.4, 0.35),
                m.upper,
                m.fore,
            );
            ArmPlan {
                upper: u,
                lower: l,
                hinge: h,
                hold: None,
                shape: Shape::PADDLE,
                shoulder: 0.0,
                on_thigh: false,
            }
        });
        // The head keeps to the line of travel but looks where the player looks when it can.
        let turn = mem.tilt;
        let look = turn.inverse() * yaw(mem.look.0) * pitch(mem.look.1);
        let head = mem.turn_head(chest, look, 0.75, dt);
        for f in &mut feet {
            f.toe = f.rot;
        }
        Plan {
            hips,
            hips_rot,
            chest,
            head,
            feet,
            arms,
        }
        .turned(turn, Vec3::Y * m.height * 0.8)
    }

    fn floating(&self, mem: &mut Memory, dt: f32) -> Plan {
        let m = &self.m;
        let speed = mem.vel.length();
        // Tip towards the way of travel, never past a comfortable lean: thrusters do the pushing.
        let v = mem.vel.normalize_or(Vec3::Y);
        let a = (Vec3::Y.dot(v).clamp(-1.0, 1.0).acos()).min(0.85)
            * ramp(0.2, 2.0, speed)
            * ramp(-0.98, -0.7, v.y);
        mem.point_axis(tip(v, a) * Vec3::Y, 0.35, dt);
        let c = mem.clock;
        let drift = |rate: f32, o: f32| (c * rate + o).sin();
        // Limbs trail behind a push.
        let trail = (mem.gait.vel - mem.vel).clamp_length_max(1.5) * 0.10;
        let hips = Vec3::Y * (m.ankle + m.leg() * 0.97);
        let hips_rot = pitch(0.06 + 0.05 * drift(0.41, 0.5)) * yaw(0.07 * drift(0.33, 2.0));
        let chest = yaw(-0.08 * drift(0.36, 1.4) + 0.15 * mem.turned)
            * Quat::from_rotation_z(0.05 * drift(0.29, 0.0))
            * pitch(-0.10 + 0.05 * drift(0.47, 0.0) + 0.012 * mem.idle.breath());
        let to = [
            Vec3::new(
                0.06 + 0.04 * drift(0.6, 1.0),
                -0.88 + 0.04 * drift(0.43, 2.0),
                0.20 + 0.09 * drift(0.5, 0.0),
            ) + trail * Vec3::new(-1.0, 0.0, 1.0),
            Vec3::new(
                0.08 + 0.04 * drift(0.55, 2.0),
                -0.78 + 0.06 * drift(0.38, 0.7),
                0.08 + 0.10 * drift(0.45, 1.5),
            ) + trail * Vec3::new(1.0, 0.0, 1.0),
        ];
        let arms = [0, 1].map(|i| {
            hang(
                chest,
                SIDE[i],
                [0.62, 0.42][i] + 0.20 * drift([0.5, 0.43][i], i as f32 * 2.0) - trail.z,
                [0.38, 0.50][i] + 0.12 * drift([0.62, 0.53][i], 1.0 + i as f32),
                [0.80, 1.05][i] + 0.22 * drift([0.4, 0.47][i], 3.0 * i as f32),
                0.35,
                Shape::LOOSE,
            )
        });
        let turn = mem.tilt;
        let look = turn.inverse() * yaw(mem.look.0) * pitch(mem.look.1);
        let head = mem.turn_head(chest, look, 1.1, dt);
        Plan {
            hips,
            hips_rot,
            chest,
            head,
            feet: self.legs(hips, hips_rot, to, -0.45, 0.12),
            arms,
        }
        .turned(turn, Vec3::Y * m.height * 0.52)
    }

    fn seated(&self, mem: &Memory, input: &AnimInput) -> Plan {
        let m = &self.m;
        let seat = if input.seat_height > 0.1 {
            input.seat_height
        } else {
            0.5
        };
        // The hips are over the origin, where the seat is, and the feet out in front.
        // On what they sit on, pressed in a little.
        let under = self.rig.shells.thighs[0].depth(&self.rig, [0.0, 0.35], Vec3::Z);
        let hips = Vec3::new(0.0, seat + under + 0.008 * m.size, 0.0);
        let hips_rot = pitch(0.12);
        let loll = mem.idle.loll();
        let round = mem.turned;
        let chest = yaw(0.14 * round + (round.abs() - 0.9).max(0.0).copysign(round) * 0.4)
            * Quat::from_rotation_z(-0.055 * loll)
            * pitch(0.05 - 0.035 * loll.abs() + 0.012 * mem.idle.breath());
        let feet = [0, 1].map(|i| {
            let dir = yaw(-SIDE[i] * 0.12);
            if input.astride > 0.0 {
                // A foot on each side, further back, and the knees apart.
                return FootPlan {
                    ankle: Vec3::new(SIDE[i] * (input.astride + 0.13), m.ankle, -0.2 * m.size),
                    rot: dir,
                    toe: dir,
                    knee: Vec3::new(SIDE[i] * (input.astride + 0.3), 0.9, -1.0),
                };
            }
            FootPlan {
                ankle: Vec3::new(SIDE[i] * m.build.track * 1.15, m.ankle, -0.42 * m.size),
                rot: dir,
                toe: dir,
                knee: Vec3::new(SIDE[i] * 0.12, 1.0, -0.6 - 0.42 * m.size),
            }
        });
        let arms = [0, 1].map(|i| {
            // The palm lies on top of the thigh, short of the knee, and slopes the way it does.
            let mut rot = vec![Quat::IDENTITY; BONES.len()];
            let mut pos = vec![Vec3::ZERO; BONES.len()];
            let hip = hips + self.hip_offset(i, hips_rot);
            let leg = self.leg_to(hip, feet[i].ankle, feet[i].knee, 0.0);
            self.set_leg(&mut rot, i, leg);
            pos[LEG[i][0] as usize] = hip;
            pos[LEG[i][1] as usize] = hip + leg.0 * m.thigh;
            let thigh = &self.rig.shells.thighs[i];
            let top = Vec3::new(SIDE[i] * 0.12, 1.0, 0.0);
            let on = |along: f32| thigh.surface(&self.rig, &rot, &pos, along, top);
            // Nearer the hip on a high seat, where the knee is far below.
            let place = 0.71 + 0.42 * leg.0.y.min(0.0);
            let along = (on(0.88) - on(0.58)).normalize();
            let up = across(top, along, Vec3::Y);
            let inwards = Quat::from_axis_angle(up, SIDE[i] * 0.22);
            let hold = self.hand_turn(i, inwards * along, -up);
            ArmPlan {
                on_thigh: true,
                hold: Some((on(place) + up * PALM_DEPTH * m.size, Some(hold), 1.0)),
                ..hang(chest, SIDE[i], 0.4, 0.2, 0.9, 0.2, Shape::FLAT)
            }
        });
        Plan {
            hips,
            hips_rot,
            chest,
            head: self.gaze(mem, chest),
            feet,
            arms,
        }
    }

    /// Knees give, the seat hits the floor, and the body goes over onto its left side, clear of the pack.
    fn on_the_floor(&self, mem: &mut Memory, dt: f32) -> Plan {
        mem.lying = (mem.lying + dt / 1.0).min(1.0);
        let t = mem.lying;
        let keys = [
            (0.0, self.buckled(mem)),
            (0.42, self.sat_down()),
            (0.85, self.lying(mem)),
        ];
        self.between(&keys, t, mem)
    }

    /// Up on an elbow, over the knees, and onto the feet: not the fall played backwards.
    fn getting_up(&self, mem: &mut Memory, dt: f32) -> Plan {
        mem.lying = (mem.lying + dt / 1.9).min(1.0);
        let t = mem.lying;
        let keys = [
            (0.0, self.lying(mem)),
            (0.45, self.propped()),
            (1.0, self.squatting()),
        ];
        self.between(&keys, t, mem)
    }

    fn between(&self, keys: &[(f32, Key)], t: f32, mem: &Memory) -> Plan {
        let i = keys.iter().rposition(|k| k.0 <= t).unwrap_or(0);
        let (a, b) = (&keys[i], &keys[(i + 1).min(keys.len() - 1)]);
        let u = smooth(((t - a.0) / (b.0 - a.0).max(1e-3)).min(1.0));
        let key = a.1.blend(&b.1, u);
        let s = self.m.size;
        let head = limit(key.chest, key.head, 1.2);
        // Lie along a slope, not through it.
        let slope =
            (mem.last.1.inverse() * (mem.gait.feet[0].normal + mem.gait.feet[1].normal)).as_vec3();
        let mut plan = Plan {
            hips: key.hips * s,
            hips_rot: key.hips_rot,
            chest: key.chest,
            head,
            feet: [0, 1].map(|i| {
                let (ankle, rot, knee) = key.feet[i];
                let mut ankle = ankle * s;
                // Toes and heels stay out of the floor, however the foot is turned.
                for part in [self.m.ball[i].with_y(-self.m.ankle), self.m.heel] {
                    ankle.y = ankle.y.max(-(rot * part).y);
                }
                FootPlan {
                    ankle,
                    rot,
                    toe: rot,
                    knee,
                }
            }),
            arms: [0, 1].map(|i| {
                let (pos, fingers, palm, w) = key.hands[i];
                ArmPlan {
                    hold: Some((pos * s, Some(self.hand_turn(i, fingers, palm)), w)),
                    ..hang(key.chest, SIDE[i], 0.3, 0.25, 0.7, 0.2, Shape::FLAT)
                }
            }),
        };
        // Legs only fold so far: the hips wait for them.
        for i in 0..2 {
            let to = plan.hips + self.hip_offset(i, plan.hips_rot) - plan.feet[i].ankle;
            let flat = to.with_y(0.0).length_squared();
            let least = (FOLDED * self.m.leg() * 1.01).powi(2);
            if least > flat && to.y > 0.0 {
                plan.hips.y += ((least - flat).sqrt() - to.y).max(0.0);
            }
        }
        plan.turned(
            Quat::from_rotation_arc(Vec3::Y, slope.normalize_or(Vec3::Y)),
            Vec3::ZERO,
        )
    }

    fn buckled(&self, mem: &Memory) -> Key {
        // The feet start from where they stood.
        let flat = |i: usize| {
            let flat = Vec3::new(SIDE[i] * 0.13, self.m.ankle / self.m.size, 0.0);
            let (at, turn) = mem.stood.map_or((flat, Quat::IDENTITY), |s| s[i]);
            (at, turn, Vec3::new(SIDE[i] * 0.3, 0.2, -1.0))
        };
        Key {
            hips: Vec3::new(0.0, 0.60, 0.16),
            hips_rot: pitch(-0.15),
            chest: pitch(-0.45),
            head: pitch(-0.7),
            feet: [flat(0), flat(1)],
            hands: [0, 1].map(|i| {
                (
                    Vec3::new(SIDE[i] * 0.30, 0.62, -0.10),
                    Vec3::new(0.0, -1.0, -0.3),
                    Vec3::new(-SIDE[i], 0.0, 0.0),
                    0.6,
                )
            }),
        }
    }

    fn sat_down(&self) -> Key {
        let flat = |i: usize| {
            (
                Vec3::new(SIDE[i] * 0.15, self.m.ankle / self.m.size, -0.12),
                yaw(-SIDE[i] * 0.15),
                Vec3::new(SIDE[i] * 0.3, 1.0, -0.3),
            )
        };
        Key {
            hips: Vec3::new(0.0, 0.16, 0.36),
            hips_rot: pitch(0.35) * yaw(0.25),
            chest: pitch(0.25) * yaw(0.45),
            head: pitch(-0.3) * yaw(0.3),
            feet: [flat(0), flat(1)],
            hands: [
                (
                    Vec3::new(-0.38, 0.06, 0.45),
                    Vec3::new(-0.5, 0.0, -0.6),
                    Vec3::NEG_Y,
                    1.0,
                ),
                (
                    // Out in front for balance, over the knee.
                    Vec3::new(0.27, 0.56, -0.24),
                    Vec3::new(-0.3, 0.1, -0.9),
                    Vec3::new(-0.2, -1.0, 0.0),
                    0.8,
                ),
            ],
        }
    }

    fn lying(&self, mem: &Memory) -> Key {
        // Head away behind, on the left side, front towards the left.
        let side = pitch(PI / 2.0) * yaw(1.2);
        let hips = Vec3::new(0.03, 0.17, 0.30);
        let breath = (mem.clock * 2.1).sin() * if mem.dead { 0.0 } else { 1.0 };
        let chest = pitch(PI / 2.0 + 0.03 * breath) * yaw(1.12);
        let foot = |i: usize, at: Vec3| {
            (
                hips + side * at,
                side * pitch(-0.55),
                side * Vec3::new(SIDE[i] * 0.05, 0.0, -1.0),
            )
        };
        let floor = (
            Vec3::new(-0.36, 0.05, 0.68),
            Vec3::new(-0.8, 0.0, 0.25),
            Vec3::NEG_Y,
        );
        let belly = hips + chest * Vec3::new(0.02, 0.24, -0.20 - 0.006 * breath);
        let press = smooth(mem.pressing);
        Key {
            hips,
            hips_rot: side,
            chest,
            head: pitch(PI / 2.0 - 0.15) * yaw(1.05),
            feet: [
                foot(0, Vec3::new(-0.09, -0.70, 0.14)),
                foot(1, Vec3::new(0.03, -0.58, 0.02)),
            ],
            hands: [
                (
                    Vec3::new(-0.42, 0.05, 0.92),
                    Vec3::new(-0.9, 0.0, 0.3),
                    Vec3::NEG_Y,
                    1.0,
                ),
                (
                    floor.0.lerp(belly, press),
                    floor.1.lerp(chest * Vec3::new(-1.0, -0.2, 0.0), press),
                    floor.2.lerp(chest * Vec3::Z, press),
                    1.0,
                ),
            ],
        }
    }

    fn propped(&self) -> Key {
        let ankle = self.m.ankle / self.m.size;
        Key {
            hips: Vec3::new(0.02, 0.17, 0.32),
            hips_rot: pitch(0.55) * yaw(0.75),
            chest: pitch(0.20) * yaw(0.6),
            head: pitch(-0.25) * yaw(0.3),
            feet: [
                (
                    Vec3::new(-0.14, ankle, -0.05),
                    yaw(0.4),
                    Vec3::new(-0.7, 0.8, -0.5),
                ),
                (
                    Vec3::new(0.13, ankle, -0.12),
                    yaw(-0.1),
                    Vec3::new(0.1, 1.0, -0.3),
                ),
            ],
            hands: [
                (
                    Vec3::new(-0.40, 0.05, 0.42),
                    Vec3::new(-0.6, 0.0, -0.6),
                    Vec3::NEG_Y,
                    1.0,
                ),
                (
                    Vec3::new(0.20, 0.60, -0.02),
                    Vec3::new(-0.3, -0.1, -1.0),
                    Vec3::NEG_Y,
                    1.0,
                ),
            ],
        }
    }

    fn squatting(&self) -> Key {
        let at = |i: usize| {
            (
                Vec3::new(SIDE[i] * 0.13, self.m.ankle / self.m.size, 0.0),
                Quat::IDENTITY,
                Vec3::new(SIDE[i] * 0.3, 0.3, -1.0),
            )
        };
        Key {
            hips: Vec3::new(0.0, 0.52, 0.12),
            hips_rot: pitch(-0.3),
            chest: pitch(-0.5),
            head: pitch(-0.2),
            feet: [at(0), at(1)],
            hands: [0, 1].map(|i| {
                (
                    Vec3::new(SIDE[i] * 0.18, 0.66, -0.26),
                    Vec3::new(-SIDE[i] * 0.2, -0.2, -1.0),
                    Vec3::NEG_Y,
                    0.8,
                )
            }),
        }
    }

    /// Turn from rest for a hand with its fingers and palm facing these ways.
    fn hand_turn(&self, i: usize, fingers: Vec3, palm: Vec3) -> Quat {
        let h = &self.m.hand[i];
        aim(h.fingers, h.palm, fingers, palm)
    }

    // ------------------------------------------------------------------ solving

    fn solve(&self, plan: &Plan, mem: &mut Memory, dt: f32) -> Posed {
        use Bone::*;
        let r = &self.rig;
        let n = BONES.len();
        let mut rot = vec![Quat::IDENTITY; n];
        let middle = (r.at(ThighL) + r.at(ThighR)) * 0.5;
        let pelvis = plan.hips + plan.hips_rot * (r.at(Pelvis) - middle);
        let bend = |t: f32| plan.hips_rot.slerp(plan.chest, t);
        rot[Pelvis as usize] = plan.hips_rot;
        rot[Spine1 as usize] = bend(0.3);
        rot[Spine2 as usize] = bend(0.65);
        rot[Spine3 as usize] = plan.chest;
        // Behind a long gun's sights the head goes forward and over to the stock.
        let cheek = mem.cheek();
        let tip = if self.helmet { 0.0 } else { cheek };
        let over = |roll: f32, nod: f32| {
            let lean = Quat::from_rotation_z(-roll * tip) * pitch(-nod * cheek);
            plan.head * lean * plan.head.inverse()
        };
        rot[Neck as usize] = over(0.6, 0.30) * plan.chest.slerp(plan.head, 0.45);
        rot[Head as usize] = plan.head * Quat::from_rotation_z(-CHEEK_ROLL * tip);
        for i in 0..2 {
            let f = &plan.feet[i];
            let joint = plan.hips + self.hip_offset(i, plan.hips_rot);
            // Walking, the knee bends about the sideways axis, wherever the leg points: on steep steps
            // it can point the way the knee does.
            let knee = if mem.mode == Mode::Ground {
                f.knee.cross(Vec3::Y).cross(f.ankle - joint)
            } else {
                f.knee
            };
            let (u, l, h) = self.leg_to(joint, f.ankle, knee, mem.still);
            self.set_leg(&mut rot, i, (u, l, h));
            rot[LEG[i][2] as usize] = f.rot;
            rot[LEG[i][3] as usize] = f.toe;
        }
        let mut pos = self.joints(&rot, pelvis);
        let busy = self.busy_hands(plan, mem, &rot, &pos);
        let t = mem.tools;
        let calm = mem.gun.0 <= 0.0 && t.out.max(t.aim).max(t.patch) <= 0.0 && mem.grip.iter().all(|g| g.0 <= 0.0);
        let idles = calm && mem.idle.arms.iter().any(|a| a.0 != Arms::Hang && a.1 > 0.0);
        // Whoever loads a gun looks at it. The gun stays where it is, in front of where they looked before.
        if let Some(l) = mem.gun.1.and_then(|g| g.loading).filter(|l| l.look > 0.0) {
            let down = smooth(mem.gun.0) * l.look;
            rot[Neck as usize] = plan.head * pitch(-0.22 * down) * plan.head.inverse() * rot[Neck as usize];
            rot[Head as usize] = rot[Head as usize] * yaw(0.10 * down) * pitch(-0.40 * down);
            pos = self.joints(&rot, pelvis);
        }
        for i in 0..2 {
            let a = &plan.arms[i];
            let [clavicle, upper, lower, hand] = ARM[i];
            let (w, grip) = (smooth(mem.grip[i].0), mem.grip[i].1);
            let mut hold = a.hold;
            let mut shape = a.shape;
            let gripping = w > 0.0 || busy[i].iter().any(|b| b.1 > 0.0);
            let own = if idles { busy[i][0].1.max(busy[i][1].1) * (1.0 - w) } else { 0.0 };
            for (g, w, to) in busy[i] {
                if w > 0.0 {
                    hold = Some(self.onto(hold, i, g, w));
                    shape = shape.lerp(to, w);
                }
            }
            if let (true, Some(h)) = (matches!(mem.mode, Mode::Down | Mode::Rise), &mut hold) {
                h.0 += self.before(plan, &rot, &pos, &[h.0], 0.045);
            }
            if let (true, Some(g)) = (w > 0.0, grip) {
                hold = Some(self.onto(hold, i, g, w));
                shape = shape.lerp(if mem.flat { Shape::FLAT } else { Shape::BAR }, w);
            }
            let rest = |d: Bone, e: Bone| (r.at(e) - r.at(d)).normalize();
            let hinge = self.m.elbow_hinge[i];
            let set = |rot: &mut Vec<Quat>, u: Vec3, l: Vec3, h: Vec3| {
                rot[upper as usize] = aim(rest(upper, lower), hinge, u, h);
                rot[lower as usize] = aim(rest(lower, hand), hinge, l, h);
            };
            // The collar bone follows a raised arm, and goes up and down with every breath.
            let lift = 0.014 * mem.idle.breath() * (1.0 - smooth(mem.gun.0));
            let shrug = |u: Vec3| {
                let raised = ((plan.chest.inverse() * u).y + 0.15).max(0.0);
                // Both shoulders come forward to a long gun, and the right one up to its stock.
                let meet = if i == 1 { cheek } else { 0.0 };
                plan.chest
                    * yaw([-0.22, 0.25][i] * cheek)
                    * Quat::from_rotation_z(SIDE[i] * (0.4 * raised + 0.3 * meet + lift))
            };
            rot[clavicle as usize] = shrug(a.upper) * yaw(SIDE[i] * a.shoulder);
            set(&mut rot, a.upper, a.lower, a.hinge);
            // A loose hand lines up with the forearm, palm towards the thigh.
            let fingers = a.lower;
            let palm = across(
                plan.chest * Vec3::new(-SIDE[i], 0.0, 0.25),
                fingers,
                Vec3::NEG_Y,
            );
            rot[hand as usize] = rot[lower as usize].slerp(self.hand_turn(i, fingers, palm), 0.6);
            pos = self.joints(&rot, pelvis);
            let was = mem.wrist[i].replace(rot[lower as usize].inverse() * rot[hand as usize]);
            if let Some((p, q, w)) = hold {
                let loose = rot[hand as usize];
                // The hand turns on the forearm, never far, whatever way round the whole arm goes.
                let wrist_loose = rot[lower as usize].inverse() * loose;
                let turned = q.unwrap_or(loose);
                let mut wrist = pos[hand as usize].lerp(p - turned * self.m.palm[i], w);
                // From one place to the next, hands go round the body and not through it.
                if own > 0.0 {
                    let turned = if mem.palms[i].1 { mem.palms[i].0 } else { turned };
                    let palm = turned * self.m.palm[i];
                    let tips = palm + turned * self.m.hand[i].fingers * 0.09 * self.m.size;
                    let mut clear = wrist;
                    for _ in 0..4 {
                        for (at, room) in [(Vec3::ZERO, 0.034), (palm, 0.026), (tips, 0.014)] {
                            let (gap, out) = self.nearest(&rot, &pos, clear + at);
                            clear += out * soft(room * self.m.size - gap, 0.006 * self.m.size);
                        }
                    }
                    // A hanging arm swings clear by itself.
                    let want = (clear - wrist) * ramp(0.0, 0.6, own);
                    let on = mem.palms[i].1;
                    let step = ((want - mem.detour[i]) * ease(0.05, dt)).clamp_length_max(1.2 * dt);
                    mem.detour[i] = if on { mem.detour[i] + step } else { want };
                    wrist += mem.detour[i] * ramp(0.0, 0.2, own);
                } else {
                    mem.detour[i] = Vec3::ZERO;
                }
                // An arm held across the chest has its elbow out in front.
                let chested = if i == 0 {
                    1.0 - (1.0 - smooth(mem.tools.read)) * (1.0 - smooth(mem.tools.patch))
                } else {
                    0.0
                };
                let out = Vec3::new(SIDE[i] * 0.55, -0.75, 0.45)
                    .lerp(Vec3::new(-1.0, 0.15, -0.35), chested);
                let out = mem.idle.elbow(i, SIDE[i]).map_or(out, |(to, k)| out.lerp(to, k * (1.0 - chested)));
                let reach = (wrist - pos[upper as usize]).normalize_or(a.upper);
                // The elbow stays on its side of the loose arm as that is brought round to the hold. Measured against
                // the hold itself, it would flip over whenever the two are in line.
                let hangs = (pos[hand as usize] - pos[upper as usize]).normalize_or(a.upper);
                let bent = Quat::from_rotation_arc(hangs, reach) * across(a.upper, hangs, Vec3::NEG_Y);
                let mut pole = bent.lerp(plan.chest * out, w);
                // Lying down, elbows go up, as the floor is in the way, above all under the left one.
                if matches!(mem.mode, Mode::Down | Mode::Rise) {
                    pole +=
                        Vec3::Y * [2.0, 0.5][i] * ramp(0.1, 0.9, 1.0 - (plan.chest * Vec3::Y).y);
                }
                rot[clavicle as usize] = shrug(a.upper.lerp(reach, w.min(0.25) * 4.0)) * yaw(SIDE[i] * a.shoulder * (1.0 - w));
                pos = self.joints(&rot, pelvis);
                // The elbow goes round to its new side, and never over at once.
                let falling = matches!(mem.mode, Mode::Down | Mode::Rise);
                let (tau, most) = if idles { (0.05, 5.0) } else if falling { (1e-3, 99.0) } else { (0.03, 9.0) };
                let to = across(pole, reach, Vec3::NEG_Y);
                let from = across(mem.side[i].unwrap_or(to), reach, Vec3::NEG_Y);
                let off = from.cross(to).dot(reach).atan2(from.dot(to));
                let step = (off * ease(tau, dt)).clamp(-most * dt, most * dt);
                pole = Quat::from_axis_angle(reach, if mem.side[i].is_some() { step } else { off }) * from;
                mem.side[i] = Some(pole);
                // Out of reach: the elbow straightens gently and never quite all the way.
                let from = pos[upper as usize];
                let (far, most) = (from.distance(wrist), self.m.arm());
                let (easy, give) = (0.95 * most, 0.045 * most);
                let eased = if far > easy {
                    easy + give * (1.0 - (-(far - easy) / give).exp())
                } else {
                    far
                };
                // A hanging arm is straighter than that, so this comes in with the hold.
                let eased = far + (eased - far) * w;
                let wrist = from + (wrist - from) * (eased / far.max(1e-4));
                let (u, l, h) = two_bone(from, wrist, pole, self.m.upper, self.m.fore);
                set(&mut rot, u, l, h);
                pos = self.joints(&rot, pelvis);
                let forearm = rot[lower as usize];
                rot[hand as usize] = match q {
                    Some(q) => forearm * wrist_loose.slerp(forearm.inverse() * q, w),
                    None => forearm * wrist_loose,
                };
                // Between two holds that are nearly opposite, the short way round changes sides at once. Hands do not.
                if let (true, Some(was)) = (calm, was) {
                    rot[hand as usize] = forearm * mem.turn_hand(i, was, forearm.inverse() * rot[hand as usize], idles, dt);
                }
                mem.wrist[i] = Some(forearm.inverse() * rot[hand as usize]);
                // The hand is as it was when the elbow goes round.
                let out = follow(
                    &mut mem.elbow[i],
                    self.elbow_out(&rot, &pos, i),
                    (0.03, 3.0),
                    dt,
                ) * w;
                let turn = Quat::from_axis_angle((wrist - from).normalize_or(Vec3::NEG_Y), out);
                for b in [upper, lower] {
                    rot[b as usize] = turn * rot[b as usize];
                }
            } else if let (true, Some(was)) = (calm, was) {
                (mem.side[i], mem.detour[i]) = (None, Vec3::ZERO);
                let forearm = rot[lower as usize];
                let local = mem.turn_hand(i, was, forearm.inverse() * rot[hand as usize], false, dt);
                mem.wrist[i] = Some(local);
                rot[hand as usize] = forearm * local;
            }
            let turn = rot[hand as usize];
            mem.palms[i].0 = turn;
            self.m.hand[i].show(&mut rot, i, turn, &shape);
            // Hands with nothing to do keep off the body, whatever the legs do under them.
            let free = 1.0 - hold.map_or(0.0, |h| h.2);
            if free > 0.0 {
                pos = self.joints(&rot, pelvis);
                let turn = self.keep_off(mem, plan.chest, &rot, &pos, i, free, dt);
                self.swing_out(&mut rot, &mut pos, i, turn);
            }
            if a.on_thigh && hold.is_some_and(|h| h.2 > 0.0) && !gripping {
                pos = self.joints(&rot, pelvis);
                self.drape(&mut rot, &mut pos, i);
            }
        }
        pos = self.joints(&rot, pelvis);
        self.finish(rot, pos)
    }

    /// How far a point is from the trunk and the thighs, and the way out.
    fn nearest(&self, rot: &[Quat], pos: &[Vec3], p: Vec3) -> (f32, Vec3) {
        let s = &self.rig.shells;
        [&s.trunk, &s.thighs[0], &s.thighs[1]]
            .map(|shell| shell.near(&self.rig, rot, pos, p))
            .into_iter()
            .map(|n| (n.gap, n.out))
            .fold((f32::MAX, Vec3::Y), |a, b| if b.0 < a.0 { b } else { a })
    }

    /// How a whole arm swings out about its shoulder so that no part of it is inside the thighs or
    /// the trunk.
    #[allow(clippy::too_many_arguments)]
    fn keep_off(
        &self,
        mem: &mut Memory,
        chest: Quat,
        rot: &[Quat],
        pos: &[Vec3],
        i: usize,
        share: f32,
        dt: f32,
    ) -> Quat {
        let s = self.m.size;
        let [_, upper, lower, hand] = ARM[i];
        let fingers = Bone::Thumb1L as usize + 15 * i;
        let shoulder = pos[upper as usize];
        // Joints of the hand, the tips a little beyond the last ones, and the forearm: how thick each is.
        let mut points = Vec::with_capacity(14);
        for f in 0..5 {
            let [a, b, c] = [0, 1, 2].map(|j| pos[fingers + 3 * f + j]);
            let last = fingers + 3 * f + 2;
            let tip = rot[last] * (self.rig.rest[last] - self.rig.rest[last - 1]) * 0.9;
            points.push((c + tip, 0.009 * s));
            points.push((b, 0.012 * s));
            if f > 0 {
                points.push((a, 0.016 * s));
            }
        }
        let (elbow, wrist) = (pos[lower as usize], pos[hand as usize]);
        points.push((wrist, 0.036 * s));
        let shells = &self.rig.shells;
        for along in [0.0, 0.25, 0.5] {
            let thick = shells.forearm.thickness(along);
            points.push((elbow.lerp(wrist, along), thick));
        }
        // Always the same way, outwards and a little to the front, so that nothing ever flips over.
        let way = chest * Vec3::new(SIDE[i], 0.0, -0.35).normalize();
        let axis = (chest * Vec3::NEG_Y).cross(way).normalize();
        let mut all = 0.0f32;
        for _ in 0..5 {
            let turn = Quat::from_axis_angle(axis, all.max(0.0));
            let sharp = 0.006;
            let mut sum = 1e-20;
            for &(p, thick) in &points {
                let arm = turn * (p - shoulder);
                let moves = axis.cross(arm);
                let lever = moves.length().max(0.1 * s);
                for shell in [&shells.thighs[0], &shells.thighs[1], &shells.trunk] {
                    let near = shell.near(&self.rig, rot, pos, shoulder + arm);
                    let inside = thick + (0.026 - 0.020 * mem.still) * s - near.gap; // loose cloth swings
                    let clears = (moves / lever).dot(near.out).max(0.4);
                    sum += (inside / (lever * clears) / sharp).min(60.0).exp();
                }
            }
            // As much as the part that needs most, and no more.
            all = (all.max(0.0) + sharp * sum.ln()).clamp(-0.5, 0.9);
        }
        // Out at once, as a leg may be on its way, and back slowly, so that arms stay as wide
        // as the whole stride needs.
        let want = soft(all, 0.012);
        let pace = if mem.spread[i].is_none_or(|was| want > was) {
            (0.004, 5.5)
        } else {
            (0.7, 0.6)
        };
        Quat::from_axis_angle(axis, follow(&mut mem.spread[i], want, pace, dt) * share)
    }

    /// Bends each finger where it leaves the thigh or goes into it, one joint after the other.
    fn drape(&self, rot: &mut [Quat], pos: &mut [Vec3], i: usize) {
        let s = self.m.size;
        let r = &self.rig;
        let thigh = &r.shells.thighs[i];
        let hand = &self.m.hand[i];
        let hinge = rot[ARM[i][3] as usize] * hand.fingers.cross(hand.palm);
        for f in 1..5 {
            let first = Bone::Thumb1L as usize + 15 * i + 3 * f;
            let mut turn = Quat::IDENTITY;
            for b in first..first + 3 {
                if b > first {
                    pos[b] = pos[b - 1] + rot[b - 1] * (r.rest[b] - r.rest[b - 1]);
                }
                let bone = if b < first + 2 {
                    r.rest[b + 1] - r.rest[b]
                } else {
                    (r.rest[b] - r.rest[b - 1]) * 0.9
                };
                rot[b] = turn * rot[b];
                let thick = (0.012 - 0.002 * (b - first) as f32) * s;
                for _ in 0..3 {
                    let end = pos[b] + rot[b] * bone;
                    let gap = thigh.near(r, rot, pos, end).gap - thick;
                    let bend = (gap / bone.length()).clamp(-0.5, 0.35);
                    let more = Quat::from_axis_angle(hinge, bend);
                    (turn, rot[b]) = (more * turn, more * rot[b]);
                }
            }
        }
    }

    /// Swings a whole arm about its shoulder.
    fn swing_out(&self, rot: &mut [Quat], pos: &mut [Vec3], i: usize, turn: Quat) {
        let [_, upper, _, hand] = ARM[i];
        let fingers = Bone::Thumb1L as usize + 15 * i;
        let shoulder = pos[upper as usize];
        for b in (upper as usize..=hand as usize).chain(fingers..fingers + 15) {
            rot[b] = turn * rot[b];
            pos[b] = shoulder + turn * (pos[b] - shoulder);
        }
    }

    /// How far a bent arm turns about the line from its shoulder to its wrist, which stay where they
    /// are, so that the elbow and forearm are clear of the trunk.
    fn elbow_out(&self, rot: &[Quat], pos: &[Vec3], i: usize) -> f32 {
        let s = self.m.size;
        let [_, upper, lower, hand] = ARM[i];
        let (from, elbow, wrist) = (pos[upper as usize], pos[lower as usize], pos[hand as usize]);
        let axis = (wrist - from).normalize_or(Vec3::NEG_Y);
        let shells = &self.rig.shells;
        let mut all = 0.0;
        for _ in 0..4 {
            let (mut turn, mut sum) = (0.0, 1e-6);
            for along in [0.0, 0.25, 0.5, 0.75] {
                let p = elbow.lerp(wrist, along) - from;
                let p = Quat::from_axis_angle(axis, all) * p;
                let r = p.reject_from_normalized(axis);
                let near = shells.trunk.near(&self.rig, rot, pos, from + p);
                let inside = soft(
                    shells.forearm.thickness(along) + 0.004 * s - near.gap,
                    0.006 * s,
                );
                let way = axis.cross(r).dot(near.out) * inside;
                turn += way / (r.length_squared() + 0.002 * s * s) * inside;
                sum += inside;
            }
            all = (all + (turn / sum).clamp(-0.4, 0.4)).clamp(-1.2, 1.2);
        }
        all
    }

    fn finish(&self, rot: Vec<Quat>, pos: Vec<Vec3>) -> Posed {
        let mut out = Posed {
            rot,
            pos,
            tool: Mount {
                pos: Vec3::ZERO,
                rot: Quat::IDENTITY,
            },
            left: Mount {
                pos: Vec3::ZERO,
                rot: Quat::IDENTITY,
            },
            slate: Mount {
                pos: Vec3::ZERO,
                rot: Quat::IDENTITY,
            },
            cradle: Mount {
                pos: Vec3::ZERO,
                rot: Quat::IDENTITY,
            },
            wings: [0.0; 2],
            footfalls: vec![],
        };
        self.mount(&mut out, 0.0);
        out
    }

    /// Puts the tool in the hand and the slate on the arm, wherever those have ended up.
    fn mount(&self, out: &mut Posed, read: f32) {
        let hand = out.rot[Bone::HandR as usize];
        let Hand { fingers, palm, .. } = self.m.hand[1];
        out.tool = Mount {
            pos: out.pos[Bone::HandR as usize] + hand * (self.m.palm[1] + palm * GRIP_DEPTH),
            rot: hand * aim(Vec3::NEG_Z, Vec3::NEG_X, fingers, palm),
        };
        let hand = out.rot[Bone::HandL as usize];
        let Hand { fingers, palm, .. } = self.m.hand[0];
        out.left = Mount {
            pos: out.pos[Bone::HandL as usize] + hand * self.m.palm[0],
            rot: hand * aim(Vec3::NEG_Z, Vec3::NEG_Y, fingers, palm),
        };
        // On the back of the forearm, which turns with the hand: half as far in the middle, and all
        // the way for a reader, who turns the arm to see it. Its hinge is over the far edge, so that
        // the closed lid lies across the arm.
        let (elbow, wrist) = (
            out.pos[Bone::LowerArmL as usize],
            out.pos[Bone::HandL as usize],
        );
        let along = (wrist - elbow).normalize();
        let back = |b: Bone| across(out.rot[b as usize] * -self.m.hand[0].palm, along, Vec3::Y);
        let (own, hand) = (back(Bone::LowerArmL), back(Bone::HandL));
        let twist = own.cross(hand).dot(along).atan2(own.dot(hand));
        let turned = twist.clamp(-1.9, 1.9) * (0.5 + 0.5 * read);
        let up = Quat::from_axis_angle(along, turned) * own;
        let seat = self.sleeve.seat(elbow, wrist, out.rot[Bone::LowerArmL as usize], up);
        let (along, up) = (seat.along, seat.up);
        let front = along.cross(up);
        let pos = seat.middle + up * SLATE_RISE - front * SLATE_BACK;
        let rot = Quat::from_mat3(&Mat3::from_cols(along, up, front));
        out.cradle = Mount { pos, rot };
        out.wings = seat.wings;
        // Its joint swivels a little, to face the reader.
        let head = out.rot[Bone::Head as usize];
        let eye = out.pos[Bone::Head as usize] + head * self.eye;
        let to = rot.inverse() * (eye - (pos + up * 0.08));
        let swivel = yaw(to.x.atan2(to.z).clamp(-0.6, 0.6) * read);
        // And turns on it to stand level in their view.
        let edge = head.inverse() * rot * swivel * Vec3::X;
        let level = Quat::from_rotation_z(-edge.y.atan2(edge.x).clamp(-0.25, 0.25) * read);
        out.slate = Mount {
            pos,
            rot: rot * swivel * level,
        };
    }

    /// Changes what a hand holds, by degrees.
    #[allow(clippy::type_complexity)]
    fn onto(
        &self,
        old: Option<(Vec3, Option<Quat>, f32)>,
        i: usize,
        g: Grip,
        w: f32,
    ) -> (Vec3, Option<Quat>, f32) {
        let turn = self.hand_turn(i, g.fingers, g.palm);
        match old {
            // Each counts for as much as it has of the hand, so that nothing changes when one of them ends.
            Some((p, q, was)) if was > 0.0 => {
                let all = was * (1.0 - w) + w;
                let share = w / all;
                (p.lerp(g.pos, share), Some(q.map_or(turn, |q| q.slerp(turn, share))), all)
            }
            _ => (g.pos, Some(turn), w),
        }
    }

    /// What the tool and the slate ask of each hand, weakest claim first: grip, weight and fist.
    fn busy_hands(
        &self,
        plan: &Plan,
        mem: &Memory,
        rot: &[Quat],
        pos: &[Vec3],
    ) -> [[(Grip, f32, Shape); 6]; 2] {
        let head = pos[Bone::Head as usize];
        let s = self.m.size;
        let t = mem.tools;
        let [out, aiming, patch, read] = [t.out, t.aim, t.patch, t.read].map(smooth);
        // One eye looks down a long gun, not the bridge of the nose.
        let eye = head + rot[Bone::Head as usize] * (self.eye + EYE_SIDE * mem.cheek() * s);
        // Right hand: palm is left of the grip's middle.
        let tool = |at: Vec3, turn: Quat| Grip {
            pos: at + turn * Vec3::X * GRIP_DEPTH,
            fingers: turn * Vec3::NEG_Z,
            palm: turn * Vec3::NEG_X,
        };
        let sight = |v: Vec3| eye + plan.head * v * s;
        let neck = plan.chest * Vec3::new(0.0, -0.22, 0.05) * s + head;
        let sway = plan.chest * Vec3::new(0.0, 0.015, -0.06) * mem.apart * (1.0 - 0.5 * mem.run);
        let mut low = tool(
            // Crouching, the knees come up to where it would be.
            neck + plan.chest * Vec3::new(0.17, -0.33 + 0.15 * mem.crouch, -0.27 - 0.02 * mem.crouch) * s + sway,
            plan.chest * yaw(0.35) * pitch(-0.45),
        );
        low.pos += self.before(plan, rot, pos, &[low.pos], 0.095);
        low.pos += self.over_thighs(plan, rot, pos, &[low.pos]) * out;
        let point = Vec3::new(0.09, -0.17, -0.36);
        let up = tool(sight(point), plan.head * yaw(0.04) * pitch(0.02));
        // Whoever works on theirs all day holds it lower, and bends over it.
        let low_down = plan.chest * Vec3::NEG_Y * (READS_LOWER * mem.idle.share(Arms::Tap) * (1.0 - patch) * s);
        let back = pitch(-0.35 * mem.idle.share(Arms::Tap) * (1.0 - patch));
        let arm = Grip {
            // Higher for mending, so that the tear is in view. To read, the way one looks at a watch.
            pos: sight(Vec3::new(0.26, -0.225, -0.32).lerp(Vec3::new(0.16, -0.17, -0.35), patch)) + low_down,
            fingers: plan.head * Vec3::new(1.0, 0.08, -0.05),
            palm: plan.head * back * Vec3::new(0.0, -0.93, 0.37).lerp(Vec3::new(0.0, -0.8, -0.6), patch),
        };
        // The nozzle sits above the grip, and points at the middle of the forearm.
        let (at, tear) = (Vec3::new(0.2, -0.07, -0.21), Vec3::new(0.03, -0.17, -0.36));
        let way = tear - (at + Vec3::Y * 0.08);
        let mend = tool(
            sight(at),
            plan.head * aim(Vec3::NEG_Z, Vec3::Y, way, Vec3::Y),
        );
        let mut hands = [
            [
                (arm, 1.0 - (1.0 - patch) * (1.0 - read), Shape::HELD_UP),
                (low, 0.0, Shape::LOOSE),
                (low, 0.0, Shape::LOOSE),
                (low, 0.0, Shape::LOOSE),
            ],
            [
                (low, out, Shape::HANDLE),
                (up, aiming, Shape::TRIGGER),
                (mend, patch, Shape::TRIGGER),
                (low, 0.0, Shape::LOOSE),
            ],
        ];
        // A bad arm is held in against the belly.
        for (i, hand) in hands.iter_mut().enumerate() {
            let mut cradle = Grip {
                pos: neck + plan.chest * Vec3::new(SIDE[i] * 0.06, -0.30, -0.23) * s,
                fingers: plan.chest * Vec3::new(-SIDE[i], 0.25, -0.1),
                palm: plan.chest * Vec3::new(0.0, 0.1, 1.0),
            };
            cradle.pos += self.before(plan, rot, pos, &[cradle.pos], 0.085);
            let free = !matches!(
                mem.mode,
                Mode::Ladder | Mode::Ledge | Mode::Down | Mode::Rise
            );
            let bad = if free {
                mem.hurt.arms[i] * (1.0 - hand[0].1)
            } else {
                0.0
            };
            if hand[0].1 == 0.0 {
                hand[0] = (cradle, smooth(bad), Shape::LOOSE);
            }
        }
        if let (true, Some(gun)) = (mem.gun.0 > 0.0, mem.gun.1) {
            let w = smooth(mem.gun.0);
            let [mut left, mut right] = self.gun_hands(plan, gun, eye, neck + sway, mem.crouch);
            // Lowered, it is carried in front of whatever they wear, and with both hands together the
            // forearms cross there too.
            let room = 0.145 - 0.05 * ramp(0.1, 0.2, gun.left.length());
            let lowered = 1.0 - smooth(gun.raised.max(gun.aimed));
            let clear = self.before(plan, rot, pos, &[left.pos, right.pos], room) * lowered;
            let clear = clear + self.over_thighs(plan, rot, pos, &[left.pos + clear, right.pos + clear]) * lowered;
            left.pos += clear;
            right.pos += clear;
            let long = ramp(0.1, 0.2, gun.left.length());
            let ready = smooth(gun.raised.max(gun.aimed));
            let steady = Shape::OVER.lerp(Shape::CRADLE, long);
            let shape = gun.loading.map_or(steady, |l| {
                let busy = match l.grasp {
                    Grasp::Hold => steady,
                    Grasp::Wrap => Shape::BAR,
                    Grasp::Pinch => Shape::PINCH,
                    Grasp::Palm => Shape::CRADLE,
                };
                steady.lerp(busy, l.away)
            });
            hands[0][3] = (left, w, shape);
            hands[1][3] = (right, w, Shape::HANDLE.lerp(Shape::TRIGGER, ready));
        }
        let idle = mem.idle.arms.map(|a| self.idle_hands(plan, mem, rot, pos, neck, a));
        [0, 1].map(|i| {
            let [a, b, c, d] = hands[i];
            [idle[0][i], idle[1][i], a, b, c, d]
        })
    }

    /// Where the hands of somebody standing about are.
    fn idle_hands(
        &self,
        plan: &Plan,
        mem: &Memory,
        rot: &[Quat],
        pos: &[Vec3],
        neck: Vec3,
        (arms, w): (Arms, f32),
    ) -> [(Grip, f32, Shape); 2] {
        let s = self.m.size;
        let none = Grip {
            pos: neck,
            fingers: Vec3::NEG_Y,
            palm: Vec3::NEG_Z,
        };
        let nothing = [(none, 0.0, Shape::LOOSE); 2];
        if arms == Arms::Hang || w <= 0.0 {
            return nothing;
        }
        let w = gentle(w);
        let idle = &mem.idle;
        let head = pos[Bone::Head as usize];
        // All in metres for a body of ordinary size, from the chest, the hips and the head.
        let chest = |at: Vec3, fingers: Vec3, palm: Vec3| Grip {
            pos: neck + plan.chest * at * s,
            fingers: plan.chest * fingers,
            palm: plan.chest * palm,
        };
        let hips = |at: Vec3, fingers: Vec3, palm: Vec3| Grip {
            pos: plan.hips + plan.hips_rot * at * s,
            fingers: plan.hips_rot * fingers,
            palm: plan.hips_rot * palm,
        };
        let face = |at: Vec3, fingers: Vec3, palm: Vec3| Grip {
            pos: head + plan.head * at * s,
            fingers: plan.head * fingers,
            palm: plan.head * palm,
        };
        let v = Vec3::new;
        let clear = |mut g: Grip, room: f32| {
            g.pos += self.before(plan, rot, pos, &[g.pos], room);
            g
        };
        let under = || clear(chest(v(0.065, -0.20, -0.12), v(1.0, 0.2, 0.25), v(0.0, -0.1, 1.0)), 0.05);
        let hip = |i: usize| {
            let mut g = hips(
                v(SIDE[i] * 0.15, 0.10, -0.03),
                v(SIDE[i] * 0.1, -0.5, -0.85),
                v(-SIDE[i], 0.1, 0.45),
            );
            // On the belt, however wide.
            let out = plan.hips_rot * v(SIDE[i], 0.0, 0.0);
            for _ in 0..3 {
                let near = self.rig.shells.trunk.near(&self.rig, rot, pos, g.pos);
                g.pos += out * (0.04 * s - near.gap);
                // The fingers lie along the belly.
                let tip = self.nearest(rot, pos, g.pos + g.fingers.normalize() * 0.13 * s);
                g.fingers = g.fingers.normalize() + tip.1 * (0.055 * s - tip.0) / (0.13 * s);
            }
            g
        };
        // A hand that talks.
        let says = |i: usize| {
            let (says, k) = (idle.says[i].at(), smooth(idle.says[i].much.at));
            let side = SIDE[i];
            let g = chest(
                v(side * (0.17 + says.x), -0.27 + says.y, -0.25 + says.z),
                v(-side * (0.35 - 2.0 * says.x), 0.1 + 3.0 * says.y, -0.9),
                // The palm turns up as the hand opens.
                v(-side * (0.9 - 4.0 * says.y), 0.15 + 5.0 * says.y, 0.15),
            );
            (clear(g, 0.07), w * k, Shape::LOOSE.lerp(Shape::FLAT, 0.55))
        };
        let mut both = nothing;
        match arms {
            Arms::Hang => {}
            Arms::Folded => {
                both[0] = (under(), w, Shape::FLAT);
                let over = chest(v(-0.13, -0.175, -0.2), v(-1.0, 0.2, 0.28), v(0.0, -0.25, 1.0));
                both[1] = (clear(over, 0.115), w, Shape::LOOSE.lerp(Shape::FLAT, 0.6));
            }
            Arms::Hips => both = [0, 1].map(|i| (hip(i), w, Shape::FLAT)),
            Arms::Hip => {
                let i = idle.handed;
                both[i] = (hip(i), w, Shape::FLAT);
            }
            Arms::Clasped => {
                let low = clear(hips(v(-0.02, 0.0, -0.15), v(0.62, -0.75, 0.0), v(0.0, 0.0, 1.0)), 0.045);
                let over = clear(hips(v(0.02, 0.005, -0.17), v(-0.62, -0.75, 0.0), v(0.0, 0.0, 1.0)), 0.078);
                both = [(low, w, Shape::LOOSE), (over, w, Shape::LOOSE)];
            }
            Arms::Chin => {
                both[0] = (under(), w, Shape::FLAT);
                both[1] = (face(v(0.02, -0.075, -0.10), v(-0.45, 0.85, -0.05), v(-0.1, 0.15, 1.0)), w, Shape::PINCH);
            }
            Arms::Talk => both = [0, 1].map(says),
            Arms::Tap => {
                // Over the slate that the other arm holds up.
                let (at, off) = idle.tap();
                let eye = head + rot[Bone::Head as usize] * self.eye;
                let g = Grip {
                    pos: eye + plan.head * (v(0.125, -0.17, -0.25) + at + v(0.0, off, off)) * s + plan.chest * v(0.0, -READS_LOWER, 0.0) * s,
                    fingers: plan.head * v(-0.75, 0.15, -0.6),
                    palm: plan.head * v(-0.35, -0.75, -0.45),
                };
                both[1] = (g, w * smooth(mem.tools.read), Shape::HANDLE);
            }
            Arms::Mug => {
                let (lips, tip) = idle.sip();
                let held = |at: Vec3, turn: Quat| Grip {
                    pos: at + turn * Vec3::X * GRIP_DEPTH,
                    fingers: turn * Vec3::NEG_Z,
                    palm: turn * Vec3::NEG_X,
                };
                let level = yaw(0.75 + plan.chest.to_euler(glam::EulerRot::YXZ).0);
                let low = clear(held(neck + plan.chest * v(0.13, -0.215, -0.24) * s, level), 0.075);
                let high = held(
                    head + plan.head * v(0.012, -0.062, -0.165) * s,
                    plan.head * pitch(0.15 + 0.6 * tip) * yaw(0.9),
                );
                let g = low.towards(high, lips);
                both[0] = says(0);
                both[1] = (g, w, Shape::BAR.lerp(Shape::LOOSE, 0.3));
            }
            Arms::Bench => {
                both = [0, 1].map(|i| {
                    let at = v(SIDE[i] * 0.15, 1.035 / s, -0.42) + idle.busy(i);
                    let g = Grip {
                        pos: at * s,
                        fingers: v(-SIDE[i] * 0.3, -0.28, -0.9),
                        palm: v(-SIDE[i] * 0.25, -0.95, 0.2),
                    };
                    (g, w, Shape::LOOSE)
                });
            }
        }
        both
    }

    /// How far forward these hands go to be in front of the trunk, all together.
    fn before(&self, plan: &Plan, rot: &[Quat], pos: &[Vec3], hands: &[Vec3], room: f32) -> Vec3 {
        let s = self.m.size;
        let ahead = plan.chest * Vec3::NEG_Z;
        let mut go = 0.0;
        for _ in 0..3 {
            let least = hands
                .iter()
                .map(|h| {
                    self.rig
                        .shells
                        .trunk
                        .near(&self.rig, rot, pos, *h + ahead * go)
                        .gap
                })
                .fold(f32::MAX, f32::min);
            go += soft(room * s - least, 0.01 * s);
        }
        ahead * go
    }

    /// How far up these hands go to be over the knees of somebody who crouches, all together.
    fn over_thighs(&self, plan: &Plan, rot: &[Quat], pos: &[Vec3], hands: &[Vec3]) -> Vec3 {
        let s = self.m.size;
        let up = plan.chest * Vec3::Y;
        let mut go = 0.0;
        for _ in 0..3 {
            let least = hands
                .iter()
                .flat_map(|h| self.rig.shells.thighs.iter().map(move |t| t.near(&self.rig, rot, pos, *h + up * go).gap))
                .fold(f32::MAX, f32::min);
            go += soft(0.09 * s - least, 0.01 * s);
        }
        up * go.min(0.25 * s)
    }

    /// Both hands on a gun: lowered across the body, ready below the eyes, or up at the eye.
    fn gun_hands(&self, plan: &Plan, gun: Gun, eye: Vec3, neck: Vec3, crouch: f32) -> [Grip; 2] {
        let s = self.m.size;
        let head = plan.head;
        let long = ramp(0.1, 0.2, gun.left.length());
        let (raised, aimed) = (smooth(gun.raised.max(gun.aimed)), smooth(gun.aimed));
        let low = (
            neck + plan.chest
                * Vec3::new(0.05 + 0.06 * long, -0.36 + 0.09 * long + 0.12 * crouch, -0.27 + 0.07 * long)
                * s,
            plan.chest * yaw(0.45 + 0.3 * long) * pitch(-0.65),
        );
        let ready = (
            eye + head * Vec3::new(0.11, -0.27, -0.33 + 0.145 * long) * s,
            head * yaw(0.04) * pitch(-0.04),
        );
        // The sights sit exactly in front of the eye. Nobody's arms are longer for a longer gun.
        let far = gun.eye.z.min(0.36 * s);
        let sights = (eye - head * gun.eye.with_z(far), head);
        let mut at = low.0.lerp(ready.0, raised).lerp(sights.0, aimed);
        let mut turn = low.1.slerp(ready.1, raised).slerp(sights.1, aimed);
        if let Some(l) = gun.loading {
            at += turn * l.shift * s;
            turn *= l.turn;
        }
        // Under a long gun's front end, further back for short arms, or wrapped round the other hand on a short one.
        let hold = |short: Vec3, under: Vec3| turn * short.lerp(under, long);
        let steady = Grip {
                pos: at
                    + turn
                        * gun
                            .left
                            .with_z(gun.left.z * s.min(1.0) * (1.0 - 0.1 * long * aimed))
                    + hold(Vec3::new(-0.045, -0.015, -0.01), Vec3::NEG_Y * 0.03),
                fingers: hold(Vec3::new(0.35, 0.1, -0.93), Vec3::new(0.8, 0.15, -0.6)),
                palm: hold(Vec3::new(0.93, 0.0, 0.35), Vec3::new(-0.1, 0.97, 0.15)),
            };
        let left = gun.loading.map_or(steady, |l| {
            // A pouch on the left of the belt, reached from above.
            let belt = Grip {
                pos: neck + plan.chest * Vec3::new(-0.15, -0.50, -0.17) * s,
                fingers: plan.chest * Vec3::new(0.25, -0.93, -0.25),
                palm: plan.chest * Vec3::new(0.35, 0.0, 0.94),
            };
            let on_gun = Grip {
                pos: at + turn * l.hand.pos,
                fingers: turn * l.hand.fingers,
                palm: turn * l.hand.palm,
            };
            let mut carried = on_gun.towards(belt, l.belt);
            // An arm swings out round the elbow, and does not go in a straight line.
            carried.pos += plan.chest * Vec3::new(-0.06, -0.01, -0.07) * s * (PI * l.belt).sin();
            steady.towards(carried, l.away)
        });
        let right = right_hand(gun);
        [left, Grip { pos: at + turn * right.pos, fingers: turn * right.fingers, palm: turn * right.palm }]
    }

    /// Bends a leg to put the ankle at `to`, easing off near full stretch and never folding flat.
    fn leg_to(&self, hip: Vec3, to: Vec3, knee: Vec3, still: f32) -> (Vec3, Vec3, Vec3) {
        let l = self.m.leg();
        let ease = EASY_REACH + (EASE - EASY_REACH) * still;
        let d = hip.distance(to);
        let give = (1.0 - ease) * l;
        let eased = if d > ease * l {
            l - give * (-(d - ease * l) / give).exp()
        } else {
            d.max(FOLDED * l)
        };
        let dir = (to - hip).normalize_or(Vec3::NEG_Y);
        two_bone(hip, hip + dir * eased, knee, self.m.thigh, self.m.calf)
    }

    fn set_leg(&self, rot: &mut [Quat], i: usize, (u, l, h): (Vec3, Vec3, Vec3)) {
        let r = &self.rig;
        let [thigh, calf, foot, _] = LEG[i];
        rot[thigh as usize] = aim((r.at(calf) - r.at(thigh)).normalize(), Vec3::NEG_X, u, h);
        rot[calf as usize] = aim((r.at(foot) - r.at(calf)).normalize(), Vec3::NEG_X, l, h);
    }

    fn joints(&self, rot: &[Quat], pelvis: Vec3) -> Vec<Vec3> {
        let mut pos = vec![Vec3::ZERO; BONES.len()];
        for &(b, _, parent) in BONES {
            pos[b as usize] = match parent {
                None => Vec3::ZERO,
                Some(Bone::Root) => pelvis,
                Some(p) => pos[p as usize] + rot[p as usize] * (self.rig.at(b) - self.rig.at(p)),
            };
        }
        pos
    }

    /// Axis of an elbow or knee, and how far it is bent in the rest pose.
    fn hinge(&self, b: Bone) -> Option<(Vec3, f32)> {
        let r = &self.rig;
        let parts = ARM
            .iter()
            .map(|a| [a[1], a[2], a[3]])
            .zip(self.m.elbow_hinge)
            .chain(LEG.iter().map(|l| [l[0], l[1], l[2]]).zip([Vec3::NEG_X; 2]));
        parts
            .into_iter()
            .find(|p| p.0[1] == b)
            .map(|([a, b, c], hinge)| {
                let (u, l) = (r.at(b) - r.at(a), r.at(c) - r.at(b));
                (hinge, u.angle_between(l).copysign(u.cross(l).dot(hinge)))
            })
    }

    /// Leaves the last pose of the old mode for the new one. The old pose coasts to a stop while it
    /// fades, so nothing stops dead. Then feet on the ground go back on their marks.
    fn fade(&self, out: &mut Posed, plan: &Plan, mem: &Memory, mode: Mode) {
        let u = mem.since / mem.fade;
        if u >= 1.0 {
            return;
        }
        let w = smooth(u);
        let coast = mem.fade / 3.0 * (1.0 - (1.0 - u).powi(3));
        let new = bone_turns(&out.rot);
        for &(b, _, parent) in BONES {
            let i = b as usize;
            let mut old = mem.left.0[i] * Quat::from_scaled_axis(mem.held.0[i] * coast);
            // Elbows and knees coast only as far as they bend.
            if let Some((hinge, rest)) = self.hinge(b) {
                let bend = rest + 2.0 * old.xyz().dot(hinge).atan2(old.w);
                old = Quat::from_axis_angle(
                    hinge,
                    ((bend + 1.0).rem_euclid(TAU) - 1.0).clamp(0.02, 2.5) - rest,
                );
            }
            let turn = old.slerp(new[i], w);
            out.rot[i] = parent
                .map_or(turn, |p| out.rot[p as usize] * turn)
                .normalize();
        }
        let pelvis = (mem.left.1 + mem.held.1 * coast).lerp(out.pos[Bone::Pelvis as usize], w);
        out.pos = self.joints(&out.rot, pelvis);
        if matches!(mode, Mode::Ground | Mode::Down | Mode::Rise) {
            for (i, foot) in plan.feet.iter().enumerate() {
                // A foot in the air comes over to its new path as it nears the floor; a planted one stays put.
                let near = mem.gait.feet[i]
                    .swing
                    .filter(|s| s.arriving)
                    .map_or(1.0, |s| smooth(s.t));
                let near = match mode {
                    Mode::Ground => near,
                    // A foot that was in the air stops first.
                    _ if mem.stood.is_some() => smooth((mem.since / 0.15).min(1.0)),
                    _ => w,
                };
                if mode != Mode::Ground {
                    for (b, to) in [(LEG[i][2], foot.rot), (LEG[i][3], foot.toe)] {
                        out.rot[b as usize] = out.rot[b as usize].slerp(to, near);
                    }
                }
                if near == 0.0 {
                    continue;
                }
                let hip = out.pos[LEG[i][0] as usize];
                // The knee keeps the hinge it has, which never flips, unlike a direction to point it in.
                let hinge = out.rot[LEG[i][0] as usize] * Vec3::NEG_X;
                let ankle = out.pos[LEG[i][2] as usize].lerp(foot.ankle, near);
                let leg = self.leg_to(hip, ankle, (ankle - hip).cross(hinge), 0.0);
                self.set_leg(&mut out.rot, i, leg);
            }
            out.pos = self.joints(&out.rot, pelvis);
        }
    }
}

impl Plan {
    /// Somebody hurt too badly to hold themselves up, where there is no floor to fall on.
    fn sag(&mut self, k: f32, look: (f32, f32)) {
        if k < 1e-3 {
            return;
        }
        let up = self.chest * Vec3::Y;
        self.head = self
            .head
            .slerp(self.chest * pitch(-0.75) * yaw(look.0 * 0.2), k * 0.9);
        for (i, a) in self.arms.iter_mut().enumerate() {
            let limp = hang(self.chest, SIDE[i], 0.35, 0.2, 0.35, 0.1, Shape::LOOSE);
            a.upper = a.upper.lerp(limp.upper, k).normalize_or(-up);
            a.lower = a.lower.lerp(limp.lower, k).normalize_or(-up);
            a.hinge = a.hinge.lerp(limp.hinge, k).normalize_or(limp.hinge);
            if let Some(h) = &mut a.hold {
                h.2 *= 1.0 - k;
            }
        }
    }

    /// The whole pose turned about a point.
    fn turned(mut self, q: Quat, about: Vec3) -> Self {
        let p = |v: Vec3| about + q * (v - about);
        self.hips = p(self.hips);
        self.hips_rot = q * self.hips_rot;
        self.chest = q * self.chest;
        self.head = q * self.head;
        for f in &mut self.feet {
            *f = FootPlan {
                ankle: p(f.ankle),
                rot: q * f.rot,
                toe: q * f.toe,
                knee: q * f.knee,
            };
        }
        for a in &mut self.arms {
            (a.upper, a.lower, a.hinge) = (q * a.upper, q * a.lower, q * a.hinge);
        }
        self
    }
}

impl Memory {
    /// A hand turns on its forearm no faster than it can, from the first thing it does by itself until it hangs again.
    fn turn_hand(&mut self, i: usize, was: Quat, to: Quat, idles: bool, dt: f32) -> Quat {
        let on = &mut self.palms[i].1;
        *on |= idles;
        let off = was.angle_between(to);
        if !*on || off < 1e-3 {
            *on &= idles;
            return to;
        }
        was.slerp(to, (off * ease(0.05, dt)).min(5.0 * dt) / off)
    }

    /// Looks round as far as the neck goes. Past that, the nearer side changes at once, and the head must not.
    fn turn_head(&mut self, chest: Quat, look: Quat, most: f32, dt: f32) -> Quat {
        let want = chest.inverse() * limit(chest, look, most);
        let was = self.neck.unwrap_or(want);
        let off = was.angle_between(want);
        let now = if off > 1e-3 { was.slerp(want, (7.0 * dt / off).min(1.0)) } else { want };
        self.neck = Some(now);
        chest * now
    }

    fn cheek(&self) -> f32 {
        self.gun.1.map_or(0.0, |g| {
            smooth(self.gun.0) * smooth(g.aimed) * ramp(0.1, 0.2, g.left.length())
        })
    }

    fn new(input: &AnimInput, m: &Measures, rig: &Rig, mode: Mode) -> Self {
        let nowhere = Mount {
            pos: Vec3::ZERO,
            rot: Quat::IDENTITY,
        };
        let rest = Posed {
            rot: vec![Quat::IDENTITY; BONES.len()],
            pos: rig.rest.clone(),
            tool: nowhere,
            left: Mount {
                pos: Vec3::ZERO,
                rot: Quat::IDENTITY,
            },
            slate: nowhere,
            cradle: nowhere,
            wings: [0.0; 2],
            footfalls: vec![],
        };
        Self {
            mode,
            gait: Gait::new(input, m.build),
            last: (input.pos, input.rot, rest),
            spin: vec![Vec3::ZERO; BONES.len()],
            drift: Vec3::ZERO,
            left: (vec![], Vec3::ZERO),
            held: (vec![], Vec3::ZERO),
            since: 9.0,
            fade: 0.3,
            clock: 0.0,
            crouch: if input.stance == Stance::Crouch {
                1.0
            } else {
                0.0
            },
            run: 0.0,
            apart: 0.0,
            sink: 0.0,
            still: 0.0,
            dip: (0.0, 0.0),
            fall: 0.0,
            roll: [0.0; 2],
            lift_roll: [0.0; 2],
            lean: Vec3::ZERO,
            grip: [(0.0, None); 2],
            flat: false,
            spread: [None; 2],
            elbow: [None; 2],
            wrist: [None; 2],
            palms: [(Quat::IDENTITY, false); 2],
            detour: [Vec3::ZERO; 2],
            side: [None; 2],
            tools: Tools::default(),
            gun: (0.0, None),
            hurt: Hurt::default(),
            lying: 0.0,
            pressing: 0.0,
            able: 1.0,
            dead: false,
            stood: None,
            look: (input.look_yaw, input.look_pitch),
            axis: Vec3::Y,
            tilt: Quat::IDENTITY,
            stroke: 0.0,
            vel: Vec3::ZERO,
            ledge: None,
            idle: Idle::new(&input.manner),
            trail: 0.0,
            swings: 1.0,
            stays: 0.0,
            turned: input.look_yaw,
            neck: None,
            knee: [None; 2],
        }
    }

    fn sense(&mut self, input: &AnimInput, dt: f32) {
        let vel = (input.rot.inverse() * (input.vel - input.floor_vel)).as_vec3();
        // Lean into speeding up and away from braking.
        let push = ((vel - self.vel) / 0.18).clamp_length_max(9.0) * 0.022;
        self.lean += (Vec3::new(push.x, 0.0, push.z) - self.lean) * ease(0.12, dt);
        self.vel += (vel - self.vel) * ease(0.18, dt);
        self.fall = vel.y;
        let crouch = if input.stance == Stance::Crouch {
            1.0
        } else {
            0.0
        };
        self.crouch += (crouch - self.crouch).clamp(-4.0 * dt, 4.0 * dt);
        self.run += (ramp(1.9, 2.8, self.gait.pace) - self.run) * ease(0.15, dt);
        let holds = input.left_hand.is_some() || input.right_hand.is_some();
        let hands_full = holds || input.gun.is_some() || input.tool != ToolPose::None || input.reading;
        let well = input.down == Down::Up && self.hurt.arms == [0.0; 2];
        let still = matches!(self.mode, Mode::Ground) && !self.gait.moving && self.crouch < 0.05;
        self.idle.step(&input.manner, still, !hands_full && well, self.gait.pace, dt);
        let (glance, nose) = if input.gun.is_none() && input.down == Down::Up {
            let (left, up) = self.idle.glance();
            (left, up + self.idle.down())
        } else {
            (0.0, 0.0)
        };
        self.look.0 += (input.look_yaw + glance - self.look.0) * ease(0.04, dt);
        self.look.1 += (input.look_pitch + nose - self.look.1) * ease(0.04, dt);
        self.turned += (self.look.0 - self.turned) * ease(0.22, dt);
        self.gait.rest = self.idle.feet;
        if input.left_hand.is_some() || input.right_hand.is_some() {
            self.flat = input.flat_hands;
        }
        for (g, new) in self
            .grip
            .iter_mut()
            .zip([input.left_hand, input.right_hand])
        {
            match (new, &mut g.1) {
                (Some(n), Some(old)) => {
                    let e = ease(0.06, dt);
                    *old = Grip {
                        pos: old.pos.lerp(n.pos, e),
                        fingers: old.fingers.lerp(n.fingers, e),
                        palm: old.palm.lerp(n.palm, e),
                    };
                }
                (Some(n), old) => *old = Some(n),
                _ => {}
            }
            g.0 = (g.0 + if new.is_some() { dt } else { -dt } / 0.25).clamp(0.0, 1.0);
        }
        let free = !matches!(self.mode, Mode::Ladder | Mode::Ledge);
        let free = free && input.down == Down::Up;
        let tool = if free && input.gun.is_none() {
            input.tool
        } else {
            ToolPose::None
        };
        let t = &mut self.tools;
        for (v, on, seconds) in [
            // Lowered first, then put away.
            (
                &mut t.out,
                tool != ToolPose::None || t.aim.max(t.patch) > 0.0,
                0.45,
            ),
            (&mut t.aim, tool == ToolPose::Aim, 0.22),
            (&mut t.patch, tool == ToolPose::Patch, 0.6),
            (
                &mut t.read,
                free && input.gun.is_none() && (input.reading || !hands_full && still && well && self.idle.reads()),
                0.45,
            ),
        ] {
            *v = (*v + if on { dt } else { -dt } / seconds).clamp(0.0, 1.0);
        }
        let standing = !matches!(self.mode, Mode::Down | Mode::Rise);
        let step = dt / 0.35;
        self.gun.0 = (self.gun.0
            + if free && standing && input.gun.is_some() {
                step
            } else {
                -step
            })
        .clamp(0.0, 1.0);
        self.gun.1 = match (self.gun.1, input.gun) {
            (Some(old), Some(new)) if self.gun.0 > 0.0 => {
                let e = ease(0.05, dt);
                // Raising takes a quarter of a second, however suddenly it is asked for.
                let most = dt / 0.28;
                let part = |a: f32, b: f32| a + (b.clamp(0.0, 1.0) - a).clamp(-most, most);
                Some(Gun {
                    left: old.left.lerp(new.left, e),
                    eye: old.eye.lerp(new.eye, e),
                    raised: part(old.raised, new.raised),
                    aimed: part(old.aimed, new.aimed),
                    loading: new.loading,
                    work: new.work,
                })
            }
            (_, Some(new)) => Some(new),
            (old, None) => old,
        };
        let e = ease(0.25, dt);
        for (had, new) in [
            (&mut self.hurt.legs, input.hurt.legs),
            (&mut self.hurt.arms, input.hurt.arms),
        ] {
            for i in 0..2 {
                had[i] += (new[i].clamp(0.0, 1.0) - had[i]) * e;
            }
        }
        self.gait.limp = self.hurt.legs;
        self.dead = input.down == Down::Still;
        let goal = |on: bool| if on { 1.0 } else { 0.0 };
        self.pressing += (goal(input.down == Down::Pressing) - self.pressing) * ease(0.18, dt);
        self.able += (goal(matches!(input.down, Down::Up)) - self.able) * ease(0.25, dt);
        if !matches!(self.mode, Mode::Ground) {
            self.gait.vel += (vel - self.gait.vel) * ease(0.6, dt);
            self.gait.moving = false;
            self.gait.pace +=
                (Vec3::new(vel.x, 0.0, vel.z).length() - self.gait.pace) * ease(0.2, dt);
        }
    }

    /// Turns the feet-to-head line towards `want` without ever passing through a sudden flip.
    fn point_axis(&mut self, want: Vec3, tau: f32, dt: f32) {
        let want = want.normalize_or(Vec3::Y);
        let a = self.axis.angle_between(want);
        if a > 1e-3 {
            let axis = self.axis.cross(want);
            // Straight over: go by way of the front.
            let axis = if axis.length() < 0.05 {
                self.axis
                    .cross(Vec3::NEG_Z)
                    .try_normalize()
                    .unwrap_or(Vec3::X)
            } else {
                axis.normalize()
            };
            let step = (a * ease(tau, dt)).min(5.0 * dt);
            let by = Quat::from_axis_angle(axis, step);
            self.axis = (by * self.axis).normalize();
            self.tilt = by * self.tilt;
        }
        // Back to facing the shortest way round, in their own time, and not while nearly upside down.
        self.tilt = (Quat::from_rotation_arc(self.tilt * Vec3::Y, self.axis) * self.tilt).normalize();
        let (now, to) = (self.tilt * Vec3::X, Quat::from_rotation_arc(Vec3::Y, self.axis) * Vec3::X);
        let off = now.cross(to).dot(self.axis).atan2(now.dot(to));
        let most = 2.5 * dt * ramp(-0.995, -0.8, self.axis.y);
        self.tilt = (Quat::from_axis_angle(self.axis, (off * ease(0.25, dt)).clamp(-most, most)) * self.tilt).normalize();
    }

    /// Takes the pose last shown as the one to fade from, seen from where the person is now.
    fn leave(&mut self, input: &AnimInput) {
        let (pos, rot, old) = &self.last;
        let turn = (input.rot.inverse() * *rot).as_quat();
        let turned: Vec<Quat> = old.rot.iter().map(|q| turn * *q).collect();
        let hips = *pos + *rot * old.pos[Bone::Pelvis as usize].as_dvec3();
        let mut turns = bone_turns(&turned);
        // The hips carry the turn, not the root under the feet.
        turns[Bone::Pelvis as usize] = turned[Bone::Pelvis as usize];
        turns[Bone::Root as usize] = Quat::IDENTITY;
        self.left = (turns, (input.rot.inverse() * (hips - input.pos)).as_vec3());
        // Coast half a radian at most: beyond that the way back could be the wrong way round.
        let most = 1.5 / self.fade;
        self.held = (
            self.spin.iter().map(|s| s.clamp_length_max(most)).collect(),
            self.drift,
        );
    }

    fn remember(&mut self, out: &Posed, input: &AnimInput, dt: f32) {
        let was = bone_turns(&self.last.2.rot);
        for ((s, a), b) in self.spin.iter_mut().zip(was).zip(bone_turns(&out.rot)) {
            let d = a.inverse() * b;
            *s = (if d.w < 0.0 { -d } else { d }.to_scaled_axis() / dt).clamp_length_max(12.0);
        }
        let hip = Bone::Pelvis as usize;
        self.drift = ((out.pos[hip] - self.last.2.pos[hip]) / dt).clamp_length_max(2.0);
        self.last = (input.pos, input.rot, out.clone());
    }
}
