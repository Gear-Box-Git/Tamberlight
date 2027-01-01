//! Work on the outside of a ship by somebody standing or floating beside her: see
//! [`tl_systems::hull`]. Players hear how far it is as `PointChanged` on the ship, from 0 to 1.

use super::*;
use std::collections::BTreeMap;
use tl_core::TICK_DT;
use tl_systems::hull::HullJob;

/// Somebody at work.
pub(super) struct Mending {
    ship: EntityId,
    what: HullJob,
    done: f64,
}
pub(super) type Menders = BTreeMap<AccountId, Mending>;

impl<S: Storage> Game<S> {
    pub(super) fn mend_outside(&mut self, who: AccountId, ship: EntityId, what: HullJob) -> Result<(), Refusal> {
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        if me.seat.is_some() || me.foot.carrying.is_some() {
            return Err(Refusal::Busy);
        }
        if !self.can_mend(who, ship, what) {
            return Err(Refusal::TooFar);
        }
        let (sys, _) = self.combat.as_ref().and_then(|c| c.systems(ship)).ok_or(Refusal::Gone)?;
        if !what.needed(sys) {
            return Err(Refusal::Gone);
        }
        if !what.possible(sys) {
            return Err(Refusal::NoSpace);
        }
        if self.menders.iter().any(|(a, m)| *a != who && (m.ship, m.what) == (ship, what)) {
            return Err(Refusal::Busy);
        }
        // Pressing again does not start it over.
        if self.menders.get(&who).is_none_or(|m| (m.ship, m.what) != (ship, what)) {
            self.menders.insert(who, Mending { ship, what, done: 0.0 });
            self.send_seen(ship, GameEvent::PointChanged { target: ship, point: what.name().into(), open: 0.01 });
        }
        Ok(())
    }

    /// HullJob, by the place, with empty hands.
    fn can_mend(&self, who: AccountId, ship: EntityId, what: HullJob) -> bool {
        let (Some(p), Some(s)) = (self.people.get(&who), self.ships.get(&ship)) else { return false };
        let Some((_, spec)) = self.combat.as_ref().and_then(|c| c.systems(ship)) else { return false };
        let middle = Pose { pos: p.foot.centre(), ..p.pose() };
        p.gone.is_none()
            && p.seat.is_none()
            && p.foot.carrying.is_none()
            && !matches!(p.foot.frame, FrameId::Interior(_))
            && self.aboard(&middle, ship, s).is_some_and(|at| what.in_reach(spec, at))
    }

    pub(super) fn step_menders(&mut self) {
        for (who, mut m) in std::mem::take(&mut self.menders) {
            let ready = self.combat.as_ref().and_then(|c| c.systems(m.ship)).is_some_and(|(s, _)| m.what.possible(s));
            let stays = ready && self.can_mend(who, m.ship, m.what);
            let was = m.done;
            m.done += TICK_DT / m.what.seconds();
            let over = !stays || m.done >= 1.0;
            // Told in twentieths.
            if over || (was * 20.0).floor() != (m.done * 20.0).floor() {
                let open = if over { 0.0 } else { m.done as f32 };
                self.send_seen(m.ship, GameEvent::PointChanged { target: m.ship, point: m.what.name().into(), open });
            }
            if !over {
                self.menders.insert(who, m);
            } else if let Some(s) = self.combat.as_mut().filter(|_| stays).and_then(|c| c.systems_mut(m.ship)) {
                m.what.finish(s);
            }
        }
    }
}
