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
    j.swap(ctx("free"), &mut t).unwrap();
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
    // Half the flat pay earned, half the least share still promised. Nothing was destroyed, so the bond goes back.
    assert_eq!(money(&j), [10_000 - 100 - 50, 10_000 + 100, 10_000]);
    assert_eq!(j.ledger().holder(c[1]), Some(&Holder::new(ANN, Place::Store("corrin.freight".into()))));
    assert_eq!(j.item(c[1]).unwrap().share, None);
    j.fetch(ctx("fetch"), ANN, c[1]).unwrap();
    j.update(1_000 + 40 * 86_400).unwrap();
    assert_eq!(money(&j), [9_850, 10_150, 10_000]);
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
    let sale = Entry::credits(Holder::wallet(shop), Holder::wallet(ANN), 500).to_vec();
    j.sell_loose(ctx("loose"), id("post"), sale, 500).unwrap();
    assert_eq!(money(&j)[1], 10_300);
    j.update(1_000 + 40 * 86_400).unwrap();
    assert_eq!(money(&j), [11_200, 10_300, 10_000], "the least is not paid twice");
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
    assert_eq!(refused(j.swap(ctx("early"), &mut t)), Refusal::NotAllowed);
    t.offer(BOB, 500, vec![]).unwrap();
    t.agree(ANN, 4).unwrap();
    assert!(t.agree(BOB, 4).unwrap());
    j.swap(ctx("swap"), &mut t).unwrap();
    j.swap(ctx("swap"), &mut t).unwrap();
    assert_eq!(money(&j), [10_500, 9_500, 10_000]);
    assert_eq!(j.ledger().holder(tea).unwrap().owner, BOB);
    for thing in [tea, job.crates[0], ship] {
        let mut t = SwapTable::new(ANN, BOB);
        t.offer(ANN, 0, vec![thing]).unwrap();
        t.agree(ANN, 1).unwrap();
        t.agree(BOB, 1).unwrap();
        assert_eq!(refused(j.swap(ctx(&format!("{thing:?}")), &mut t)), Refusal::NotAllowed, "not Ann's to give");
    }
    let mut poor = SwapTable::new(ANN, BOB);
    poor.offer(BOB, 1_000_000, vec![tea]).unwrap();
    poor.agree(ANN, 1).unwrap();
    poor.agree(BOB, 1).unwrap();
    assert_eq!(refused(j.swap(ctx("poor"), &mut poor)), Refusal::NotEnoughMoney);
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
    assert_eq!(refused(j.swap(ctx("full"), &mut t)), Refusal::Busy);
    t.offer(BOB, 0, vec![b]).unwrap();
    t.agree(ANN, 2).unwrap();
    t.agree(BOB, 2).unwrap();
    j.swap(ctx("both"), &mut t).unwrap();
    assert_eq!(j.ledger().holder(a), Some(&Holder::new(BOB, Place::Hands(BOB))));
    assert_eq!(j.ledger().holder(b), Some(&Holder::new(ANN, Place::Hands(ANN))));
}

#[test]
fn crates_of_a_story_cannot_change_hands() {
    let (_, mut j) = three();
    let plate = stock(&mut j, ANN, "story_hull_plate", "corrin.freight", "plate").unwrap();
    assert_eq!(refused(j.list(ctx("stall"), ANN, plate, 40)), Refusal::NotAllowed);
    let mut t = SwapTable::new(ANN, BOB);
    t.offer(ANN, 0, vec![plate]).unwrap();
    t.agree(ANN, 1).unwrap();
    t.agree(BOB, 1).unwrap();
    assert_eq!(refused(j.swap(ctx("swap"), &mut t)), Refusal::NotAllowed);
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
    // The first job has to be done before anything can be given at all.
    settle(&mut j, ANN, 0).unwrap();
    settle(&mut j, BOB, 0).unwrap();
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
    assert_eq!(refused(j.swap(ctx("e"), &mut t)), Refusal::NotAllowed);
    let order = NewOrder { good: "air_filters".into(), site: "corrin.freight".into(), price: 119, crates: 1, hours: 1 };
    assert_eq!(refused(j.order(ctx("f"), ANN, order)), Refusal::NotAllowed);
    j.send_money(at("tomorrow", 1_000 + 86_400), ANN, BOB, 1_000).unwrap();
}

