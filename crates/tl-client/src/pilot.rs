//! Flies the player's own ship at once, without waiting for the server to answer.

use crate::nav::map_id;
use glam::DVec3;
use serde_json::{json, Value};
use tl_core::ship::PilotInput;
use tl_core::{EntityId, Pose, Tick};
use tl_flight::{burn::{PlotError, LINE_UP}, ShipSpec, ShipState};
use tl_net::{Correction, Predictor, Smoother};
use tl_sim::{plot_burn, ships_agree, step_ship, AllDoors};
use tl_world::data::{Body, Kind};
use tl_world::World;

pub struct Pilot {
    ship: EntityId,
    spec: ShipSpec,
    world: World,
    predictor: Predictor<ShipState, (Tick, PilotInput)>,
    smoother: Smoother,
}

impl Pilot {
    pub fn new(ship: EntityId, state: ShipState) -> Self {
        Self { ship, spec: ShipSpec::tern(), world: World::current(), predictor: Predictor::new(state), smoother: Smoother::default() }
    }

    pub fn ship(&self) -> EntityId {
        self.ship
    }

    pub fn state(&self) -> &ShipState {
        self.predictor.state()
    }

    /// Whether the server has put the ship somewhere else altogether, as test worlds do.
    pub fn moved_away(&self, truth: &ShipState, tick: Tick) -> bool {
        const FAR: f64 = 2_000.0; // much more than a late answer explains outside a long burn
        let here = self.state();
        if here.burn.is_some() && truth.burn.is_some() {
            return false;
        }
        let there = self.world.change_frame(&truth.pose, &truth.vel, here.pose.frame, tick);
        there.is_none_or(|(p, _)| p.pos.distance(here.pose.pos) > FAR)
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
                "fuel": b.fuel(&self.spec) / self.spec.fuel_capacity,
            })
        });
        (ship, burn)
    }

    /// Minutes and share of a full tank to every place a burn can reach from here, by map id.
    pub fn trips(&self, tick: Tick) -> Value {
        let mut out = serde_json::Map::new();
        for b in self.world.bodies().iter().filter(|b| matches!(b.kind, Kind::Moon | Kind::Station)) {
            // As if the tank were full, so that the map can say how much is missing.
            let mut there = ShipState { fuel: self.spec.fuel_capacity, burn: None, ..self.state().clone() };
            let trip = match plot_burn(&self.world, &mut there, &self.spec, b.id, tick) {
                Err(PlotError::Blocked(_)) => json!({ "blocked": true }),
                Err(_) => continue,
                Ok(()) => there.burn.map_or(Value::Null, |b| {
                    json!({ "trip_min": b.duration / 60.0, "fuel": b.fuel(&self.spec) / self.spec.fuel_capacity })
                }),
            };
            // Corrin's rim comes after the ring itself and shares its name.
            out.entry(map_id(b.id, &b.name)).or_insert(trip);
        }
        Value::Object(out)
    }

    /// What the end of a burn is called: the port or moon closest to it.
    fn nearest(&self, at: DVec3) -> &str {
        let away = |b: &&Body| (self.world.body_pose_at(b.id, 0.0).pos.distance(at) - b.radius).max(0.0);
        let stop = |b: &&Body| matches!(b.kind, Kind::Moon | Kind::Station);
        self.world.bodies().iter().filter(stop).min_by(|a, b| away(a).total_cmp(&away(b))).map_or("", |b| b.name.as_str())
    }

    pub fn predict(&mut self, tick: Tick, input: PilotInput, doors: &AllDoors) {
        let (spec, world) = (&self.spec, &self.world);
        self.predictor.predict(tick, (tick, input), |s, i| step_ship(s, &i.1, spec, world, doors, i.0));
    }

    pub fn correct(&mut self, tick: Tick, truth: ShipState, doors: &AllDoors) {
        let old = self.state().pose;
        let (spec, world) = (&self.spec, &self.world);
        let done = self.predictor.correct(tick, truth, ships_agree, |s, i| step_ship(s, &i.1, spec, world, doors, i.0));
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
        let mut ahead = self.state().clone();
        step_ship(&mut ahead, &input, &self.spec, &self.world, doors, next);
        let ahead = ahead.pose;
        let (pos, rot) = if ahead.frame == now.frame {
            (now.pos.lerp(ahead.pos, part), now.rot.slerp(ahead.rot, part))
        } else {
            (now.pos, now.rot)
        };
        let (pos, rot) = self.smoother.apply(pos, rot, dt);
        Pose { frame: now.frame, pos, rot }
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
        let mut me = Pilot::new(EntityId(1), truth.clone());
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
                me.correct(Tick(t - 6), history[t as usize - 7].clone(), &doors);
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
        let mut me = Pilot::new(EntityId(1), ShipState::new(start, &ShipSpec::tern()));
        let still = me.drawn(0.5, 0.013, Tick(1), PilotInput::default(), &doors);
        let turned = me.drawn(0.5, 0.0, Tick(1), PilotInput { rotate: DVec3::Z, ..Default::default() }, &doors);
        assert!(still.rot.angle_between(turned.rot) > 1e-5);
    }
}
