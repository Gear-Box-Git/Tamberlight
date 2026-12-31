//! Flies the player's own ship at once, without waiting for the server to answer.

use glam::DVec3;
use serde_json::{json, Value};
use tl_core::ship::PilotInput;
use tl_core::{EntityId, Pose, Tick};
use tl_flight::{burn::LINE_UP, wick, ShipSpec, ShipState};
use tl_net::{Correction, Predictor, Smoother};
use tl_sim::wick::{quote_crossing, step_fitted, trouble, wicks_agree, Fitted};
use tl_sim::{ships_agree, step_ship, AllDoors};
use tl_world::data::{Body, Kind};
use tl_world::World;

/// The ship, and its Wick drive if it carries one.
#[derive(Clone)]
struct Craft {
    ship: ShipState,
    wick: Option<Fitted>,
}

impl Craft {
    fn step(&mut self, input: &PilotInput, spec: &ShipSpec, world: &World, doors: &AllDoors, tick: Tick) {
        match &mut self.wick {
            Some(w) => {
                step_fitted(&mut self.ship, w, input, spec, world, doors, tick);
            }
            None => step_ship(&mut self.ship, input, spec, world, doors, tick),
        }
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
}

impl Pilot {
    pub fn new(ship: EntityId, state: ShipState, wick: Option<Fitted>) -> Self {
        Self { ship, spec: ShipSpec::tern(), world: World::tamber(), predictor: Predictor::new(Craft { ship: state, wick }), smoother: Smoother::default() }
    }

    pub fn ship(&self) -> EntityId {
        self.ship
    }

    pub fn state(&self) -> &ShipState {
        &self.predictor.state().ship
    }

    /// The `wick` part of the interface's state, and what a crossing would take to each place on the
    /// map, by body. Nothing for a ship without the drive.
    pub fn wick(&self, tick: Tick) -> Option<(Value, Vec<(u16, Value)>)> {
        let Craft { ship, wick: Some(f) } = self.predictor.state() else { return None };
        let now = trouble(&self.world, ship, &self.spec, f, tick);
        let mut v = json!({
            "glass": f.wick.glass,
            "glass_max": f.drive.glass,
            "rest_s": f.wick.rest,
            "dark_s": f.wick.dark,
            "warm_s": f.drive.warm,
            "trouble": now.map_or("", word),
        });
        if let Some(c) = f.wick.crossing {
            let off = ship.pose.forward().angle_between((c.to - ship.pose.pos).normalize_or(DVec3::NEG_Z));
            v["to"] = self.nearest(c.to).into();
            v["distance"] = ship.pose.pos.distance(c.to).into();
            v["cost"] = c.glass.into();
            v["warmed"] = c.warmed.into();
            v["off_line"] = off.to_degrees().into();
            v["state"] = match c.warmed {
                w if w > 0.0 => "warming",
                _ if off < LINE_UP => "ready",
                _ => "align",
            }
            .into();
        }
        let places = self.world.bodies().iter().filter_map(|b| {
            let (cost, why) = match quote_crossing(&self.world, ship, &self.spec, f, b.id, tick) {
                Ok(q) => (Some(q.glass), if q.glass > f.wick.glass { "no_glass" } else { "" }),
                Err(wick::PlotError::Blocked(_)) => (None, "blocked"),
                Err(_) => return None,
            };
            Some((b.id, json!({ "cost": cost, "trouble": why })))
        });
        Some((v, places.collect()))
    }

