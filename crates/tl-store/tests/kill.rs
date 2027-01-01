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
use tl_ledger::{Asset, Batch, Behind, DayTotal, DayTotals, Entry, Holder, Outcome, RecordChange, Storage, TxRecord, MINT};
use tl_store::SqliteStore;

const SAVE: &str = "TL_STORE_KILL_TEST_SAVE";
const BEHIND: &str = "TL_STORE_KILL_TEST_BEHIND";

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

/// The day it is made on.
fn day(n: u64) -> i64 {
    (n as i64 - 1) / 10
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
    let first = latest(&mut s) + 1;
    if std::env::var_os(BEHIND).is_some() {
        // As the server does: many changes wait at any time, and only what is written is told of.
        write_behind(Behind::new(s).unwrap(), first, out);
        return;
    }
    for n in first.. {
        s.start_day(day(n)).unwrap();
        assert_eq!(s.commit(&change(n)).unwrap(), Outcome::Applied);
        // Three days are kept, and the rest goes a few at a time.
        s.roll_up(day(n) - 3, 4).unwrap();
        writeln!(out, "saved {n}").unwrap();
    }
}

fn write_behind(mut s: Behind<SqliteStore>, first: u64, mut out: impl Write) {
    let mut told = 0;
    for n in first.. {
        assert_eq!(s.commit(&change(n)).unwrap(), Outcome::Applied);
        while s.written() > told || s.queued() > told + 20 {
            if s.written() > told {
                told += 1;
                writeln!(out, "saved {}", first + told - 1).unwrap();
            } else {
                sleep(Duration::from_micros(100));
            }
        }
    }
}

fn start(save: &Path, behind: bool) -> (Child, Receiver<String>) {
    let mut command = Command::new(std::env::current_exe().unwrap());
    if behind {
        command.env(BEHIND, "yes");
    }
    let mut child = command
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
        // Every change draws on the mint, so its history is the whole log, but for what was rolled up.
        let mut log = s.history(MINT, usize::MAX).unwrap();
        log.reverse();
        let (old, new) = self.log.split_at(self.log.len() - log.len());
        assert!(log == new, "the saved log differs in its last {} changes of {}", log.len(), self.log.len());
        assert!((30..=60).contains(&log.len()) || old.is_empty(), "{} changes are left", log.len());
        let mut totals = DayTotals::new();
        (1..).zip(old).for_each(|(n, t)| DayTotal::add(&mut totals, day(n), &t.entries));
        for owner in (100..107).map(AccountId).chain([MINT]) {
            let expected: Vec<_> = totals.iter().filter(|((o, ..), _)| *o == owner).map(|(_, t)| t.clone()).collect();
            assert_eq!(s.totals(owner).unwrap(), expected, "a change was rolled up twice or not at all");
        }
        let balances: BTreeMap<_, _> = s.balances().unwrap().into_iter().map(|(h, a, n)| ((h, a), n)).collect();
        let expected: BTreeMap<_, _> = self.balances.clone().into_iter().filter(|(_, n)| *n != 0).collect();
        assert_eq!(balances, expected);
        assert_eq!(s.records("stream").unwrap().into_iter().collect::<BTreeMap<_, _>>(), self.records);
    }
}

#[test]
fn killed_while_saving() {
    // One commit may have been saved with nobody told.
    killed("kill", false, 1);
}

#[test]
fn killed_while_saving_in_a_second_thread() {
    killed("kill_behind", true, 21);
}

fn killed(name: &str, behind: bool, untold: u64) {
    let save = common::folder(name).join("save.db");
    let mut replay = Replay::default();
    let mut rng = rand::rng();
    for round in 1..=20 {
        let (mut child, lines) = start(&save, behind);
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
        assert!((told..=told + untold).contains(&last), "round {round}: told {told}, found {last}");
        replay.up_to(last);
        replay.check(&mut s);
        // Old and new.
        for n in (1..=last.min(5)).chain(last.saturating_sub(5).max(1)..=last) {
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
        let (mut child, lines) = start(&save, false);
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
