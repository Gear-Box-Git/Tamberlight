//! The descent line and the autopilot that follows it. The autopilot only produces stick and switch
//! positions, so it can do nothing a pilot could not, and bots and computer-run pilots use it too.

use crate::{
    aero::{smooth, Flow},
    control::{self, climb_range, pull_range, turn_between, wing_share, EARTH_G, HOVER_CLIMB, HOVER_SPEED},
    state::level,
    Env, LandingTarget, ShipSpec, ShipState,
};
use glam::{DMat3, DQuat, DVec3};
use serde::{Deserialize, Serialize};
use tl_core::{
    ship::{Assists, FlightMode, PilotInput},
    FrameId,
};

/// Inside this distance the ship slows to a hover and comes down on its lift engines, metres.
const HOVER_RANGE: f64 = 2500.0;
/// Fastest over the ground, m/s, that a ship high above its pad drops straight at it.
const DROP_LEVEL: f64 = 140.0;
/// Most push of the air, Pa, and most speed, m/s, when dropping on the lift engines.
const DROP_PUSH: f64 = 30_000.0;
const DROP_MOST: f64 = 1500.0;
/// Nose down above this height over the gate, metres, and the speed it levels out at, m/s.
const DIVE_ABOVE: f64 = 1200.0;
const LEVEL_OUT: f64 = 110.0;
/// Fastest nose first: most push of the air, Pa, and most speed, m/s.
const DIVE_PUSH: f64 = 60_000.0;
const DIVE_MOST: f64 = 800.0;
/// Most push of the air, Pa, on a ship with a stuck flap.
const JAMMED_PUSH: f64 = 3_000.0;
/// Share of a tank below which a winged ship stops coming down on its engines, and glides.
const LAST_DROPS: f64 = 0.03;
/// Share of a tank below which a ship wastes no time over the last few hundred metres.
const THRIFTY: f64 = 0.3;
/// Nearer than this, metres, and slower than this, m/s, there is no more long glide ahead.
const CLOSE: f64 = 8_000.0;
const CLOSE_SPEED: f64 = 300.0;
/// Slowest flying speed, m/s, above which a ship without engines cannot touch down whole.
const GLIDES: f64 = 110.0;
/// Lowest height of the line where hovering starts, metres above the pad.
const GATE_HEIGHT: f64 = 150.0;
/// Feet this high over a hangar on the ground while the ship waits for its roof and lines up, metres.
const OVER_ROOF: f64 = 12.0;
/// Room to keep above land on the way to a pad, metres.
const LAND_ROOM: f64 = 130.0;
/// The same within hovering range of it.
const NEAR_ROOM: f64 = 35.0;
/// Dead-engine circles round the pad: radius, and the height at which to turn in. Metres.
const CIRCLE: f64 = 4000.0;
const CIRCLE_EXIT: f64 = 1300.0;

/// No station is this far across, and no moon this small, metres.
const STATION: f64 = 10_000.0;

/// Going in through a hangar's door: nearer than this it looks for the door, metres; how high its feet
/// are held over the floor, metres; how far off the middle it may be, metres; and how fast it goes on
/// the way there and through the doorway, m/s.
const DOOR_RANGE: f64 = 3_000.0;
const DOOR_FEET: f64 = 0.8;
const DOOR_FEET_TALL: f64 = 0.0;
const DOOR_OFF: f64 = 0.8;
const DOOR_SPEEDS: (f64, f64) = (40.0, 6.0);

/// Share of a full tank that "Land for me" may need from above a moon's air down to a pad, for any
/// ship. For warnings before a trip.
pub const LANDING_FUEL: f64 = 0.35;

/// Where the pad is from here, measured over the ground.
#[derive(Clone, Copy, Debug)]
struct Bearing {
    up: DVec3,
    /// Level direction to the pad.
    towards: DVec3,
    /// Metres over the ground.
    range: f64,
    /// Metres above the pad.
    height: f64,
}

fn bearing(pos: DVec3, frame: FrameId, gravity: DVec3, pad: &LandingTarget) -> Bearing {
    // In a moon's frame the ground curves; on a station it is flat, and powered decks have weight too.
    let round = matches!(frame, FrameId::Body(_)) && pad.pos.length() > STATION && gravity.length() > 0.5 && pos.dot(gravity) < 0.0;
    if !round {
        let off = pad.pos - pos;
        let flat = off.reject_from_normalized(pad.up);
        return Bearing {
            up: pad.up,
            towards: flat.normalize_or(pad.heading),
            range: flat.length(),
            height: -off.dot(pad.up),
        };
    }
    let up = pos.normalize();
    let off = pad.pos - pos;
    let flat = off.reject_from_normalized(up);
    Bearing {
        up,
        towards: flat.try_normalize().unwrap_or_else(|| up.any_orthonormal_vector()),
        range: up.angle_between(pad.pos.normalize()) * pad.pos.length(),
        height: pos.length() - pad.pos.length(),
    }
}

/// Height above a pad that clears the land within hovering range of it, with room to spare. `height`
/// gives the height of the ground at a position, measured from the pad's level. Work it out once per
/// pad and keep it.
pub fn clearance(pad: &LandingTarget, height: impl Fn(DVec3) -> f64) -> f64 {
    let ahead = pad.attitude() * DVec3::NEG_Z;
    let right = ahead.cross(pad.up);
    let mut tallest: f64 = 0.0;
    for ring in 1..=40 {
        for k in 0..48 {
            let (s, c) = (k as f64 / 48.0 * std::f64::consts::TAU).sin_cos();
            tallest = tallest.max(height(pad.pos + (ahead * c + right * s) * (ring as f64 * HOVER_RANGE * 1.2 / 40.0)));
        }
    }
    tallest + 80.0
}

/// How far round a place it must be smooth, metres.
const WINDOW: f64 = 1000.0;
/// Half a ship's length, over which bumps count, metres.
const BUMP: f64 = 13.0;
/// Land no steeper than this, rise over run, is worth a close look, at this many places at most.
const GENTLE: f64 = 0.05;
const CLOSE_LOOKS: usize = 400;

