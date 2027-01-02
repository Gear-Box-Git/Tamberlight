use crate::{
    crew::Person,
    guns::GunState,
    parts::*,
    refit::{Fitted, Unit},
    rng,
    spec::{Preset, Role, SystemsSpec},
};
use glam::DVec3;
use serde::{Deserialize, Serialize};
use tl_core::EntityId;

/// Room temperature aboard, kelvin.
pub const AMBIENT: f64 = 290.0;
pub const FUSES: u8 = 8;
/// Best a part can be made without a dock.
pub const PATCH_LIMIT: f64 = 0.6;

/// Everything about a ship's insides that changes in play. The server owns it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Systems {
    pub hull: f64,
    pub structure: f64,
    /// In `PartKind::ALL` order.
    pub parts: Vec<PartState>,
    pub rooms: Vec<RoomState>,
    /// Open or shut, in the spec's order.
    pub doors: Vec<bool>,
    pub shield: Shield,
    /// Hit points left on each armour plate. 0 is gone.
    pub plates: Vec<f64>,
    /// Blocks given to each consumer, in `Consumer::ALL` order.
    pub blocks: [u8; 6],
    pub guns: Vec<GunState>,
    pub racks: Vec<u16>,
    pub tubes: Vec<TubeState>,
    /// Flares, chaff, blinders.
    pub decoys: [u16; 3],
    pub people: Vec<Person>,
    pub stores: Stores,
    /// Left and right flaps stuck at this angle, radians.
    pub flap_jam: [Option<f64>; 2],
    /// Share of the belly heat tiles gone.
    pub tiles_lost: f64,
    /// Centre of mass moved by pumping fuel, metres.
    pub trim: DVec3,
    /// Seconds until the reactor blows. Somebody can shut it down in time.
    pub runaway: Option<f64>,
    /// Parts out of their bays, on the deck or in somebody's hands.
    #[serde(default)]
    pub loose: Vec<Unit>,
    /// The gun on each mount, in the spec's order.
    #[serde(default)]
    pub mounts: Vec<Fitted>,
    /// Standing at a port, where a crane lifts what nobody can carry.
    #[serde(default)]
    pub docked: bool,
    /// Just arrived by Wick: guns, missiles and shields are out until it passes.
    pub dark: bool,
    pub(crate) seed: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct PartState {
    pub part: Part,
    /// 1 whole, 0 dead.
    pub health: f64,
    /// Mended by hand. Shows a scar and runs hotter until a dock clears it.
    pub patched: bool,
    /// Broke again after a patch: only a dock or a spare unit helps now.
    pub spent: bool,
    /// Kelvin.
    pub temp: f64,
    /// One bit for each glass fuse on the bay's shelf, set while it is good.
    pub fuses: u8,
    /// The hatch stands open.
    #[serde(default)]
    pub open: bool,
    /// Nothing in the bay. `part` is what was there last, and health is 0.
    #[serde(default)]
    pub out: bool,
    /// Credits somebody paid for it. 0 came with the ship, and no dock buys that back.
    #[serde(default)]
    pub paid: i64,
}

