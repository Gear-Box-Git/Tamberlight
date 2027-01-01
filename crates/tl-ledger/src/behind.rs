use crate::{Applied, Asset, Batch, DayTotal, Holder, Outcome, Storage, StorageError, TxRecord};
use std::{
    collections::{BTreeMap, HashMap, HashSet, VecDeque},
    sync::{mpsc, Arc, Condvar, Mutex, MutexGuard},
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use tl_core::{AccountId, TxId};

/// How long after a failure the disk is tried again.
const AGAIN: Duration = Duration::from_secs(1);
/// Nothing new is taken once the oldest change has waited this long: the less there is that only memory knows,
/// the better.
const TOO_LATE: Duration = Duration::from_secs(30);
/// The log tells of a write that took this long, though not over and over.
const SLOW: Duration = Duration::from_millis(500);
const TELL_AGAIN: Duration = Duration::from_secs(10);
/// How often a failing disk is tried when closing.
const LAST_TRIES: u32 = 3;
/// How many changes that are on the disk stay in memory, for whoever repeats one.
const RECENT: usize = 4096;

/// Any store, written to in a second thread, so that a slow disk does not hold up whoever uses it.
///
/// Changes are written one at a time in the order they were made. A crash can therefore lose the latest
/// of them, but never one from the middle, and never half of one. So:
///
/// - Tell nobody outside that a change is done before [`Storage::written`] has reached what
///   [`Storage::queued`] was after making it. Whoever was not told asks again with the same [`TxId`].
/// - Before something elsewhere builds on a change, as another ledger does, call [`Storage::flush`].
///
/// If the disk fails, the change stays at the head of the queue and is tried again until it is written.
/// Until then nothing new is taken, so the game refuses what it cannot keep, as it did without this.
pub struct Behind<S: Storage + 'static> {
    shared: Arc<Shared<S>>,
    writer: Option<JoinHandle<()>>,
    /// Part of the id of every change ever made. Almost any new one is known to be new without the disk.
    used: HashSet<u32>,
    /// The latest changes, among them all that are not on the disk yet.
    recent: HashMap<TxId, Arc<Batch>>,
    order: VecDeque<TxId>,
    /// Every kind of record that was ever asked for, as it will be on the disk.
    records: HashMap<String, BTreeMap<String, Vec<u8>>>,
}

enum Job<S> {
    Commit(Arc<Batch>, Instant),
    Tidy { day: i64, before: i64, most: usize },
    /// Somebody waits for the answer.
    Ask(Box<dyn FnOnce(&mut S) + Send>),
}

struct State<S> {
    jobs: VecDeque<Job<S>>,
    queued: u64,
    written: u64,
    /// Why the disk cannot be written to at the moment.
    failing: Option<StorageError>,
    tidying: bool,
    /// How many changes the last tidying rolled up, or why it could not.
    tidied: Result<usize, StorageError>,
    closing: bool,
}

struct Shared<S> {
    state: Mutex<State<S>>,
    /// There is something to do.
    work: Condvar,
    /// Something was written, or failed.
    done: Condvar,
}

impl<S> Shared<S> {
    fn state(&self) -> MutexGuard<'_, State<S>> {
        // Nothing that can panic runs while it is held.
        self.state.lock().unwrap_or_else(|e| e.into_inner())
    }
}

fn part(tx: TxId) -> u32 {
    let n = tx.0 ^ tx.0 >> 64;
    (n ^ n >> 32) as u32
}

