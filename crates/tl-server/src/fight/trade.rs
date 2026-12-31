//! What trade and the law know of each other.

use super::*;

impl Fight {
    /// The trade tax where this person is, as they were last told it, in hundredths of a percent.
    pub fn area_tax(&self, who: AccountId) -> Option<i64> {
        self.fighters.get(&who)?.told.area.map(|a| a.2)
    }

    /// A marshal's stop. `hot` when their scanner finds goods that are not theirs to have.
    pub fn stop_over_goods(&mut self, h: &mut Here, who: AccountId, tx: TxId, on: EntityId, hot: bool) -> Result<(), Refusal> {
        self.scan = hot.then_some(on);
        let done = self.ask(h, who, tx, tl_core::fight::FightAction::Stop { who: on });
        self.scan = None;
        done
    }
}
