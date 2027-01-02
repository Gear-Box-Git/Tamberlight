//! Flies the player's own ship at once, without waiting for the server to answer.

use crate::nav::{map_id, meant};
use glam::DVec3;
use serde_json::{json, Value};
use tl_core::ship::PilotInput;
use tl_core::{EntityId, Pose, Tick};
use tl_flight::{auto::{self, LANDING_FUEL}, burn::{self, BurnEnd, PlotError, LINE_UP}, wick, ShipSpec, ShipState};
use tl_net::{Correction, Predictor, Smoother};
use tl_sim::wick::{quote_crossing, step_fitted, trouble, wicks_agree, Fitted};
use tl_sim::{cabin::ship_spec, ground_under, no_room_to_turn, plot_course, ships_agree, step_ship, stop_at_ships, AllDoors, Other};
use tl_world::data::{Body, Kind};
use tl_world::World;

/// How many seconds ahead the pilot is shown where the draught will blow.
const FORESIGHT: f64 = 0.7;
/// Metres to the pad over which the line down to it is drawn, and into how many points it is cut.
const LINE_ENDS: f64 = 600.0;
const LINE_STARTS: f64 = 400_000.0;
const LINE_POINTS: usize = 33;

/// The same as `Pilot::trips` for a ship that stands somewhere with nobody at the levers.
pub fn trips_from(world: &World, model: &str, at: Pose, tick: Tick) -> Value {
    let Some(spec) = ship_spec(model) else { return json!({}) };
    trips(world, &ShipState::new(at, spec), spec, tick, |_| None)
}

fn trips(world: &World, ship: &ShipState, spec: &ShipSpec, tick: Tick, crossing: impl Fn(u16) -> Option<Value>) -> Value {
    let mut out = serde_json::Map::new();
    for b in world.bodies().iter().filter(|b| matches!(b.kind, Kind::Moon | Kind::Station)) {
        // As if the tank were full, so that the map can say how much is missing.
        let mut there = ShipState { fuel: spec.fuel_capacity, burn: None, held: false, ..ship.clone() };
        let mut trip = match plot_course(world, &mut there, spec, meant(b.id), None, 0, tick) {
            Err(PlotError::Blocked(_)) => json!({ "blocked": true }),
            Err(_) => continue,
            Ok(c) => json!({ "trip_min": c.seconds / 60.0, "fuel": c.seconds * spec.drive.fuel_rate / spec.fuel_capacity, "round": c.round.is_some() }),
        };
        if let (Some(w), Value::Object(t)) = (crossing(b.id), &mut trip) {
            t.insert("wick".into(), w);
        }
        // Not every station has a mark of its own on the map, but each has a number.
        if b.kind == Kind::Station {
            out.insert(b.id.to_string(), trip.clone());
        }
        // Corrin's rim comes after the ring itself and shares its name.
        out.entry(map_id(&b.name)).or_insert(trip);
    }
    Value::Object(out)
}

/// The ship, and its Wick drive if it carries one.
#[derive(Clone)]
struct Craft {
    ship: ShipState,
    wick: Option<Fitted>,
}

impl Craft {
    fn step(&mut self, input: &PilotInput, spec: &ShipSpec, world: &World, doors: &AllDoors, others: &[Other], tick: Tick) {
        match &mut self.wick {
            Some(w) => {
                step_fitted(&mut self.ship, w, input, spec, world, doors, tick);
            }
            None => step_ship(&mut self.ship, input, spec, world, doors, tick),
        }
        stop_at_ships(world, doors, &mut self.ship, spec, others, tick);
    }

    fn agrees(&self, other: &Self) -> bool {
        let wicks = match (&self.wick, &other.wick) {
            (Some(a), Some(b)) => wicks_agree(a, b),
            (None, None) => true,
            _ => false,
        };
        wicks && ships_agree(&self.ship, &other.ship)
    }
}

