//! Property going from one server's ledger to another's, with either failing at every step.

use tl_core::{AccountId, ItemId, TxId};
use tl_ledger::{parcel::{self, Parcel}, Asset, Entry, Fault, Holder, Ledger, LedgerError, MemoryStorage, Place, AWAY, MINT};

const ANN: AccountId = AccountId(100);
const SHIP: ItemId = ItemId(7);

fn w(a: AccountId) -> Holder {
    Holder::wallet(a)
}
fn hangar() -> Holder {
    Holder::new(ANN, Place::Site("corrin.hangar".into()))
}

/// Ann's money, ship and saved place on the first of two disks.
fn two() -> (MemoryStorage, MemoryStorage, Parcel) {
    let (a, b) = (MemoryStorage::new(), MemoryStorage::new());
    let mut l = Ledger::open(a.clone()).unwrap();
    l.apply(TxId(1), &Entry::credits(w(MINT), w(ANN), 900)).unwrap();
    l.apply(TxId(2), &Entry::item(w(MINT), hangar(), SHIP)).unwrap();
    let place = ("person".to_string(), "ann".to_string(), b"by the lift".to_vec());
    l.commit(tl_ledger::Batch { tx: TxId(3), entries: vec![], records: vec![tl_ledger::RecordChange::put(&place.0, place.1.clone(), place.2.clone())] }).unwrap();
    let holdings = vec![(w(ANN), Asset::Credits, 900), (hangar(), Asset::Item(SHIP), 1)];
    (a, b, Parcel { id: TxId(50), to: "two".into(), holdings, records: vec![place] })
}

/// Whether Ann, all of her and only once, is on this disk.
fn has_ann(disk: &MemoryStorage) -> bool {
    let mut l = Ledger::open(disk.clone()).unwrap();
    l.audit().unwrap();
    let parts = [l.credits(ANN) == 900, l.holder(SHIP) == Some(&hangar()), l.records("person").unwrap().len() == 1];
    assert!(parts.iter().all(|p| *p == parts[0]), "she came apart: {parts:?}");
    parts[0]
}

/// What a server does at any time, from any state: sends on whatever waits.
fn deliver(a: &MemoryStorage, b: &MemoryStorage) -> Result<(), LedgerError> {
    let (mut from, mut to) = (Ledger::open(a.clone())?, Ledger::open(b.clone())?);
    for p in parcel::waiting(&mut from)? {
        p.open(&mut to)?;
        parcel::delivered(&mut from, p.id)?;
    }
    Ok(())
}

#[test]
fn a_player_arrives_whole_and_once_whatever_fails_and_when() {
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for broken in 0..2 {
            for step in 0..3 {
                let (a, b, p) = two();
                [&a, &b][broken].fail_after(step, fault);
                let sent = Ledger::open(a.clone()).and_then(|mut l| parcel::send(&mut l, &p));
                let _ = sent.and_then(|_| deliver(&a, &b));
                a.restart();
                b.restart();
                // A client that asks again, then the servers catching up, twice.
                if !has_ann(&b) && has_ann(&a) {
                    parcel::send(&mut Ledger::open(a.clone()).unwrap(), &p).unwrap();
                }
                deliver(&a, &b).unwrap();
                deliver(&a, &b).unwrap();
                assert!(!has_ann(&a) && has_ann(&b), "{fault:?} at {step} on {broken}");
                assert!(parcel::waiting(&mut Ledger::open(a.clone()).unwrap()).unwrap().is_empty());
                let away = |d: &MemoryStorage| Ledger::open(d.clone()).unwrap().balance(&w(AWAY), &Asset::Credits);
                assert_eq!((away(&a), away(&b)), (900, -900));
            }
        }
    }
}

#[test]
fn a_refused_parcel_goes_back_and_can_never_be_opened() {
    let (a, b, p) = two();
    let (mut from, mut to) = (Ledger::open(a.clone()).unwrap(), Ledger::open(b.clone()).unwrap());
    parcel::send(&mut from, &p).unwrap();
    p.refuse(&mut to).unwrap();
    assert!(matches!(p.open(&mut to), Err(LedgerError::TxReused(_))));
    p.take_back(&mut from).unwrap();
    p.take_back(&mut from).unwrap();
    assert!(has_ann(&a) && !has_ann(&b));
    assert!(parcel::waiting(&mut from).unwrap().is_empty());

    // The other way about: once opened it cannot be refused.
    let (a, b, p) = two();
    let (mut from, mut to) = (Ledger::open(a).unwrap(), Ledger::open(b).unwrap());
    parcel::send(&mut from, &p).unwrap();
    p.open(&mut to).unwrap();
    assert!(matches!(p.refuse(&mut to), Err(LedgerError::TxReused(_))));
}

#[test]
fn a_player_can_go_there_and_back_and_no_parcel_works_twice() {
    let (a, b, p) = two();
    let (mut one, mut two) = (Ledger::open(a).unwrap(), Ledger::open(b).unwrap());
    for trip in 0..5u128 {
        let p = Parcel { id: TxId(60 + trip), ..p.clone() };
        let (from, to) = if trip % 2 == 0 { (&mut one, &mut two) } else { (&mut two, &mut one) };
        parcel::send(from, &p).unwrap();
        p.open(to).unwrap();
        parcel::delivered(from, p.id).unwrap();
        assert_eq!((from.credits(ANN), to.credits(ANN)), (0, 900));
        assert!(from.holder(SHIP).is_none() && to.holder(SHIP).is_some());
        from.audit().unwrap();
        to.audit().unwrap();
        // The same goods in another wrapping: the ship is here, so it cannot come again.
        assert!(Parcel { id: TxId(99), ..p.clone() }.open(to).is_err());
    }
    // More than she has, or nothing at all.
    let greedy = Parcel { id: TxId(98), holdings: vec![(w(ANN), Asset::Credits, 901)], ..p.clone() };
    assert!(matches!(parcel::send(&mut two, &greedy), Err(LedgerError::NotHeld { .. })));
    assert_eq!(parcel::send(&mut two, &Parcel { holdings: vec![], ..p }), Err(LedgerError::NothingSent));
}