/// The smoothest place to put down without engines, within `reach` metres of a position on a moon.
/// `height` gives the height of the ground, from any fixed level, at a position. Returns the middle of
/// the smoothest stretch about 2 km across; put it in `state.landing` and `land` glides to it.
pub fn smoothest(near: DVec3, reach: f64, height: impl Fn(DVec3) -> f64) -> LandingTarget {
    let up = near.normalize();
    let ahead = up.any_orthonormal_vector();
    let right = ahead.cross(up);
    let place = |a: f64, r: f64| (near + (ahead * a + right * r)).normalize() * near.length();
    // Height of the whole area once, then the steepest step inside each round window of it.
    let half = (reach / 50.0).ceil().clamp(1.0, 200.0) as i32;
    let grid = (reach / half as f64).max(10.0);
    let window = (WINDOW / grid).ceil() as i32;
    let side = (2 * (half + window) + 1) as usize;
    let spot = |i: usize| (i as i32 - half - window) as f64 * grid;
    let land: Vec<f64> = (0..side * side).map(|k| height(place(spot(k / side), spot(k % side)))).collect();
    let step = |k: usize| (land[k] - land[k - 1]).abs().max((land[k] - land[k - side]).abs());
    let mut tried = Vec::new();
    // Try places a few steps apart; neighbours are nearly the same.
    for i in (-half..=half).step_by(4) {
        for j in (-half..=half).step_by(4) {
            let (a, r) = (i as f64 * grid, j as f64 * grid);
            if a.hypot(r) > reach {
                continue;
            }
            let mut worst: f64 = 0.0;
            for di in -window + 1..=window {
                for dj in -window + 1..=window {
                    if di * di + dj * dj <= window * window {
                        let row = (i + di + half + window) as usize;
                        worst = worst.max(step(row * side + (j + dj + half + window) as usize));
                    }
                }
            }
            tried.push((worst / grid, a, r));
        }
    }
    // That says nothing of bumps between the spots, which break legs. So look closely at the gentlest:
    // how far the land is off a straight line between two places a ship's length apart.
    let bumpy = |a: f64, r: f64| {
        let ways = [(1.0, 0.0), (0.0, 1.0), (0.7, 0.7), (0.7, -0.7)];
        let along = ways.iter().flat_map(|w| (-12..=12).map(move |k| (w, k as f64 * 57.0)));
        along.map(|((x, z), k)| {
            let on = |o: f64| height(place(a + x * (k + o), r + z * (k + o)));
            ((on(-BUMP) + on(BUMP)) / 2.0 - on(0.0)).abs()
        }).fold(0.0, f64::max)
    };
    tried.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.hypot(a.2).total_cmp(&b.1.hypot(b.2))));
    let gentle = tried.iter().filter(|t| t.0 <= tried[0].0.max(GENTLE)).take(CLOSE_LOOKS);
    let marks = gentle.map(|&(steep, a, r)| (bumpy(a, r) + steep * 2.0, a, r));
    // Among equals, the nearest.
    let at = marks.min_by(|a, b| a.0.total_cmp(&b.0).then(a.1.hypot(a.2).total_cmp(&b.1.hypot(b.2)))).map_or((0.0, 0.0), |m| (m.1, m.2));
    let flat = place(at.0, at.1);
    let up = flat.normalize();
    let level = near.length() - height(near);
    LandingTarget::open(up * (level + height(flat)), up, ahead.reject_from_normalized(up).normalize())
}

/// The recommended height above the pad at a distance over the ground, metres.
pub fn line_height(pad: &LandingTarget, range: f64) -> f64 {
    let far = (range - HOVER_RANGE).max(0.0);
    let glide = far.min(80_000.0) * 0.12;
    let entry = (far - 80_000.0).max(0.0) * 0.3;
    pad.clearance.max(GATE_HEIGHT) + glide + entry.min(60_000.0)
}

/// The recommended level speed at a distance and height, m/s.
pub fn line_speed(range: f64, height: f64) -> f64 {
    let stop = (5.0 * (range - HOVER_RANGE).max(0.0)).sqrt() + 90.0;
    let top = 260.0 + 640.0 * smooth((height - 9_000.0) / 45_000.0);
    stop.min(top)
}

/// What the HUD needs to draw the guide line and say how the descent is going.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Descent {
    pub range: f64,
    pub height: f64,
    /// Height above (+) or below (-) the line.
    pub off_line: f64,
    /// Recommended speed, m/s.
    pub speed: f64,
    pub verdict: Verdict,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Verdict {
    Good,
    /// Heading for too much heat.
    TooSteep,
    /// Heading back out of the air.
    TooShallow,
}

/// How the present path compares with the line. `None` without a pad.
pub fn descent(state: &ShipState, env: &Env, spec: &ShipSpec) -> Option<Descent> {
    let pad = state.landing?;
    let b = bearing(state.pose.pos, state.pose.frame, env.gravity, &pad);
    let vel = state.vel.linear - env.rest;
    let speed = vel.length();
    let climb = vel.dot(b.up);
    let angle = if speed > 1.0 { (climb / speed).asin() } else { 0.0 };
    // Speed only matters up where it can hurt.
    let fast = speed > 600.0 && b.height > 15_000.0;
    let hot = state.visible.skin_temp as f64 > spec.heat.limit * 0.92;
    let verdict = if hot || fast && angle < -0.35 {
        Verdict::TooSteep
    } else if fast && climb > -speed * 0.01 {
        Verdict::TooShallow
    } else {
        Verdict::Good
    };
    Some(Descent {
        range: b.range,
        height: b.height,
        off_line: b.height - line_height(&pad, b.range),
        speed: line_speed(b.range, b.height),
        verdict,
    })
}