pub struct Pilot {
    ship: EntityId,
    spec: ShipSpec,
    world: World,
    predictor: Predictor<Craft, (Tick, PilotInput)>,
    smoother: Smoother,
    /// How the last burn went, until the next is plotted.
    ended: Option<BurnEnd>,
    /// The other ships in sight.
    others: Vec<Other>,
}

impl Pilot {
    /// `model` is which kind of ship it is, as the server flies each kind by its own numbers.
    pub fn new(ship: EntityId, model: &str, state: ShipState, wick: Option<Fitted>) -> Self {
        let spec = ship_spec(model).cloned().unwrap_or_else(ShipSpec::tern);
        Self { ship, spec, world: World::current(), predictor: Predictor::new(Craft { ship: state, wick }), smoother: Smoother::default(), ended: None, others: Vec::new() }
    }

    pub fn ship(&self) -> EntityId {
        self.ship
    }

    pub fn spec(&self) -> &ShipSpec {
        &self.spec
    }

    pub fn state(&self) -> &ShipState {
        &self.predictor.state().ship
    }

    /// From the feet of the ship to the pad, floor or ground below, metres. `None` high up.
    pub fn clearance(&self, tick: Tick) -> Option<f64> {
        let below = ground_under(&self.world, &self.state().pose, tick)?;
        Some((below.height - self.spec.standing_height()).max(0.0))
    }

    /// The way down to the pad as points in the ship's frame, nearest first, and how the descent goes: the
    /// `way`, `off_line`, `line_speed` and `verdict` of the `landing` key. `None` without a pad, and for the last
    /// stretch, where the pad itself is in sight.
    pub fn way_down(&self, tick: Tick) -> Option<(Vec<Pose>, Value)> {
        let s = self.state();
        if s.is_down() || s.burn.is_some() {
            return None;
        }
        let env = self.world.calm(&s.pose, tick);
        let d = auto::descent(s, &env, &self.spec).filter(|d| d.range > LINE_ENDS && d.range < LINE_STARTS)?;
        let verdict = match d.verdict {
            auto::Verdict::Good => "",
            auto::Verdict::TooSteep => "steep",
            auto::Verdict::TooShallow => "shallow",
        };
        let points = auto::guide_line(s, &env, LINE_POINTS).into_iter().map(|pos| Pose { pos, ..s.pose }).collect();
        Some((points, json!({ "off_line": d.off_line, "line_speed": d.speed, "verdict": verdict })))
    }

    /// The `wick` part of the interface's state. Nothing for a ship without the drive.
    pub fn wick(&self, tick: Tick) -> Option<Value> {
        let Craft { ship, wick: Some(f) } = self.predictor.state() else { return None };
        let now = trouble(&self.world, ship, &self.spec, f, tick);
        let mut v = json!({
            "glass": f.wick.glass,
            "glass_max": f.drive.glass,
            "rest_s": f.wick.rest,
            "dark_s": f.wick.dark,
            "warm_s": f.drive.warm,
            // Just out, and not where it was going: no other crossing is dark for as long.
            "short": f.wick.dark > tl_flight::wick::DARK_SECONDS,
            "trouble": now.map_or("", word),
        });
        if let Some(c) = f.wick.crossing {
            let off = ship.pose.forward().angle_between((c.to - ship.pose.pos).normalize_or(DVec3::NEG_Z));
            v["to"] = self.nearest(c.to).into();
            v["distance"] = ship.pose.pos.distance(c.to).into();
            v["cost"] = c.glass.into();
            v["warmed"] = c.warmed.into();
            v["off_line"] = off.to_degrees().into();
            // The Wick burns none, but there is no filling up on the way down.
            let fuel = ship.fuel / self.spec.fuel_capacity;
            v["fuel_after"] = fuel.into();
            v["enough_to_land"] = (!self.has_pull(c.to) || fuel > LANDING_FUEL).into();
            v["state"] = match c.warmed {
                w if w > 0.0 => "warming",
                _ if off < LINE_UP => "ready",
                _ => "align",
            }
            .into();
            v["temper"] = format!("{:?}", f.drive.temper).into();
            if let Some(l) = c.flame {
                let pair = |p: glam::DVec2| json!([p.x, p.y]);
                let soon = |s: f64| pair(l.push(f.drive.temper, f.damp, s));
                v["flame"] = json!({
                    "at": pair(l.at),
                    "ring": f.drive.temper.throat(l.seed, l.age, f.damp),
                    "push": soon(0.0),
                    "next": soon(FORESIGHT),
                    "grip": l.grip,
                    "inside": l.in_ring(f.drive.temper, f.damp),
                    "in_hand": l.in_hand(f.damp),
                    "skill": l.skill(),
                });
            }
        }
        v["damped"] = f.damp.map_or(Value::Null, |d| json!({ "way": [d.way.x, d.way.y], "force": d.force }));
        Some(v)
    }

