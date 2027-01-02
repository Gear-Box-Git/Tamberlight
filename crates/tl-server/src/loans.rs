//! How a lent ship comes back when whoever flew it keeps it in the air, or leaves it far away.

use super::*;
use tl_core::social::LoanNews;

/// How long someone may go on flying a ship that is no longer lent to them, in seconds.
pub const LAND_BY: u64 = 10 * 60;

impl<S: Storage> Game<S> {
    /// Gives whoever still flies a ship that its owner wants back some minutes to land. Then it is towed
    /// in, which they pay for. Only while the owner is here, without the ship: a passenger who brings home
    /// the ship of someone who dropped out is left in peace.
    pub(super) fn tow_in_loans(&mut self) {
        // A company is always here.
        let here = |s: &Ship| self.firm_of(s).is_some() || self.people.get(&s.owner).is_some_and(|p| p.gone.is_none());
        let kept = |(id, s): (&EntityId, &Ship)| {
            let taken = !s.lent && !s.state.on_ground() && s.pilot.is_some_and(|p| p != s.owner) && here(s);
            if !taken {
                return None;
            }
            let aboard = || self.people.iter().filter(|(_, p)| p.foot.frame == FrameId::Interior(*id));
            if aboard().any(|(a, _)| self.may_fly_her(*a, s)) {
                return None;
            }
            let sits = |p: &Person| p.seat.as_ref().is_some_and(|s| s.name == PILOT);
            // Getting up for a moment does not start the time again.
            let by = aboard().find(|(_, p)| sits(p)).or_else(|| aboard().find(|(a, _)| s.pilot == Some(**a)))?.0;
            Some((*id, *by, s.owner))
        };
        let kept: Vec<_> = self.ships.iter().filter_map(kept).collect();
        self.overdue.retain(|id, _| kept.iter().any(|k| k.0 == *id));
        for (id, by, owner) in kept {
            let firm = self.friends().and_then(|s| s.company_with(owner)).map(|(_, x)| (x.name.clone(), x.head()));
            let (whose, owner) = firm.map_or_else(|| (self.people[&owner].name.clone(), owner), |(name, head)| (name, head.unwrap_or(owner)));
            match self.overdue.get(&id).copied() {
                None => {
                    self.overdue.insert(id, self.now);
                    self.loan_news(by, LoanNews::Over { owner: whose, minutes: (LAND_BY / 60) as u32 });
                }
                Some(since) if self.now >= since + LAND_BY && self.tow(by, id).is_ok() => {
                    self.overdue.remove(&id);
                    self.loan_news(by, LoanNews::Towed { owner: whose.clone(), yours: false });
                    self.loan_news(owner, LoanNews::Towed { owner: whose, yours: true });
                }
                Some(_) => {}
            }
        }
    }

    fn loan_news(&mut self, to: AccountId, news: LoanNews) {
        self.send(to, ToClient::Event(GameEvent::Social(SocialNews::Loan(news))));
    }

    /// Whether somebody else left this ship where its owner is not, with nobody in it or beside it. The
    /// owner can have it towed then, or a borrower who goes home could cost them their ship.
    pub(super) fn left_by_another(&self, id: EntityId) -> bool {
        let s = &self.ships[&id];
        let by = |p: &Person| [FrameId::Interior(id), FrameId::Beside(id)].contains(&p.foot.frame);
        // Somebody of the company used it, and still does.
        if self.firm_of(s).is_some() && self.used_by(s.item, None).is_some() {
            return false;
        }
        let near = |p: &Person| self.in_system(&p.pose()).distance(self.in_system(&s.state.pose)) < TOW_STUCK;
        s.pilot.is_some_and(|p| p != s.owner) && !self.people.values().any(by) && !self.people.get(&s.owner).is_some_and(near)
    }
}
