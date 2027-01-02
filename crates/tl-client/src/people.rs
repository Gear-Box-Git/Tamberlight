//! Moves the drawn people. Each is measured from what they stand on, a ship or a piece of ground,
//! because their steps must match that floor and not the rest of the sky going past.

use crate::game::transform;
use crate::view::View;
use glam::{DQuat, DVec3};
use godot::prelude::*;
use std::collections::HashMap;
use tl_core::{EntityId, FrameId, Pose};
use tl_foot::PersonRig;
use tl_sim::taxi::{floor, riding};
use tl_world::body::VANTRY;

/// On open ground a person is measured from a point near them. It moves along when they are this
/// far from it, metres.
const NEAR: f64 = 256.0;

struct Drawn {
    floor: InstanceId,
    rig: InstanceId,
    from: Option<Pose>,
    /// The rover they sit in. Then that is what they are measured from, wherever it goes.
    on: Option<EntityId>,
    /// The tram or taxi that is the floor under them.
    car: Option<usize>,
}

#[derive(Default)]
pub struct People(HashMap<EntityId, Drawn>);

impl People {
    /// `rig` must be a child of a node that nothing else moves.
    pub fn add(&mut self, id: EntityId, rig: &Gd<PersonRig>) {
        if let Some(floor) = rig.get_parent() {
            self.0.insert(id, Drawn { floor: floor.instance_id(), rig: rig.instance_id(), from: None, on: None, car: None });
        }
    }

    pub fn remove(&mut self, id: EntityId) {
        self.0.remove(&id);
    }

    pub fn clear(&mut self) {
        self.0.clear();
    }

    /// What the person `id` is measured from.
    pub fn floor(&self, id: EntityId) -> Option<Pose> {
        self.0.get(&id)?.from
    }

    pub fn place(&mut self, view: &View) {
        self.0.retain(|id, d| d.place(*id, view));
    }
}

impl Drawn {
    /// False once the nodes are gone.
    fn place(&mut self, id: EntityId, view: &View) -> bool {
        let (Ok(mut floor), Ok(mut rig)) = (Gd::<Node3D>::try_from_instance_id(self.floor), Gd::<PersonRig>::try_from_instance_id(self.rig)) else {
            return false;
        };
        let (Some(pose), Some(steps)) = (view.pose(id), view.stepping(id)) else { return true };
        let on = view.mount(id);
        let car_at = |n| under_way(n, view);
        let old = self.car.map_or(self.from, |n| Some(car_at(n)));
        let car = (on.is_none() && pose.frame == FrameId::Body(VANTRY)).then(|| riding(view.cabs(), pose.pos, view.tram_time())).flatten().map(|c| c.0);
        let kept = self.from.filter(|_| self.on.is_none() && self.car.is_none());
        let from = on.and_then(|rover| view.pose(rover)).or_else(|| car.map(car_at)).unwrap_or_else(|| floor_for(kept, pose));
        let Some(at) = view.draw_pose(from) else { return true };
        floor.set_global_transform(transform(at));
        let back = from.rot.inverse();
        let mut rig = rig.bind_mut();
        let moved = |old: &Pose| if on.is_some() { self.on != on } else { *old != from };
        if let Some(old) = old.filter(moved).and_then(|old| view.seen_from(old, from.frame)) {
            rig.rebase(quat(back * old.rot), vec(back * (old.pos - from.pos)));
        }
        (self.from, self.on, self.car) = (Some(from), on, car);
        let at = transform((back * (pose.pos - from.pos), back * pose.rot));
        rig.set_holding(steps.holding);
        rig.set_motion(at.origin, at.basis, vec(back * steps.vel), steps.stance as i32, steps.look_yaw, steps.look_pitch);
        true
    }
}

/// A tram or a taxi of Vantry's, as something to stand on.
fn under_way(n: usize, view: &View) -> Pose {
    let at = floor(view.cabs(), n, view.tram_time());
    Pose { frame: FrameId::Body(VANTRY), pos: at.pos, rot: at.rot }
}

fn floor_for(last: Option<Pose>, person: Pose) -> Pose {
    let zero = Pose { frame: person.frame, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
    match (person.frame, last) {
        (FrameId::Interior(_) | FrameId::Beside(_), _) => zero,
        (_, Some(l)) if l.frame == person.frame && l.pos.distance(person.pos) < NEAR => l,
        _ => Pose { pos: person.pos.round(), ..zero },
    }
}

pub fn vec(v: DVec3) -> Vector3 {
    Vector3::new(v.x as f32, v.y as f32, v.z as f32)
}

pub fn quat(r: DQuat) -> Quaternion {
    Quaternion::new(r.x as f32, r.y as f32, r.z as f32, r.w as f32).normalized()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_floor_stays_put_while_someone_walks_and_changes_when_they_board() {
        let ground = |x: f64| Pose { frame: FrameId::Body(7), pos: DVec3::new(x, 1.0e5, 0.0), rot: DQuat::IDENTITY };
        let first = floor_for(None, ground(3.4));
        assert_eq!(floor_for(Some(first), ground(90.0)), first);
        assert!(floor_for(Some(first), ground(400.0)).pos.distance(ground(400.0).pos) < 1.0);
        let aboard = Pose { frame: FrameId::Interior(EntityId(4)), pos: DVec3::X, rot: DQuat::IDENTITY };
        assert_eq!(floor_for(Some(first), aboard).pos, DVec3::ZERO);
    }
}
