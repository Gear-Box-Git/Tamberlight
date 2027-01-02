//! Tells fighting who is in which party and company, for crew paint (`fight/scheme.rs`).

use super::*;
use crate::fight::scheme::Belongs;
use tl_core::fight::FightAction;

impl<S: Storage> Game<S> {
    fn belongs(&self, who: AccountId) -> Belongs {
        let Some(s) = self.circles.as_ref().map(|c| c.social()) else { return Belongs::default() };
        Belongs {
            party: s.party_of(who).map(|(id, p)| (id, p.leader == who)),
            company: s.company_of(who).map(|(id, c)| (id, c.may(who, tl_social::Right::Paint))),
        }
    }

    /// Once a second, so that whoever joins or leaves is painted to match.
    pub(super) fn crew_paint(&mut self) {
        let all: Vec<_> = self.people.keys().map(|who| (*who, self.belongs(*who))).collect();
        self.fight(|f, _| all.into_iter().for_each(|(who, b)| f.belongs(who, b)));
    }

    pub(super) fn scheme_ask(&mut self, who: AccountId, tx: TxId, ask: FightAction) -> Result<(), Refusal> {
        let now = self.belongs(who);
        self.fight(|f, h| {
            f.belongs(who, now);
            match ask {
                FightAction::CrewScheme { company, paint } => f.save_scheme(h, who, tx, company, paint),
                FightAction::WearScheme { on } => f.wear_scheme(h, who, tx, on),
                _ => Err(Refusal::Invalid),
            }
        })
        .unwrap_or(Err(Refusal::Invalid))
    }
}
