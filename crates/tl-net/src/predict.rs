//! Showing the player's own movement at once, then quietly fixing it when the server disagrees.

use glam::{DQuat, DVec3};
use std::collections::VecDeque;
use tl_core::Tick;

/// `S` is the simulated state (a ship, a person), `I` the input that drove it for one tick.
///
/// Each tick: `predict(tick, input, step)`. For each snapshot carrying our own exact state:
/// `correct(tick, state, close_enough, step)`. `step` is the same function the server runs.
#[derive(Clone, Debug)]
pub struct Predictor<S, I> {
    state: S,
    past: VecDeque<(Tick, I, S)>,
    corrected: Tick,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Correction {
    /// The guess was right, or the news was older than what we had already checked.
    None,
    /// The guess was wrong; this many ticks were played again from the server's answer.
    Replayed(usize),
}

/// About four seconds. Beyond that the connection is as good as lost.
const MOST: usize = 128;

impl<S: Clone, I> Predictor<S, I> {
    pub fn new(state: S) -> Self {
        Self { state, past: VecDeque::new(), corrected: Tick(0) }
    }

    pub fn state(&self) -> &S {
        &self.state
    }

    /// What was guessed for `tick`, if the server's answer to it has not come yet.
    pub fn guessed(&self, tick: Tick) -> Option<&S> {
        self.past.iter().find(|(t, ..)| *t == tick).map(|(.., s)| s)
    }

    pub fn predict(&mut self, tick: Tick, input: I, step: impl FnOnce(&mut S, &I)) -> &S {
        step(&mut self.state, &input);
        if self.past.len() == MOST {
            self.past.pop_front();
        }
        self.past.push_back((tick, input, self.state.clone()));
        &self.state
    }

    /// `truth` is the server's state after it simulated `tick`.
    pub fn correct(&mut self, tick: Tick, truth: S, close: impl FnOnce(&S, &S) -> bool, mut step: impl FnMut(&mut S, &I)) -> Correction {
        if tick <= self.corrected {
            return Correction::None;
        }
        self.corrected = tick;
        let mut guess = None;
        while self.past.front().is_some_and(|(t, ..)| *t <= tick) {
            guess = self.past.pop_front();
        }
        if guess.is_some_and(|(t, _, s)| t == tick && close(&s, &truth)) {
            return Correction::None;
        }
        self.state = truth;
        for (_, input, state) in &mut self.past {
            step(&mut self.state, input);
            *state = self.state.clone();
        }
        Correction::Replayed(self.past.len())
    }
}

/// Hides corrections from the eye. Before a correction note where things were drawn; the
/// difference then fades over about a tenth of a second instead of snapping.
#[derive(Clone, Copy, Debug)]
pub struct Smoother {
    pos: DVec3,
    rot: DQuat,
    /// Larger errors than this, in metres, snap: a teleport should look like one.
    pub snap: f64,
}

impl Default for Smoother {
    fn default() -> Self {
        Self { pos: DVec3::ZERO, rot: DQuat::IDENTITY, snap: 5.0 }
    }
}

impl Smoother {
    /// `before` and `after` are the simulated pose either side of the correction, same frame.
    pub fn corrected(&mut self, before: (DVec3, DQuat), after: (DVec3, DQuat)) {
        self.pos += before.0 - after.0;
        self.rot = (self.rot * before.1 * after.1.inverse()).normalize();
        if self.pos.length() > self.snap {
            self.pos = DVec3::ZERO;
            self.rot = DQuat::IDENTITY;
        }
    }
    /// Call once a frame; returns what to draw for the simulated pose.
    pub fn apply(&mut self, pos: DVec3, rot: DQuat, dt: f64) -> (DVec3, DQuat) {
        let keep = (-dt / 0.05).exp();
        self.pos *= keep;
        self.rot = DQuat::IDENTITY.slerp(self.rot, keep);
        (pos + self.pos, (self.rot * rot).normalize())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn step(s: &mut (f64, f64), push: &f64) {
        s.1 += push;
        s.0 += s.1;
    }

    #[test]
    fn a_wrong_guess_is_replayed_to_the_true_answer() {
        let mut client = Predictor::new((0.0, 0.0));
        let mut truth = (0.0, 0.0);
        let mut at_10 = truth;
        for t in 1..=20u64 {
            client.predict(Tick(t), t as f64, step);
            step(&mut truth, &(t as f64));
            if t == 5 {
                truth.0 += 3.0; // something the client could not know about
            }
            if t == 10 {
                at_10 = truth;
            }
        }
        assert_ne!(*client.state(), truth);
        let fix = client.correct(Tick(10), at_10, |a, b| a == b, step);
        assert_eq!(fix, Correction::Replayed(10));
        assert_eq!(*client.state(), truth);
        // Old or repeated news changes nothing.
        assert_eq!(client.correct(Tick(9), (0.0, 0.0), |a, b| a == b, step), Correction::None);
        assert_eq!(*client.state(), truth);
    }

    #[test]
    fn a_right_guess_is_left_alone() {
        let mut client = Predictor::new((0.0, 0.0));
        let mut truth = (0.0, 0.0);
        for t in 1..=5u64 {
            client.predict(Tick(t), 1.0, step);
        }
        for _ in 1..=3 {
            step(&mut truth, &1.0);
        }
        assert_eq!(client.correct(Tick(3), truth, |a, b| a == b, |_, _| panic!("no replay")), Correction::None);
    }

    #[test]
    fn smoothing_starts_where_it_was_and_ends_where_it_should_be() {
        let (a, b) = (DVec3::new(1.0, 0.0, 0.0), DVec3::ZERO);
        let (qa, qb) = (DQuat::from_rotation_y(0.4), DQuat::from_rotation_y(0.1));
        let mut s = Smoother::default();
        s.corrected((a, qa), (b, qb));
        let (p, q) = s.apply(b, qb, 0.0);
        assert!((p - a).length() < 1e-9 && q.angle_between(qa) < 1e-6);
        let (p, q) = s.apply(b, qb, 1.0);
        assert!((p - b).length() < 1e-6 && q.angle_between(qb) < 1e-6);
    }
}
