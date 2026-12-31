//! Runs over whatever is in `data/`, so a new job is tested as soon as its file exists.
mod common;
use common::*;
use tl_jobs::*;
use tl_ledger::{Fault, MemoryStorage, Place};

fn prepared(def: &str) -> (MemoryStorage, Jobs<MemoryStorage>) {
    let (disk, mut j) = fresh();
    j.new_player(ANN).unwrap();
    let mut chain = Vec::new();
    let mut next = j.content().jobs[def].after.clone();
    while let Some(d) = next {
        next = j.content().jobs[&d].after.clone();
        chain.push(d);
    }
    for d in chain.iter().rev() {
        play(&mut j, ANN, d).unwrap();
    }
    j.take_notices();
    (disk, j)
}

#[test]
fn every_job_can_be_finished_and_pays_what_it_says() {
    for (key, d) in &content().jobs {
        let (_, mut j) = prepared(key);
        let before = j.ledger().credits(ANN);
        let minted = j.ledger_mut().audit().unwrap();
        play(&mut j, ANN, key).unwrap();
        assert_eq!(j.ledger().credits(ANN), before + d.pay, "{key}");
        assert_eq!(j.jobs_of(ANN).count(), 0);
        let store = Place::Store(d.to.clone());
        assert!(j.ledger().items_at(&store).count() >= usize::from(d.crates), "{key}: crates must reach the client");
        let after = j.ledger_mut().audit().unwrap();
        assert_eq!(after.items, minted.items + usize::from(d.crates));
        assert_eq!(after.credits - minted.credits, if d.paid_by_mint { d.pay } else { 0 }, "{key}: money appeared or vanished");
        assert_eq!(j.offers(ANN).iter().any(|o| o.def == *key), !d.once, "{key}");
        let notices = j.take_notices();
        assert!(notices.contains(&Notice::Paid { to: ANN, amount: d.pay + d.deposit, balance: before + d.pay }), "{key}: {notices:?}");
    }
}

/// Crashes at every single save, both just before and just after it reaches the disk, then restarts
/// and carries on. The end must be exactly the same as without a crash.
#[test]
fn a_crash_before_any_save_loses_and_copies_nothing() {
    sweep(Fault::BeforeCommit);
}
#[test]
fn a_crash_after_any_save_loses_and_copies_nothing() {
    sweep(Fault::AfterCommit);
}
#[test]
fn a_lost_reply_to_any_save_loses_and_copies_nothing() {
    sweep(Fault::LostReply);
}

fn sweep(fault: Fault) {
    // Every open job, and the longest closed one of each kind of work. The rest use the same calls.
    let jobs = content().jobs;
    let swept = |key: &str, d: &JobDef| {
        let size = |k: &str, d: &JobDef| (d.steps.len() + usize::from(d.crates), k.to_owned());
        d.open || jobs.iter().filter(|(_, o)| o.work == d.work && !o.open && o.crates <= 12).all(|(k, o)| size(k, o) <= size(key, d))
    };
    for (key, d) in jobs.iter().filter(|(k, d)| swept(k, d)) {
        {
            let mut crashes = 0;
            loop {
                let (disk, mut j) = prepared(key);
                let before = j.ledger().credits(ANN);
                let start = j.ledger_mut().audit().unwrap();
                disk.fail_after(crashes, fault);
                let first = play(&mut j, ANN, key);
                disk.restart();
                if first.is_err() {
                    drop(j);
                    j = open(&disk).unwrap();
                    play(&mut j, ANN, key).unwrap();
                }
                assert_eq!(j.ledger().credits(ANN), before + d.pay, "{key} {fault:?} at save {crashes}");
                let end = j.ledger_mut().audit().unwrap();
                assert_eq!(end.items, start.items + usize::from(d.crates), "{key} {fault:?} at save {crashes}");
                assert_eq!(end.credits - start.credits, if d.paid_by_mint { d.pay } else { 0 });
                crashes += 1;
                if crashes > saves_needed(key) {
                    break;
                }
            }
            assert!(crashes > 3);
        }
    }
}

fn saves_needed(key: &str) -> u64 {
    let (disk, mut j) = prepared(key);
    let n = disk.commits();
    play(&mut j, ANN, key).unwrap();
    disk.commits() - n
}

/// The store fails but the server keeps running: it must recover by itself.
#[test]
fn recovers_without_a_restart() {
    for crash_at in 0..12 {
        let (disk, mut j) = prepared("first_delivery");
        disk.fail_after(crash_at, Fault::AfterCommit);
        let _ = play(&mut j, ANN, "first_delivery");
        disk.restart();
        play(&mut j, ANN, "first_delivery").unwrap();
        assert_eq!(j.ledger().credits(ANN), j.content().new_player.credits + j.content().jobs["first_delivery"].pay);
        j.ledger_mut().audit().unwrap();
    }
}
