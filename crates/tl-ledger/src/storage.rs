use crate::{derive_id, Asset, Entry, Holder};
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

/// What is known of a change that was saved before.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Applied {
    /// The entries, in their original order.
    Entries(Vec<Entry>),
    /// It is old and has given up its entries for daily totals. This is their [`digest`].
    Rolled(u128),
}

impl Applied {
    /// Whether it moved exactly this.
    pub fn is(&self, entries: &[Entry]) -> bool {
        match self {
            Self::Entries(e) => e == entries,
            Self::Rolled(d) => *d == digest(entries),
        }
    }
    /// Empty for one that has given them up.
    pub fn entries(&self) -> &[Entry] {
        match self {
            Self::Entries(e) => e,
            Self::Rolled(_) => &[],
        }
    }
}

/// Stands in for entries that are gone. The same on any machine and in any version.
pub fn digest(entries: &[Entry]) -> u128 {
    let mut text = String::new();
    for e in entries {
        text += &format!("{:032x} {} {} {}\n", e.holder.owner.0, e.holder.place, e.asset, e.amount);
    }
    derive_id(&text, &[])
}

/// What came to and went from one owner in a day. Things moved between their own places do not count.
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct DayTotal {
    /// Days since 1970.
    pub day: i64,
    /// `credits`, `items` or a bulk good, as [`DayTotal::what`] names it.
    pub what: String,
    pub came: i64,
    pub went: i64,
    /// How many changes these were.
    pub changes: i64,
}

/// Totals being added up, by owner, day and what.
pub type DayTotals = BTreeMap<(AccountId, i64, String), DayTotal>;

impl DayTotal {
    /// Items are counted together, since each is an asset of its own.
    pub fn what(asset: &Asset) -> String {
        match asset {
            Asset::Item(_) => "items".into(),
            other => other.to_string(),
        }
    }

    /// Adds one change to the totals of its day.
    pub fn add(totals: &mut DayTotals, day: i64, entries: &[Entry]) {
        let mut net: BTreeMap<(AccountId, String), i128> = BTreeMap::new();
        for e in entries {
            *net.entry((e.holder.owner, Self::what(&e.asset))).or_default() += i128::from(e.amount);
        }
        for ((owner, what), n) in net.into_iter().filter(|(_, n)| *n != 0) {
            let t = totals.entry((owner, day, what.clone())).or_insert(Self { day, what, came: 0, went: 0, changes: 0 });
            let n = i64::try_from(n).unwrap_or(if n < 0 { -i64::MAX } else { i64::MAX });
            *(if n > 0 { &mut t.came } else { &mut t.went }) = if n > 0 { t.came } else { t.went }.saturating_add(n.saturating_abs());
            t.changes += 1;
        }
    }
}