    /// Whether the server has put the ship somewhere else altogether, as test worlds do.
    pub fn moved_away(&self, truth: &ShipState, tick: Tick) -> bool {
        const FAR: f64 = 2_000.0; // much more than a late answer explains outside a long burn
        // As it was guessed for that same tick: a crossing takes the ship across the system in one.
        let here = self.predictor.guessed(tick).map_or(self.state(), |c| &c.ship);
        if here.burn.is_some() && truth.burn.is_some() {
            return false;
        }
        let there = self.world.change_frame(&truth.pose, &truth.vel, here.pose.frame, tick);
        there.is_none_or(|(p, _)| p.pos.distance(here.pose.pos) > FAR)
    }

    /// The `ship` and `burn` parts of the interface's state.
    pub fn instruments(&self, tick: Tick) -> (Value, Value) {
        let s = self.state();
        let t = &s.telemetry;
        let ship = json!({
            "speed": s.vel.linear.length(),
            "hull": s.hull,
            "g": t.felt_g.length(),
            "stalling": t.warnings.stall,
            "stall_near": t.stall_near,
            "burn_in": t.reserve_in,
            "tiles_lost": s.condition.tiles_lost,
            "too_hot": t.warnings.overheat,
            "too_fast_for_gear": t.warnings.gear_speed,
            "sinking_fast": t.warnings.sink_rate,
            "gear_lost": s.faults.gear_lost,
            "panels_lost": s.faults.panels_lost,
            "flap_jammed": s.faults.flap_jam.iter().any(Option::is_some),
            "lift_engines": s.visible.lift > 0.01,
            "burn_ended": self.ended.map_or("", end_word),
        });
        let burn = s.burn.map_or_else(|| json!({}), |b| {
            let gone = b.elapsed.unwrap_or(0.0);
            let off = s.pose.forward().angle_between(b.first_mark() - b.from);
            let stage = match b.elapsed {
                Some(_) => "burning",
                None if off < LINE_UP => "ready",
                None => "align",
            };
            let after = (s.fuel - b.fuel(&self.spec) * (1.0 - gone / b.duration)) / self.spec.fuel_capacity;
            let round = self.goes_round(b.to);
            json!({
                "to": self.nearest(b.to),
                "round": round,
                "waits": b.waits,
                "state": stage,
                "no_room": b.elapsed.is_none() && no_room_to_turn(&self.world, s, &self.spec, tick),
                "off_line": off.to_degrees(),
                "total_s": b.duration,
                "left_s": (b.duration - gone).max(0.0),
                "distance": s.pose.pos.distance(b.to),
                "fuel": b.fuel(&self.spec) / self.spec.fuel_capacity,
                "fuel_after": after,
                "enough_to_land": round.is_some() || !self.has_pull(b.to) || after > LANDING_FUEL,
            })
        });
        (ship, burn)
    }

    /// What a crossing to a body would take. Nothing without the drive, or if there is none to make.
    fn crossing(&self, to: u16, tick: Tick) -> Option<Value> {
        let Craft { ship, wick: Some(f) } = self.predictor.state() else { return None };
        match quote_crossing(&self.world, ship, &self.spec, f, to, tick) {
            Ok(q) => Some(json!({ "cost": q.glass, "trouble": if q.glass > f.wick.glass { "no_glass" } else { "" } })),
            Err(wick::PlotError::Blocked(_)) => Some(json!({ "trouble": "blocked" })),
            Err(_) => None,
        }
    }

