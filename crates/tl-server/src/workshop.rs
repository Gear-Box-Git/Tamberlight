//! Repairs at the outposts. Most have no tower that could say who stands on which pad, so a ship on its
//! legs near a repair desk counts as docked: its own screens offer the repair, and so does the desk.

use super::*;
use tl_combat::{encode, Bill, Tell};
use tl_sim::Built;

/// The desk that mends ships.
pub(super) const DESK: &str = "term_repair";
/// A workshop looks after ships this near its desk, metres, and after all that stand at the port it belongs to.
const YARD: f64 = 150.0;
/// Whoever is this near the desk hears what it would cost, metres.
const HEARS: f64 = 6.0;

impl<S: Storage> Game<S> {
    /// How far a place is from the desk of an outpost, if it has one.
    fn desk_away(&self, built: &Built, from: &Pose) -> Option<f64> {
        let desk = built.place.point(DESK).filter(|_| built.is_outpost())?;
        Some(self.inside(built, from)?.distance(desk.at))
    }

    /// Whether a ship stands where a workshop can mend it.
    pub(super) fn at_a_workshop(&self, s: &Ship) -> bool {
        s.at.is_none() && s.state.on_ground() && !s.in_store() && scene().iter().any(|b| self.desk_away(b, &s.state.pose).is_some_and(|d| d < YARD))
    }

    /// The nearest ship this person may have mended at a desk.
    fn to_mend(&self, who: AccountId, desk: &Built) -> Option<EntityId> {
        let theirs = self.ships.iter().filter(|(_, s)| s.state.on_ground() && !s.in_store() && self.may_fly(who, s.owner) && self.may_take(s.owner, who));
        let near = theirs.filter_map(|(id, s)| Some((*id, s, self.desk_away(desk, &s.state.pose)?)));
        let ours = near.filter(|(_, s, d)| *d < YARD || s.at.is_some_and(|i| FrameId::Body(self.stations[i].id) == desk.pose.frame));
        ours.map(|(id, _, d)| (id, d)).min_by(|a, b| a.1.total_cmp(&b.1)).map(|(id, _)| id)
    }

    /// Once a second: what the repair would cost, for whoever stands at a desk.
    pub(super) fn tell_repairs(&mut self) {
        let Some(combat) = &self.combat else { return };
        let on_foot = self.people.iter().filter(|(_, p)| p.gone.is_none() && !matches!(p.foot.frame, FrameId::Interior(_)));
        let told: Vec<_> = on_foot
            .filter_map(|(who, p)| {
                let desk = scene().iter().find(|b| self.desk_away(b, &p.pose()).is_some_and(|d| d < HEARS))?;
                Some((*who, Tell::Workshop(self.to_mend(*who, desk).and_then(|ship| combat.docked(ship)))))
            })
            .collect();
        for (who, tell) in told {
            self.send(who, ToClient::Combat(encode(&tell)));
        }
    }

    /// Somebody asks at a desk.
    pub(super) fn mend_at_desk(&mut self, who: AccountId, target: EntityId) -> Result<(), Refusal> {
        let i = self.building(target).ok_or(Refusal::Invalid)?;
        let built = scene().get(i).filter(|b| b.is_outpost()).ok_or(Refusal::Invalid)?;
        let desk = built.place.point(DESK).ok_or(Refusal::Invalid)?;
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        if self.desk_away(built, &me.pose()).is_none_or(|d| d > desk.radius + SLACK) {
            return Err(Refusal::TooFar);
        }
        let ship = self.to_mend(who, built).ok_or(Refusal::TooFar)?;
        let combat = self.combat.as_mut().ok_or(Refusal::Invalid)?;
        let bill = combat.bill(ship)?;
        let Bill::Repair { price, .. } = bill else { return Err(Refusal::Invalid) };
        // Nobody pays for wear on a ship they only borrowed.
        if self.ships.get(&ship).is_some_and(|s| s.lent) {
            combat.paid(bill);
            return Ok(());
        }
        self.repair(who, TxId(rand::random()), ship, bill, price)
    }
}
