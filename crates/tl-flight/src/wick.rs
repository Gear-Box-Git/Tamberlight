//! The Wick: the drive that crosses the Tamber system in no time at all, on its own fuel.
//!
//! The ship holds still, points at where it is going and burns lampglass until every light aboard has
//! gone out. Then it is there. How it plays and looks is in `docs/WICK_DRIVE.md`.
//!
//! **Switched off.** Nothing outside the tests calls this. To switch it on for a ship, keep a [`Wick`]
//! beside its `ShipState` and call [`step`] where you called `tl_flight::step`.

use crate::{
    burn::{line_meets, off_line, turn_to_line, Obstacle, LINE_UP, STRAY},
    flame::{Finish, Flame, Pull, Temper},
    Env, ShipSpec, ShipState,
};
use glam::{DQuat, DVec2, DVec3};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::{
    ship::{FlightMode, PilotInput},
    FrameId,
};

/// Nearer than this, burn or fly.
pub const MIN_DISTANCE: f64 = 1.0e6;
/// A stronger pull than this puts the wick out, m/s². Oru's reaches about 150 km up.
pub const MAX_PULL: f64 = 2.0;
/// Arrivals are kept where the pull is under this, so that a ship can leave again from there.
pub const ARRIVE_PULL: f64 = 1.5;
/// Faster than this the wick will not take, m/s. The ship keeps its own speed across.
pub const MAX_SPEED: f64 = 200.0;
/// Seconds after the last hit given or taken, shields included, before the wick will take.
pub const FIGHT_SECONDS: f64 = 90.0;
/// Seconds after arriving with no engines, guns or shields while the ship's lights come back.
pub const DARK_SECONDS: f64 = 8.0;
/// The same after being pulled short by a damper.
pub const SHORT_DARK_SECONDS: f64 = 14.0;
/// What perfect tending of the flame saves of the glass, the rest and the dark.
const SAVES: (f64, f64, f64) = (0.2, 0.4, 0.5);
/// Seconds the pilot may let go or wander while warming before the wick goes out. A stumble in the
/// connection must not cost a crossing.
pub const GRACE: f64 = 3.0;
/// Share of the warm-up in which the ship may still be turning onto its line and opening its panels.
pub const LINE_UP_BY: f64 = 0.65;
/// Seconds the ember stays at the place a ship left.
pub const EMBER_SECONDS: f64 = 120.0;
/// The same for anyone wanted by the law, with or without a bounty.
pub const WANTED_EMBER_SECONDS: f64 = 600.0;
/// Arrivals are spread this far to each side, metres, so nobody can wait on the exact spot.
pub const SCATTER: f64 = 15_000.0;
/// Hull temperature on arrival, kelvin. Heat seekers see it.
const ARRIVE_TEMP: f32 = 700.0;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Fit {
    /// The maker fits it.
    Stock,
    /// Can be bought and fitted at a dock.
    Extra,
}

/// One entry of `data/ships/drives/wick.ron`.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WickSpec {
    pub fit: Fit,
    /// Seconds of holding still before it crosses.
    pub warm: f64,
    /// kg of lampglass the rack holds.
    pub glass: f64,
    /// Glass used against an ordinary drive.
    pub thrift: f64,
    /// Seconds before it can warm again.
    pub rest: f64,
    /// How its flame behaves.
    pub temper: Temper,
}

/// Every ship that can carry one, by file name in `data/ships`.
pub fn fits() -> BTreeMap<String, WickSpec> {
    ron::from_str(include_str!("../../../data/ships/drives/wick.ron")).expect("data/ships/drives/wick.ron")
}

impl WickSpec {
    /// kg of lampglass to take `mass` kg across `distance` metres. Weight matters far more than
    /// distance.
    pub fn cost(&self, mass: f64, distance: f64) -> f64 {
        let far = (distance.max(MIN_DISTANCE) / MIN_DISTANCE).log10();
        (mass.max(0.0) / 1000.0).powf(0.75) * (0.5 + 0.25 * far) * self.thrift
    }
}

/// The drive aboard one ship. The server owns it; the client predicts it. Save it with the ship.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Wick {
    /// kg of lampglass in the rack.
    pub glass: f64,
    /// Seconds until it can warm again.
    pub rest: f64,
    /// Seconds until the ship's lights are back after arriving. Guns and shields stay off till then.
    pub dark: f64,
    /// Seconds since it last came out of a crossing, while it rests.
    #[serde(default)]
    pub came: f64,
    pub crossing: Option<Crossing>,
}

