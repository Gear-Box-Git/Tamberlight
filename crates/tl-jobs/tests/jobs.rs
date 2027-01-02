mod common;
use common::*;
use tl_core::{msg::{GameEvent, Refusal}, AccountId, ItemId};
use tl_jobs::*;
use tl_ledger::{npc_account, Asset, Fault, Holder, MemoryStorage, Outcome, Place, RecordChange, Storage, MINT, SCRAP};

const FIRST: &str = "first_delivery";
const FILTERS: &str = "clinic_filters";

fn refused<T: std::fmt::Debug>(r: Result<T, JobError>) -> Refusal {
    match r {
        Err(JobError::Refused(why)) => why,
        other => panic!("expected a refusal, got {other:?}"),
    }
}
/// Ann, with the first delivery behind her and one of the four-crate jobs signed.
fn hauling() -> (Jobs<MemoryStorage>, Job, ItemId) {
    let (_, mut j) = fresh();
    let ship = j.new_player(ANN).unwrap();
    play(&mut j, ANN, FIRST).unwrap();
    let job = accept(&mut j, ANN, FILTERS);
    j.take_notices();
    (j, job, ship)
}
fn load_all(j: &mut Jobs<MemoryStorage>, job: &Job, ship: ItemId, tag: &str) {
    for c in &job.crates {
        j.pick_up(ctx(&format!("{tag} up {c:?}")), ANN, *c).unwrap();
        j.load(ctx(&format!("{tag} in {c:?}")), ANN, *c, ship, 24).unwrap();
    }
}
fn deliver(j: &mut Jobs<MemoryStorage>, job: &Job, c: ItemId, now: u64) {
    j.pick_up(ctx(&format!("out {c:?}")), ANN, c).unwrap();
    let mut x = ctx(&format!("over {c:?}"));
    x.now = now;
    j.set_down(x, ANN, c, Some(&job.to)).unwrap();
}

#[test]
fn a_new_player_gets_one_tern_and_one_start_however_often_they_log_in() {
    let (disk, mut j) = fresh();
    let ship = j.new_player(ANN).unwrap();
    assert_eq!(j.new_player(ANN).unwrap(), ship);
    let mut j = open(&disk).unwrap();
    assert_eq!(j.new_player(ANN).unwrap(), ship);
    assert_eq!(j.ledger().credits(ANN), j.content().new_player.credits);
    assert_eq!(j.item(ship).unwrap().kind, ItemKind::Ship { model: "tern".into() });
    assert_ne!(j.new_player(BOB).unwrap(), ship);
    for reserved in [MINT, SCRAP, npc_account("vantry.clinic")] {
        assert_eq!(refused(j.new_player(reserved)), Refusal::NotAllowed);
    }
    j.offer_all(false);
    let offers: Vec<_> = j.offers(ANN).into_iter().map(|o| o.def).collect();
    assert_eq!(offers, [FIRST], "a new player sees only the first delivery");
    assert!(j.offers(AccountId(5)).is_empty());
}

#[test]
fn job_ids_fit_in_a_godot_integer() {
    let (_, mut j) = fresh();
    for n in 0..200 {
        j.new_player(AccountId(5000 + n)).unwrap();
        assert!(j.offers(AccountId(5000 + n)).iter().all(|o| i64::try_from(o.id).is_ok()));
    }
}

#[test]
fn resent_requests_do_nothing_new() {
    let (_, mut j) = fresh();
    let ship = j.new_player(ANN).unwrap();
    let id = offer(&j, ANN, FIRST);
    for want in [Outcome::Applied, Outcome::AlreadyApplied, Outcome::AlreadyApplied] {
        assert_eq!(j.accept(ctx("a"), ANN, id, 1, &[]).unwrap(), want);
    }
    let job = j.job(id).unwrap().clone();
    let c = job.crates[0];
    for _ in 0..3 {
        j.pick_up(ctx("b"), ANN, c).unwrap();
    }
    for _ in 0..3 {
        j.load(ctx("c"), ANN, c, ship, 24).unwrap();
    }
    j.pick_up(ctx("d"), ANN, c).unwrap();
    for _ in 0..3 {
        j.set_down(ctx("e"), ANN, c, Some(&job.to)).unwrap();
    }
    assert_eq!(j.ledger().credits(ANN), 1500 + 2400);
    // The same offer under a new request is gone.
    assert_eq!(refused(j.accept(ctx("f"), ANN, id, 1, &[])), Refusal::Gone);
}