/// Otherwise a throwaway account a minute would bring a friend the credits everyone starts with.
#[test]
fn the_money_everyone_starts_with_cannot_be_handed_on() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    j.new_player(BOB).unwrap();
    for n in 0..SETTLED_AFTER_JOBS {
        settle(&mut j, BOB, n).unwrap();
    }
    assert_eq!(refused(j.send_money(ctx("send"), ANN, BOB, 1)), Refusal::NotAllowed);
    // Nor at the usual price: what a friend paid for the crate may be far less.
    let tea = stock(&mut j, BOB, "tea_and_coffee", "corrin.freight", "tea").unwrap();
    j.list(ctx("stall"), BOB, tea, 30).unwrap();
    assert_eq!(refused(j.buy(ctx("buy"), ANN, id("stall"))), Refusal::NotAllowed);
    let order = NewOrder { good: "tea_and_coffee".into(), site: "corrin.freight".into(), price: 30, crates: 9, hours: 1 };
    assert_eq!(refused(j.order(ctx("order"), ANN, order)), Refusal::NotAllowed);
    assert_eq!(refused(j.post(ctx("post"), ANN, wanted("contract_escort", vec![], 100, terms(0, 0, 0)))), Refusal::NotAllowed);
    let mut t = SwapTable::new(ANN, BOB);
    t.offer(ANN, 1, vec![]).unwrap();
    t.agree(ANN, 1).unwrap();
    t.agree(BOB, 1).unwrap();
    assert_eq!(refused(j.swap(ctx("swap"), &mut t)), Refusal::NotAllowed);
    // A friend may still help a newcomer, and one finished job opens the small daily gift.
    j.send_money(ctx("help"), BOB, ANN, 50).unwrap();
    settle(&mut j, ANN, 0).unwrap();
    j.send_money(ctx("thanks"), ANN, BOB, 50).unwrap();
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

#[test]
fn a_market_sale_scraps_the_crate_and_pays_the_share_once() {
    let (_, mut j) = three();
    j.post(ctx("post"), ANN, wanted("contract_scout", vec![], 0, terms(5_000, 50, 0))).unwrap();
    j.sign(ctx("sign"), BOB, id("post"), 1, &[]).unwrap();
    let tea = stock(&mut j, ANN, "tea_and_coffee", "corrin.freight", "tea").unwrap();
    j.link(ctx("link"), id("post"), tea).unwrap();
    let (till, shelf) = (Holder::wallet(npc_account("vantry.clinic")), Holder::new(npc_account("shop"), Place::Store("vantry.pad".into())));
    let mut sale = Entry::transfer(Holder::wallet(MINT), shelf.clone(), Asset::Bulk("tea_and_coffee".into()), 30).to_vec();
    sale.extend(Entry::credits(till.clone(), Holder::wallet(ANN), 100));
    sale.extend(Entry::credits(till, Holder::wallet(MINT), 2));
    let (minted, items) = j.ledger_mut().audit().map(|a| (a.credits, a.items)).unwrap();
    assert_eq!(refused(j.sell_to_market(ctx("theft"), CAT, tea, sale.clone(), 100)), Refusal::NotAllowed);
    for want in [tl_ledger::Outcome::Applied, tl_ledger::Outcome::AlreadyApplied] {
        assert_eq!(j.sell_to_market(ctx("sale"), ANN, tea, sale.clone(), 100).unwrap(), want);
    }
    assert_eq!(money(&j), [10_000 - 50 + 100 - 50, 10_050, 10_000]);
    assert_eq!(j.ledger().balance(&shelf, &Asset::Bulk("tea_and_coffee".into())), 30);
    assert!(j.item(tea).is_none());
    let after = j.ledger_mut().audit().unwrap();
    assert_eq!((after.credits, after.items), (minted - 2, items - 1));
}

