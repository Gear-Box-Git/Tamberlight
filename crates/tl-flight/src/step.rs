use crate::{
    aero::{self, Flow, Shape},
    auto, contact,
    control::{self, Plant, EARTH_G},
    dock,
    heat, Env, ShipSpec, ShipState,
};
use glam::{DQuat, DVec3};
use tl_core::ship::{FlightMode, PilotInput};

/// A light ship on her legs rocks this much from one step to the next, rad/s, without turning at all. Were
/// that not rest, she would creep along the floor for ever.
const ROCKING: f64 = 0.12;

/// Legs are stiff springs, so physics runs in slices no longer than this.
const SLICE: f64 = 1.0 / 120.0;
/// Air thicker than this shuts the heat panels and rules out travel mode, kg/m³.
pub const THIN_AIR: f64 = 1.0e-4;
/// Push of air that rips open heat panels off, Pa.
const PANEL_TEAR: f64 = 3000.0;

/// Moves one ship on by `dt` seconds. Same inputs, same result; safe with any input values.
pub fn step(state: &mut ShipState, input: &PilotInput, env: &Env, spec: &ShipSpec, dt: f64) {
    if !(dt > 0.0 && dt.is_finite()) {
        return;
    }
    let mut input = clean(input);
    if let Some(still) = dock::hold(state, &input, env, dt) {
        parts(state, &still, env, spec, dt);
        return;
    }
    if input.assists.autoland && input.rotate.abs().max_element() < 0.25 {
        if let Some(flown) = dock::fly(state, env, spec, &input).or_else(|| auto::land(state, env, spec, &input)) {
            input = flown;
        }
    }
    parts(state, &input, env, spec, dt);
    if crate::burn::run(state, &mut input, env, spec, dt) {
        return;
    }
    if !input.assists.cruise {
        state.cruise = None;
    } else if input.throttle > 0.02 || input.translate.z.abs() > 0.02 || state.cruise.is_none() {
        state.cruise = Some(-Flow::new(state, env).vel.z);
    }

    let slices = (dt / SLICE).ceil().max(1.0);
    let h = dt / slices;
    let start = state.pose.pos;
    let mut moved = Moved::default();
    for i in 0..slices as u32 {
        // Where the ship would be had it moved with the ground.
        let ground = start + env.rest * (i as f64 * h);
        slice(state, &input, env, spec, ground, h, &mut moved);
    }

    let flow = Flow::new(state, env);
    let t = &mut state.telemetry;
    t.airspeed = flow.speed;
    t.attack = flow.attack;
    t.slip = flow.slip;
    t.air_push = flow.q;
    t.felt_g = moved.felt / slices / EARTH_G;
    t.fuel_rate = moved.fuel / dt;
    let out = state.visible.gear > 0.05 && !state.faults.gear_lost;
    // Lift engines need no wind over the wings, and the autopilot knows what it is doing.
    let on_wings = state.on_wings && !input.assists.autoland;
    t.warnings.stall = on_wings && spec.wing.as_ref().is_some_and(|w| {
        flow.q > 100.0 && flow.mach < 1.5 && flow.attack.abs() > w.stall * 0.95 && state.visible.mode == FlightMode::Air
    });
    t.stall_near = match &spec.wing {
        Some(w) if on_wings && flow.q > 100.0 && flow.mach < 1.5 => (flow.attack.abs() / w.stall).min(1.0),
        _ => 0.0,
    };
    let reserve_in = auto::reserve_in(state, env, spec);
    let t = &mut state.telemetry;
    t.reserve_in = reserve_in;
    t.warnings.overheat = state.visible.skin_temp as f64 > spec.heat.limit * 0.92;
    t.warnings.gear_speed = out && flow.felt_speed() > spec.gear.max_speed;
    t.warnings.sink_rate = env.ground.is_some_and(|g| {
        let sink = -(state.vel.linear - env.rest).dot(g.normal);
        sink > spec.gear.max_sink && g.height - spec.standing_height() < sink * 5.0
    });
    t.warnings.low_fuel = state.fuel < spec.fuel_capacity * 0.15;
}

#[derive(Default)]
struct Moved {
    felt: DVec3,
    fuel: f64,
}