#[test]
fn the_guide_skips_ahead_and_goes_back_when_the_crate_does() {
    let (_, mut j) = fresh();
    let ship = j.new_player(ANN).unwrap();
    let job = accept(&mut j, ANN, FIRST);
    let c = job.crates[0];
    let stage = |j: &Jobs<MemoryStorage>| j.job(job.id).unwrap().stage;

    // Flying off without the crate proves nothing.
    for fact in [Fact::Left { ship, station: "corrin" }, Fact::Landed { ship, station: "vantry" }] {
        j.report(fact).unwrap();
        assert_eq!(stage(&j), 0);
    }
    // Loading at once skips "go to the hangar".
    j.pick_up(ctx("1"), ANN, c).unwrap();
    j.load(ctx("2"), ANN, c, ship, 24).unwrap();
    assert_eq!(stage(&j), 2);
    j.report(Fact::Entered { who: ANN, site: "corrin.hangar" }).unwrap();
    assert_eq!(stage(&j), 2, "the guide never goes back for an earlier step");
    j.report(Fact::Burning { ship: ItemId(1) }).unwrap();
    assert_eq!(stage(&j), 2, "someone else's ship does not count");
    j.report(Fact::Burning { ship }).unwrap();
    assert_eq!(stage(&j), 6);
    // Dropped half way: load it again.
    j.pick_up(ctx("3"), ANN, c).unwrap();
    assert_eq!(stage(&j), 1);
    j.set_down(ctx("4"), ANN, c, None).unwrap();
    assert_eq!(j.ledger().holder(c).unwrap().place, Place::Loose);
    j.report(Fact::Landed { ship, station: "vantry" }).unwrap();
    assert_eq!(stage(&j), 1);
    j.pick_up(ctx("5"), ANN, c).unwrap();
    j.load(ctx("6"), ANN, c, ship, 24).unwrap();
    j.report(Fact::Landed { ship, station: "vantry" }).unwrap();
    assert_eq!(stage(&j), 8);
    // Unloading at the destination is the plan, not a mistake.
    j.pick_up(ctx("7"), ANN, c).unwrap();
    assert_eq!(stage(&j), 8);
    let said: Vec<_> = j.take_notices().into_iter().filter_map(|n| if let Notice::Say { line, .. } = n { Some(line) } else { None }).collect();
    assert_eq!(said, ["fd_hangar", "fd_sit", "fd_air", "fd_load", "fd_sit", "fd_deliver"]);
}

/// A ship lost on the way is brought home whole, which is a landing. In any job that asks for work on
/// the way, that landing must not count as having done the journey.
#[test]
fn being_brought_home_early_does_not_finish_the_journey() {
    let mut tried = 0;
    for (key, d) in &content().jobs {
        let Some(work) = d.steps.iter().position(|s| matches!(s.goal, Goal::Do(..)) && !s.optional) else { continue };
        let Some(land) = (work..d.steps.len()).find(|i| matches!(d.steps[*i].goal, Goal::Land(_))) else { continue };
        let Goal::Land(station) = &d.steps[land].goal else { unreachable!() };
        if d.after.is_some() || d.crates == 0 {
            continue;
        }
        let (_, mut j) = fresh();
        let ship = j.new_player(ANN).unwrap();
        let job = accept(&mut j, ANN, key);
        for (n, c) in job.crates.iter().enumerate() {
            j.pick_up(ctx(&format!("up {n}")), ANN, *c).unwrap();
            j.load(ctx(&format!("in {n}")), ANN, *c, ship, 24).unwrap();
        }
        j.report(Fact::Landed { ship, station }).unwrap();
        for (i, s) in d.steps[..land].iter().enumerate() {
            if let Goal::Do(verb, what, n) = &s.goal {
                j.did(ctx(&format!("did {i}")), ANN, Some(job.id), *verb, what, (*n).max(1)).unwrap();
            }
        }
        let stage = usize::from(j.job(job.id).unwrap().stage);
        assert!(stage <= land, "{key}: the early landing counted, and the job is at step {stage}");
        tried += 1;
    }
    assert!(tried > 0, "no job asks for work on the way");
}

#[test]
fn crates_obey_hands_holds_and_owners() {
    let (mut j, job, ship) = hauling();
    let bobs = j.new_player(BOB).unwrap();
    let (a, b) = (job.crates[0], job.crates[1]);
    assert_eq!(refused(j.pick_up(ctx("1"), BOB, a)), Refusal::NotAllowed);
    j.pick_up(ctx("2"), ANN, a).unwrap();
    assert_eq!(refused(j.pick_up(ctx("3"), ANN, b)), Refusal::Busy);
    assert_eq!(refused(j.pick_up(ctx("3"), ANN, a)), Refusal::Busy);
    assert_eq!(refused(j.load(ctx("4"), BOB, a, bobs, 24)), Refusal::NotAllowed);
    assert_eq!(refused(j.set_down(ctx("4"), BOB, a, Some(&job.to))), Refusal::NotAllowed);
    assert_eq!(refused(j.load(ctx("4"), ANN, a, ship, 0)), Refusal::NoSpace);
    assert_eq!(refused(j.load(ctx("4"), ANN, a, b, 24)), Refusal::Gone);
    assert_eq!(refused(j.set_down(ctx("4"), ANN, a, Some("nowhere"))), Refusal::Invalid);
    assert_eq!(refused(j.pick_up(ctx("5"), ANN, ship)), Refusal::Gone);
    j.load(ctx("6"), ANN, a, ship, 1).unwrap();
    j.pick_up(ctx("7"), ANN, b).unwrap();
    assert_eq!(refused(j.load(ctx("8"), ANN, b, ship, 1)), Refusal::NoSpace);
    j.ledger_mut().audit().unwrap();
}