/// What a shop in Vantry hands over for some crates of tea at 100 each.
fn tea_from_the_shop(who: AccountId, crates: i64) -> Vec<Entry> {
    let shelf = Holder::new(npc_account("shop"), Place::Store("vantry.pad".into()));
    let mut sale = Entry::transfer(shelf, Holder::wallet(MINT), Asset::Bulk("tea_and_coffee".into()), 30 * crates).to_vec();
    sale.extend(Entry::credits(Holder::wallet(who), Holder::wallet(npc_account("shop")), 100 * crates));
    sale
}
fn fill_the_shop(j: &mut J) -> Result<(), JobError> {
    let shelf = Holder::new(npc_account("shop"), Place::Store("vantry.pad".into()));
    let goods = Entry::transfer(Holder::wallet(MINT), shelf, Asset::Bulk("tea_and_coffee".into()), 3_000);
    Ok(j.ledger_mut().apply(TxId(derive_id("fill the shop", &[])), &goods)?)
}

#[test]
fn a_market_purchase_makes_crates_once() {
    let (_, mut j) = three();
    fill_the_shop(&mut j).unwrap();
    let items = j.ledger_mut().audit().unwrap().items;
    let buy = |j: &mut J, name: &str, good: &str, n: u32, at: &str, gross| j.buy_from_market(ctx(name), ANN, good, n, site(at), None, tea_from_the_shop(ANN, n.into()), gross);
    for (good, n, at, gross) in [("tea_and_coffee", 0, "vantry.pad", 0), ("tea_and_coffee", 25, "vantry.pad", 2_500), ("tea_and_coffee", 1, "nowhere", 100), ("moon_dust", 1, "vantry.pad", 100), ("tea_and_coffee", 1, "vantry.pad", -1)] {
        assert_eq!(refused(buy(&mut j, "bad", good, n, at, gross)), Refusal::Invalid);
    }
    for want in [tl_ledger::Outcome::Applied, tl_ledger::Outcome::AlreadyApplied] {
        assert_eq!(buy(&mut j, "three", "tea_and_coffee", 3, "vantry.pad", 300).unwrap(), want);
    }
    let paid = j.take_notices().into_iter().filter(|n| matches!(n, Notice::Paid { amount: -300, balance: 9_700, .. })).count();
    assert_eq!((money(&j)[0], paid), (9_700, 1));
    for n in 0..3 {
        let item = bought_id(ctx("three").tx, n);
        assert_eq!(j.ledger().holder(item), Some(&Holder::new(ANN, site("vantry.pad"))));
        assert_eq!(j.item(item).unwrap().kind, ItemKind::Crate { good: "tea_and_coffee".into(), job: None });
    }
    assert_eq!(j.ledger_mut().audit().unwrap().items, items + 3);
    let ship = j.player(ANN).unwrap().first_ship;
    j.buy_from_market(ctx("aboard"), ANN, "tea_and_coffee", 1, Place::Ship(ship), None, tea_from_the_shop(ANN, 1), 100).unwrap();
    assert_eq!(j.ledger().holder(bought_id(ctx("aboard").tx, 0)).unwrap().place, Place::Ship(ship));
    let items = items + 1;
    // More than she has.
    let dear = Entry::credits(Holder::wallet(ANN), Holder::wallet(npc_account("shop")), 9_601).to_vec();
    assert_eq!(refused(j.buy_from_market(ctx("dear"), ANN, "tea_and_coffee", 1, site("vantry.pad"), None, dear, 9_601)), Refusal::NotEnoughMoney);
    assert_eq!(j.ledger_mut().audit().unwrap().items, items + 3);
}

// From the independent review: each of these was a way to cheat or to get stuck.

fn haul(j: &mut J, n: usize, flat: i64, bond: i64) -> Vec<ItemId> {
    let c: Vec<ItemId> = (0..n).map(|i| stock(j, ANN, "tea_and_coffee", "corrin.freight", &format!("tea {i}")).unwrap()).collect();
    j.post(ctx("post"), ANN, NewContract { bond, ..wanted("contract_haul", c.clone(), flat, terms(0, 0, 0)) }).unwrap();
    c
}

