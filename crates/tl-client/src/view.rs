//! Turns snapshots into smooth positions near the camera. No Godot here, so it can be tested alone.

use glam::{DQuat, DVec3};
use std::collections::{HashMap, VecDeque};
use tl_core::msg::EntityState;
use tl_core::person::Stance;
use std::f32::consts::{PI, TAU};
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_net::ViewClock;
use tl_sim::taxi::{floor, riding, Cabs};
use tl_world::{
    body::VANTRY,
    data::{Body, Kind},
    Environment, World,
};

/// Longest guess past the newest snapshot, seconds.
const MAX_GUESS: f64 = 0.25;
/// In a crowd, far things are sent only about once a second. While the server is still heard from,
/// a thing keeps going for this many times its usual wait, up to the longest.
const WAITS: f64 = 1.5;
const LONGEST: f64 = 2.0;
/// Seconds in which most of a wrong guess is eased away.
const EASE: f64 = 0.2;
/// Further than any engine could have taken it: a crossing, which is shown as a jump, metres.
const CROSSED: f64 = 100_000.0;
/// Ships in one long burn are no further apart than this, metres.
const SHELL: f64 = 10_000.0;
/// The drawing origin moves once the player is this far from it, metres.
const RECENTRE: f64 = 1024.0;
const KEEP: usize = 32;
/// Where a carried crate is, from its carrier's feet. The server puts it in the same place.
pub const IN_HANDS: DVec3 = DVec3::new(0.0, 0.9, -0.55);

/// How a person moves over the floor they are on, for drawing their steps.
#[derive(Clone, Copy, Debug, Default)]
pub struct Stepping {
    pub holding: bool,
    pub vel: DVec3,
    pub stance: Stance,
    pub look_yaw: f32,
    pub look_pitch: f32,
}

pub struct View {
    world: World,
    entities: HashMap<EntityId, VecDeque<(f64, EntityState)>>,
    /// Drawn here instead of where snapshots say: what this player controls.
    predicted: HashMap<EntityId, Pose>,
    /// Who sits in which rover, and where on it their feet are.
    riding: HashMap<EntityId, (EntityId, DVec3)>,
    /// The same for the way the player's own person walks.
    own_steps: Option<(EntityId, Stepping)>,
    clock: ViewClock,
    /// The moment being drawn, in server seconds.
    now: f64,
    trams: Option<(f64, Cabs)>,
    newest: Tick,
    origin: (FrameId, DVec3),
    /// How far off a long guess turned out to be, and when that was found.
    off: HashMap<EntityId, (FrameId, DVec3, f64)>,
    /// The ship this player flies, while it is in a long burn.
    burning: Option<EntityId>,
}

impl Default for View {
    fn default() -> Self {
        Self { world: World::current(), entities: HashMap::new(), predicted: HashMap::new(), riding: HashMap::new(), own_steps: None, clock: ViewClock::default(), now: 0.0, trams: None, newest: Tick(0), origin: (FrameId::System, DVec3::ZERO), off: HashMap::new(), burning: None }
    }
}

impl View {
    /// How fast one moves as seen from the other, m/s. Nothing if they are measured from different things.
    pub fn drift(&self, from: EntityId, of: EntityId) -> DVec3 {
        match (self.latest(from), self.latest(of)) {
            (Some(a), Some(b)) if a.pose.frame == b.pose.frame => b.vel.linear - a.vel.linear,
            _ => DVec3::ZERO,
        }
    }

    pub fn spawn(&mut self, state: EntityState, tick: Tick) {
        self.entities.insert(state.id, VecDeque::from([(secs(tick), state)]));
    }

    fn body(&self, id: i64) -> Option<&Body> {
        self.world.body(u16::try_from(id).ok()?)
    }
    pub fn is_outpost(&self, body: i64) -> bool {
        self.body(body).is_some_and(|b| b.scene.is_some())
    }
    pub fn is_on_ground(&self, body: i64) -> bool {
        self.body(body).is_some_and(|b| b.kind == Kind::Site)
    }

    pub fn despawn(&mut self, id: EntityId) {
        self.entities.remove(&id);
        self.predicted.remove(&id);
        self.off.remove(&id);
    }

