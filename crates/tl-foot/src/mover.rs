use crate::{Capsule, Climb, Collision, Exit, FootInput, FootState, Hit, Ladder};
use glam::{DQuat, DVec3};
use std::f64::consts::{PI, TAU};
use tl_core::{person::Stance, EntityId, Pose};

const WALK: f64 = 1.5;
const RUN: f64 = 5.5;
const CROUCH: f64 = 1.0;
const ACCEL: f64 = 14.0;
const BRAKE: f64 = 20.0;
const AIR_ACCEL: f64 = 3.0;
/// Take-off speed: 0.5 m at Earth weight, higher where weight is less.
const JUMP: f64 = 3.13;
const LATE_JUMP: f64 = 0.12;
const STEP: f64 = 0.42;
/// How far a wall that leans can hold someone off the floor beside it with their feet still on it.
const HELD: f64 = 0.15;
/// Most that someone slides off such a wall in one tick.
const DROP: f64 = 0.3;
/// Upward part of a floor's normal. A shade past 45 degrees.
const WALKABLE: f64 = 0.695;
/// Gap kept from every surface.
const SKIN: f64 = 0.005;

/// Weight below which people float, and above which they stop floating.
const FLOAT_BELOW: f64 = 0.30;
const FLOAT_UNTIL: f64 = 0.35;
const FLOAT_SPEED: f64 = 3.0;
const FLOAT_ACCEL: f64 = 3.0;
const ROLL_RATE: f64 = 1.5;
/// Running with the jets, and how hard they pull someone home.
const FLOAT_RUN: f64 = 7.0;
const HOME_ACCEL: f64 = 5.0;
/// Hand over hand along a hull, and how far from it the middle of the body hangs.
const HAUL: f64 = 1.2;
const ARM: f64 = 0.55;
/// Most the body turns in one tick when floating. A faster view leads and the body follows.
const MAX_TURN: f64 = 0.17;
/// Most that turning may shove the body off a wall in one tick. Past this it does not turn.
const MAX_SHOVE: f64 = 0.11;
const RIGHTING_RATE: f64 = 3.5;

/// Water depth at the feet: swimming starts, swimming ends, and where the head is just out.
const SWIM_FROM: f64 = 1.3;
const SWIM_UNTIL: f64 = 1.15;
const SWIM_LEVEL: f64 = 1.55;

const CLIMB: f64 = 0.9;
const MANTLE: f64 = 2.0;
/// Loads over this, in kilograms, rule out running, ladders and pulling up.
const HEAVY: f64 = 20.0;
/// What such a load leaves of a jump, of a push in zero-g and of a stroke in water.
const LADEN: f64 = 0.6;
const MAX_PITCH: f64 = 1.55;

/// Moves a person by one tick. Call at `TICK_HZ`.
///
/// The view turns by the change in `input.yaw` and `input.pitch` since the last tick, so clients
/// send running totals and never clamp or reset them. A step up or down moves `pos` by at most
/// 0.36 m in one tick beyond what the speed allows; cameras should smooth that.
pub fn step(state: &mut FootState, input: &FootInput, space: &dyn Collision, dt: f64) {
    if !(dt > 0.0 && dt.is_finite()) || !state.pos.is_finite() {
        return;
    }
    repair(state);
    let mut mover = Mover {
        s: state,
        space,
        dt,
    };
    mover.tick(input);
}

/// Takes hold of a ladder. False if hands are full or the person is seated.
pub fn grab_ladder(state: &mut FootState, ladder: Ladder) -> bool {
    if state.stance == Stance::Seated || state.laden {
        return false;
    }
    state.climb = Some(Climb::Ladder(ladder));
    state.stance = Stance::Climb;
    state.grounded = false;
    state.floor_vel = DVec3::ZERO;
    true
}

/// Puts a person in a seat. `pose` is where the soles go, facing -Z.
pub fn sit(state: &mut FootState, pose: Pose) {
    state.frame = pose.frame;
    state.pos = pose.pos;
    state.basis = pose.rot.normalize();
    state.vel = DVec3::ZERO;
    state.floor_vel = DVec3::ZERO;
    (state.body_yaw, state.look_yaw, state.look_pitch) = (0.0, 0.0, 0.0);
    state.height = FootState::CROUCH_HEIGHT;
    state.stance = Stance::Seated;
    state.grounded = false;
    state.climb = None;
}

/// Gets a seated person up at this one spot, if there is room. Unlike [`leave_seat`] it looks nowhere else.
pub fn get_up_at(state: &mut FootState, space: &dyn Collision, exit: &Exit) -> bool {
    state.stance == Stance::Seated && stand_at(state, space, exit.pos, exit.yaw)
}

/// Gets up at the first free exit, else at a free spot nearby that is in plain sight of the seat.
/// `Exit::yaw` is measured from the seat's facing. Stays seated and returns false if there is no room.
pub fn leave_seat(state: &mut FootState, space: &dyn Collision, exits: &[Exit]) -> bool {
    if state.stance != Stance::Seated {
        return false;
    }
    let up = state.up();
    if exits.iter().any(|e| stand_at(state, space, e.pos, e.yaw)) {
        return true;
    }
    let chest = state.pos + up * 0.9;
    for need_floor in [true, false] {
        for ring in 1..=6 {
            for rise in [0.05, 0.35, -0.3] {
                for k in 0..12 {
                    // Sideways first, then round towards front and back.
                    let turn = f64::from(k / 2 + 1) * PI / 6.0
                        * if k % 2 == 0 { 1.0 } else { -1.0 }
                        + PI / 3.0;
                    let dir = state.basis * DQuat::from_rotation_y(turn) * DVec3::NEG_Z;
                    let pos = state.pos + dir * (0.3 * f64::from(ring)) + up * rise;
                    let seen = space.ray(chest, pos + up * 0.9 - chest).is_none();
                    let floor = || {
                        space
                            .ray(pos + up * 0.3, up * -1.0)
                            .is_some_and(|h| h.normal.dot(up) > WALKABLE)
                    };
                    if seen && (!need_floor || floor()) && stand_at(state, space, pos, 0.0) {
                        return true;
                    }
                }
            }
        }
    }
    false
}