#[test]
fn pay_is_locked_at_signing_and_the_deposit_comes_back() {
    let (mut j, job, ship) = hauling();
    let clinic = npc_account("vantry.clinic");
    let escrow = |j: &Jobs<MemoryStorage>, who| j.ledger().balance(&Holder::new(who, Place::Escrow(job.id)), &Asset::Credits);
    assert_eq!((escrow(&j, clinic), escrow(&j, ANN)), (3100, 300));
    assert_eq!(j.ledger().credits(ANN), 3900 - 300);
    load_all(&mut j, &job, ship, "x");
    let now = job.accepted + 10;
    for c in &job.crates[..3] {
        deliver(&mut j, &job, *c, now);
    }
    assert_eq!(j.ledger().credits(ANN), 3600, "nothing is paid until the last crate");
    deliver(&mut j, &job, job.crates[3], now);
    assert_eq!(j.ledger().credits(ANN), 3900 + 3100);
    assert_eq!((escrow(&j, clinic), escrow(&j, ANN)), (0, 0));
}

#[test]
fn late_and_damaged_cargo_pays_less() {
    let (mut j, job, ship) = hauling();
    load_all(&mut j, &job, ship, "x");
    assert_eq!(j.knock(job.crates[0], 3.9).unwrap(), 1000, "a gentle set-down does no harm");
    assert_eq!(j.knock(job.crates[0], f64::NAN).unwrap(), 1000);
    assert_eq!(j.knock(job.crates[0], 10.0).unwrap(), 500);
    assert_eq!(j.knock(job.crates[1], 1e9).unwrap(), 0);
    assert_eq!(j.knock(job.crates[1], 1e9).unwrap(), 0);
    let clinic = j.ledger().credits(npc_account("vantry.clinic"));
    let late = job.due.unwrap() + 1;
    for c in &job.crates {
        deliver(&mut j, &job, *c, late);
    }
    // Late costs 30% and ruin 80%, so the crates earn 70%, 70%, 30% and nothing: 42.5% of 3,100.
    assert_eq!(j.ledger().credits(ANN), 3900 + 1317);
    assert_eq!(j.ledger().credits(npc_account("vantry.clinic")), clinic + 3100 - 1317);
    j.ledger_mut().audit().unwrap();
}

#[test]
fn giving_up_returns_the_cargo_and_loses_the_deposit() {
    let (mut j, job, ship) = hauling();
    j.new_player(BOB).unwrap();
    let clinic = npc_account("vantry.clinic");
    j.pick_up(ctx("1"), ANN, job.crates[0]).unwrap();
    j.load(ctx("2"), ANN, job.crates[0], ship, 24).unwrap();
    j.pick_up(ctx("3"), ANN, job.crates[1]).unwrap();
    assert_eq!(refused(j.abandon(ctx("4"), BOB, job.id)), Refusal::NotAllowed);
    j.abandon(ctx("5"), ANN, job.id).unwrap();
    j.abandon(ctx("5"), ANN, job.id).unwrap();
    assert_eq!(refused(j.abandon(ctx("6"), ANN, job.id)), Refusal::Gone);
    assert_eq!(j.ledger().credits(ANN), 3900 - 300);
    assert_eq!(j.ledger().credits(clinic), 2_000_000 + 300);
    for c in &job.crates {
        assert_eq!((j.ledger().holder(*c), j.item(*c)), (None, None));
        assert_eq!(refused(j.pick_up(ctx("7"), ANN, *c)), Refusal::Gone);
    }
    // The job can be taken again, as a new contract with new crates.
    let again = accept(&mut j, ANN, FILTERS);
    assert_ne!(again.id, job.id);
    j.ledger_mut().audit().unwrap();
}

#[test]
fn the_jobs_screen_shows_offers_then_the_job() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    j.offer_all(false);
    let GameEvent::Jobs { offers, active, balance } = j.screen(ANN, 0) else { panic!() };
    assert_eq!((offers.len(), active.len(), balance), (1, 0, 1500));
    assert_eq!((offers[0].key.as_str(), offers[0].pay), (FIRST, 2400));
    let job = accept(&mut j, ANN, FIRST);
    let GameEvent::Jobs { offers, active, .. } = j.screen(ANN, 0) else { panic!() };
    assert_eq!((offers.len(), active.len()), (0, 1));
    assert_eq!((active[0].id, &active[0].crates), (job.id, &job.crates));
}

#[test]
fn an_expired_contract_ends_once() {
    let (mut j, job, _) = hauling();
    j.update(job.expires.unwrap() - 1).unwrap();
    assert!(j.job(job.id).is_some());
    j.update(job.expires.unwrap()).unwrap();
    j.update(job.expires.unwrap()).unwrap();
    assert!(j.job(job.id).is_none());
    assert_eq!(j.ledger().credits(ANN), 3600);
    assert_eq!(j.take_notices().iter().filter(|n| matches!(n, Notice::JobClosed { how: Closed::Expired, .. })).count(), 1);
}