impl<S: Storage + 'static> Behind<S> {
    pub fn new(mut store: S) -> Result<Self, StorageError> {
        let mut used = HashSet::new();
        store.each_tx(&mut |tx| { used.insert(part(tx)); })?;
        let state = State { jobs: VecDeque::new(), queued: 0, written: 0, failing: None, tidying: false, tidied: Ok(0), closing: false };
        let shared = Arc::new(Shared { state: Mutex::new(state), work: Condvar::new(), done: Condvar::new() });
        let theirs = shared.clone();
        let writer = thread::Builder::new().name("saving".into()).spawn(move || write(&theirs, store)).map_err(|e| StorageError(e.to_string()))?;
        Ok(Self { shared, writer: Some(writer), used, recent: HashMap::new(), order: VecDeque::new(), records: HashMap::new() })
    }

    /// Asks the store itself, once everything before this is written.
    fn ask<T: Send + 'static>(&self, f: impl FnOnce(&mut S) -> Result<T, StorageError> + Send + 'static) -> Result<T, StorageError> {
        let (tell, told) = mpsc::channel();
        {
            let mut s = self.shared.state();
            if let Some(e) = &s.failing {
                return Err(e.clone());
            }
            s.jobs.push_back(Job::Ask(Box::new(move |store| drop(tell.send(f(store))))));
        }
        self.shared.work.notify_one();
        // Questions are dropped when the disk fails.
        told.recv().unwrap_or_else(|_| Err(self.shared.state().failing.clone().unwrap_or_else(|| StorageError("the disk failed".into()))))
    }

    /// Forgets old changes that are on the disk.
    fn forget(&mut self, waiting: u64) {
        while self.order.len() > RECENT.max(waiting as usize) {
            if let Some(tx) = self.order.pop_front() {
                self.recent.remove(&tx);
            }
        }
    }
}

impl<S: Storage + 'static> Drop for Behind<S> {
    /// Writes everything first.
    fn drop(&mut self) {
        self.shared.state().closing = true;
        self.shared.work.notify_one();
        if let Some(w) = self.writer.take() {
            let _ = w.join();
        }
    }
}

impl<S: Storage + 'static> Storage for Behind<S> {
    /// Returns before it is on the disk. An error means that it never will be.
    fn commit(&mut self, batch: &Batch) -> Result<Outcome, StorageError> {
        if self.applied(batch.tx)?.is_some() {
            return Ok(Outcome::AlreadyApplied);
        }
        let batch = Arc::new(batch.clone());
        let waiting = {
            let mut s = self.shared.state();
            if let Some(e) = &s.failing {
                return Err(e.clone());
            }
            let oldest = s.jobs.iter().find_map(|j| if let Job::Commit(_, since) = j { Some(since.elapsed()) } else { None });
            if oldest.is_some_and(|t| t > TOO_LATE) {
                return Err(StorageError("the disk is too slow to keep up".into()));
            }
            s.jobs.push_back(Job::Commit(batch.clone(), Instant::now()));
            s.queued += 1;
            s.queued - s.written
        };
        self.shared.work.notify_one();
        for r in &batch.records {
            if let Some(rows) = self.records.get_mut(&r.kind) {
                match &r.value {
                    Some(v) => rows.insert(r.key.clone(), v.clone()),
                    None => rows.remove(&r.key),
                };
            }
        }
        self.used.insert(part(batch.tx));
        self.order.push_back(batch.tx);
        self.recent.insert(batch.tx, batch);
        self.forget(waiting);
        Ok(Outcome::Applied)
    }

    fn balances(&mut self) -> Result<Vec<(Holder, Asset, i64)>, StorageError> {
        self.ask(S::balances)
    }

    /// Only the first time does this wait for the disk.
    fn records(&mut self, kind: &str) -> Result<Vec<(String, Vec<u8>)>, StorageError> {
        if !self.records.contains_key(kind) {
            let of = kind.to_owned();
            let rows = self.ask(move |s| s.records(&of))?;
            self.records.insert(kind.to_owned(), rows.into_iter().collect());
        }
        Ok(self.records[kind].iter().map(|(k, v)| (k.clone(), v.clone())).collect())
    }

    fn applied(&mut self, tx: TxId) -> Result<Option<Applied>, StorageError> {
        if !self.used.contains(&part(tx)) {
            return Ok(None);
        }
        match self.recent.get(&tx) {
            Some(b) => Ok(Some(Applied::Entries(b.entries.clone()))),
            None => self.ask(move |s| s.applied(tx)),
        }
    }

    fn history(&mut self, owner: AccountId, limit: usize) -> Result<Vec<TxRecord>, StorageError> {
        self.ask(move |s| s.history(owner, limit))
    }

    fn start_day(&mut self, day: i64) -> Result<(), StorageError> {
        self.ask(move |s| s.start_day(day))
    }

    fn roll_up(&mut self, day: i64, most: usize) -> Result<usize, StorageError> {
        self.ask(move |s| s.roll_up(day, most))
    }

    /// Done later. Gives what came of the time before.
    fn tidy(&mut self, day: i64, before: i64, most: usize) -> Result<usize, StorageError> {
        let mut s = self.shared.state();
        if let Some(e) = &s.failing {
            return Err(e.clone());
        }
        if s.tidying {
            return Ok(0);
        }
        s.tidying = true;
        s.jobs.push_back(Job::Tidy { day, before, most });
        let last = std::mem::replace(&mut s.tidied, Ok(0));
        drop(s);
        self.shared.work.notify_one();
        last
    }

    fn totals(&mut self, owner: AccountId) -> Result<Vec<DayTotal>, StorageError> {
        self.ask(move |s| s.totals(owner))
    }

    fn each_tx(&mut self, f: &mut dyn FnMut(TxId)) -> Result<(), StorageError> {
        let all = self.ask(|s| {
            let mut all = Vec::new();
            s.each_tx(&mut |tx| all.push(tx)).map(|()| all)
        })?;
        all.into_iter().for_each(f);
        Ok(())
    }

    fn queued(&self) -> u64 {
        self.shared.state().queued
    }

    fn written(&self) -> u64 {
        self.shared.state().written
    }

    fn flush(&mut self) -> Result<(), StorageError> {
        let mut s = self.shared.state();
        let all = s.queued;
        while s.written < all {
            if let Some(e) = &s.failing {
                return Err(e.clone());
            }
            s = self.shared.done.wait(s).unwrap_or_else(|e| e.into_inner());
        }
        Ok(())
    }
}

