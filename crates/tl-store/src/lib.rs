//! Saves the ledger and its records in one SQLite file.
//!
//! The promise: killing the server at any moment loses or duplicates nothing. Every batch is one
//! SQLite transaction, flushed to disk before [`Storage::commit`] returns. That covers a power cut
//! too, as far as the disk is honest about having flushed.
//!
//! A flush can take seconds on a busy machine. The server therefore keeps this in a `tl_ledger::Behind`, which
//! writes in a second thread, and tells players that something is done only once it is flushed.

mod file;

use rusqlite::{backup::Backup, params, types::Type, Connection, OpenFlags, OptionalExtension, Row, TransactionBehavior};
use std::{
    collections::BTreeMap,
    fmt::Display,
    path::{Path, PathBuf},
    str::FromStr,
};
use tl_core::{AccountId, TxId};
use tl_ledger::{digest, Applied, Asset, Batch, DayTotal, DayTotals, Entry, Holder, Outcome, Storage, StorageError, TxRecord};

/// Step `i` takes a file from version `i` to `i + 1`. Only ever add to the end.
const MIGRATIONS: &[&str] = &[include_str!("schema.sql"), include_str!("history.sql")];
const NEWEST: i32 = MIGRATIONS.len() as i32;

pub struct SqliteStore {
    /// `None` after a failed commit, until the next call opens the file again.
    conn: Option<Connection>,
    path: PathBuf,
    /// For tests: how much longer each commit takes, as on a slow disk.
    pub slowed: std::time::Duration,
    // Last, so that the file is closed before the lock goes.
    _lock: file::Lock,
}

impl SqliteStore {
    /// Opens a save, or starts an empty one if there is no file. Fails at once if it is already
    /// open anywhere, and leaves a file alone if it is not a save or comes from a newer version.
    pub fn open(path: impl AsRef<Path>) -> Result<Self, StorageError> {
        let path = file::resolve(path.as_ref())?;
        let lock = file::Lock::take(&path)?;
        if !path.exists() {
            file::create(&path, |c| c.pragma_update(None, "application_id", file::APPLICATION_ID))?;
        }
        let mut store = Self { conn: None, path, slowed: std::time::Duration::ZERO, _lock: lock };
        store.conn()?;
        Ok(store)
    }

    /// Writes a complete copy to `to`, which must not exist yet and can be opened like any save.
    /// It holds exactly the commits made so far. Commits wait until it is done.
    pub fn backup(&mut self, to: impl AsRef<Path>) -> Result<(), StorageError> {
        let to = file::resolve(to.as_ref())?;
        let conn = self.conn()?;
        file::create(&to, |copy| {
            // All pages in one step, so no commit can come in between.
            Backup::new(conn, copy)?.run_to_completion(i32::MAX, std::time::Duration::ZERO, None)
        })
    }

    fn conn(&mut self) -> Result<&mut Connection, StorageError> {
        let conn = match self.conn.take() {
            Some(c) => c,
            None => connect(&self.path)?,
        };
        Ok(self.conn.insert(conn))
    }

    fn read<T>(&mut self, f: impl FnOnce(&Connection) -> rusqlite::Result<T>) -> Result<T, StorageError> {
        f(self.conn()?).map_err(|e| error(&self.path, e))
    }
}

fn error(path: &Path, e: impl Display) -> StorageError {
    StorageError(format!("{}: {e}", path.display()))
}

fn connect(path: &Path) -> Result<Connection, StorageError> {
    file::check_header(path, NEWEST)?;
    let fail = |e| error(path, e);
    let mut conn = file::connect(path, OpenFlags::empty()).map_err(fail)?;
    conn.busy_timeout(std::time::Duration::ZERO).map_err(fail)?;
    // Our lock file does not stop other SQLite tools; exclusive mode does.
    conn.execute_batch("PRAGMA locking_mode = EXCLUSIVE; PRAGMA synchronous = FULL").map_err(fail)?;
    migrate(&mut conn, path)?;
    set_journal(&conn, "wal").map_err(fail)?;
    // A killed server may have written a commit without flushing it. We can read it, so before
    // telling anyone it is saved, flush it: a checkpoint flushes the log and then the file.
    let busy: i64 = conn.query_row("PRAGMA wal_checkpoint(TRUNCATE)", [], |r| r.get(0)).map_err(fail)?;
    if busy != 0 {
        return Err(error(path, "in use by another program"));
    }
    file::sync_dir(path)?;
    Ok(conn)
}