#[test]
fn a_poster_gains_nothing_from_a_haul_that_fails() {
    let (_, mut j) = three();
    let c = haul(&mut j, 4, 100, 120);
    j.sign(ctx("sign"), BOB, id("post"), 1, &[]).unwrap();
    c[..3].iter().for_each(|c| hand_over(&mut j, BOB, *c).unwrap());
    j.destroy(ctx("boom"), c[3]).unwrap();
    // Three quarters of the pay, and a quarter of the bond for one crate worth just as much.
    assert_eq!(money(&j), [10_000 - 75 + 30, 10_000 + 75 - 30, 10_000]);
    j.ledger_mut().audit().unwrap();
}

#[test]
fn harm_done_before_signing_is_not_the_haulers() {
    let (_, mut j) = three();
    let c = haul(&mut j, 1, 1_000, 15);
    j.knock(c[0], 12.5).unwrap();
    j.sign(ctx("sign"), BOB, id("post"), 1, &[]).unwrap();
    hand_over(&mut j, BOB, c[0]).unwrap();
    assert_eq!(money(&j), [9_000, 11_000, 10_000]);

    let (_, mut j) = three();
    let c = haul(&mut j, 1, 1_000, 30);
    j.knock(c[0], 12.5).unwrap();
    assert_eq!(refused(j.sign(ctx("sign"), BOB, id("post"), 1, &[])), Refusal::Invalid, "the bond is now more than the goods are worth");
}

#[test]
fn a_swap_of_money_cannot_be_agreed_twice() {
    let (_, mut j) = three();
    let mut t = SwapTable::new(ANN, BOB);
    t.offer(BOB, 500, vec![]).unwrap();
    t.agree(ANN, 1).unwrap();
    t.agree(BOB, 1).unwrap();
    j.swap(ctx("one"), &mut t).unwrap();
    assert_eq!(t.agree(ANN, 1), Err(Refusal::Invalid));
    assert!(!t.agree(ANN, t.rev()).unwrap());
    assert_eq!(refused(j.swap(ctx("two"), &mut t)), Refusal::NotAllowed);
    assert_eq!(money(&j), [10_500, 9_500, 10_000]);
}

#[test]
fn packing_linked_goods_among_others_does_not_hide_their_price() {
    let (_, mut j) = three();
    j.post(ctx("post"), ANN, wanted("contract_scout", vec![], 0, terms(5_000, 50, 0))).unwrap();
    j.sign(ctx("sign"), BOB, id("post"), 1, &[]).unwrap();
    let tea = stock(&mut j, ANN, "tea_and_coffee", "corrin.freight", "tea").unwrap();
    j.link(ctx("link"), id("post"), tea).unwrap();
    let mut items = vec![tea];
    items.extend((0..5).map(|i| stock(&mut j, ANN, "air_filters", "corrin.freight", &format!("f{i}")).unwrap()));
    let back = stock(&mut j, CAT, "tea_and_coffee", "corrin.freight", "back").unwrap();
    let mut t = SwapTable::new(ANN, CAT);
    t.offer(ANN, 0, items).unwrap();
    t.offer(CAT, 1_000, vec![back]).unwrap();
    t.agree(ANN, 2).unwrap();
    t.agree(CAT, 2).unwrap();
    j.swap(ctx("mixed"), &mut t).unwrap();
    // 1,030 came in, 90 of it for the filters.
    assert_eq!(money(&j)[1], 10_000 + (1_030 - 90) / 2);
}

#[test]
fn time_served_is_paid_and_must_fit() {
    let (_, mut j) = three();
    let w = |count, hours| NewContract { hours, ..wanted("contract_guard", vec![], 1_000, Contract { count, ..terms(0, 0, 0) }) };
    assert_eq!(refused(j.post(ctx("long"), ANN, w(61, 1))), Refusal::Invalid);
    j.post(ctx("post"), ANN, w(60, 1)).unwrap();
    j.sign(ctx("sign"), BOB, id("post"), 1, &[]).unwrap();
    j.did(ctx("guard"), BOB, None, Verb::Guard, "ward", 45).unwrap();
    j.did(ctx("lost"), BOB, None, Verb::Lose, "ward", 1).unwrap();
    assert_eq!(money(&j), [9_250, 10_750, 10_000]);
}

