//! Where ships are and were. A shooter's picture of others is a moment old, so shots are judged
//! against where the target was on the shooter's screen.

use std::collections::VecDeque;
use tl_core::{FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::ShipState;
use tl_world::{body, Environment, World};

/// Ticks remembered. More than the oldest picture anyone is allowed.
const KEEP: usize = 12;
/// Guns are locked this near a port, metres.
const PORTS: [(u16, f64); 2] = [(body::CORRIN, 6_000.0), (body::VANTRY, 6_000.0)];

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Place {
    pub pose: Pose,
    pub vel: Velocity,
}

impl Place {
    /// A tick earlier, at the speed it has.
    pub fn a_tick_ago(mut self) -> Place {
        self.pose.pos -= self.vel.linear * TICK_DT;
        self
    }
    pub fn seen_from(&self, world: &World, frame: FrameId, tick: Tick) -> Option<Place> {
        world.change_frame(&self.pose, &self.vel, frame, tick).map(|(pose, vel)| Place { pose, vel })
    }
}

#[derive(Clone, Debug, Default)]
pub struct Track {
    past: VecDeque<Place>,
    /// The tick of the newest place.
    at: Tick,
    pub throttle: f64,
    pub panels: f64,
    pub skin_temp: f64,
    /// Seconds of dark left after a Wick crossing.
    pub dark: f64,
    /// Too near a port to fire or be fired on.
    pub held: bool,
    /// On a long burn: too fast to fight.
    pub burning: bool,
    /// How thick the storm round it is, 0..=1.
    pub dust: f64,
}

impl Track {
    pub fn push(&mut self, tick: Tick, s: &ShipState, held: bool) {
        self.at = tick;
        self.past.push_front(Place { pose: s.pose, vel: s.vel });
        self.past.truncate(KEEP);
        self.throttle = f64::from(s.visible.throttle);
        self.panels = f64::from(s.visible.panels);
        self.skin_temp = f64::from(s.visible.skin_temp);
        self.held = held;
        self.burning = s.burn.is_some_and(|b| b.elapsed.is_some());
    }
    /// Share of a scanner's reach that is left from this ship to another, or to a missile's seeker. Blown dust, snow and
    /// metal all throw the beam back.
    pub fn clear_to(&self, other: &Track) -> f64 {
        1.0 - 0.9 * self.dust.max(other.dust)
    }
    pub fn now(&self) -> Option<&Place> {
        self.past.front()
    }
    /// Where it was as this tick began, whether or not it has moved since. Whoever is about to move has
    /// to measure from here: at 6 km/s one tick is 200 metres.
    pub fn before(&self, tick: Tick) -> Option<Place> {
        let p = *self.now()?;
        Some(if self.at == tick { p.a_tick_ago() } else { p })
    }
    /// As it was `ago` ticks back, or as far back as is known. Measured from its frame as that frame
    /// is now, which is how a client draws it.
    pub fn back(&self, ago: u8) -> Option<&Place> {
        self.past.get(usize::from(ago)).or(self.past.back())
    }
}

/// Metres between two places, wherever each is measured from.
pub fn apart(world: &World, a: &Pose, b: &Pose, tick: Tick) -> f64 {
    world.change_frame(b, &Velocity::default(), a.frame, tick).map_or(f64::INFINITY, |(p, _)| p.pos.distance(a.pos))
}

/// Whether a port's rules keep every gun here locked.
pub fn held(world: &World, pose: &Pose, tick: Tick) -> bool {
    PORTS.iter().any(|(port, reach)| {
        let there = world.change_frame(pose, &Velocity::default(), FrameId::Body(*port), tick);
        there.is_some_and(|(p, _)| p.pos.length_squared() < reach * reach)
    })
}

/// Whether a moon's ground is between two points in one frame.
pub fn ground_between(world: &World, frame: FrameId, from: glam::DVec3, to: glam::DVec3, tick: Tick) -> bool {
    /// No land is taller.
    const HIGH: f64 = 20_000.0;
    let pose = |pos| Pose { frame, pos, rot: glam::DQuat::IDENTITY };
    let still = Velocity::default();
    let Some((sys, _)) = world.change_frame(&pose(from), &still, FrameId::System, tick) else { return false };
    let Some(id) = world.nearest_body(sys.pos, tick) else { return false };
    let Some(moon) = world.body(id).filter(|b| b.ground.is_some()) else { return false };
    let there = |pos| world.change_frame(&pose(pos), &still, FrameId::Body(id), tick).map(|(p, _)| p.pos);
    let (Some(a), Some(b)) = (there(from), there(to)) else { return false };
    if a.length().min(b.length()) > moon.radius + HIGH {
        return false;
    }
    (1..8).any(|i| {
        let p = a.lerp(b, f64::from(i) / 8.0);
        p.length() < moon.radius + world.height(id, p.normalize_or(glam::DVec3::Y))
    })
}
