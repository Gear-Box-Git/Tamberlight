//! Saving in a second thread: nothing waits for a slow disk, and a crash at any moment leaves the first changes,
//! whole and in order, with everything that was called written among them.

use std::time::{Duration, Instant};
use tl_core::{AccountId, TxId};
use tl_ledger::{conformance, parcel, parcel::Parcel, Applied, Asset, Batch, Behind, Entry, Fault, Holder, Ledger, LedgerError, MemoryStorage, Outcome, RecordChange, Storage, MINT};

const ANN: AccountId = AccountId(1);

/// The `n`th change, from 1: gives Ann that much and writes down `n`.
fn change(n: u64) -> Batch {
    let entries = Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), n as i64).to_vec();
    Batch { tx: TxId(u128::from(n)), entries, records: vec![RecordChange::put("count", "n", n.to_string().into_bytes())] }
}
fn until(what: &str, done: impl Fn() -> bool) {
    let start = Instant::now();
    while !done() {
        assert!(start.elapsed() < Duration::from_secs(20), "waited in vain until {what}");
        std::thread::sleep(Duration::from_millis(5));
    }
}
/// What is on the disk: the last change, which must come with all before it.
fn found(disk: &MemoryStorage) -> u64 {
    let n = disk.all_records().get(&("count".into(), "n".into())).map_or(0, |v| std::str::from_utf8(v).unwrap().parse().unwrap());
    let mut l = Ledger::open(disk.clone()).unwrap();
    l.audit().unwrap();
    assert_eq!(l.credits(ANN), (1..=n as i64).sum::<i64>(), "{n} changes");
    assert_eq!(disk.commits(), n);
    n
}

#[test]
fn keeps_the_promises_of_storage() {
    let disk = MemoryStorage::new();
    conformance::check(|| Behind::new(disk.clone()).unwrap());
}

#[test]
fn nobody_waits_for_a_slow_disk() {
    let disk = MemoryStorage::new();
    let each = Duration::from_millis(300);
    let mut s = Behind::new(disk.clone()).unwrap();
    assert!(s.records("count").unwrap().is_empty());
    let mut l = Ledger::open(s).unwrap();
    disk.slow(each);
    let start = Instant::now();
    for n in 1..=8 {
        assert_eq!(l.commit(change(n)).unwrap(), Outcome::Applied);
        // All there is to ask in the middle of a game.
        assert_eq!(l.commit(change(n)).unwrap(), Outcome::AlreadyApplied);
        assert!(matches!(l.commit(Batch { entries: vec![], ..change(n) }), Err(LedgerError::TxReused(_))));
        assert_eq!(l.records("count").unwrap(), [("n".to_owned(), n.to_string().into_bytes())]);
        assert_eq!(l.applied(TxId(99)).unwrap(), None);
        l.tidy(20_000, 30, 64).unwrap();
    }
    assert_eq!(l.credits(ANN), 36);
    assert!(start.elapsed() < each, "waited for the disk: {:?}", start.elapsed());
    assert_eq!(l.queued(), 8);
    assert!(l.written() < 2);
    l.flush().unwrap();
    assert!(start.elapsed() > each * 7, "said to be written before it was");
    assert_eq!((l.written(), found(&disk)), (8, 8));
}

#[test]
fn closing_writes_what_is_left() {
    let disk = MemoryStorage::new();
    let mut s = Behind::new(disk.clone()).unwrap();
    disk.slow(Duration::from_millis(30));
    (1..=10).for_each(|n| { s.commit(&change(n)).unwrap(); });
    drop(s);
    assert_eq!(found(&disk), 10);
}

/// The disk goes at every point of a stream of changes, and never comes back while this runs.
#[test]
fn a_crash_leaves_the_first_changes_whole() {
    for fault in [Fault::BeforeCommit, Fault::AfterCommit] {
        for at in 0..6 {
            let disk = MemoryStorage::new();
            disk.fail_after(at, fault);
            let mut s = Behind::new(disk.clone()).unwrap();
            // Once it has failed the rest are refused, which may be at once.
            let taken = (1..=6).take_while(|n| s.commit(&change(*n)).is_ok()).count() as u64;
            assert!(taken > at);
            assert!(s.flush().is_err());
            let told = s.written();
            drop(s);
            disk.restart();
            let there = found(&disk);
            assert_eq!(told, at, "{fault:?}");
            assert_eq!(there, at + u64::from(fault == Fault::AfterCommit));
            // Whoever was not told does it again, and it counts once.
            let mut s = Behind::new(disk.clone()).unwrap();
            for n in told + 1..=6 {
                let was = s.commit(&change(n)).unwrap();
                assert_eq!(was == Outcome::AlreadyApplied, n <= there);
            }
            drop(s);
            assert_eq!(found(&disk), 6);
        }
    }
}

