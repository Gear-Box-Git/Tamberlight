//! The rovers in view, who sits in them, and the one this player drives, which moves at once without
//! waiting for the server to answer.

use crate::doors::Crates;
use crate::view::{Stepping, View};
use crate::walker::Nearby;
use glam::DVec3;
use serde_json::{json, Value};
use std::cell::Cell;
use std::collections::HashMap;
use tl_core::msg::{EntityKind, GameEvent, ToClient};
use tl_core::person::Stance;
use tl_core::rover::DriveInput;
use tl_core::{EntityId, FrameId, Pose, Tick};
use tl_net::{Correction, Predictor, Smoother};
use tl_sim::place::{crate_block, Block};
use tl_sim::rover::{overturned, rover_spec, rovers_agree, step_rover, RoverSpec, RoverState};
use tl_world::World;

/// Someone in a suit, kg: as in `rovers.rs` of tl-server.
const BODY: f64 = 90.0;

struct Seen {
    model: String,
    lamps: u8,
    charge: u8,
    /// What the crates on its bed weigh, kg.
    cargo: u32,
}

#[derive(Default)]
pub struct Rovers {
    all: HashMap<EntityId, Seen>,
    riders: HashMap<EntityId, (EntityId, String)>,
    /// The crates that are on one, which place each has, and how large they are, metres.
    crates: HashMap<EntityId, (EntityId, u8, f64)>,
}

impl Rovers {
    pub fn hear(&mut self, m: &ToClient, crates: &Crates) {
        match m {
            ToClient::Spawn { id, kind: EntityKind::Rover { model }, .. } => drop(self.all.insert(*id, Seen { model: model.clone(), lamps: 0, charge: 100, cargo: 0 })),
            ToClient::Event(GameEvent::Rover { id, lamps, charge, cargo }) => {
                if let Some(r) = self.all.get_mut(id) {
                    (r.lamps, r.charge, r.cargo) = (*lamps, *charge, *cargo);
                }
            }
            ToClient::Event(GameEvent::Seated { who, ship, seat }) if self.all.contains_key(ship) => drop(self.riders.insert(*who, (*ship, seat.clone()))),
            ToClient::Event(GameEvent::Seated { who, .. } | GameEvent::LeftSeat { who, .. }) => drop(self.riders.remove(who)),
            ToClient::Event(GameEvent::CrateStrapped { id, on, .. }) => match on {
                Some((rover, place)) => drop(self.crates.insert(*id, (*rover, *place, crates.edge(*id)))),
                None => drop(self.crates.remove(id)),
            },
            ToClient::Despawn { id } => {
                self.crates.retain(|it, (rover, ..)| it != id && rover != id);
                self.all.remove(id);
                self.riders.retain(|who, (rover, _)| who != id && rover != id);
            }
            _ => {}
        }
    }

