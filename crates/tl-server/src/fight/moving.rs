//! What fighters take along to another server, and what keeps them on this one.

use super::*;

/// What the law knows of somebody on their way from another server, until it is in the book here.
pub const KIND_PAPERS: &str = "law_papers";

impl Fight {
    /// Whether the law here still wants something of them.
    pub fn law_holds(&self, who: AccountId, now: u64) -> bool {
        self.law.holds(who, now as i64)
    }

    /// Whether a pack of theirs lies about here.
    pub fn left_a_pack(&self, who: AccountId) -> bool {
        self.remains.iter().any(|r| r.owner == who)
    }

    /// Kind, key and value, as a parcel carries them.
    pub fn papers(&self, who: AccountId) -> (String, String, Vec<u8>) {
        (KIND_PAPERS.into(), key(who), serde_json::to_vec(&self.law.papers(who)).expect("plain data"))
    }

    /// They and these things of theirs have left for another server.
    pub fn moved_away(&mut self, who: AccountId, items: &[ItemId]) {
        self.fighters.remove(&who);
        self.alarm.remove(&who);
        self.law.moved_away(who);
        items.iter().for_each(|i| drop(self.used.remove(i)));
    }

    /// Takes in what has come with people from another server, also if this one stopped half way.
    pub fn moved_in(&mut self, h: &mut Here) -> Result<(), String> {
        for (k, v) in h.books.rows(made::KIND_GEAR).map_err(|e| e.to_string())? {
            let item = u128::from_str_radix(&k, 16).map(ItemId).map_err(|e| format!("gear: {e}"))?;
            if let std::collections::btree_map::Entry::Vacant(new) = self.used.entry(item) {
                new.insert(serde_json::from_slice(&v).map_err(|e| format!("gear: {e}"))?);
            }
        }
        let rows = h.books.rows(KIND_PAPERS).map_err(|e| e.to_string())?;
        if rows.is_empty() {
            return Ok(());
        }
        let mut records = Vec::new();
        for (k, v) in rows {
            let who = u128::from_str_radix(&k, 16).map(AccountId).map_err(|e| format!("papers: {e}"))?;
            self.law.moved_in(who, serde_json::from_slice(&v).map_err(|e| format!("papers: {e}"))?);
            records.push(RecordChange::delete(KIND_PAPERS, k));
        }
        records.push(self.law_record());
        h.books.commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records }).map(drop).map_err(|e| e.to_string())
    }
}
