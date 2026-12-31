//! Checks that a [`Storage`] keeps its promises. Call [`check`] from the tests of any new one.

use crate::{npc_account, Applied, Asset, Batch, DayTotal, Entry, Holder, Ledger, Outcome, Place, RecordChange, Storage, MINT, SCRAP};
use std::collections::BTreeMap;
use tl_core::{AccountId, ItemId, TxId};

/// `open` opens the same data each time, empty on the first call. The previous one has been dropped.
/// Panics with an explanation if the storage breaks a promise.
pub fn check<S: Storage>(mut open: impl FnMut() -> S) {
    let ann = npc_account("test.ann");
    let bob = AccountId(u128::MAX);
    let crate_ = ItemId(u128::MAX - 7);
    let mint = Holder::wallet(MINT);
    let places = [
        Place::Wallet,
        Place::Escrow(u64::MAX),
        Place::Hands(bob),
        Place::Ship(ItemId(1 << 127)),
        Place::Site("vantry.clinic".into()),
        Place::Store("it's \"odd\": 100%".into()),
        Place::Loose,
    ];

    let mut s = open();
    assert!(s.balances().unwrap().is_empty(), "a new store must be empty");
    assert!(s.records("job").unwrap().is_empty());
    assert_eq!(s.applied(TxId(1)).unwrap(), None);

    // Every kind of place, the largest numbers, and bytes that are not text must come back unchanged.
    let mut entries: Vec<Entry> = Vec::new();
    for (i, p) in places.iter().enumerate() {
        entries.push(Entry { holder: Holder::new(ann, p.clone()), asset: Asset::Credits, amount: i as i64 + 1 });
    }
    entries.push(Entry { holder: Holder::wallet(bob), asset: Asset::Credits, amount: i64::MAX - 1000 });
    entries.push(Entry { holder: mint.clone(), asset: Asset::Credits, amount: -(i64::MAX - 1000) - 28 });
    entries.extend(Entry::item(mint.clone(), Holder::new(ann, Place::Loose), crate_));
    entries.extend(Entry::transfer(mint.clone(), Holder::new(ann, Place::Store("vantry.silo".into())), Asset::Bulk("drinking_water".into()), 940_000));
    let first = Batch {
        tx: TxId(u128::MAX),
        entries: entries.clone(),
        records: vec![RecordChange::put("job", "a", vec![0, 255, 10]), RecordChange::put("job", "b", vec![]), RecordChange::put("jobs", "a", b"other kind".to_vec())],
    };
    assert_eq!(s.commit(&first).unwrap(), Outcome::Applied);
    let want = totals(entries.iter());
    assert_eq!(read(&mut s), want, "balances differ from the entries saved");

    drop(s);
    let mut s = open();
    assert_eq!(read(&mut s), want, "balances did not survive reopening");
    assert_eq!(s.applied(first.tx).unwrap(), Some(Applied::Entries(entries.clone())), "entries must come back in order");
    let mut jobs = s.records("job").unwrap();
    jobs.sort();
    assert_eq!(jobs, vec![("a".to_owned(), vec![0, 255, 10]), ("b".to_owned(), vec![])]);

    // The same id again changes nothing, even with different records.
    let again = Batch { records: vec![RecordChange::delete("job", "a")], ..first.clone() };
    assert_eq!(s.commit(&again).unwrap(), Outcome::AlreadyApplied);
    assert_eq!(read(&mut s), want, "a repeated id moved property");
    assert_eq!(s.records("job").unwrap().len(), 2, "a repeated id changed records");

    // Records alone; overwrite, delete, and delete something that is not there.
    let records = vec![RecordChange::put("job", "a", b"new".to_vec()), RecordChange::delete("job", "b"), RecordChange::delete("job", "none")];
    assert_eq!(s.commit(&Batch { tx: TxId(2), entries: vec![], records }).unwrap(), Outcome::Applied);
    assert_eq!(s.applied(TxId(2)).unwrap(), Some(Applied::Entries(vec![])), "a batch without entries still uses up its id");

    // A balance that returns to zero disappears. The same holder may appear twice in one batch.
    let loose = Holder::new(ann, Place::Loose);
    let back = [Entry::item(loose.clone(), Holder::wallet(SCRAP), crate_), Entry::credits(loose.clone(), Holder::wallet(ann), 3), Entry::credits(loose, Holder::wallet(ann), 4)].concat();
    s.commit(&Batch { tx: TxId(3), entries: back.clone(), records: vec![] }).unwrap();
    drop(s);
    let mut s = open();
    assert_eq!(read(&mut s), totals(entries.iter().chain(&back)));
    assert_eq!(s.records("job").unwrap(), vec![("a".to_owned(), b"new".to_vec())]);
    assert_eq!(s.records("jobs").unwrap().len(), 1);

    let h = s.history(ann, 10).unwrap();
    assert_eq!(h.iter().map(|t| t.tx).collect::<Vec<_>>(), vec![TxId(3), first.tx], "history is newest first, one line per change");
    assert_eq!(h[1].entries, entries);
    assert_eq!(s.history(ann, 1).unwrap().len(), 1);
    assert_eq!(s.history(bob, 10).unwrap().len(), 1);
    assert!(s.history(AccountId(99), 10).unwrap().is_empty());

    // Fits in the end, but not half way through.
    let rich = Holder::wallet(bob);
    let steps = [(&rich, i64::MAX), (&rich, 900), (&mint, i64::MIN + 1), (&mint, -900), (&rich, -i64::MAX), (&mint, i64::MAX)];
    let up_down = steps.map(|(h, amount)| Entry { holder: h.clone(), asset: Asset::Credits, amount }).to_vec();
    s.commit(&Batch { tx: TxId(5), entries: up_down.clone(), records: vec![] }).expect("only the sums have to fit");
    assert_eq!(read(&mut s), totals(entries.iter().chain(&back).chain(&up_down)));

    // The ledger on top agrees with it.
    drop(s);
    let mut l = Ledger::open(open()).unwrap();
    l.apply(TxId(4), &Entry::credits(Holder::wallet(ann), Holder::wallet(bob), 5)).unwrap();
    l.apply(TxId(4), &Entry::credits(Holder::wallet(ann), Holder::wallet(bob), 5)).unwrap();
    assert_eq!(l.credits(ann), 1 + 7 - 5);
    drop(l);
    rolls_up(&mut open);
}

