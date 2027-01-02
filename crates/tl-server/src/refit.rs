//! Parts and guns bought, sold and fitted at a port, and parts in people's hands.

use super::*;
use crate::save::KIND_SYSTEMS;
use tl_combat::Bill;

impl<S: Storage> Game<S> {
    /// The ship's part somebody has in their hands: an id that nothing else has, and its weight.
    pub(super) fn part_in_hands(&self, who: AccountId) -> Option<(EntityId, f64)> {
        let p = self.people.get(&who)?;
        let FrameId::Interior(ship) = p.foot.frame else { return None };
        self.combat.as_ref()?.carries(ship, p.id)
    }

    /// Whether they carry a crate or a part.
    pub(super) fn hands_full(&self, who: AccountId) -> bool {
        self.work.carried_by(who).is_some() || self.part_in_hands(who).is_some()
    }

    /// Money and ship change in one step of the ledger, or neither does.
    pub(super) fn refit(&mut self, who: AccountId, tx: TxId, ship: EntityId, bill: Bill, price: i64) -> Result<(), Refusal> {
        let s = self.ships.get(&ship).ok_or(Refusal::Gone)?;
        if s.lent {
            return Err(Refusal::NotAllowed);
        }
        let item = key(s.item);
        // Asked for twice, it is done once.
        if self.jobs.ledger_mut().applied(tx).map_err(|_| Refusal::Busy)?.is_some() {
            return Ok(());
        }
        if self.jobs.ledger().credits(who) < price {
            return Err(Refusal::NotEnoughMoney);
        }
        let record = self.combat.as_ref().and_then(|c| c.record_refitted(bill)).ok_or(Refusal::Gone)?;
        let mut ctx = Ctx::new(tx, self.now);
        ctx.records = vec![RecordChange::put(KIND_SYSTEMS, item, record)];
        if price < 0 {
            self.jobs.reward(ctx, &[(who, -price)]).map_err(|e| refusal("selling a part", e))?;
        } else {
            self.jobs.fine(ctx, who, price).map_err(|e| refusal("buying a part", e))?;
        }
        if let Some(c) = &mut self.combat {
            c.paid(bill);
        }
        Ok(())
    }
}
