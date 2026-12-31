//! Kills a process that is busy saving, over and over, and checks what it left on disk.
//!
//! This shows that a killed server loses and doubles nothing. It does not show that a power cut is
//! safe: the system keeps what a killed process wrote, flushed or not. For that we rely on SQLite
//! flushing each commit (`synchronous = FULL`) and on the disk doing as it is told.

mod common;

use rand::Rng;
use std::{
    collections::BTreeMap,
    io::{BufRead, BufReader, Write},
    path::Path,
    process::{Child, Command, Stdio},
    sync::mpsc::{channel, Receiver},
    thread::sleep,
    time::{Duration, Instant},
};
use tl_core::{AccountId, TxId};
use tl_ledger::{Asset, Batch, Entry, Holder, Outcome, RecordChange, Storage, TxRecord, MINT};
use tl_store::SqliteStore;

const SAVE: &str = "TL_STORE_KILL_TEST_SAVE";

/// The `n`th change of the stream, counting from 1. Its records name `n`.
fn change(n: u64) -> Batch {
    let who = |n: u64| Holder::wallet(AccountId(100 + u128::from(n % 7)));
    let text = n.to_string().into_bytes();
    let mut entries = Entry::credits(Holder::wallet(MINT), who(n), (n % 13) as i64 + 1).to_vec();
    entries.extend(Entry::credits(who(n), who(n + 1), 1));
    let mut records = vec![RecordChange::put("stream", "latest", text.clone()), RecordChange::put("stream", format!("slot {}", n % 5), text)];
    if n.is_multiple_of(3) {
        records.push(RecordChange::delete("stream", format!("slot {}", (n + 1) % 5)));
    }
    Batch { tx: TxId(u128::from(n) << 64 | 9), entries, records }
}

fn latest(s: &mut SqliteStore) -> u64 {
    let records = s.records("stream").unwrap();
    records.iter().find(|(k, _)| k == "latest").map_or(0, |(_, v)| std::str::from_utf8(v).unwrap().parse().unwrap())
}

/// Not a test of its own: the process that gets killed. Does nothing in a normal test run.
#[test]
fn child() {
    let Some(save) = std::env::var_os(SAVE) else { return };
    let mut s = SqliteStore::open(save).unwrap();
    let mut out = std::io::stdout().lock();
    writeln!(out, "\nopen").unwrap();
    for n in latest(&mut s) + 1.. {
        assert_eq!(s.commit(&change(n)).unwrap(), Outcome::Applied);
        writeln!(out, "saved {n}").unwrap();
    }
}

fn start(save: &Path) -> (Child, Receiver<String>) {
    let mut child = Command::new(std::env::current_exe().unwrap())
        .args(["child", "--exact", "--nocapture"])
        .env(SAVE, save)
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    let out = BufReader::new(child.stdout.take().unwrap());
    let (send, lines) = channel();
    std::thread::spawn(move || out.lines().map_while(Result::ok).for_each(|l| drop(send.send(l))));
    (child, lines)
}

/// Windows may take a moment to release the locks of a process that was killed.
fn reopen(save: &Path) -> SqliteStore {
    let start = Instant::now();
    loop {
        match SqliteStore::open(save) {
            Err(e) if cfg!(windows) && e.0.contains("already open") && start.elapsed().as_secs() < 5 => sleep(Duration::from_millis(10)),
            r => return r.unwrap(),
        }
    }
}

/// What the store must hold after the first changes of the stream, and nothing else.
#[derive(Default)]
struct Replay {
    log: Vec<TxRecord>,
    balances: BTreeMap<(Holder, Asset), i64>,
    records: BTreeMap<String, Vec<u8>>,
}

impl Replay {
    fn up_to(&mut self, last: u64) {
        for n in self.log.len() as u64 + 1..=last {
            let c = change(n);
            for e in &c.entries {
                *self.balances.entry((e.holder.clone(), e.asset.clone())).or_default() += e.amount;
            }
            for r in c.records {
                match r.value {
                    Some(v) => self.records.insert(r.key, v),
                    None => self.records.remove(&r.key),
                };
            }
            self.log.push(TxRecord { tx: c.tx, entries: c.entries });
        }
    }

    fn check(&self, s: &mut SqliteStore) {
        // Every change draws on the mint, so its history is the whole log.
        let mut log = s.history(MINT, usize::MAX).unwrap();
        log.reverse();
        assert!(log == self.log, "the saved log differs: {} changes, expected {}", log.len(), self.log.len());
        let balances: BTreeMap<_, _> = s.balances().unwrap().into_iter().map(|(h, a, n)| ((h, a), n)).collect();
        let expected: BTreeMap<_, _> = self.balances.clone().into_iter().filter(|(_, n)| *n != 0).collect();
        assert_eq!(balances, expected);
        assert_eq!(s.records("stream").unwrap().into_iter().collect::<BTreeMap<_, _>>(), self.records);
    }
}

#[test]
fn killed_while_saving() {
    let save = common::folder("kill").join("save.db");
    let mut replay = Replay::default();
    let mut rng = rand::rng();
    for round in 1..=20 {
        let (mut child, lines) = start(&save);
        let mut seen: Vec<String> = Vec::new();
        // Wait for some commits, then a little longer, to land anywhere inside the next ones.
        let wait_for = rng.random_range(1..150);
        while seen.iter().filter(|l| l.starts_with("saved")).count() < wait_for {
            seen.push(lines.recv_timeout(Duration::from_secs(20)).expect("the child stopped by itself"));
        }
        sleep(Duration::from_micros(rng.random_range(0..8000)));
        child.kill().unwrap();
        child.wait().unwrap();
        seen.extend(lines);
        let told: u64 = seen.iter().filter_map(|l| l.strip_prefix("saved ")?.parse().ok()).max().unwrap();

        let mut s = reopen(&save);
        let last = latest(&mut s);
        println!("round {round}: told {told}, found {last}");
        // One commit may have been saved with nobody told.
        assert!(last == told || last == told + 1, "round {round}: told {told}, found {last}");
        replay.up_to(last);
        replay.check(&mut s);
        for n in last.saturating_sub(5).max(1)..=last {
            assert_eq!(s.commit(&change(n)).unwrap(), Outcome::AlreadyApplied);
        }
        replay.check(&mut s);
    }
}

#[test]
fn killed_while_starting() {
    let dir = common::folder("kill_start");
    let mut rng = rand::rng();
    for round in 1..=20 {
        let save = dir.join(format!("{round}.db"));
        let (mut child, lines) = start(&save);
        sleep(Duration::from_micros(rng.random_range(0..30_000)));
        child.kill().unwrap();
        child.wait().unwrap();
        let told = lines.iter().filter_map(|l| l.strip_prefix("saved ")?.parse().ok()).max().unwrap_or(0);
        println!("round {round}: file {}, told {told}", save.exists());
        let mut s = reopen(&save);
        let last = latest(&mut s);
        assert!(last == told || last == told + 1, "round {round}: told {told}, found {last}");
        let mut replay = Replay::default();
        replay.up_to(last);
        replay.check(&mut s);
    }
}
