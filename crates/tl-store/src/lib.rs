//! Saves the ledger and its records in one SQLite file.
//!
//! The promise: killing the server at any moment loses or duplicates nothing. Every batch is one
//! SQLite transaction, flushed to disk before [`Storage::commit`] returns. That covers a power cut
//! too, as far as the disk is honest about having flushed.

mod file;

use rusqlite::{backup::Backup, params, types::Type, Connection, OpenFlags, OptionalExtension, Row, TransactionBehavior};
use std::{
    collections::BTreeMap,
    fmt::Display,
    path::{Path, PathBuf},
    str::FromStr,
};
use tl_core::{AccountId, TxId};
use tl_ledger::{Asset, Batch, Entry, Holder, Outcome, Storage, StorageError, TxRecord};

/// Step `i` takes a file from version `i` to `i + 1`. Only ever add to the end.
const MIGRATIONS: &[&str] = &[include_str!("schema.sql")];
const NEWEST: i32 = MIGRATIONS.len() as i32;

pub struct SqliteStore {
    /// `None` after a failed commit, until the next call opens the file again.
    conn: Option<Connection>,
    path: PathBuf,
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
        let mut store = Self { conn: None, path, _lock: lock };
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

impl Storage for SqliteStore {
    fn commit(&mut self, batch: &Batch) -> Result<Outcome, StorageError> {
        let result = save(self.conn()?, batch);
        if result.is_err() {
            // After a failed write, memory and disk may disagree on what is saved. Opening the file
            // again settles it, so whoever asks `applied` next gets an answer that stays true.
            self.conn = None;
        }
        result.map_err(|e| error(&self.path, e))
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

    fn applied(&mut self, tx: TxId) -> Result<Option<Vec<Entry>>, StorageError> {
        self.read(|c| {
            let seq = c.prepare_cached("SELECT seq FROM tx WHERE id = ?1")?.query_row([id(tx.0)], |r| r.get(0)).optional()?;
            seq.map(|seq| entries(c, seq)).transpose()
        })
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