    /// Adds newer state for something already spawned. Late and repeated snapshots are ignored.
    pub fn update(&mut self, state: &EntityState, tick: Tick) -> bool {
        let Some(buf) = self.entities.get(&state.id) else { return false };
        if buf.back().is_some_and(|(t, _)| *t >= secs(tick)) {
            return false;
        }
        let guessing = buf.back().is_some_and(|(t, _)| self.now - t > MAX_GUESS);
        let drawn = if guessing { self.eased(state.id) } else { None };
        let Some(buf) = self.entities.get_mut(&state.id) else { return false };
        if buf.len() == KEEP {
            buf.pop_front();
        }
        buf.push_back((secs(tick), state.clone()));
        if let (Some(was), Some(is)) = (drawn, self.smoothed(state.id)) {
            if was.frame == is.frame && was.pos.distance(is.pos) < CROSSED {
                self.off.insert(state.id, (is.frame, was.pos - is.pos, self.now));
            }
        }
        true
    }

    pub fn heard(&mut self, tick: Tick) {
        self.clock.received(tick);
        self.newest = self.newest.max(tick);
    }

    /// The latest tick heard of.
    pub fn newest(&self) -> Tick {
        self.newest
    }

    pub fn advance(&mut self, dt: f64) {
        if let Some(tick) = self.clock.advance(dt) {
            self.now = tick * TICK_DT;
        }
    }

    pub fn now(&self) -> f64 {
        self.now
    }

    pub fn ids(&self) -> Vec<EntityId> {
        self.entities.keys().copied().collect()
    }

    /// Draws `id` at `pose` until told otherwise. `None` goes back to snapshots.
    pub fn predict(&mut self, id: EntityId, pose: Option<Pose>) {
        match pose {
            Some(p) => self.predicted.insert(id, p),
            None => self.predicted.remove(&id),
        };
    }

    /// Says that the player's own ship is in a long burn, or none is.
    pub fn in_burn(&mut self, ship: Option<EntityId>) {
        self.burning = ship;
    }

    /// A ship in the same shell as the player's own. It is drawn where it was beside ours when the server last
    /// told of both: at that speed the time between what we foresee and what we hear of is thousands of kilometres.
    fn in_shell(&self, id: EntityId) -> Option<Pose> {
        let own = self.burning.filter(|own| *own != id)?;
        let here = self.predicted.get(&own)?;
        let (ours, theirs) = (self.entities.get(&own)?, self.entities.get(&id)?);
        let (at, them) = theirs.iter().rev().find(|(t, _)| ours.iter().any(|(o, _)| o == t))?;
        let (_, us) = ours.iter().find(|(t, _)| t == at)?;
        them.ship?;
        let apart = them.vel.linear.distance(us.vel.linear);
        let beside = us.pose.frame == them.pose.frame && us.pose.frame == here.frame && us.pose.pos.distance(them.pose.pos) < SHELL && apart < 50.0 + us.vel.linear.length() * 0.01;
        beside.then(|| Pose { pos: here.pos + them.pose.pos - us.pose.pos, ..them.pose })
    }

    /// Like `predict`, for a person.
    pub fn predict_person(&mut self, id: EntityId, person: Option<(Pose, Stepping)>) {
        self.predict(id, person.map(|p| p.0));
        self.own_steps = person.map(|p| (id, p.1));
    }

    /// Who sits in a rover now, and where on it. They go where it is drawn.
    pub fn ride(&mut self, all: HashMap<EntityId, (EntityId, DVec3)>) {
        self.riding = all;
    }

    /// The rover someone sits in.
    pub fn mount(&self, who: EntityId) -> Option<EntityId> {
        self.riding.get(&who).map(|r| r.0)
    }

    /// Who carries this. People can't be carried, so this never goes round in a circle.
    pub fn carrier(&self, id: EntityId) -> Option<EntityId> {
        let holds = |s: &EntityState| s.person.is_some_and(|p| p.carrying == Some(id));
        self.latest(id).filter(|s| s.person.is_none() && s.ship.is_none())?;
        self.entities.iter().find(|(_, b)| b.back().is_some_and(|(_, s)| holds(s))).map(|(who, _)| *who)
    }