/// `count` points along the guide line from the ship's place over the ground down to the pad, in the
/// frame of the pose, ready to draw. Empty without a pad.
pub fn guide_line(state: &ShipState, env: &Env, count: usize) -> Vec<DVec3> {
    let Some(pad) = state.landing else { return Vec::new() };
    let b = bearing(state.pose.pos, state.pose.frame, env.gravity, &pad);
    let round = b.up != pad.up;
    let steps = count.max(2) - 1;
    (0..=steps)
        .map(|i| {
            let range = b.range * (1.0 - i as f64 / steps as f64);
            // The last stretch drops from the gate to the pad.
            let height = line_height(&pad, range).min(range * GATE_HEIGHT / 30.0);
            if round {
                let radius = pad.pos.length();
                let back = pad.pos.normalize();
                let away = b.up.reject_from_normalized(back).try_normalize().unwrap_or(back.any_orthonormal_vector());
                let turn = range / radius;
                (back * turn.cos() + away * turn.sin()) * (radius + height)
            } else {
                pad.pos - b.towards * range + pad.up * height
            }
        })
        .collect()
}

/// Flies to `state.landing` and sets down. `None` without a pad.
///
/// With engines it follows the guide line, slows to a hover and descends on the lift engines. With
/// dead engines and wings it glides, circles off spare height, flares and rolls out.
pub fn land(state: &ShipState, env: &Env, spec: &ShipSpec, held: &PilotInput) -> Option<PilotInput> {
    let pad = state.landing?;
    let b = bearing(state.pose.pos, state.pose.frame, env.gravity, &pad);
    let flow = Flow::new(state, env);
    let mut out = PilotInput {
        mode: if env.gravity.length() > 0.5 || env.air_density > 0.0 { FlightMode::Air } else { FlightMode::Work },
        gear_down: held.gear_down,
        assists: Assists { autoland: true, cruise: false, speed_limit: 0.0, ..Assists::default() },
        ..Default::default()
    };
    let powered = !state.faults.engines_dead && state.fuel > 0.0;
    if state.on_ground() && (b.range < 3.0 || !powered) {
        out.gear_down = true;
        out.lift_engines = powered && state.visible.lift > 0.0;
        return Some(out);
    }
    if !powered {
        if spec.wing.is_some() {
            glide(state, env, spec, &pad, &flow, &mut out);
        } else {
            // One short burn from the reserve, started as late as it can be.
            fall(state, env, spec, &mut out);
        }
        return Some(out);
    }

    let jammed = state.faults.flap_jam.iter().any(Option::is_some);
    let mass = state.mass(spec);
    let vel = state.vel.linear - env.rest;
    let level_vel = vel.reject_from_normalized(b.up);
    // High above the pad, dropping straight is quicker than following the line round.
    let near = b.range < HOVER_RANGE.max(b.height * 0.2) && level_vel.length() < DROP_LEVEL;
    let share = wing_share(&flow, env, spec, mass);
    let lift = spec.lift.as_ref().map_or(0.0, |l| l.engine.thrust * state.condition.lift);
    if spec.wing.is_some() && lift < mass * env.gravity.length() * 1.1 {
        // Nothing to hover on, so land like an aeroplane.
        glide(state, env, spec, &pad, &flow, &mut out);
        return Some(out);
    }
    // About to run dry on the way: get onto the wings while there is still height to do it.
    // Not when it dives straight at the pad with enough left to stop there and set down.
    let up = thrust(state, spec).y;
    let burns = spec.lift.as_ref().map_or(0.0, |l| lift / l.engine.exhaust) + up / spec.thrusters.exhaust;
    let stop = mass * (-vel.dot(b.up) * 1.1 + env.gravity.length() * 6.0) * burns / (lift + up);
    let over = b.range < b.height * 0.3 && state.fuel > stop;
    let far = b.range > HOVER_RANGE || b.height > 1_500.0 || share > 1.2 && !over;
    // Where the air is too thin to land on, the engines have to do it to the end.
    let glides = spec.wing.as_ref().is_some_and(|w| slowest(env, w, mass) < GLIDES);
    if glides && !jammed && far && state.fuel < spec.fuel_capacity * LAST_DROPS {
        glide(state, env, spec, &pad, &flow, &mut out);
        return Some(out);
    }
    // On the wings only the air brakes slow a ship, and a light one in thin air would fly past its pad.
    let grip = flow.q * spec.hull.drag_brake / mass;
    let too_thin = flow.speed * flow.speed - LEVEL_OUT * LEVEL_OUT > 2.0 * grip * b.range;
    if pad.door > 0.0 && b.range.max(b.height) < DOOR_RANGE {
        back_in(state, env, spec, &pad, &mut out);
    } else if near || spec.wing.is_none() && b.range < HOVER_RANGE * 2.0 {
        settle(state, env, spec, &pad, &b, &mut out);
    } else if share > 1.4 && b.height > 60.0 && !jammed && !(b.range < CLOSE && flow.speed < CLOSE_SPEED && too_thin) {
        cruise(state, env, spec, &pad, &b, &flow, &mut out);
    } else {
        carry(state, env, spec, &pad, &b, &mut out);
    }
    Some(out)
}

/// Turns the stick of a ship that hovers, or goes along level, so that it is upright and its nose comes
/// round to `towards`. Without weight nothing else levels it, and a burn can end any way up.
fn upright(state: &ShipState, env: &Env, spec: &ShipSpec, up: DVec3, towards: DVec3, out: &mut PilotInput) {
    out.rotate.y = yaw_to(state, spec, up, towards);
    if env.gravity.length() < 0.5 && env.air_density <= 0.0 {
        let yaw = out.rotate.y * state.pose.up().dot(up).max(0.0);
        out.rotate = lean_to(state, spec, up).with_y(yaw);
    }
}

/// Stick to bring the ship upright.
fn lean_to(state: &ShipState, spec: &ShipSpec, up: DVec3) -> DVec3 {
    let tilt = DVec3::Y.cross(state.pose.rot.inverse() * up);
    let over = state.pose.up().dot(up);
    // Exactly upside down either way round will do.
    let axis = tilt.try_normalize().unwrap_or(if over < 0.0 { DVec3::Z } else { DVec3::ZERO });
    (axis * tilt.length().atan2(over) / spec.limits.turn_rate).clamp(DVec3::splat(-0.6), DVec3::splat(0.6))
}