    /// Minutes and share of a full tank to every place a burn can reach from here, by map id. For a
    /// ship with a Wick drive, `wick` says what crossing there would take.
    pub fn trips(&self, tick: Tick) -> Value {
        trips(&self.world, self.state(), &self.spec, tick, |to| self.crossing(to, tick))
    }

    /// What the end of a burn is called: the port or moon closest to it.
    fn nearest(&self, at: DVec3) -> &str {
        let away = |b: &&Body| (self.world.body_pose_at(b.id, 0.0).pos.distance(at) - b.radius).max(0.0);
        let stop = |b: &&Body| matches!(b.kind, Kind::Moon | Kind::Station);
        self.world.bodies().iter().filter(stop).min_by(|a, b| away(a).total_cmp(&away(b))).map_or("", |b| b.name.as_str())
    }

    /// The moon or planet that a burn only goes round, on the way to somewhere else: it ends nowhere near a place.
    fn goes_round(&self, end: DVec3) -> Option<&str> {
        let sizes = |b: &&Body| self.world.body_pose_at(b.id, 0.0).pos.distance(end) / (b.radius + b.air.map_or(0.0, |a| a.top));
        let stop = self.world.bodies().iter().find(|b| b.name == self.nearest(end))?;
        let off = self.world.body_pose_at(stop.id, 0.0).pos.distance(end) - stop.radius;
        let there = if stop.kind == Kind::Moon { sizes(&stop) < 1.4 } else { off < 50_000.0 };
        let all = self.world.bodies().iter().filter(|b| b.gravity.is_some());
        if there { None } else { all.min_by(|a, b| sizes(a).total_cmp(&sizes(b))).map(|b| b.name.as_str()) }
    }

    /// Whether a burn ends at a moon, where landing costs fuel, and not at a station.
    fn has_pull(&self, at: DVec3) -> bool {
        let name = self.nearest(at);
        self.world.bodies().iter().any(|b| b.name == name && b.kind == Kind::Moon)
    }

    /// Notes how a burn went, given the ship before.
    fn watch_burn(&mut self, before: &ShipState) {
        let end = burn::ended(before, self.state());
        if end.is_some() || self.state().burn.is_some() {
            self.ended = end;
        }
    }

    /// Tells it which other ships are about, so that it does not fly through them.
    pub fn sees(&mut self, others: Vec<Other>) {
        self.others = others;
    }

    pub fn predict(&mut self, tick: Tick, input: PilotInput, doors: &AllDoors) {
        let before = self.state().clone();
        let (spec, world, others) = (&self.spec, &self.world, &self.others[..]);
        self.predictor.predict(tick, (tick, input), |s, i| s.step(&i.1, spec, world, doors, others, i.0));
        self.watch_burn(&before);
    }

    /// Returns how far off the guess was now, in metres, if it was wrong.
    pub fn correct(&mut self, tick: Tick, truth: ShipState, wick: Option<Fitted>, doors: &AllDoors) -> Option<f64> {
        let before = self.state().clone();
        let old = before.pose;
        let (spec, world, others) = (&self.spec, &self.world, &self.others[..]);
        let done = self.predictor.correct(tick, Craft { ship: truth, wick }, Craft::agrees, |s, i| s.step(&i.1, spec, world, doors, others, i.0));
        if done == Correction::None {
            return None;
        }
        self.watch_burn(&before);
        let new = self.state().pose;
        if new.frame == old.frame {
            self.smoother.corrected((old.pos, old.rot), (new.pos, new.rot));
            Some(old.pos.distance(new.pos))
        } else {
            self.smoother = Smoother::default();
            Some(0.0)
        }
    }

