//! Ground vehicles: one tick of a rover on its wheels. Every wheel feels for the ground under it, springs
//! hold the body up, tyres push along the ground as hard as they grip, and the body stops at whatever it
//! touches. A rover changes frame as people do, so it can be driven up a ramp and carried in a hold.

use crate::{
    cabin::Cabin,
    place::Block,
    rough::Space,
    ship::land_under,
    Around,
};
use glam::{DMat3, DQuat, DVec3};
use serde::{Deserialize, Serialize};
use std::sync::OnceLock;
use tl_core::{rover::DriveInput, FrameId, Pose, Velocity, TICK_DT};
use tl_foot::{testworld::Solid, Capsule, Collision, Exit, FootState};

/// Every vehicle there is, by its name in `data/vehicles`.
pub const ROVERS: &[&str] = &["cob", "ox", "wisp"];
/// The seat that the wheel is at.
pub const DRIVER: &str = "seat_driver";
/// What is used from outside to put an overturned one back on its wheels.
pub const RIGHT: &str = "right";

/// How a vehicle drives, from `data/vehicles`.
#[derive(Clone, Debug, Deserialize)]
pub struct Drive {
    pub mass: f64,
    weight_at: f64,
    pub top_speed: f64,
    reverse_speed: f64,
    drive: f64,
    power: f64,
    brakes: f64,
    /// Kilowatt hours.
    pub battery: f64,
    bounce: f64,
    damping: f64,
}

#[derive(Clone, Debug, Deserialize)]
pub struct Wheel {
    pub hub: DVec3,
    pub radius: f64,
    width: f64,
    steers: bool,
}

#[derive(Clone, Debug, Deserialize)]
pub struct RoverSeat {
    pub name: String,
    /// At the hips.
    pub pos: DVec3,
    /// How high the floor under it is.
    floor: f64,
    /// As on a horse, with nothing round them.
    #[serde(default)]
    astride: bool,
}

#[derive(Clone, Debug, Deserialize)]
struct Box3 {
    pos: DVec3,
    half: DVec3,
}

/// Where a crate goes, in the order they fill up: the middle of its underside, and the largest that fits, metres.
#[derive(Clone, Debug, Deserialize)]
pub struct Bed {
    pub pos: DVec3,
    pub size: f64,
}

#[derive(Clone, Debug, Deserialize)]
struct Bounds {
    min: DVec3,
    max: DVec3,
}

#[derive(Clone, Debug, Deserialize)]
struct Springs {
    up: f64,
    down: f64,
}

/// Its shape, from the file the model's builder writes. Origin on the ground between the axles, nose -Z.
#[derive(Clone, Debug, Deserialize)]
pub struct Shape {
    pub name: String,
    pub maker: String,
    pub seats: Vec<RoverSeat>,
    wheels: [Wheel; 4],
    solids: Vec<Box3>,
    #[serde(rename = "crates")]
    pub beds: Vec<Bed>,
    steer_max_deg: f64,
    suspension: Springs,
    bounds: Bounds,
}

pub struct RoverSpec {
    pub drive: Drive,
    pub shape: Shape,
    /// Balls that stand for the body where it meets walls and rocks.
    balls: Vec<(DVec3, f64)>,
}

/// How a vehicle drives and what it looks like to walls, by its name.
pub fn rover_spec(model: &str) -> Option<&'static RoverSpec> {
    static ALL: OnceLock<[RoverSpec; 3]> = OnceLock::new();
    let read = |drive: &str, shape: &str| {
        let drive = ron::from_str(drive).expect("vehicle data is valid");
        let shape: Shape = serde_json::from_str(shape).expect("vehicle shape is valid");
        RoverSpec { balls: balls(&shape), drive, shape }
    };
    // In the order of `ROVERS`.
    let all = ALL.get_or_init(|| {
        [
            read(include_str!("../../../data/vehicles/cob.ron"), include_str!("../../../client/assets/vehicles/cob/cob.json")),
            read(include_str!("../../../data/vehicles/ox.ron"), include_str!("../../../client/assets/vehicles/ox/ox.json")),
            read(include_str!("../../../data/vehicles/wisp.ron"), include_str!("../../../client/assets/vehicles/wisp/wisp.json")),
        ]
    });
    ROVERS.iter().position(|name| *name == model).map(|i| &all[i])
}