/// Push of the thrusters in the state they are in, N. Never quite 0, to divide by.
fn thrust(state: &ShipState, spec: &ShipSpec) -> DVec3 {
    spec.thrusters.push * state.condition.thrusters.max(0.1)
}

/// Slowest speed that the wings carry the ship at in this air, m/s.
fn slowest(env: &Env, w: &crate::spec::Wing, mass: f64) -> f64 {
    let best = w.lift_zero + w.lift_slope * w.stall * 0.88;
    (2.0 * mass * env.gravity.length().max(0.5) / (env.air_density.max(1e-4) * w.area * best)).sqrt()
}

/// Least climb, m/s, that keeps the ship above the land and roofs ahead, and the fastest it may go to
/// manage that. Without a look ahead it goes by the ground below and its slope, outside the part a
/// pad's clearance covers.
fn over_land(state: &ShipState, env: &Env, b: &Bearing) -> (f64, f64) {
    let level = (state.vel.linear - env.rest).reject_from_normalized(b.up);
    // Close in, the pad's clearance has already taken the ship up.
    let room = NEAR_ROOM + (LAND_ROOM - NEAR_ROOM) * smooth((b.range - HOVER_RANGE) / HOVER_RANGE);
    let (climb, most) = env.around.over_land(level.length(), room);
    (climb.max(over_slope(level, env, b)), most)
}

fn over_slope(level: DVec3, env: &Env, b: &Bearing) -> f64 {
    let Some(g) = env.ground.filter(|_| b.range > HOVER_RANGE) else { return f64::NEG_INFINITY };
    let rise = -level.dot(g.normal) / g.normal.dot(b.up).max(0.2);
    // Uphill, aim higher the faster it comes up.
    (LAND_ROOM + rise.max(0.0) * 4.0 - g.height) * 0.3 + rise
}

/// Stick to yaw the nose towards a level direction while upright.
fn yaw_to(state: &ShipState, spec: &ShipSpec, up: DVec3, towards: DVec3) -> f64 {
    let nose = state.pose.forward().reject_from_normalized(up).normalize_or(towards);
    let off = nose.cross(towards).dot(up).atan2(nose.dot(towards));
    (off * 0.6 / spec.limits.turn_rate.y).clamp(-1.0, 1.0)
}

/// Thin air or low speed: upright on the lift engines, moving along the line.
fn carry(state: &ShipState, env: &Env, spec: &ShipSpec, pad: &LandingTarget, b: &Bearing, out: &mut PilotInput) {
    out.lift_engines = true;
    out.assists.landing = false;
    out.gear_down = false;
    let vel = state.vel.linear - env.rest;
    let nose = state.pose.forward();
    let forward = vel.dot(nose);
    let facing = nose.dot(b.towards).max(0.0);
    let mut want = line_speed(b.range, b.height);
    if state.faults.flap_jam.iter().any(Option::is_some) {
        // A stuck flap would roll the ship over, so it stays off the wings and slow in thick air.
        out.assists.prevent_stall = false;
        want = want.min(jammed_speed(env));
    }
    let (least, most) = over_land(state, env, b);
    let want = want.min(most) * smooth((facing - 0.7) / 0.25);
    let over = b.height - line_height(pad, b.range);
    // Never drop faster than can be stopped above the line's lowest point.
    let safe = (2.0 * 3.0 * (b.height - pad.clearance.max(GATE_HEIGHT) * 0.6).max(0.0)).sqrt();
    let climb = (-over * 0.04).clamp(-250.0_f64.min(safe), 60.0);
    let climb = climb.max(least.min(60.0));
    let mass = state.mass(spec);
    let push = thrust(state, spec) / mass;
    let level_nose = nose.reject_from_normalized(b.up).normalize_or(b.towards);
    let asked = level_nose * want + b.up * climb;
    // The same hard braking as along the line, if the thrusters are up to it.
    let safe = env.around.keep_clear(asked, pad.pos - state.pose.pos, b.up, push.z.min(4.5));
    let (want, climb) = (safe.dot(level_nose), safe.dot(b.up).max(least.min(60.0)));
    if safe != asked {
        let right = level_nose.cross(b.up);
        out.translate.x = ((safe - vel).dot(right) * 0.8 / push.x).clamp(-1.0, 1.0);
    }
    out.translate.y = (climb / climb_range(&out.assists, env)).clamp(-1.0, 1.0);
    let ask = (want - forward) * 0.4;
    if ask > 0.0 {
        let main = spec.main.thrust * state.condition.main;
        out.throttle = (ask * mass / main.max(1.0)).clamp(0.021, 1.0);
        // With the main engines gone or weak, the thrusters push it along.
        if state.condition.main < 0.9 {
            out.translate.z = -((ask * mass - main) / thrust(state, spec).z).clamp(0.0, 1.0);
        }
    } else {
        // Air does most of the slowing. Winged ships need to come in cooler, wingless ones to save fuel.
        let most = if spec.wing.is_some() { 4.0 } else { 2.0 };
        out.translate.z = (-ask.max(-most) * mass / thrust(state, spec).z).clamp(0.0, 1.0);
    }
    upright(state, env, spec, b.up, b.towards, out);
}

/// Stick for a wanted climb angle and a wanted bank (positive left).
fn fly(state: &ShipState, spec: &ShipSpec, up: DVec3, flow: &Flow, climb: f64, bank: f64, out: &mut PilotInput) {
    let vel = state.pose.rot * flow.vel;
    let now = (vel.dot(up) / flow.speed.max(1.0)).clamp(-1.0, 1.0).asin();
    let pull = (climb - now) * flow.speed * 0.7 / pull_range(out, spec);
    // Going fast, stay belly-first: ease over instead of pushing the nose down.
    let push = 0.3 - 0.27 * smooth((flow.mach - 1.2) / 0.6);
    out.rotate.x = pull.clamp(-push, 0.5);
    let right = state.pose.rot * DVec3::X;
    let top = state.pose.up();
    let banked = right.dot(up).atan2(top.dot(up));
    out.rotate.z = ((bank - banked) * 1.2 / spec.limits.turn_rate.z).clamp(-0.6, 0.6);
}

