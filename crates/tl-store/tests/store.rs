mod common;

use common::folder;
use rusqlite::Connection;
use std::{fs, path::Path};
use tl_core::{AccountId, TxId};
use tl_ledger::{Asset, Batch, Entry, Holder, Outcome, RecordChange, Storage, MINT};
use tl_store::SqliteStore;

const ANN: AccountId = AccountId(1000);

fn pay(tx: u128, amount: i64) -> Batch {
    Batch {
        tx: TxId(tx),
        entries: Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), amount).to_vec(),
        records: vec![RecordChange::put("last", "tx", tx.to_string().into_bytes())],
    }
}

fn refusal(path: &Path) -> String {
    SqliteStore::open(path).err().expect("opening should have failed").0
}

/// Everything a save holds, as far as `ANN` and the kind `last` go.
fn contents(s: &mut SqliteStore) -> impl PartialEq + std::fmt::Debug {
    (s.balances().unwrap(), s.records("last").unwrap(), s.history(ANN, usize::MAX).unwrap())
}

#[test]
fn keeps_the_promises_of_storage() {
    let path = folder("conformance").join("save.db");
    tl_ledger::conformance::check(|| SqliteStore::open(&path).unwrap());
}

#[test]
fn second_open_fails_at_once() {
    let dir = folder("second_open");
    let path = dir.join("save.db");
    let mut first = SqliteStore::open(&path).unwrap();
    for other_name in [path.clone(), dir.join(".").join("save.db"), dir.join("..").join("second_open").join("save.db")] {
        let start = std::time::Instant::now();
        assert!(refusal(&other_name).contains("already open"));
        assert!(start.elapsed().as_secs() < 2);
    }
    // Being refused must not have loosened the first one's hold, for us or for other SQLite tools.
    assert!(refusal(&path).contains("already open"));
    let tool = Connection::open(&path).unwrap();
    tool.busy_timeout(std::time::Duration::ZERO).unwrap();
    assert!(tool.execute("DELETE FROM balance", []).is_err());
    drop(tool);
    first.commit(&pay(1, 5)).unwrap();
    drop(first);
    assert_eq!(SqliteStore::open(&path).unwrap().applied(TxId(1)).unwrap(), Some(pay(1, 5).entries));
}

#[test]
fn refuses_other_files_and_leaves_them_alone() {
    let dir = folder("refuses");
    let foreign = dir.join("foreign.db");
    Connection::open(&foreign).unwrap().execute_batch("PRAGMA journal_mode = WAL; CREATE TABLE t (x); INSERT INTO t VALUES (1)").unwrap();
    let newer = dir.join("newer.db");
    drop(SqliteStore::open(&newer).unwrap());
    Connection::open(&newer).unwrap().execute_batch("PRAGMA user_version = 999").unwrap();
    let text = dir.join("notes.txt");
    fs::write(&text, "milk, eggs. ".repeat(100)).unwrap();
    let empty = dir.join("empty.db");
    fs::write(&empty, "").unwrap();

    for (path, why) in [(&foreign, "not a Tamberlight save"), (&newer, "newer version"), (&text, "not a Tamberlight save"), (&empty, "not a Tamberlight save")] {
        let before = fs::read(path).unwrap();
        let message = refusal(path);
        assert!(message.contains(why), "{message}");
        assert_eq!(fs::read(path).unwrap(), before);
        for suffix in ["-wal", "-shm", "-journal"] {
            assert!(!beside(path, suffix).exists(), "{suffix} was created");
        }
    }

    // A log whose save has gone would be replayed into a new, empty save.
    let lost = dir.join("lost.db");
    fs::write(beside(&lost, "-wal"), "x").unwrap();
    assert!(refusal(&lost).contains("lost.db-wal"));
    assert!(!lost.exists());
}

fn beside(path: &Path, suffix: &str) -> std::path::PathBuf {
    path.with_file_name(format!("{}{suffix}", path.file_name().unwrap().to_str().unwrap()))
}

#[test]
fn migrates_an_older_file() {
    let dir = folder("migrates");
    for mode in ["delete", "wal"] {
        // Version 0 is a file with our mark and no tables, as a kill during creation leaves behind.
        let path = dir.join(mode);
        let old = Connection::open(&path).unwrap();
        old.execute_batch(&format!("PRAGMA journal_mode = {mode}; PRAGMA application_id = {}", 0x5461_6d62)).unwrap();
        drop(old);
        let mut s = SqliteStore::open(&path).unwrap();
        s.commit(&pay(1, 5)).unwrap();
        // The version must be in the raw header at once, not only in the log.
        assert_eq!(fs::read(&path).unwrap()[60..64], [0, 0, 0, 1]);
        drop(s);
        assert!(SqliteStore::open(&path).unwrap().applied(TxId(1)).unwrap().is_some());
    }
}

