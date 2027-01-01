//! How players look. They choose it in the character creator, as often as they like and wherever they are.

use super::*;

impl<S: Storage> Game<S> {
    /// Kept at once, and told to everyone who can see them.
    pub(super) fn change_look(&mut self, who: AccountId, tx: TxId, look: Look) -> Result<(), Refusal> {
        self.job_call(who)?;
        self.settle_clothes(who)?;
        let look = look.cleaned();
        let person = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        let was = person.look.replace(look);
        let id = person.id;
        let record = self.person_record(who).ok_or(Refusal::Gone)?;
        if let Err(e) = self.jobs.ledger_mut().commit(Batch { tx, entries: Vec::new(), records: vec![record] }) {
            self.people.get_mut(&who).ok_or(Refusal::Gone)?.look = was;
            log("saving a look", e);
            return Err(Refusal::Busy);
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
