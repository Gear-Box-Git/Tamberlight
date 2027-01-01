use crate::{
    crew,
    guns,
    parts::*,
    rng,
    spec::SystemsSpec,
    state::*,
};

/// Bay temperatures at which trouble starts, kelvin: fuses, then the part itself, then fire.
pub const FUSE_TEMP: f64 = 440.0;
pub const PART_TEMP: f64 = 500.0;
pub const FIRE_TEMP: f64 = 520.0;
/// How far above ambient a bay sits at normal load with cooling keeping up.
const NORMAL_RISE: f64 = 80.0;
/// Seconds for a bay to settle.
const SETTLE: f64 = 25.0;
/// How much of the cooling works with the heat panels shut. A whole ship comes down through the air and
/// stands on a pad like that for as long as it likes, so it has to stay well clear of `FUSE_TEMP`: each
/// fuse the cooler loses makes everything hotter still.
const PANELS_SHUT: f64 = 0.85;
/// The longest the air plant takes to fill an empty room at ordinary power, seconds.
const FILLS: f64 = 60.0;

/// What flight and the world say about the ship this tick.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Outside {
    /// 0 shut, 1 fully open. From `ShipVisible`.
    pub panels: f64,
    pub throttle: f64,
    /// Outside air as a share of what people breathe, 0 in space.
    pub air: f64,
    /// Hottest part of the hull, kelvin.
    pub skin_temp: f64,
    /// Seconds of dark left after a Wick crossing, 0 at all other times. From `tl_flight::wick::Wick`.
    pub dark: f64,
}

impl Default for Outside {
    /// Open space, panels out.
    fn default() -> Self {
        Self { panels: 1.0, throttle: 0.5, air: 0.0, skin_temp: AMBIENT, dark: 0.0 }
    }
}

/// Moves a ship's insides on by `dt` seconds.
pub fn step(s: &mut Systems, spec: &SystemsSpec, out: &Outside, dt: f64, events: &mut Vec<Event>) {
    if s.structure <= 0.0 {
        return;
    }
    let before = s.status(spec);
    s.dark = out.dark > 0.0;
    crew::work(s, spec, dt, events);
    heat(s, spec, out, dt, events);
    shields(s, spec, dt);
    air(s, spec, out, dt);
    fire(s, spec, dt, events);
    guns::cool(s, spec, dt);
    if let Some(t) = &mut s.runaway {
        *t -= dt;
        if *t <= 0.0 {
            s.hull = 0.0;
            s.structure = 0.0;
        }
    }
    report(before, s, spec, events);
}

pub(crate) fn report(before: Status, s: &Systems, spec: &SystemsSpec, events: &mut Vec<Event>) {
    match (before, s.status(spec)) {
        (a, b) if a == b => {}
        (_, Status::Destroyed) => events.push(Event::Exploded),
        (_, Status::Disabled) => events.push(Event::Disabled),
        (_, Status::Working) => events.push(Event::Revived),
    }
}

/// How near the hottest part is to blowing its fuses: 0 at room temperature, 1 where they start to go.
pub fn heat_share(s: &Systems) -> f64 {
    let hottest = s.parts.iter().map(|p| p.temp).fold(AMBIENT, f64::max);
    ((hottest - AMBIENT) / (FUSE_TEMP - AMBIENT)).min(1.0)
}

/// How well heat leaves the bays, where 1 holds them at their normal temperature.
pub fn cooling(s: &Systems, spec: &SystemsSpec, out: &Outside) -> f64 {
    let used = s.blocks.iter().map(|&b| b as f64).sum::<f64>().min(s.supply(spec));
    let panels = PANELS_SHUT + (1.0 - PANELS_SHUT) * out.panels.clamp(0.0, 1.0);
    let c = Consumer::Cooling;
    // Coolant drifts round a little even with the pump dead.
    let pump = s.effect(spec, c).max(0.1);
    (pump * panels * spec.power.blocks as f64 / used.max(1.0)).clamp(0.05, 1.5)
}

fn heat(s: &mut Systems, spec: &SystemsSpec, out: &Outside, dt: f64, events: &mut Vec<Event>) {
    let flow = cooling(s, spec, out);
    let supply = s.supply(spec);
    let asked = s.blocks.iter().map(|&b| b as f64).sum::<f64>();
    let share = if asked > 0.0 { (supply / asked).min(1.0) } else { 0.0 };
    // A glowing hull soaks inwards.
    let soak = ((out.skin_temp - 900.0) / 600.0).clamp(0.0, 2.0) * NORMAL_RISE * 0.3;
    for kind in PartKind::ALL {
        let load = match kind {
            PartKind::Reactor => asked.min(supply) / spec.power.blocks as f64,
            PartKind::Scanner => 0.4,
            PartKind::Tanks => 0.1,
            _ => {
                let c = Consumer::ALL.into_iter().find(|c| *c != Consumer::Guns && c.part() == kind);
                c.map_or(0.0, |c| s.blocks[c as usize] as f64 / spec.power.normal[c as usize] as f64 * share)
            }
        };
        let room = spec.bay(kind).room;
        let room_fire = s.rooms[room].fire;
        let p = &mut s.parts[kind as usize];
        // The good fuses carry what the dead ones cannot, until the last one goes.
        let live = if p.fuses == 0 || p.health <= 0.0 { 0.0 } else { load };
        let scar = if p.patched { 1.3 } else { 1.0 };
        let made = NORMAL_RISE * live * p.part.traits().heat * scar + soak + room_fire * 60.0;
        p.temp += (made - flow * (p.temp - AMBIENT)) / SETTLE * dt;
        let temp = p.temp;
        if temp > FUSE_TEMP && rng::chance(&mut s.seed, dt / 30.0 * (1.0 + (temp - FUSE_TEMP) / 120.0)) {
            s.blow_fuse(kind, events);
        }
        if temp > PART_TEMP {
            let hp = s.part(kind).part.hp();
            s.hurt_part(kind, hp * 0.04 * (temp - PART_TEMP) / 50.0 * dt, events);
        }
        // Only a part that has already cooked catches light.
        if temp > FIRE_TEMP && s.part(kind).health <= 0.5 && rng::chance(&mut s.seed, dt / 6.0) {
            s.ignite(room, 0.1, events);
        }
    }
}