    /// Where to draw the ship, `part` of the way from the last tick to `next`, which has not come yet.
    /// `input` is what the player holds right now, so a key shows in the very next picture.
    pub fn drawn(&mut self, part: f64, dt: f64, next: Tick, input: PilotInput, doors: &AllDoors) -> Pose {
        let now = self.state().pose;
        let mut ahead = self.predictor.state().clone();
        ahead.step(&input, &self.spec, &self.world, doors, &self.others, next);
        let ahead = ahead.ship.pose;
        // A crossing is over in one tick: do not draw the ship halfway to another moon.
        let (pos, rot) = if ahead.frame == now.frame && ahead.pos.distance(now.pos) < wick::MIN_DISTANCE / 2.0 {
            (now.pos.lerp(ahead.pos, part), now.rot.slerp(ahead.rot, part))
        } else {
            (now.pos, now.rot)
        };
        let (pos, rot) = self.smoother.apply(pos, rot, dt);
        Pose { frame: now.frame, pos, rot }
    }
}

/// Why the drive will not light, as one word. The interface has a sentence for each.
fn end_word(e: BurnEnd) -> &'static str {
    match e {
        BurnEnd::Arrived => "arrived",
        BurnEnd::NoFuel => "no_fuel",
        BurnEnd::Broken => "broken",
        BurnEnd::Air => "air",
        BurnEnd::Dropped => "dropped",
        BurnEnd::Strayed => "strayed",
    }
}

