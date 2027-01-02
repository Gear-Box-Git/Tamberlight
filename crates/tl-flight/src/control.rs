//! The flight computer: turns what the pilot asks for into engines, thrusters and flaps.

use crate::{
    aero::{self, smooth, Flow, Shape},
    heat,
    Env, ShipSpec, ShipState,
};
use glam::{DQuat, DVec3};
use tl_core::{
    ship::{Assists, FlightMode, PilotInput},
    FrameId,
};

pub const EARTH_G: f64 = 9.80665;
/// Fastest sideways and forward/back speeds the landing assist asks for, m/s.
pub const HOVER_SPEED: f64 = 30.0;
/// Fastest climb or drop under the landing assist, m/s.
pub const HOVER_CLIMB: f64 = 12.0;

/// How far ahead the engine's limiter looks at the heat of the hull, seconds.
const HEAT_AHEAD: f64 = 6.0;

/// What full stick means to the autopilot, which has to fall a long way fast, m/s.
pub const AUTO_CLIMB: f64 = 2000.0;

/// With legs down and the landing assist on, turning is gentler below this height, metres.
pub const GENTLE_BELOW: f64 = 60.0;

/// What the machinery should do. Ship axes.
#[derive(Clone, Copy, Debug, Default)]
pub struct Command {
    /// N, before the engine has spooled up. 0..=1 of full thrust.
    pub throttle: f64,
    pub lift: f64,
    /// Thruster push, N.
    pub push: DVec3,
    /// Turning rate wanted, rad/s.
    pub rate: DVec3,
    /// Air brakes, 0..=1.
    pub brake: f64,
}

/// What the ship has to work with right now.
pub struct Plant<'a> {
    pub state: &'a ShipState,
    pub env: &'a Env,
    pub spec: &'a ShipSpec,
    pub flow: &'a Flow,
    pub shape: Shape,
    /// Force of the air now, ship axes.
    pub air: DVec3,
    pub mass: f64,
    pub main_thrust: f64,
    pub lift_thrust: f64,
    /// Share of thruster push available. 0 when dead.
    pub thrusters: f64,
    /// The pilot is asking for nothing that needs the ship to move.
    pub still: bool,
}

/// How fast up or down full stick asks for while hovering, m/s.
pub fn climb_range(help: &Assists, env: &Env) -> f64 {
    if help.autoland {
        AUTO_CLIMB
    } else if help.landing {
        HOVER_CLIMB
    } else {
        HOVER_CLIMB + env.ground.map_or(f64::INFINITY, |g| g.height * 0.05).min(250.0)
    }
}

/// Pull at full stick on wings, m/s².
pub fn pull_range(input: &PilotInput, spec: &ShipSpec) -> f64 {
    let full = spec.limits.g * EARTH_G;
    if input.assists.landing && input.gear_down {
        full * 0.4
    } else {
        full
    }
}

/// Hardest push back at full stick, N, off the wings: air brakes and nose thrusters together.
/// `push` is what the thrusters can give now, N.
pub fn slowing(spec: &ShipSpec, flow: &Flow, mass: f64, push: f64) -> f64 {
    (push + flow.q * spec.hull.drag_brake).min((spec.limits.g * EARTH_G * mass * 0.8).max(push))
}

/// Weight the wings could carry now, as a multiple of the ship's weight.
pub fn wing_share(flow: &Flow, env: &Env, spec: &ShipSpec, mass: f64) -> f64 {
    let Some(w) = &spec.wing else { return 0.0 };
    let best = w.lift_zero + w.lift_slope * w.stall * 0.9;
    let weight = mass * env.gravity.length().max(0.1);
    if flow.vel.z < 0.0 {
        flow.q * w.area * best / weight
    } else {
        0.0
    }
}

/// Whether the wings are in charge. Remembers last time, so the ship does not flicker between laws.
pub fn on_wings(state: &ShipState, input: &PilotInput, flow: &Flow, env: &Env, spec: &ShipSpec, mass: f64) -> bool {
    // The autopilot can dive or drop belly first, however hard the air pushes.
    let dropping = input.assists.autoland && !input.assists.prevent_stall;
    if state.visible.mode != FlightMode::Air || spec.wing.is_none() || dropping {
        return false;
    }
    if state.telemetry.feet_down > 0 && (-flow.vel.z < flow.speed * 0.7 || flow.q < 600.0) {
        return false; // Wind over a landed ship is not flying.
    }
    if input.lift_engines {
        wing_share(flow, env, spec, mass) > if state.on_wings { 1.05 } else { 1.3 }
    } else {
        flow.q > if state.on_wings { 50.0 } else { 80.0 }
    }
}

