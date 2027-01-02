//! What the server does with a player's inputs before the game may see them.

use crate::wire::sizes_ok;
use glam::DVec3;
use std::collections::BTreeMap;
use tl_core::{
    make::MakeAsk,
    msg::{Action, Control, FootInput, InputFrame},
    rover::DriveInput,
    ship::{Assists, PilotInput},
    social::SocialAsk,
    Tick, TICK_HZ,
};

/// Inputs waiting for their tick. One per player.
#[derive(Clone, Debug)]
pub struct InputBuffer {
    waiting: BTreeMap<Tick, Control>,
    last: Control,
    /// Newest input that has been used, and newest received.
    acked: Tick,
    newest: Tick,
}

/// When inputs stop arriving, keep doing the last thing for this long and then let go.
const REPEAT: u64 = TICK_HZ as u64 / 3;
/// Nobody's shots are judged by a picture older than this many ticks.
const MOST_SEEN: u8 = 9;
/// Inputs further ahead than this are refused, which bounds the memory a player can use.
const AHEAD: u64 = 2 * TICK_HZ as u64;

impl Default for InputBuffer {
    fn default() -> Self {
        Self { waiting: BTreeMap::new(), last: Control::None, acked: Tick(0), newest: Tick(0) }
    }
}

impl InputBuffer {
    /// `now` is the last tick the server has simulated. Late inputs are dropped: the past is
    /// settled, so nobody can win a fight by sending yesterday's dodge.
    pub fn push(&mut self, now: Tick, frames: Vec<InputFrame>) {
        for f in frames {
            // Counted even when refused, so the client hears how wrong its clock is.
            self.newest = self.newest.max(f.tick);
            if f.tick > now && f.tick.0 <= now.0 + AHEAD {
                // First version wins; a player cannot change their mind.
                self.waiting.entry(f.tick).or_insert_with(|| clean_control(f.control));
            }
        }
    }

    /// The input to use for `tick`. Call once per tick, in order.
    pub fn take(&mut self, tick: Tick) -> Control {
        while let Some(entry) = self.waiting.first_entry().filter(|e| *e.key() <= tick) {
            self.acked = *entry.key();
            self.last = entry.remove();
        }
        if tick.0 > self.acked.0 + REPEAT {
            self.last = Control::None;
        }
        let used = self.last.clone();
        if let Control::Foot(foot) = &mut self.last {
            foot.jump = false; // a repeated input must not jump again
        }
        used
    }

    /// Newest input used so far, for `Snapshot::acked_input`.
    pub fn acked(&self) -> Tick {
        self.acked
    }
    /// How many ticks early inputs are arriving; negative when late.
    pub fn margin(&self, now: Tick) -> i32 {
        (self.newest.0 as i64 - now.0 as i64).clamp(-10_000, 10_000) as i32
    }
}

fn clean(v: f64, most: f64) -> f64 {
    if v.is_finite() { v.clamp(-most, most) } else { 0.0 }
}

fn clean_axes(v: DVec3) -> DVec3 {
    DVec3::new(clean(v.x, 1.0), clean(v.y, 1.0), clean(v.z, 1.0))
}

/// Forces every number into its allowed range. Not-a-number becomes zero.
pub fn clean_control(control: Control) -> Control {
    match control {
        Control::Foot(f) => Control::Foot(FootInput {
            move_dir: clean_axes(f.move_dir).clamp_length_max(1.0),
            // Not wrapped or held to straight up: in zero-g each change turns the whole body.
            yaw: clean(f.yaw, 1.0e6),
            pitch: clean(f.pitch, 1.0e6),
            roll: clean(f.roll, 1.0),
            ..f
        }),
        Control::Pilot(p) => {
            let speed_limit = clean(p.assists.speed_limit, 1.0e7).max(0.0);
            Control::Pilot(PilotInput {
                translate: clean_axes(p.translate),
                rotate: clean_axes(p.rotate),
                throttle: clean(p.throttle, 1.0).max(0.0),
                assists: Assists { speed_limit, ..p.assists },
                aim: clean_axes(p.aim),
                seen: p.seen.min(MOST_SEEN),
                ..p
            })
        }
        Control::Drive(d) => Control::Drive(DriveInput { throttle: clean(d.throttle, 1.0), steer: clean(d.steer, 1.0), lamps: d.lamps.min(2), ..d }),
        Control::None => Control::None,
    }
}

/// False for a request no honest client could send.
pub fn check_action(action: &Action) -> bool {
    let numbers = match action {
        Action::Place { pose, .. } => {
            pose.pos.is_finite() && pose.pos.abs().max_element() < 1.0e13 && pose.rot.is_finite() && (pose.rot.length_squared() - 1.0).abs() < 1.0e-3
        }
        Action::Social(SocialAsk::Mark(Some(m))) => m.at.pos.is_finite() && m.at.rot.is_finite(),
        Action::Make(MakeAsk::Survey { heading, company: _ }) => heading.is_finite(),
        _ => true,
    };
    numbers && sizes_ok(action)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn foot(tick: u64, yaw: f64, jump: bool) -> InputFrame {
        InputFrame { tick: Tick(tick), control: Control::Foot(FootInput { yaw, jump, ..Default::default() }) }
    }
    fn yaw(c: Control) -> f64 {
        match c {
            Control::Foot(f) => f.yaw,
            _ => -1.0,
        }
    }

    #[test]
    fn gaps_repeat_then_let_go() {
        let mut b = InputBuffer::default();
        b.push(Tick(0), vec![foot(1, 1.0, false), foot(2, 2.0, true), foot(4, 3.0, false)]);
        assert_eq!(yaw(b.take(Tick(1))), 1.0);
        assert!(matches!(b.take(Tick(2)), Control::Foot(f) if f.jump));
        assert!(matches!(b.take(Tick(3)), Control::Foot(f) if f.yaw == 2.0 && !f.jump));
        assert_eq!(b.acked(), Tick(2));
        assert_eq!(yaw(b.take(Tick(4))), 3.0);
        assert_eq!(yaw(b.take(Tick(14))), 3.0);
        assert_eq!(b.take(Tick(15)), Control::None);
        assert_eq!(b.margin(Tick(15)), -11);
    }

    #[test]
    fn late_early_and_changed_inputs_are_refused() {
        let mut b = InputBuffer::default();
        b.push(Tick(10), vec![foot(9, 1.0, false), foot(1_000_000, 1.0, false), foot(11, 1.0, false), foot(11, 2.0, false)]);
        assert_eq!(b.waiting.len(), 1);
        assert_eq!(b.margin(Tick(10)), 10_000);
        assert_eq!(yaw(b.take(Tick(11))), 1.0);
    }

    #[test]
    fn hostile_numbers_are_tamed() {
        let bad = PilotInput { translate: DVec3::new(f64::NAN, 1.0e300, -5.0), rotate: DVec3::splat(f64::INFINITY), throttle: -9.0, ..Default::default() };
        let Control::Pilot(p) = clean_control(Control::Pilot(bad)) else { panic!() };
        assert_eq!((p.translate, p.rotate, p.throttle), (DVec3::new(0.0, 1.0, -1.0), DVec3::ZERO, 0.0));
        let Control::Foot(f) = clean_control(Control::Foot(FootInput { move_dir: DVec3::ONE, yaw: f64::NAN, pitch: 9.0, roll: f64::NAN, ..Default::default() })) else { panic!() };
        assert!(f.move_dir.length() <= 1.0 + 1e-12);
        assert_eq!((f.yaw, f.pitch, f.roll), (0.0, 9.0, 0.0));
    }
}
