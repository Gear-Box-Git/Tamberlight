//! Ships that a company owns. They stand in a store that no player has to visit, until someone takes one
//! out or a war is fought over them.

use crate::{company_account, Ctx, Notice, Right, Social, SocialError};
use tl_core::{msg::Refusal, AccountId, ItemId};
use tl_ledger::{Entry, Holder, Ledger, Outcome, Place, Storage};

impl Social {
    /// Gives the company something that stands in this store. The caller must first check that it is a ship
    /// the player is free to give.
    pub fn give_from_store<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, who: AccountId, item: ItemId, store: &str) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, l, c| {
            let (id, x) = s.company_of(who).ok_or(Refusal::Gone)?;
            s.no_mentor(x, &[who], ctx.now)?;
            let place = Place::Store(store.into());
            let at = l.holder(item).filter(|h| h.owner == who).ok_or(Refusal::NotAllowed)?;
            if at.place != place || l.items_at(&Place::Ship(item)).next().is_some() {
                return Err(Refusal::Busy);
            }
            c.entries.extend(Entry::item(at.clone(), Holder::new(company_account(id), place), item));
            c.notices.extend([Notice::ItemMoved { item }, Notice::CompanyChanged { company: id }]);
            Ok(())
        })
    }

    /// Takes something out of the company for good, into the same store.
    pub fn take_to_store<S: Storage>(&mut self, l: &mut Ledger<S>, ctx: Ctx, by: AccountId, item: ItemId, store: &str) -> Result<Outcome, SocialError> {
        self.act(l, ctx.tx, |s, l, c| {
            let (id, x) = s.company_of(by).ok_or(Refusal::Gone)?;
            if !x.may(by, Right::Remove) {
                return Err(Refusal::NotAllowed);
            }
            s.no_student(x, &[by], ctx.now)?;
            let at = l.holder(item).filter(|h| h.owner == company_account(id)).ok_or(Refusal::Gone)?;
            // Not while it is at stake.
            let here = match &at.place {
                Place::Site(_) => true,
                Place::Store(name) => name == store,
                _ => false,
            };
            if !here || l.items_at(&Place::Ship(item)).next().is_some() {
                return Err(Refusal::Busy);
            }
            c.entries.extend(Entry::item(at.clone(), Holder::new(by, Place::Store(store.into())), item));
            c.notices.extend([Notice::ItemMoved { item }, Notice::CompanyChanged { company: id }]);
            Ok(())
        })
    }
}