    pub fn spec(&self, id: EntityId) -> Option<&'static RoverSpec> {
        rover_spec(&self.all.get(&id)?.model)
    }

    /// What is solid of them, all but one's own.
    pub fn solid(&self, view: &View, but: Option<EntityId>) -> Vec<(FrameId, Block)> {
        let one = |id: &EntityId| Some((self.spec(*id)?, view.latest(*id)?.pose));
        let all = self.all.keys().filter(|id| Some(**id) != but).filter_map(one).flat_map(|(spec, pose)| spec.solid(&pose).collect::<Vec<_>>());
        let crates = self.crates.values().filter(|(rover, ..)| Some(*rover) != but).filter_map(|(rover, place, edge)| {
            let (spec, pose) = one(rover)?;
            Some((pose.frame, crate_block(&spec.bed(&pose, *place)?, *edge)))
        });
        all.chain(crates).collect()
    }

    /// Which rover someone sits in, and the seat.
    pub fn seat(&self, who: EntityId) -> Option<(EntityId, &str)> {
        self.riders.get(&who).map(|(rover, seat)| (*rover, seat.as_str()))
    }

    /// Whether a crate is on one.
    pub fn carries(&self, id: EntityId) -> bool {
        self.crates.contains_key(&id)
    }

    fn load(&self, rover: EntityId) -> f64 {
        let cargo = self.all.get(&rover).map_or(0.0, |r| f64::from(r.cargo));
        self.riders.values().filter(|r| r.0 == rover).count().max(1) as f64 * BODY + cargo
    }

    /// Keeps whoever sits in one in their seat as it is drawn, and its crates on the bed: what this player drives is ahead of the rest.
    pub fn seat_all(&self, view: &mut View) {
        let seated = |who: EntityId, view: &View| view.latest(who).and_then(|s| s.person).is_some_and(|p| p.stance == Stance::Seated);
        let on = self.riders.iter().filter(|(who, _)| seated(**who, view));
        let on = on.filter_map(|(who, (rover, seat))| Some((*who, (*rover, self.spec(*rover)?.seat_at(seat)?))));
        let crates = self.crates.iter().filter_map(|(id, (rover, place, _))| Some((*id, (*rover, self.spec(*rover)?.shape.beds.get(usize::from(*place))?.pos))));
        let on = on.chain(crates).collect();
        view.ride(on);
    }

    /// For the picture of one: how far each wheel is pushed up, metres, its steering, radians, and its speed.
    pub fn look(&self, id: EntityId, driven: Option<&Driver>, near: &Nearby, world: &World, tick: Tick) -> Option<Value> {
        let (seen, spec) = (self.all.get(&id)?, self.spec(id)?);
        if let Some(d) = driven.filter(|d| d.id == id) {
            let s = d.state();
            return Some(json!({ "wheels": s.wheels, "steer": s.steer, "speed": s.speed(), "lamps": s.lamps, "charge": s.charge * 100.0, "knock": d.knock.take() }));
        }
        let (pose, s) = (near.view.pose(id)?, near.view.latest(id)?);
        let speed = s.vel.linear.dot(s.pose.forward());
        let steer = spec.steer_from(speed, s.vel.angular.dot(s.pose.up()));
        let wheels = spec.stand(&pose, &near.without_rovers(world, tick));
        Some(json!({ "wheels": wheels, "steer": steer, "speed": speed, "lamps": seen.lamps, "charge": seen.charge }))
    }

    /// For the screen of whoever sits in one.
    pub fn show(&self, who: EntityId, driven: Option<&Driver>, view: &View) -> Option<Value> {
        let (id, seat) = match driven {
            Some(d) => (d.id, tl_sim::rover::DRIVER),
            None => self.seat(who).filter(|_| view.latest(who).and_then(|s| s.person).is_some_and(|p| p.stance == Stance::Seated))?,
        };
        let (seen, s) = (self.all.get(&id)?, view.latest(id)?);
        let speed = driven.map_or_else(|| s.vel.linear.dot(s.pose.forward()), |d| d.state().speed());
        let charge = driven.map_or(f64::from(seen.charge), |d| d.state().charge * 100.0);
        let lamps = driven.map_or(seen.lamps, |d| d.state().lamps);
        Some(json!({ "id": id.0, "model": seen.model, "seat": seat, "speed": speed, "charge": charge, "lamps": lamps }))
    }

    /// Whether it lies on its side or roof.
    pub fn is_over(&self, id: EntityId, near: &Nearby, world: &World, tick: Tick) -> bool {
        near.view.latest(id).is_some_and(|s| self.all.contains_key(&id) && overturned(&RoverState::new(s.pose), &near.without_rovers(world, tick)))
    }
}

/// The rover this player drives.
pub struct Driver {
    pub id: EntityId,
    spec: &'static RoverSpec,
    world: World,
    predictor: Predictor<RoverState, (Tick, DriveInput)>,
    smoother: Smoother,
    /// The hardest it has hit anything since that was last asked for, m/s.
    knock: Cell<f64>,
}

impl Driver {
    pub fn new(id: EntityId, spec: &'static RoverSpec, state: RoverState) -> Self {
        Self { id, spec, world: World::current(), predictor: Predictor::new(state), smoother: Smoother::default(), knock: Cell::new(0.0) }
    }

    pub fn state(&self) -> &RoverState {
        self.predictor.state()
    }

    pub fn predict(&mut self, tick: Tick, input: DriveInput, near: &Nearby) {
        let (world, spec, load) = (&self.world, self.spec, near.rovers.load(self.id));
        let others = near.rovers.solid(near.view, Some(self.id));
        self.predictor.predict(tick, (tick, input), |s, i| step_rover(s, Some(&i.1), spec, load, &near.without_rovers(world, i.0), &others));
        self.knock.set(self.knock.get().max(self.state().knock));
    }

    /// Returns how far off the guess was now, in metres, if it was wrong.
    pub fn correct(&mut self, tick: Tick, truth: RoverState, near: &Nearby) -> Option<f64> {
        let old = self.state().pose;
        let (world, spec, load) = (&self.world, self.spec, near.rovers.load(self.id));
        let others = near.rovers.solid(near.view, Some(self.id));
        let done = self.predictor.correct(tick, truth, rovers_agree, |s, i| step_rover(s, Some(&i.1), spec, load, &near.without_rovers(world, i.0), &others));
        if done == Correction::None {
            return None;
        }
        let new = self.state().pose;
        if new.frame != old.frame || new.pos.distance(old.pos) > 20.0 {
            self.smoother = Smoother::default();
            return Some(0.0);
        }
        self.smoother.corrected((old.pos, old.rot), (new.pos, new.rot));
        Some(old.pos.distance(new.pos))
    }

