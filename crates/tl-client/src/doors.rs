//! Which doors and lifts are open, so that what this player controls stops at the shut ones.

use glam::{DVec3, Vec3};
use std::collections::HashMap;
use tl_core::msg::{EntityKind, GameEvent, ToClient};
use tl_core::{EntityId, FrameId, Pose, TICK_DT};
use crate::view::View;
use tl_sim::cabin::{cabin, CabinDoors};
use tl_sim::place::{box_block, Block};
use tl_sim::{scene, AllDoors, Aboard};

#[derive(Default)]
pub struct Buildings {
    pub doors: AllDoors,
    which: HashMap<EntityId, usize>,
    /// The building that has just appeared. The messages straight after say how its doors
    /// already stand, so those doors must not be seen to swing.
    fresh: Option<EntityId>,
}

impl Buildings {
    pub fn hear(&mut self, m: &ToClient) {
        match m {
            ToClient::Spawn { id, kind: EntityKind::Place { name }, pose, .. } => {
                if let Some(i) = built(name, pose) {
                    self.which.insert(*id, i);
                }
                self.fresh = Some(*id);
            }
            ToClient::Event(GameEvent::PointChanged { target, point, open }) => {
                let Some(&i) = self.which.get(target) else { return };
                let (doors, place) = (&mut self.doors.0[i], &scene()[i].place);
                if self.fresh == Some(*target) {
                    doors.put(place, point, *open > 0.5);
                } else {
                    doors.set(place, point, *open > 0.5);
                }
            }
            _ => self.fresh = None,
        }
    }

    pub fn step(&mut self) {
        for (doors, b) in self.doors.0.iter_mut().zip(scene()) {
            doors.step(&b.place, TICK_DT, |_| false);
        }
    }
}

/// The ships in view and their own doors.
#[derive(Default)]
pub struct Ships {
    all: HashMap<EntityId, (String, CabinDoors)>,
    /// As in `Buildings`.
    fresh: Option<EntityId>,
}

impl Ships {
    pub fn hear(&mut self, m: &ToClient) {
        match m {
            ToClient::Spawn { id, kind: EntityKind::Ship { model }, .. } => {
                self.all.insert(*id, (model.clone(), CabinDoors::default()));
                self.fresh = Some(*id);
            }
            ToClient::Event(GameEvent::PointChanged { target, point, open }) => {
                let Some((model, doors)) = self.all.get_mut(target) else { return };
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
        for (model, doors) in self.all.values_mut() {
            if let Some(c) = cabin(model) {
                doors.step(c, TICK_DT, |_| false);
            }
        }
    }

    pub fn aboard<'a>(&'a self, view: &View) -> Vec<Aboard<'a>> {
        let one = |(id, (model, doors)): (&EntityId, &'a (String, CabinDoors))| {
            Some(Aboard { id: *id, model, pose: view.pose(*id)?, vel: view.latest(*id)?.vel, doors })
        };
        self.all.iter().filter_map(one).collect()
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

    /// Those nobody is carrying.
    pub fn solid(&self, view: &View) -> Vec<(FrameId, Block)> {
        let one = |(id, size): (&EntityId, &DVec3)| {
            let pose = view.latest(*id).filter(|_| view.carrier(*id).is_none())?.pose;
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

    #[test]
    fn doors_open_at_once_on_arrival_and_slowly_after() {
        let mut b = Buildings::default();
        let hangars: Vec<_> = scene().iter().enumerate().filter(|(_, b)| b.name == "corrin_hangar").collect();
        let (i, second) = hangars[1];
        let id = EntityId(9);
        let door = |open| ToClient::Event(GameEvent::PointChanged { target: id, point: "door_main_1".into(), open });
        b.hear(&ToClient::Spawn { id, item: None, kind: EntityKind::Place { name: second.name.into() }, pose: second.pose });
        b.hear(&door(1.0));
        assert_eq!(b.doors.0[i].open("door_main_1"), 1.0);
        b.hear(&ToClient::Despawn { id: EntityId(1) });
        b.hear(&door(0.0));
        b.step();
        let now = b.doors.0[i].open("door_main_1");
        assert!(now > 0.9 && now < 1.0, "{now}");
        assert_eq!(b.doors.0[hangars[0].0].open("door_main_1"), 0.0);
    }
}