fn stand_at(state: &mut FootState, space: &dyn Collision, pos: DVec3, yaw: f64) -> bool {
    let weight = weight_at(space, pos);
    let basis = state.basis * DQuat::from_rotation_y(yaw);
    let floating = weight.length() < FLOAT_BELOW;
    let basis = if floating {
        basis
    } else {
        DQuat::from_rotation_arc(basis * DVec3::Y, -weight.normalize()) * basis
    }
    .normalize();
    let up = basis * DVec3::Y;
    for height in [FootState::STAND_HEIGHT, FootState::CROUCH_HEIGHT] {
        let shape = Capsule {
            radius: FootState::RADIUS,
            height,
        };
        let centre = pos + up * (height * 0.5 + SKIN);
        let moved = space.push_out(shape, centre, up);
        if moved.length() > 0.05 || !clear(space, shape, centre + moved, up) {
            continue;
        }
        state.pos = pos + up * SKIN + moved;
        state.basis = basis;
        state.height = height;
        (state.body_yaw, state.look_yaw, state.look_pitch) = (0.0, 0.0, 0.0);
        state.vel = DVec3::ZERO;
        state.air_time = LATE_JUMP;
        state.grounded = false;
        state.stance = if floating {
            Stance::Float
        } else if height < FootState::STAND_HEIGHT {
            Stance::Crouch
        } else {
            Stance::Stand
        };
        return true;
    }
    false
}

/// Takes a crate in both hands. The suit takes the weight, so they walk as fast as ever.
/// Lets go of a ladder if it is heavy.
pub fn pick_up(state: &mut FootState, item: EntityId, mass: f64) {
    state.carrying = Some(item);
    state.laden = mass.is_nan() || mass > HEAVY;
    if state.laden && matches!(state.climb, Some(Climb::Ladder(_))) {
        state.climb = None;
        state.stance = Stance::Fall;
    }
}

pub fn put_down(state: &mut FootState) -> Option<EntityId> {
    state.laden = false;
    state.carrying.take()
}

/// The share of their push left for anything but walking.
fn strength(s: &FootState) -> f64 {
    if s.laden {
        s.speed_scale * LADEN
    } else {
        s.speed_scale
    }
}

fn repair(s: &mut FootState) {
    for v in [&mut s.vel, &mut s.floor_vel] {
        if !v.is_finite() {
            *v = DVec3::ZERO;
        }
    }
    s.basis = if s.basis.is_finite() && s.basis.length_squared() > 1e-6 {
        s.basis.normalize()
    } else {
        DQuat::IDENTITY
    };
    for a in [
        &mut s.body_yaw,
        &mut s.look_yaw,
        &mut s.look_pitch,
        &mut s.last_input_yaw,
        &mut s.last_input_pitch,
    ] {
        *a = finite(*a);
    }
    s.speed_scale = if s.speed_scale.is_finite() {
        s.speed_scale.clamp(0.0, 2.0)
    } else {
        1.0
    };
    s.height = if s.height.is_finite() {
        s.height
            .clamp(FootState::CROUCH_HEIGHT, FootState::STAND_HEIGHT)
    } else {
        1.8
    };
    s.air_time = finite(s.air_time);
}

fn finite(x: f64) -> f64 {
    if x.is_finite() {
        x
    } else {
        0.0
    }
}

fn wrap(a: f64) -> f64 {
    (a + PI).rem_euclid(TAU) - PI
}

fn toward(from: DVec3, to: DVec3, most: f64) -> DVec3 {
    let d = to - from;
    if d.length() <= most {
        to
    } else {
        from + d.normalize() * most
    }
}

fn flat(v: DVec3, up: DVec3) -> DVec3 {
    v - up * v.dot(up)
}

fn smooth(t: f64) -> f64 {
    let t = t.clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

fn weight_at(space: &dyn Collision, at: DVec3) -> DVec3 {
    let g = space.surroundings(at).gravity;
    if g.is_finite() {
        g
    } else {
        DVec3::ZERO
    }
}

fn clear(space: &dyn Collision, shape: Capsule, centre: DVec3, up: DVec3) -> bool {
    space.push_out(shape, centre, up).length() < 1e-3
}

/// Repeats `push_out` until clear. `None` if it is wedged.
fn settle(space: &dyn Collision, shape: Capsule, mut centre: DVec3, up: DVec3) -> Option<DVec3> {
    for _ in 0..4 {
        let push = space.push_out(shape, centre, up);
        if !push.is_finite() {
            return None;
        }
        centre += push;
        if push.length() < 1e-3 {
            return Some(centre);
        }
    }
    None
}

/// The part of `v` that goes into none of `planes`.
fn clip(v: DVec3, planes: &[DVec3]) -> DVec3 {
    let ok = |c: DVec3| planes.iter().all(|p| c.dot(*p) >= -1e-9);
    if ok(v) {
        return v;
    }
    let mut best = DVec3::ZERO;
    let mut consider = |c: DVec3| {
        if ok(c) && c.dot(v) > best.dot(v) {
            best = c;
        }
    };
    for (i, p) in planes.iter().enumerate() {
        consider(v - *p * v.dot(*p));
        for q in &planes[..i] {
            if let Some(crease) = p.cross(*q).try_normalize() {
                consider(crease * v.dot(crease));
            }
        }
    }
    best
}

/// A horizontal move turned to run along a slope, same length.
fn along_slope(v: DVec3, normal: DVec3, up: DVec3) -> DVec3 {
    let v = flat(v, up);
    let turned = v - up * (v.dot(normal) / normal.dot(up));
    turned.normalize_or_zero() * v.length()
}

struct Floor {
    centre: DVec3,
    normal: DVec3,
    vel: DVec3,
    point: DVec3,
}

/// Input that has been checked, with the view already turned.
struct Wish {
    /// As in `FootInput`, length at most 1, jump and crouch not included.
    dir: DVec3,
    jump: bool,
    lift: f64,
    run: bool,
    crouch: bool,
}

struct Mover<'a> {
    s: &'a mut FootState,
    space: &'a dyn Collision,
    dt: f64,
}