fn migrate(conn: &mut Connection, path: &Path) -> Result<(), StorageError> {
    let fail = |e| error(path, e);
    let version: i32 = conn.query_row("PRAGMA user_version", [], |r| r.get(0)).map_err(fail)?;
    file::check_version(path, version, NEWEST)?;
    if version == NEWEST {
        return Ok(());
    }
    // Not in WAL mode, so that the new version is in the file header, where `check_header` looks,
    // from the moment it counts. Truncating is flushed, so an old journal cannot come back later.
    set_journal(conn, "truncate").map_err(fail)?;
    let tx = conn.transaction_with_behavior(TransactionBehavior::Immediate).map_err(fail)?;
    for step in &MIGRATIONS[version as usize..] {
        tx.execute_batch(step).map_err(fail)?;
    }
    tx.pragma_update(None, "user_version", NEWEST).map_err(fail)?;
    tx.commit().map_err(fail)
}

/// SQLite answers with the mode it ended up in, which may not be the one asked for.
fn set_journal(conn: &Connection, mode: &str) -> rusqlite::Result<()> {
    let got: String = conn.query_row(&format!("PRAGMA journal_mode = {mode}"), [], |r| r.get(0))?;
    if got == mode {
        Ok(())
    } else {
        Err(other(format!("journal mode is {got}, not {mode}")))
    }
}

fn other(e: impl Into<Box<dyn std::error::Error + Send + Sync>>) -> rusqlite::Error {
    rusqlite::Error::ToSqlConversionFailure(e.into())
}

fn id(n: u128) -> [u8; 16] {
    n.to_be_bytes()
}

fn save(conn: &mut Connection, batch: &Batch) -> rusqlite::Result<Outcome> {
    let tx = conn.transaction_with_behavior(TransactionBehavior::Immediate)?;
    if tx.prepare_cached("INSERT INTO tx (id) VALUES (?1) ON CONFLICT (id) DO NOTHING")?.execute([id(batch.tx.0)])? == 0 {
        return Ok(Outcome::AlreadyApplied);
    }
    let seq = tx.last_insert_rowid();
    // Added up first, so that only a final balance can be too large, not a step on the way.
    let mut changes: BTreeMap<(&Holder, &Asset), i128> = BTreeMap::new();
    for (n, e) in batch.entries.iter().enumerate() {
        tx.prepare_cached("INSERT INTO entry (seq, n, owner, place, asset, amount) VALUES (?1, ?2, ?3, ?4, ?5, ?6)")?.execute(params![
            seq,
            n as i64,
            id(e.holder.owner.0),
            e.holder.place.to_string(),
            e.asset.to_string(),
            e.amount
        ])?;
        *changes.entry((&e.holder, &e.asset)).or_default() += i128::from(e.amount);
    }
    for ((holder, asset), change) in changes {
        let (owner, place, name) = (id(holder.owner.0), holder.place.to_string(), asset.to_string());
        let old: Option<i64> = tx
            .prepare_cached("SELECT amount FROM balance WHERE owner = ?1 AND place = ?2 AND asset = ?3")?
            .query_row(params![owner, place, name], |r| r.get(0))
            .optional()?;
        let total = i64::try_from(i128::from(old.unwrap_or(0)) + change).map_err(|_| other(format!("balance of {holder:?} in {asset:?} is too large")))?;
        if total == 0 {
            tx.prepare_cached("DELETE FROM balance WHERE owner = ?1 AND place = ?2 AND asset = ?3")?.execute(params![owner, place, name])?;
        } else {
            tx.prepare_cached("INSERT OR REPLACE INTO balance (owner, place, asset, amount) VALUES (?1, ?2, ?3, ?4)")?.execute(params![owner, place, name, total])?;
        }
    }
    for r in &batch.records {
        match &r.value {
            Some(v) => tx.prepare_cached("INSERT OR REPLACE INTO record (kind, key, value) VALUES (?1, ?2, ?3)")?.execute(params![r.kind, r.key, v])?,
            None => tx.prepare_cached("DELETE FROM record WHERE kind = ?1 AND key = ?2")?.execute(params![r.kind, r.key])?,
        };
    }
    tx.commit()?;
    Ok(Outcome::Applied)
}

