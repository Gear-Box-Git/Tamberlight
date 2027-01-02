//! How players look. The first look is free and chosen anywhere. After that hair and make-up are changed at a
//! stylist, face and body at a clinic, for a price. In a test world anything goes.

use super::*;
use tl_core::look::Work;
use tl_ledger::{npc_account, Entry, Holder};

impl<S: Storage> Game<S> {
    pub(super) fn choose_look(&mut self, who: AccountId, tx: TxId, look: Look) -> Result<(), Refusal> {
        self.job_call(who)?;
        self.settle_clothes(who)?;
        let look = look.cleaned();
        let has = self.people.get(&who).ok_or(Refusal::Gone)?.look;
        if self.test.is_none() && has.is_some() {
            // Asked again after a lost reply.
            return if has == Some(look) { Ok(()) } else { Err(Refusal::NotAllowed) };
        }
        self.keep_look(who, tx, look, Vec::new())
    }

    /// The price and the new look are in one save, so neither can be had without the other.
    pub(super) fn restyle(&mut self, who: AccountId, tx: TxId, target: EntityId, point: &str, look: Look) -> Result<(), Refusal> {
        self.desk_call(who)?;
        let work = Work::at(point).ok_or(Refusal::Invalid)?;
        self.at_counter(who, target, point)?;
        self.settle_clothes(who)?;
        if self.jobs.ledger_mut().applied(tx).map_err(|e| refusal("a look", e.into()))?.is_some() {
            return Ok(());
        }
        let was = self.people.get(&who).ok_or(Refusal::Gone)?.look.unwrap_or_default();
        let look = was.changed_at(work, look).cleaned();
        if look == was {
            return Err(Refusal::NotAllowed); // nothing to do, and nothing to pay for
        }
        if self.jobs.ledger().credits(who) < work.price() {
            return Err(Refusal::NotEnoughMoney);
        }
        let till = Holder::wallet(npc_account(&format!("looks.{}", work.point())));
        self.keep_look(who, tx, look, Entry::credits(Holder::wallet(who), till, work.price()).to_vec())?;
        let balance = self.jobs.ledger().credits(who);
        self.send(who, ToClient::Event(GameEvent::Paid { amount: -work.price(), balance }));
        Ok(())
    }

    /// Kept at once, and told to everyone who can see them.
    fn keep_look(&mut self, who: AccountId, tx: TxId, look: Look, entries: Vec<Entry>) -> Result<(), Refusal> {
        let person = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        let was = person.look.replace(look);
        let id = person.id;
        let record = self.person_record(who).ok_or(Refusal::Gone)?;
        if let Err(e) = self.jobs.ledger_mut().commit(Batch { tx, entries, records: vec![record] }) {
            log("saving a look", e);
            // It may have been saved all the same, which only the books can say.
            let p = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
            p.look = was;
            p.clothes.wait_for(tx, look);
            self.settle_clothes(who)?;
            return if self.people[&who].look == Some(look) { Ok(()) } else { Err(Refusal::Busy) };
        }
        self.send_seen(id, GameEvent::Look { who: id, look });
        Ok(())
    }

    pub(super) fn saved_look(&mut self, who: AccountId) -> Option<Look> {
        let rows = self.jobs.ledger_mut().records(KIND_PERSON).unwrap_or_default();
        let (_, row) = rows.into_iter().find(|(k, _)| *k == person_key(who))?;
        let saved: SavedPerson = serde_json::from_slice(&row).ok()?;
        serde_json::from_value::<Look>(saved.look?).map_err(|e| log("saved look unreadable", e)).ok().map(Look::cleaned)
    }
}