/// Bank that turns the path onto a level direction.
fn bank_to(vel: DVec3, up: DVec3, towards: DVec3, gravity: f64, limit: f64) -> f64 {
    let track = vel.reject_from_normalized(up).normalize_or(towards);
    let off = track.cross(towards).dot(up).atan2(track.dot(towards));
    (off * 0.25 * vel.length() / gravity.max(1.0)).atan().clamp(-limit, limit)
}

/// On the wings, down the line towards the pad.
fn cruise(
    state: &ShipState,
    env: &Env,
    spec: &ShipSpec,
    pad: &LandingTarget,
    b: &Bearing,
    flow: &Flow,
    out: &mut PilotInput,
) {
    let vel = state.vel.linear - env.rest;
    let speed = vel.length().max(1.0);
    let ahead = b.range.min(speed * 12.0);
    let want_height = line_height(pad, b.range - ahead);
    // The ground curves away, so flying level means dipping the path a little.
    let climb = ((want_height - b.height) / ahead.max(500.0)).atan().clamp(-0.45, 0.25);
    // Up high, come down no faster than the thin air can slow the ship.
    let climb = climb.max(-(b.height * 0.006).clamp(60.0, 250.0) / speed);
    let (least, most) = over_land(state, env, b);
    let (higher, aside) = env.around.dodge(vel, b.up);
    let climb = (climb + higher).clamp(-0.45, 0.45).max((least / speed).clamp(-1.0, 0.45));
    // Low down, a wide ship must not dip a wingtip into the ground.
    let room = env.ground.map_or(f64::INFINITY, |g| g.height - 25.0) / (spec.size.z * 0.5);
    let limit = room.clamp(0.05, 1.0).asin().min(0.8);
    let bank = (bank_to(vel, b.up, b.towards, env.gravity.length(), limit) + aside).clamp(-limit, limit);
    out.gear_down = false;
    out.assists.landing = false;
    fly(state, spec, b.up, flow, climb, bank, out);
    let mut want = line_speed(b.range, b.height).min(most);
    let mass = state.mass(spec);
    let turn = speed * speed / env.gravity.length().max(1.0);
    if vel.normalize().dot(b.towards) < 0.7 && b.range < turn * 2.5 {
        // Too fast to turn onto a pad this close: slow down first.
        let share = wing_share(flow, env, spec, mass).max(0.01);
        want = want.min((1.5 * speed / share.sqrt()).max(110.0));
    }
    let ask = (want - speed) * 0.3 + env.gravity.length() * climb.sin();
    if ask > 0.0 || speed < want {
        // Drag at a middling lift-to-drag ratio, then correct.
        out.throttle = ((ask + env.gravity.length() / 6.0) * mass / spec.main.thrust).clamp(0.0, 1.0);
    } else {
        out.translate.z = (-ask / 3.0).clamp(0.0, 1.0);
    }
}

/// Fastest nose-first drop, m/s, that can still level out at [`DIVE_ABOVE`]. It counts on the air
/// brakes and thrusters together: stopping late and hard costs the least fuel.
///
/// Also gives the push of the brakes and thrusters, N, that keeps to it from here.
fn dive_speed(env: &Env, spec: &ShipSpec, back: f64, mass: f64, height: f64, g: f64) -> (f64, f64) {
    const STEPS: usize = 40;
    let thin = env.air_density <= 1e-9;
    // How the air thickens on the way down, near enough: by a fixed share for each metre.
    let deep = if thin { 1.0 } else { env.pressure / (env.air_density * (g * env.gravity.length()).sqrt().max(0.5)) };
    let step = (height - DIVE_ABOVE).max(0.0) / STEPS as f64;
    let most = (spec.limits.g * EARTH_G * mass * 0.7).max(back * 0.9);
    let (mut square, mut slowing) = (LEVEL_OUT * LEVEL_OUT, 0.0);
    for i in 0..STEPS {
        let below = height - DIVE_ABOVE - (i as f64 + 0.5) * step;
        let air = if thin { 0.0 } else { env.air_density * (below / deep).exp() };
        let q = 0.5 * air * square;
        slowing = ((q * spec.hull.drag_brake + back) * 0.85).min(most);
        let push = slowing + q * spec.hull.drag_front * 0.7;
        square += 2.0 * (push / mass - g).max(0.3) * step;
        square = square.min(2.0 * DIVE_PUSH / air.max(1e-9));
    }
    // At the most the air or the hull may bear there is nothing to slow down for yet.
    let speed = square.sqrt().min(DIVE_MOST);
    (speed, if speed < DIVE_MOST { slowing } else { 0.0 })
}