#[test]
fn a_balance_too_large_changes_nothing() {
    let path = folder("overflow").join("save.db");
    let mut s = SqliteStore::open(&path).unwrap();
    s.commit(&pay(1, i64::MAX)).unwrap();
    let before = contents(&mut s);
    let e = s.commit(&pay(2, 1)).unwrap_err();
    assert!(e.0.contains("too large"), "{e}");
    assert_eq!(contents(&mut s), before);
    assert_eq!(s.applied(TxId(2)).unwrap(), None);
    // Too large only on the way is fine, and the id refused above is still free.
    let mut there_and_back = pay(2, 1);
    there_and_back.entries.extend(Entry::credits(Holder::wallet(ANN), Holder::wallet(MINT), 2));
    assert_eq!(s.commit(&there_and_back).unwrap(), Outcome::Applied);
    let ann = s.balances().unwrap().into_iter().find(|(h, a, _)| h.owner == ANN && *a == Asset::Credits).unwrap();
    assert_eq!(ann.2, i64::MAX - 1);
}

#[test]
fn backup_is_an_equal_save() {
    let dir = folder("backup");
    let copy = dir.join("copy.db");
    let mut s = SqliteStore::open(dir.join("save.db")).unwrap();
    for n in 1..=50 {
        s.commit(&pay(n, n as i64)).unwrap();
    }
    let then = contents(&mut s);
    // Left by a backup that was killed.
    fs::write(dir.join("copy.db.partial"), "half a file").unwrap();
    s.backup(&copy).unwrap();
    s.commit(&pay(51, 1)).unwrap();
    assert!(s.backup(&copy).is_err(), "an earlier backup must not be overwritten");
    assert!(s.backup(dir.join("save.db")).is_err());

    let mut b = SqliteStore::open(&copy).unwrap();
    assert_eq!(contents(&mut b), then);
    assert_eq!(b.commit(&pay(50, 50)).unwrap(), Outcome::AlreadyApplied);
    assert_eq!(b.commit(&pay(51, 1)).unwrap(), Outcome::Applied);
    assert_eq!(contents(&mut b), contents(&mut s));
}

/// Run by hand: `cargo test -p tl-store --test store -- --ignored --nocapture`
#[test]
#[ignore = "slow; prints times instead of checking them"]
fn a_million_transactions() {
    let path = folder("million").join("save.db");
    drop(SqliteStore::open(&path).unwrap());
    let c = Connection::open(&path).unwrap();
    c.execute_batch(
        "PRAGMA synchronous = OFF; BEGIN;
         WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 1000000)
             INSERT INTO tx SELECT i, randomblob(16) FROM n;
         INSERT INTO entry SELECT seq, 0, zeroblob(16), 'wallet', 'credits', -1 FROM tx;
         INSERT INTO entry SELECT seq, 1, CAST(printf('%016d', seq % 1000) AS BLOB), 'wallet', 'credits', 1 FROM tx;
         COMMIT;",
    )
    .unwrap();
    let last = TxId(u128::from_be_bytes(c.query_row("SELECT id FROM tx WHERE seq = 500000", [], |r| r.get(0)).unwrap()));
    drop(c);

    let time = |what: &str, f: &mut dyn FnMut()| {
        let start = std::time::Instant::now();
        f();
        println!("{what}: {:?}", start.elapsed());
    };
    let mut store = None;
    time("open", &mut || store = Some(SqliteStore::open(&path).unwrap()));
    let mut s = store.unwrap();
    time("applied", &mut || assert_eq!(s.applied(last).unwrap().unwrap().len(), 2));
    time("history of the mint", &mut || assert_eq!(s.history(MINT, 50).unwrap().len(), 50));
    let someone = AccountId(u128::from_be_bytes(*b"0000000000000007"));
    time("history of a player", &mut || assert_eq!(s.history(someone, 50).unwrap().len(), 50));
    time("100 commits", &mut || (0..100).for_each(|n| assert_eq!(s.commit(&pay(n, 1)).unwrap(), Outcome::Applied)));
    time("backup", &mut || s.backup(path.with_extension("copy")).unwrap());
}