impl Plant<'_> {
    /// Gravity less the part used up by following the curve of a small moon at speed.
    fn weight_now(&self) -> DVec3 {
        let g = self.env.gravity;
        if !matches!(self.state.pose.frame, FrameId::Body(_)) || !self.env.has_weight() {
            return g;
        }
        let up = self.env.up();
        let level = (self.state.vel.linear - self.env.rest).reject_from_normalized(up);
        let curve = level.length_squared() / self.state.pose.pos.length().max(1.0);
        g * (1.0 - curve / g.length()).clamp(0.0, 1.0)
    }

    pub fn command(&self, input: &PilotInput) -> Command {
        let on_wings = self.state.on_wings;
        let mut c = if on_wings {
            self.wings(input)
        } else if input.lift_engines && self.lift_thrust > 0.0 {
            self.hover(input)
        } else {
            self.drift(input)
        };
        self.speed_help(input, on_wings, &mut c);
        c
    }

    fn turn(&self, input: &PilotInput) -> DVec3 {
        let near = self.env.ground.is_some_and(|g| g.height < GENTLE_BELOW);
        let gentle = if near && input.assists.landing && input.gear_down { 0.6 } else { 1.0 };
        input.rotate * self.spec.limits.turn_rate * gentle
    }

    /// Space, or falling through air with no wings and the lift engines off.
    fn drift(&self, input: &PilotInput) -> Command {
        let max = self.spec.thrusters.push * self.thrusters;
        let mut push = input.translate * max;
        // Sitting on its legs a ship needs no help to keep still.
        if input.assists.hold_velocity && !self.state.on_ground() {
            let inv = self.state.pose.rot.inverse();
            let v = inv * (self.state.vel.linear - self.env.rest);
            let known = self.air + inv * self.weight_now() * self.mass;
            let mut hold = -v * self.mass * 2.0 - known;
            if self.state.visible.mode == FlightMode::Air && self.env.has_weight() {
                // Carrying the ship is the work of wings and lift engines, not of the small thrusters.
                let up = inv * self.env.up();
                hold -= up * hold.dot(up).max(0.0);
            }
            // Sideways and up-down drift is always unwanted; forward speed is kept unless it is a crawl.
            let idle = |axis: f64| axis.abs() < 0.02;
            if idle(input.translate.x) {
                push.x = hold.x;
            }
            if idle(input.translate.y) {
                push.y = hold.y;
            }
            if idle(input.translate.z) && idle(input.throttle) && !input.assists.cruise {
                push.z = if v.z.abs() < 3.0 { hold.z } else { -known.z };
            }
        }
        let mut rate = self.turn(input);
        if input.assists.hold_velocity && matches!(self.state.pose.frame, FrameId::Body(_)) && self.env.has_weight() {
            // Keep the nose where it is against the horizon, which turns as the ship goes round.
            let pos = self.state.pose.pos;
            let round = pos.cross(self.state.vel.linear - self.env.rest) / pos.length_squared().max(1.0);
            rate += self.state.pose.rot.inverse() * round;
        }
        let mut push = push.clamp(-max, max);
        // Asked to slow down in air, the brakes add to the thrusters, and do what they can first.
        let mut brake = 0.0;
        let grip = self.flow.q * self.spec.hull.drag_brake;
        if self.state.visible.mode == FlightMode::Air && input.translate.z > 0.02 && self.flow.vel.z < 0.0 && grip > 0.0 {
            let want = (input.translate.z * slowing(self.spec, self.flow, self.mass, max.z)).min(grip + max.z);
            brake = (want / grip).min(1.0);
            push.z = want - brake * grip;
        }
        Command { throttle: input.throttle, push, rate, brake, ..Default::default() }
    }

    /// Climb asked for with the lift engines on, m/s. The landing assist slows it near the ground.
    fn climb_wanted(&self, input: &PilotInput) -> f64 {
        let climb = input.translate.y * climb_range(&input.assists, self.env);
        if input.assists.landing && !input.assists.autoland && (self.state.faults.engines_dead || self.state.fuel <= 0.0) {
            // On the emergency tank there is none to spare for hovering. She falls until the burn is needed,
            // whoever switched it on and when, and then it sets her down.
            let gap = self.env.ground.map_or(f64::INFINITY, |g| g.height - self.spec.standing_height()).max(0.0);
            let spare = (self.lift_thrust / self.mass * 0.8 - self.env.gravity.length()).max(0.5);
            return -(0.9 + 0.3 * gap).min((1.7 * spare * gap).sqrt() + 0.9);
        }
        match self.env.ground {
            Some(g) if input.assists.landing => {
                let gap = (g.height - self.spec.standing_height()).max(0.0);
                climb.max(-(0.9 + 0.3 * gap))
            }
            _ => climb,
        }
    }

    /// Held up by the lift engines.
    fn hover(&self, input: &PilotInput) -> Command {
        let (state, env, spec) = (self.state, self.env, self.spec);
        let inv = state.pose.rot.inverse();
        let up = inv * env.up();
        let v = inv * (state.vel.linear - env.rest);
        let gravity = inv * env.gravity;
        let max = spec.thrusters.push * self.thrusters;
        let help = &input.assists;
        let weight = -(gravity * self.mass + self.air).dot(up);

        let mut push = DVec3::ZERO;
        let lift = if help.hold_velocity {
            let climb = self.climb_wanted(input);
            if state.on_ground() && input.translate.y < 0.02 {
                // Down and staying down. On a slope the last legs are lowered, not dropped.
                if state.telemetry.feet_down < 3 { weight * 0.75 } else { 0.0 }
            } else {
                weight + (climb - v.dot(up)) * self.mass * 1.5
            }
        } else {
            weight * (1.0 + input.translate.y)
        };

        // Level part of the motion.
        if state.on_ground() && input.translate.y < 0.02 {
            // Let the legs hold it.
        } else if help.hold_velocity && help.landing {
            let want = DVec3::new(input.translate.x, 0.0, input.translate.z) * HOVER_SPEED;
            let keep_forward = input.throttle > 0.02 || help.cruise;
            push = ((want - v) * self.mass * 1.5 - self.air).reject_from_normalized(up);
            if keep_forward {
                push.z = 0.0;
            }
        } else {
            push.x = input.translate.x * max.x;
            push.z = input.translate.z * max.z;
            if help.hold_velocity && input.translate.x.abs() < 0.02 {
                push.x = -v.x * self.mass * 2.0 - self.air.x;
            }
        }
        // Lift engines only push up. Thrusters pull down, and help when the engines are not enough.
        // Leaning far over they would push the wrong way, so they wait until the ship is upright.
        let lift = lift / up.y.max(0.3) * smooth((up.y - 0.1) / 0.3);
        push.y = (lift - lift.clamp(0.0, self.lift_thrust)) * smooth(up.y / 0.5);

        let mut rate = self.turn(input);
        let has_up = env.has_weight() || env.ground.is_some();
        if help.hold_velocity && has_up {
            // Stick lets go: the ship levels itself. `up x Y` is the turn that brings them together.
            // With a leg on the ground and nobody lifting off, it lies down along the ground instead.
            let landing = state.telemetry.feet_down > 0 && input.translate.y < 0.02;
            let up = env.ground.filter(|_| landing).map_or(up, |g| inv * g.normal);
            let axis = DVec3::Y.cross(up);
            let angle = axis.length().atan2(up.y);
            // Exactly upside down, any way round will do: roll.
            let most = spec.limits.turn_rate;
            let lean = (axis.try_normalize().unwrap_or(DVec3::Z) * angle).clamp(-most, most);
            if input.rotate.x.abs() < 0.02 {
                rate.x = lean.x * 1.5;
            }
            if input.rotate.z.abs() < 0.02 {
                rate.z = lean.z * 1.5;
            }
        }
        Command {
            throttle: input.throttle,
            lift: (lift / self.lift_thrust).clamp(0.0, 1.0),
            push: push.clamp(-max, max),
            rate,
            brake: 0.0,
        }
    }

    /// Held up by the wings, steered by the flaps.
    fn wings(&self, input: &PilotInput) -> Command {
        let (state, env, spec, flow) = (self.state, self.env, self.spec, self.flow);
        let w = spec.wing.as_ref().expect("only called for winged ships");
        let help = &input.assists;
        let inv = state.pose.rot.inverse();
        let gravity = inv * env.gravity;
        let lift_dir = flow.lift_dir();
        let speed = flow.speed.max(20.0);
        let heading = flow.vel.normalize_or(DVec3::NEG_Z);
        let lift_per = (flow.q * w.area).max(1.0);

        // Coming in very fast, a stalled, belly-first attitude is the right one.
        let belly_first = smooth((flow.mach - 1.5) / 1.5);
        let mut max_attack = if help.prevent_stall {
            let safe = w.stall * 0.88 * (1.0 - belly_first) + 0.7 * belly_first;
            // Landing flaps already use some of what the wing can give.
            safe - 0.02 * self.shape.landing_flaps
        } else {
            1.4
        };

        let pull = pull_range(input, spec);
        // Pull needed to hold the present path, sharing the weight with bank up to 60 degrees.
        let across = gravity.reject_from_normalized(heading);
        let carried = (inv * self.weight_now()).reject_from_normalized(heading);
        let share = -carried.dot(lift_dir);
        let bank = -across.dot(lift_dir) / across.length().max(1e-6);
        let hold = share + (carried.length() / bank.max(0.5) - share) * smooth((bank - 0.2) / 0.3);
        let centred = input.rotate.x.abs() < 0.02;

        let mut want = if help.hold_velocity { hold + input.rotate.x * pull } else { share };
        let up = env.up();
        let climb = (state.vel.linear - env.rest).dot(up);
        let upright = smooth((bank - 0.1) / 0.3);
        if help.hold_velocity && input.lift_engines && centred {
            // Lift engines on: up and down work as in a hover, with the wings carrying what they can.
            want += (self.climb_wanted(input) - climb) * 0.8 / bank.max(0.5) * upright;
        } else if help.hold_velocity && centred && env.has_weight() {
            // Nobody asked for a steep dive: ease it back to a shallow one.
            let steep = -0.3 - climb / speed;
            want += steep.max(0.0) * speed * 0.8 * upright.max(0.3);
        }
        if help.limit_g {
            let g = spec.limits.g * EARTH_G;
            want = want.clamp(-g * 0.5, g);
        }
        let along_lift = |cl: f64| cl * lift_per / self.mass;
        let attack_for = |pull: f64| {
            (pull * self.mass / lift_per - w.lift_zero - w.flap_lift * self.shape.landing_flaps) / w.lift_slope
        };
        if input.lift_engines && centred {
            // Stay nearly level and let the engines fill in, so slowing to a hover is smooth.
            max_attack = max_attack.min(0.1);
        }
        let mut min_attack = -max_attack * 0.6;
        if help.limit_g && belly_first < 0.5 {
            let g = spec.limits.g * EARTH_G;
            max_attack = max_attack.min(attack_for(g).max(0.0));
            min_attack = min_attack.max(attack_for(-g * 0.5).min(0.0)).min(max_attack);
        }
        // With wheels down, stop flying: lower the nose and let the weight onto the legs.
        if state.telemetry.feet_down > 0 && input.rotate.x < 0.1 {
            max_attack = 0.02;
        }
        let attack = attack_for(want).clamp(min_attack, max_attack);

        // Turn with the path, then correct attack and slip on top.
        let given = w.lift_zero + w.lift_slope * attack + w.flap_lift * self.shape.landing_flaps;
        let pull_now = if help.hold_velocity { along_lift(given) } else { self.air.dot(lift_dir) / self.mass };
        let path_turn = heading.cross(lift_dir * pull_now + across) / speed;
        let room = |limit: f64| 1.6 * (limit - flow.attack) + path_turn.x;
        let stick = self.turn(input);
        let mut rate = path_turn;
        rate.x = if help.hold_velocity {
            room(attack).clamp(-spec.limits.turn_rate.x, spec.limits.turn_rate.x)
        } else if help.prevent_stall || help.limit_g {
            stick.x.clamp(room(min_attack), room(max_attack).max(room(min_attack)))
        } else {
            stick.x
        };
        rate.y = path_turn.y + stick.y * 0.4 - 1.2 * flow.slip;
        rate.z = path_turn.z + stick.z;

        // Lift engines fill in whatever the wings cannot carry.
        let lift = if input.lift_engines && self.lift_thrust > 0.0 {
            let (best, _) = aero::wing(w, flow.attack.clamp(min_attack, max_attack.min(w.stall * 0.88)), self.shape.landing_flaps);
            ((want - along_lift(best)) * self.mass / self.lift_thrust).clamp(0.0, 1.0)
        } else {
            0.0
        };
        // Coming down to hover through thin air, brakes alone would carry the ship far past its pad.
        let back = if input.lift_engines { input.translate.z.max(0.0) * spec.thrusters.push.z * self.thrusters } else { 0.0 };
        Command { throttle: input.throttle, lift, push: DVec3::Z * back, rate, brake: input.translate.z.max(0.0) }
    }

    /// Cruise and the speed limiter.
    fn speed_help(&self, input: &PilotInput, on_wings: bool, c: &mut Command) {
        let help = &input.assists;
        let forward = -self.flow.vel.z;
        let gravity = self.state.pose.rot.inverse() * self.env.gravity;
        let coasting = self.air.z + gravity.z * self.mass;
        // Throttle that would bring the ship to `target`. Below zero means it needs slowing.
        let towards = |target: f64| (coasting + (target - forward) * self.mass * 0.6) / self.main_thrust.max(1.0);
        if let (true, Some(target)) = (help.cruise && input.throttle < 0.02 && input.translate.z.abs() < 0.02, self.state.cruise) {
            let t = towards(target);
            c.throttle = t.clamp(0.0, 1.0);
            if t < 0.0 {
                if on_wings {
                    c.brake = (-t * 4.0).min(1.0);
                } else {
                    c.push.z = (-t * self.main_thrust).min(self.spec.thrusters.push.z * self.thrusters);
                }
            }
        }
        if help.speed_limit > 0.0 && c.throttle > 0.0 {
            c.throttle = c.throttle.min(towards(help.speed_limit).max(0.0));
        }
        if help.limit_g && self.main_thrust > 0.0 {
            c.throttle = c.throttle.min(self.spec.limits.g * EARTH_G * self.mass / self.main_thrust);
            // The engine can push a ship through air fast enough to melt it, so ease off in time.
            if self.flow.q > 100.0 {
                // The hull goes on heating for a while after that, so look ahead.
                let now = self.state.visible.skin_temp as f64;
                let soon = heat::hull(now, self.flow, self.env, self.spec, self.state.condition.tiles_lost, HEAT_AHEAD);
                let hot = now.max(soon) / self.spec.heat.limit;
                c.throttle *= 1.0 - smooth((hot - 0.75) / 0.17);
            }
        }
    }
}

