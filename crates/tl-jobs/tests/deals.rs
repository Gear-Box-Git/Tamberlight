//! Contracts between players, and trade.
mod common;
use common::*;
use tl_core::{msg::Refusal, AccountId, ItemId, TxId};
use tl_jobs::*;
use tl_ledger::{derive_id, npc_account, Asset, Entry, Fault, Holder, MemoryStorage, Place, MINT};

const CAT: AccountId = AccountId(1002);
type J = Jobs<MemoryStorage>;

fn refused<T: std::fmt::Debug>(r: Result<T, JobError>) -> Refusal {
    match r {
        Err(JobError::Refused(r)) => r,
        other => panic!("expected a refusal, got {other:?}"),
    }
}
fn at(name: &str, now: u64) -> Ctx {
    Ctx::new(TxId(derive_id(name, &[])), now)
}
fn id(name: &str) -> u64 {
    deal_id(ctx(name).tx)
}
fn site(s: &str) -> Place {
    Place::Site(s.into())
}

/// Three players with 10,000 credits each who may give freely.
fn friends(j: &mut J) -> Result<(), JobError> {
    for who in [ANN, BOB, CAT] {
        j.new_player(who)?;
        let have = j.content().new_player.credits;
        j.ledger_mut().apply(TxId(derive_id("gift", &[who.0])), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 10_000 - have))?;
        for n in 0..SETTLED_AFTER_JOBS {
            settle(j, who, n)?;
        }
    }
    Ok(())
}
/// Marks a job as done by finishing the cheapest way there is: the test talks to the store itself.
fn settle(j: &mut J, who: AccountId, n: u32) -> Result<(), JobError> {
    let mut p = j.player(who).unwrap().clone();
    if p.done.values().sum::<u32>() > n {
        return Ok(());
    }
    p.done.insert("tests".into(), n + 1);
    let tx = TxId(derive_id("settle", &[who.0, n.into()]));
    let record = tl_ledger::RecordChange::put(KIND_PLAYER, format!("{:032x}", who.0), serde_json::to_vec(&p).unwrap());
    j.ledger_mut().commit(tl_ledger::Batch { tx, entries: vec![], records: vec![record] })?;
    j.ledger_mut().reload()?;
    j.update(0)
}
fn three() -> (MemoryStorage, J) {
    let (disk, mut j) = fresh();
    friends(&mut j).unwrap();
    j.take_notices();
    (disk, j)
}
/// A crate that belongs to a player.
fn stock(j: &mut J, who: AccountId, good: &str, place: &str, name: &str) -> Result<ItemId, JobError> {
    let kg = j.content().goods[good].crate_mass_kg as i64;
    let ore = Entry::transfer(Holder::wallet(MINT), Holder::new(who, site(place)), Asset::Bulk(good.into()), kg);
    j.ledger_mut().apply(TxId(derive_id("dug", &[ctx(name).tx.0])), &ore)?;
    j.pack(ctx(name), who, good, site(place))?;
    Ok(crate_id(ctx(name).tx))
}
fn terms(share_bp: u16, least_share: i64, costs: i64) -> Contract {
    Contract { about: "the blue Tern".into(), count: 3, share_bp, least_share, costs }
}
fn wanted(kind: &str, crates: Vec<ItemId>, flat: i64, terms: Contract) -> NewContract {
    NewContract { kind: kind.into(), terms, from: "corrin.freight".into(), to: "vantry.pad".into(), crates, flat, bond: 0, hours: 24 }
}
fn hand_over(j: &mut J, who: AccountId, item: ItemId) -> Result<(), JobError> {
    j.pick_up(ctx(&format!("up {item:?}")), who, item)?;
    j.set_down(ctx(&format!("down {item:?}")), who, item, Some("vantry.pad"))?;
    Ok(())
}
fn money(j: &J) -> [i64; 3] {
    [ANN, BOB, CAT].map(|w| j.ledger().credits(w))
}

