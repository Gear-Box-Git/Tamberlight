//! The save file itself: telling ours from others, locking it, and creating it whole.

use crate::error;
use rusqlite::{Connection, OpenFlags};
use std::{
    ffi::OsString,
    fs::{self, File, OpenOptions, TryLockError},
    io::Read,
    path::{Path, PathBuf},
};
use tl_ledger::StorageError;

/// "Tamb", in SQLite's application id field.
pub const APPLICATION_ID: i32 = 0x5461_6d62;

/// Held on a separate file beside the save, for as long as the store is open. The system releases it
/// when the process ends, however it ends, so the lock file itself may stay behind and means nothing.
pub struct Lock(File);

impl Lock {
    pub fn take(save: &Path) -> Result<Self, StorageError> {
        let path = beside(save, ".lock");
        let file = OpenOptions::new().write(true).create(true).truncate(false).open(&path).map_err(|e| error(&path, e))?;
        match file.try_lock() {
            Ok(()) => Ok(Self(file)),
            Err(TryLockError::WouldBlock) => Err(error(save, "already open, probably in another running server")),
            Err(TryLockError::Error(e)) => Err(error(&path, e)),
        }
    }
}

impl Drop for Lock {
    fn drop(&mut self) {
        // Closing is not enough on Linux if another thread is starting a process at this moment:
        // the child briefly has a copy of the file, and the lock lasts until every copy is closed.
        let _ = self.0.unlock();
    }
}

/// `path` with `suffix` added to the file name.
pub fn beside(path: &Path, suffix: &str) -> PathBuf {
    let mut name = OsString::from(path);
    name.push(suffix);
    name.into()
}

/// The full path with links followed, so that every way of naming a save finds the same lock.
pub fn resolve(path: &Path) -> Result<PathBuf, StorageError> {
    if path.exists() {
        return path.canonicalize().map_err(|e| error(path, e));
    }
    let name = path.file_name().ok_or_else(|| error(path, "not a file name"))?;
    let dir = match path.parent() {
        Some(p) if !p.as_os_str().is_empty() => p,
        _ => Path::new("."),
    };
    Ok(dir.canonicalize().map_err(|e| error(dir, e))?.join(name))
}

/// Refuses a file that is not a save or is from a newer version. Reads the raw header, because
/// SQLite may change a file just by opening it. Call with the lock held: closing any handle to a
/// file on Linux drops the locks SQLite holds on it in this process.
pub fn check_header(path: &Path, newest: i32) -> Result<(), StorageError> {
    let mut head = Vec::new();
    File::open(path).and_then(|f| f.take(100).read_to_end(&mut head)).map_err(|e| error(path, e))?;
    if head.len() < 100 || !head.starts_with(b"SQLite format 3\0") || int(&head, 68) != APPLICATION_ID {
        return Err(error(path, "not a Tamberlight save; it was left as it is"));
    }
    check_version(path, int(&head, 60), newest)
}

pub fn check_version(path: &Path, version: i32, newest: i32) -> Result<(), StorageError> {
    if (0..=newest).contains(&version) {
        return Ok(());
    }
    Err(error(path, format!("saved by a newer version of the server (format {version}, this server knows up to {newest})")))
}

fn int(head: &[u8], at: usize) -> i32 {
    i32::from_be_bytes([head[at], head[at + 1], head[at + 2], head[at + 3]])
}

pub fn connect(path: &Path, extra: OpenFlags) -> rusqlite::Result<Connection> {
    Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NO_MUTEX | extra)
}

/// Makes a new file that appears under its name only once it is complete and on disk.
/// The file must not exist yet.
pub fn create(path: &Path, fill: impl FnOnce(&mut Connection) -> rusqlite::Result<()>) -> Result<(), StorageError> {
    // SQLite would replay a journal left by a lost file into the new one.
    for old in [path.to_owned(), beside(path, "-wal"), beside(path, "-journal")] {
        if old.symlink_metadata().is_ok() {
            return Err(error(path, format!("will not write a new file while {} exists", old.display())));
        }
    }
    let partial = beside(path, ".partial");
    if partial.symlink_metadata().is_ok() {
        fs::remove_file(&partial).map_err(|e| error(&partial, e))?;
    }
    let fail = |e| error(&partial, e);
    let mut conn = connect(&partial, OpenFlags::SQLITE_OPEN_CREATE).map_err(fail)?;
    // An unfinished file is thrown away, so it needs no journal, and it is flushed once below.
    conn.execute_batch("PRAGMA journal_mode = OFF; PRAGMA synchronous = OFF").map_err(fail)?;
    fill(&mut conn).map_err(fail)?;
    conn.close().map_err(|(_, e)| fail(e))?;
    // Windows can only flush a file that is open for writing.
    OpenOptions::new().write(true).open(&partial).and_then(|f| f.sync_all()).map_err(|e| error(&partial, e))?;
    fs::rename(&partial, path).map_err(|e| error(path, e))?;
    sync_dir(path)
}

/// On Linux a new file's name is only safe once its folder is flushed. Windows has no such call.
pub fn sync_dir(path: &Path) -> Result<(), StorageError> {
    if cfg!(unix) {
        if let Some(dir) = path.parent() {
            File::open(dir).and_then(|d| d.sync_all()).map_err(|e| error(dir, e))?;
        }
    }
    Ok(())
}