    /// The `ship` and `burn` parts of the interface's state.
    pub fn instruments(&self) -> (Value, Value) {
        let s = self.state();
        let t = &s.telemetry;
        let ship = json!({
            "speed": s.vel.linear.length(),
            "hull": s.hull,
            "g": t.felt_g.length(),
            "stalling": t.warnings.stall,
            "lift_engines": s.visible.lift > 0.01,
        });
        let burn = s.burn.map_or_else(|| json!({}), |b| {
            let gone = b.elapsed.unwrap_or(0.0);
            let off = s.pose.forward().angle_between(b.direction());
            let stage = match b.elapsed {
                Some(_) => "burning",
                None if off < LINE_UP => "ready",
                None => "align",
            };
            json!({
                "to": self.nearest(b.to),
                "state": stage,
                "off_line": off.to_degrees(),
                "total_s": b.duration,
                "left_s": (b.duration - gone).max(0.0),
                "distance": s.pose.pos.distance(b.to),
            })
        });
        (ship, burn)
    }

    /// What the end of a burn is called: the port or moon closest to it.
    fn nearest(&self, at: DVec3) -> &str {
        let away = |b: &&Body| (self.world.body_pose_at(b.id, 0.0).pos.distance(at) - b.radius).max(0.0);
        let stop = |b: &&Body| matches!(b.kind, Kind::Moon | Kind::Station);
        self.world.bodies().iter().filter(stop).min_by(|a, b| away(a).total_cmp(&away(b))).map_or("", |b| b.name.as_str())
    }

    pub fn predict(&mut self, tick: Tick, input: PilotInput, doors: &AllDoors) {
        let (spec, world) = (&self.spec, &self.world);
        self.predictor.predict(tick, (tick, input), |s, i| s.step(&i.1, spec, world, doors, i.0));
    }

    pub fn correct(&mut self, tick: Tick, truth: ShipState, wick: Option<Fitted>, doors: &AllDoors) {
        let old = self.state().pose;
        let (spec, world) = (&self.spec, &self.world);
        let done = self.predictor.correct(tick, Craft { ship: truth, wick }, Craft::agrees, |s, i| s.step(&i.1, spec, world, doors, i.0));
        if done == Correction::None {
            return;
        }
        let new = self.state().pose;
        if new.frame == old.frame {
            self.smoother.corrected((old.pos, old.rot), (new.pos, new.rot));
        } else {
            self.smoother = Smoother::default();
        }
    }

    /// Where to draw the ship, `part` of the way from the last tick to `next`, which has not come yet.
    /// `input` is what the player holds right now, so a key shows in the very next picture.
    pub fn drawn(&mut self, part: f64, dt: f64, next: Tick, input: PilotInput, doors: &AllDoors) -> Pose {
        let now = self.state().pose;
        let mut ahead = self.predictor.state().clone();
        ahead.step(&input, &self.spec, &self.world, doors, next);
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
        let mut me = Pilot::new(EntityId(1), truth.clone(), None);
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
        let mut me = Pilot::new(EntityId(1), ShipState::new(start, &ShipSpec::tern()), None);
        let still = me.drawn(0.5, 0.013, Tick(1), PilotInput::default(), &doors);
        let turned = me.drawn(0.5, 0.0, Tick(1), PilotInput { rotate: DVec3::Z, ..Default::default() }, &doors);
        assert!(still.rot.angle_between(turned.rot) > 1e-5);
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
        let mut fitted = Fitted { drive, wick: wick::Wick::full(&drive), hold: None };
        let mut me = Pilot::new(EntityId(1), truth.clone(), Some(fitted));
        let (now, places) = me.wick(Tick(0)).unwrap();
        assert_eq!((&now["trouble"], now.get("state")), (&json!(""), None));
        let place = |id| places.iter().find(|p| p.0 == id).map(|p| p.1.clone());
        assert!(place(body::ORU).unwrap()["cost"].as_f64().unwrap() > 5.0 && place(body::CORRIN).is_none());

        plot_crossing(&world, &mut truth, &spec, &mut fitted, body::ORU, [0.2, 0.3], Tick(0)).unwrap();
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
            let state = me.wick(Tick(t)).unwrap().0["state"].as_str().unwrap_or("").to_owned();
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
        states.retain(|s| s != "ready"); // held from the start, the throttle can skip it
        assert_eq!(states, ["", "align", "warming", ""]);
    }
}