#[test]
fn every_kind_of_contract_pays_what_was_locked() {
    for (key, def) in content().contracts {
        let (_, mut j) = three();
        let start = j.ledger_mut().audit().unwrap();
        let crates = if def.steps.iter().any(|s| s.goal == Goal::Deliver) {
            vec![stock(&mut j, ANN, "air_filters", "corrin.freight", "one").unwrap(), stock(&mut j, ANN, "air_filters", "corrin.freight", "two").unwrap()]
        } else {
            vec![]
        };
        j.post(ctx("post"), ANN, wanted(&key, crates.clone(), 900, terms(0, 0, 0))).unwrap();
        assert_eq!(money(&j), [9_100, 10_000, 10_000], "{key}: the pay is locked at once");
        assert_eq!(refused(j.sign(ctx("own"), ANN, id("post"), 1, &[])), Refusal::NotAllowed);
        j.sign(ctx("sign"), BOB, id("post"), 2, &[CrewMember { who: CAT, weight: 1 }]).unwrap();
        assert_eq!(refused(j.sign(ctx("late"), CAT, id("post"), 1, &[])), Refusal::Gone);
        assert_eq!(refused(j.unpost(ctx("too late"), ANN, id("post"))), Refusal::Gone);
        for (i, s) in def.steps.iter().enumerate() {
            match &s.goal {
                Goal::Do(verb, what, n) => {
                    let all = if *n == 0 { 3 } else { *n };
                    if all > 1 {
                        j.did(ctx(&format!("most {i}")), BOB, Some(id("post")), *verb, what, all - 1).unwrap();
                        assert!(j.job(id("post")).is_some(), "{key}: paid before the work was done");
                    }
                    j.did(ctx(&format!("rest {i}")), CAT, Some(id("post")), *verb, what, 1).unwrap();
                }
                Goal::Load => {}
                Goal::Deliver => crates.iter().for_each(|c| hand_over(&mut j, BOB, *c).unwrap()),
                other => panic!("{key}: this test cannot do {other:?}"),
            }
        }
        assert!(j.job(id("post")).is_none(), "{key}: not finished");
        assert_eq!(money(&j), [9_100, 10_600, 10_300], "{key}");
        for c in &crates {
            assert_eq!(j.ledger().holder(*c), Some(&Holder::new(ANN, Place::Store("vantry.pad".into()))));
        }
        assert_eq!(j.ledger_mut().audit().unwrap().credits, start.credits);
        assert!(j.take_notices().iter().any(|n| matches!(n, Notice::JobClosed { to: ANN, how: Closed::Paid, .. })));
    }
}

#[test]
fn a_share_follows_the_goods_even_when_a_friend_gets_them_free() {
    let (_, mut j) = three();
    let c: Vec<ItemId> = ["a", "b"].map(|n| stock(&mut j, ANN, "tea_and_coffee", "corrin.freight", n).unwrap()).to_vec();
    j.post(ctx("post"), ANN, wanted("contract_haul", c.clone(), 0, terms(5_000, 50, 10))).unwrap();
    j.sign(ctx("sign"), BOB, id("post"), 1, &[]).unwrap();
    hand_over(&mut j, BOB, c[0]).unwrap();
    // Sold before the last crate arrived: 30 less 10 agreed costs, half of it.
    j.fetch(ctx("fetch a"), ANN, c[0]).unwrap();
    let mut t = SwapTable::new(ANN, CAT);
    t.offer(ANN, 0, vec![c[0]]).unwrap();
    t.agree(ANN, 1).unwrap();
    t.agree(CAT, 1).unwrap();
    j.swap(ctx("free"), &t).unwrap();
    assert_eq!(j.ledger().holder(c[0]).unwrap().owner, CAT);
    assert_eq!(money(&j), [10_000 - 50 - 10, 10_010, 10_000]);
    hand_over(&mut j, BOB, c[1]).unwrap();
    assert!(j.job(id("post")).is_none());
    // Sold well: half of 60.
    j.fetch(ctx("fetch b"), ANN, c[1]).unwrap();
    j.list(ctx("stall"), ANN, c[1], 60).unwrap();
    j.buy(ctx("buy"), CAT, id("stall")).unwrap();
    assert_eq!(money(&j), [10_000 - 50 - 10 + 30, 10_040, 9_940]);
    // The least was promised, so the last 10 come out of what was locked and the rest goes back.
    j.update(1_000 + 40 * 86_400).unwrap();
    assert_eq!(money(&j), [10_010, 10_050, 9_940]);
    assert!(j.share(id("post")).is_none());
    j.ledger_mut().audit().unwrap();
}