    /// Where to draw it, `part` of the way from the last tick to `next`.
    pub fn drawn(&mut self, part: f64, dt: f64, next: Tick, input: DriveInput, near: &Nearby) -> Pose {
        let now = self.state().pose;
        let mut ahead = *self.state();
        let others = near.rovers.solid(near.view, Some(self.id));
        step_rover(&mut ahead, Some(&input), self.spec, near.rovers.load(self.id), &near.without_rovers(&self.world, next), &others);
        let ahead = if ahead.pose.frame == now.frame { ahead.pose } else { now };
        let (pos, rot) = self.smoother.apply(now.pos.lerp(ahead.pos, part), now.rot.slerp(ahead.rot, part), dt);
        Pose { frame: now.frame, pos, rot }
    }

    /// Whoever drives sits still and looks where the player does.
    pub fn driver(look: (f64, f64)) -> Stepping {
        Stepping { vel: DVec3::ZERO, stance: Stance::Seated, holding: false, look_yaw: look.0 as f32, look_pitch: look.1 as f32 }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::doors::{Crates, Ships};
    use glam::DQuat;
    use tl_core::msg::EntityState;
    use tl_core::Velocity;
    use tl_sim::AllDoors;
    use tl_world::Environment;

    /// Over Oru's open country, with the server's answer six ticks late and one shove nobody could foresee.
    #[test]
    fn a_late_shove_is_corrected_without_a_visible_jump_and_everyone_stays_seated() {
        let (rover, me, friend) = (EntityId(3), EntityId(4), EntityId(5));
        let world = World::tamber();
        let up = DVec3::new(0.3, 0.9, 0.2).normalize();
        let r = world.body(2).unwrap().radius + world.height(2, up) + 0.3;
        let pose = Pose { frame: FrameId::Body(2), pos: up * r, rot: DQuat::from_rotation_arc(DVec3::Y, up) };
        let mut view = View::default();
        let mut rovers = Rovers::default();
        rovers.hear(&ToClient::Spawn { id: rover, item: None, kind: EntityKind::Rover { model: "cob".into() }, pose }, &Crates::default());
        let sitting = tl_core::person::PersonVisible { stance: Stance::Seated, ..Default::default() };
        for (id, person) in [(rover, None), (me, Some(sitting)), (friend, Some(sitting))] {
            view.spawn(EntityState { id, pose, vel: Velocity::default(), ship: None, person }, Tick(0));
        }
        for (who, seat) in [(me, "seat_driver"), (friend, "seat_passenger")] {
            rovers.hear(&ToClient::Event(GameEvent::Seated { who, ship: rover, seat: seat.into() }), &Crates::default());
        }
        let (doors, ships, crates) = (AllDoors::default(), Ships::default(), Crates::default());
        let spec = rovers.spec(rover).unwrap();
        let mut truth = RoverState::new(pose);
        let mut mine = Driver::new(rover, spec, truth);
        let input = DriveInput { throttle: 1.0, ..Default::default() };
        let (mut history, mut last) = (vec![], None::<DVec3>);
        for t in 1..=120u64 {
            let near = Nearby { doors: &doors, ships: &ships, crates: &crates, rovers: &rovers, view: &view };
            step_rover(&mut truth, Some(&input), spec, 2.0 * BODY, &near.without_rovers(&world, Tick(t)), &[]);
            if t == 60 {
                truth.pose.pos += truth.pose.rot * DVec3::X * 0.3;
            }
            history.push(truth);
            mine.predict(Tick(t), input, &near);
            if t > 6 {
                mine.correct(Tick(t - 6), history[t as usize - 7], &near);
            }
            let at = mine.drawn(0.5, tl_core::TICK_DT, Tick(t + 1), input, &near);
            if let Some(l) = last {
                let most = truth.vel.linear.length() * tl_core::TICK_DT + 0.1;
                assert!(at.pos.distance(l) < most, "jumped {} at {t}", at.pos.distance(l));
            }
            last = Some(at.pos);
            view.predict(rover, Some(at));
            rovers.seat_all(&mut view);
            for (who, seat) in [(me, "seat_driver"), (friend, "seat_passenger")] {
                assert!(view.pose(who).unwrap().pos.distance(spec.seat_pose(seat, &at).unwrap().pos) < 1e-6);
            }
        }
        assert!(mine.state().pose.pos.distance(pose.pos) > 15.0, "went nowhere");
        assert!(mine.state().pose.pos.distance(truth.pose.pos) < 0.02);
        rovers.hear(&ToClient::Event(GameEvent::LeftSeat { who: friend, ship: rover, seat: "seat_passenger".into() }), &Crates::default());
        rovers.seat_all(&mut view);
        assert!(view.pose(friend).unwrap().pos.distance(pose.pos) < 0.1, "still drawn in the seat");
    }
}
