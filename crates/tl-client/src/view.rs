//! Turns snapshots into smooth positions near the camera. No Godot here, so it can be tested alone.

use glam::{DQuat, DVec3};
use std::collections::{HashMap, VecDeque};
use tl_core::msg::EntityState;
use tl_core::{EntityId, FrameId, Pose, Tick, TICK_DT};

/// Things are drawn this far in the past, so there is normally a newer snapshot to move towards.
pub const DELAY: f64 = 0.1;
/// Longest guess past the newest snapshot, seconds.
const MAX_GUESS: f64 = 0.25;
/// The drawing origin moves once the player is this far from it, metres.
const RECENTRE: f64 = 1024.0;
const KEEP: usize = 32;

/// Where bodies and stations are. The world crate supplies the real one.
pub trait Bodies {
    /// Pose in [`FrameId::System`] at a time in seconds.
    fn pose(&self, body: u16, time: f64) -> Pose;
}

pub struct NoBodies;
impl Bodies for NoBodies {
    fn pose(&self, _: u16, _: f64) -> Pose {
        Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }
    }
}

pub struct View {
    pub bodies: Box<dyn Bodies>,
    entities: HashMap<EntityId, VecDeque<(f64, EntityState)>>,
    clock: Option<f64>,
    origin: (FrameId, DVec3),
}

impl Default for View {
    fn default() -> Self {
        Self { bodies: Box::new(NoBodies), entities: HashMap::new(), clock: None, origin: (FrameId::System, DVec3::ZERO) }
    }
}

impl View {
    pub fn spawn(&mut self, state: EntityState, tick: Tick) {
        self.entities.insert(state.id, VecDeque::from([(secs(tick), state)]));
    }

    pub fn despawn(&mut self, id: EntityId) {
        self.entities.remove(&id);
    }

    /// Adds newer state for something already spawned. Late and repeated snapshots are ignored.
    pub fn update(&mut self, state: &EntityState, tick: Tick) -> bool {
        let Some(buf) = self.entities.get_mut(&state.id) else { return false };
        if buf.back().is_some_and(|(t, _)| *t >= secs(tick)) {
            return false;
        }
        if buf.len() == KEEP {
            buf.pop_front();
        }
        buf.push_back((secs(tick), state.clone()));
        true
    }

    /// Follows the server clock gently, so uneven arrival does not show as uneven movement.
    pub fn heard(&mut self, tick: Tick) {
        let server = secs(tick);
        self.clock = Some(match self.clock {
            Some(c) if (server - c).abs() < 0.5 => c + (server - c) * 0.05,
            _ => server,
        });
    }

    pub fn advance(&mut self, dt: f64) {
        if let Some(c) = &mut self.clock {
            *c += dt;
        }
    }

    /// The moment being drawn, in server seconds.
    pub fn now(&self) -> f64 {
        self.clock.unwrap_or(0.0) - DELAY
    }

    pub fn latest(&self, id: EntityId) -> Option<&EntityState> {
        self.entities.get(&id)?.back().map(|(_, s)| s)
    }

    /// Smoothed pose in whatever frame the thing is in.
    pub fn pose(&self, id: EntityId) -> Option<Pose> {
        let buf = self.entities.get(&id)?;
        let now = self.now();
        let after = buf.iter().position(|(t, _)| *t > now);
        let (t1, b) = match after {
            Some(0) => return Some(buf[0].1.pose),
            Some(i) => &buf[i],
            None => {
                let (t, s) = buf.back()?;
                let ahead = (now - t).clamp(0.0, MAX_GUESS);
                let turn = DQuat::from_scaled_axis(s.vel.angular * ahead);
                return Some(Pose { pos: s.pose.pos + s.vel.linear * ahead, rot: (turn * s.pose.rot).normalize(), ..s.pose });
            }
        };
        let (t0, a) = &buf[after? - 1];
        let step = t1 - t0;
        let k = (now - t0) / step;
        if a.pose.frame != b.pose.frame {
            // Boarding or leaving something: slide between the two places as seen in the new frame.
            let from = self.resolve(a.pose, b.pose.frame, 0)?;
            return Some(Pose { pos: from.pos.lerp(b.pose.pos, k), rot: from.rot.slerp(b.pose.rot, k), ..b.pose });
        }
        let (k2, k3) = (k * k, k * k * k);
        let pos = a.pose.pos * (2.0 * k3 - 3.0 * k2 + 1.0)
            + a.vel.linear * step * (k3 - 2.0 * k2 + k)
            + b.pose.pos * (3.0 * k2 - 2.0 * k3)
            + b.vel.linear * step * (k3 - k2);
        Some(Pose { frame: b.pose.frame, pos, rot: a.pose.rot.slerp(b.pose.rot, k) })
    }

    /// Steps out of ships until the pose is measured from a body or the star.
    fn outside(&self, mut pose: Pose, depth: u8) -> Option<Pose> {
        let mut left = 8u8.checked_sub(depth)?;
        while let FrameId::Interior(ship) = pose.frame {
            left = left.checked_sub(1)?;
            pose = pose.out_of(&self.pose(ship)?);
        }
        Some(pose)
    }

    fn system(&self, pose: Pose) -> Pose {
        match pose.frame {
            FrameId::Body(b) => pose.out_of(&self.bodies.pose(b, self.now())),
            _ => pose,
        }
    }