/// The first delivery has to be possible to finish, whatever happens to the crate.
#[test]
fn losing_the_only_crate_lets_a_new_player_start_again() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    let job = accept(&mut j, ANN, FIRST);
    j.pick_up(ctx("1"), ANN, job.crates[0]).unwrap();
    j.destroy(ctx("2"), job.crates[0]).unwrap();
    j.destroy(ctx("2"), job.crates[0]).unwrap();
    assert_eq!(j.ledger().credits(ANN), 1500);
    assert!(j.take_notices().iter().any(|n| matches!(n, Notice::JobClosed { how: Closed::CargoLost, .. })));
    play(&mut j, ANN, FIRST).unwrap();
    assert_eq!(j.ledger().credits(ANN), 3900);
    let audit = j.ledger_mut().audit().unwrap();
    assert_eq!(audit.scrapped, 1);
}

/// All the crates of a job go down with one ship: the job ends once, and a repeated claim changes nothing.
#[test]
fn a_ship_lost_with_all_the_crates_of_a_job_ends_it_once() {
    let (mut j, job, ship) = hauling();
    load_all(&mut j, &job, ship, "x");
    let before = j.ledger().credits(ANN);
    let loss = Loss { at: 5, ready: 9, owed: 0, whole: 400, insides: String::new() };
    assert_eq!(j.lose_ship(ctx("lost"), ship, loss.clone(), "corrin.hangar").unwrap(), Outcome::Applied);
    assert_eq!(j.lose_ship(ctx("lost"), ship, loss.clone(), "corrin.hangar").unwrap(), Outcome::AlreadyApplied);
    assert!(j.lose_ship(ctx("lost again"), ship, loss, "corrin.hangar").is_err(), "she is lost already");
    assert_eq!(j.cargo_at_stake(ANN, ship).len(), job.crates.len(), "nothing is scrapped before it is settled");
    let how = || Settled { price: 0, model: "tern", cargo: false, claimed: true };
    assert!(j.settle_loss(ctx("not his"), BOB, ship, how()).is_err());
    assert_eq!(j.settle_loss(ctx("s"), ANN, ship, how()).unwrap(), Outcome::Applied);
    assert_eq!(j.settle_loss(ctx("s"), ANN, ship, how()).unwrap(), Outcome::AlreadyApplied);
    assert!(j.settle_loss(ctx("s2"), ANN, ship, how()).is_err(), "there is nothing left to settle");
    assert!(j.job(job.id).is_none() && j.ledger().credits(ANN) <= before, "no money is made by it");
    assert_eq!(j.take_notices().iter().filter(|n| matches!(n, Notice::JobClosed { how: Closed::CargoLost, .. })).count(), 1);
    assert_eq!(j.ledger_mut().audit().unwrap().scrapped, job.crates.len());
}

#[test]
fn work_done_is_paid_however_the_job_ends() {
    let endings: [fn(&mut Jobs<MemoryStorage>, &Job); 3] = [
        |j, job| assert_eq!(j.abandon(ctx("quit"), ANN, job.id).unwrap(), Outcome::Applied),
        |j, job| assert_eq!(j.destroy(ctx("boom"), job.crates[3]).unwrap(), Outcome::Applied),
        |j, job| j.update(job.expires.unwrap()).unwrap(),
    ];
    // Three of four crates, no deposit back. The last one is also 30% short for being late.
    let clients: i64 = content().clients.values().map(|c| c.credits).sum();
    for (end, pay) in endings.iter().zip([2325, 2325, 1627]) {
        let (mut j, job, ship) = hauling();
        load_all(&mut j, &job, ship, "x");
        for c in &job.crates[..3] {
            deliver(&mut j, &job, *c, job.accepted);
        }
        end(&mut j, &job);
        assert_eq!(j.ledger().credits(ANN), 3900 - 300 + pay);
        assert_eq!(j.player(ANN).unwrap().done.get(FILTERS), None);
        assert_eq!(j.ledger_mut().audit().unwrap().credits, clients + 3900);
    }
}

#[test]
fn a_party_splits_the_pay_exactly() {
    let (_, mut j) = fresh();
    for who in [ANN, BOB, AccountId(1002)] {
        j.new_player(who).unwrap();
    }
    play(&mut j, ANN, FIRST).unwrap();
    let id = offer(&j, ANN, FILTERS);
    let m = |who, weight| CrewMember { who, weight };
    for bad in [vec![m(ANN, 1)], vec![m(BOB, 0)], vec![m(AccountId(77), 1)], vec![m(BOB, 1), m(BOB, 1)]] {
        assert_eq!(refused(j.accept(ctx("bad"), ANN, id, 1, &bad)), Refusal::Invalid);
    }
    let crowd: Vec<_> = (0..12).map(|n| m(AccountId(2000 + n), 1)).collect();
    assert_eq!(refused(j.accept(ctx("bad"), ANN, id, 1, &crowd)), Refusal::NoSpace);
    j.accept(ctx("ok"), ANN, id, 1, &[m(BOB, 1), m(AccountId(1002), 1)]).unwrap();
    let job = j.job(id).unwrap().clone();
    for (i, c) in job.crates.iter().enumerate() {
        let who = [ANN, BOB][i % 2];
        j.pick_up(ctx(&format!("u{i}")), who, *c).unwrap();
        j.set_down(ctx(&format!("d{i}")), who, *c, Some(&job.to)).unwrap();
    }
    // 3,100 / 3 = 1,033 each, and the odd credit goes to the leader.
    assert_eq!([ANN, BOB, AccountId(1002)].map(|p| j.ledger().credits(p)), [3900 + 1034, 1500 + 1033, 1500 + 1033]);
    assert_eq!(j.player(BOB).unwrap().done.len(), 0);
}