/// A plotted crossing. Positions are in `FrameId::System`.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Crossing {
    pub from: DVec3,
    pub to: DVec3,
    /// kg of ship it was plotted for.
    pub mass: f64,
    /// kg it takes, burned evenly while warming.
    pub glass: f64,
    /// 0..=1. The ship's lights go out along with it.
    pub warmed: f64,
    /// Seconds since the throttle was last held on the line, up to [`GRACE`].
    #[serde(default)]
    pub slipped: f64,
    /// Lit once the ship is lined up. The pilot tends it from then on.
    #[serde(default)]
    pub flame: Option<Flame>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum PlotError {
    TooClose,
    /// Index into the wells given.
    Blocked(usize),
    NotEnoughGlass,
}

/// Why something outside the ship keeps the wick out. The server works it out each tick.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Hold {
    /// A hit given or taken in the last [`FIGHT_SECONDS`].
    Fight,
    /// Inside a pirate net.
    Net,
    /// A marshal or bounty hunter has a line on the ship.
    Tether,
    /// Too close to a station.
    Harbour,
}

/// Why the wick will not take, or went out.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Trouble {
    Held(Hold),
    /// Drive, engines, panels or fuses.
    Broken,
    /// Too much pull, or any air.
    TooDeep,
    TooFast,
    /// Drifted away from where the crossing was plotted.
    Strayed,
    /// Took on cargo since plotting.
    TooHeavy,
    NoGlass,
    /// Still cooling from the last one.
    Resting,
    /// Somebody's damper drew the light out of it.
    Damped,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum Event {
    /// Went out while warming, and the glass burned so far is gone. `None` when the pilot let go.
    Snuffed(Option<Trouble>),
    /// The ship has moved. The server leaves an [`Ember`] where it was.
    Crossed(Ember),
    /// The same, but a damper pulled it short: the ember's `to` is where it came out, in open space.
    Short(Ember),
}

/// What a crossing leaves behind. Anyone close enough to read it learns where the ship went.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Ember {
    pub at: DVec3,
    pub to: DVec3,
}

impl Ember {
    /// How long it lasts.
    pub fn seconds(wanted: bool) -> f64 {
        if wanted { WANTED_EMBER_SECONDS } else { EMBER_SECONDS }
    }
}

/// Room to leave round a body when plotting: out to where its pull drops to [`ARRIVE_PULL`], or the
/// top of the air if that is higher, and enough for the ship to stray. `pull` gives m/s² at an altitude.
pub fn well(radius: f64, air_top: f64, pull: impl Fn(f64) -> f64) -> f64 {
    let mut up = air_top.max(0.0);
    while pull(up) > ARRIVE_PULL && up < 1.0e8 {
        up += 5_000.0;
    }
    radius + up + STRAY
}

/// Farthest round a moon from the near side that a ship can come out, radians. Short of the edge, so
/// that the line stays clear of the moon.
const ROUND_MOST: f64 = 1.3;

/// Where to come out near a body: just clear of `well`, on the side the ship comes from, spread by
/// `scatter` (each part -1..=1, rolled by the server).
///
/// With a `town` it comes out above that instead, or as near to it as a straight line can reach.
pub fn arrival(body: DVec3, well: f64, from: DVec3, town: Option<DVec3>, scatter: [f64; 2]) -> DVec3 {
    let mut out = (from - body).normalize_or(DVec3::Y);
    if let Some(over) = town.and_then(|t| (t - body).try_normalize()) {
        let turn = DQuat::from_rotation_arc(out, over);
        let (axis, angle) = turn.to_axis_angle();
        out = DQuat::from_axis_angle(axis, angle.min(ROUND_MOST)) * out;
    }
    let (right, up) = out.any_orthonormal_pair();
    let side = |s: f64| if s.is_finite() { s.clamp(-1.0, 1.0) * SCATTER } else { 0.0 };
    body + out * (well + 1_000.0) + right * side(scatter[0]) + up * side(scatter[1])
}

