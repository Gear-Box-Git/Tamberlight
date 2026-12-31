//! Drawing everyone else smoothly from snapshots that arrive 15 times a second, or less.

use glam::DVec3;
use std::collections::{HashMap, VecDeque};
use tl_core::{
    msg::{EntityState, Snapshot},
    EntityId, Tick, TICK_DT, TICK_HZ,
};

#[derive(Default)]
pub struct RemoteView {
    seen: HashMap<EntityId, VecDeque<(Tick, EntityState)>>,
}

/// An entity as it should be drawn now.
#[derive(Clone, Debug, PartialEq)]
pub struct Sample {
    pub state: EntityState,
    /// Nothing has been heard for a while, so this is a guess that has stopped moving.
    pub stale: bool,
}

const KEEP: usize = 24;
/// Keep moving in a straight line for this long when snapshots stop.
const COAST: f64 = 0.25 * TICK_HZ as f64;

impl RemoteView {
    pub fn push(&mut self, snap: &Snapshot) {
        for e in &snap.entities {
            let list = self.seen.entry(e.id).or_default();
            let at = list.partition_point(|(t, _)| *t < snap.tick);
            if list.get(at).is_some_and(|(t, _)| *t == snap.tick) {
                continue;
            }
            list.insert(at, (snap.tick, e.clone()));
            if list.len() > KEEP {
                list.pop_front();
            }
        }
    }

    /// Call on `Despawn`, and `clear` when a connection comes back.
    pub fn forget(&mut self, id: EntityId) {
        self.seen.remove(&id);
    }
    pub fn clear(&mut self) {
        self.seen.clear();
    }

    /// `time` comes from [`crate::ViewClock::advance`].
    pub fn sample(&self, id: EntityId, time: f64) -> Option<Sample> {
        let list = self.seen.get(&id)?;
        let next = list.partition_point(|(t, _)| t.0 as f64 <= time);
        let Some((t0, a)) = next.checked_sub(1).and_then(|i| list.get(i)) else {
            return list.front().map(|(_, s)| Sample { state: s.clone(), stale: false });
        };
        let mut state = a.clone();
        let since = time - t0.0 as f64;
        match list.get(next) {
            Some((t1, b)) if b.pose.frame == a.pose.frame => {
                let span = (t1.0 - t0.0) as f64;
                let k = since / span;
                state.pose.pos = curve(a, b, k, span * TICK_DT);
                state.pose.rot = a.pose.rot.slerp(b.pose.rot, k).normalize();
                state.vel.linear = a.vel.linear.lerp(b.vel.linear, k);
                state.vel.angular = a.vel.angular.lerp(b.vel.angular, k);
                Some(Sample { state, stale: false })
            }
            // Stepping between frames, such as walking off a ramp: hold until the new frame's
            // first state is due. A straight line between two frames would mean nothing.
            Some(_) => Some(Sample { state, stale: false }),
            None => {
                let coast = since.min(COAST) * TICK_DT;
                state.pose.pos += a.vel.linear * coast;
                state.pose.rot = (glam::DQuat::from_scaled_axis(a.vel.angular * coast) * a.pose.rot).normalize();
                Some(Sample { state, stale: since > COAST })
            }
        }
    }
}

/// Passes through both positions at both velocities, unless the velocities do not fit the
/// distance (a bump, a teleport), where a straight line looks better.
fn curve(a: &EntityState, b: &EntityState, k: f64, secs: f64) -> DVec3 {
    let gap = b.pose.pos - a.pose.pos;
    let (va, vb) = (a.vel.linear * secs, b.vel.linear * secs);
    let odd = (gap - (va + vb) * 0.5).length();
    if odd > 0.05 + 0.25 * gap.length() {
        return a.pose.pos + gap * k;
    }
    let (k2, k3) = (k * k, k * k * k);
    a.pose.pos + va * (k3 - 2.0 * k2 + k) + gap * (3.0 * k2 - 2.0 * k3) + vb * (k3 - k2)
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::DQuat;
    use tl_core::{FrameId, Pose, Velocity};

    fn at(tick: u64, frame: FrameId, x: f64, v: f64) -> Snapshot {
        Snapshot {
            tick: Tick(tick),
            acked_input: Tick(0),
            own_ship: None,
            own_person: None,
            entities: vec![EntityState {
                id: EntityId(1),
                pose: Pose { frame, pos: DVec3::X * x, rot: DQuat::IDENTITY },
                vel: Velocity { linear: DVec3::X * v, angular: DVec3::ZERO },
                ship: None,
                person: None,
            }],
        }
    }

    #[test]
    fn steady_motion_is_drawn_steadily_even_out_of_order() {
        let mut view = RemoteView::default();
        for t in [2u64, 0, 6, 4, 4, 8] {
            view.push(&at(t, FrameId::System, t as f64, 30.0));
        }
        for i in 0..80 {
            let time = i as f64 / 10.0;
            let s = view.sample(EntityId(1), time).unwrap();
            assert!((s.state.pose.pos.x - time).abs() < 1e-9, "{time}");
        }
        // Coasts for a quarter second, then stops and says so.
        assert!((view.sample(EntityId(1), 12.0).unwrap().state.pose.pos.x - 12.0).abs() < 1e-9);
        let lost = view.sample(EntityId(1), 100.0).unwrap();
        assert!(lost.stale && (lost.state.pose.pos.x - 15.5).abs() < 1e-9);
    }

    #[test]
    fn changing_frame_never_blends() {
        let mut view = RemoteView::default();
        view.push(&at(0, FrameId::System, 1.0e9, 0.0));
        view.push(&at(2, FrameId::Interior(EntityId(9)), 1.0, 0.0));
        assert_eq!(view.sample(EntityId(1), 1.9).unwrap().state.pose.pos.x, 1.0e9);
        assert_eq!(view.sample(EntityId(1), 2.0).unwrap().state.pose.pos.x, 1.0);
    }
}