/// Found in review: a throwaway account could pass its first pay to a main account, for ever.
#[test]
fn new_money_cannot_be_shared() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    j.new_player(BOB).unwrap();
    let id = offer(&j, BOB, FIRST);
    let main = [CrewMember { who: ANN, weight: u16::MAX }];
    assert_eq!(refused(j.accept(ctx("a"), BOB, id, 1, &main)), Refusal::NotAllowed);
}

/// Found in review: reloading the ledger directly left jobs, crates and players out of date.
#[test]
fn a_reload_from_outside_also_refreshes_jobs_and_says_so() {
    let (disk, mut j) = fresh();
    j.new_player(ANN).unwrap();
    let id = offer(&j, ANN, FIRST);
    disk.fail_after(0, Fault::AfterCommit);
    assert!(j.accept(ctx("a"), ANN, id, 1, &[]).is_err());
    disk.restart();
    j.ledger_mut().reload().unwrap();
    assert_eq!(j.accept(ctx("a"), ANN, id, 1, &[]).unwrap(), Outcome::AlreadyApplied);
    assert!(j.job(id).is_some());
    assert_eq!(j.take_notices(), [Notice::Reloaded]);
    play(&mut j, ANN, FIRST).unwrap();
}

/// Every kind of change, failing at every save, must end the same as if nothing had failed.
#[test]
fn every_call_survives_a_crash_at_every_save() {
    // Tries again with the same id, as the server and client do, with or without a restart.
    fn sure<T>(j: &mut Jobs<MemoryStorage>, disk: &MemoryStorage, restart: bool, f: impl Fn(&mut Jobs<MemoryStorage>) -> Result<T, JobError>) -> T {
        match f(j) {
            Err(JobError::Ledger(_)) => {}
            other => return other.unwrap(),
        }
        disk.restart();
        if restart {
            *j = open(disk).unwrap();
        }
        f(j).unwrap()
    }
    let run = |fail: Option<(u64, Fault)>, restart: bool| {
        let disk = MemoryStorage::new();
        if let Some((at, fault)) = fail {
            disk.fail_after(at, fault);
        }
        let mut j = open(&disk).unwrap_or_else(|_| {
            disk.restart();
            open(&disk).unwrap()
        });
        let j = &mut j;
        macro_rules! sure {
            ($f:expr) => {
                sure(j, &disk, restart, $f)
            };
        }
        let ship = sure!(|j| j.new_player(ANN));
        sure!(|j| j.move_ship(ctx("m1"), ship, None));
        sure!(|j| j.move_ship(ctx("m2"), ship, Some("corrin.hangar")));
        assert_eq!(sure!(|j| j.fine(ctx("f"), ANN, 100)), 100);
        sure!(|j| play(j, ANN, FIRST));
        for (n, end) in ["quit", "burn", "expire"].into_iter().enumerate() {
            let id = offer(j, ANN, FILTERS);
            sure!(|j| j.accept(ctx(&format!("a{n}")), ANN, id, 1, &[]));
            let job = j.job(id).unwrap().clone();
            for (i, c) in job.crates.iter().take(2).enumerate() {
                sure!(|j| j.pick_up(ctx(&format!("u{n}{i}")), ANN, *c));
                sure!(|j| j.set_down(ctx(&format!("d{n}{i}")), ANN, *c, (i == 0).then_some(job.to.as_str())));
            }
            match end {
                "quit" => {
                    sure!(|j| j.abandon(ctx("q"), ANN, id));
                }
                "burn" => job.crates[1..].iter().for_each(|c| {
                    sure!(|j| j.destroy(ctx(&format!("b{c:?}")), *c));
                }),
                _ => sure!(|j| j.update(job.expires.unwrap())),
            }
            assert!(j.job(id).is_none());
        }
        let audit = j.ledger_mut().audit().unwrap();
        let mut disk = disk;
        let mut all = disk.balances().unwrap();
        all.sort();
        let mut records: Vec<_> = [KIND_ITEM, KIND_JOB, KIND_PLAYER].iter().flat_map(|k| disk.records(k).unwrap()).collect();
        records.sort();
        ((audit, all, records), disk.commits())
    };
    let (want, saves) = run(None, false);
    assert!(saves > 30, "only {saves} saves");
    for at in 0..saves {
        for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
            for restart in [false, true] {
                assert_eq!(run(Some((at, fault)), restart).0, want, "{fault:?} at save {at}, restart {restart}");
            }
        }
    }
}