    pub fn stepping(&self, id: EntityId) -> Option<Stepping> {
        if let Some((_, own)) = self.own_steps.filter(|(who, _)| *who == id) {
            return Some(own);
        }
        // At the moment that is drawn. The newest is a tenth of a second ahead of it, and legs would land from a jump,
        // or sit down, while the body is still in the air or on its way.
        let buf = self.entities.get(&id)?;
        let next = buf.iter().position(|(t, _)| *t > self.now).unwrap_or(buf.len());
        let (t0, a) = &buf[next.saturating_sub(1)];
        let p = a.person.unwrap_or_default();
        let now = Stepping { vel: a.vel.linear, stance: p.stance, look_yaw: p.look_yaw, look_pitch: p.look_pitch, holding: p.holding };
        let Some((t1, b)) = buf.get(next).filter(|(_, b)| next > 0 && b.pose.frame == a.pose.frame) else { return Some(now) };
        let k = (self.now - t0) / (t1 - t0);
        let to = b.person.unwrap_or_default();
        let round = (to.look_yaw - p.look_yaw + PI).rem_euclid(TAU) - PI;
        Some(Stepping {
            vel: a.vel.linear.lerp(b.vel.linear, k),
            look_yaw: p.look_yaw + round * k as f32,
            look_pitch: p.look_pitch + (to.look_pitch - p.look_pitch) * k as f32,
            ..now
        })
    }

    /// How fast something goes and turns at the moment that is drawn.
    pub fn motion(&self, id: EntityId) -> Option<Velocity> {
        let buf = self.entities.get(&id)?;
        let next = buf.iter().position(|(t, _)| *t > self.now).unwrap_or(buf.len());
        let (t0, a) = &buf[next.saturating_sub(1)];
        let Some((t1, b)) = buf.get(next).filter(|(_, b)| next > 0 && b.pose.frame == a.pose.frame) else { return Some(a.vel) };
        let k = (self.now - t0) / (t1 - t0);
        Some(Velocity { linear: a.vel.linear.lerp(b.vel.linear, k), angular: a.vel.angular.lerp(b.vel.angular, k) })
    }

    pub fn latest(&self, id: EntityId) -> Option<&EntityState> {
        self.entities.get(&id)?.back().map(|(_, s)| s)
    }

    /// Smoothed pose in whatever frame the thing is in.
    pub fn pose(&self, id: EntityId) -> Option<Pose> {
        if let Some((at, p)) = self.riding.get(&id).and_then(|(rover, at)| Some((*at, self.pose(*rover)?))) {
            return Some(Pose { pos: p.pos + p.rot * at, ..p });
        }
        if let Some(p) = self.predicted.get(&id) {
            return Some(*p);
        }
        if let Some(p) = self.in_shell(id) {
            return Some(p);
        }
        if let Some(who) = self.carrier(id) {
            let p = self.pose(who)?;
            return Some(Pose { pos: p.pos + p.rot * IN_HANDS, ..p });
        }
        self.eased(id)
    }

    fn eased(&self, id: EntityId) -> Option<Pose> {
        let mut pose = self.smoothed(id)?;
        if let Some((_, off, since)) = self.off.get(&id).filter(|o| o.0 == pose.frame) {
            pose.pos += *off * (-(self.now - since).max(0.0) / EASE).exp();
        }
        Some(pose)
    }

    /// How long to go on guessing where something is.
    fn patience(&self, buf: &VecDeque<(f64, EntityState)>) -> f64 {
        let quiet = self.now - secs(self.newest) > MAX_GUESS;
        let n = buf.len();
        if quiet || n < 2 {
            return MAX_GUESS;
        }
        ((buf[n - 1].0 - buf[n - 2].0) * WAITS).clamp(MAX_GUESS, LONGEST)
    }

    /// When the trams and taxis are drawn: as far on as the player's own steps, so that they stand still in a car.
    pub fn tram_time(&self) -> f64 {
        self.trams.as_ref().map_or(self.now, |t| t.0)
    }
    pub fn set_trams(&mut self, seconds: f64, cabs: Cabs) {
        self.trams = Some((seconds, cabs));
    }
    pub fn cabs(&self) -> &Cabs {
        static NONE: std::sync::LazyLock<Cabs> = std::sync::LazyLock::new(Cabs::default);
        self.trams.as_ref().map_or(&NONE, |t| &t.1)
    }

    fn smoothed(&self, id: EntityId) -> Option<Pose> {
        self.in_a_tram(id).or_else(|| self.slid(id))
    }