fn parse<T: FromStr<Err: std::error::Error + Send + Sync + 'static>>(row: &Row, at: usize) -> rusqlite::Result<T> {
    row.get_ref(at)?.as_str()?.parse().map_err(|e| rusqlite::Error::FromSqlConversionFailure(at, Type::Text, Box::new(e)))
}

/// Reads the columns `owner, place, asset, amount`.
fn read_entry(row: &Row) -> rusqlite::Result<Entry> {
    let owner = AccountId(u128::from_be_bytes(row.get(0)?));
    Ok(Entry { holder: Holder::new(owner, parse(row, 1)?), asset: parse(row, 2)?, amount: row.get(3)? })
}

fn entries(conn: &Connection, seq: i64) -> rusqlite::Result<Vec<Entry>> {
    conn.prepare_cached("SELECT owner, place, asset, amount FROM entry WHERE seq = ?1 ORDER BY n")?.query_map([seq], read_entry)?.collect()
}

fn start_day(conn: &Connection, day: i64) -> rusqlite::Result<()> {
    // The first day begins at the first change. One already begun is not written again.
    let later: bool = conn.prepare_cached("SELECT ?1 > coalesce((SELECT max(day) FROM day), ?1 - 1)")?.query_row([day], |r| r.get(0))?;
    if later {
        conn.execute("INSERT INTO day SELECT ?1, CASE WHEN EXISTS (SELECT 1 FROM day) THEN coalesce((SELECT max(seq) FROM tx), 0) + 1 ELSE 0 END", [day])?;
    }
    Ok(())
}