/// Torque from the machinery, and where that leaves the flaps.
pub struct Steering {
    pub torque: DVec3,
    /// Left and right, radians. Positive lifts the trailing edge.
    pub flaps: [f64; 2],
    /// Part of `torque` that came from thrusters, N m.
    pub from_thrusters: DVec3,
}

/// Chases `rate`, cancelling the turning forces it can predict in `known`.
pub fn steer(p: &Plant, rate: DVec3, known: DVec3, inertia: DVec3) -> Steering {
    let (state, spec) = (p.state, p.spec);
    let spin = state.pose.rot.inverse() * state.vel.angular;
    let want = (rate - spin) * inertia * spec.limits.answer - known;
    let mut torque = DVec3::ZERO;
    let mut flaps = [0.0; 2];

    let jammed = state.faults.flap_jam.iter().any(Option::is_some);
    let flying = state.visible.mode == FlightMode::Air;
    if let (true, Some(w)) = (flying, &spec.wing) {
        let push = p.flow.q * w.area;
        let full = (DVec3::new(w.chord, w.span, w.span) * w.control * push).max(DVec3::splat(1.0));
        // Below a whisper of air the flaps rest instead of flapping about.
        let alive = smooth(p.flow.q / 30.0);
        let ask = (want / full).clamp(DVec3::NEG_ONE, DVec3::ONE) * alive;
        // With one flap stuck the other cannot hold both nose and wings, and wings come first.
        let nose = if jammed { ask.x.abs().min(1.0 - ask.z.abs()).copysign(ask.x) } else { ask.x };
        let both = [nose + ask.z, nose - ask.z];
        for i in 0..2 {
            flaps[i] = state.faults.flap_jam[i].unwrap_or(both[i].clamp(-1.0, 1.0) * w.flap_travel);
        }
        let (l, r) = (flaps[0] / w.flap_travel, flaps[1] / w.flap_travel);
        torque = full * DVec3::new((l + r) / 2.0, ask.y, (l - r) / 2.0);
    }
    let mut from_thrusters = DVec3::ZERO;
    // A landed ship sits on its legs and lets the thrusters rest.
    let resting = state.on_ground() && p.still;
    if p.thrusters > 0.0 && !resting {
        // On wings the flaps take over as the air thickens.
        let share = if flying && spec.wing.is_some() { 1.0 - 0.9 * smooth((p.flow.q - 1500.0) / 4000.0) } else { 1.0 };
        let max = spec.thrusters.torque * share * p.thrusters;
        // The computer does not know how a stuck flap rolls her, so the pilot has to fight that.
        let rest = if jammed { DVec3::new(want.x - torque.x, want.y - torque.y, want.z * 0.25) } else { want - torque };
        from_thrusters = rest.clamp(-max, max);
        torque += from_thrusters;
    }
    Steering { torque, flaps, from_thrusters }
}

/// Smallest turn from one attitude to another, as a rotation vector in the ship's own axes.
pub fn turn_between(from: DQuat, to: DQuat) -> DVec3 {
    let d = from.inverse() * to;
    (if d.w < 0.0 { -d } else { d }).to_scaled_axis()
}
