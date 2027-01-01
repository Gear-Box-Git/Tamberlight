//! Animals meet people here: who is about for them to notice, what they do to each other, and
//! which scanners are on them.

use super::*;
use crate::{animals::{shape, Bite, Visitor}, fight::Beast};

/// How loud things are, on the scale of `tl_animals::Presence`.
const RUN: f64 = 1.0;
const SHOT: f64 = 20.0;
const HOVER: f64 = 10.0;
const FULL: f64 = 90.0;
/// Faster than this is running, m/s.
const WALK: f64 = 3.0;

impl<S: Storage> Game<S> {
    /// Puts the animals in the way of this tick's bullets.
    pub(super) fn show_beasts(&mut self) {
        let (Some(a), Some(f)) = (&self.animals, &mut self.fight) else { return };
        let alive = a.shown().iter().filter(|s| s.alive());
        f.beasts = alive.map(|s| Beast { id: s.state.id, pose: s.state.pose, shape: shape(s.kind) }).collect();
    }

    pub(super) fn step_animals(&mut self) {
        let Some(mut animals) = self.animals.take() else { return };
        if let Some(f) = &mut self.fight {
            for w in std::mem::take(&mut f.wounds) {
                animals.hurt(w.on, w.damage, w.from, w.by);
            }
            self.loud.extend(self.people.iter().filter(|(who, _)| f.loud(**who)).map(|(_, p)| p.id));
        }
        if self.tick.0.is_multiple_of(SECOND) {
            let bases: Vec<Pose> = self.doors.1.iter().map(|b| b.built.pose).collect();
            animals.bases_are(&self.world, &bases, self.tick);
        }
        if Animals::moves(self.tick) {
            let about = self.visitors();
            self.loud.clear();
            let (bites, news) = animals.step(&self.world, self.tick, &about, &mut self.next_id);
            for (id, event) in news {
                self.send_seen(id, event);
            }
            if !bites.is_empty() {
                self.fight(|f, h| bites.iter().for_each(|Bite { who, damage, crushed }| f.bitten(h, *who, *damage, *crushed)));
            }
        }
        self.animals = Some(animals);
    }

    fn visitors(&self) -> Vec<Visitor> {
        let people = self.people.iter().filter(|(_, p)| !matches!(p.foot.frame, FrameId::Interior(_) | FrameId::Beside(_))).map(|(who, p)| {
            let vel = p.foot.velocity();
            let noise = if self.loud.contains(&p.id) { SHOT } else if vel.linear.length() > WALK { RUN } else { 0.0 };
            // Nobody bothers someone whose player is not here to run.
            let up = p.gone.is_none() && self.fight.as_ref().and_then(|f| f.body_of(*who)).is_none_or(|b| b.is_up());
            Visitor { id: p.id, ship: false, pose: p.pose(), vel, noise, up }
        });
        let ships = self.ships.iter().filter(|(_, s)| !matches!(s.state.pose.frame, FrameId::Interior(_))).map(|(id, s)| {
            let noise = if s.state.on_ground() || s.state.held { 0.0 } else { HOVER + FULL * f64::from(s.state.visible.throttle.max(0.0)) };
            Visitor { id: *id, ship: true, pose: s.state.pose, vel: s.state.vel, noise, up: true }
        });
        people.chain(ships).collect()
    }

    /// Scanners in people's hands, and the ones in the noses of ships that somebody flies.
    pub(super) fn scan_animals(&mut self, workers: &[Worker]) {
        let Some(mut animals) = self.animals.take() else { return };
        if !animals.shown().is_empty() {
            let mut all: Vec<_> = workers.iter().filter(|w| w.tool == ToolHead::Scan).map(|w| Scanner { who: w.who, eyes: w.eyes, ship: false }).collect();
            for (who, p) in self.people.iter().filter(|(_, p)| p.gone.is_none()) {
                let flies = p.seat.as_ref().filter(|s| s.name == PILOT).and_then(|s| self.ships.get(&s.ship)).filter(|s| !s.state.on_ground());
                all.extend(flies.map(|s| Scanner { who: *who, eyes: s.state.pose, ship: true }));
            }
            let news = animals.scan(&self.around(), &all);
            for (who, event) in news {
                self.send(who, ToClient::Event(event));
            }
        }
        self.animals = Some(animals);
    }

    /// For tests.
    pub fn animals(&self) -> Option<&Animals> {
        self.animals.as_ref()
    }
}