    /// Someone in a tram or a taxi goes with it as it is drawn, and is eased only in how they walk about in it.
    fn in_a_tram(&self, id: EntityId) -> Option<Pose> {
        let buf = self.entities.get(&id)?;
        if buf.back()?.1.person.is_none() || buf.back()?.1.pose.frame != FrameId::Body(VANTRY) {
            return None;
        }
        let i = buf.iter().position(|(t, _)| *t > self.now).unwrap_or(buf.len() - 1);
        let (t1, b) = &buf[i];
        let (t0, a) = &buf[i.saturating_sub(1)];
        let (n, now) = riding(self.cabs(), b.pose.pos, *t1)?;
        let (m, then) = riding(self.cabs(), a.pose.pos, *t0)?;
        if n != m || a.pose.frame != b.pose.frame {
            return None;
        }
        let k = if t1 > t0 { ((self.now - t0) / (t1 - t0)).clamp(0.0, 1.0) } else { 1.0 };
        let pos = then.local(a.pose.pos).lerp(now.local(b.pose.pos), k);
        let rot = (then.rot.inverse() * a.pose.rot).slerp(now.rot.inverse() * b.pose.rot, k);
        let car = floor(self.cabs(), n, self.tram_time());
        Some(Pose { pos: car.pos + car.rot * pos, rot: (car.rot * rot).normalize(), ..b.pose })
    }