/// The lower body as two rows of balls that reach as far as the tyres do, the corners of the
/// cage, and the heads of those who sit out in the open.
fn balls(s: &Shape) -> Vec<(DVec3, f64)> {
    const LOW: f64 = 0.26;
    const CAGE: f64 = 0.13;
    const HEAD: f64 = 0.2;
    let floor = s.solids.iter().map(|b| b.pos.y - b.half.y).fold(f64::MAX, f64::min);
    let (min, max) = (s.bounds.min, s.bounds.max);
    let mut out = Vec::new();
    for x in [min.x + LOW, max.x - LOW] {
        for k in 0..4 {
            let z = min.z + LOW + (max.z - min.z - LOW * 2.0) * f64::from(k) / 3.0;
            out.push((DVec3::new(x, floor + LOW, z), LOW));
        }
    }
    for b in s.solids.iter().filter(|b| b.pos.y + b.half.y > max.y - 0.12) {
        let wide = b.pos.x.abs() + b.half.x - CAGE;
        let long = (b.half.z - CAGE).max(0.0);
        for x in [-wide, wide] {
            for z in [b.pos.z - long, b.pos.z + long] {
                let ball = (DVec3::new(x, max.y - CAGE, z), CAGE);
                if !out.contains(&ball) {
                    out.push(ball);
                }
            }
        }
    }
    out.extend(s.seats.iter().filter(|s| s.astride).map(|s| (s.pos + DVec3::Y * 0.72, HEAD)));
    out
}

/// Everything needed to carry on driving from here. Sent to whoever drives, for correction.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct RoverState {
    pub pose: Pose,
    /// Both parts along the axes of the frame, and `linear` that of the middle of its weight.
    pub vel: Velocity,
    /// How far each wheel is pushed up from where it stands at rest, metres: front left, front right, back.
    pub wheels: [f64; 4],
    /// Radians, positive to the left.
    pub steer: f64,
    /// Share of the battery left.
    pub charge: f64,
    /// 0 off, 1 head lamps, 2 the bar on the cage too.
    pub lamps: u8,
    /// Standing still, so that nothing needs working out.
    pub asleep: bool,
    /// How hard it hit something in this tick, m/s.
    pub knock: f64,
}

impl RoverState {
    pub fn new(pose: Pose) -> Self {
        Self { pose, vel: Velocity::default(), wheels: [0.0; 4], steer: 0.0, charge: 1.0, lamps: 0, asleep: false, knock: 0.0 }
    }

    /// Along its nose, m/s. Negative in reverse.
    pub fn speed(&self) -> f64 {
        self.vel.linear.dot(self.pose.forward())
    }
}

/// Close enough that the client's guess can stand.
pub fn rovers_agree(a: &RoverState, b: &RoverState) -> bool {
    a.pose.frame == b.pose.frame
        && a.pose.pos.distance(b.pose.pos) < 0.02
        && a.vel.linear.distance(b.vel.linear) < 0.05
        && a.vel.angular.distance(b.vel.angular) < 0.03
        && a.pose.rot.dot(b.pose.rot).abs() > 1.0 - 1.0e-6
        && (a.steer - b.steer).abs() < 0.01
        && (a.charge - b.charge).abs() < 0.01
        && a.lamps == b.lamps
}

impl RoverSpec {
    /// From nose to tail, metres.
    pub fn length(&self) -> f64 {
        self.shape.bounds.max.z - self.shape.bounds.min.z
    }

    pub fn seat(&self, name: &str) -> Option<&RoverSeat> {
        self.shape.seats.iter().find(|s| s.name == name)
    }

    /// Where the soles of someone in this seat are, as for the seats of ships.
    pub fn seat_pose(&self, name: &str, rover: &Pose) -> Option<Pose> {
        Some(Pose { pos: rover.pos + rover.rot * self.seat_at(name)?, ..*rover })
    }