#[test]
fn a_broken_contract_pays_the_share_of_what_arrived() {
    let (_, mut j) = three();
    let c: Vec<ItemId> = ["a", "b"].map(|n| stock(&mut j, ANN, "tea_and_coffee", "corrin.freight", n).unwrap()).to_vec();
    let w = NewContract { bond: 60, ..wanted("contract_haul", c.clone(), 200, terms(1_000, 100, 0)) };
    assert_eq!(refused(j.post(ctx("greedy"), ANN, NewContract { bond: 61, ..w.clone() })), Refusal::Invalid, "the bond is at most what the goods are worth");
    j.post(ctx("post"), ANN, w).unwrap();
    j.sign(ctx("sign"), BOB, id("post"), 1, &[]).unwrap();
    assert_eq!(refused(j.pick_up(ctx("sabotage"), ANN, c[0])), Refusal::NotAllowed, "the poster cannot take the crates back");
    hand_over(&mut j, BOB, c[0]).unwrap();
    j.pick_up(ctx("up"), BOB, c[1]).unwrap();
    j.abandon(ctx("stop"), BOB, id("post")).unwrap();
    // Half the flat pay earned, the bond lost, half the least share still promised.
    assert_eq!(money(&j), [10_000 - 100 - 50 + 60, 10_000 + 100 - 60, 10_000]);
    assert_eq!(j.ledger().holder(c[1]), Some(&Holder::new(ANN, Place::Store("corrin.freight".into()))));
    assert_eq!(j.item(c[1]).unwrap().share, None);
    j.fetch(ctx("fetch"), ANN, c[1]).unwrap();
    j.update(1_000 + 40 * 86_400).unwrap();
    assert_eq!(money(&j), [9_910, 10_090, 10_000]);
    j.ledger_mut().audit().unwrap();
}

#[test]
fn scouts_are_paid_when_the_ore_they_found_is_sold() {
    let (_, mut j) = three();
    j.post(ctx("post"), ANN, wanted("contract_scout", vec![], 0, terms(2_000, 50, 0))).unwrap();
    j.sign(ctx("sign"), BOB, id("post"), 1, &[]).unwrap();
    j.did(ctx("f"), BOB, None, Verb::Find, "find", 1).unwrap();
    j.did(ctx("p"), BOB, None, Verb::Place, "beacon", 1).unwrap();
    let ore = stock(&mut j, ANN, "air_filters", "corrin.freight", "ore").unwrap();
    assert_eq!(refused(j.link(ctx("wrong"), 77, ore)), Refusal::Gone);
    j.link(ctx("link"), id("post"), ore).unwrap();
    assert_eq!(refused(j.link(ctx("again"), id("post"), ore)), Refusal::NotAllowed);
    assert_eq!(refused(j.unpack(ctx("dodge"), ANN, ore)), Refusal::NotAllowed);
    let shop = npc_account("vantry.clinic");
    j.sell_to_shop(ctx("sale"), ANN, ore, shop, Place::Store("vantry.clinic".into()), 1_000).unwrap();
    assert_eq!(money(&j), [10_000 - 50 + 800, 10_200, 10_000]);
    j.sold_loose(ctx("loose"), id("post"), 500).unwrap();
    assert_eq!(money(&j)[1], 10_300);
    j.update(1_000 + 40 * 86_400).unwrap();
    assert_eq!(money(&j), [10_700, 10_300, 10_000], "the least is not paid twice");
}

#[test]
fn unsigned_and_unfinished_contracts_give_the_money_back() {
    let (_, mut j) = three();
    let w = wanted("contract_escort", vec![], 500, terms(1_000, 100, 0));
    j.post(ctx("one"), ANN, w.clone()).unwrap();
    assert_eq!(refused(j.unpost(ctx("x"), BOB, id("one"))), Refusal::NotAllowed);
    j.unpost(ctx("back"), ANN, id("one")).unwrap();
    assert_eq!(money(&j)[0], 10_000);
    j.post(ctx("two"), ANN, w.clone()).unwrap();
    j.update(1_000 + 86_400).unwrap();
    assert_eq!((money(&j)[0], j.postings().count()), (10_000, 0));
    j.post(ctx("three"), ANN, w.clone()).unwrap();
    j.sign(ctx("sign"), BOB, id("three"), 1, &[]).unwrap();
    j.did(ctx("lost"), BOB, None, Verb::Lose, "ward", 1).unwrap();
    assert_eq!(money(&j), [10_000; 3], "a lost ward ends it unpaid");
    for bad in [
        NewContract { flat: 49, terms: terms(0, 0, 0), ..w.clone() },
        NewContract { flat: -5, ..w.clone() },
        NewContract { terms: terms(9_001, 100, 0), ..w.clone() },
        NewContract { terms: terms(1_000, 0, 0), ..w.clone() },
        NewContract { kind: "first_delivery".into(), ..w.clone() },
        NewContract { bond: 1, ..w.clone() },
        NewContract { hours: 0, ..w.clone() },
        NewContract { to: "nowhere".into(), ..w.clone() },
    ] {
        assert_eq!(refused(j.post(ctx(&format!("{bad:?}")), ANN, bad.clone())), Refusal::Invalid, "{bad:?}");
    }
    assert_eq!(refused(j.post(ctx("rich"), ANN, NewContract { flat: 10_000, ..w })), Refusal::NotEnoughMoney);
}