#[test]
fn a_client_without_money_offers_nothing() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    play(&mut j, ANN, FIRST).unwrap();
    let clinic = Holder::wallet(npc_account("vantry.clinic"));
    let left = j.ledger().credits(clinic.owner) - 3099;
    let tx = ctx("spend").tx;
    j.ledger_mut().apply(tx, &tl_ledger::Entry::credits(clinic, Holder::wallet(MINT), left)).unwrap();
    assert!(j.offers(ANN).iter().all(|o| o.def != FILTERS));
}

#[test]
fn a_deposit_must_be_affordable() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    play(&mut j, ANN, FIRST).unwrap();
    assert_eq!(j.fine(ctx("f"), ANN, 3700).unwrap(), 3700);
    let id = offer(&j, ANN, FILTERS);
    assert_eq!(refused(j.accept(ctx("a"), ANN, id, 1, &[])), Refusal::NotEnoughMoney);
}

#[test]
fn a_fine_never_takes_more_than_there_is() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    assert_eq!(refused(j.fine(ctx("0"), ANN, -5)), Refusal::Invalid);
    assert_eq!(j.fine(ctx("1"), ANN, 250).unwrap(), 250);
    assert_eq!(j.fine(ctx("1"), ANN, 250).unwrap(), 250);
    assert_eq!(j.ledger().credits(ANN), 1250);
    assert_eq!(j.fine(ctx("2"), ANN, 9999).unwrap(), 1250);
    assert_eq!(j.ledger().credits(npc_account("corrin.port")), 1500);
}

#[test]
fn the_servers_own_records_are_saved_with_the_move() {
    let (disk, mut j) = fresh();
    let ship = j.new_player(ANN).unwrap();
    let pose = |v: &[u8]| vec![RecordChange::put("pose", "tern", v.to_vec())];
    j.move_ship(Ctx { records: pose(b"up"), ..ctx("1") }, ship, None).unwrap();
    assert_eq!(j.ledger().holder(ship).unwrap().place, Place::Loose);
    j.move_ship(Ctx { records: pose(b"higher"), ..ctx("2") }, ship, None).unwrap();
    assert_eq!(disk.clone().records("pose").unwrap()[0].1, b"higher");
    assert_eq!(refused(j.move_ship(Ctx { records: pose(b"no"), ..ctx("3") }, ship, Some("moon"))), Refusal::Invalid);
    j.move_ship(ctx("4"), ship, Some("vantry.pad")).unwrap();
    assert_eq!(disk.clone().records("pose").unwrap()[0].1, b"higher");
}

#[test]
fn bad_data_is_caught_when_loading() {
    let break_it = |f: fn(&mut Content)| {
        let mut c = content();
        f(&mut c);
        c.check().unwrap_err()
    };
    break_it(|c| c.jobs.get_mut(FILTERS).unwrap().paid_by_mint = true);
    break_it(|c| c.jobs.get_mut(FIRST).unwrap().to = "nowhere".into());
    break_it(|c| c.jobs.get_mut(FIRST).unwrap().good = "gold".into());
    break_it(|c| drop(c.jobs.get_mut(FIRST).unwrap().steps.pop()));
    break_it(|c| drop(c.lines.remove("fd_load")));
    break_it(|c| drop(c.lines.remove("tower_vantry_queue")));
    break_it(|c| c.goods.get_mut("air_filters").unwrap().ruin_knock = f64::NAN);
    const TILES: &str = "repair_loose_tiles";
    break_it(|c| c.jobs.get_mut(TILES).unwrap().setup.clear());
    break_it(|c| c.jobs.get_mut(TILES).unwrap().steps.last_mut().unwrap().optional = true);
    break_it(|c| c.jobs.get_mut(TILES).unwrap().mishaps[0].loses = 0);
    break_it(|c| c.jobs.get_mut(TILES).unwrap().crates = 2);
    break_it(|c| c.jobs.get_mut(TILES).unwrap().steps[0].goal = Goal::Air("mars".into()));
    break_it(|c| c.contracts.get_mut("contract_haul").unwrap().steps.reverse());
    break_it(|c| c.clients.get_mut("harrow").unwrap().rival = Some("nobody".into()));
}

#[test]
fn work_that_is_not_open_is_not_offered() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    assert!(j.offers(ANN).iter().any(|o| !j.content().jobs[&o.def].open));
    j.offer_all(false);
    assert!(j.offers(ANN).iter().all(|o| j.content().jobs[&o.def].open));
}

