//! How far behind its own place a person is drawn, so that corrections and steps are not jumps.

use super::ik::ease;
use glam::DVec3;

/// Time it takes to catch up, seconds.
const CATCH_UP: f32 = 0.09;
/// Going up or down this fast for this long is no jump but a slope, seconds.
const CLIMB: f32 = 0.06;
/// Faster than anybody walks up or down, metres a second.
const MOST: f64 = 4.0;
/// Further than this and they are somewhere else, metres.
const TELEPORT: f64 = 2.0;

#[derive(Clone, Copy, Debug, Default)]
pub struct Lag {
    /// From their own place to where they are drawn.
    pub off: DVec3,
    last: Option<DVec3>,
    /// How much faster they rise than their speed says. The speed of someone on a slope is level, and without
    /// this they would be drawn above the slope on the way down and in it on the way up.
    climb: f64,
}

impl Lag {
    /// The next frame. True if this is the first time they are anywhere.
    pub fn step(&mut self, pos: DVec3, vel: DVec3, up: DVec3, dt: f32) -> bool {
        let t = f64::from(dt);
        let Some(last) = self.last.replace(pos) else { return true };
        let off = self.off + last + vel * t - pos;
        if off.length() > TELEPORT {
            (self.off, self.climb) = (DVec3::ZERO, 0.0);
            return false;
        }
        if t > 0.0 {
            let more = ((pos - last) / t - vel).dot(up).clamp(-MOST, MOST);
            self.climb += (more - self.climb) * f64::from(ease(CLIMB, dt));
        }
        self.off = (off + up * (self.climb * t)) * f64::from((-dt / CATCH_UP).exp());
        false
    }

    /// The space they are in turned and moved.
    pub fn rebase(&mut self, turn: impl Fn(DVec3) -> DVec3, shift: DVec3) {
        self.off = turn(self.off);
        self.last = self.last.map(|p| turn(p) + shift);
    }
}