#[test]
fn a_swap_needs_both_to_agree_to_the_same_table() {
    let (_, mut j) = three();
    let tea = stock(&mut j, ANN, "tea_and_coffee", "corrin.freight", "tea").unwrap();
    let job = accept(&mut j, ANN, "first_delivery");
    let ship = j.player(ANN).unwrap().first_ship;
    let mut t = SwapTable::new(ANN, BOB);
    t.offer(ANN, 0, vec![tea]).unwrap();
    t.offer(BOB, 500, vec![]).unwrap();
    assert!(!t.agree(ANN, 2).unwrap());
    // Bob lowers his money at the last moment. Ann's agreement no longer counts.
    t.offer(BOB, 5, vec![]).unwrap();
    assert_eq!(t.agree(BOB, 2), Err(Refusal::Invalid));
    assert!(!t.agree(BOB, 3).unwrap());
    assert_eq!(refused(j.swap(ctx("early"), &t)), Refusal::NotAllowed);
    t.offer(BOB, 500, vec![]).unwrap();
    t.agree(ANN, 4).unwrap();
    assert!(t.agree(BOB, 4).unwrap());
    j.swap(ctx("swap"), &t).unwrap();
    j.swap(ctx("swap"), &t).unwrap();
    assert_eq!(money(&j), [10_500, 9_500, 10_000]);
    assert_eq!(j.ledger().holder(tea).unwrap().owner, BOB);
    for thing in [tea, job.crates[0], ship] {
        let mut t = SwapTable::new(ANN, BOB);
        t.offer(ANN, 0, vec![thing]).unwrap();
        t.agree(ANN, 1).unwrap();
        t.agree(BOB, 1).unwrap();
        assert_eq!(refused(j.swap(ctx(&format!("{thing:?}")), &t)), Refusal::NotAllowed, "not Ann's to give");
    }
    let mut poor = SwapTable::new(ANN, BOB);
    poor.offer(BOB, 1_000_000, vec![tea]).unwrap();
    poor.agree(ANN, 1).unwrap();
    poor.agree(BOB, 1).unwrap();
    assert_eq!(refused(j.swap(ctx("poor"), &poor)), Refusal::NotEnoughMoney);
    assert_eq!(j.ledger().holder(tea).unwrap().owner, BOB, "all or nothing");
}

#[test]
fn what_is_carried_changes_hands() {
    let (_, mut j) = three();
    let a = stock(&mut j, ANN, "tea_and_coffee", "corrin.freight", "a").unwrap();
    let b = stock(&mut j, BOB, "air_filters", "corrin.freight", "b").unwrap();
    j.pick_up(ctx("a up"), ANN, a).unwrap();
    j.pick_up(ctx("b up"), BOB, b).unwrap();
    let mut t = SwapTable::new(ANN, BOB);
    t.offer(ANN, 0, vec![a]).unwrap();
    t.agree(ANN, 1).unwrap();
    t.agree(BOB, 1).unwrap();
    assert_eq!(refused(j.swap(ctx("full"), &t)), Refusal::Busy);
    t.offer(BOB, 0, vec![b]).unwrap();
    t.agree(ANN, 2).unwrap();
    t.agree(BOB, 2).unwrap();
    j.swap(ctx("both"), &t).unwrap();
    assert_eq!(j.ledger().holder(a), Some(&Holder::new(BOB, Place::Hands(BOB))));
    assert_eq!(j.ledger().holder(b), Some(&Holder::new(ANN, Place::Hands(ANN))));
}