fn shields(s: &mut Systems, spec: &SystemsSpec, dt: f64) {
    // What strength there was waits for the dark to pass.
    if s.dark {
        return;
    }
    let effect = s.effect(spec, Consumer::Shield);
    let shares: Vec<f64> = (0..s.shield.sides.len()).map(|i| s.shield_share(spec, i)).collect();
    // Less power charges slower, but a whole generator always fills up. Only damage and dead fuses hold
    // it lower.
    let top = spec.shield.strength * s.shield_ceiling();
    for (i, (side, down)) in s.shield.sides.iter_mut().zip(&mut s.shield.down).enumerate() {
        let part = shares[i];
        if effect <= 0.0 {
            *side = (*side - spec.shield.strength * 0.25 * dt).max(0.0);
        } else if *down > 0.0 {
            *down -= dt * effect;
        } else if *side < top {
            *side = (*side + spec.shield.regen * part * effect * dt).min(top);
        } else {
            // Pushed past what the generator can hold: it settles back.
            *side = (*side - spec.shield.strength * 0.03 * dt).max(top);
        }
    }
}

fn air(s: &mut Systems, spec: &SystemsSpec, out: &Outside, dt: f64) {
    for (i, (a, b)) in spec.ways().enumerate() {
        if !s.way_open(i) {
            continue;
        }
        let (va, vb) = (spec.rooms[a].volume(), spec.rooms[b].volume());
        let part = (dt * 1.5).min(0.5) * va.min(vb);
        let air = (s.rooms[a].air - s.rooms[b].air) * part;
        let smoke = (s.rooms[a].smoke - s.rooms[b].smoke) * part * 0.3;
        s.rooms[a].air -= air / va;
        s.rooms[b].air += air / vb;
        s.rooms[a].smoke -= smoke / va;
        s.rooms[b].smoke += smoke / vb;
    }
    let plant = s.effect(spec, Consumer::Air).min(1.5);
    for (r, room) in s.rooms.iter_mut().zip(&spec.rooms) {
        let volume = room.volume();
        // Air leaves a hole at about 200 m/s.
        let hole = r.breach + if r.venting { 0.004 * volume } else { 0.0 };
        let gone = (hole * 200.0 / volume * dt).min(1.0);
        r.air += (out.air.min(1.0) - r.air) * gone;
        r.smoke *= 1.0 - gone;
        if !r.venting {
            r.smoke = (r.smoke - plant * 0.04 * dt).max(0.0);
        }
        // Its valves shut on a holed room, or the whole ship would go out through it. Heat keeps them from
        // shutting: a burning room is fed until somebody vents it.
        if !r.venting && (r.breach <= 0.0 || r.fire > 0.0) {
            // A big hold has a bigger fan: none takes more than a minute or so to fill.
            r.air = (r.air + plant * (1.6 / volume).max(1.0 / FILLS) * dt).min(1.0).max(r.air.min(1.0));
        }
    }
}

fn fire(s: &mut Systems, spec: &SystemsSpec, dt: f64, events: &mut Vec<Event>) {
    for i in 0..s.rooms.len() {
        let r = &mut s.rooms[i];
        if r.fire <= 0.0 {
            continue;
        }
        if r.air < NO_FIRE {
            r.fire -= 0.5 * dt;
        } else {
            r.fire = (r.fire + 0.05 * r.air * (r.fire * (1.0 - r.fire)).max(0.0) * dt).min(1.0);
            r.air = (r.air - 0.004 * r.fire * dt).max(0.0);
            r.smoke = (r.smoke + 0.15 * r.fire * dt).min(1.0);
        }
        if r.fire <= 0.01 {
            r.fire = 0.0;
            events.push(Event::FireOut { room: i });
            continue;
        }
        let size = r.fire;
        for kind in PartKind::ALL {
            if spec.bay(kind).room == i {
                let hp = s.part(kind).part.hp();
                s.hurt_part(kind, hp * 0.012 * size * dt, events);
            }
        }
        for (d, (a, b)) in spec.ways().enumerate() {
            let next = if a == i { b } else if b == i { a } else { continue };
            let speed = if s.way_open(d) { 0.06 } else { 0.004 };
            if s.rooms[next].fire <= 0.0 && rng::chance(&mut s.seed, speed * size * dt) {
                s.ignite(next, 0.05, events);
            }
        }
    }
}