    /// The same in the rover's own axes: on its floor, under the hips.
    pub fn seat_at(&self, name: &str) -> Option<DVec3> {
        self.seat(name).map(|s| DVec3 { y: s.floor, ..s.pos })
    }

    /// Which way the wheels must stand for it to turn like this, for one that is only watched.
    pub fn steer_from(&self, speed: f64, turning: f64) -> f64 {
        if speed.abs() < 0.3 {
            return 0.0;
        }
        let (long, lock) = (self.shape.wheels[2].hub.z - self.shape.wheels[0].hub.z, self.shape.steer_max_deg.to_radians());
        (long * turning / speed).atan().clamp(-lock, lock)
    }

    /// How far each wheel is pushed up where it stands now, as in `RoverState`.
    pub fn stand(&self, pose: &Pose, around: &Around) -> [f64; 4] {
        let springs = &self.shape.suspension;
        let mut foot = FootState::new(pose.frame, pose.pos, DVec3::Y, 0.0);
        foot.basis = pose.rot;
        let Some((space, cave)) = around.for_rover(&foot) else { return [0.0; 4] };
        self.shape.wheels.each_ref().map(|w| {
            let high = |t: Touch| (pose.pos + pose.rot * w.hub - t.at).dot(t.normal) / pose.up().dot(t.normal).max(0.2);
            feel(around, &space, cave, pose, w, springs).map_or(-springs.down, |t| (w.radius - high(t)).clamp(-springs.down, springs.up))
        })
    }

    /// Its body as boxes, for people and other rovers to bump into.
    pub fn solid<'a>(&'a self, pose: &'a Pose) -> impl Iterator<Item = (FrameId, Block)> + 'a {
        let wheels = self.shape.wheels.iter().map(|w| (w.hub, DVec3::new(w.width / 2.0, w.radius * 0.8, w.radius * 0.8)));
        let body = self.shape.solids.iter().map(|b| (b.pos, b.half));
        body.chain(wheels).map(|(at, half)| (pose.frame, Block { at: pose.pos + pose.rot * at, half, rot: pose.rot, point: None }))
    }

    /// Where the crate in this place on its bed stands.
    pub fn bed(&self, rover: &Pose, place: u8) -> Option<Pose> {
        self.shape.beds.get(usize::from(place)).map(|b| Pose { pos: rover.pos + rover.rot * b.pos, ..*rover })
    }

    /// Where it would stand if it were put down here, if it fits. `others` is what is solid of the other rovers.
    pub fn stand_at(&self, at: &Pose, around: &Around, others: &[(FrameId, Block)]) -> Option<Pose> {
        let mut foot = FootState::new(at.frame, at.pos, DVec3::Y, 0.0);
        foot.basis = at.rot;
        let (mut space, _) = around.for_rover(&foot)?;
        let near = others.iter().filter(|(f, b)| *f == at.frame && b.at.distance(at.pos) < 6.0);
        space.boxes.solids.extend(near.map(|(_, b)| Solid { centre: b.at, half: b.half, rot: b.rot, vel: DVec3::ZERO }));
        let up = at.up();
        // All four wheels on one floor, and nothing where its body goes.
        let floor = self.shape.wheels.iter().map(|w| {
            let over = at.pos + at.rot * DVec3 { y: 0.5, ..w.hub };
            space.ray(over, up * -1.5).map(|h| (over - h.point).dot(up))
        }).collect::<Option<Vec<_>>>()?;
        let (low, high) = floor.iter().fold((f64::MAX, f64::MIN), |(a, b), d| (a.min(*d), b.max(*d)));
        let pose = Pose { pos: at.pos + up * (0.5 - low + 0.02), ..*at };
        let clear = || self.balls(&pose).all(|(c, r)| space.push_out(Capsule { radius: r, height: r * 2.0 }, c, up).length() < 1e-3);
        (high - low < 0.05 && clear()).then_some(pose)
    }

    /// Its body as balls, in the frame it is in.
    pub fn balls<'a>(&'a self, pose: &'a Pose) -> impl Iterator<Item = (DVec3, f64)> + 'a {
        self.balls.iter().map(|(at, r)| (pose.pos + pose.rot * *at, *r))
    }