impl Mover<'_> {
    fn tick(&mut self, input: &FootInput) {
        let dyaw = wrap(finite(input.yaw) - self.s.last_input_yaw);
        let dpitch = wrap(finite(input.pitch) - self.s.last_input_pitch);
        self.s.last_input_yaw = finite(input.yaw);
        self.s.last_input_pitch = finite(input.pitch);
        let dir = if input.move_dir.is_finite() {
            input.move_dir.clamp_length_max(1.0)
        } else {
            DVec3::ZERO
        };
        let wish = Wish {
            dir,
            jump: input.jump && !self.s.jump_held,
            lift: f64::from(u8::from(input.jump)) - f64::from(u8::from(input.crouch)),
            run: input.run,
            crouch: input.crouch,
        };
        self.s.jump_held = input.jump;
        self.s.landed_at = 0.0;
        self.s.holding = false;

        if self.s.stance == Stance::Seated {
            self.look(dyaw, dpitch);
            self.s.look_yaw = self.s.look_yaw.clamp(-2.4, 2.4);
            self.s.vel = DVec3::ZERO;
            return;
        }
        let around = self.space.surroundings(self.s.pos);
        let gravity = weight_at(self.space, self.s.pos);
        let limit = if self.s.stance == Stance::Float {
            FLOAT_UNTIL
        } else {
            FLOAT_BELOW
        };
        let up = if gravity.length() < limit {
            None
        } else {
            Some(-gravity.normalize())
        };

        match self.s.climb {
            Some(Climb::Ladder(ladder)) => {
                self.look(dyaw, dpitch);
                return self.ladder(ladder, &wish, up);
            }
            Some(Climb::Mantle { from, to, t }) => {
                self.look(dyaw, dpitch);
                return self.mantle(from, to, t);
            }
            None => {}
        }
        let Some(up) = up else {
            let roll = finite(input.roll).clamp(-1.0, 1.0) * ROLL_RATE * self.dt;
            let turn = DQuat::from_rotation_y(dyaw)
                * DQuat::from_rotation_x(dpitch)
                * DQuat::from_rotation_z(roll);
            let rest = around.rest.filter(|r| r.is_finite());
            self.float(&wish, turn, rest, input, &around);
            return self.drag(&around);
        };
        self.look(dyaw, dpitch);
        let (depth, flow) = match around.water {
            Some(w) if w.depth.is_finite() && w.flow.is_finite() => (w.depth.max(0.0), w.flow),
            _ => (0.0, DVec3::ZERO),
        };
        let swims = depth
            > if self.s.stance == Stance::Swim {
                SWIM_UNTIL
            } else {
                SWIM_FROM
            };
        self.right_up(up, !self.s.grounded || swims);
        self.unstick();
        if swims {
            self.swim(&wish, up, depth, flow);
        } else {
            self.walk(&wish, up, gravity.length(), depth, flow);
            if !self.s.grounded {
                self.drag(&around);
            }
        }
    }

    fn look(&mut self, dyaw: f64, dpitch: f64) {
        self.s.look_yaw = wrap(self.s.look_yaw + dyaw);
        self.s.look_pitch = (self.s.look_pitch + dpitch).clamp(-MAX_PITCH, MAX_PITCH);
    }

    fn set_centre(&mut self, centre: DVec3) {
        self.s.pos = centre - self.s.up() * (self.s.height * 0.5);
    }

    fn sweep(&self, centre: DVec3, delta: DVec3) -> Option<Hit> {
        self.space
            .sweep(self.s.capsule(), centre, self.s.up(), delta)
            .filter(|h| h.fraction.is_finite() && h.normal.is_normalized())
    }

    /// Moves in a straight line, stopping short of the first surface.
    fn advance(&self, centre: DVec3, delta: DVec3) -> (DVec3, Option<Hit>) {
        match self.sweep(centre, delta) {
            None => (centre + delta, None),
            Some(h) => {
                let len = delta.length();
                (
                    centre + delta / len * (h.fraction * len - SKIN).max(0.0),
                    Some(h),
                )
            }
        }
    }

    /// Lowest point of the capsule's bottom ball, and that ball's middle.
    fn sole(&self, centre: DVec3, up: DVec3) -> (DVec3, DVec3) {
        let arm = self.s.up() * (self.s.height * 0.5 - FootState::RADIUS);
        let ball = centre - arm * if arm.dot(up) >= 0.0 { 1.0 } else { -1.0 };
        (ball - up * FootState::RADIUS, ball)
    }

    /// Turns the whole body, about its middle or its soles, moving it out of whatever that puts it in.
    fn turn_to(&mut self, basis: DQuat, height: f64, about_middle: bool) -> bool {
        let up = basis * DVec3::Y;
        let centre = if about_middle {
            self.s.centre()
        } else {
            self.s.pos + up * (height * 0.5)
        };
        let shape = Capsule {
            radius: FootState::RADIUS,
            height,
        };
        let Some(clear) = settle(self.space, shape, centre, up) else {
            return false;
        };
        if (clear - centre).length() > MAX_SHOVE {
            return false;
        }
        self.s.basis = basis.normalize();
        self.s.height = height;
        self.set_centre(clear);
        true
    }

    /// Turns the body's up towards `up` by the smallest rotation, over several ticks if it is far off.
    fn right_up(&mut self, up: DVec3, about_middle: bool) {
        let now = self.s.up();
        let axis = now.cross(up);
        let angle = axis.length().atan2(now.dot(up));
        if angle < 1e-9 {
            return;
        }
        let axis = axis.try_normalize().unwrap_or(self.s.basis * DVec3::X);
        let turn = DQuat::from_axis_angle(axis, angle.min(RIGHTING_RATE * self.dt));
        let basis = turn * self.s.basis;
        let about_middle = about_middle || angle > 0.05;
        if !self.turn_to(basis, self.s.height, about_middle) {
            self.turn_to(basis, FootState::CROUCH_HEIGHT, true);
        }
    }

    /// Gets clear of anything that has moved into the person.
    fn unstick(&mut self) {
        let (shape, centre, up) = (self.s.capsule(), self.s.centre(), self.s.up());
        if let Some(c) = settle(self.space, shape, centre, up) {
            return self.set_centre(c);
        }
        let small = Capsule {
            height: FootState::CROUCH_HEIGHT,
            ..shape
        };
        let feet = self.s.pos + up * (small.height * 0.5);
        for start in [feet, centre] {
            if let Some(c) = settle(self.space, small, start, up) {
                self.s.height = small.height;
                return self.set_centre(c);
            }
        }
        for ring in 1..=8 {
            for k in 0..14 {
                let around =
                    self.s.basis * DQuat::from_rotation_y(f64::from(k) * TAU / 12.0) * DVec3::NEG_Z;
                let dir = [around, up, -up][(k - 11).max(0) as usize];
                let at = centre + dir * (0.125 * f64::from(ring));
                if clear(self.space, small, at, up) && self.space.ray(centre, at - centre).is_none()
                {
                    self.s.height = small.height;
                    return self.set_centre(at);
                }
            }
        }
    }

    /// Moves by `delta`, sliding along what it meets and taking the same bites out of `vel`.
    /// With `feet`, steep surfaces act as upright walls and low ones are stepped onto.
    /// Returns how many surfaces it met.
    fn slide(&mut self, delta: DVec3, vel: &mut DVec3, feet: Option<DVec3>) -> usize {
        let mut centre = self.s.centre();
        let (mut rest, mut planes, mut n) = (delta, [DVec3::ZERO; 6], 0);
        let mut steps = 2;
        while n < planes.len() && rest.length_squared() > 1e-16 {
            let (to, hit) = self.advance(centre, rest);
            let Some(hit) = hit else {
                centre = to;
                break;
            };
            let began = centre;
            rest -= to - centre;
            centre = to;
            let mut normal = hit.normal;
            if let Some(up) = feet {
                if normal.dot(up) >= WALKABLE {
                    rest = along_slope(rest, normal, up);
                    // A hair higher, or a floor that bends up would stop them again at once, and again.
                    centre = self.advance(centre, up * (SKIN * 2.0)).0;
                } else {
                    if steps > 0 {
                        steps -= 1;
                        if let Some((to, gone)) = self.step_up(centre, rest, up) {
                            rest = flat(rest, up);
                            rest -= rest.normalize_or_zero() * gone;
                            centre = to;
                            continue;
                        }
                    }
                    normal = flat(normal, up).try_normalize().unwrap_or(normal);
                    if (to - began).length() < 1e-5 {
                        // Held where they were, as between a floor and a wall that leans over it: a hair off it.
                        centre = self.advance(centre, normal * (SKIN * 2.0)).0;
                    }
                }
            }
            planes[n] = normal;
            n += 1;
            rest = clip(rest, &planes[..n]);
            if let Some(up) = feet.filter(|_| rest.dot(hit.normal) < -1e-9 && normal != hit.normal) {
                // Downhill past a low edge, or uphill under an overhang: along it on the level, or they stick to it.
                rest = flat(rest, up);
            }
            let floor = feet.is_some_and(|up| normal.dot(up) >= WALKABLE);
            if !floor {
                *vel = clip(*vel - hit.surface_velocity, &planes[n - 1..n]) + hit.surface_velocity;
            }
        }
        self.set_centre(centre);
        n
    }

    /// Up, over and down. Gives the new middle and how far along it went.
    fn step_up(&self, centre: DVec3, rest: DVec3, up: DVec3) -> Option<(DVec3, f64)> {
        let ahead = flat(rest, up);
        if ahead.length() < 1e-4 {
            return None;
        }
        let (high, _) = self.advance(centre, up * (STEP + SKIN * 2.0));
        let (over, _) = self.advance(high, ahead);
        let gone = (over - high).length();
        let rise = (high - centre).dot(up);
        if gone < 1e-3 || rise < SKIN {
            return None;
        }
        let Some(floor) = self.floor(over, up, rise) else {
            return self
                .sweep(over, up * -rise)
                .is_none()
                .then(|| (over - up * rise, gone));
        };
        let tall = (floor.point - self.sole(centre, up).0).dot(up);
        (tall <= STEP + SKIN).then_some((floor.centre, gone))
    }

    /// Something to stand on within `reach` below.
    fn floor(&self, centre: DVec3, up: DVec3, reach: f64) -> Option<Floor> {
        let hit = self.sweep(centre, up * -reach)?;
        let centre = centre - up * (hit.fraction * reach - SKIN).max(0.0);
        let floor = |normal, h: Hit| {
            Some(Floor {
                centre,
                normal,
                vel: h.surface_velocity,
                point: h.point,
            })
        };
        let slant = hit.normal.dot(up);
        if slant > 0.9999 {
            return floor(hit.normal, hit);
        }
        // Touching off-centre: a slope, or the edge of something flat. Look just inside the edge.
        let inward = -flat(hit.normal, up).normalize_or_zero();
        let top = self
            .space
            .ray(hit.point + up * 0.05 + inward * 0.02, up * -0.1);
        let top = top.filter(|h| h.fraction > 0.0 && h.normal.dot(up) >= WALKABLE);
        if slant >= WALKABLE {
            return floor(top.map_or(hit.normal, |h| h.normal), hit);
        }
        let (_, ball) = self.sole(centre, up);
        let below = |far: f64| {
            let h = self.space.ray(ball, up * -(FootState::RADIUS + far))?;
            (h.normal.dot(up) >= WALKABLE).then_some(h)
        };
        if let Some(h) = below(SKIN * 3.0) {
            return floor(h.normal, h);
        }
        let top = top?;
        let out = flat(hit.point - ball, up).length();
        (out < 0.2 || below(STEP + 0.05).is_some()).then_some(())?;
        floor(
            top.normal,
            Hit {
                surface_velocity: hit.surface_velocity,
                ..hit
            },
        )
    }

    /// What someone who walks stands on.
    fn footing(&self, up: DVec3) -> Option<Floor> {
        self.floor(self.s.centre(), up, STEP + SKIN).or_else(|| self.foot_of_bank(up))
    }

    /// The floor at the foot of something too steep to stand on, for someone who walks along it and has
    /// one side up on it: down its face, a little way. Or, held up a little, where they are.
    fn foot_of_bank(&self, up: DVec3) -> Option<Floor> {
        let start = self.s.centre();
        let held = |centre: DVec3, most: f64| {
            let h = self.space.ray(self.sole(centre, up).1, up * -(FootState::RADIUS + most))?;
            (h.normal.dot(up) >= WALKABLE).then_some(Floor { centre, normal: h.normal, vel: h.surface_velocity, point: h.point })
        };
        // Sliding off every small thing would undo each step of someone who walks uphill.
        if let Some(f) = held(start, HELD * 0.5) {
            return Some(f);
        }
        let mut centre = start;
        for _ in 0..6 {
            let left = DROP - (start - centre).dot(up);
            if left <= SKIN {
                break;
            }
            let (to, hit) = self.advance(centre, up * -left);
            let n = hit?.normal;
            let Some(face) = (n * n.dot(up) - up).try_normalize() else { break };
            // Longer than the way straight down, as a face leans.
            let left = DROP - (start - to).dot(up);
            // A little off it first, or a face that is not quite flat stops them again at once.
            let to = self.advance(to, n * (SKIN * 4.0)).0;
            let next = self.advance(to, face * (left.max(0.0) / (-face.dot(up)).max(0.5))).0;
            if flat(next - start, up).length() > FootState::RADIUS {
                break;
            }
            centre = next;
            let left = DROP - (start - centre).dot(up);
            if let Some(f) = self.floor(centre, up, left.max(SKIN * 3.0)) {
                return Some(f);
            }
        }
        held(centre, HELD)
    }

    /// Direction of the view along the ground.
    fn heading(&self, up: DVec3) -> DQuat {
        let view = self.s.basis * DQuat::from_rotation_y(self.s.look_yaw);
        DQuat::from_rotation_arc(self.s.up(), up) * view
    }

    fn walk(&mut self, wish: &Wish, up: DVec3, g: f64, depth: f64, flow: DVec3) {
        self.set_height(wish.crouch, up);
        let low = self.s.height < FootState::STAND_HEIGHT - 0.1;
        let wade = 1.0 - 0.6 * (depth / SWIM_FROM).min(1.0);

        // Speed over the floor. Running is slower sideways and slower still backwards.
        let dir = DVec3::new(wish.dir.x, 0.0, wish.dir.z);
        let unit = dir.normalize_or_zero();
        let fore = if unit.z <= 0.0 { 1.0 } else { 0.6 };
        let run = RUN / (unit.z / fore).hypot(unit.x / 0.8).max(1e-3);
        let top = if low || wish.crouch || self.s.up().dot(up) < 0.8 {
            CROUCH
        } else if wish.run && !self.s.laden {
            run
        } else {
            WALK
        };
        let mut target = self.heading(up) * dir * (top * self.s.speed_scale * wade);

        let floor = if self.s.grounded {
            self.footing(up)
        } else {
            None
        };
        let grounded = floor.is_some();
        if self.s.grounded && !grounded {
            self.s.grounded = false;
            self.s.air_time = 0.0;
        }
        let forward = wish.dir.z < -0.3;
        if wish.jump && (grounded || forward || self.s.air_time < LATE_JUMP) {
            let ahead = self.heading(up) * DVec3::NEG_Z;
            let reach = if grounded { MANTLE } else { MANTLE - 0.5 };
            if forward && self.start_mantle(ahead, up, reach) {
                return self.mantle_now();
            }
            if grounded || self.s.air_time < LATE_JUMP {
                let mut own = flat(self.s.vel - self.s.floor_vel, up);
                let mut lift = JUMP * strength(self.s).min(1.0) * wade;
                if let Some(f) = &floor {
                    own = along_slope(own, f.normal, up);
                    let rise = own.dot(up);
                    own = flat(own, up);
                    lift = if rise > 0.0 {
                        lift.max(rise + 1.5)
                    } else {
                        lift
                    };
                }
                self.s.vel = own + self.s.floor_vel + up * lift;
                self.s.grounded = false;
                self.s.air_time = LATE_JUMP;
                return self.fall(target, up, g, depth);
            }
        }
        let Some(floor) = floor else {
            return self.fall(target, up, g, depth);
        };

        if depth > 0.3 {
            target += flat(flow, up) * (0.5 * (depth / SWIM_FROM).powi(2));
        }
        let own = flat(self.s.vel - self.s.floor_vel, up);
        let speeding = target.length() >= own.length() * 0.95 && target.dot(own) >= 0.0;
        let grip = (g / 6.0).clamp(0.3, 1.0) * if speeding { ACCEL } else { BRAKE };
        let mut own = toward(own, target, grip * self.dt);
        if floor.vel != DVec3::ZERO {
            self.slide(floor.vel * self.dt, &mut DVec3::ZERO.clone(), None);
        }
        self.slide(
            along_slope(own * self.dt, floor.normal, up),
            &mut own,
            Some(up),
        );
        own = flat(own, up);
        match self.footing(up) {
            Some(f) => {
                self.set_centre(f.centre);
                self.s.floor_vel = f.vel;
                self.s.vel = own + f.vel;
                self.s.grounded = true;
                self.s.air_time = 0.0;
            }
            None => {
                self.s.floor_vel = floor.vel;
                self.s.vel = own + floor.vel;
                self.s.grounded = false;
                self.s.air_time = self.dt;
            }
        }
        self.face(own.length() > 0.3);
        self.stand_stance(wish.crouch);
    }

    fn stand_stance(&mut self, crouch: bool) {
        self.s.stance = if !self.s.grounded {
            Stance::Fall
        } else if crouch || self.s.height < FootState::STAND_HEIGHT - 0.1 {
            Stance::Crouch
        } else {
            Stance::Stand
        };
    }

    fn fall(&mut self, target: DVec3, up: DVec3, g: f64, depth: f64) {
        let gravity = up * -g * (1.0 - (depth / SWIM_LEVEL).min(1.0));
        let own = flat(self.s.vel - self.s.floor_vel, up);
        if target.length() > 0.05 {
            // Weak enough that it cannot climb a slope too steep to stand on.
            let push = AIR_ACCEL.min(0.7 * g) * self.dt;
            self.s.vel += toward(own, target, push) - own;
        }
        let before = self.s.vel + gravity * self.dt;
        let delta = (self.s.vel + before) * 0.5 * self.dt;
        let mut vel = before;
        let start = self.s.centre();
        let met = self.slide(delta, &mut vel, None);
        self.s.vel = vel;
        self.s.air_time += self.dt;
        let centre = self.s.centre();
        if let Some(f) = self.floor(centre, up, SKIN * 3.0) {
            // Anything leaving the floor faster than this is still jumping.
            if (vel - f.vel).dot(f.normal) < 0.1 {
                self.set_centre(f.centre);
                self.s.landed_at = (f.vel - before).dot(up).max(0.0);
                self.s.vel = flat(vel - f.vel, up) + f.vel;
                self.s.floor_vel = f.vel;
                self.s.grounded = true;
                self.s.air_time = 0.0;
            }
        } else if met >= 2
            && (centre - start).length() < delta.length() * 0.2
            && before.dot(up) < 0.0
        {
            // Wedged between steep surfaces: allow a jump out.
            self.s.air_time = 0.0;
        }
        self.face(true);
        self.stand_stance(self.s.height < FootState::STAND_HEIGHT - 0.1);
    }

    fn set_height(&mut self, crouch: bool, up: DVec3) {
        let rate = 3.5 * self.dt;
        let h = self.s.height;
        if crouch {
            self.s.height = (h - rate).max(FootState::CROUCH_HEIGHT).min(h);
        } else if h < FootState::STAND_HEIGHT {
            let grow = FootState::STAND_HEIGHT - h;
            // Only the top end grows, so sweeping the whole body up is the same test.
            if up.dot(self.s.up()) > 0.0
                && self
                    .sweep(self.s.centre(), self.s.up() * (grow + SKIN))
                    .is_none()
            {
                self.s.height = h + grow.min(rate);
            }
        }
    }

    /// Lets the body follow the view: always when moving, else only when the neck runs out.
    fn face(&mut self, moving: bool) {
        let off = wrap(self.s.look_yaw - self.s.body_yaw);
        let slack = if moving { 0.0 } else { PI / 3.0 };
        let turn = (off.abs() - slack).max(0.0).min(8.0 * self.dt);
        self.s.body_yaw = wrap(self.s.body_yaw + turn * off.signum());
    }

    fn drag(&mut self, around: &crate::Surroundings) {
        let wind = around.wind - self.s.vel;
        // Terminal speed 53 m/s in Earth-like air.
        let k = 0.0029 * around.air_density * wind.length() * self.dt;
        if k.is_finite() && k > 0.0 {
            self.s.vel += wind * (k / (1.0 + k));
        }
    }

    fn float(
        &mut self,
        wish: &Wish,
        turn: DQuat,
        rest: Option<DVec3>,
        input: &FootInput,
        around: &crate::Surroundings,
    ) {
        let dampeners = input.dampeners;
        let s = &mut *self.s;
        if s.stance != Stance::Float {
            s.basis = s.body_rot();
            s.look_yaw = wrap(s.look_yaw - s.body_yaw);
            s.body_yaw = 0.0;
        }
        s.stance = Stance::Float;
        s.grounded = false;
        s.air_time = LATE_JUMP;
        s.floor_vel = DVec3::ZERO;
        self.unstick();

        let view = self.s.view_rot() * turn;
        let keep = 1.0 - (4.0 * self.dt).min(1.0);
        let lead = DQuat::from_rotation_y(self.s.look_yaw * keep)
            * DQuat::from_rotation_x(self.s.look_pitch * keep);
        let (axis, angle) = (view * lead.inverse() * self.s.basis.inverse())
            .normalize()
            .to_axis_angle();
        let angle = wrap(angle).clamp(-MAX_TURN, MAX_TURN);
        if angle != 0.0 {
            self.turn_to(
                DQuat::from_axis_angle(axis, angle) * self.s.basis,
                self.s.height,
                true,
            );
        }
        let ahead = self.s.basis.inverse() * view * DVec3::NEG_Z;
        self.s.look_yaw = (-ahead.x).atan2(-ahead.z).clamp(-2.0, 2.0);
        self.s.look_pitch = ahead.y.clamp(-1.0, 1.0).asin().clamp(-1.4, 1.4);
        self.uncurl();

        let push = (wish.dir + DVec3::Y * wish.lift).clamp_length_max(1.0);
        let accel = FLOAT_ACCEL * strength(self.s) * self.dt;
        let push = if push.length() < 0.05 {
            DVec3::ZERO
        } else {
            self.s.view_rot() * push
        };
        if let Some(grip) = around.grip.filter(|_| input.hold) {
            // Hands on the hull: carried and turned with it.
            let along = (push * HAUL).reject_from(grip.normal);
            let reach = grip.normal * ((ARM - grip.far) * 2.0).clamp(-HAUL, HAUL);
            let want = grip.vel + along + reach;
            self.s.vel += (want - self.s.vel).clamp_length_max(12.0 * self.dt);
            self.turn_to(
                DQuat::from_scaled_axis(grip.spin * self.dt) * self.s.basis,
                self.s.height,
                true,
            );
            self.s.holding = true;
            return self.drift();
        }
        if let Some(tow) = around.tow.filter(|_| input.home) {
            self.s.vel += (tow.vel - self.s.vel).clamp_length_max(HOME_ACCEL * self.dt);
            self.right_up(tow.up, true);
            return self.drift();
        }
        let top = if wish.run { FLOAT_RUN } else { FLOAT_SPEED };
        // Far from everything there is nothing to be still beside, and no speed to be too fast for.
        let from = rest.unwrap_or(self.s.vel);
        let going = self.s.vel - from;
        let going = if dampeners {
            // The jets take out whatever was not asked for.
            going + (push * top - going).clamp_length_max(accel)
        } else if push == DVec3::ZERO {
            going
        } else {
            (going + push * accel).clamp_length_max(going.length().max(top))
        };
        self.s.vel = from + going;
        self.drift();
    }

    fn drift(&mut self) {
        let mut vel = self.s.vel;
        self.slide(vel * self.dt, &mut vel, None);
        self.s.vel = vel;
    }

    /// Back to full height about the middle, where there is room.
    fn uncurl(&mut self) {
        if self.s.height >= FootState::STAND_HEIGHT {
            return;
        }
        let height = (self.s.height + 2.0 * self.dt).min(FootState::STAND_HEIGHT);
        let (centre, up) = (self.s.centre(), self.s.up());
        if clear(
            self.space,
            Capsule {
                radius: FootState::RADIUS,
                height,
            },
            centre,
            up,
        ) {
            self.s.height = height;
            self.set_centre(centre);
        }
    }

    fn swim(&mut self, wish: &Wish, up: DVec3, depth: f64, flow: DVec3) {
        self.uncurl();
        self.s.stance = Stance::Swim;
        self.s.grounded = false;
        self.s.floor_vel = DVec3::ZERO;
        self.s.air_time = LATE_JUMP;
        let ahead = self.heading(up) * DVec3::NEG_Z;
        if wish.dir.z < -0.3
            && depth < 1.9
            && self.s.look_pitch > -0.6
            && self.start_mantle(ahead, up, MANTLE)
        {
            return self.mantle_now();
        }
        let push = self.s.view_rot() * DVec3::new(wish.dir.x, 0.0, wish.dir.z)
            + up * (wish.dir.y + wish.lift);
        let push = push.clamp_length_max(1.0);
        let mut target = push * strength(self.s) * if wish.run { 2.2 } else { 1.6 } + flow;
        let level = push.dot(up).abs() < 0.25;
        if level || (depth < SWIM_LEVEL && push.dot(up) > 0.0) {
            let rise = ((depth - SWIM_LEVEL) * 2.0).clamp(-1.0, 0.5);
            target = flat(target, up) + up * rise;
        }
        let over = self.s.vel - flow;
        let k = 0.5 * (over.length() - 2.5).max(0.0) * self.dt;
        let vel = self.s.vel - over * (k / (1.0 + k));
        let mut vel = toward(vel, target, 5.0 * self.dt);
        // No leaping out of the water.
        let rising = vel.dot(up) - ((depth - 1.4) * 8.0).max(0.0);
        if rising > 0.0 {
            vel -= up * rising;
        }
        // Feet only matter near the surface, where there may be a beach or steps.
        if depth < SWIM_LEVEL + 0.3 && level {
            let mut sink = up * vel.dot(up);
            self.slide(sink * self.dt, &mut sink, None);
            let mut own = flat(vel, up);
            self.slide(own * self.dt, &mut own, Some(up));
            vel = flat(own, up) + sink;
        } else {
            self.slide(vel * self.dt, &mut vel, None);
        }
        self.s.vel = vel;
        self.face(true);
    }

    fn ladder(&mut self, l: Ladder, wish: &Wish, up: Option<DVec3>) {
        let s = &mut *self.s;
        s.stance = Stance::Climb;
        s.grounded = false;
        if wish.jump {
            s.climb = None;
            s.stance = Stance::Fall;
            s.air_time = LATE_JUMP;
            s.vel = l.out * 1.5 + l.up * if up.is_some() { 0.5 } else { 0.0 };
            return;
        }
        self.right_up(l.up, true);
        self.unstick();
        let facing = self.s.basis.inverse() * -l.out;
        let off = wrap((-facing.x).atan2(-facing.z) - self.s.body_yaw);
        self.s.body_yaw = wrap(self.s.body_yaw + off.clamp(-8.0 * self.dt, 8.0 * self.dt));

        let line = l.bottom + l.out * Ladder::STAND_OFF;
        let start = self.s.pos;
        let aside = flat(line - start, l.up);
        self.slide(
            aside.clamp_length_max(2.0 * self.dt),
            &mut DVec3::ZERO.clone(),
            None,
        );
        let blocked = (self.s.pos - start).length() < 0.2 * aside.length().min(2.0 * self.dt);
        let cmd = (wish.dir.y - wish.dir.z).clamp(-1.0, 1.0);
        let at = (self.s.pos - l.bottom).dot(l.up);
        let mut stalled = false;
        if aside.length() < 0.15 || blocked {
            let go = (at + cmd * CLIMB * self.s.speed_scale * self.dt)
                .clamp(at.min(0.0), at.max(l.length))
                - at;
            let mut sweep = l.up * go;
            self.slide(l.up * go, &mut sweep, None);
            let gone = (self.s.pos - l.bottom).dot(l.up) - at;
            stalled = gone.abs() < 0.2 * CLIMB * self.dt;
        }
        self.s.vel = (self.s.pos - start) / self.dt;

        let at = (self.s.pos - l.bottom).dot(l.up);
        let up = up.filter(|u| u.dot(l.up) > 0.7).unwrap_or(l.up);
        if cmd > 0.1 && aside.length() < 0.15 {
            let end = at > l.length - 0.3 || (stalled && at > l.length * 0.5);
            if end {
                self.step_off(&l, up, -1.2, 1.0);
            } else if at > l.length - 1.3 {
                self.step_off(&l, up, -STEP, 0.05);
            }
        } else if cmd < -0.1 {
            let reach = if at < 0.05 { STEP + SKIN } else { SKIN * 3.0 };
            if let Some(f) = self
                .floor(self.s.centre(), up, reach)
                .filter(|_| at < l.length * 0.5)
            {
                self.set_centre(f.centre);
                self.release();
            }
        }
    }

    fn release(&mut self) {
        self.s.climb = None;
        self.s.vel = DVec3::ZERO;
        self.s.floor_vel = DVec3::ZERO;
        self.s.grounded = true;
        self.s.air_time = 0.0;
        self.stand_stance(false);
    }

    /// Looks past the top of the ladder, then to either side, then behind, for a floor between `low`
    /// and `high` above the feet.
    fn step_off(&mut self, l: &Ladder, up: DVec3, low: f64, high: f64) {
        let side = l.up.cross(l.out);
        for dir in [-l.out, side, -side, l.out] {
            for far in [0.6, 0.8, 1.0, 1.2] {
                let over = self.s.pos + dir * far;
                let Some(h) = self.space.ray(over + up * high, up * (low - high)) else {
                    continue;
                };
                if h.fraction <= 0.0 || h.normal.dot(up) < WALKABLE {
                    continue;
                }
                let to = over + up * ((h.point - self.s.pos).dot(up).max(0.0) + SKIN);
                if self.path_clear(self.s.pos, to) {
                    self.s.climb = Some(Climb::Mantle {
                        from: self.s.pos,
                        to,
                        t: 0.0,
                    });
                    return;
                }
            }
        }
    }

    /// Room to go straight up from one place and then straight across to another, tucked up if it is high.
    fn path_clear(&self, from: DVec3, to: DVec3) -> bool {
        let up = self.s.up();
        let tuck = (to - from).dot(up) > STEP;
        let height = if tuck {
            FootState::CROUCH_HEIGHT
        } else {
            self.s.height
        };
        let shape = Capsule {
            radius: FootState::RADIUS,
            height,
        };
        let start = from + up * (height * 0.5);
        let lift = up * (to - from).dot(up);
        self.space.sweep(shape, start, up, lift).is_none()
            && self
                .space
                .sweep(shape, start + lift, up, to - from - lift)
                .is_none()
            && clear(self.space, shape, to + up * (height * 0.5), up)
    }

    fn start_mantle(&mut self, ahead: DVec3, up: DVec3, reach: f64) -> bool {
        if self.s.laden || self.s.up().dot(up) < 0.99 {
            return false;
        }
        let Some(hit) = self.sweep(self.s.centre(), ahead * 0.6) else {
            return false;
        };
        let Some(inward) = flat(-hit.normal, up).try_normalize() else {
            return false;
        };
        if hit.normal.dot(up) >= WALKABLE || inward.dot(ahead) < 0.5 {
            return false;
        }
        let feet = self.s.pos;
        let edge = feet + flat(hit.point - feet, up);
        let Some(top) = self.space.ray(
            edge + inward * 0.06 + up * (reach + 0.02),
            up * -(reach - 0.3),
        ) else {
            return false;
        };
        let rise = (top.point - feet).dot(up);
        if top.fraction <= 0.0
            || top.normal.dot(up) < WALKABLE
            || rise <= STEP
            || rise > reach + 1e-3
        {
            return false;
        }
        let to = edge + inward * 0.15 + up * (rise + SKIN * 2.0);
        if !self.path_clear(feet, to) {
            return false;
        }
        self.s.climb = Some(Climb::Mantle {
            from: feet,
            to,
            t: 0.0,
        });
        self.s.grounded = false;
        self.s.floor_vel = DVec3::ZERO;
        true
    }

    fn mantle_now(&mut self) {
        if let Some(Climb::Mantle { from, to, t }) = self.s.climb {
            self.mantle(from, to, t);
        }
    }

    fn mantle(&mut self, from: DVec3, to: DVec3, t: f64) {
        self.s.stance = Stance::Climb;
        let up = self.s.up();
        let rise = up * (to - from).dot(up);
        let across = to - from - rise;
        if rise.dot(up) > STEP {
            self.s.height = (self.s.height - 3.5 * self.dt).max(FootState::CROUCH_HEIGHT);
        }
        let t = (t + self.dt / (0.6 + 0.25 * rise.length().min(2.0))).min(1.0);
        let goal = from + rise * smooth(t / 0.65) + across * smooth((t - 0.65) / 0.35);
        let start = self.s.pos;
        let mut left = DVec3::ZERO;
        self.slide(goal - start, &mut left, None);
        self.s.vel = (self.s.pos - start) / self.dt;
        let off = wrap(self.s.look_yaw - self.s.body_yaw);
        self.s.body_yaw = wrap(self.s.body_yaw + off.clamp(-4.0 * self.dt, 4.0 * self.dt));
        if (self.s.pos - goal).length() > 0.03 {
            // Something moved into the way.
            self.s.climb = None;
            self.s.stance = Stance::Fall;
            self.s.air_time = LATE_JUMP;
        } else if t >= 1.0 {
            self.release();
            self.s.vel = across.normalize_or_zero();
        } else {
            self.s.climb = Some(Climb::Mantle { from, to, t });
        }
    }
}
