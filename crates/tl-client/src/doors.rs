//! Which doors and lifts are open, so that a predicted ship stops at the shut ones.

use std::collections::HashMap;
use tl_core::msg::{EntityKind, GameEvent, ToClient};
use tl_core::{EntityId, Pose, TICK_DT};
use tl_sim::{scene, AllDoors};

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
