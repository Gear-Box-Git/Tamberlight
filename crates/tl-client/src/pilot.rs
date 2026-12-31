//! Flies the player's own ship at once, without waiting for the server to answer.

use glam::DVec3;
use serde_json::{json, Value};
use tl_core::ship::PilotInput;
use tl_core::{EntityId, Pose, Tick};
use tl_flight::{burn::LINE_UP, ShipSpec, ShipState};
use tl_net::{Correction, Predictor, Smoother};
use tl_sim::{ships_agree, step_ship, AllDoors};
use tl_world::data::{Body, Kind};
use tl_world::World;

pub struct Pilot {
    ship: EntityId,
    spec: ShipSpec,
    world: World,
    predictor: Predictor<ShipState, (Tick, PilotInput)>,
    /// Pose one tick back, to draw between ticks.
    before: Pose,
    smoother: Smoother,
}

impl Pilot {
    pub fn new(ship: EntityId, state: ShipState) -> Self {
        Self { ship, spec: ShipSpec::tern(), world: World::current(), before: state.pose, predictor: Predictor::new(state), smoother: Smoother::default() }
    }

    pub fn ship(&self) -> EntityId {
        self.ship
    }

    pub fn state(&self) -> &ShipState {
        self.predictor.state()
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
        self.before = self.state().pose;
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
            // Shift the last tick too, so the blend between ticks does not bend.
            self.before.pos += new.pos - old.pos;
            self.before.rot = (new.rot * old.rot.inverse() * self.before.rot).normalize();
        } else {
            self.smoother = Smoother::default();
            self.before = new;
        }
    }

    /// Where to draw the ship, `part` of the way from the last tick to the next.
    pub fn drawn(&mut self, part: f64, dt: f64) -> Pose {
        let now = self.state().pose;
        let (pos, rot) = if self.before.frame == now.frame {
            (self.before.pos.lerp(now.pos, part), self.before.rot.slerp(now.rot, part))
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
                let p = me.drawn(part, TICK_DT / 2.0);
                if let Some(l) = last {
                    let fair = truth.vel.linear.length() * TICK_DT / 2.0;
                    assert!(p.pos.distance(l.pos) < fair + 0.35, "jumped {} at {t}", p.pos.distance(l.pos));
                }
                last = Some(p);
            }
        }
        assert!(me.state().pose.pos.distance(truth.pose.pos) < 0.05);
    }
}
