use crate::{Asset, Entry, Holder};
use std::{
    collections::BTreeMap,
    fmt,
    sync::{Arc, Mutex},
};
use tl_core::{AccountId, TxId};

/// A saved document that belongs with a change, such as a job's stage or a crate's position.
/// `value: None` deletes it.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RecordChange {
    pub kind: String,
    pub key: String,
    pub value: Option<Vec<u8>>,
}

impl RecordChange {
    pub fn put(kind: &str, key: impl Into<String>, value: Vec<u8>) -> Self {
        Self { kind: kind.to_owned(), key: key.into(), value: Some(value) }
    }
    pub fn delete(kind: &str, key: impl Into<String>) -> Self {
        Self { kind: kind.to_owned(), key: key.into(), value: None }
    }
}

/// Everything one change saves. All of it lands or none of it does.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Batch {
    pub tx: TxId,
    /// May be empty, for saving records alone.
    pub entries: Vec<Entry>,
    pub records: Vec<RecordChange>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Outcome {
    Applied,
    /// This `TxId` was saved before. Nothing changed, records included.
    AlreadyApplied,
}

/// The disk or database failed. Says nothing about whether the change was saved.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct StorageError(pub String);

impl fmt::Display for StorageError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "storage failed: {}", self.0)
    }
}
impl std::error::Error for StorageError {}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TxRecord {
    pub tx: TxId,
    pub entries: Vec<Entry>,
}

/// Durable storage, implemented by `tl-store`. The ledger has already checked each batch, and it is
/// the only writer: an implementation must stop a second process opening the same data.
///
/// Test an implementation with [`crate::conformance::check`].
pub trait Storage: Send {
    /// Saves the batch in one transaction and returns once it would survive a power cut.
    /// Adds the entries to the balances. Only the sum for each holder and asset is sure to fit in
    /// 64 bits: adding entries one at a time may overflow on the way. If `tx` was saved before, changes nothing at all.
    fn commit(&mut self, batch: &Batch) -> Result<Outcome, StorageError>;
    /// Every balance that is not zero, in any order.
    fn balances(&mut self) -> Result<Vec<(Holder, Asset, i64)>, StorageError>;
    /// Every `(key, value)` of this kind, in any order.
    fn records(&mut self, kind: &str) -> Result<Vec<(String, Vec<u8>)>, StorageError>;
    /// The entries saved under `tx`, in their original order, or `None` if it was never saved.
    fn applied(&mut self, tx: TxId) -> Result<Option<Vec<Entry>>, StorageError>;
    /// The latest changes with an entry for `owner`, newest first.
    fn history(&mut self, owner: AccountId, limit: usize) -> Result<Vec<TxRecord>, StorageError>;
}

/// How [`MemoryStorage`] should fail, to test crashes.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Fault {
    /// The commit is lost and the store goes down.
    BeforeCommit,
    /// The commit is saved, but the caller is told it failed and the store goes down.
    AfterCommit,
    /// The commit is saved and the store stays up, but the caller is told it failed.
    LostReply,
}

#[derive(Default)]
struct Saved {
    log: Vec<TxRecord>,
    by_tx: BTreeMap<TxId, usize>,
    balances: BTreeMap<(Holder, Asset), i64>,
    records: BTreeMap<(String, String), Vec<u8>>,
    fault: Option<(u64, Fault)>,
    commits: u64,
    down: bool,
}

/// Keeps everything in memory, for tests and tools. Clones share the same data, so a clone taken
/// before a pretend crash is the disk that survives it.
#[derive(Clone, Default)]
pub struct MemoryStorage(Arc<Mutex<Saved>>);

impl MemoryStorage {
    pub fn new() -> Self {
        Self::default()
    }
    /// Fails the commit that comes after `skip` more successful ones. Every call then fails until
    /// [`MemoryStorage::restart`].
    pub fn fail_after(&self, skip: u64, fault: Fault) {
        let mut s = self.lock();
        s.fault = Some((s.commits + skip, fault));
    }
    /// Clears any fault, as if the machine came back up.
    pub fn restart(&self) {
        let mut s = self.lock();
        s.fault = None;
        s.down = false;
    }
    /// How many batches have been saved.
    pub fn commits(&self) -> u64 {
        self.lock().commits
    }
    fn lock(&self) -> std::sync::MutexGuard<'_, Saved> {
        self.0.lock().expect("a test panicked while holding the store")
    }
    fn up(&self) -> Result<std::sync::MutexGuard<'_, Saved>, StorageError> {
        let s = self.lock();
        if s.down { Err(StorageError("down".into())) } else { Ok(s) }
    }
}

impl Storage for MemoryStorage {
    fn commit(&mut self, batch: &Batch) -> Result<Outcome, StorageError> {
        let mut s = self.up()?;
        if s.by_tx.contains_key(&batch.tx) {
            return Ok(Outcome::AlreadyApplied);
        }
        let fault = s.fault.filter(|(at, _)| *at == s.commits).map(|(_, f)| f);
        s.down = matches!(fault, Some(Fault::BeforeCommit | Fault::AfterCommit));
        if fault == Some(Fault::BeforeCommit) {
            return Err(StorageError("lost before saving".into()));
        }
        let mut net: BTreeMap<_, i128> = BTreeMap::new();
        for e in &batch.entries {
            *net.entry((e.holder.clone(), e.asset.clone())).or_default() += i128::from(e.amount);
        }
        for (key, change) in net {
            let total = i128::from(s.balances.get(&key).copied().unwrap_or(0)) + change;
            let total = i64::try_from(total).map_err(|_| StorageError("balance out of range".into()))?;
            if total == 0 {
                s.balances.remove(&key);
            } else {
                s.balances.insert(key, total);
            }
        }
        for r in &batch.records {
            let key = (r.kind.clone(), r.key.clone());
            match &r.value {
                Some(v) => s.records.insert(key, v.clone()),
                None => s.records.remove(&key),
            };
        }
        let at = s.log.len();
        s.by_tx.insert(batch.tx, at);
        s.log.push(TxRecord { tx: batch.tx, entries: batch.entries.clone() });
        s.commits += 1;
        if fault.is_some() {
            return Err(StorageError("lost after saving".into()));
        }
        Ok(Outcome::Applied)
    }

    fn balances(&mut self) -> Result<Vec<(Holder, Asset, i64)>, StorageError> {
        Ok(self.up()?.balances.iter().map(|((h, a), n)| (h.clone(), a.clone(), *n)).collect())
    }

    fn records(&mut self, kind: &str) -> Result<Vec<(String, Vec<u8>)>, StorageError> {
        Ok(self.up()?.records.iter().filter(|((k, _), _)| k == kind).map(|((_, key), v)| (key.clone(), v.clone())).collect())
    }

    fn applied(&mut self, tx: TxId) -> Result<Option<Vec<Entry>>, StorageError> {
        let s = self.up()?;
        Ok(s.by_tx.get(&tx).map(|i| s.log[*i].entries.clone()))
    }

    fn history(&mut self, owner: AccountId, limit: usize) -> Result<Vec<TxRecord>, StorageError> {
        let s = self.up()?;
        Ok(s.log.iter().rev().filter(|t| t.entries.iter().any(|e| e.holder.owner == owner)).take(limit).cloned().collect())
    }
}
