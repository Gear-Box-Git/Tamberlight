//! Which doors and lifts are open, so that what this player controls stops at the shut ones.

use glam::{DVec3, Vec3};
use std::collections::HashMap;
use tl_core::make::ModuleLook;
use tl_core::msg::{EntityKind, GameEvent, ToClient};
use tl_core::{EntityId, FrameId, Pose, TICK_DT};
use crate::view::View;
use tl_sim::air::Air;
use tl_sim::cabin::{cabin, ship_spec, CabinDoors};
use tl_world::World;
use tl_sim::place::{box_block, Block};
use tl_sim::{base, scene, AllDoors, Aboard, Other};

#[derive(Default)]
pub struct Buildings {
    pub doors: AllDoors,
    which: HashMap<EntityId, usize>,
    /// The building that has just appeared. The messages straight after say how its doors
    /// already stand, so those doors must not be seen to swing.
    fresh: Option<EntityId>,
    /// The bases in view.
    looks: HashMap<EntityId, Vec<ModuleLook>>,
}

impl Buildings {
    pub fn hear(&mut self, m: &ToClient, world: &World) {
        self.take(m, world);
        // Bases come and go with these alone.
        if matches!(m, ToClient::Spawn { kind: EntityKind::Base { .. }, .. } | ToClient::Despawn { .. } | ToClient::Event(GameEvent::BaseChanged { .. })) {
            let bases = self.doors.1.iter().filter_map(|b| match b.built.pose.frame {
                FrameId::Body(moon) => Some((moon, b.built.pose.pos, b.built.clear_of())),
                _ => None,
            });
            tl_world::boulder::set_cleared(bases.collect());
        }
    }

    fn take(&mut self, m: &ToClient, world: &World) {
        match m {
            ToClient::Spawn { id, kind: EntityKind::Base { modules, .. }, pose, .. } => {
                self.doors.1.retain(|b| b.id != *id);
                self.doors.stand(*id, base::put_up(world, *pose, modules));
                self.looks.insert(*id, modules.clone());
                self.fresh = Some(*id);
            }
            ToClient::Event(GameEvent::BaseChanged { id, modules }) => {
                let Some(was) = self.looks.insert(*id, modules.clone()) else { return };
                let pose = self.doors.1.iter().find(|b| b.id == *id).map(|b| b.built.pose);
                if let Some(pose) = pose.filter(|_| !base::same_walls(&was, modules)) {
                    self.doors.stand(*id, base::put_up(world, pose, modules));
                }
            }
            ToClient::Despawn { id } => {
                self.doors.1.retain(|b| b.id != *id);
                self.looks.remove(id);
                self.fresh = None;
            }
            ToClient::Spawn { id, kind: EntityKind::Place { name }, pose, .. } => {
                if let Some(i) = built(name, pose) {
                    self.which.insert(*id, i);
                }
                self.fresh = Some(*id);
            }
            ToClient::Event(GameEvent::PointChanged { target, point, open }) => {
                let base = || Some(scene().len() + self.doors.1.iter().position(|b| b.id == *target)?);
                let Some(i) = self.which.get(target).copied().or_else(base) else { return };
                let Some((built, doors)) = self.doors.get_mut(i) else { return };
                let place = &built.place;
                if self.fresh == Some(*target) {
                    doors.put(place, point, *open > 0.5);
                } else {
                    doors.set(place, point, *open > 0.5);
                }
            }
            ToClient::Event(GameEvent::Taxi { cab, from, to, at }) => self.doors.3.set(*cab, *from, *to, *at),
            _ => self.fresh = None,
        }
    }

    pub fn step(&mut self) {
        for i in 0..self.doors.0.len() + self.doors.1.len() {
            if let Some((b, doors)) = self.doors.get_mut(i) {
                doors.step(&b.place, TICK_DT, |_| false);
            }
        }
    }
}

/// The ships in view and their own doors.
#[derive(Default)]
pub struct Ships {
    all: HashMap<EntityId, (String, CabinDoors, Air)>,
    /// As in `Buildings`.
    fresh: Option<EntityId>,
}

impl Ships {
    /// Which kind of ship this is.
    pub fn model(&self, ship: EntityId) -> Option<&str> {
        self.all.get(&ship).map(|(model, ..)| model.as_str())
    }

    pub fn hear(&mut self, m: &ToClient) {
        match m {
            ToClient::Spawn { id, kind: EntityKind::Ship { model }, .. } => {
                let air = cabin(model).map_or(Air::default(), Air::new);
                self.all.insert(*id, (model.clone(), CabinDoors::default(), air));
                self.fresh = Some(*id);
            }
            ToClient::Event(GameEvent::PointChanged { target, point, open }) => {
                let Some((model, doors, air)) = self.all.get_mut(target) else { return };
                if let (Some(room), Some(c)) = (point.strip_prefix("air_"), cabin(model)) {
                    air.set(c, room, f64::from(*open));
                }
                // The rest is about the air: see `airlock.rs` in tl-server.
                if cabin(model).is_none_or(|c| c.door(point).is_none()) {
                    return;
                }
                doors.set(point, *open > 0.5);
                if self.fresh == Some(*target) {
                    if let Some(c) = cabin(model) {
                        doors.step(c, f64::INFINITY, |_| false);
                    }
                }
            }
            ToClient::Despawn { id } => {
                self.all.remove(id);
                self.fresh = None;
            }
            _ => self.fresh = None,
        }
    }

    pub fn step(&mut self) {
        for (model, doors, _) in self.all.values_mut() {
            if let Some(c) = cabin(model) {
                doors.step(c, TICK_DT, |_| false);
            }
        }
    }