    /// Whether someone with their feet here can reach this seat, both in the same frame.
    pub fn in_reach(&self, seat: &str, rover: &Pose, feet: &Pose) -> bool {
        feet.frame == rover.frame && self.seat_pose(seat, rover).is_some_and(|s| Cabin::in_reach(feet.pos, s.pos))
    }

    /// Gets someone out of a rover: beside their own seat if there is room, else anywhere round it.
    pub fn get_out(&self, s: &mut FootState, seat: &str, rover: &Pose, around: &Around) -> bool {
        let Some(at) = self.seat(seat).map(|s| s.pos) else { return false };
        let side = if at.x < 0.0 { -1.0 } else { 1.0 };
        let wide = self.shape.bounds.max.x + FootState::RADIUS + 0.12;
        let (front, back) = (self.shape.bounds.min.z - 0.5, self.shape.bounds.max.z + 0.5);
        let spots = [(side * wide, at.z), (side * wide, at.z + 0.7), (side * wide, at.z - 0.7), (-side * wide, at.z), (-side * wide, at.z + 0.7), (0.0, back), (0.0, front), (side * (wide + 0.6), at.z), (-side * (wide + 0.6), at.z)];
        let mut outside = *s;
        outside.pos = rover.pos;
        let Some((space, _)) = around.for_rover(&outside) else { return false };
        let weight = space.surroundings(rover.pos + rover.up()).gravity;
        let up = if weight.length() > 0.1 { -weight.normalize() } else { rover.up() };
        for (x, z) in spots {
            let over = rover.pos + rover.rot * DVec3::new(x, 0.9, z) + up * 0.3;
            let floor = space.ray(over, up * -3.0).map(|h| h.point).filter(|p| (over - *p).dot(up) > 0.05);
            let ground = around.land_below(&Pose { pos: over, ..*rover }).filter(|g| g.height < 3.0).map(|g| over - up * g.height);
            let Some(pos) = [floor, ground].into_iter().flatten().max_by(|a, b| a.dot(up).total_cmp(&b.dot(up))) else { continue };
            let mut stood = *s;
            stood.basis = (DQuat::from_rotation_arc(rover.up(), up) * rover.rot).normalize();
            if tl_foot::get_up_at(&mut stood, &space, &Exit { pos: pos + up * 0.02, yaw: 0.0 }) && stood.pos.distance(pos) < 0.6 {
                *s = stood;
                return true;
            }
        }
        false
    }
}

/// Parts of a tick that springs and tyres are worked out in.
const PARTS: u32 = 4;
/// How far above its highest place a wheel looks for the ground: kerbs this high lift it at once.
const LOOK: f64 = 0.22;
const GRIP_FLOOR: f64 = 0.95;
const GRIP_LAND: f64 = 0.8;
/// Resistance to rolling, of the weight on a wheel.
const ROLLING: f64 = 0.03;
/// The same of its motors with the foot off the pedal, which slows it and holds it back downhill.
const MOTOR_BRAKE: f64 = 0.12;
/// Slower than this without a foot on the pedal and the brakes hold, m/s.
const CREEP: f64 = 0.6;
const STEER_RATE: f64 = 1.8;
/// Share of its strength that an empty one still drives with.
const LIMP: f64 = 0.15;
/// Most it is moved out of something in a tick, metres.
const PUSH: f64 = 0.4;
const JOULES: f64 = 3.6e6;
/// More than this is no push but being put elsewhere, m/s².
const HARDEST: f64 = 90.0;

/// What a wheel stands on: a flat piece of ground through `at`.
#[derive(Clone, Copy)]
struct Touch {
    at: DVec3,
    normal: DVec3,
    vel: DVec3,
    grip: f64,
}

/// The body while it is being moved: the middle of its weight, and how it turns.
struct Body {
    at: DVec3,
    rot: DQuat,
    vel: DVec3,
    spin: DVec3,
    mass: f64,
    /// Inverse inertia along its own axes.
    light: DVec3,
}

