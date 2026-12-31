use tl_core::{AccountId, ItemId, TxId};
use tl_ledger::*;

const ANN: AccountId = AccountId(10);
const BOB: AccountId = AccountId(11);

fn site(owner: AccountId) -> Holder {
    Holder::new(owner, Place::Site("corrin.hangar".into()))
}
fn w(owner: AccountId) -> Holder {
    Holder::wallet(owner)
}
fn funded() -> (MemoryStorage, Ledger<MemoryStorage>) {
    let disk = MemoryStorage::new();
    let mut l = Ledger::open(disk.clone()).unwrap();
    l.apply(TxId(1), &Entry::credits(w(MINT), w(ANN), 100)).unwrap();
    (disk, l)
}

#[test]
fn memory_storage_conforms() {
    let disk = MemoryStorage::new();
    conformance::check(|| disk.clone());
}

#[test]
fn places_survive_as_text() {
    for p in [Place::Wallet, Place::Loose, Place::Escrow(9), Place::Hands(ANN), Place::Ship(ItemId(u128::MAX)), Place::Site("a:b".into()), Place::Store("".into())] {
        assert_eq!(p.to_string().parse::<Place>().unwrap(), p);
    }
    for a in [Asset::Credits, Asset::Item(ItemId(3)), Asset::Bulk("drinking_water".into())] {
        assert_eq!(a.to_string().parse::<Asset>().unwrap(), a);
    }
    assert!("item:x".parse::<Asset>().is_err());
    for bad in ["", "wallet:", "escrow:-1", "hands:zz", "moon:1"] {
        assert!(bad.parse::<Place>().is_err(), "{bad}");
    }
}

/// Saved data depends on these. If this fails, every id already on disk has changed meaning.
#[test]
fn derived_ids_never_change() {
    assert_ne!(derive_id("a", &[1]), derive_id("a", &[2]));
    assert_ne!(derive_id("a", &[1, 2]), derive_id("a", &[2, 1]));
    assert_eq!(npc_account("vantry.clinic"), AccountId(225001508523066586048587483027915433049));
}

#[test]
fn refuses_bad_changes_and_leaves_no_trace() {
    let (disk, mut l) = funded();
    let item = ItemId(5);
    l.apply(TxId(2), &Entry::item(w(MINT), site(ANN), item)).unwrap();
    let before = l.audit().unwrap();
    let commits = disk.commits();

    let lopsided = [Entry { holder: w(ANN), asset: Asset::Credits, amount: 5 }];
    assert_eq!(l.apply(TxId(3), &lopsided), Err(LedgerError::Unbalanced(Asset::Credits)));
    assert!(matches!(l.apply(TxId(3), &Entry::credits(w(ANN), w(BOB), 101)), Err(LedgerError::NotHeld { .. })));
    // A negative transfer is theft from the other side.
    assert!(matches!(l.apply(TxId(3), &Entry::credits(w(ANN), w(BOB), -1)), Err(LedgerError::NotHeld { .. })));
    assert!(matches!(l.apply(TxId(3), &Entry::item(site(BOB), site(ANN), item)), Err(LedgerError::NotHeld { .. })));
    assert_eq!(l.apply(TxId(3), &Entry::item(w(MINT), site(BOB), item)), Err(LedgerError::ItemUsed(item)));
    assert!(matches!(l.apply(TxId(3), &Entry::transfer(w(MINT), site(BOB), Asset::Item(ItemId(6)), 2)), Err(LedgerError::ItemUsed(_))));
    assert!(matches!(l.apply(TxId(3), &Entry::item(site(ANN), w(ANN), item)), Err(LedgerError::WrongPlace { .. })));
    assert!(matches!(l.apply(TxId(3), &Entry::credits(w(ANN), site(ANN), 1)), Err(LedgerError::WrongPlace { .. })));
    let huge = [Entry::credits(w(MINT), w(ANN), i64::MAX)].concat();
    assert_eq!(l.apply(TxId(3), &huge), Err(LedgerError::TooLarge));

    assert_eq!(l.audit().unwrap(), before);
    assert_eq!(disk.commits(), commits, "a refused change must not reach storage");
}

