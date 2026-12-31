//! Moving property to another server, which keeps its own ledger. Nothing is lost or doubled if
//! either stops at any moment.
//!
//! 1. [`send`] takes everything out of this ledger and keeps the parcel, in one change.
//! 2. The other server puts it in with [`Parcel::open`]. Doing it twice is fine.
//! 3. When that has succeeded, [`delivered`] throws this server's copy away.
//!
//! After a restart, send every parcel in [`waiting`] again. A server that cannot take one says so
//! with [`Parcel::refuse`], after which it can never open it, and the sender may
//! [`Parcel::take_back`].
//!
//! What has left a ledger is owed by [`AWAY`] there, and what arrived is owed by it here, so
//! each ledger still adds up, and with nothing on the way the `AWAY` of all of them sum to nothing.

use crate::{derive_id, Asset, Batch, Entry, Holder, Ledger, LedgerError, Outcome, RecordChange, Storage, AWAY};
use serde::{Deserialize, Serialize};
use tl_core::TxId;

pub const KIND_PARCEL: &str = "parcel";

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Parcel {
    /// Never used for another parcel, by any server.
    pub id: TxId,
    /// Which server it is for.
    pub to: String,
    pub holdings: Vec<(Holder, Asset, i64)>,
    /// Kind, key and value of each saved document that goes with it.
    pub records: Vec<(String, String, Vec<u8>)>,
}

/// Takes `holdings` and `records` out of this ledger, to be delivered. Repeating an `id` that was
/// sent before does nothing.
pub fn send<S: Storage>(ledger: &mut Ledger<S>, parcel: &Parcel) -> Result<Outcome, LedgerError> {
    parcel.check()?;
    let mut records: Vec<_> = parcel.records.iter().map(|(kind, key, _)| RecordChange::delete(kind, key)).collect();
    records.push(RecordChange::put(KIND_PARCEL, name(parcel.id), serde_json::to_vec(parcel).expect("plain data")));
    ledger.commit(Batch { tx: parcel.tx("out"), entries: parcel.entries(false), records })
}

/// Everything sent and not yet known to have arrived.
pub fn waiting<S: Storage>(ledger: &mut Ledger<S>) -> Result<Vec<Parcel>, LedgerError> {
    let rows = ledger.records(KIND_PARCEL)?;
    // One that cannot be read holds somebody's property: say so rather than skip it.
    rows.iter().map(|(id, bytes)| serde_json::from_slice(bytes).map_err(|e| LedgerError::Storage(crate::StorageError(format!("parcel {id}: {e}"))))).collect()
}

/// The other server has it.
pub fn delivered<S: Storage>(ledger: &mut Ledger<S>, id: TxId) -> Result<Outcome, LedgerError> {
    let tx = TxId(derive_id("parcel.delivered", &[id.0]));
    ledger.commit(Batch { tx, entries: Vec::new(), records: vec![RecordChange::delete(KIND_PARCEL, name(id))] })
}

fn name(id: TxId) -> String {
    format!("{:032x}", id.0)
}

impl Parcel {
    fn tx(&self, step: &str) -> TxId {
        TxId(derive_id(&format!("parcel.{step}"), &[self.id.0]))
    }

    fn entries(&self, arriving: bool) -> Vec<Entry> {
        let away = Holder::wallet(AWAY);
        let moves = self.holdings.iter().flat_map(|(h, asset, n)| {
            let (from, to) = if arriving { (&away, h) } else { (h, &away) };
            Entry::transfer(from.clone(), to.clone(), asset.clone(), *n)
        });
        moves.collect()
    }

    /// An empty one would look the same opened and refused.
    fn check(&self) -> Result<(), LedgerError> {
        if self.holdings.is_empty() { Err(LedgerError::NothingSent) } else { Ok(()) }
    }

    fn unpack(&self) -> Vec<RecordChange> {
        self.records.iter().map(|(kind, key, value)| RecordChange::put(kind, key.clone(), value.clone())).collect()
    }

    /// Puts everything into this ledger. Opening it again does nothing. Fails with
    /// [`LedgerError::TxReused`] if this server refused it.
    pub fn open<S: Storage>(&self, ledger: &mut Ledger<S>) -> Result<Outcome, LedgerError> {
        self.check()?;
        ledger.commit(Batch { tx: self.tx("in"), entries: self.entries(true), records: self.unpack() })
    }

    /// Makes sure this server never opens it. Fails with [`LedgerError::TxReused`] if it has.
    pub fn refuse<S: Storage>(&self, ledger: &mut Ledger<S>) -> Result<Outcome, LedgerError> {
        self.check()?;
        ledger.commit(Batch { tx: self.tx("in"), entries: Vec::new(), records: Vec::new() })
    }

    /// Puts everything back where it was. Only once the other server has refused it.
    pub fn take_back<S: Storage>(&self, ledger: &mut Ledger<S>) -> Result<Outcome, LedgerError> {
        let mut records = self.unpack();
        records.push(RecordChange::delete(KIND_PARCEL, name(self.id)));
        ledger.commit(Batch { tx: self.tx("back"), entries: self.entries(true), records })
    }
}