#[test]
fn mishaps_skipped_extras_and_scores_lower_the_pay() {
    let mut c = content();
    let tiles = c.jobs.get_mut("repair_loose_tiles").unwrap();
    tiles.steps[2].optional = true;
    tiles.steps[2].worth = 20;
    tiles.score = Some(Score { what: "Time, seconds".into(), lower_is_better: true, tiers: vec![(60, 100), (90, 50)], otherwise: 10 });
    c.check().unwrap();
    // (new tiles broken, tested as well, time) and the pay out of 900.
    for (broken, tested, time, pay) in [(0, true, Some(60), 900), (2, true, Some(60), 720), (0, false, Some(60), 720), (1, false, Some(61), 315), (0, true, None, 90), (10, true, Some(1), 0)] {
        let mut j = Jobs::open(tl_ledger::Ledger::open(MemoryStorage::new()).unwrap(), c.clone()).unwrap();
        j.offer_all(true);
        j.new_player(ANN).unwrap();
        let job = accept(&mut j, ANN, "repair_loose_tiles");
        let before = j.ledger().credits(ANN);
        let mut did = |verb, what, n| j.did(ctx(&format!("{verb:?} {what} {n}")), ANN, None, verb, what, n).unwrap();
        did(Verb::Fit, "tile", 1);
        did(Verb::Find, "tile", 3);
        if broken > 0 {
            did(Verb::Break, "tile", broken);
        }
        did(Verb::Fit, "tile", 2);
        if tested {
            did(Verb::Test, "belly", 1);
        }
        if let Some(t) = time {
            j.score(ctx("time"), job.id, t).unwrap();
        }
        j.did(ctx("report"), ANN, Some(job.id), Verb::Report, "rosa", 1).unwrap();
        assert!(j.job(job.id).is_none());
        assert_eq!(j.ledger().credits(ANN) - before, pay, "{broken} {tested} {time:?}");
        j.ledger_mut().audit().unwrap();
    }
}

#[test]
fn clients_remember_and_rivals_mind() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    j.new_player(BOB).unwrap();
    play(&mut j, ANN, "first_delivery").unwrap();
    let clinic = |j: &Jobs<MemoryStorage>, who| j.player(who).unwrap().trust.get("vantry.clinic").cloned().unwrap_or_default();
    assert_eq!(clinic(&j, ANN).why.last().unwrap().0, Why::GoodWork);
    let good = clinic(&j, ANN).points;
    let job = accept(&mut j, ANN, FILTERS);
    j.abandon(ctx("quit"), ANN, job.id).unwrap();
    assert!(clinic(&j, ANN).points < good);
    assert_eq!(clinic(&j, ANN).why.last().unwrap().0, Why::Quit);
    assert_eq!(clinic(&j, BOB), Standing::default());
}

#[test]
fn clients_get_new_money_daily_but_never_more_than_they_started_with() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    play(&mut j, ANN, "first_delivery").unwrap();
    play(&mut j, ANN, FILTERS).unwrap();
    let clinic = tl_ledger::npc_account("vantry.clinic");
    let full = j.content().clients["vantry.clinic"].credits;
    assert!(j.ledger().credits(clinic) < full);
    for day in [1, 1, 2] {
        j.update(day * 86_400).unwrap();
        assert_eq!(j.ledger().credits(clinic), full);
    }
}

#[test]
fn a_loss_costs_pay_but_never_blocks_a_job() {
    // Fourteen people on the ice. One is lost before boarding and one after.
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    let job = accept(&mut j, ANN, "passengers_before_the_storm");
    let before = j.ledger().credits(ANN);
    let mut n = 0;
    let mut did = |j: &mut Jobs<MemoryStorage>, verb, what: &str, k| {
        n += 1;
        j.did(ctx(&format!("deed {n}")), ANN, Some(job.id), verb, what, k).unwrap();
    };
    did(&mut j, Verb::Talk, "edda", 1);
    did(&mut j, Verb::Scan, "storm_front", 1);
    did(&mut j, Verb::Place, "landing_flare", 3);
    did(&mut j, Verb::Board, "cutter", 5);
    did(&mut j, Verb::Lose, "cutter", 1);
    did(&mut j, Verb::Board, "cutter", 8);
    did(&mut j, Verb::Find, "stubborn_cook", 1);
    did(&mut j, Verb::Warm, "cutter", 5);
    assert!(j.job(job.id).is_some());
    did(&mut j, Verb::Drop, "sill_camp.bunks", 14);
    assert!(j.job(job.id).is_none());
    assert_eq!(j.ledger().credits(ANN) - before, job.pay * 60 / 100);
}

#[test]
fn skipping_an_extra_does_not_hide_the_crates() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    let job = accept(&mut j, ANN, "piracy_quiet_bluff");
    for (i, (verb, what, n)) in [(Verb::Talk, "magda", 1), (Verb::Place, "false_ship", 3), (Verb::Scan, "tea_wren", 1), (Verb::Talk, "tea_pilot", 1)].into_iter().enumerate() {
        assert!(j.job(job.id).unwrap().crates.is_empty());
        j.did(ctx(&format!("{i}")), ANN, None, verb, what, n).unwrap();
    }
    assert_eq!(j.job(job.id).unwrap().crates.len(), 4);
}