impl Crossing {
    /// `wells` are the bodies the line must miss, each with a radius from [`well`].
    pub fn plot(from: DVec3, to: DVec3, mass: f64, spec: &WickSpec, glass: f64, wells: &[Obstacle]) -> Result<Self, PlotError> {
        let distance = from.distance(to);
        if distance < MIN_DISTANCE || !distance.is_finite() {
            return Err(PlotError::TooClose);
        }
        // The ship may start inside a well's margin, so only what lies ahead counts there.
        let blocked = |o: &Obstacle| {
            let leaving = from.distance(o.pos) < o.radius;
            if leaving { (to - from).dot(o.pos - from) > 0.0 } else { line_meets(from, to, o) }
        };
        if let Some(i) = wells.iter().position(blocked) {
            return Err(PlotError::Blocked(i));
        }
        let need = spec.cost(mass, distance);
        if need > glass {
            return Err(PlotError::NotEnoughGlass);
        }
        Ok(Self { from, to, mass, glass: need, warmed: 0.0, slipped: 0.0, flame: None })
    }
}

impl Wick {
    pub fn full(spec: &WickSpec) -> Self {
        Self { glass: spec.glass, ..Self::default() }
    }

    /// What would stop the wick taking now, for the cockpit. `None` means go.
    pub fn trouble(&self, ship: &ShipState, env: &Env, spec: &ShipSpec, hold: Option<Hold>) -> Option<Trouble> {
        let left = self.crossing.map_or(0.0, |c| c.glass * (1.0 - c.warmed));
        if let Some(h) = hold {
            Some(Trouble::Held(h))
        } else if ship.faults.engines_dead || ship.faults.panels_lost || !ship.condition.drive_ready {
            Some(Trouble::Broken)
        } else if ship.pose.frame != FrameId::System || env.air_density > 0.0 || env.gravity.length() > MAX_PULL {
            Some(Trouble::TooDeep)
        } else if (ship.vel.linear - env.rest).length() > MAX_SPEED {
            Some(Trouble::TooFast)
        } else if self.crossing.is_some_and(|c| c.from.distance(ship.pose.pos) > STRAY) {
            Some(Trouble::Strayed)
        } else if self.crossing.is_some_and(|c| ship.mass(spec) > c.mass * 1.01) {
            Some(Trouble::TooHeavy)
        } else if self.glass + 1e-6 < left {
            Some(Trouble::NoGlass)
        } else if self.rest > 0.0 {
            Some(Trouble::Resting)
        } else {
            None
        }
    }
}