fn roll_up(conn: &mut Connection, day: i64, most: usize) -> rusqlite::Result<usize> {
    let tx = conn.transaction_with_behavior(TransactionBehavior::Immediate)?;
    let end: Option<i64> = tx.prepare_cached("SELECT min(seq) FROM day WHERE day >= ?1")?.query_row([day], |r| r.get(0))?;
    let Some(end) = end else { return Ok(0) };
    let old: Vec<i64> = {
        let mut q = tx.prepare_cached("SELECT DISTINCT seq FROM entry WHERE seq < ?1 ORDER BY seq LIMIT ?2")?;
        let rows = q.query_map(params![end, i64::try_from(most).unwrap_or(i64::MAX)], |r| r.get(0))?;
        rows.collect::<rusqlite::Result<_>>()?
    };
    let mut totals = DayTotals::new();
    for seq in &old {
        let of: i64 = tx.prepare_cached("SELECT day FROM day WHERE seq <= ?1 ORDER BY seq DESC, day DESC LIMIT 1")?.query_row([seq], |r| r.get(0))?;
        let entries = entries(&tx, *seq)?;
        DayTotal::add(&mut totals, of, &entries);
        tx.prepare_cached("UPDATE tx SET digest = ?2 WHERE seq = ?1")?.execute(params![seq, id(digest(&entries))])?;
        tx.prepare_cached("DELETE FROM entry WHERE seq = ?1")?.execute([seq])?;
    }
    for ((owner, ..), t) in totals {
        let was: Option<(i64, i64, i64)> = tx
            .prepare_cached("SELECT came, went, changes FROM day_total WHERE owner = ?1 AND day = ?2 AND what = ?3")?
            .query_row(params![id(owner.0), t.day, t.what], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
            .optional()?;
        let was = was.unwrap_or_default();
        tx.prepare_cached("INSERT OR REPLACE INTO day_total (owner, day, what, came, went, changes) VALUES (?1, ?2, ?3, ?4, ?5, ?6)")?.execute(params![
            id(owner.0),
            t.day,
            t.what,
            was.0.saturating_add(t.came),
            was.1.saturating_add(t.went),
            was.2 + t.changes
        ])?;
    }
    if !old.is_empty() {
        tx.commit()?;
    }
    Ok(old.len())
}

impl SqliteStore {
    /// Writes with `f`. After a failed write, memory and disk may disagree on what is saved. Opening the
    /// file again settles it, so whoever asks `applied` next gets an answer that stays true.
    fn write<T>(&mut self, f: impl FnOnce(&mut Connection) -> rusqlite::Result<T>) -> Result<T, StorageError> {
        let result = f(self.conn()?);
        if result.is_err() {
            self.conn = None;
        }
        result.map_err(|e| error(&self.path, e))
    }
}

impl Storage for SqliteStore {
    fn commit(&mut self, batch: &Batch) -> Result<Outcome, StorageError> {
        std::thread::sleep(self.slowed);
        self.write(|c| save(c, batch))
    }

    fn balances(&mut self) -> Result<Vec<(Holder, Asset, i64)>, StorageError> {
        self.read(|c| {
            c.prepare_cached("SELECT owner, place, asset, amount FROM balance")?
                .query_map([], |r| read_entry(r).map(|e| (e.holder, e.asset, e.amount)))?
                .collect()
        })
    }

    fn records(&mut self, kind: &str) -> Result<Vec<(String, Vec<u8>)>, StorageError> {
        self.read(|c| c.prepare_cached("SELECT key, value FROM record WHERE kind = ?1")?.query_map([kind], |r| Ok((r.get(0)?, r.get(1)?)))?.collect())
    }

    fn applied(&mut self, tx: TxId) -> Result<Option<Applied>, StorageError> {
        self.read(|c| {
            let row: Option<(i64, Option<[u8; 16]>)> = c.prepare_cached("SELECT seq, digest FROM tx WHERE id = ?1")?.query_row([id(tx.0)], |r| Ok((r.get(0)?, r.get(1)?))).optional()?;
            let known = |(seq, digest): (i64, Option<[u8; 16]>)| digest.map_or_else(|| entries(c, seq).map(Applied::Entries), |d| Ok(Applied::Rolled(u128::from_be_bytes(d))));
            row.map(known).transpose()
        })
    }

    fn start_day(&mut self, day: i64) -> Result<(), StorageError> {
        self.write(|c| start_day(c, day))
    }

    fn roll_up(&mut self, day: i64, most: usize) -> Result<usize, StorageError> {
        self.write(|c| roll_up(c, day, most))
    }

    fn totals(&mut self, owner: AccountId) -> Result<Vec<DayTotal>, StorageError> {
        self.read(|c| {
            c.prepare_cached("SELECT day, what, came, went, changes FROM day_total WHERE owner = ?1 ORDER BY day, what")?
                .query_map([id(owner.0)], |r| Ok(DayTotal { day: r.get(0)?, what: r.get(1)?, came: r.get(2)?, went: r.get(3)?, changes: r.get(4)? }))?
                .collect()
        })
    }

    fn each_tx(&mut self, f: &mut dyn FnMut(TxId)) -> Result<(), StorageError> {
        self.read(|c| c.prepare_cached("SELECT id FROM tx")?.query_map([], |r| r.get(0))?.try_for_each(|r| r.map(|id| f(TxId(u128::from_be_bytes(id))))))
    }

    fn history(&mut self, owner: AccountId, limit: usize) -> Result<Vec<TxRecord>, StorageError> {
        let limit = i64::try_from(limit).unwrap_or(i64::MAX);
        self.read(|c| {
            let sql = "SELECT seq, id FROM tx JOIN (SELECT DISTINCT seq FROM entry WHERE owner = ?1 ORDER BY seq DESC LIMIT ?2) USING (seq) ORDER BY seq DESC";
            c.prepare_cached(sql)?
                .query_map(params![id(owner.0), limit], |r| Ok(TxRecord { tx: TxId(u128::from_be_bytes(r.get(1)?)), entries: entries(c, r.get(0)?)? }))?
                .collect()
        })
    }
}