    pub fn aboard<'a>(&'a self, view: &View) -> Vec<Aboard<'a>> {
        let one = |(id, (model, doors, air)): (&EntityId, &'a (String, CabinDoors, Air))| {
            Some(Aboard { id: *id, model, pose: view.pose(*id)?, vel: view.latest(*id)?.vel, doors, air: Some(air) })
        };
        self.all.iter().filter_map(one).collect()
    }

    /// Those that `me` could bump into.
    pub fn others(&self, me: EntityId, view: &View) -> Vec<Other> {
        let one = |(id, (model, ..)): (&EntityId, &(String, CabinDoors, Air))| {
            let s = view.latest(*id)?;
            Some(Other { pose: s.pose, vel: s.vel, spec: ship_spec(model)? })
        };
        self.all.iter().filter(|(id, _)| **id != me).filter_map(one).collect()
    }
}

/// The crates and set foam in view, and their sizes, metres.
#[derive(Default)]
pub struct Crates {
    all: HashMap<EntityId, DVec3>,
}

impl Crates {
    /// `edge` gives the size of a crate of some good.
    pub fn hear(&mut self, m: &ToClient, edge: impl Fn(&str) -> f64) {
        match m {
            ToClient::Spawn { id, kind: EntityKind::Crate { good }, .. } => drop(self.all.insert(*id, DVec3::splat(edge(good)))),
            ToClient::Spawn { id, kind: EntityKind::Stuck { size, .. }, .. } if size[0] > 0.0 => {
                self.all.insert(*id, Vec3::from_array(*size).as_dvec3());
            }
            ToClient::Despawn { id } => drop(self.all.remove(id)),
            _ => {}
        }
    }

    /// How many stand in a ship, those in somebody's hands left out.
    pub fn aboard(&self, view: &View, ship: EntityId) -> usize {
        let there = |id: &&EntityId| view.carrier(**id).is_none() && view.latest(**id).is_some_and(|s| s.pose.frame == FrameId::Interior(ship));
        self.all.keys().filter(there).count()
    }

    /// How wide this one is, metres.
    pub fn edge(&self, id: EntityId) -> f64 {
        self.all.get(&id).map_or(0.0, |s| s.x)
    }

    /// Those nobody is carrying, but for those on rovers, which are part of the rover.
    pub fn solid(&self, view: &View) -> Vec<(FrameId, Block)> {
        let one = |(id, size): (&EntityId, &DVec3)| {
            let pose = view.latest(*id).filter(|_| view.carrier(*id).is_none() && view.mount(*id).is_none())?.pose;
            Some((pose.frame, box_block(&pose, *size)))
        };
        self.all.iter().filter_map(one).collect()
    }
}

/// Home hangars all share one file, so the pose tells them apart.
fn built(name: &str, pose: &Pose) -> Option<usize> {
    scene().iter().position(|b| b.name == name && b.pose.frame == pose.frame && b.pose.pos.distance(pose.pos) < 1.0)
}

#[cfg(test)]
mod tests {
    use super::*;
    use tl_world::Environment;

    #[test]
    fn doors_open_at_once_on_arrival_and_slowly_after() {
        let (mut b, world) = (Buildings::default(), World::tamber());
        let hangars: Vec<_> = scene().iter().enumerate().filter(|(_, b)| b.name == "corrin_hangar").collect();
        let (i, second) = hangars[1];
        let id = EntityId(9);
        let door = |open| ToClient::Event(GameEvent::PointChanged { target: id, point: "door_main_1".into(), open });
        b.hear(&ToClient::Spawn { id, item: None, kind: EntityKind::Place { name: second.name.into() }, pose: second.pose }, &world);
        b.hear(&door(1.0), &world);
        assert_eq!(b.doors.0[i].open("door_main_1"), 1.0);
        b.hear(&ToClient::Despawn { id: EntityId(1) }, &world);
        b.hear(&door(0.0), &world);
        b.step();
        let now = b.doors.0[i].open("door_main_1");
        assert!(now > 0.9 && now < 1.0, "{now}");
        assert_eq!(b.doors.0[hangars[0].0].open("door_main_1"), 0.0);
    }

    #[test]
    fn a_base_keeps_its_open_door_while_more_is_built() {
        let (mut b, world, id) = (Buildings::default(), World::tamber(), EntityId(9));
        let up = glam::DVec3::new(0.8, 0.1, 0.6).normalize();
        let r = world.body(2).unwrap().radius + world.height(2, up) + 2.0;
        let pose = Pose { frame: tl_core::FrameId::Body(2), pos: up * r, rot: glam::DQuat::from_rotation_arc(glam::DVec3::Y, up) };
        let part = |id, x, level| ModuleLook { id, kind: "tent".into(), x, z: 8, turn: 0, level, running: true, health: 10 };
        b.hear(&ToClient::Spawn { id, item: None, kind: EntityKind::Base { name: "Home".into(), modules: vec![part(1, 8, 1)] }, pose }, &world);
        b.hear(&ToClient::Event(GameEvent::PointChanged { target: id, point: "door_1".into(), open: 1.0 }), &world);
        let walls = |b: &Buildings| b.doors.1[0].built.place.colliders.len();
        let (was, open) = (walls(&b), |b: &Buildings| b.doors.1[0].doors.open("door_1"));
        assert_eq!(open(&b), 1.0);
        b.hear(&ToClient::Event(GameEvent::BaseChanged { id, modules: vec![part(1, 8, 1), part(2, 12, 1)] }), &world);
        assert!(walls(&b) > was && open(&b) == 1.0);
        b.hear(&ToClient::Despawn { id }, &world);
        assert!(b.doors.1.is_empty());
    }
}