/// The best short job could be done over and over, for more than a thousand credits a minute.
#[test]
fn work_at_one_port_rests_after_it_paid() {
    let local = "repair_sparks_in_the_street";
    let (disk, mut j) = fresh();
    j.new_player(ANN).unwrap();
    for first in ["first_delivery", "repair_four_leaks"] {
        play(&mut j, ANN, first).unwrap();
    }
    j.offer_trials(true);
    j.offer_all(false);
    let offered = |j: &Jobs<MemoryStorage>, def: &str| j.offers(ANN).iter().any(|o| o.def == def);
    // Given up before anything was earned: no wait.
    let job = accept(&mut j, ANN, local);
    j.abandon(ctx("changed my mind"), ANN, job.id).unwrap();
    assert!(offered(&j, local));
    play(&mut j, ANN, local).unwrap();
    assert!(!offered(&j, local), "taken at 1,000");
    j.update(1_000 + RESTS - 1).unwrap();
    assert!(!offered(&j, local));
    drop(j);
    let mut j = open(&disk).unwrap();
    j.offer_trials(true);
    j.offer_all(false);
    j.update(1_000 + RESTS - 1).unwrap();
    assert!(!offered(&j, local), "a restart does not shorten it");
    j.update(1_000 + RESTS).unwrap();
    assert!(offered(&j, local));

    // Between ports nobody waits: the flight takes its time.
    let c = j.content();
    let far = c.jobs.iter().find(|(k, d)| d.trial && !d.once && !c.at_one_port(d) && offered(&j, k)).unwrap().0.clone();
    j.offer_all(true);
    play(&mut j, ANN, &far).unwrap();
    j.offer_all(false);
    assert!(offered(&j, &far), "{far}");
}

#[test]
fn one_deed_counts_for_one_job() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    for first in ["first_delivery", "mining_first_glow"] {
        play(&mut j, ANN, first).unwrap();
    }
    let digs: Vec<Job> = ["mining_clean_breaks", "mining_rock_to_glass"].map(|d| accept(&mut j, ANN, d)).to_vec();
    let stages = |j: &Jobs<MemoryStorage>| digs.iter().map(|d| j.job(d.id).map(|x| (x.stage, x.count()))).collect::<Vec<_>>();
    j.did(ctx("test"), ANN, None, Verb::Sample, "lampstone", 6).unwrap();
    let before = stages(&j);
    j.did(ctx("crack"), ANN, None, Verb::Crack, "lampstone", 1).unwrap();
    let moved = stages(&j).iter().zip(&before).filter(|(a, b)| a != b).count();
    assert_eq!(moved, 1);
}

/// Two friends who each lead a copy would be paid twice for one pass.
#[test]
fn nobody_is_on_two_copies_of_a_job() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    j.new_player(BOB).unwrap();
    let def = "repair_sparks_in_the_street";
    let with = |who| [CrewMember { who, weight: 1 }];
    let (a, b) = (offer(&j, ANN, def), offer(&j, BOB, def));
    j.accept(ctx("ann"), ANN, a, 1, &with(BOB)).unwrap();
    assert!(matches!(j.accept(ctx("bob"), BOB, b, 1, &with(ANN)), Err(JobError::Refused(Refusal::Gone))));
    // Who already leads one is left out of the other.
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    j.new_player(BOB).unwrap();
    let (a, b) = (offer(&j, ANN, def), offer(&j, BOB, def));
    j.accept(ctx("ann"), ANN, a, 1, &[]).unwrap();
    j.accept(ctx("bob"), BOB, b, 1, &with(ANN)).unwrap();
    assert!(!j.job(b).unwrap().has(ANN));
}

#[test]
fn players_saved_before_work_rested_still_open() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    let mut old = serde_json::to_value(j.player(ANN).unwrap()).unwrap();
    old.as_object_mut().unwrap().remove("rests").unwrap();
    assert!(serde_json::from_value::<Player>(old).unwrap().rests.is_empty());
}

/// One flight with every delivery aboard paid about three times what honest work does.
#[test]
fn nobody_leads_more_than_a_few_jobs_at_once() {
    let (_, mut j) = fresh();
    j.new_player(ANN).unwrap();
    play(&mut j, ANN, "first_delivery").unwrap();
    j.offer_trials(true);
    j.offer_all(false);
    let mut held = Vec::new();
    while held.len() < MOST_IN_HAND {
        let o = j.offers(ANN).into_iter().find(|o| j.content().jobs[&o.def].deposit == 0).unwrap();
        held.push(accept(&mut j, ANN, &o.def));
    }
    let next = j.offers(ANN).into_iter().find(|o| j.content().jobs[&o.def].deposit == 0).expect("still shown");
    let asked = j.accept(ctx("one too many"), ANN, next.id, 1, &[]);
    assert!(matches!(asked, Err(JobError::Refused(Refusal::Busy))), "{asked:?}");
    j.abandon(ctx("make room"), ANN, held[0].id).unwrap();
    j.accept(ctx("room again"), ANN, next.id, 1, &[]).unwrap();
}