/// However the thread ends, nobody is left waiting for it.
struct Ending<'a, S>(&'a Shared<S>);
impl<S> Drop for Ending<'_, S> {
    fn drop(&mut self) {
        let mut s = self.0.state();
        s.failing.get_or_insert_with(|| StorageError("saving has stopped".into()));
        let jobs = std::mem::take(&mut s.jobs);
        drop(s);
        drop(jobs);
        self.0.done.notify_all();
    }
}

/// What the second thread does.
fn write<S: Storage>(shared: &Shared<S>, mut store: S) {
    let _ending = Ending(shared);
    let mut told: Option<Instant> = None;
    // Since it was told to close.
    let mut tries = 0;
    loop {
        let mut s = shared.state();
        let job = loop {
            match s.jobs.front() {
                // It stays in the queue until it is written.
                Some(Job::Commit(batch, since)) => break Job::Commit(batch.clone(), *since),
                Some(_) => break s.jobs.pop_front().expect("there is one"),
                None if s.closing => return,
                None => s = shared.work.wait(s).unwrap_or_else(|e| e.into_inner()),
            }
        };
        drop(s);
        let began = Instant::now();
        match job {
            Job::Ask(f) => f(&mut store),
            Job::Tidy { day, before, most } => {
                let result = store.tidy(day, before, most);
                let mut s = shared.state();
                (s.tidying, s.tidied) = (false, result);
            }
            Job::Commit(batch, _) => match store.commit(&batch) {
                // Saying that it was there before means that only the answer was lost.
                Ok(_) => {
                    let mut s = shared.state();
                    s.jobs.pop_front();
                    s.written += 1;
                    let again = s.failing.take().is_some();
                    drop(s);
                    tries = 0;
                    shared.done.notify_all();
                    if again {
                        eprintln!("saving works again");
                    }
                }
                Err(e) => {
                    let mut s = shared.state();
                    tries += u32::from(s.closing);
                    if s.failing.is_none() {
                        eprintln!("saving fails and is tried again until it works. Nothing can be bought, sold or moved till then: {e}");
                    }
                    s.failing = Some(e);
                    // Whoever asks would wait for as long as the disk fails.
                    let (asks, rest) = std::mem::take(&mut s.jobs).into_iter().partition::<VecDeque<_>, _>(|j| matches!(j, Job::Ask(_)));
                    s.jobs = rest;
                    shared.done.notify_all();
                    if s.closing && tries >= LAST_TRIES {
                        let lost = s.queued - s.written;
                        drop(s);
                        eprintln!("the last {lost} changes could not be saved");
                        return;
                    }
                    let wait = if s.closing { AGAIN / 10 } else { AGAIN };
                    drop(shared.work.wait_timeout(s, wait));
                    drop(asks);
                    continue;
                }
            },
        }
        let took = began.elapsed();
        if took > SLOW && told.is_none_or(|t| t.elapsed() > TELL_AGAIN) {
            eprintln!("the disk took {} ms to save. The game went on meanwhile", took.as_millis());
            told = Some(Instant::now());
        }
    }
}