/// Nose first straight down over the pad. A winged ship falls too slowly on its belly.
#[allow(clippy::too_many_arguments)]
fn dive(state: &ShipState, env: &Env, spec: &ShipSpec, pad: &LandingTarget, b: &Bearing, height: f64, want: DVec3, out: &mut PilotInput) {
    let vel = state.vel.linear - env.rest;
    let sink = -vel.dot(b.up);
    let mass = state.mass(spec);
    // Gravity at the pad: it grows on the way down.
    let g = env.gravity.length() * (1.0 + b.height.max(0.0) / pad.pos.length().max(1.0)).powi(2);
    let thrusters = thrust(state, spec);
    let (speed, slowing) = dive_speed(env, spec, thrusters.z, mass, height, g);

    let most = control::slowing(spec, &Flow::new(state, env), mass, thrusters.z);
    // Thrusters keep it over the pad. In thick air the nose leans the way the ship should drift.
    let slide = (want - vel).reject_from_normalized(b.up);
    let push = state.pose.rot.inverse() * slide * 0.8 * mass / thrusters;
    out.translate = DVec3::new(push.x, push.y, 0.0).clamp(DVec3::NEG_ONE, DVec3::ONE);
    let drift = slide / sink.max(100.0) * smooth(0.5 * env.air_density * sink * sink / 10_000.0);
    let nose = (drift.clamp_length_max(0.25) - b.up).normalize();
    // Belly so that pulling up ends facing the way the pad does.
    let back = pad.heading.reject_from_normalized(nose).normalize_or(nose.any_orthonormal_vector());
    let aim = DQuat::from_mat3(&DMat3::from_cols(nose.cross(back), back, -nose));
    out.rotate = (turn_between(state.pose.rot, aim) * 1.2 / spec.limits.turn_rate).clamp(DVec3::NEG_ONE, DVec3::ONE);
    out.lift_engines = false;
    out.assists.hold_velocity = false;
    let ask = (speed - sink) * 0.5;
    if ask > 0.0 {
        let down = state.pose.forward().dot(-b.up);
        out.throttle = (ask * mass / spec.main.thrust * smooth((down - 0.9) / 0.09)).clamp(0.0, 1.0);
    } else {
        out.translate.z = -ask * mass / most;
    }
    let there = smooth((sink / speed - 0.94) / 0.06);
    out.translate.z = (out.translate.z + there * slowing / most).min(1.0);
    out.throttle *= 1.0 - there;
}

/// Whether hovering costs more than there is to spare.
fn short_of_fuel(state: &ShipState, spec: &ShipSpec) -> bool {
    state.fuel < spec.fuel_capacity * THRIFTY
}

/// Fastest a ship with a stuck flap should go through this air, m/s.
fn jammed_speed(env: &Env) -> f64 {
    (2.0 * JAMMED_PUSH / env.air_density.max(1e-9)).sqrt().min(DROP_MOST)
}

/// Fastest drop, m/s, that the lift engines and thrusters can still stop in this much height, and
/// that the air will bear: high up as fast as it can brake from, 200 m/s where the air is thick.
fn drop_speed(state: &ShipState, env: &Env, spec: &ShipSpec, height: f64) -> f64 {
    let lift = spec.lift.as_ref().map_or(0.0, |l| l.engine.thrust * state.condition.lift);
    let spare = (lift + thrust(state, spec).y) / state.mass(spec) - env.gravity.length();
    let stop = (2.0 * spare.max(1.0) * 0.5 * height.max(0.0)).sqrt();
    let air = (2.0 * DROP_PUSH / env.air_density.max(1e-9)).sqrt();
    let jammed = state.faults.flap_jam.iter().any(Option::is_some);
    stop.min(air).min(if jammed { jammed_speed(env) } else { DROP_MOST })
}

/// Slow to a hover over the pad and come down on it.
fn settle(state: &ShipState, env: &Env, spec: &ShipSpec, pad: &LandingTarget, b: &Bearing, out: &mut PilotInput) {
    out.lift_engines = true;
    out.assists.prevent_stall = false; // Not on the wings.
    out.gear_down = b.height < 1500.0 && Flow::new(state, env).felt_speed() < spec.gear.max_speed * 0.8;
    let stand = spec.standing_height();
    let height = b.height - stand;
    let vel = state.vel.linear - env.rest;
    let off = b.towards * b.range;
    // Speed that the thrusters can still stop, square root far out and gentle close in.
    let jammed = state.faults.flap_jam.iter().any(Option::is_some);
    let push = thrust(state, spec);
    let brake = push.x.min(push.z) / state.mass(spec) * 0.35;
    let ease = (2.0 * brake * b.range).sqrt().min(b.range * 0.35).min(if jammed { jammed_speed(env) } else { f64::INFINITY });
    let (least, most) = over_land(state, env, b);
    // Below what hands it back to `carry`, which would turn it level, brake and hand it over again.
    let want = b.towards * ease.min(most).min(DROP_LEVEL * 0.85);

    let over_pad = b.range < 1.5 && vel.reject_from_normalized(b.up).length() < 0.6;
    let turned = state.pose.forward().dot(pad.heading) > 0.99;
    // Without legs it comes down on its belly, and waiting for them would only burn the tank dry.
    let last = over_pad && turned && (state.visible.gear >= 1.0 || state.faults.gear_lost);
    // Between the walls of a bay it goes on down whatever the roof does.
    let roof = env.around.roof;
    let between = roof.is_some_and(|r| height < r.top && b.range < 8.0);
    let last = last && (between || !roof.is_some_and(|r| r.shut));
    let gate = if last {
        0.0
    } else {
        // Among cliffs, stay above them until over the pad.
        let open = 12.0 + GATE_HEIGHT * smooth(b.range / HOVER_RANGE);
        match roof {
            _ if b.range > 8.0 => open.max(pad.clearance),
            // Pushed off the middle on the way in, it stays at that height until it is back.
            Some(r) => if between { height } else { r.top + OVER_ROOF },
            None => 12.0,
        }
    };
    let gap = gate - height;
    // Only ships that can brake on their nose thrusters and pull up smartly.
    let nimble = push.z / state.mass(spec) - env.gravity.length() > 2.5 && spec.limits.turn_rate.x > 0.4;
    let clear = !env.around.below(off - b.up * (height - DIVE_ABOVE * 0.25), vel);
    if clear && spec.wing.is_some() && nimble && !jammed && b.range < -gap * 0.3 && (-gap > DIVE_ABOVE || -gap > DIVE_ABOVE * 0.4 && -vel.dot(b.up) > LEVEL_OUT * 1.1) {
        dive(state, env, spec, pad, b, -gap, want, out);
        return;
    }
    if last && state.faults.gear_lost && b.height < spec.size.y && (vel.length() < 0.4 || state.visible.lift <= 0.0) {
        // Down on its belly: shut everything off, and leave it off when the wind shoves the ship.
        out.lift_engines = false;
        out.assists.hold_velocity = false;
        return;
    }
    let climb = if gap > 0.0 {
        (gap * 0.4).min(12.0)
    } else {
        -(-gap * if short_of_fuel(state, spec) { 0.4 } else { 0.2 }).min(drop_speed(state, env, spec, -gap))
    } - if last { 0.9 } else { 0.0 };
    let climb = climb.max(least.min(60.0));
    let asked = want + b.up * climb;
    let safe = env.around.keep_clear(asked, pad.pos + b.up * stand - state.pose.pos, b.up, brake * 1.5);
    let (want, climb) = (safe.reject_from_normalized(b.up), safe.dot(b.up).max(least.min(60.0)));

    let inv = state.pose.rot.inverse();
    if ease < HOVER_SPEED && vel.reject_from_normalized(b.up).length() < HOVER_SPEED * 1.2 && height < 1500.0 {
        // Close in, the landing assist holds whatever speed is asked for.
        out.translate = inv * want / HOVER_SPEED;
        out.translate.y = climb / climb_range(&out.assists, env);
    } else {
        out.assists.landing = false;
        let mass = state.mass(spec);
        let ask = inv * ((want - vel).reject_from_normalized(b.up) * 0.8 * mass) / push;
        out.translate = ask;
        out.translate.y = climb / climb_range(&out.assists, env);
    }
    out.translate = out.translate.clamp(DVec3::NEG_ONE, DVec3::ONE);
    let face = if off.length() < 60.0 { pad.heading } else { b.towards };
    upright(state, env, spec, b.up, face, out);
}