impl Body {
    fn turned(&self) -> DMat3 {
        let r = DMat3::from_quat(self.rot);
        r * DMat3::from_diagonal(self.light) * r.transpose()
    }
    fn speed(&self, arm: DVec3) -> DVec3 {
        self.vel + self.spin.cross(arm)
    }
    /// How much weight a push along `way` at this arm feels.
    fn felt(&self, inv: &DMat3, arm: DVec3, way: DVec3) -> f64 {
        let turn = arm.cross(way);
        1.0 / (1.0 / self.mass + turn.dot(*inv * turn))
    }
    fn push(&mut self, inv: &DMat3, arm: DVec3, impulse: DVec3) {
        self.vel += impulse / self.mass;
        self.spin += *inv * arm.cross(impulse);
    }
}

/// Moves a rover on by one tick. `input` is `None` with nobody at the wheel: the brakes are on then.
/// `load` is what it carries, kg, people included. `others` is what is solid of the other rovers.
pub fn step_rover(s: &mut RoverState, input: Option<&DriveInput>, spec: &RoverSpec, load: f64, around: &Around, others: &[(FrameId, Block)]) {
    let parked = DriveInput { brake: true, lamps: s.lamps, ..Default::default() };
    let input = input.unwrap_or(&parked);
    s.lamps = input.lamps.min(2);
    s.knock = 0.0;
    // Once a second it makes sure that what it stands on is still there.
    if s.asleep && input.throttle == 0.0 && !around.tick.0.is_multiple_of(u64::from(tl_core::TICK_HZ)) {
        steer(s, input, spec, DVec3::ZERO);
        return;
    }
    let woken = s.asleep;
    s.asleep = false;

    // People know how to find their way in and out of ships.
    let mut foot = FootState::new(s.pose.frame, s.pose.pos, DVec3::Y, 0.0);
    (foot.basis, foot.vel) = (s.pose.rot, s.vel.linear);
    around.settle_frame(&mut foot);
    if foot.frame != s.pose.frame {
        s.vel.angular = foot.basis * (s.pose.rot.inverse() * s.vel.angular);
        (s.pose, s.vel.linear) = (Pose { frame: foot.frame, pos: foot.pos, rot: foot.basis.normalize() }, foot.vel);
    }
    let Some((mut space, cave)) = around.for_rover(&foot) else { return };
    let near = others.iter().filter(|(f, b)| *f == s.pose.frame && b.at.distance(s.pose.pos) < 6.0);
    space.boxes.solids.extend(near.map(|(_, b)| Solid { centre: b.at, half: b.half, rot: b.rot, vel: DVec3::ZERO }));
    let round = space.surroundings(s.pose.pos + s.pose.up());
    let weight = round.gravity;
    steer(s, input, spec, weight);

    let d = &spec.drive;
    let mass = d.mass + load.max(0.0);
    let size = spec.shape.bounds.max - spec.shape.bounds.min;
    let part = |a: f64, b: f64| 12.0 / (mass * (a * a + b * b));
    let low = size.y * 0.6;
    let middle = DVec3::Y * d.weight_at;
    let mut body = Body {
        at: s.pose.pos + s.pose.rot * middle,
        rot: s.pose.rot,
        vel: s.vel.linear,
        spin: s.vel.angular,
        mass,
        light: DVec3::new(part(low, size.z), part(size.x, size.z), part(size.x, low)),
    };
    let touch = spec.shape.wheels.each_ref().map(|w| feel(around, &space, cave, &s.pose, w, &spec.shape.suspension));
    let was = (body.at, body.rot);
    let used = roll(s, &mut body, input, spec, &touch, weight, round.air_density);
    s.charge = (s.charge - used / (d.battery * JOULES)).max(0.0);

    stop(s, &mut body, spec, was, around, &space, cave);

    s.pose.rot = body.rot.normalize();
    s.pose.pos = body.at - s.pose.rot * middle;
    s.vel = Velocity { linear: body.vel, angular: body.spin };
    let held = input.throttle == 0.0 && touch.iter().flatten().count() >= 3;
    if held && body.vel.length() < 0.03 && body.spin.length() < 0.03 {
        (s.vel, s.asleep) = (Velocity::default(), true);
        if woken {
            // Or looking now and then would let it creep down a slope.
            (s.pose.pos, s.pose.rot) = (was.0 - was.1 * middle, was.1);
        }
    }
}