/// Durable storage, implemented by `tl-store`. The ledger has already checked each batch, and it is
/// the only writer: an implementation must stop a second process opening the same data.
///
/// Test an implementation with [`crate::conformance::check`].
pub trait Storage: Send {
    /// Saves the batch in one transaction and returns once it would survive a power cut, except in a
    /// store that says otherwise through [`Storage::written`].
    /// Adds the entries to the balances. Only the sum for each holder and asset is sure to fit in
    /// 64 bits: adding entries one at a time may overflow on the way. If `tx` was saved before, changes nothing at all.
    fn commit(&mut self, batch: &Batch) -> Result<Outcome, StorageError>;
    /// Every balance that is not zero, in any order.
    fn balances(&mut self) -> Result<Vec<(Holder, Asset, i64)>, StorageError>;
    /// Every `(key, value)` of this kind, in any order.
    fn records(&mut self, kind: &str) -> Result<Vec<(String, Vec<u8>)>, StorageError>;
    /// What was saved under `tx`, or `None` if it never was. True forever, also of a change that has
    /// been rolled up.
    fn applied(&mut self, tx: TxId) -> Result<Option<Applied>, StorageError>;
    /// The latest changes with an entry for `owner` that still have their entries, newest first.
    fn history(&mut self, owner: AccountId, limit: usize) -> Result<Vec<TxRecord>, StorageError>;
    /// Changes from now on belong to this day, counted from 1970. Does nothing unless it is later than
    /// any before. Changes made before the first call belong to the first day.
    fn start_day(&mut self, day: i64) -> Result<(), StorageError>;
    /// Turns the entries of at most `most` changes from before `day` into daily totals, oldest first,
    /// all in one transaction. Says how many; fewer than `most` means that none are left.
    /// Balances, records and what [`Storage::applied`] says of repeats stay as they are.
    fn roll_up(&mut self, day: i64, most: usize) -> Result<usize, StorageError>;
    /// An owner's daily totals, oldest first.
    fn totals(&mut self, owner: AccountId) -> Result<Vec<DayTotal>, StorageError>;
    /// Calls `f` with the id of every change ever saved.
    fn each_tx(&mut self, f: &mut dyn FnMut(TxId)) -> Result<(), StorageError>;
    /// [`Storage::start_day`] and then [`Storage::roll_up`], for housekeeping that nobody waits for.
    fn tidy(&mut self, day: i64, before: i64, most: usize) -> Result<usize, StorageError> {
        self.start_day(day)?;
        self.roll_up(before, most)
    }
    /// How many changes this store has taken since it was opened, and how many of them, in the same order, would
    /// survive a power cut. Both stay at nothing for one where a commit returns only when it would.
    fn queued(&self) -> u64 {
        0
    }
    fn written(&self) -> u64 {
        0
    }
    /// Waits until everything taken so far would survive a power cut. Fails at once if the disk does.
    fn flush(&mut self) -> Result<(), StorageError> {
        Ok(())
    }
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
    wait: std::time::Duration,
    /// The first change of each day, by place in `log`.
    days: BTreeMap<i64, usize>,
    /// Digests of changes that gave up their entries.
    rolled: BTreeMap<TxId, u128>,
    totals: DayTotals,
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
    /// Makes every commit take this long, as a slow disk does.
    pub fn slow(&self, each: std::time::Duration) {
        self.lock().wait = each;
    }
    /// How many batches have been saved.
    pub fn commits(&self) -> u64 {
        self.lock().commits
    }
    /// Everything saved besides property, by kind and key.
    pub fn all_records(&self) -> BTreeMap<(String, String), Vec<u8>> {
        self.lock().records.clone()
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
        let wait = self.lock().wait;
        std::thread::sleep(wait);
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

    fn applied(&mut self, tx: TxId) -> Result<Option<Applied>, StorageError> {
        let s = self.up()?;
        let known = |i: &usize| s.rolled.get(&tx).map_or_else(|| Applied::Entries(s.log[*i].entries.clone()), |d| Applied::Rolled(*d));
        Ok(s.by_tx.get(&tx).map(known))
    }

    fn start_day(&mut self, day: i64) -> Result<(), StorageError> {
        let mut s = self.up()?;
        let at = if s.days.is_empty() { 0 } else { s.log.len() };
        if s.days.keys().all(|d| *d < day) {
            s.days.insert(day, at);
        }
        Ok(())
    }

    fn roll_up(&mut self, day: i64, most: usize) -> Result<usize, StorageError> {
        let mut s = self.up()?;
        let Some(end) = s.days.range(day..).next().map(|(_, at)| *at) else { return Ok(0) };
        let old: Vec<usize> = (0..end).filter(|i| !s.log[*i].entries.is_empty()).take(most).collect();
        for i in &old {
            let day = *s.days.iter().rfind(|(_, at)| *at <= i).expect("the first day begins at the first change").0;
            let entries = std::mem::take(&mut s.log[*i].entries);
            let tx = s.log[*i].tx;
            s.rolled.insert(tx, digest(&entries));
            DayTotal::add(&mut s.totals, day, &entries);
        }
        Ok(old.len())
    }

    fn totals(&mut self, owner: AccountId) -> Result<Vec<DayTotal>, StorageError> {
        Ok(self.up()?.totals.iter().filter(|((o, ..), _)| *o == owner).map(|(_, t)| t.clone()).collect())
    }

    fn each_tx(&mut self, f: &mut dyn FnMut(TxId)) -> Result<(), StorageError> {
        self.up()?.by_tx.keys().copied().for_each(f);
        Ok(())
    }

    fn history(&mut self, owner: AccountId, limit: usize) -> Result<Vec<TxRecord>, StorageError> {
        let s = self.up()?;
        Ok(s.log.iter().rev().filter(|t| t.entries.iter().any(|e| e.holder.owner == owner)).take(limit).cloned().collect())
    }
}