/// Moves a ship that carries a Wick on by `dt` seconds. Use it instead of `tl_flight::step`.
///
/// With a crossing plotted and travel mode on, holding the throttle past half warms the wick, and a
/// centred stick lets the computer point the ship meanwhile. It must be on the line with its panels
/// open by [`LINE_UP_BY`], or the wick waits there. From when it first is, the computer holds the ship
/// and the stick moves the [`Flame`] instead. Letting go for longer than [`GRACE`] puts it out, and so
/// does any [`Trouble`]: the glass burned so far is lost and the crossing must be plotted again.
///
/// `damp` is what the dampers on the ship do to the flame, which the server works out each tick.
///
/// As with a long burn, keep the pose in `FrameId::System` while a crossing is plotted.
#[allow(clippy::too_many_arguments)]
pub fn step(
    wick: &mut Wick,
    ship: &mut ShipState,
    input: &PilotInput,
    hold: Option<Hold>,
    damp: Option<Pull>,
    env: &Env,
    spec: &ShipSpec,
    drive: &WickSpec,
    dt: f64,
) -> Option<Event> {
    if !(dt > 0.0 && dt.is_finite()) {
        return None;
    }
    let mut input = *input;
    wick.rest = (wick.rest - dt).max(0.0);
    wick.came = if wick.rest > 0.0 { wick.came + dt } else { 0.0 };
    if wick.dark > 0.0 {
        wick.dark = (wick.dark - dt).max(0.0);
        input = PilotInput { translate: DVec3::ZERO, rotate: DVec3::ZERO, throttle: 0.0, ..input };
        // Drift on: with no engines, the computer cannot stop the ship either.
        input.assists.hold_velocity = false;
        input.assists.cruise = false;
        input.assists.autoland = false;
    }
    let mut event = None;
    if ship.burn.is_some() {
        // One plan at a time; the burn is the newer one.
        event = wick.snuff(None);
    }
    if let Some(mut c) = wick.crossing {
        let travel = input.mode == FlightMode::Travel;
        let off = off_line(ship, c.to);
        // Right and up, as the pilot means it. The nose goes up and left for positive numbers.
        let stick = DVec2::new(-input.rotate.y, input.rotate.x);
        if c.flame.is_some() && travel {
            input.rotate = DVec3::ZERO;
        }
        if travel && !env.crowded {
            turn_to_line(&mut input, off, spec);
        }
        let part = c.warmed / LINE_UP_BY;
        // Once past that, allow a little more wobble than it takes to get there.
        let lined_up = off.length() < if part > 1.0 { LINE_UP * 2.0 } else { LINE_UP };
        let set = ship.visible.mode == FlightMode::Travel && ship.visible.panels >= 1.0 && lined_up;
        let trouble = wick.trouble(ship, env, spec, hold);
        let lit = travel && input.throttle > 0.5 && trouble.is_none();
        if lit && (set || part <= 1.0) {
            let mut share = (dt / drive.warm.max(1.0)).min(1.0 - c.warmed);
            if !set {
                // It waits there for a ship that is slow to turn.
                share = share.min(LINE_UP_BY - c.warmed).max(0.0);
            }
            c.warmed += share;
            c.slipped = 0.0;
            wick.glass = (wick.glass - c.glass * share).max(0.0);
            if set && c.flame.is_none() {
                // Every crossing blows differently, and server and client must agree how.
                c.flame = Some(Flame::new((c.to.x.to_bits() ^ c.to.y.to_bits().rotate_left(21) ^ c.to.z.to_bits().rotate_left(42)) as u32));
            }
            let burns = c.flame.as_mut().is_none_or(|f| f.step(drive.temper, stick, damp, dt));
            wick.crossing = Some(c);
            if !burns {
                event = wick.snuff(Some(Trouble::Damped));
            }
            // The ship must coast while it warms.
            input.translate = DVec3::ZERO;
        } else if c.warmed > 0.0 {
            c.slipped += dt;
            if trouble.is_some() || c.slipped > GRACE {
                event = wick.snuff(trouble);
            } else {
                wick.crossing = Some(c);
            }
        }
        let speed = ship.vel.linear - env.rest;
        if travel && c.warmed == 0.0 && speed.length() > MAX_SPEED * 0.9 {
            // Too fast to light: the computer slows the ship while it turns.
            let push = ship.pose.rot.inverse() * -speed * ship.mass(spec) / spec.thrusters.push;
            input.translate = push / push.abs().max_element().max(1.0);
            input.assists.hold_velocity = false;
        }
        if travel {
            // The throttle means "light the wick" here, not the ordinary engines.
            input.throttle = 0.0;
            input.assists.cruise = false;
        }
        // To the nearest tick: a guess corrected by the server has other rounding, and must not cross a tick
        // before the ship does.
        if c.warmed >= 1.0 - dt / drive.warm.max(1.0) / 2.0 && wick.crossing.is_some() {
            let finish = c.flame.map_or(Finish::Whole { skill: 0.0 }, |f| f.finish(damp));
            let (to, saved) = match finish {
                Finish::Whole { skill } => (c.to, skill),
                // The plotted line misses every body, so anywhere on it is safe to come out.
                Finish::Short { reached } => (ship.pose.pos.lerp(c.to, reached), 0.0),
            };
            let ember = Ember { at: ship.pose.pos, to };
            ship.pose.pos = to;
            ship.visible.throttle = 0.0;
            ship.visible.skin_temp = ship.visible.skin_temp.max(ARRIVE_TEMP);
            let short = matches!(finish, Finish::Short { .. });
            let dark = if short { SHORT_DARK_SECONDS } else { DARK_SECONDS * (1.0 - SAVES.2 * saved) };
            let glass = (wick.glass + c.glass * SAVES.0 * saved).min(drive.glass);
            *wick = Wick { glass, rest: drive.rest * (1.0 - SAVES.1 * saved), dark, came: 0.0, crossing: None };
            // `env` was sampled at the old place, so the ship starts flying again next tick.
            return Some(if short { Event::Short(ember) } else { Event::Crossed(ember) });
        }
    }
    crate::step(ship, &input, env, spec, dt);
    event
}

impl Wick {
    fn snuff(&mut self, why: Option<Trouble>) -> Option<Event> {
        let c = self.crossing.take()?;
        (c.warmed > 0.0).then_some(Event::Snuffed(why))
    }
}

/// The hold a fight puts on a ship, from the seconds since it last hit or was hit.
pub fn fight_hold(since_hit: Option<f64>) -> Option<Hold> {
    since_hit.is_some_and(|s| s < FIGHT_SECONDS).then_some(Hold::Fight)
}