/// Never trust the network: no NaN, nothing past full stick.
fn clean(input: &PilotInput) -> PilotInput {
    let ok = |x: f64, lo: f64, hi: f64| if x.is_finite() { x.clamp(lo, hi) } else { 0.0 };
    let axes = |v: DVec3| DVec3::new(ok(v.x, -1.0, 1.0), ok(v.y, -1.0, 1.0), ok(v.z, -1.0, 1.0));
    let mut out = *input;
    out.translate = axes(input.translate);
    out.rotate = axes(input.rotate);
    out.throttle = ok(input.throttle, 0.0, 1.0);
    out.assists.speed_limit = ok(input.assists.speed_limit, 0.0, 1.0e7);
    out
}

/// Things that swing, fold and change over: mode, legs, heat panels.
fn parts(state: &mut ShipState, input: &PilotInput, env: &Env, spec: &ShipSpec, dt: f64) {
    let in_air = env.air_density > THIN_AIR;
    let powered = !state.faults.engines_dead;

    let slide = |now: f32, out: bool, seconds: f64| {
        let step = (dt / seconds.max(0.1)) as f32;
        if out { (now + step).min(1.0) } else { (now - step).max(0.0) }
    };
    let open = (input.mode == FlightMode::Travel || input.mode == FlightMode::Work && input.panels_open)
        && !in_air
        && !state.faults.panels_lost;
    state.visible.panels = slide(state.visible.panels, open, spec.limits.panel_time);
    let gear_time = if powered { spec.gear.time } else { spec.gear.time_by_hand };
    // Legs carrying weight stay locked.
    let legs = input.gear_down || state.on_ground();
    state.visible.gear = slide(state.visible.gear, legs && !state.faults.gear_lost, gear_time);

    let panels_ready = match input.mode {
        FlightMode::Travel => state.visible.panels >= 1.0,
        FlightMode::Air => state.visible.panels <= 0.0,
        FlightMode::Work => true,
    };
    if input.mode == state.visible.mode || (input.mode == FlightMode::Travel && in_air) {
        state.mode_change = 0.0;
    } else if state.mode_change <= 0.0 || state.mode_wanted != input.mode {
        state.mode_wanted = input.mode;
        state.mode_change = spec.limits.mode_time.max(dt);
    } else {
        state.mode_change = (state.mode_change - dt).max(1e-9);
        if state.mode_change <= 1e-6 && panels_ready {
            state.visible.mode = input.mode;
            state.mode_change = 0.0;
        }
    }
    if state.visible.mode == FlightMode::Travel && in_air {
        state.visible.mode = FlightMode::Work;
    }

    // Inside a burn's shell the air only meets the ship's ordinary speed.
    let shell = state.burn.and_then(|b| b.elapsed.map(|t| b.drift(t)));
    let real = state.vel.linear;
    state.vel.linear = shell.unwrap_or(real);
    let flow = Flow::new(state, env);
    state.vel.linear = real;
    if state.visible.gear > 0.05 && flow.felt_speed() > spec.gear.max_speed * 1.5 {
        state.faults.gear_lost = true;
        state.visible.gear = 0.0;
        state.hull = (state.hull - 0.05).max(0.0);
    }
    if state.visible.panels > 0.1 && flow.q > PANEL_TEAR {
        state.faults.panels_lost = true;
        state.visible.panels = 0.0;
        state.hull = (state.hull - 0.05).max(0.0);
    }

    let temp = heat::hull(state.visible.skin_temp as f64, &flow, env, spec, state.condition.tiles_lost, dt);
    state.visible.skin_temp = temp as f32;
    let over = temp / spec.heat.limit - 1.0;
    if over > 0.0 {
        state.hull = (state.hull - over * 0.4 * dt).max(0.0);
    }
    if state.hull <= 0.0 {
        state.faults.engines_dead = true;
    }
}

/// How a free ship's spin changes along its own axes. It keeps its turning momentum and never gains
/// energy: plain small steps would, and a tumbling ship would spin up until the numbers broke.
fn tumble(spin: DVec3, inertia: DVec3, h: f64) -> DVec3 {
    let momentum = inertia * spin;
    let half = DQuat::from_scaled_axis(-spin * h * 0.5) * momentum / inertia;
    let after = DQuat::from_scaled_axis(-half * h) * momentum / inertia;
    let energy = |s: DVec3| (inertia * s).dot(s);
    let gain = energy(after) / energy(spin).max(1e-12);
    if gain > 1.0 { after / gain.sqrt() } else { after }
}