fn word(t: wick::Trouble) -> &'static str {
    use wick::{Hold, Trouble::*};
    match t {
        Held(Hold::Fight) => "fight",
        Held(Hold::Net) => "net",
        Held(Hold::Tether) => "tether",
        Held(Hold::Harbour) => "harbour",
        Broken => "broken",
        TooDeep => "too_deep",
        TooFast => "too_fast",
        Strayed => "strayed",
        TooHeavy => "too_heavy",
        NoGlass => "no_glass",
        Resting => "resting",
        Damped => "damped",
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::DQuat;
    use tl_core::{FrameId, TICK_DT};

    #[test]
    fn a_late_push_is_corrected_without_a_visible_jump() {
        let start = Pose { frame: FrameId::System, pos: DVec3::X * 5.0e10, rot: DQuat::IDENTITY };
        let (spec, world) = (ShipSpec::tern(), World::tamber());
        let doors = AllDoors::default();
        let mut truth = ShipState::new(start, &spec);
        let mut me = Pilot::new(EntityId(1), "tern", truth.clone(), None);
        let input = PilotInput { throttle: 1.0, rotate: DVec3::Y * 0.3, ..Default::default() };
        let mut history = vec![];
        let mut last: Option<Pose> = None;
        for t in 1..=120u64 {
            step_ship(&mut truth, &input, &spec, &world, &doors, Tick(t));
            if t == 60 {
                truth.vel.linear += DVec3::X * 3.0; // something the client could not foresee
            }
            history.push(truth.clone());
            me.predict(Tick(t), input, &doors);
            if t > 6 {
                me.correct(Tick(t - 6), history[t as usize - 7].clone(), None, &doors);
            }
            for part in [0.25, 0.75] {
                let p = me.drawn(part, TICK_DT / 2.0, Tick(t + 1), input, &doors);
                if let Some(l) = last {
                    let fair = truth.vel.linear.length() * TICK_DT / 2.0;
                    assert!(p.pos.distance(l.pos) < fair + 0.35, "jumped {} at {t}", p.pos.distance(l.pos));
                }
                last = Some(p);
            }
        }
        assert!(me.state().pose.pos.distance(truth.pose.pos) < 0.05);
    }

    #[test]
    fn a_key_turns_the_ship_in_the_next_picture() {
        let start = Pose { frame: FrameId::System, pos: DVec3::X * 5.0e10, rot: DQuat::IDENTITY };
        let doors = AllDoors::default();
        let mut me = Pilot::new(EntityId(1), "tern", ShipState::new(start, &ShipSpec::tern()), None);
        let still = me.drawn(0.5, 0.013, Tick(1), PilotInput::default(), &doors);
        let turned = me.drawn(0.5, 0.0, Tick(1), PilotInput { rotate: DVec3::Z, ..Default::default() }, &doors);
        assert!(still.rot.angle_between(turned.rot) > 1e-5);
    }

    // The ground under Vantry's pads is 90 m down, and the panel once gave the height above that.
    #[test]
    fn a_ship_on_a_pad_is_at_no_height() {
        use tl_world::body;
        let (spec, world) = (ShipSpec::tern(), World::current());
        for pad in 0..tl_sim::pads(body::VANTRY).len() as u16 {
            let t = tl_sim::pad_target(&world, body::VANTRY, pad).unwrap();
            for up in [0.0, 30.0] {
                let pose = Pose { frame: FrameId::Body(body::ORU), pos: t.pos + t.up * (spec.standing_height() + up), rot: t.attitude() };
                let me = Pilot::new(EntityId(1), "tern", ShipState::new(pose, &spec), None);
                let height = me.clearance(Tick(0)).unwrap();
                assert!((height - up).abs() < 0.5, "pad {pad}, {up} m up: {height}");
            }
        }
    }

    /// The server lights it when the friend goes. The client hears of that late, and is soon right again.
    #[test]
    fn a_burn_lit_by_a_friend_is_caught_up_with() {
        use tl_core::ship::FlightMode;
        use tl_world::{body, Environment};
        let (spec, world, doors) = (ShipSpec::tern(), World::tamber(), AllDoors::default());
        let pos = world.body_pose(body::CORRIN, Tick(0)).pos + DVec3::Z * 12_000.0;
        let mut lead = ShipState::new(Pose { frame: FrameId::System, pos, rot: DQuat::IDENTITY }, &spec);
        tl_sim::plot_burn(&world, &mut lead, &spec, body::ORU, Tick(0)).unwrap();
        let mut hers = lead.burn.unwrap();
        let mut truth = lead.clone();
        truth.pose.pos += DVec3::X * 400.0;
        tl_sim::wait_beside(&world, &mut truth, &hers, DVec3::X * 400.0, Tick(0));
        let mut me = Pilot::new(EntityId(1), "tern", truth.clone(), None);
        assert_eq!(me.instruments(Tick(0)).1["waits"], true);
        let input = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
        let mut history = vec![];
        for t in 1..=30 * 60u64 {
            step_ship(&mut truth, &input, &spec, &world, &doors, Tick(t));
            if t == 900 {
                hers.elapsed = Some(TICK_DT);
                assert!(tl_sim::join_burn(&world, &mut truth, &hers, DVec3::X * 400.0, Tick(t)));
            }
            history.push(truth.clone());
            me.predict(Tick(t), input, &doors);
            if t < 900 {
                assert!(me.state().burn.is_some_and(|b| b.elapsed.is_none()), "never lights it by itself");
            }
            if t > 6 {
                me.correct(Tick(t - 6), history[t as usize - 7].clone(), None, &doors);
            }
            if t > 907 {
                assert!(me.state().pose.pos.distance(truth.pose.pos) < 1.0, "off by {} at {t}", me.state().pose.pos.distance(truth.pose.pos));
            }
        }
        assert!(truth.vel.linear.length() > 1.0e4);
    }

    /// From behind Oru the way to the Ring takes two burns, and the map and the panel say so.
    #[test]
    fn a_course_round_a_moon_is_told_of() {
        use tl_world::{body, Environment};
        let (spec, world) = (ShipSpec::tern(), World::current());
        let away = world.body_pose(body::ORU, Tick(0)).pos - world.body_pose(body::CORRIN, Tick(0)).pos;
        let pos = world.body_pose(body::ORU, Tick(0)).pos + away.normalize() * 295_000.0;
        let mut s = ShipState::new(Pose { frame: FrameId::System, pos, rot: DQuat::IDENTITY }, &spec);
        let trips = Pilot::new(EntityId(1), "tern", s.clone(), None).trips(Tick(0));
        assert_eq!(trips["corrin"]["round"], true, "{trips}");
        plot_course(&world, &mut s, &spec, body::CORRIN, None, 0, Tick(0)).unwrap();
        let burn = Pilot::new(EntityId(1), "tern", s, None).instruments(Tick(0)).1;
        assert_eq!(burn["round"], "Oru", "{burn}");
    }

    #[test]
    fn a_burn_says_what_it_leaves_and_how_it_ended() {
        use tl_core::ship::FlightMode;
        use tl_world::{body, Environment};
        let (spec, world, doors) = (ShipSpec::tern(), World::tamber(), AllDoors::default());
        let hub = world.body_pose(body::CORRIN, Tick(0)).pos;
        let start = Pose { frame: FrameId::System, pos: hub + DVec3::Z * 2_000.0, rot: DQuat::IDENTITY };
        let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
        // Fuel at the start, throw the ship out of travel mode after this long, and what is said.
        for (fuel, stop, said, enough) in [(1.0, 9_999, "arrived", true), (0.4, 9_999, "arrived", false), (0.2, 60, "dropped", false)] {
            let mut s = ShipState::new(start, &spec);
            s.fuel = spec.fuel_capacity * fuel;
            tl_sim::plot_burn(&world, &mut s, &spec, body::ORU, Tick(0)).unwrap();
            let mut me = Pilot::new(EntityId(1), "tern", s, None);
            let (ship, burn) = me.instruments(Tick(0));
            assert_eq!((&burn["no_room"], &burn["round"]), (&json!(false), &Value::Null));
            assert_eq!((&ship["burn_ended"], &burn["enough_to_land"]), (&json!(""), &json!(enough)), "{burn}");
            let after = burn["fuel_after"].as_f64().unwrap();
            for t in 1..=30 * 600 {
                let input = if t > stop * 30 { PilotInput::default() } else { go };
                me.predict(Tick(t), input, &doors);
                if me.state().burn.is_none() {
                    break;
                }
            }
            assert_eq!(me.instruments(Tick(0)).0["burn_ended"], said);
            let left = me.state().fuel / spec.fuel_capacity;
            assert!(said != "arrived" || (left - after).abs() < 0.03, "{left}, said {after}");
        }
        // Close beside the station the computer will not turn the ship, and the interface must know.
        let near = Pose { pos: hub + DVec3::Z * 300.0, ..start };
        let mut s = ShipState::new(near, &spec);
        tl_sim::plot_burn(&world, &mut s, &spec, body::ORU, Tick(0)).unwrap();
        assert_eq!(Pilot::new(EntityId(1), "tern", s, None).instruments(Tick(0)).1["no_room"], true);
        // Run dry on the way.
        let mut s = ShipState::new(start, &spec);
        tl_sim::plot_burn(&world, &mut s, &spec, body::ORU, Tick(0)).unwrap();
        s.fuel = spec.fuel_capacity * 0.05;
        let mut me = Pilot::new(EntityId(1), "tern", s, None);
        for t in 1..=30 * 600 {
            me.predict(Tick(t), go, &doors);
        }
        assert_eq!(me.instruments(Tick(0)).0["burn_ended"], "no_fuel");
    }

    /// FLT-002: the line starts under the ship, ends at the pad, and says when the way down is too steep.
    #[test]
    fn the_way_down_leads_from_the_ship_to_its_pad() {
        use tl_world::body;
        let (spec, world) = (ShipSpec::tern(), World::tamber());
        let radius = world.bodies().iter().find(|b| b.id == body::ORU).unwrap().radius;
        let pad = DVec3::Y * radius;
        let at = |range: f64, height: f64, down: f64| {
            let out = DQuat::from_rotation_x(range / radius) * DVec3::Y;
            let mut s = ShipState::new(Pose { frame: FrameId::Body(body::ORU), pos: out * (radius + height), rot: DQuat::IDENTITY }, &spec);
            s.landing = Some(tl_flight::LandingTarget::open(pad, DVec3::Y, DVec3::Z));
            s.vel.linear = DQuat::from_rotation_x(-down) * (DQuat::from_rotation_x(range / radius) * DVec3::NEG_Z) * 900.0;
            (out, Pilot::new(EntityId(1), "tern", s, None))
        };
        for (down, verdict) in [(0.1, ""), (0.6, "steep"), (-0.1, "shallow")] {
            let (out, me) = at(90_000.0, 30_000.0, down);
            let (points, facts) = me.way_down(Tick(0)).unwrap();
            assert_eq!(facts["verdict"], verdict, "{down} rad down");
            assert!(points[0].pos.angle_between(out) < 1.0e-6 && points.last().unwrap().pos.distance(pad) < 1.0);
            assert!(points.windows(2).all(|p| p[0].pos.length() >= p[1].pos.length() - 1.0), "it never climbs");
        }
        assert!(at(300.0, 200.0, 0.1).1.way_down(Tick(0)).is_none(), "the pad is in sight");
        let mut free = at(90_000.0, 30_000.0, 0.1).1.state().clone();
        free.landing = None;
        assert!(Pilot::new(EntityId(1), "tern", free, None).way_down(Tick(0)).is_none(), "no pad");
    }

    #[test]
    fn a_crossing_is_predicted_and_never_drawn_halfway() {
        use tl_core::ship::FlightMode;
        use tl_sim::wick::plot_crossing;
        use tl_world::{body, Environment};
        let (spec, world, doors) = (ShipSpec::tern(), World::tamber(), AllDoors::default());
        let hub = world.body_pose(body::CORRIN, Tick(0)).pos;
        let start = Pose { frame: FrameId::System, pos: hub + DVec3::Z * 12_000.0, rot: DQuat::IDENTITY };
        let drive = wick::fits()["tern"];
        let mut truth = ShipState::new(start, &spec);
        let mut fitted = Fitted { drive, wick: wick::Wick::full(&drive), hold: None, damp: None };
        let mut me = Pilot::new(EntityId(1), "tern", truth.clone(), Some(fitted));
        let now = me.wick(Tick(0)).unwrap();
        let trips = me.trips(Tick(0));
        assert_eq!((&now["trouble"], now.get("state")), (&json!(""), None));
        assert!(trips["oru"]["wick"]["cost"].as_f64().unwrap() > 5.0 && trips["corrin"].get("wick").is_none(), "{trips}");

        plot_crossing(&world, &mut truth, &spec, &mut fitted, body::ORU, [0.2, 0.3], Tick(0)).unwrap();
        for (tank, enough) in [(1.0, true), (0.1, false)] {
            let low = ShipState { fuel: spec.fuel_capacity * tank, ..truth.clone() };
            let said = Pilot::new(EntityId(1), "tern", low, Some(fitted)).wick(Tick(0)).unwrap();
            assert_eq!(said["enough_to_land"], json!(enough), "a tank {tank} full");
        }
        let end = fitted.wick.crossing.unwrap().to;
        let input = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
        let mut history = vec![];
        let mut states: Vec<String> = vec![];
        for t in 1..=30 * 200u64 {
            step_fitted(&mut truth, &mut fitted, &input, &spec, &world, &doors, Tick(t));
            history.push((truth.clone(), fitted));
            me.predict(Tick(t), input, &doors);
            if t > 6 {
                let (ship, wick) = history[t as usize - 7].clone();
                me.correct(Tick(t - 6), ship, Some(wick), &doors);
            }
            let state = me.wick(Tick(t)).unwrap()["state"].as_str().unwrap_or("").to_owned();
            if states.last() != Some(&state) {
                states.push(state);
            }
            let p = me.drawn(0.5, TICK_DT / 2.0, Tick(t + 1), input, &doors);
            let off = p.pos.distance(start.pos).min(p.pos.distance(end));
            assert!(off < 60_000.0, "drawn {off} m from either end at {t}");
            if fitted.wick.dark > 0.0 && fitted.wick.dark < 4.0 {
                break;
            }
        }
        assert!(me.state().pose.pos.distance(truth.pose.pos) < 0.05 && truth.pose.pos.distance(end) < 60_000.0);
        assert_eq!(states, ["", "warming", ""]); // the throttle was open from the start
    }
}