#[test]
fn bulk_goods_are_counted_in_kilograms() {
    let (_, mut l) = funded();
    let water = Asset::Bulk("drinking_water".into());
    let silo = Holder::new(ANN, Place::Store("vantry.silo".into()));
    l.apply(TxId(2), &Entry::transfer(w(MINT), silo.clone(), water.clone(), 500)).unwrap();
    let tank = Holder::new(BOB, Place::Ship(ItemId(9)));
    assert!(matches!(l.apply(TxId(3), &Entry::transfer(silo.clone(), tank.clone(), water.clone(), 501)), Err(LedgerError::NotHeld { .. })));
    l.apply(TxId(3), &Entry::transfer(silo.clone(), tank.clone(), water.clone(), 200)).unwrap();
    l.apply(TxId(4), &Entry::transfer(tank.clone(), w(MINT), water.clone(), 50)).unwrap();
    assert_eq!((l.balance(&silo, &water), l.balance(&tank, &water)), (300, 150));
    assert!(matches!(l.apply(TxId(5), &Entry::transfer(tank, w(ANN), water, 1)), Err(LedgerError::WrongPlace { .. })));
    l.audit().unwrap();
}

#[test]
fn scrapped_items_never_return() {
    let (_, mut l) = funded();
    let item = ItemId(5);
    l.apply(TxId(2), &Entry::item(w(MINT), site(ANN), item)).unwrap();
    l.apply(TxId(3), &Entry::item(site(ANN), w(SCRAP), item)).unwrap();
    assert_eq!(l.holder(item), None);
    assert!(l.apply(TxId(4), &Entry::item(w(MINT), site(ANN), item)).is_err());
    assert!(l.apply(TxId(4), &Entry::item(w(SCRAP), site(ANN), item)).is_err());
    assert!(l.apply(TxId(4), &Entry::item(w(SCRAP), w(MINT), item)).is_err());
    assert_eq!(l.audit().unwrap(), Audit { credits: 100, items: 0, scrapped: 1 });
}

#[test]
fn repeating_a_change_does_nothing_and_reusing_its_id_is_refused() {
    let (_, mut l) = funded();
    let pay = Entry::credits(w(ANN), w(BOB), 100);
    l.apply(TxId(2), &pay).unwrap();
    // Ann is now broke, but the repeat still succeeds because it already happened.
    l.apply(TxId(2), &pay).unwrap();
    assert_eq!((l.credits(ANN), l.credits(BOB)), (0, 100));
    assert_eq!(l.apply(TxId(2), &Entry::credits(w(BOB), w(ANN), 100)), Err(LedgerError::TxReused(TxId(2))));
}

#[test]
fn a_commit_that_fails_after_saving_is_not_paid_twice() {
    for fault in [Fault::BeforeCommit, Fault::AfterCommit] {
        let (disk, mut l) = funded();
        let pay = Entry::credits(w(ANN), w(BOB), 60);
        disk.fail_after(0, fault);
        assert!(matches!(l.apply(TxId(2), &pay), Err(LedgerError::Storage(_))));
        assert_eq!(l.apply(TxId(2), &pay), Err(LedgerError::NeedsReload));
        disk.restart();
        l.reload().unwrap();
        l.apply(TxId(2), &pay).unwrap();
        assert_eq!((l.credits(ANN), l.credits(BOB)), (40, 60), "{fault:?}");
        l.audit().unwrap();
    }
}

#[test]
fn a_lost_reply_is_settled_at_once() {
    let (disk, mut l) = funded();
    disk.fail_after(0, Fault::LostReply);
    l.apply(TxId(2), &Entry::credits(w(ANN), w(BOB), 60)).unwrap();
    assert_eq!((l.credits(ANN), l.credits(BOB)), (40, 60));
    l.audit().unwrap();
}

