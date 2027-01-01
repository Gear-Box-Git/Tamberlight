//! Old trades become daily totals while the game runs, and nobody's money, things or rights change.

use std::{collections::{BTreeMap, HashMap}, path::Path};
use tl_core::{msg::Control, AccountId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{DayTotal, Entry, Holder, Ledger, LedgerError, MemoryStorage, MINT};
use tl_server::game::Game;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const DAY: u64 = 86_400;
const START: u64 = 20_000 * DAY;

fn open(disk: &MemoryStorage, now: u64, keep: Option<u32>) -> Game<MemoryStorage> {
    let content = Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap();
    let mut g = Game::open(disk.clone(), content, HashMap::from([("tern".to_string(), ShipSpec::tern())]), now).unwrap();
    g.history_days = keep;
    g
}

fn pay(from: AccountId, to: AccountId, n: i64) -> Vec<Entry> {
    Entry::credits(Holder::wallet(from), Holder::wallet(to), n).to_vec()
}

/// What came less what went, for each owner and thing, of totals and detail together.
fn sums(l: &mut Ledger<MemoryStorage>, who: AccountId) -> BTreeMap<String, i64> {
    let mut all: BTreeMap<_, i64> = BTreeMap::new();
    for t in l.totals(who).unwrap() {
        *all.entry(t.what).or_default() += t.came - t.went;
    }
    for e in l.history(who, usize::MAX).unwrap().into_iter().flat_map(|t| t.entries).filter(|e| e.holder.owner == who) {
        *all.entry(DayTotal::what(&e.asset)).or_default() += e.amount;
    }
    all.retain(|_, n| *n != 0);
    all
}

fn held(l: & Ledger<MemoryStorage>, who: AccountId) -> BTreeMap<String, i64> {
    let mut all: BTreeMap<_, i64> = BTreeMap::new();
    for (_, a, n) in l.holdings().filter(|(h, ..)| h.owner == who) {
        *all.entry(DayTotal::what(&a)).or_default() += n;
    }
    all
}

#[test]
fn a_month_of_trades_becomes_daily_totals_and_nobody_is_richer() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, START, Some(3));
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    g.give(TxId(1), &pay(MINT, ANN, 10_000));
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    for day in 0..12u64 {
        g.set_now(START + day * DAY);
        for n in 0..4 {
            g.give(TxId(u128::from(100 + day * 10 + n)), &pay(ANN, BOB, 7));
        }
        for _ in 0..120 {
            g.step(|_, _| Control::None);
        }
    }
    let mut l = Ledger::open(disk.clone()).unwrap();
    let kept = l.history(BOB, usize::MAX).unwrap();
    assert!(kept.iter().any(|t| t.tx == TxId(210)) && kept.iter().all(|t| t.tx != TxId(170)), "three days are kept: {kept:?}");
    let first: Vec<_> = l.totals(BOB).unwrap().into_iter().filter(|t| t.what == "credits" && t.day == 20_001).collect();
    assert_eq!(first, [DayTotal { day: 20_001, what: "credits".into(), came: 28, went: 0, changes: 4 }]);
    let audit = l.audit().unwrap();
    // A clock put back by a month changes nothing, and it goes on when the clock is right again.
    let before = (l.history(BOB, usize::MAX).unwrap(), l.totals(BOB).unwrap());
    g.set_now(START - 30 * DAY);
    (0..60).for_each(|_| g.step(|_, _| Control::None));
    assert_eq!((l.history(BOB, usize::MAX).unwrap(), l.totals(BOB).unwrap()), before);
    g.set_now(START + 11 * DAY);
    for who in [ANN, BOB, MINT] {
        let (sums, held) = (sums(&mut l, who), held(&l, who));
        // What the mint is owed for each thing is not in `holdings`.
        assert_eq!(sums["credits"], held["credits"], "{who:?}");
        assert!(who == MINT || sums == held, "{who:?}: {sums:?} {held:?}");
    }

    // Started again, nobody is a new player twice, and an old payment is not made twice.
    let had = (g.jobs().ledger().credits(ANN), g.jobs().ledger().credits(BOB));
    g.save();
    drop(g);
    let mut g = open(&disk, START + 12 * DAY, Some(3));
    g.join(ANN, "Ann").unwrap();
    assert_eq!(g.jobs().player(ANN).unwrap().first_ship, ship);
    let mut l = Ledger::open(disk.clone()).unwrap();
    l.apply(TxId(100), &pay(ANN, BOB, 7)).unwrap();
    assert_eq!(l.apply(TxId(100), &pay(ANN, BOB, 8)), Err(LedgerError::TxReused(TxId(100))));
    assert_eq!((l.credits(ANN), l.credits(BOB)), had);
    assert_eq!(l.audit().unwrap(), audit);
}

#[test]
fn a_server_told_to_keep_everything_does() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, START, None);
    g.join(ANN, "Ann").unwrap();
    g.give(TxId(1), &pay(MINT, ANN, 10_000));
    for year in 0..3 {
        g.set_now(START + year * 365 * DAY);
        (0..60).for_each(|_| g.step(|_, _| Control::None));
    }
    let mut l = Ledger::open(disk.clone()).unwrap();
    assert!(l.totals(ANN).unwrap().is_empty());
    assert!(l.history(ANN, usize::MAX).unwrap().iter().any(|t| t.tx == TxId(1)));
}