#[test]
fn one_contract_cannot_take_over_the_share_of_another() {
    let (_, mut j) = three();
    let c = stock(&mut j, ANN, "tea_and_coffee", "corrin.freight", "tea").unwrap();
    j.post(ctx("scout"), ANN, wanted("contract_scout", vec![], 0, terms(5_000, 50, 0))).unwrap();
    j.sign(ctx("sign scout"), CAT, id("scout"), 1, &[]).unwrap();
    j.post(ctx("haul"), ANN, wanted("contract_haul", vec![c], 0, terms(5_000, 50, 0))).unwrap();
    j.sign(ctx("sign haul"), BOB, id("haul"), 1, &[]).unwrap();
    assert_eq!(refused(j.link(ctx("late"), id("scout"), c)), Refusal::Busy);
}

#[test]
fn new_accounts_cannot_give_through_shares_ships_or_lopsided_crews() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    let ship = j.new_player(BOB).unwrap();
    j.ledger_mut().apply(TxId(5), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 50_000)).unwrap();
    assert_eq!(refused(j.post(ctx("share"), ANN, wanted("contract_scout", vec![], 0, terms(9_000, 50, 0)))), Refusal::NotAllowed);
    let mut t = SwapTable::new(ANN, BOB);
    t.offer(ANN, 40_000, vec![]).unwrap();
    t.offer(BOB, 0, vec![ship]).unwrap();
    t.agree(ANN, 2).unwrap();
    t.agree(BOB, 2).unwrap();
    assert_eq!(refused(j.swap(ctx("ship"), &mut t)), Refusal::NotAllowed);
    play(&mut j, ANN, "first_delivery").unwrap();
    let filters = offer(&j, ANN, "clinic_filters");
    assert_eq!(refused(j.accept(ctx("all yours"), ANN, filters, 1, &[CrewMember { who: BOB, weight: 9 }])), Refusal::NotAllowed);
    // Money that comes back the same day was never given.
    for n in 0..3 {
        j.post(ctx(&format!("p{n}")), ANN, wanted("contract_escort", vec![], 1_000, terms(0, 0, 0))).unwrap();
        j.unpost(ctx(&format!("u{n}")), ANN, id(&format!("p{n}"))).unwrap();
    }
    j.send_money(ctx("gift"), ANN, BOB, 1_000).unwrap();
}

#[test]
fn a_restart_does_not_stop_deals_from_ending() {
    let (disk, mut j) = three();
    let clinic = npc_account("vantry.clinic");
    let spend = |j: &mut J, n: u128| j.ledger_mut().apply(TxId(n), &Entry::credits(Holder::wallet(clinic), Holder::wallet(MINT), 5_000 * n as i64)).map(drop).unwrap();
    spend(&mut j, 7);
    j.update(90_000).unwrap();
    spend(&mut j, 8);
    j.send_money(ctx("x"), ANN, BOB, 1).unwrap();
    j.post(at("post", 90_000), ANN, NewContract { hours: 1, ..wanted("contract_escort", vec![], 100, terms(0, 0, 0)) }).unwrap();
    let mut j = open(&disk).unwrap();
    j.update(94_000).unwrap();
    assert_eq!(j.postings().count(), 0);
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
    j.swap(ctx("swap"), &mut t)?;
    j.order(ctx("order"), ANN, NewOrder { good: "tea_and_coffee".into(), site: "vantry.pad".into(), price: 33, crates: 2, hours: 10 })?;
    j.fill(ctx("fill"), CAT, id("order"), c[1])?;
    j.cancel_order(ctx("cancel"), ANN, id("order"))?;
    j.send_money(ctx("send"), CAT, ANN, 12)?;
    fill_the_shop(j)?;
    j.buy_from_market(ctx("shop"), CAT, "tea_and_coffee", 2, site("vantry.pad"), None, tea_from_the_shop(CAT, 2), 200)?;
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