/// Turns the front wheels. The faster it goes, the less: no further than the tyres can hold.
fn steer(s: &mut RoverState, input: &DriveInput, spec: &RoverSpec, weight: DVec3) {
    let long = spec.shape.wheels[2].hub.z - spec.shape.wheels[0].hub.z;
    let lock = spec.shape.steer_max_deg.to_radians();
    let v2 = s.speed().powi(2).max(0.01);
    let most = (long * GRIP_LAND * weight.length().max(1.0) / v2).atan().min(lock);
    let want = input.steer * most;
    s.steer += (want - s.steer).clamp(-STEER_RATE * TICK_DT, STEER_RATE * TICK_DT);
}

/// What one wheel stands on, if it reaches anything.
fn feel(around: &Around, space: &Space, cave: bool, pose: &Pose, w: &Wheel, springs: &Springs) -> Option<Touch> {
    let r = w.width / 2.0;
    let up = pose.up();
    let foot = pose.pos + pose.rot * DVec3 { y: w.hub.y - w.radius, ..w.hub };
    let from = foot + up * (springs.up + LOOK + r);
    let far = springs.up + LOOK + springs.down + 0.25;
    let solid = space.sweep(Capsule { radius: r, height: r * 2.0 }, from, up, -up * far).filter(|h| h.normal.dot(up) > 0.3);
    let solid = solid.map(|h| {
        let grip = if cave { GRIP_LAND } else { GRIP_FLOOR };
        // On an edge, such as the end of a ramp, it stands on what begins there. The edge itself would push it back.
        let on = h.point - h.normal.reject_from_normalized(up).normalize_or_zero() * 0.03;
        let face = (h.normal.dot(up) < 0.95).then(|| space.ray(on + up * 0.06, up * -0.12)).flatten().map(|f| f.normal).filter(|n| n.dot(up) > h.normal.dot(up));
        (h.fraction * far, Touch { at: from - up * (h.fraction * far + r), normal: face.unwrap_or(h.normal), vel: h.surface_velocity, grip })
    });
    let land = (!cave).then(|| around.land_below(&Pose { pos: from, ..*pose })).flatten().filter(|g| g.normal.dot(up) > 0.3).and_then(|g| {
        // Straight down is not along its own down on a slope.
        let down = pose_down(around, pose);
        let at = from + down * g.height;
        let along = (from - at).dot(g.normal) / up.dot(g.normal);
        (along - r < far).then_some((along - r, Touch { at: from - up * along, normal: g.normal, vel: DVec3::ZERO, grip: GRIP_LAND }))
    });
    [solid, land].into_iter().flatten().min_by(|a, b| a.0.total_cmp(&b.0)).map(|t| t.1)
}

/// Towards the middle of the moon, along which heights are measured.
fn pose_down(around: &Around, pose: &Pose) -> DVec3 {
    around.down(pose).unwrap_or(-pose.up())
}