/// A full disk that is given room again.
#[test]
fn a_disk_that_comes_back_gets_everything() {
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        let disk = MemoryStorage::new();
        let mut l = Ledger::open(Behind::new(disk.clone()).unwrap()).unwrap();
        l.records("count").unwrap();
        disk.fail_after(2, fault);
        disk.slow(Duration::from_millis(50));
        (1..=4).for_each(|n| { l.commit(change(n)).unwrap(); });
        if fault != Fault::LostReply {
            assert!(l.flush().is_err());
            // Nothing more is taken, and nobody waits to hear so.
            let start = Instant::now();
            assert!(matches!(l.commit(change(5)), Err(LedgerError::Storage(_))));
            assert!(l.tidy(20_000, 30, 64).is_err());
            assert!(l.history(ANN, 5).is_err());
            assert!(start.elapsed() < Duration::from_millis(500));
            assert_eq!(l.credits(ANN), 10, "the refused one did not count");
            assert!(!l.needs_reload());
            assert_eq!(l.written(), 2);
            disk.restart();
        }
        until("the disk is tried again", || l.written() == 4);
        assert_eq!(l.commit(change(5)).unwrap(), Outcome::Applied);
        l.flush().unwrap();
        l.audit().unwrap();
        assert_eq!(found(&disk), 5, "{fault:?}");
    }
}

/// More than are kept in memory.
#[test]
fn old_changes_are_still_known() {
    let disk = MemoryStorage::new();
    let mut s = Behind::new(disk.clone()).unwrap();
    (1..=6000).for_each(|n| { s.commit(&change(n)).unwrap(); });
    for n in [1, 1500, 5999] {
        assert_eq!(s.commit(&change(n)).unwrap(), Outcome::AlreadyApplied);
        assert_eq!(s.applied(TxId(n.into())).unwrap(), Some(Applied::Entries(change(n).entries)));
    }
    drop(s);
    let mut s = Behind::new(disk.clone()).unwrap();
    assert_eq!(s.commit(&change(1500)).unwrap(), Outcome::AlreadyApplied);
    assert_eq!(found(&disk), 6000);
}

/// Property goes from one ledger to another, each with its own disk, and either may be lost at any step.
/// With the waits that `Cluster::hand_over` makes, it is never in both and never in neither.
#[test]
fn a_parcel_between_two_disks_is_never_doubled_or_lost() {
    let p = Parcel { id: TxId(77), to: "b".into(), holdings: vec![(Holder::wallet(ANN), Asset::Credits, 1)], records: vec![] };
    let hand_over = |a: &mut Ledger<Behind<MemoryStorage>>, b: &mut Ledger<Behind<MemoryStorage>>| -> Result<(), LedgerError> {
        a.flush()?;
        p.open(b)?;
        b.flush()?;
        parcel::delivered(a, p.id).map(drop)
    };
    for (which, at) in [(0, 1), (0, 2), (1, 0), (2, 0)] {
        for fault in [Fault::BeforeCommit, Fault::AfterCommit] {
            let disks = [MemoryStorage::new(), MemoryStorage::new()];
            let open = |i: usize| Ledger::open(Behind::new(disks[i].clone()).unwrap()).unwrap();
            let (mut a, mut b) = (open(0), open(1));
            if let Some(d) = disks.get(which) {
                d.fail_after(at, fault);
            }
            a.commit(change(1)).unwrap();
            let _ = parcel::send(&mut a, &p).map(drop).and_then(|()| hand_over(&mut a, &mut b));
            drop((a, b));
            disks.iter().for_each(MemoryStorage::restart);
            let (mut a, mut b) = (open(0), open(1));
            let on_the_way = parcel::waiting(&mut a).unwrap().len() as i64;
            let there = b.credits(ANN);
            assert!(a.credits(ANN) + there.max(on_the_way) == 1, "{which} {at} {fault:?}: {} there {there} waiting {on_the_way}", a.credits(ANN));
            if on_the_way == 1 {
                hand_over(&mut a, &mut b).unwrap();
                assert_eq!((a.credits(ANN), b.credits(ANN)), (0, 1));
            }
        }
    }
}