/// Thousands of random changes, good and bad, with crashes, against a separate simple count.
#[test]
fn random_changes_and_crashes_lose_nothing() {
    for seed in 1..=20u64 {
        let mut rng = seed.wrapping_mul(0x9e37_79b9_7f4a_7c15);
        let mut roll = |n: u64| {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            rng % n
        };
        let disk = MemoryStorage::new();
        let mut l = Ledger::open(disk.clone()).unwrap();
        let people: Vec<AccountId> = (10..15).map(AccountId).collect();
        let mut minted = 0i64;
        let mut made = 0usize;
        for (i, p) in people.iter().enumerate() {
            l.apply(TxId(1 + i as u128), &Entry::credits(w(MINT), w(*p), 1000)).unwrap();
            minted += 1000;
        }
        for step in 0..500u128 {
            let a = people[roll(5) as usize];
            let b = people[roll(5) as usize];
            let item = ItemId(100 + u128::from(roll(30)));
            let spot = |n: u64, who| match n {
                0 => Holder::new(who, Place::Hands(who)),
                1 => Holder::new(who, Place::Ship(ItemId(7))),
                2 => Holder::new(who, Place::Loose),
                _ => site(who),
            };
            let kind = roll(5);
            let entries = match kind {
                0 => Entry::credits(w(a), w(b), roll(1500) as i64),
                1 => Entry::credits(w(a), Holder::new(a, Place::Escrow(roll(3))), roll(300) as i64),
                2 => Entry::credits(Holder::new(a, Place::Escrow(roll(3))), w(b), roll(300) as i64),
                3 => Entry::item(w(MINT), spot(roll(4), a), item),
                _ => match l.holder(item).cloned() {
                    Some(h) if roll(4) > 0 => Entry::item(h, spot(roll(4), b), item),
                    _ => Entry::item(spot(roll(4), a), spot(roll(4), b), item),
                },
            };
            let tx = TxId(1000 + step);
            if roll(10) == 0 {
                disk.fail_after(0, if roll(2) == 0 { Fault::BeforeCommit } else { Fault::AfterCommit });
            }
            let mut result = l.apply(tx, &entries);
            if matches!(result, Err(LedgerError::Storage(_))) {
                disk.restart();
                l = Ledger::open(disk.clone()).unwrap();
                result = l.apply(tx, &entries);
            }
            disk.restart();
            if result.is_ok() {
                l.apply(tx, &entries).unwrap();
                made += usize::from(kind == 3);
            }
            if step % 25 == 0 {
                l.audit().unwrap();
            }
        }
        let audit = l.audit().unwrap();
        assert_eq!(audit.credits, minted, "seed {seed}");
        assert_eq!(audit.items + audit.scrapped, made, "seed {seed}");
        assert!(made > 20, "the test must actually make items");
    }
}

#[test]
fn what_is_used_up_takes_no_room_beyond_its_id_and_reads_back_the_same() {
    let disk = MemoryStorage::new();
    let mut l = Ledger::open(disk.clone()).unwrap();
    let ann = Holder::new(AccountId(1_000), Place::Site("corrin.freight".into()));
    for n in 0..50 {
        l.apply(TxId(2 * n), &Entry::item(Holder::wallet(MINT), ann.clone(), ItemId(n))).unwrap();
        if n >= 10 {
            l.apply(TxId(2 * n + 1), &Entry::item(ann.clone(), Holder::wallet(SCRAP), ItemId(n))).unwrap();
        }
    }
    for mut l in [l, Ledger::open(disk).unwrap()] {
        assert_eq!(l.holdings().count(), 10, "only what is still there");
        assert_eq!(l.audit().unwrap(), Audit { credits: 0, items: 10, scrapped: 40 });
        for (n, held) in [(5, [-1, 1, 0]), (20, [-1, 0, 1]), (99, [0, 0, 0])] {
            let at = [Holder::wallet(MINT), ann.clone(), Holder::wallet(SCRAP)].map(|h| l.balance(&h, &Asset::Item(ItemId(n))));
            assert_eq!(at, held, "item {n}");
        }
        for n in [5, 20] {
            let again = l.apply(TxId(1_000 + n), &Entry::item(Holder::wallet(MINT), ann.clone(), ItemId(n)));
            assert_eq!(again, Err(LedgerError::ItemUsed(ItemId(n))));
        }
    }
}