#[test]
fn stalls_sell_once_and_give_back() {
    let (_, mut j) = three();
    let tea = stock(&mut j, ANN, "tea_and_coffee", "corrin.freight", "tea").unwrap();
    j.list(ctx("stall"), ANN, tea, 40).unwrap();
    assert_eq!(refused(j.pick_up(ctx("grab"), ANN, tea)), Refusal::Gone);
    assert_eq!(refused(j.list(ctx("twice"), ANN, tea, 40)), Refusal::NotAllowed);
    assert_eq!(refused(j.fetch(ctx("fetch"), ANN, tea)), Refusal::NotAllowed);
    assert_eq!(refused(j.unlist(ctx("not yours"), BOB, id("stall"))), Refusal::NotAllowed);
    j.unlist(ctx("back"), ANN, id("stall")).unwrap();
    j.list(ctx("stall 2"), ANN, tea, 40).unwrap();
    j.buy(ctx("buy"), BOB, id("stall 2")).unwrap();
    assert_eq!(refused(j.buy(ctx("buy too"), CAT, id("stall 2"))), Refusal::Gone);
    assert_eq!(money(&j), [10_040, 9_960, 10_000]);
    j.pick_up(ctx("mine"), BOB, tea).unwrap();
}

#[test]
fn standing_orders_lock_money_and_return_the_rest() {
    let (_, mut j) = three();
    let order = |crates| NewOrder { good: "tea_and_coffee".into(), site: "corrin.freight".into(), price: 45, crates, hours: 10 };
    j.order(ctx("order"), ANN, order(3)).unwrap();
    assert_eq!(money(&j)[0], 10_000 - 135);
    let tea = stock(&mut j, BOB, "tea_and_coffee", "corrin.freight", "tea").unwrap();
    let away = stock(&mut j, BOB, "tea_and_coffee", "vantry.pad", "away").unwrap();
    let dust = stock(&mut j, BOB, "air_filters", "corrin.freight", "dust").unwrap();
    let hurt = stock(&mut j, BOB, "tea_and_coffee", "corrin.freight", "hurt").unwrap();
    j.knock(hurt, 12.0).unwrap();
    j.fill(ctx("fill"), BOB, id("order"), tea).unwrap();
    assert_eq!(j.ledger().holder(tea), Some(&Holder::new(ANN, Place::Store("corrin.freight".into()))));
    assert_eq!(refused(j.fill(ctx("1"), BOB, id("order"), tea)), Refusal::NotAllowed);
    assert_eq!(refused(j.fill(ctx("2"), BOB, id("order"), away)), Refusal::TooFar);
    assert_eq!(refused(j.fill(ctx("3"), BOB, id("order"), dust)), Refusal::Invalid);
    assert_eq!(refused(j.fill(ctx("4"), BOB, id("order"), hurt)), Refusal::Invalid);
    assert_eq!(refused(j.cancel_order(ctx("5"), BOB, id("order"))), Refusal::NotAllowed);
    j.update(1_000 + 36_000).unwrap();
    assert_eq!(money(&j), [9_955, 10_045, 10_000]);
    j.order(ctx("order 2"), CAT, order(2)).unwrap();
    j.cancel_order(ctx("stop"), CAT, id("order 2")).unwrap();
    assert_eq!((money(&j)[2], j.orders().count()), (10_000, 0));
}

#[test]
fn new_accounts_can_give_little_away_by_any_road() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    j.new_player(BOB).unwrap();
    j.ledger_mut().apply(TxId(5), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 50_000)).unwrap();
    j.send_money(ctx("a"), ANN, BOB, 900).unwrap();
    assert_eq!(refused(j.send_money(ctx("b"), ANN, BOB, 101)), Refusal::NotAllowed);
    assert_eq!(refused(j.post(ctx("c"), ANN, wanted("contract_escort", vec![], 101, terms(0, 0, 0)))), Refusal::NotAllowed);
    let tea = stock(&mut j, BOB, "tea_and_coffee", "corrin.freight", "tea").unwrap();
    j.list(ctx("stall"), BOB, tea, 30 + 101).unwrap();
    assert_eq!(refused(j.buy(ctx("d"), ANN, id("stall"))), Refusal::NotAllowed, "paying far too much is a gift");
    let mut t = SwapTable::new(ANN, BOB);
    t.offer(ANN, 101, vec![]).unwrap();
    t.agree(ANN, 1).unwrap();
    t.agree(BOB, 1).unwrap();
    assert_eq!(refused(j.swap(ctx("e"), &t)), Refusal::NotAllowed);
    let order = NewOrder { good: "air_filters".into(), site: "corrin.freight".into(), price: 119, crates: 1, hours: 1 };
    assert_eq!(refused(j.order(ctx("f"), ANN, order)), Refusal::NotAllowed);
    j.send_money(at("tomorrow", 1_000 + 86_400), ANN, BOB, 1_000).unwrap();
}