/// Springs, motors, brakes and tyres. Gives the joules used.
fn roll(s: &mut RoverState, body: &mut Body, input: &DriveInput, spec: &RoverSpec, touch: &[Option<Touch>; 4], weight: DVec3, air: f64) -> f64 {
    let d = &spec.drive;
    let dt = TICK_DT / f64::from(PARTS);
    let springs = &spec.shape.suspension;
    let share = body.mass / 4.0;
    let pace = d.bounce * std::f64::consts::TAU;
    let (stiff, damp) = (share * pace * pace, 2.0 * d.damping * pace * share);
    let middle = DVec3::Y * d.weight_at;
    let strength = if s.charge > 0.0 { 1.0 } else { LIMP };
    let mut used = 0.0;
    for _ in 0..PARTS {
        body.vel += weight * dt;
        body.vel -= body.vel * (0.5 * 1.3 * air * body.vel.length() / body.mass * dt).min(0.5);
        let up = body.rot * DVec3::Y;
        let inv = body.turned();
        let mut press = [0.0; 4];
        for (i, w) in spec.shape.wheels.iter().enumerate() {
            s.wheels[i] = -springs.down;
            let Some(t) = touch[i] else { continue };
            let hub = body.rot * (w.hub - middle);
            let high = (body.at + hub - t.at).dot(t.normal) / up.dot(t.normal).max(0.2);
            let squeeze = w.radius - high;
            if squeeze < -springs.down {
                continue;
            }
            s.wheels[i] = squeeze.min(springs.up);
            let arm = hub - up * high;
            let closing = -(body.speed(arm) - t.vel).dot(up);
            // Set up for the weight here, so that it stands at the same height on every moon.
            let stand = share * -weight.dot(up);
            // A step lifts it, but does not throw it.
            let over = if closing < -1.0 { 0.0 } else { (squeeze - springs.up).max(0.0) };
            let force = (stand + stiff * (squeeze + over * 8.0) + damp * closing).clamp(0.0, share * HARDEST);
            press[i] = force;
            body.push(&inv, arm, t.normal * (force * dt));
        }
        let speed = body.vel.dot(body.rot * DVec3::NEG_Z);
        let against = input.throttle * speed < 0.0 && speed.abs() > 0.3;
        let top = if input.throttle < 0.0 { d.reverse_speed } else { d.top_speed };
        let ease = ((top - speed.abs()) / 1.5).clamp(0.0, 1.0);
        let pull = input.throttle * d.drive.min(d.power / speed.abs().max(1.0)) * ease * strength;
        let holding = input.brake || against || (input.throttle == 0.0 && speed.abs() < CREEP);
        let on = press.iter().filter(|p| **p > 0.0).count().max(1) as f64;
        if !holding {
            used += (pull * speed).abs().max(pull.abs() * 0.3) * dt / 0.85;
        }
        for turn in 0..2 {
            for (i, w) in spec.shape.wheels.iter().enumerate() {
                let Some(t) = touch[i].filter(|_| press[i] > 0.0) else { continue };
                let hub = body.rot * (w.hub - middle);
                let arm = hub - up * (w.radius - s.wheels[i]);
                let way = body.rot * DQuat::from_rotation_y(if w.steers { s.steer } else { 0.0 }) * DVec3::NEG_Z;
                let ahead = way.reject_from_normalized(t.normal).normalize_or_zero();
                let side = ahead.cross(t.normal);
                let slip = body.speed(arm) - t.vel;
                let halt = |way: DVec3| -slip.dot(way) * body.felt(&inv, arm, way) * 0.5;
                let most = t.grip * press[i] * dt * 0.5;
                let along = if holding {
                    let brakes = d.brakes / on * dt * 0.5;
                    halt(ahead).clamp(-brakes, brakes)
                } else {
                    let drag = (ROLLING + if input.throttle == 0.0 { MOTOR_BRAKE } else { 0.0 }) * press[i] * dt * 0.5;
                    pull / on * dt * 0.5 + halt(ahead).clamp(-drag, drag)
                };
                let push = (ahead * along + side * halt(side)).clamp_length_max(most);
                body.push(&inv, arm, push);
            }
            _ = turn;
        }
        if press.iter().all(|p| *p == 0.0) && weight.length() > 0.1 {
            // In the air its gyros keep it level, for landing on its wheels.
            let tilt = up.cross(-weight.normalize());
            body.spin += (tilt * 5.0 - body.spin * 2.5).clamp_length_max(4.0) * dt;
        }
        body.at += body.vel * dt;
        body.rot = (DQuat::from_scaled_axis(body.spin * dt) * body.rot).normalize();
    }
    used
}

