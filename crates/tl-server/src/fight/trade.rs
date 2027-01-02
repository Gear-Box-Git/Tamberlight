//! What trade and the law know of each other.

use super::*;
use tl_core::msg::Watched;

impl Fight {
    /// The trade tax where this person is, as they were last told it, in hundredths of a percent.
    pub fn area_tax(&self, who: AccountId) -> Option<i64> {
        self.fighters.get(&who)?.told.area.map(|a| a.2)
    }

    /// Whether a place has any law, also while the law is switched off.
    pub fn is_lawful(body: u16) -> bool {
        let area = law::area(FrameId::Body(body));
        law::AREAS.iter().any(|a| a.0 == area && !a.1)
    }

    /// How closely the law watches a place.
    pub fn watched(&mut self, body: u16, now: i64) -> Watched {
        self.law.threat(law::area(FrameId::Body(body)), now).0.map_or(Watched::Never, Watched::At)
    }

    /// What the law pays for bringing this person in, if it wants them.
    pub fn price_on(&self, who: AccountId) -> Option<i64> {
        self.law.book.is_outlaw(who).then(|| self.law.book.bounty(who))
    }

    /// Players who brought in another alive since last time: who, and whom.
    pub fn take_brought_in(&mut self) -> Vec<(AccountId, AccountId)> {
        std::mem::take(&mut self.brought_in)
    }

    /// A marshal's stop, and what their scanner finds of goods that are not theirs to have.
    pub fn stop_over_goods(&mut self, h: &mut Here, who: AccountId, tx: TxId, on: EntityId, hot: tl_law::stop::Load) -> Result<(), Refusal> {
        self.hot = (hot.kg > 0).then_some(hot);
        let done = self.ask(h, who, tx, tl_core::fight::FightAction::Stop { who: on });
        self.hot = None;
        done
    }
}