/// How high a ship's feet are held on the way in. The Drudge just goes under the beam over the door with
/// her feet level with the floor, and slides in on them.
fn door_feet(spec: &ShipSpec) -> f64 {
    if spec.standing_height() > 7.0 { DOOR_FEET_TALL } else { DOOR_FEET }
}

/// Where a ship stops in front of the hangar its pad is in, before it goes in through the door.
pub fn door_gate(pad: &LandingTarget, spec: &ShipSpec) -> DVec3 {
    let far = pad.door + spec.size.x.max(spec.size.z) * 0.5 + 20.0;
    pad.pos + pad.heading * far + pad.up * (spec.standing_height() + door_feet(spec))
}

/// Into a hangar, tail first, so that the nose looks out when it is down. It stops in front of the door,
/// lines up, and only then goes in.
fn back_in(state: &ShipState, env: &Env, spec: &ShipSpec, pad: &LandingTarget, out: &mut PilotInput) {
    out.lift_engines = true;
    out.gear_down = true;
    // Small climbs here, for which the stick has to mean what it means to a pilot who hovers.
    out.assists.autoland = false;
    let (up, ahead) = (pad.up, pad.heading);
    let off = state.pose.pos - pad.pos;
    let (height, far) = (off.dot(up) - spec.standing_height(), off.dot(ahead));
    let side = off.reject_from_normalized(up).reject_from_normalized(ahead);
    let vel = state.vel.linear - env.rest;
    let half = spec.size.x.max(spec.size.z) * 0.5;
    let gate = (door_gate(pad, spec) - pad.pos).dot(ahead);

    let square = state.pose.forward().dot(ahead) > 0.998 && state.pose.up().dot(up) > 0.998;
    let lined_up = square && side.length() < DOOR_OFF && (height - door_feet(spec)).abs() < 0.5 && state.visible.gear >= 1.0;
    // Once its tail is in the doorway there is no turning back for a small push off the line.
    // Far behind it, over it or under it, it is as much outside as anywhere.
    let inside = far < pad.door + half && far > -half && side.length() < 3.0 && height.abs() < 10.0;
    let over_pad = far.abs() < 0.6 && side.length() < 0.6 && vel.reject_from_normalized(up).length() < 0.4;
    let beside = far < gate - 10.0;
    let via = env.around.via.filter(|_| !inside);
    let (to, most) = if let Some(v) = via {
        (v.to - state.pose.pos, v.most.min(DOOR_SPEEDS.0))
    } else if inside || lined_up && far < gate + 5.0 {
        (-ahead * far - side, DOOR_SPEEDS.1)
    } else if beside {
        (ahead * (gate + 20.0 - far), DOOR_SPEEDS.1 * 2.0) // beside or behind the hangar: out in front first
    } else {
        (ahead * (gate - far) - side, DOOR_SPEEDS.0)
    };
    let push = thrust(state, spec) / state.mass(spec) * 0.35;
    let brake = push.x.min(push.z);
    let want = to.normalize_or_zero() * (2.0 * brake * to.length()).sqrt().min(to.length() * 0.35).min(most);
    let climb = if via.is_some() {
        out.assists.autoland = true; // full stick climbs as fast as it goes along
        want.dot(up)
    } else if over_pad {
        -0.7
    } else if state.on_ground() {
        2.0 // the floor's weight took hold in the doorway, before the lift engines were up
    } else if beside && !inside && !lined_up {
        0.0 // there may be another hangar below
    } else {
        ((door_feet(spec) - height) * 0.4).clamp(-HOVER_CLIMB, HOVER_CLIMB)
    };
    let asked = want.reject_from_normalized(up) + up * climb;
    let berth = pad.pos + up * spec.standing_height() - state.pose.pos;
    let safe = if state.on_ground() { asked } else { env.around.keep_clear(asked, berth, up, brake * 1.5) };
    let inv = state.pose.rot.inverse();
    out.translate = inv * safe / HOVER_SPEED;
    out.translate.y = safe.dot(up) / climb_range(&out.assists, env);
    out.translate = out.translate.clamp(DVec3::NEG_ONE, DVec3::ONE);
    // Nose first on the way there, then turned round. A large hangar is deeper than that, and it backs in.
    let face = if to.length() > 150.0 && !inside && !(via.is_none() && lined_up && far < gate + 5.0) { to.normalize_or(ahead) } else { ahead };
    upright(state, env, spec, up, face, out);
}