/// Old changes turn into daily totals, and nothing but their detail is lost.
fn rolls_up<S: Storage>(open: &mut impl FnMut() -> S) {
    let (cat, dan) = (npc_account("test.cat"), npc_account("test.dan"));
    let mint = Holder::wallet(MINT);
    let pay = |tx: u128, who: AccountId, n: i64| Batch { tx: TxId(tx), entries: Entry::credits(mint.clone(), Holder::wallet(who), n).to_vec(), records: vec![] };
    let mut s = open();
    let day = |day, what: &str, came, went, changes| DayTotal { day, what: what.into(), came, went, changes };
    assert_eq!(s.roll_up(1000, 9).unwrap(), 0, "without a day, nothing is old");
    s.commit(&pay(100, cat, 50)).unwrap();
    s.start_day(10).unwrap();
    s.start_day(9).unwrap();
    s.commit(&pay(101, cat, 5)).unwrap();
    let shed = Holder::new(cat, Place::Store("shed".into()));
    let thing = ItemId(77);
    // Between their own places, and an item with it.
    let moved = [Entry::credits(Holder::wallet(cat), Holder::new(cat, Place::Escrow(3)), 20), Entry::item(mint.clone(), shed.clone(), thing)].concat();
    s.commit(&Batch { tx: TxId(102), entries: moved, records: vec![] }).unwrap();
    s.start_day(11).unwrap();
    let last = [Entry::credits(Holder::wallet(cat), Holder::wallet(dan), 7), Entry::item(shed, Holder::wallet(SCRAP), thing)].concat();
    s.commit(&Batch { tx: TxId(103), entries: last.clone(), records: vec![] }).unwrap();
    s.start_day(12).unwrap();
    s.commit(&Batch { tx: TxId(104), entries: vec![], records: vec![] }).unwrap();
    let balances = read(&mut s);
    let all = s.history(cat, 99).unwrap();
    assert_eq!(all.len(), 4);

    assert_eq!(s.roll_up(10, 99).unwrap(), 0, "the first day holds everything before it");
    assert!(s.totals(cat).unwrap().is_empty());
    // A few at a time comes to the same, and what is left is still there.
    let mut steps = 0;
    while s.roll_up(11, 2).unwrap() == 2 {
        steps += 1;
        drop(s);
        s = open();
    }
    assert!(steps > 0);
    assert_eq!(s.roll_up(11, 2).unwrap(), 0);
    assert_eq!(s.totals(cat).unwrap(), [day(10, "credits", 55, 0, 2), day(10, "items", 1, 0, 1)]);
    assert_eq!(s.history(cat, 99).unwrap(), all[..1]);
    assert_eq!(s.roll_up(12, 99).unwrap(), 1);
    drop(s);
    let mut s = open();
    assert_eq!(s.totals(cat).unwrap()[2..], [day(11, "credits", 0, 7, 1), day(11, "items", 0, 1, 1)]);
    assert_eq!(s.totals(dan).unwrap(), [day(11, "credits", 7, 0, 1)]);
    assert!(s.history(cat, 99).unwrap().is_empty());
    assert_eq!(read(&mut s), balances, "rolling up changed a balance");

    // The ids stay used, and a different change under one is still told apart.
    assert_eq!(s.commit(&pay(100, cat, 50)).unwrap(), Outcome::AlreadyApplied);
    assert!(s.applied(TxId(103)).unwrap().unwrap().is(&last));
    assert_eq!(s.applied(TxId(104)).unwrap(), Some(Applied::Entries(vec![])));
    drop(s);
    let mut l = Ledger::open(open()).unwrap();
    assert_eq!(l.commit(pay(101, cat, 5)).unwrap(), Outcome::AlreadyApplied);
    for wrong in [pay(101, cat, 6), Batch { entries: vec![], ..pay(101, cat, 5) }] {
        assert!(matches!(l.commit(wrong), Err(crate::LedgerError::TxReused(TxId(101)))));
    }
    assert_eq!(l.credits(cat), 50 + 5 - 20 - 7);
    drop(l);
    assert_eq!(read(&mut open()), balances);
}

type Totals = BTreeMap<(Holder, Asset), i64>;

fn totals<'a>(entries: impl Iterator<Item = &'a Entry>) -> Totals {
    let mut t: BTreeMap<_, i128> = BTreeMap::new();
    for e in entries {
        *t.entry((e.holder.clone(), e.asset.clone())).or_default() += i128::from(e.amount);
    }
    t.into_iter().filter(|(_, n)| *n != 0).map(|(k, n)| (k, n as i64)).collect()
}

fn read(s: &mut impl Storage) -> Totals {
    let rows = s.balances().unwrap();
    let n = rows.len();
    let t: Totals = rows.into_iter().map(|(h, a, n)| ((h, a), n)).collect();
    assert_eq!(t.len(), n, "a balance was listed twice");
    assert!(t.values().all(|n| *n != 0), "zero balances must not be listed");
    t
}
