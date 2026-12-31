//! Checks that a [`Storage`] keeps its promises. Call [`check`] from the tests of any new one.

use crate::{npc_account, Asset, Batch, Entry, Holder, Ledger, Outcome, Place, RecordChange, Storage, MINT, SCRAP};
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
    assert_eq!(s.applied(first.tx).unwrap().as_ref(), Some(&entries), "entries must come back in order");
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
    assert_eq!(s.applied(TxId(2)).unwrap(), Some(vec![]), "a batch without entries still uses up its id");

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