impl PartState {
    pub fn new(part: Part) -> Self {
        Self { part, health: 1.0, patched: false, spent: false, temp: AMBIENT, fuses: 0xFF, open: false, out: false, paid: 0 }
    }
    pub fn good_fuses(&self) -> u8 {
        self.fuses.count_ones() as u8
    }
    /// How much power gets through the shelf.
    pub fn fuse_share(&self) -> f64 {
        self.good_fuses() as f64 / FUSES as f64
    }
    /// What damage leaves of its output.
    pub fn working(&self) -> f64 {
        if self.health <= 0.0 { 0.0 } else { 0.35 + 0.65 * self.health }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct RoomState {
    /// 1 is full pressure.
    pub air: f64,
    /// 0 clear, 1 cannot see.
    pub smoke: f64,
    /// 0 none, 1 the whole room.
    pub fire: f64,
    /// Holes to the outside, m².
    pub breach: f64,
    pub venting: bool,
}

/// What a room does to somebody in it. The on-foot side turns this into injuries.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Hazard {
    /// Too little air to breathe. Harmless in a sealed helmet.
    pub airless: bool,
    /// Harmless in a sealed helmet, apart from the view.
    pub smoke: f64,
    /// Burns everybody.
    pub fire: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Shield {
    /// Damage each side can still take. Front, back, left, right.
    pub sides: Vec<f64>,
    /// Seconds until a collapsed side starts to come back.
    pub down: Vec<f64>,
    /// The side the engineer is feeding. It gets the others' recharge as well.
    pub focus: Option<usize>,
}

/// What one side of the shield is doing, for the cockpit. Seconds are at the power it has now.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum ShieldNow {
    Full,
    Charging { seconds: f64 },
    /// Shot away. It starts to come back after this long.
    Down { seconds: f64 },
    /// As full as it gets until somebody mends the generator or its fuses.
    Held,
    /// Not coming back by itself.
    Out(ShieldOut),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ShieldOut {
    /// Just after a Wick crossing. It passes.
    Dark,
    Broken,
    NoFuses,
    /// The reactor gives nothing.
    NoReactor,
    /// Nobody has given it any blocks.
    NoBlocks,
    /// The engineer feeds another side.
    Unfed,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct TubeState {
    pub loaded: bool,
    pub spares: u16,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Stores {
    pub fuses: u16,
    /// Each mends one part, hole or stretch of hull.
    pub patches: u16,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Status {
    Working,
    /// Alive aboard, but it cannot fly. Repair may bring it back.
    Disabled,
    Destroyed,
}

/// What flight needs to know. Everything at its default is a healthy ship.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Condition {
    /// Multiply the thrust there would be: 0 dead, 1 ordinary, a little more with extra power.
    pub main: f64,
    pub lift: f64,
    pub thrusters: f64,
    pub drive_ready: bool,
    /// Extra drag area on the left and right, m².
    pub side_drag: [f64; 2],
    pub tiles_lost: f64,
    /// kg/s.
    pub fuel_leak: f64,
    /// Multiplies fuel burned.
    pub fuel_use: f64,
    pub trim: DVec3,
    pub engines_dead: bool,
    pub flap_jam: [Option<f64>; 2],
}

impl Default for Condition {
    fn default() -> Self {
        Self {
            main: 1.0,
            lift: 1.0,
            thrusters: 1.0,
            drive_ready: true,
            side_drag: [0.0; 2],
            tiles_lost: 0.0,
            fuel_leak: 0.0,
            fuel_use: 1.0,
            trim: DVec3::ZERO,
            engines_dead: false,
            flap_jam: [None; 2],
        }
    }
}

/// Things that happened, for sound, pictures, law and property. Lost plates become items.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Event {
    FuseBlew(PartKind),
    PartHurt(PartKind),
    PartDied(PartKind),
    FireStarted { room: usize },
    FireOut { room: usize },
    Holed { room: usize },
    ShieldDown { side: usize },
    PlateLost { plate: usize },
    FlapJammed { right: bool },
    PersonHit { who: EntityId, damage: f64 },
    ReactorRunaway,
    Disabled,
    Revived,
    Exploded,
    Done { who: EntityId, job: crate::crew::Job },
}

/// How easily others see the ship, by the three ways missiles lock. 1 is ordinary.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Signature {
    pub heat: f64,
    pub radar: f64,
    pub shape: f64,
}

impl Systems {
    /// Whole, stocked, empty of people, on the work set-up.
    pub fn new(spec: &SystemsSpec, seed: u64) -> Self {
        Self {
            hull: spec.hull,
            structure: spec.structure,
            parts: spec.bays.iter().map(|b| PartState::new(b.fitted)).collect(),
            rooms: vec![RoomState { air: 1.0, smoke: 0.0, fire: 0.0, breach: 0.0, venting: false }; spec.rooms.len()],
            doors: vec![false; spec.doors.len()],
            shield: Shield { sides: vec![spec.shield.strength; spec.shield.sides], down: vec![0.0; spec.shield.sides], focus: None },
            plates: spec.plates.iter().map(|p| p.hp).collect(),
            blocks: spec.power.work,
            guns: spec.hardpoints.iter().map(GunState::new).collect(),
            racks: spec.racks.iter().map(|r| r.count).collect(),
            tubes: spec.tubes.iter().map(|t| TubeState { loaded: true, spares: t.spares }).collect(),
            decoys: [spec.decoys; 3],
            people: Vec::new(),
            stores: Stores { fuses: 12, patches: 12 },
            flap_jam: [None; 2],
            tiles_lost: 0.0,
            trim: DVec3::ZERO,
            runaway: None,
            loose: Vec::new(),
            mounts: spec.hardpoints.iter().map(|h| Fitted { gun: h.fitted.clone(), paid: 0 }).collect(),
            docked: false,
            dark: false,
            seed,
        }
    }

    /// A copy safe to show to the crew: it does not give away what chance will do next.
    pub fn without_dice(&self) -> Self {
        Self { seed: 0, ..self.clone() }
    }

    pub fn part(&self, kind: PartKind) -> &PartState {
        &self.parts[kind as usize]
    }
    pub fn part_mut(&mut self, kind: PartKind) -> &mut PartState {
        &mut self.parts[kind as usize]
    }

    /// Most blocks that can be handed out. An engineer tending the reactor gets a quarter more from it.
    pub fn limit(&self, spec: &SystemsSpec) -> u32 {
        let blocks = spec.power.blocks as u32;
        if self.manned(spec, Role::Engineer) { blocks + blocks / 4 } else { blocks }
    }

    /// Blocks the reactor can give right now.
    pub fn supply(&self, spec: &SystemsSpec) -> f64 {
        if self.runaway.is_some() {
            return 0.0;
        }
        let r = self.part(PartKind::Reactor);
        self.limit(spec) as f64 * self.output(spec, PartKind::Reactor) * r.fuse_share()
    }

    /// Damage and fit together, without power.
    pub fn output(&self, spec: &SystemsSpec, kind: PartKind) -> f64 {
        let p = self.part(kind);
        p.working() * p.part.output_in(spec.bay(kind).size)
    }

    /// Power reaching a consumer, where 1 is its normal draw. When the reactor cannot keep up,
    /// everybody gets the same share of what they asked for.
    pub fn power(&self, spec: &SystemsSpec, c: Consumer) -> f64 {
        let asked: f64 = self.blocks.iter().map(|&b| b as f64).sum();
        let share = if asked > 0.0 { (self.supply(spec) / asked).min(1.0) } else { 0.0 };
        let fuses = if c == Consumer::Guns { 1.0 } else { self.part(c.part()).fuse_share() };
        self.blocks[c as usize] as f64 / spec.power.normal[c as usize] as f64 * share * fuses
    }

    /// Power, damage and fit together, where 1 is ordinary. Extra power gives less than it costs.
    pub fn effect(&self, spec: &SystemsSpec, c: Consumer) -> f64 {
        let p = self.power(spec, c);
        let p = if p > 1.0 { 1.0 + (p - 1.0) * 0.6 } else { p };
        if c == Consumer::Guns { p } else { p * self.output(spec, c.part()) }
    }

    /// How full a shield side gets, 0 to 1.
    pub fn shield_ceiling(&self) -> f64 {
        let p = self.part(PartKind::Shield);
        p.working() * p.fuse_share()
    }

    /// The share of the recharge that a side gets. Feeding one side is steady work: it stops when nobody
    /// is at the engineer's station.
    pub(crate) fn shield_share(&self, spec: &SystemsSpec, side: usize) -> f64 {
        let fed = self.shield.focus.filter(|_| self.manned(spec, Role::Engineer) || !spec.has_role(Role::Engineer));
        fed.map_or(1.0 / self.shield.sides.len() as f64, |f| if f == side { 1.0 } else { 0.0 })
    }

    pub fn shield_now(&self, spec: &SystemsSpec, side: usize) -> ShieldNow {
        let p = self.part(PartKind::Shield);
        let effect = self.effect(spec, Consumer::Shield);
        let (now, top) = (self.shield.sides[side], spec.shield.strength * self.shield_ceiling());
        if self.dark {
            ShieldNow::Out(ShieldOut::Dark)
        } else if p.health <= 0.0 {
            ShieldNow::Out(ShieldOut::Broken)
        } else if p.fuses == 0 {
            ShieldNow::Out(ShieldOut::NoFuses)
        } else if self.supply(spec) <= 0.0 {
            ShieldNow::Out(ShieldOut::NoReactor)
        } else if effect <= 0.0 {
            ShieldNow::Out(ShieldOut::NoBlocks)
        } else if self.shield.down[side] > 0.0 {
            ShieldNow::Down { seconds: self.shield.down[side] / effect }
        } else if now < top * 0.995 {
            let speed = spec.shield.regen * self.shield_share(spec, side) * effect;
            if speed > 0.0 { ShieldNow::Charging { seconds: (top - now) / speed } } else { ShieldNow::Out(ShieldOut::Unfed) }
        } else if now < spec.shield.strength * 0.995 {
            ShieldNow::Held
        } else {
            ShieldNow::Full
        }
    }

    pub fn status(&self, spec: &SystemsSpec) -> Status {
        if self.structure <= 0.0 {
            Status::Destroyed
        } else if self.hull <= 0.0
            || self.supply(spec) <= 0.0
            || self.part(PartKind::Engines).health <= 0.0
            || self.part(PartKind::Engines).fuses == 0
            || self.part(PartKind::Tanks).out
        {
            Status::Disabled
        } else {
            Status::Working
        }
    }

    /// Somebody fit to work is in a seat of this kind.
    pub fn manned(&self, spec: &SystemsSpec, role: Role) -> bool {
        self.people.iter().any(|p| p.working_seat().is_some_and(|s| spec.seats[s].role == role))
    }

    pub fn seat_manned(&self, seat: usize) -> bool {
        self.people.iter().any(|p| p.working_seat() == Some(seat))
    }

    pub fn condition(&self, spec: &SystemsSpec) -> Condition {
        let alive = self.status(spec) == Status::Working;
        let push = if alive { self.effect(spec, Consumer::Engines).min(1.2) } else { 0.0 };
        let drive = self.part(PartKind::LongDrive);
        let mut side_drag = [0.0; 2];
        for (hp, p) in self.plates.iter().zip(&spec.plates) {
            if *hp <= 0.0 {
                // A plate on the middle line drags on both sides alike.
                let right = (0.5 + p.at.x / spec.half.x).clamp(0.0, 1.0);
                side_drag[0] += p.drag * (1.0 - right);
                side_drag[1] += p.drag * right;
            }
        }
        // The valves shut when the unit comes out.
        let tanks = self.part(PartKind::Tanks);
        let tanks = if tanks.out { 1.0 } else { tanks.health };
        Condition {
            main: push,
            lift: push,
            // Small jets run off tank pressure, so they are the last to go.
            thrusters: if alive { push.max(0.4) } else { 0.0 },
            drive_ready: alive && drive.health > 0.3 && drive.fuses != 0 && self.power(spec, Consumer::LongDrive) >= 0.95,
            side_drag,
            tiles_lost: self.tiles_lost,
            fuel_leak: if tanks < 0.5 { (0.5 - tanks) * 6.0 } else { 0.0 },
            fuel_use: if self.manned(spec, Role::Engineer) { 0.85 } else { 1.0 },
            trim: self.trim,
            engines_dead: !alive,
            flap_jam: self.flap_jam,
        }
    }

    /// `throttle` and `panels` are 0..=1, from flight.
    pub fn signature(&self, spec: &SystemsSpec, throttle: f64, panels: f64) -> Signature {
        let used: f64 = self.blocks.iter().map(|&b| b as f64).sum::<f64>().min(self.supply(spec));
        let load = used / spec.power.blocks as f64;
        let quiet = |k: PartKind| self.part(k).part.traits().noise;
        let size = (spec.half.x * spec.half.y * spec.half.z / 700.0).cbrt();
        let shields: f64 = self.shield.sides.iter().sum::<f64>() / (spec.shield.strength * spec.shield.sides as f64);
        Signature {
            heat: size * quiet(PartKind::Engines) * (0.15 + 0.35 * load + 0.4 * throttle + 0.35 * panels),
            radar: size * quiet(PartKind::Scanner) * (0.55 + 0.45 * shields.min(1.0)),
            shape: size,
        }
    }

    /// Metres at which this ship notices one with that signature. A filled scanner seat sees further.
    pub fn sight(&self, spec: &SystemsSpec, other: &Signature) -> f64 {
        let seat = if self.manned(spec, Role::Scanner) { 1.6 } else { 1.0 };
        let lit = if self.supply(spec) > 0.0 { self.output(spec, PartKind::Scanner) } else { 0.0 };
        spec.scan_range * lit * seat * other.heat.max(other.radar)
    }

    /// Heat held by the hottest bay, from 0 at rest to 1 where parts start to cook. For the cockpit
    /// gauge.
    pub fn heat(&self) -> f64 {
        let hottest = self.parts.iter().map(|p| p.temp).fold(AMBIENT, f64::max);
        ((hottest - AMBIENT) / (crate::step::PART_TEMP - AMBIENT)).clamp(0.0, 1.0)
    }

    /// The air a room has by now, with what came and went through the ship's outer doors. Smoke leaves with it.
    pub fn take_air(&mut self, room: usize, air: f64) {
        if let Some(r) = self.rooms.get_mut(room).filter(|_| air.is_finite()) {
            let air = air.clamp(0.0, 1.0);
            if air < r.air {
                r.smoke *= air / r.air;
            }
            r.air = air;
        }
    }

    /// By place in `SystemsSpec::ways`: doors first, then passages, which never shut.
    pub fn way_open(&self, way: usize) -> bool {
        self.doors.get(way).copied().unwrap_or(true)
    }

    pub fn hazard(&self, room: usize) -> Hazard {
        let r = &self.rooms[room];
        Hazard { airless: r.air < 0.4, smoke: r.smoke, fire: r.fire }
    }

    pub fn use_preset(&mut self, spec: &SystemsSpec, p: Preset) {
        self.blocks = spec.power.preset(p);
    }

    /// Moves strength between sides. Never makes any: what does not fit stays where it was.
    pub fn shift_shield(&mut self, spec: &SystemsSpec, from: usize, to: usize, amount: f64) -> f64 {
        let n = self.shield.sides.len();
        if from >= n || to >= n || from == to || self.shield.down[to] > 0.0 || !amount.is_finite() {
            return 0.0;
        }
        let room = spec.shield.strength * SIDE_LIMIT - self.shield.sides[to];
        let moved = amount.clamp(0.0, self.shield.sides[from]).min(room.max(0.0));
        self.shield.sides[from] -= moved;
        self.shield.sides[to] += moved;
        moved
    }

    /// Damages a part and reports it dying.
    pub(crate) fn hurt_part(&mut self, kind: PartKind, damage: f64, events: &mut Vec<Event>) {
        let p = &mut self.parts[kind as usize];
        if p.health <= 0.0 || damage <= 0.0 {
            return;
        }
        let before = p.health;
        p.health = (p.health - damage / p.part.hp()).max(0.0);
        if p.health <= 0.0 {
            p.spent |= p.patched;
            events.push(Event::PartDied(kind));
            // A reactor that dies hot may run away.
            if kind == PartKind::Reactor && p.temp > 400.0 && rng::chance(&mut self.seed, 0.15) {
                self.runaway = Some(25.0);
                events.push(Event::ReactorRunaway);
            }
        } else if before > 0.5 && p.health <= 0.5 {
            events.push(Event::PartHurt(kind));
        }
    }

    pub(crate) fn blow_fuse(&mut self, kind: PartKind, events: &mut Vec<Event>) {
        let fuses = &mut self.parts[kind as usize].fuses;
        if *fuses != 0 {
            *fuses &= *fuses - 1;
            // A hot bay blows one after another. The first, the middle and the last are news.
            if matches!(fuses.count_ones(), 7 | 4 | 0) {
                events.push(Event::FuseBlew(kind));
            }
        }
    }

    pub(crate) fn ignite(&mut self, room: usize, size: f64, events: &mut Vec<Event>) {
        let r = &mut self.rooms[room];
        if r.air < NO_FIRE {
            return;
        }
        if r.fire <= 0.0 {
            events.push(Event::FireStarted { room });
        }
        r.fire = (r.fire + size).min(1.0);
    }
}

/// One side can be pushed to this many times its ordinary strength.
pub const SIDE_LIMIT: f64 = 1.6;
/// Fire dies below this much air.
pub const NO_FIRE: f64 = 0.25;

#[cfg(test)]
mod tests {
    use super::*;

    /// In one long fight "Fuse blown: Engines" came up ten times, seconds apart.
    #[test]
    fn a_hot_bay_does_not_report_every_fuse() {
        let spec = SystemsSpec::named("tern").unwrap();
        let (mut s, mut told) = (Systems::new(&spec, 1), Vec::new());
        for _ in 0..20 {
            s.blow_fuse(PartKind::Engines, &mut told);
        }
        assert_eq!((s.part(PartKind::Engines).fuses, told.len()), (0, 3));
    }
}