#[test]
fn loose_goods_become_crates_and_back() {
    let (_, mut j) = three();
    let tea = stock(&mut j, ANN, "tea_and_coffee", "corrin.freight", "tea").unwrap();
    assert!(j.pack(ctx("more"), ANN, "tea_and_coffee", site("corrin.freight")).is_err(), "nothing left to pack");
    j.knock(tea, 12.5).unwrap();
    j.unpack(ctx("open"), ANN, tea).unwrap();
    assert_eq!(j.ledger().balance(&Holder::new(ANN, site("corrin.freight")), &Asset::Bulk("tea_and_coffee".into())), 15);
    j.ledger_mut().audit().unwrap();
}

/// One long story that uses every call, safe to start again from the top at any moment.
fn story(j: &mut J) -> Result<(), JobError> {
    friends(j)?;
    let c = [stock(j, ANN, "tea_and_coffee", "corrin.freight", "a")?, stock(j, ANN, "tea_and_coffee", "corrin.freight", "b")?];
    let late = |name: &str| at(name, 90_000);
    let bonded = NewContract { bond: 50, ..wanted("contract_haul", c.to_vec(), 300, terms(5_000, 50, 10)) };
    j.post(ctx("post"), ANN, bonded)?;
    j.post(ctx("unwanted"), ANN, wanted("contract_guard", vec![], 100, terms(0, 0, 0)))?;
    j.unpost(ctx("unpost"), ANN, id("unwanted"))?;
    j.sign(ctx("sign"), BOB, id("post"), 1, &[CrewMember { who: CAT, weight: 1 }])?;
    for item in c {
        hand_over(j, BOB, item)?;
        j.fetch(ctx(&format!("fetch {item:?}")), ANN, item)?;
    }
    j.list(ctx("list"), ANN, c[0], 80)?;
    j.buy(ctx("buy"), BOB, id("list"))?;
    let mut t = SwapTable::new(ANN, CAT);
    let _ = t.offer(ANN, 7, vec![c[1]]);
    let _ = t.offer(CAT, 90, vec![]);
    let _ = (t.agree(ANN, 2), t.agree(CAT, 2));
    j.swap(ctx("swap"), &t)?;
    j.order(ctx("order"), ANN, NewOrder { good: "tea_and_coffee".into(), site: "vantry.pad".into(), price: 33, crates: 2, hours: 10 })?;
    j.fill(ctx("fill"), CAT, id("order"), c[1])?;
    j.cancel_order(ctx("cancel"), ANN, id("order"))?;
    j.send_money(ctx("send"), CAT, ANN, 12)?;
    j.post(late("again"), ANN, wanted("contract_guard", vec![], 100, terms(1_000, 60, 0)))?;
    j.update(90_000 + 40 * 86_400)
}

#[test]
fn trade_survives_a_crash_at_every_save() {
    let (disk, mut calm) = fresh();
    let opened = disk.commits();
    story(&mut calm).unwrap();
    let (want, saves) = ((money(&calm), calm.ledger_mut().audit().unwrap()), disk.commits() - opened);
    assert_eq!((calm.postings().count(), calm.orders().count(), calm.listings().count()), (0, 0, 0));
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for restart in [true, false] {
            for n in 0..saves {
                let (disk, mut j) = fresh();
                disk.fail_after(n, fault);
                let _ = story(&mut j);
                disk.restart();
                if restart {
                    j = open(&disk).unwrap();
                }
                story(&mut j).unwrap();
                assert_eq!((money(&j), j.ledger_mut().audit().unwrap()), want, "{fault:?} at save {n}, restart {restart}");
            }
        }
    }
}