    fn slid(&self, id: EntityId) -> Option<Pose> {
        let buf = self.entities.get(&id)?;
        let now = self.now;
        let after = buf.iter().position(|(t, _)| *t > now);
        let (t1, b) = match after {
            Some(0) => return Some(buf[0].1.pose),
            Some(i) => &buf[i],
            None => {
                let (t, s) = buf.back()?;
                let ahead = (now - t).clamp(0.0, self.patience(buf));
                let turn = DQuat::from_scaled_axis(s.vel.angular * ahead);
                return Some(Pose { pos: s.pose.pos + s.vel.linear * ahead, rot: (turn * s.pose.rot).normalize(), ..s.pose });
            }
        };
        let (t0, a) = &buf[after? - 1];
        let step = t1 - t0;
        let k = (now - t0) / step;
        let from = if a.pose.frame == b.pose.frame { a.pose } else { self.resolve(a.pose, b.pose.frame, 0)? };
        if from.pos.distance(b.pose.pos) > CROSSED + 2.0 * step * (a.vel.linear.length() + b.vel.linear.length()) {
            return Some(a.pose);
        }
        if a.pose.frame != b.pose.frame {
            // Boarding or leaving something: slide between the two places as seen in the new frame.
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
    pub fn outside(&self, mut pose: Pose, depth: u8) -> Option<Pose> {
        let mut left = 8u8.checked_sub(depth)?;
        while let FrameId::Interior(ship) | FrameId::Beside(ship) = pose.frame {
            left = left.checked_sub(1)?;
            pose = pose.out_of(&self.pose(ship)?);
        }
        Some(pose)
    }

    fn system(&self, pose: Pose) -> Pose {
        match pose.frame {
            FrameId::Body(b) => pose.out_of(&self.world.body_pose_at(b, self.now)),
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
            FrameId::Body(b) => Some(sys.into_frame(&self.world.body_pose_at(b, self.now), frame)),
            FrameId::Interior(ship) | FrameId::Beside(ship) => {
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

    /// The air at a place, and how high it is above the ground of the nearest moon.
    pub fn surroundings(&self, pose: Pose) -> Option<(tl_world::Env, Option<f64>)> {
        let tick = Tick((self.now / TICK_DT) as u64);
        let out = self.outside(pose, 0)?;
        let env = self.world.sample(&out, tick);
        let height = self.world.nearest_body(self.system(out).pos, tick).and_then(|id| {
            let at = self.resolve(out, FrameId::Body(id), 0)?.pos;
            let body = self.world.body(id)?;
            Some(at.length() - body.radius - self.world.height(id, at.normalize_or(DVec3::Y)))
        });
        Some((env, height))
    }

    pub fn world(&self) -> &World {
        &self.world
    }

    pub fn bodies(&self) -> &[Body] {
        self.world.bodies()
    }

    pub fn name(&self, body: u16) -> Option<&str> {
        self.world.body(body).map(|b| b.name.as_str())
    }

    /// A pose measured from somewhere else, now.
    pub fn seen_from(&self, pose: Pose, frame: FrameId) -> Option<Pose> {
        self.resolve(pose, frame, 0)
    }

    /// The moon or giant whose pull or air reaches this far.
    pub fn pulled_by(&self, pose: Pose) -> Option<u16> {
        self.world.nearest_body(self.seen_from(pose, FrameId::System)?.pos, Tick((self.now / TICK_DT) as u64))
    }

    /// `corrin` finds Corrin Ring, and `12` the outpost with that number. A station goes before an outpost
    /// that shares its first word, as Harrow refinery and Harrow pithead do.
    pub fn body_named(&self, place: &str) -> Option<u16> {
        if let Ok(id) = place.parse() {
            return self.world.body(id).map(|b| b.id);
        }
        let named = |b: &&Body| crate::nav::map_id(&b.name) == place;
        self.world.bodies().iter().filter(named).min_by_key(|b| b.kind == Kind::Site).map(|b| b.id)
    }

    /// The way to a place on the far side of a moon, and how far along the ground: towards it over the horizon.
    /// Nothing when it is in plain sight. Both are where to draw.
    pub fn over_the_horizon(&self, from: Pose, to: Pose) -> Option<(DVec3, f64)> {
        let moon = self.pulled_by(to)?;
        let ground = self.world.body(moon).filter(|b| b.kind == Kind::Moon)?.radius;
        let frame = FrameId::Body(moon);
        let (a, b) = (self.seen_from(from, frame)?, self.seen_from(to, frame)?.pos);
        let line = b - a.pos;
        let nearest = a.pos + line * (-a.pos.dot(line) / line.length_squared().max(1.0)).clamp(0.0, 1.0);
        // From another world the whole moon is one point, and hills are not the horizon.
        if b.length() > ground * 1.2 || a.pos.length() > ground * 3.0 || nearest.length() > ground * 0.99 {
            return None;
        }
        let up = a.pos.normalize();
        let along = (b - up * b.dot(up)).try_normalize().unwrap_or_else(|| up.any_orthonormal_vector());
        let (at, _) = self.draw_pose(Pose { pos: a.pos + along * 10_000.0, ..a })?;
        Some((at, a.pos.angle_between(b) * ground + (a.pos.length() - ground).max(0.0)))
    }

    pub fn body_origin(body: u16) -> Pose {
        Pose { frame: FrameId::Body(body), pos: DVec3::ZERO, rot: DQuat::IDENTITY }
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
    /// Someone walks up and down a moving car and hears of someone else in it, a little late.
    #[test]
    fn whoever_rides_along_is_drawn_in_the_car_as_it_is_drawn() {
        let mut v = View::default();
        let id = EntityId(9);
        let walk = |t: f64| (-1.0 + (t - 50.0) * 0.5, 0.3);
        let at = |tick: u64| {
            let (x, z) = walk(tick as f64 * TICK_DT);
            let car = line().car(0, Tick(tick));
            let pose = Pose { frame: FrameId::Body(VANTRY), pos: car.floor(x, z), rot: car.rot };
            EntityState { id, pose, vel: Default::default(), ship: None, person: Some(Default::default()) }
        };
        v.spawn(at(1500), Tick(1500));
        for tick in (1502..1560).step_by(2) {
            v.update(&at(tick), Tick(tick));
        }
        for step in 0..100 {
            v.now = (1502.0 + step as f64 * 0.5) * TICK_DT;
            v.set_trams(v.now + 0.2, Cabs::default());
            let (car, (x, z)) = (line().car_at(0, v.now + 0.2), walk(v.now));
            let drawn = v.pose(id).unwrap();
            assert!(drawn.pos.distance(car.floor(x, z)) < 0.01, "{:?} in the car at step {step}", car.local(drawn.pos));
            assert!(drawn.rot.angle_between(car.rot) < 0.001);
        }
    }

    #[test]
    fn a_ship_that_crosses_is_at_one_end_or_the_other() {
        let mut v = View::default();
        let id = EntityId(9);
        let at = |frame, pos| EntityState { id, pose: Pose { frame, pos, rot: DQuat::IDENTITY }, vel: Default::default(), ship: None, person: None };
        let here = DVec3::X * 4.0e8;
        for (frame, there) in [(FrameId::System, DVec3::Z * 9.0e8), (FrameId::Body(tl_world::body::ORU), DVec3::Y * 900_000.0)] {
            v.spawn(at(FrameId::System, here), Tick(100));
            v.update(&at(frame, there), Tick(102));
            for tick in [100.2, 101.0, 101.8] {
                v.now = tick * TICK_DT;
                assert_eq!(v.pose(id).unwrap().pos, here, "{tick}");
            }
            v.now = 102.0 * TICK_DT;
            assert_eq!(v.pose(id).unwrap().pos, there);
        }
    }

    #[test]
    fn standing_at_vantry_has_air_and_ground() {
        let v = View::default();
        let pose = Pose { frame: FrameId::Body(tl_world::body::VANTRY), pos: DVec3::Y * 100.0, rot: DQuat::IDENTITY };
        let (env, height) = v.surroundings(pose).unwrap();
        assert!(env.air_density > 0.1 && env.gravity.y < -0.5, "{env:?}");
        assert!((50.0..500.0).contains(&height.unwrap()), "{height:?}");
    }

    use tl_sim::tram::line;
    use super::*;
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
    fn uneven_frames_do_not_show_as_uneven_movement() {
        let mut view = View::default();
        let path = |t: f64| DVec3::X * 200.0 * (t * 0.2).sin();
        let at = |tick: u64| state(1, FrameId::System, path(tick as f64 * TICK_DT), DVec3::X * 40.0 * (tick as f64 * TICK_DT * 0.2).cos());
        view.heard(Tick(0));
        view.spawn(at(0), Tick(0));
        let (mut time, mut tick) = (0.0, 0);
        let mut last: Option<DVec3> = None;
        for frame in 0..600 {
            let dt = if frame % 3 == 0 { 0.022 } else { 0.0135 };
            time += dt;
            view.advance(dt);
            while (tick + 2) as f64 * TICK_DT <= time {
                tick += 2;
                view.heard(Tick(tick));
                view.update(&at(tick), Tick(tick));
            }
            let p = view.pose(EntityId(1)).unwrap().pos;
            // Fastest point of the path is 40 m/s; allow for clock corrections.
            if let Some(l) = last.filter(|_| frame > 30) {
                assert!(p.distance(l) < 40.0 * dt * 1.5, "jumped {} m in {dt} s at frame {frame}", p.distance(l));
            }
            last = Some(p);
        }
    }

    /// Sent once a second, as far ships in a crowd are, while the server is heard 15 times a second.
    /// Both at a thousandth of the speed of light: a friend's ship stays beside ours however far ahead ours is drawn.
    #[test]
    fn a_ship_in_the_same_burn_is_drawn_beside_ours() {
        let mut view = View::default();
        let fast = DVec3::X * 3.0e5;
        let ship = |id, pos, vel| EntityState { ship: Some(Default::default()), ..state(id, FrameId::System, pos, vel) };
        let off = DVec3::new(0.0, 300.0, 40.0);
        view.spawn(ship(1, DVec3::ZERO, fast), Tick(10));
        view.spawn(ship(2, off, fast), Tick(10));
        view.spawn(ship(3, off * 2.0, DVec3::ZERO), Tick(10));
        view.now = 10.0 * TICK_DT;
        let ahead = Pose { frame: FrameId::System, pos: fast * 0.2, rot: DQuat::IDENTITY };
        view.predict(EntityId(1), Some(ahead));
        let gap = |v: &View, id| v.pose(EntityId(id)).unwrap().pos - ahead.pos;
        assert!(gap(&view, 2).length() > 50_000.0, "left behind without this");
        view.in_burn(Some(EntityId(1)));
        assert_eq!(gap(&view, 2), off);
        // Newer news of hers alone is not measured against old news of ours.
        view.update(&ship(2, off + fast * 2.0 * TICK_DT, fast), Tick(12));
        assert_eq!(gap(&view, 2), off);
        assert!(gap(&view, 3).length() > 50_000.0, "one that stays behind is left behind");
        assert_eq!(view.pose(EntityId(1)).unwrap(), ahead);
    }

    #[test]
    fn rarely_sent_ships_neither_stop_nor_jump() {
        let mut view = View::default();
        // A steady turn at 100 m/s.
        let path = |t: f64| DVec3::new((t * 0.1).sin(), 0.0, (t * 0.1).cos()) * 1000.0;
        let speed = |t: f64| DVec3::new((t * 0.1).cos(), 0.0, -(t * 0.1).sin()) * 100.0;
        let at = |tick: u64| state(1, FrameId::System, path(secs(Tick(tick))), speed(secs(Tick(tick))));
        view.heard(Tick(0));
        view.spawn(at(0), Tick(0));
        let mut last: Option<DVec3> = None;
        for frame in 1..=1200u64 {
            view.advance(1.0 / 60.0);
            if frame % 4 == 0 {
                view.heard(Tick(frame / 2));
            }
            if frame % 60 == 0 {
                view.update(&at(frame / 2), Tick(frame / 2));
            }
            let p = view.pose(EntityId(1)).unwrap().pos;
            if let Some(l) = last.filter(|_| frame > 180) {
                let speed = p.distance(l) * 60.0;
                assert!((60.0..150.0).contains(&speed), "{speed} m/s at frame {frame}");
            }
            last = Some(p);
        }
        // The server goes quiet: things stop soon, rather than sailing on.
        for _ in 0..180 {
            view.advance(1.0 / 60.0);
        }
        let p = view.pose(EntityId(1)).unwrap().pos;
        view.advance(0.1);
        assert!(view.pose(EntityId(1)).unwrap().pos.distance(p) < 0.1);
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
    fn legs_land_when_the_body_that_is_drawn_does_and_not_before() {
        let mut v = View::default();
        let at = |stance: Stance, y: f64, fall: f64| {
            let mut s = state(1, FrameId::System, DVec3::Y * y, DVec3::NEG_Y * fall);
            s.person = Some(tl_core::person::PersonVisible { stance, ..Default::default() });
            s
        };
        v.spawn(at(Stance::Fall, 1.0, 4.0), Tick(0));
        v.update(&at(Stance::Fall, 0.5, 6.0), Tick(3));
        v.update(&at(Stance::Stand, 0.0, 0.0), Tick(6));
        v.now = 1.5 * TICK_DT;
        let now = v.stepping(EntityId(1)).unwrap();
        assert_eq!(now.stance, Stance::Fall);
        assert!((now.vel.y + 5.0).abs() < 1e-9 && (v.motion(EntityId(1)).unwrap().linear.y + 5.0).abs() < 1e-9);
        v.now = 6.5 * TICK_DT;
        assert_eq!(v.stepping(EntityId(1)).unwrap().stance, Stance::Stand);
    }

    #[test]
    fn stepping_out_of_a_ship_does_not_jump() {
        let mut v = View::default();
        let ship = DVec3::new(500.0, 0.0, 0.0);
        v.spawn(state(1, FrameId::System, ship, DVec3::ZERO), Tick(0));
        v.spawn(state(2, FrameId::Interior(EntityId(1)), DVec3::X, DVec3::ZERO), Tick(0));
        v.update(&state(2, FrameId::System, ship + DVec3::X * 1.1, DVec3::ZERO), Tick(2));
        for i in 0..=10 {
            v.now = i as f64 * 0.1 * 2.0 * TICK_DT;
            let at = v.drawn(EntityId(2)).unwrap().0;
            assert!((at - ship - DVec3::X).length() < 0.11, "{at}");
        }
    }

    #[test]
    fn a_carried_crate_goes_with_the_hands_that_are_drawn() {
        let mut v = View::default();
        v.spawn(state(1, FrameId::System, DVec3::ZERO, DVec3::ZERO), Tick(0));
        v.spawn(state(5, FrameId::System, DVec3::X * 9.0, DVec3::ZERO), Tick(0));
        let mut person = state(1, FrameId::System, DVec3::ZERO, DVec3::ZERO);
        person.person = Some(tl_core::person::PersonVisible { carrying: Some(EntityId(5)), ..Default::default() });
        assert_eq!(v.pose(EntityId(5)).unwrap().pos, DVec3::X * 9.0);
        v.update(&person, Tick(1));
        v.predict(EntityId(1), Some(Pose { frame: FrameId::System, pos: DVec3::Z * 4.0, rot: DQuat::IDENTITY }));
        assert_eq!(v.pose(EntityId(5)).unwrap().pos, DVec3::Z * 4.0 + IN_HANDS);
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