    fn resolve(&self, pose: Pose, frame: FrameId, depth: u8) -> Option<Pose> {
        if pose.frame == frame {
            return Some(pose);
        }
        let out = self.outside(pose, depth)?;
        if out.frame == frame {
            return Some(out);
        }
        let sys = self.system(out);
        match frame {
            FrameId::System => Some(sys),
            FrameId::Body(b) => Some(sys.into_frame(&self.bodies.pose(b, self.now()), frame)),
            FrameId::Interior(ship) => {
                let parent = self.system(self.outside(self.pose(ship)?, depth + 1)?);
                Some(sys.into_frame(&parent, frame))
            }
        }
    }

    /// Call once per drawn frame. Returns true if the origin moved, which shifts every drawn position.
    pub fn centre_on(&mut self, id: EntityId) -> bool {
        let Some(at) = self.pose(id).and_then(|p| self.outside(p, 0)) else { return false };
        let moved = at.frame != self.origin.0 || at.pos.distance(self.origin.1) > RECENTRE;
        if moved {
            self.origin = (at.frame, at.pos);
        }
        moved
    }

    pub fn origin(&self) -> (FrameId, DVec3) {
        self.origin
    }

    /// Position and rotation to draw at: small numbers, measured from the origin.
    pub fn drawn(&self, id: EntityId) -> Option<(DVec3, DQuat)> {
        self.draw_pose(self.pose(id)?)
    }

    pub fn draw_pose(&self, pose: Pose) -> Option<(DVec3, DQuat)> {
        let p = self.resolve(pose, self.origin.0, 0)?;
        Some((p.pos - self.origin.1, p.rot))
    }
}

fn secs(t: Tick) -> f64 {
    t.0 as f64 * TICK_DT
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::link::{Demo, Incoming, Link};
    use tl_core::msg::ToClient;
    use tl_core::Velocity;

    fn state(id: u64, frame: FrameId, pos: DVec3, vel: DVec3) -> EntityState {
        EntityState {
            id: EntityId(id),
            pose: Pose { frame, pos, rot: DQuat::IDENTITY },
            vel: Velocity { linear: vel, angular: DVec3::ZERO },
            ship: None,
            person: None,
        }
    }

    #[test]
    fn demo_box_moves_smoothly() {
        let (mut view, mut link) = (View::default(), Demo::default());
        let mut last: Option<DVec3> = None;
        for frame in 0..600 {
            let dt = if frame % 3 == 0 { 0.022 } else { 0.0135 };
            view.advance(dt);
            for m in link.poll(dt) {
                match m {
                    Incoming::Message(ToClient::Spawn { id, pose, .. }) => {
                        view.spawn(EntityState { id, pose, vel: Velocity::default(), ship: None, person: None }, Tick(0))
                    }
                    Incoming::Snapshot(s) => {
                        view.heard(s.tick);
                        s.entities.iter().for_each(|e| _ = view.update(e, s.tick));
                    }
                    _ => {}
                }
            }
            let p = view.pose(EntityId(1)).unwrap().pos;
            // Fastest point of the path is about 40 m/s; allow for clock corrections.
            if let Some(l) = last.filter(|_| frame > 30) {
                assert!(p.distance(l) < 40.0 * dt * 1.5, "jumped {} m in {dt} s at frame {frame}", p.distance(l));
            }
            last = Some(p);
        }
    }

    #[test]
    fn drawn_numbers_stay_small_far_from_the_star() {
        let mut v = View::default();
        let far = DVec3::new(9.0e10, 1.0e9, -4.0e10);
        v.spawn(state(1, FrameId::System, far, DVec3::ZERO), Tick(0));
        v.spawn(state(2, FrameId::Interior(EntityId(1)), DVec3::new(0.25, 1.0, -3.0), DVec3::ZERO), Tick(0));
        assert!(v.centre_on(EntityId(2)));
        let ship = v.drawn(EntityId(1)).unwrap().0;
        let you = v.drawn(EntityId(2)).unwrap().0;
        assert!(ship.length() < 10.0);
        assert!((you - ship - DVec3::new(0.25, 1.0, -3.0)).length() < 1e-4);
        assert!(!v.centre_on(EntityId(2)));
    }

    #[test]
    fn stepping_out_of_a_ship_does_not_jump() {
        let mut v = View::default();
        let ship = DVec3::new(500.0, 0.0, 0.0);
        v.spawn(state(1, FrameId::System, ship, DVec3::ZERO), Tick(0));
        v.spawn(state(2, FrameId::Interior(EntityId(1)), DVec3::X, DVec3::ZERO), Tick(0));
        v.update(&state(2, FrameId::System, ship + DVec3::X * 1.1, DVec3::ZERO), Tick(2));
        for i in 0..=10 {
            v.clock = Some(DELAY + i as f64 * 0.1 * 2.0 * TICK_DT);
            let at = v.drawn(EntityId(2)).unwrap().0;
            assert!((at - ship - DVec3::X).length() < 0.11, "{at}");
        }
    }

    #[test]
    fn a_ship_inside_itself_is_refused_not_looped() {
        let mut v = View::default();
        v.spawn(state(1, FrameId::Interior(EntityId(1)), DVec3::X, DVec3::ZERO), Tick(0));
        assert!(!v.centre_on(EntityId(1)));
        assert!(v.drawn(EntityId(1)).is_none());
    }

    #[test]
    fn old_snapshots_are_ignored() {
        let mut v = View::default();
        v.spawn(state(1, FrameId::System, DVec3::ZERO, DVec3::ZERO), Tick(10));
        assert!(!v.update(&state(1, FrameId::System, DVec3::X, DVec3::ZERO), Tick(9)));
        assert!(!v.update(&state(9, FrameId::System, DVec3::X, DVec3::ZERO), Tick(99)));
    }
}