/// Force and torque, ship axes, of legs left out faster than they are made for: they flutter, harder and
/// harder until they tear off. It goes by the way flown, not by a clock, so client and server shake alike.
fn buffet(state: &ShipState, flow: &Flow, spec: &ShipSpec, mass: f64, inertia: DVec3) -> (DVec3, DVec3) {
    let over = (flow.felt_speed() / spec.gear.max_speed - 1.0) / 0.5;
    if over <= 0.0 || state.visible.gear <= 0.05 || state.faults.gear_lost {
        return Default::default();
    }
    let hard = over.min(1.0) * state.visible.gear as f64;
    // About one flutter in 20 metres.
    let at = state.pose.pos.dot(state.vel.linear.normalize_or_zero()) * 0.3;
    let (a, b) = (at.sin(), (at * 1.37 + 1.0).sin());
    (DVec3::new(0.8 * b, 2.5 * a, 0.0) * mass * hard, DVec3::new(0.5 * b, 0.15 * a, 0.5 * a) * inertia * hard)
}

fn slice(state: &mut ShipState, input: &PilotInput, env: &Env, spec: &ShipSpec, start: DVec3, h: f64, moved: &mut Moved) {
    let mass = state.mass(spec);
    let inertia = spec.gyration * spec.gyration * mass;
    let rot = state.pose.rot;
    let inv = rot.inverse();
    let flow = Flow::new(state, env);
    state.on_wings = control::on_wings(state, input, &flow, env, spec, mass);
    let condition = state.condition;
    let powered = !state.faults.engines_dead && state.fuel > 0.0;
    let loss = |k: f64| 1.0 - k * (env.pressure / 101_325.0).clamp(0.0, 1.0);
    let boost = if input.boost { spec.main.boost } else { 1.0 };
    let main_thrust = if powered { spec.main.thrust * boost * loss(spec.main.nozzle_loss) * condition.main.max(0.0) } else { 0.0 };
    // The emergency reserve also feeds enough of the thrusters to stay upright.
    let on_reserve = !powered && state.reserve > 0.0;
    let lift_thrust = match &spec.lift {
        Some(l) if powered => l.engine.thrust * loss(l.engine.nozzle_loss) * condition.lift.max(0.0),
        Some(l) if on_reserve => l.engine.thrust * loss(l.engine.nozzle_loss),
        _ => 0.0,
    };

    let mut shape = Shape {
        gear: state.visible.gear as f64,
        panels: state.visible.panels as f64,
        landing_flaps: if state.visible.mode == FlightMode::Air { state.visible.gear as f64 } else { 0.0 },
        brake: 0.0,
    };
    let spin = inv * state.vel.angular;
    let air = aero::forces(&flow, spin, &shape, env, spec);
    let plant = Plant {
        state,
        env,
        spec,
        flow: &flow,
        shape,
        air: air.force,
        mass,
        main_thrust,
        lift_thrust,
        thrusters: if powered {
            condition.thrusters.max(0.0)
        } else if on_reserve {
            0.3
        } else {
            0.0
        },
        still: input.throttle < 0.02
            && input.translate.y < 0.02
            && input.rotate.abs().max_element() < 0.02
            && !state.on_wings,
    };
    let c = plant.command(input);
    shape.brake = c.brake;
    let mut air = aero::forces(&flow, spin, &shape, env, spec);
    for (extra, side) in condition.side_drag.into_iter().zip([-1.0, 1.0]) {
        let drag = -flow.vel * (0.5 * env.air_density * flow.speed * extra.max(0.0));
        air.force += drag;
        air.torque += DVec3::new(side * spec.size.z * 0.15, 0.0, 0.0).cross(drag);
    }

    // Engines follow the command as fast as they spool.
    let spool = |now: f64, want: f64, seconds: f64| {
        let step = h / seconds.max(0.01);
        now + (want - now).clamp(-step, step)
    };
    let throttle = if powered { spool(state.visible.throttle as f64, c.throttle.clamp(0.0, 1.0), spec.main.spool) } else { 0.0 };
    let lift = match &spec.lift {
        Some(l) if lift_thrust > 0.0 => spool(state.visible.lift as f64, c.lift, l.engine.spool),
        _ => 0.0,
    };
    let push = if powered { c.push } else { DVec3::ZERO };

    // Everything that pushes at the empty ship's centre turns the ship when cargo moves the balance.
    let balance = state.balance(spec);
    let engines = DVec3::new(0.0, lift * lift_thrust, -throttle * main_thrust) + push;
    let load = -balance.cross(air.force + engines);
    let shake = buffet(state, &flow, spec, mass, inertia);
    let outside = air.torque + load + shake.1;
    // The computer is not told how the load was stowed. The pilot feels a heavy tail lift the nose, and holds
    // it with the stick or moves the crates; the drift assist only keeps a heavy side from rolling her over.
    let help = &input.assists;
    let known = air.torque
        + if help.autoland {
            load
        } else if help.hold_velocity {
            load.with_x(0.0)
        } else {
            DVec3::ZERO
        };
    let steer = control::steer(&plant, c.rate, known, inertia);

    let height = env.ground.map_or(f64::INFINITY, |g| g.height + (state.pose.pos - start).dot(g.normal));
    let hit = contact::forces(state, env, spec, height, input.throttle < 0.02);

    let push_world = rot * (air.force + engines + shake.0) + hit.force;
    let mut accel = push_world / mass;
    moved.felt += inv * accel;
    accel += env.gravity - 2.0 * env.frame_spin.cross(state.vel.linear);
    // With next to no weight the feet cling, so ships stay put on station pads.
    let staying = input.throttle < 0.02 && input.translate.y < 0.02;
    if let (Some(g), true, true) = (env.ground, hit.feet_down > 0, staying) {
        accel -= g.normal * (1.5 - env.gravity.length()).max(0.0);
    }

    // Fuel. Turning thrusters sit about a third of the ship's length from the middle.
    if powered {
        let arm = spec.size.x / 3.0;
        let small = push.abs().element_sum() + steer.from_thrusters.abs().element_sum() / arm;
        let mut used = throttle * main_thrust / spec.main.exhaust + small / spec.thrusters.exhaust;
        if let Some(l) = &spec.lift {
            used += lift * lift_thrust / l.engine.exhaust;
        }
        let used = ((used * condition.fuel_use + condition.fuel_leak).max(0.0) * h).min(state.fuel);
        state.fuel -= used;
        moved.fuel += used;
    } else if on_reserve {
        let turning = (steer.from_thrusters / spec.thrusters.torque).abs().element_sum();
        let lift = lift + turning * 0.1;
        state.reserve = (state.reserve - lift * h).max(0.0);
    }

    // A hard touch hurts once, on the way in.
    let touching = hit.feet_down > 0 || hit.scraping;
    if height > spec.standing_height() + 3.0 {
        state.telemetry.touchdown = 0.0;
    } else if touching {
        state.telemetry.touchdown = state.telemetry.touchdown.max(hit.sink);
    }
    let safe = if hit.scraping { 0.5 } else { spec.gear.max_sink };
    if touching && hit.sink > safe {
        // Spread over the time the legs take to squash, about a tenth of a second.
        state.hull = (state.hull - (hit.sink - safe) / spec.gear.max_sink * 3.0 * h).max(0.0);
        if hit.feet_down > 0 && hit.sink > spec.gear.max_sink * 2.0 {
            state.faults.gear_lost = true;
            state.visible.gear = 0.0;
        }
    }

    state.hull = (state.hull - hit.grind * 6.0e-4 * h).max(0.0);

    let turning = inv * hit.torque + steer.torque + outside;
    let spin = tumble(spin, inertia, h) + turning / inertia * h;
    state.vel.angular = rot * spin;
    state.vel.linear += accel * h;

    // On its belly a ship has no brakes, so there it may still creep before the wind.
    // Grip only builds up with speed, so on her feet with her nose down a slope of 9 degrees she creeps at 0.07.
    let slow = if hit.scraping { contact::CREEP * 0.5 } else { 0.08 };
    let settled = if hit.scraping { hit.points >= 3 && state.faults.gear_lost } else { hit.feet_down >= 3 };
    let parked = settled
        && staying
        && lift < 0.01
        && throttle < 0.01
        && (state.vel.linear - env.rest).length() < slow
        && state.vel.angular.length() < if hit.scraping { 0.02 } else { ROCKING };
    if parked {
        state.vel.linear = env.rest;
        state.vel.angular = DVec3::ZERO;
    }

    state.pose.pos += state.vel.linear * h;
    state.pose.rot = (DQuat::from_scaled_axis(state.vel.angular * h) * rot).normalize();
    state.telemetry.feet_down = hit.feet_down;
    state.visible.throttle = throttle as f32;
    state.visible.lift = lift as f32;
    state.visible.flaps = steer.flaps.map(|f| f as f32);
}