/// Engines out, on the wings: hold a good gliding speed, lose spare height in circles, flare, roll.
fn glide(state: &ShipState, env: &Env, spec: &ShipSpec, pad: &LandingTarget, flow: &Flow, out: &mut PilotInput) {
    let mut b = bearing(state.pose.pos, state.pose.frame, env.gravity, pad);
    // Aim short by the length of the float and the roll, so as to stop near the pad.
    b.range = (b.range - 800.0).max(0.0);
    let w = spec.wing.as_ref().expect("only called for winged ships");
    let gravity = env.gravity.length().max(0.5);
    let vel = state.vel.linear - env.rest;
    let feet = env.ground.map_or(b.height, |g| g.height) - spec.standing_height();

    // Slowest flying speed now, and the speed that glides farthest.
    let slow = slowest(env, w, state.mass(spec));
    let good = slow * 1.45;
    out.gear_down = feet < 700.0 && flow.felt_speed() < spec.gear.max_speed;
    out.assists.landing = false;

    if state.telemetry.feet_down > 0 {
        out.gear_down = true;
        return; // Wheels down, throttle shut: the brakes do the rest.
    }

    // Straight in when the pad is a fair glide away; otherwise circle it until it is.
    let fair = b.range / 4.0 + 250.0;
    let circling = feet > CIRCLE_EXIT && b.height > fair && b.range < CIRCLE * 2.5;
    let course = if circling {
        let around = b.up.cross(b.towards);
        // A slippery ship would circle for half an hour, so spill the height it cannot use.
        out.translate.z = ((b.height - fair - 3000.0) / 3000.0).clamp(0.0, 1.0);
        around + b.towards * ((b.range - CIRCLE) / 1500.0).clamp(-2.0, 2.0)
    } else if feet < 400.0 {
        // Too low to manoeuvre: straighten up and land ahead.
        vel
    } else {
        b.towards
    };
    let limit = if feet < 300.0 { 0.2 } else { 0.7 };
    let mut bank = bank_to(vel, b.up, course, gravity, limit);
    if feet > 300.0 {
        // Nothing to spare for a climb, but a turn costs little.
        bank = (bank + env.around.dodge(vel, b.up).1).clamp(-limit, limit);
    }

    // Speed is held with the climb angle, starting from the angle this ship glides at.
    let steady = -0.14 - 0.10 * state.visible.gear as f64;
    let mut climb = (steady + (flow.speed - good) / good * 0.6).clamp(-0.5, 0.15);
    if !circling && feet > 150.0 && b.range > 500.0 {
        // Steeper than a five to one glide needs brakes; all of them by three to one.
        let slope = (b.height - 60.0) / b.range;
        out.translate.z = ((slope - 0.2) / 0.13).clamp(0.0, 1.0);
        climb -= 0.10 * out.translate.z;
    }
    if !state.faults.engines_dead && state.fuel > 0.0 && feet > 90.0 && b.height < b.range / 5.0 + 100.0 {
        // Engines still push: fly level at a good speed until the pad is a fair glide away.
        let speed = good.max(90.0);
        climb = ((b.range / 5.0 + 100.0 - b.height) / 2000.0).clamp(0.0, 0.12);
        let mass = state.mass(spec);
        out.translate.z = 0.0;
        out.throttle = ((speed - flow.speed) * 0.3 + gravity * (climb + 0.17)) * mass / spec.main.thrust;
        out.throttle = out.throttle.clamp(0.0, 1.0);
    }
    // Flare: sink dies away with height.
    if feet < 90.0 {
        bank = 0.0;
        // Follow the ground if it rises or falls ahead.
        let track = vel.reject_from_normalized(b.up).normalize_or_zero();
        let rise = env.ground.map_or(0.0, |g| -track.dot(g.normal) / b.up.dot(g.normal).max(0.5)).clamp(-0.15, 0.15);
        climb = rise - (0.6 + feet.max(0.0) * 0.2) / flow.speed.max(20.0);
    }
    fly(state, spec, b.up, flow, climb, bank, out);
}

/// Height, m, that the emergency burn needs to stop a fall, and how fast the ground comes up, m/s.
fn reserve_needs(state: &ShipState, env: &Env, spec: &ShipSpec) -> Option<(f64, f64)> {
    let (ground, l) = (env.ground?, spec.lift.as_ref()?);
    let vel = state.vel.linear - env.rest;
    let up = env.up();
    // Flying on over rising ground, it comes up faster than she falls.
    let sink = (-vel.dot(up)).max(-vel.dot(ground.normal) / ground.normal.dot(up).max(0.5));
    let push = l.engine.thrust / state.mass(spec) * 0.8 - env.gravity.length();
    (push > 0.0).then(|| (sink * sink / (2.0 * push) + sink * 0.5 + 3.0, sink))
}

/// Seconds a pilot falling with dead engines and no wings has until the emergency burn must be lit. Half a
/// second to press the key is allowed for.
pub fn reserve_in(state: &ShipState, env: &Env, spec: &ShipSpec) -> Option<f64> {
    let powered = !state.faults.engines_dead && state.fuel > 0.0;
    if powered || spec.wing.is_some() || state.reserve <= 0.0 || state.visible.lift > 0.0 || state.is_down() {
        return None;
    }
    let (need, sink) = reserve_needs(state, env, spec)?;
    let feet = env.ground?.height - spec.standing_height();
    (sink > 1.0).then(|| ((feet - need) / sink - 0.5).max(0.0))
}

/// Engines out with no wings: drop belly-down, then one burn from the reserve.
fn fall(state: &ShipState, env: &Env, spec: &ShipSpec, out: &mut PilotInput) {
    out.gear_down = true;
    let Some(ground) = env.ground else { return };
    let feet = ground.height - spec.standing_height();
    out.lift_engines = reserve_needs(state, env, spec).is_some_and(|(need, _)| feet < need || state.visible.lift > 0.0);
    out.translate.y = -HOVER_CLIMB / climb_range(&out.assists, env);
}

/// The attitude the autopilot wants at the end, for tests and drawing a ghost ship.
pub fn parked(pad: &LandingTarget, spec: &ShipSpec) -> tl_core::Pose {
    tl_core::Pose {
        frame: FrameId::System,
        pos: pad.pos + pad.up * spec.standing_height(),
        rot: level(pad.heading, pad.up),
    }
}