/// Keeps the body out of walls, rocks and the ground.
fn stop(s: &mut RoverState, body: &mut Body, spec: &RoverSpec, was: (DVec3, DQuat), around: &Around, space: &Space, cave: bool) {
    let middle = DVec3::Y * spec.drive.weight_at;
    let up = body.rot * DVec3::Y;
    let gone = body.at - was.0;
    // So fast that a ball could be through a thin wall within the tick.
    if gone.length() > 0.2 {
        let first = spec.balls.iter().filter_map(|(at, r)| {
            let from = was.0 + was.1 * (*at - middle);
            space.sweep(Capsule { radius: *r, height: r * 2.0 }, from, up, gone).filter(|h| h.normal.dot(up) < 0.5 && h.normal.dot(gone) < 0.0)
        });
        if let Some(h) = first.min_by(|a, b| a.fraction.total_cmp(&b.fraction)) {
            body.at = was.0 + gone * h.fraction + h.normal * 0.002;
            let into = (body.vel - h.surface_velocity).dot(h.normal).min(0.0);
            s.knock = s.knock.max(-into);
            body.vel -= h.normal * into * 1.1;
        }
    }
    let inv = body.turned();
    let mut moved = DVec3::ZERO;
    for (at, r) in &spec.balls {
        let arm = body.rot * (*at - middle);
        let centre = body.at + arm + moved;
        let mut push = space.push_out(Capsule { radius: *r, height: r * 2.0 }, centre, up);
        if !cave {
            let here = Pose { frame: s.pose.frame, pos: centre, rot: DQuat::IDENTITY };
            if let Some(g) = around.land_below(&here) {
                let deep = r - g.height * around.down(&here).map_or(1.0, |d| -d.dot(g.normal));
                if deep > push.dot(g.normal).max(1e-4) {
                    push = g.normal * deep;
                }
            }
        }
        let deep = push.length();
        if deep < 1e-4 {
            continue;
        }
        let normal = push / deep;
        moved += push.clamp_length_max(PUSH);
        let arm = arm - normal * *r;
        let slip = body.speed(arm);
        let into = slip.dot(normal);
        if into < 0.0 {
            s.knock = s.knock.max(-into);
            let j = -1.1 * into * body.felt(&inv, arm, normal);
            let along = slip - normal * into;
            let scrape = along.normalize_or_zero();
            let rub = (along.length() * body.felt(&inv, arm, scrape.try_normalize().unwrap_or(normal))).min(0.35 * j);
            body.push(&inv, arm, normal * j - scrape * rub);
        }
    }
    body.at += moved.clamp_length_max(PUSH);
}

/// Puts an overturned rover on its wheels, a little above where it lies.
pub fn set_right(s: &mut RoverState, around: &Around) {
    let here = FootState::new(s.pose.frame, s.pose.pos, DVec3::Y, 0.0);
    let Some((space, _)) = around.for_rover(&here) else { return };
    let weight = space.surroundings(s.pose.pos).gravity;
    if weight.length() < 0.1 {
        return;
    }
    let up = -weight.normalize();
    let middle = s.pose.pos + s.pose.up() * 0.9;
    let nose = s.pose.forward().reject_from_normalized(up).try_normalize().unwrap_or_else(|| up.any_orthonormal_vector());
    s.pose.rot = DQuat::from_mat3(&DMat3::from_cols(nose.cross(up), up, -nose)).normalize();
    let high = around.land_below(&Pose { pos: middle, ..s.pose }).map_or(0.9, |g| g.height);
    s.pose.pos = middle + up * (0.35 - high.min(0.9));
    (s.vel, s.asleep) = (Velocity::default(), false);
}

/// Whether it lies on its side or its roof.
pub fn overturned(s: &RoverState, around: &Around) -> bool {
    around.down(&s.pose).is_some_and(|d| s.pose.up().dot(d) > -0.5)
}

impl Around<'_> {
    /// The land under a place, in its frame.
    fn land_below(&self, at: &Pose) -> Option<tl_flight::Ground> {
        land_under(self.world, at, self.tick)
    }

    /// The way things fall here, unit length. `None` where nothing does.
    fn down(&self, at: &Pose) -> Option<DVec3> {
        if matches!(at.frame, FrameId::Interior(_)) {
            return Some(DVec3::NEG_Y);
        }
        let mut env = self.world.calm(&Pose { rot: DQuat::IDENTITY, ..*at }, self.tick);
        crate::scene::indoors(self.world, &Pose { rot: DQuat::IDENTITY, ..*at }, &mut env, self.tick);
        (env.gravity.length() > 0.1).then(|| env.gravity.normalize())
    }
}
