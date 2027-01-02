use std::collections::BTreeMap;
use tl_core::{AccountId, TxId};
use tl_law::chase::{Sight, Tethers, Trail, INNOCENT_HOLD, LEFT_ALONE};
use tl_law::hits::{Damage, HitLog, Standing, Verdict};
use tl_law::marshal::{active_minutes, Cause, MarshalOffice, Rank};
use tl_law::prison::{Chore, Prison};
use tl_law::stop::{answer, scan_chance, search_chance, Answer, Load, Outcome};
use tl_law::*;
use tl_ledger::{Entry, Holder, Ledger, LedgerError, MemoryStorage, MINT};

fn p(n: u128) -> AccountId {
    AccountId(100 + n)
}

fn book() -> LawBook {
    LawBook::new(LawSpec::standard(), &[("oru", false), ("hale", false), ("grindstone", true)], 0)
}

fn crime(crime: Crime, by: AccountId, on: AccountId) -> Report {
    Report { area: "oru".into(), crime, by, victim: Some(on), relation: Relation::Strangers, witnesses: vec![(Witness::Camera, false)], taken: 0 }
}

/// Murders of fresh strangers until the area reaches `level`.
fn raise(b: &mut LawBook, level: Level, now: Time) {
    let mut n = 10_000;
    while b.level("oru", now).unwrap() < Some(level) {
        b.report(&crime(Crime::Murder, p(9_999), p(n)), now).unwrap();
        n += 1;
    }
}

fn paid(entries: &[Entry], who: AccountId) -> i64 {
    assert_eq!(entries.iter().map(|e| e.amount).sum::<i64>(), 0);
    entries.iter().filter(|e| e.holder == Holder::wallet(who)).map(|e| e.amount).sum()
}

// LAW-001
#[test]
fn levels_match_the_police_table_and_fall_when_quiet() {
    let mut b = book();
    let mut patrols = 0;
    for (level, tax, sentence) in [(Level::Calm, 200, 100), (Level::Watch, 400, 125), (Level::Crackdown, 700, 150), (Level::Lockdown, 1000, 200)] {
        raise(&mut b, level, 0);
        let l = b.policing("oru", 0).unwrap().unwrap().clone();
        assert_eq!((l.level, l.tax_bp, l.sentence_percent), (level, tax, sentence));
        assert!(l.patrols > patrols, "more patrols at {level:?}");
        patrols = l.patrols;
    }
    let mut seen = vec![];
    for t in (0..DAY).step_by(60) {
        let l = b.level("oru", t).unwrap().unwrap();
        if seen.last() != Some(&l) {
            seen.push(l);
        }
    }
    assert_eq!(seen, [Level::Lockdown, Level::Crackdown, Level::Watch, Level::Calm]);
    assert_eq!(b.level("hale", 0).unwrap(), Some(Level::Calm), "areas are separate");
}

#[test]
fn a_lockdown_ends_in_hours_even_after_a_massacre() {
    let mut b = book();
    for n in 0..500 {
        b.report(&crime(Crime::Murder, p(1), p(100 + n)), 0).unwrap();
    }
    assert_eq!(b.level("oru", 8 * 60 * MINUTE).unwrap(), Some(Level::Calm));
}

#[test]
fn asking_often_does_not_change_how_fast_threat_falls() {
    let (mut a, mut b) = (book(), book());
    raise(&mut a, Level::Lockdown, 0);
    raise(&mut b, Level::Lockdown, 0);
    for t in 0..10_000 {
        a.level("oru", t).unwrap();
    }
    assert_eq!(a.points("oru", 10_000), b.points("oru", 10_000));
}

// LAW-002
#[test]
fn only_reported_serious_crimes_raise_the_threat() {
    let mut b = book();
    let mut r = crime(Crime::Murder, p(1), p(2));
    r.witnesses = vec![];
    assert_eq!(b.report(&r, 0).unwrap(), Reported::Unknown);
    r.witnesses = vec![(Witness::Camera, true), (Witness::DistressCall, true)];
    assert_eq!(b.report(&r, 0).unwrap(), Reported::Unknown);
    assert!(!b.is_outlaw(p(1)));
    for c in [Crime::Assault, Crime::Smuggling, Crime::Trespass, Crime::RecklessLanding, Crime::FleeingAStop] {
        b.report(&crime(c, p(1), p(2)), 0).unwrap();
    }
    assert_eq!(b.points("oru", 0).unwrap(), 0);
    assert!(!b.is_outlaw(p(1)));
    r.witnesses.push((Witness::Person, false));
    assert!(matches!(b.report(&r, 0).unwrap(), Reported::Recorded { points: 12, .. }));
    assert!(b.is_outlaw(p(1)));
}

#[test]
fn the_grindstone_has_no_law_and_no_tax() {
    let mut b = book();
    let mut r = crime(Crime::Murder, p(1), p(2));
    r.area = "grindstone".into();
    assert_eq!(b.report(&r, 0).unwrap(), Reported::Unknown);
    assert_eq!(b.tax_bp("grindstone", 0).unwrap(), 0);
    assert_eq!(b.level("grindstone", 0).unwrap(), None);
    assert_eq!(b.level("nowhere", 0), Err(LawError::UnknownArea));
}

// LAW-003
#[test]
fn outlaws_are_fair_game_until_they_pay_or_serve() {
    let mut b = book();
    b.report(&crime(Crime::Piracy, p(1), p(2)), 0).unwrap();
    let mut log = HitLog::default();
    let s = Standing { victim_is_outlaw: b.is_outlaw(p(1)), ..Default::default() };
    assert_eq!(log.hit(p(3), p(1), Damage::Kill, s, 0), Verdict::Allowed);
    assert!(!b.may_switch_shard(p(1)));
    let e = b.pay(p(1)).unwrap();
    assert_eq!(paid(&e, p(1)), -6_000);
    assert!(!b.is_outlaw(p(1)) && b.may_switch_shard(p(1)));
    assert_eq!(b.pay(p(1)), Err(LawError::NotWanted));
}

#[test]
fn piracy_costs_more_than_the_loot() {
    let mut b = book();
    let mut r = crime(Crime::Piracy, p(1), p(2));
    r.taken = 50_000;
    b.report(&r, 0).unwrap();
    assert!(b.owed(p(1)) > 75_000);
}

/// The record stays put if the payment bounces.
#[test]
fn paying_goes_through_the_ledger() {
    let mut l = Ledger::open(MemoryStorage::new()).unwrap();
    l.apply(TxId(1), &Entry::credits(Holder::wallet(MINT), Holder::wallet(p(1)), 7_000)).unwrap();
    let mut b = book();
    for (n, ok) in [(2, true), (3, false)] {
        b.report(&crime(Crime::Piracy, p(1), p(n)), 0).unwrap();
        let mut next = b.clone();
        let e = next.pay(p(1)).unwrap();
        match l.apply(TxId(n), &e) {
            Ok(()) => b = next,
            Err(err) => assert!(matches!(err, LedgerError::NotHeld { .. })),
        }
        assert_eq!(b.is_outlaw(p(1)), !ok);
    }
    assert_eq!(l.credits(p(1)), 1_000);
}

// LAW-004
#[test]
fn stray_shield_hits_are_forgiven_but_steady_fire_is_not() {
    let (me, you, open) = (p(1), p(2), Standing::default());
    let mut log = HitLog::default();
    for i in 0..5 {
        assert_eq!(log.hit(me, you, Damage::Shield, open, i), Verdict::Warning);
    }
    assert_eq!(log.hit(me, you, Damage::Shield, open, 5), Verdict::Crime(Crime::Assault));
    assert_eq!(log.hit(me, you, Damage::Hull, open, 6), Verdict::Continuing, "one fight is one charge");
    assert_eq!(log.hit(you, me, Damage::Hull, open, 7), Verdict::Allowed, "self-defence");
    assert_eq!(log.hit(me, you, Damage::Ship, open, 7), Verdict::Crime(Crime::Piracy), "stopping her is worse than holing her");
    assert_eq!(log.hit(me, you, Damage::Ship, open, 8), Verdict::Continuing, "but once is once");
    assert_eq!(log.hit(me, you, Damage::Kill, open, 8), Verdict::Crime(Crime::Murder));

    let mut log = HitLog::default();
    assert_eq!(log.hit(me, you, Damage::Hull, open, 0), Verdict::Crime(Crime::Assault));
    // Tapping a shield just slowly enough to look accidental runs out of excuses.
    let mut log = HitLog::default();
    let n = (0..20).take_while(|i| log.hit(me, you, Damage::Shield, open, i * 11) == Verdict::Warning).count();
    assert_eq!(n, 3);
    assert_eq!(log.hit(me, you, Damage::Kill, Standing { at_war: true, ..open }, 0), Verdict::Allowed);
    log.tidy(DAY);
    assert_eq!(log, HitLog::default());
}

#[test]
fn a_victim_can_forgive_an_assault_only() {
    let mut b = book();
    let Reported::Recorded { id, .. } = b.report(&crime(Crime::Assault, p(1), p(2)), 0).unwrap() else { panic!() };
    assert!(!b.forgive(p(3), p(1), id), "only the victim can");
    assert!(b.forgive(p(2), p(1), id));
    assert_eq!(b.owed(p(1)), 0);
    let Reported::Recorded { id, .. } = b.report(&crime(Crime::Murder, p(1), p(2)), 0).unwrap() else { panic!() };
    assert!(!b.forgive(p(2), p(1), id));
}

// LAW-005
#[test]
fn five_colluders_cannot_raise_the_tax_or_live_off_bounties() {
    let mut b = book();
    let mut prison = Prison::default();
    let mut rng = 12345u64;
    let mut next = |n: u64| {
        rng ^= rng << 13;
        rng ^= rng >> 7;
        rng ^= rng << 17;
        (rng % n) as u128
    };
    let mut wallets: BTreeMap<AccountId, i64> = BTreeMap::new();
    let days = 30;
    for t in (0..days * DAY).step_by(30) {
        prison.release(t, |_| true);
        let (x, y, z) = (p(next(5)), p(next(5)), p(next(5)));
        if prison.left(x, t).is_none() && x != y {
            let c = [Crime::Murder, Crime::Piracy, Crime::ShipTheft][next(3) as usize];
            b.report(&crime(c, x, y), t).unwrap();
        }
        if let Ok(a) = b.arrest(z, x, true, Relation::Strangers, "oru", t) {
            *wallets.entry(z).or_default() += paid(&a.entries, z);
            prison.admit(x, a.sentence, t);
        }
        assert_eq!(b.tax_bp("oru", t).unwrap(), 200, "tax rose at {t}");
    }
    let each = wallets.values().sum::<i64>() / 5 / days;
    assert!(each < 1_500, "{each} a day each");
}

/// The best plan we found for five colluders: each day one kills the other four, and one of those
/// brings them in. A trader in tl-market's month alone among ten makes about this in an hour.
#[test]
fn the_best_bounty_farm_is_poor_work() {
    let mut b = book();
    let mut total = 0;
    for day in 0..30 {
        let (bad, t) = (day % 5, day as i64 * DAY);
        let hunter = (bad + 1 + day / 5 % 4) % 5;
        for n in (0..5).filter(|n| *n != bad) {
            b.report(&crime(Crime::Murder, p(bad), p(n)), t).unwrap();
        }
        assert_eq!(b.level("oru", t).unwrap(), Some(Level::Calm));
        let a = b.arrest(p(hunter), p(bad), true, Relation::Strangers, "oru", t).unwrap();
        assert_eq!(a.sentence, 40 * MINUTE);
        total += a.reward;
    }
    let each = total / 5 / 30;
    assert!((1..1_500).contains(&each), "{each} a day each");
}

/// Everyone attacks everyone, all at one moment, in the worst order the group can find.
#[test]
fn no_burst_by_five_reaches_watch() {
    for seed in 0..200u64 {
        let mut b = book();
        let mut pairs: Vec<_> = (0..5).flat_map(|a| (0..5).filter(move |c| *c != a).map(move |c| (a, c))).collect();
        let n = pairs.len();
        let mut s = seed + 1;
        for i in (1..n).rev() {
            s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            pairs.swap(i, (s >> 33) as usize % (i + 1));
        }
        for (a, c) in pairs {
            b.report(&crime(Crime::Murder, p(a), p(c)), 0).unwrap();
        }
        assert_eq!(b.level("oru", 0).unwrap(), Some(Level::Calm));
    }
}

#[test]
fn friends_never_count_and_a_real_pirate_does() {
    let mut b = book();
    for n in 0..50 {
        let mut r = crime(Crime::Murder, p(1), p(100 + n));
        r.relation = Relation::Linked;
        b.report(&r, 0).unwrap();
    }
    assert_eq!((b.points("oru", 0).unwrap(), b.bounty(p(1))), (0, 0));
    for n in 0..7 {
        b.report(&crime(Crime::Piracy, p(2), p(200 + n)), 0).unwrap();
    }
    assert_eq!(b.level("oru", 0).unwrap(), Some(Level::Watch));
    assert_eq!(b.bounty(p(2)), 7_000);
}

// LAW-006
#[test]
fn every_answer_to_a_stop_has_its_own_outcomes() {
    let open = Load { kg: 120, hidden_kg: 0, heat: 500, glows: false, papers: 0 };
    let panel = Load { hidden_kg: 120, heat: 0, ..open };
    let papers = Load { papers: 800, ..open };
    assert!(scan_chance(&open, 500) > 4 * scan_chance(&panel, 500));
    assert!(scan_chance(&Load { heat: 1000, ..panel }, 500) > scan_chance(&panel, 500));
    let rods = Load { glows: true, ..panel };
    assert!(scan_chance(&rods, 500) > 2 * scan_chance(&panel, 500) && scan_chance(&rods, 500) < scan_chance(&open, 500));
    assert_eq!(scan_chance(&Load::default(), 1000), 0, "honest ships never show anything");
    assert_eq!(search_chance(&open, 0), 1000);

    let outcomes = |a, l: &Load, care| (0..1000).map(|r| answer(a, l, care, r)).fold(BTreeMap::new(), |mut m, o| {
        *m.entry(format!("{o:?}")).or_insert(0) += 1;
        m
    });
    assert_eq!(outcomes(Answer::Pay, &open, 0), BTreeMap::from([("Fined".into(), 1000)]));
    assert_eq!(outcomes(Answer::Run, &open, 0), BTreeMap::from([("Chase".into(), 1000)]));
    assert_eq!(outcomes(Answer::Hide, &open, 0), BTreeMap::from([("Caught".into(), 1000)]));
    for (a, l) in [(Answer::Hide, &panel), (Answer::Talk, &papers)] {
        let (calm, tight) = (outcomes(a, l, 0), outcomes(a, l, 1000));
        assert!(calm["Waved"] > 0 && calm["Caught"] > 0);
        assert!(tight["Caught"] > calm["Caught"], "{a:?} is harder in a Lockdown");
    }
    for a in [Answer::Pay, Answer::Talk, Answer::Hide] {
        assert_eq!(answer(a, &Load::default(), 1000, 0), Outcome::Waved);
    }
}

// LAW-007
#[test]
fn marshals_need_a_clean_record_and_a_reason() {
    let mut b = book();
    let mut o = MarshalOffice::default();
    b.report(&crime(Crime::Piracy, p(1), p(2)), 0).unwrap();
    assert_eq!(o.join(p(1), &mut b, 0), Err(LawError::BadRecord));
    o.join(p(3), &mut b, 0).unwrap();
    assert_eq!(o.rank(p(3)), Some(Rank::Cadet));
    assert_eq!(o.stop(p(3), p(1), Some(Cause::Wanted), "oru", &mut b, 0), Err(LawError::OffDuty));
    o.set_shift(p(3), true, &mut b, 0).unwrap();
    o.stop(p(3), p(1), Some(Cause::Wanted), "oru", &mut b, 0).unwrap();
    // Claiming a clean pilot is wanted, a checkpoint in calm times, or no reason at all: three strikes.
    for cause in [Some(Cause::Wanted), Some(Cause::Checkpoint), None] {
        assert_eq!(o.stop(p(3), p(4), cause, "oru", &mut b, 0), Err(LawError::NoCause));
    }
    assert_eq!(o.stops().len(), 4, "every stop is on record");
    assert_eq!(o.rank(p(3)), None);
    assert_eq!(o.join(p(3), &mut b, DAY), Err(LawError::BadRecord), "no new badge straight away");
    assert_eq!(o.set_shift(p(5), true, &mut b, 0), Err(LawError::NotAMarshal));
}

#[test]
fn arrests_earn_rank_and_alive_pays_more() {
    let mut b = book();
    let mut o = MarshalOffice::default();
    o.join(p(1), &mut b, 0).unwrap();
    o.set_shift(p(1), true, &mut b, 0).unwrap();
    let mut rewards = vec![];
    for n in 0..6 {
        let (bad, victim) = (p(100 + n), p(200 + n));
        b.report(&crime(Crime::Murder, bad, victim), 0).unwrap();
        let a = o.arrest(p(1), bad, n != 5, Relation::Strangers, "oru", &mut b, 0).unwrap();
        assert_eq!(paid(&a.entries, p(1)), a.reward);
        rewards.push(a.reward);
        assert_eq!(b.is_outlaw(bad), n == 5, "a dead outlaw is still wanted");
    }
    assert_eq!(o.rank(p(1)), Some(Rank::Officer));
    assert_eq!((rewards[0], rewards[5]), (2_400, 600));
    // A friend's bullet does not wipe the bounty.
    b.report(&crime(Crime::Murder, p(300), p(301)), 0).unwrap();
    let before = b.points("oru", 0).unwrap();
    assert_eq!(b.arrest(p(302), p(300), false, Relation::Linked, "oru", 0).unwrap().reward, 0);
    assert_eq!((b.bounty(p(300)), b.points("oru", 0).unwrap()), (1_500, before));
    // A second bullet earns nothing more.
    assert_eq!(b.arrest(p(2), p(105), false, Relation::Strangers, "oru", 0).unwrap().reward, 0);
}

// LAW-008
#[test]
fn a_marshal_turned_pirate_serves_double() {
    let mut b = book();
    let mut o = MarshalOffice::default();
    o.join(p(1), &mut b, 0).unwrap();
    b.report(&crime(Crime::Piracy, p(1), p(2)), 0).unwrap();
    b.report(&crime(Crime::Piracy, p(3), p(4)), 0).unwrap();
    assert_eq!(b.sentence(p(1)), 2 * b.sentence(p(3)));
    assert_eq!(o.set_shift(p(1), true, &mut b, 0), Err(LawError::BadRecord));
    assert_eq!(o.rank(p(1)), None, "the badge is gone");
}

#[test]
fn arresting_friends_pays_nothing() {
    let mut b = book();
    let mut o = MarshalOffice::default();
    o.join(p(1), &mut b, 0).unwrap();
    o.set_shift(p(1), true, &mut b, 0).unwrap();
    let mut catch = |victim, relation, now| {
        b.report(&crime(Crime::Murder, p(2), p(victim)), now).unwrap();
        o.arrest(p(1), p(2), true, relation, "oru", &mut b, now).unwrap().reward
    };
    assert_eq!(catch(10, Relation::Linked, 0), 0);
    assert_eq!(catch(11, Relation::Strangers, 0), 2_400);
    assert_eq!(catch(12, Relation::Strangers, DAY), 0, "same pair again");
}

#[test]
fn lockdown_calls_everyone_and_pays_double() {
    let mut b = book();
    let mut o = MarshalOffice::default();
    for n in [1, 2] {
        o.join(p(n), &mut b, 0).unwrap();
        o.set_shift(p(n), true, &mut b, 0).unwrap();
    }
    let online = [p(1), p(2), p(3)];
    assert!(o.call_up(&online, Level::Crackdown).is_empty());
    assert_eq!(o.call_up(&online, Level::Lockdown), [p(1), p(2)]);
    let calm = paid(&o.pay_shift(p(1), "oru", 60, &mut b, 0).unwrap(), p(1));
    raise(&mut b, Level::Lockdown, 0);
    let lock = paid(&o.pay_shift(p(2), "oru", 60, &mut b, 0).unwrap(), p(2));
    assert_eq!(lock, 2 * calm);
    // Only so many paid minutes a day, and only minutes with something done in them.
    let rest = paid(&o.pay_shift(p(1), "hale", 100_000, &mut b, 0).unwrap(), p(1));
    assert_eq!(calm + rest, 360 * 25);
    assert_eq!(active_minutes(&[0, 5, 59, 61, 600]), 3);
}

// LAW-009
#[test]
fn sentences_run_5_to_40_minutes_whatever_happens() {
    let mut b = book();
    b.report(&crime(Crime::Trespass, p(1), p(2)), 0).unwrap();
    assert_eq!(b.sentence(p(1)), 5 * MINUTE);
    raise(&mut b, Level::Lockdown, 0);
    for n in 0..30 {
        b.report(&crime(Crime::Murder, p(3), p(300 + n)), 0).unwrap();
    }
    assert_eq!(b.sentence(p(3)), 40 * MINUTE);
}

#[test]
fn time_passes_offline_and_work_shortens_it() {
    let mut pr = Prison::default();
    for n in 0..4 {
        pr.admit(p(n), 20 * MINUTE, 0);
    }
    // Blocks fill evenly, so 0 and 3 share one.
    pr.weigh(p(0), 41_800).unwrap();
    assert_eq!(pr.left(p(0), 0), Some(20 * MINUTE - 24));
    assert_eq!(pr.left(p(3), 0), Some(20 * MINUTE - 4), "the whole block earns time off");
    assert_eq!(pr.left(p(1), 0), Some(20 * MINUTE));
    assert_eq!(pr.board(0), 41_800);
    pr.weigh(p(0), 8_200).unwrap();
    assert_eq!(pr.left(p(0), 0), Some(20 * MINUTE - 30), "small loads add up");
    pr.chore(p(1), Chore::Repair, 0).unwrap();
    assert!(pr.chore(p(1), Chore::Cook, 1).is_err());
    let total = |pr: &Prison| pr.left(p(1), 0).unwrap() + pr.left(p(2), 0).unwrap();
    let before = total(&pr);
    pr.favour(p(1), p(2), 40, 0).unwrap();
    assert_eq!(total(&pr), before, "favours move time, never make it");
    assert!(pr.favour(p(1), p(2), 6, 0).is_err());
    assert!(pr.favour(p(1), p(1), 1, 0).is_err());
    assert_eq!(pr.release(19 * MINUTE, |_| true).len(), 0);
    assert_eq!(pr.release(20 * MINUTE, |_| true).len(), 4);
}

#[test]
fn nobody_digs_their_way_out_in_a_minute() {
    let mut pr = Prison::default();
    pr.admit(p(1), 40 * MINUTE, 0);
    for _ in 0..10_000 {
        pr.weigh(p(1), 60_000).unwrap();
    }
    assert_eq!(pr.left(p(1), 0), Some(16 * MINUTE));
    for bad in [0, -1, 60_001, i64::MAX] {
        assert_eq!(pr.weigh(p(1), bad), Err(LawError::BadAmount));
    }
}

#[test]
fn escaping_makes_you_wanted_and_cannot_be_bought_off() {
    let mut b = book();
    let mut pr = Prison::default();
    pr.admit(p(1), 20 * MINUTE, 0);
    pr.escape(p(1), &mut b, "hale", 5 * MINUTE).unwrap();
    assert!(b.is_outlaw(p(1)));
    assert_eq!(b.pay(p(1)), Err(LawError::NotWanted));
    let a = b.arrest(p(2), p(1), true, Relation::Strangers, "hale", 6 * MINUTE).unwrap();
    assert_eq!((a.sentence, a.reward), (25 * MINUTE, 600), "the prison pays to have them back");
    // Walking out after your time is up is no crime.
    pr.admit(p(3), 5 * MINUTE, 0);
    pr.escape(p(3), &mut b, "hale", 5 * MINUTE).unwrap();
    assert!(!b.is_outlaw(p(3)));
}

#[test]
fn the_book_survives_saving() {
    let mut b = book();
    raise(&mut b, Level::Watch, 0);
    let text = ron::to_string(&b).unwrap();
    assert_eq!(ron::from_str::<LawBook>(&text).unwrap(), b);
}

#[test]
fn the_wanted_leave_a_longer_trail_that_hunters_can_see() {
    let mut b = book();
    let innocent = Trail::leave(&b, p(1), 0);
    b.report(&crime(Crime::Piracy, p(2), p(3)), 0).unwrap();
    let pirate = Trail::leave(&b, p(2), 0);
    let sight = |t: Trail, reader, hunting, now, b: &LawBook| t.sight(reader, hunting, 120, 600, b, now);
    assert_eq!(sight(innocent, p(4), true, 119, &b), Sight::Near, "no map mark for honest travellers");
    assert_eq!(sight(innocent, p(4), true, 120, &b), Sight::Gone);
    assert_eq!(sight(pirate, p(4), true, 599, &b), Sight::Marked);
    assert_eq!(sight(pirate, p(4), false, 599, &b), Sight::Near);
    assert_eq!(sight(pirate, p(4), true, 600, &b), Sight::Gone);
    // An outlaw gets no police map, and paying up takes the mark off.
    b.report(&crime(Crime::Piracy, p(5), p(6)), 0).unwrap();
    assert_eq!(sight(pirate, p(5), true, 10, &b), Sight::Near);
    b.pay(p(2)).unwrap();
    assert_eq!(sight(pirate, p(4), true, 10, &b), Sight::Near);
    // Becoming wanted later does not relight an ember.
    b.report(&crime(Crime::Murder, p(1), p(7)), 130).unwrap();
    assert_eq!(sight(innocent, p(4), true, 130, &b), Sight::Gone);
}

#[test]
fn anyone_honest_can_hold_an_outlaw() {
    let (mut b, mut o, mut t) = (book(), MarshalOffice::default(), Tethers::default());
    b.report(&crime(Crime::Piracy, p(1), p(2)), 0).unwrap();
    assert_eq!(t.throw(p(3), p(1), 2_001.0, None, "oru", &mut o, &mut b, 0), Err(LawError::OutOfReach));
    assert_eq!(t.throw(p(3), p(1), f64::NAN, None, "oru", &mut o, &mut b, 0), Err(LawError::OutOfReach));
    t.throw(p(3), p(1), 1_500.0, None, "grindstone", &mut o, &mut b, 0).unwrap();
    t.step(&b, DAY, |_, _| Some(2_900.0));
    assert!(t.holds(p(1)), "as long as the hunter keeps up");
    t.step(&b, DAY, |_, _| Some(3_100.0));
    assert!(!t.holds(p(1)));
    t.throw(p(3), p(1), 0.0, None, "oru", &mut o, &mut b, 0).unwrap();
    t.step(&b, 0, |_, _| None);
    assert!(!t.holds(p(1)), "a disabled hunter holds nothing");
    t.throw(p(3), p(1), 0.0, None, "oru", &mut o, &mut b, 0).unwrap();
    b.pay(p(1)).unwrap();
    t.step(&b, 0, |_, _| Some(0.0));
    assert!(!t.holds(p(1)), "paid up");
    b.report(&crime(Crime::Piracy, p(3), p(2)), 0).unwrap();
    assert_eq!(t.throw(p(3), p(1), 0.0, None, "oru", &mut o, &mut b, 0), Err(LawError::BadRecord), "pirates must use a net");
}

#[test]
fn marshals_cannot_pin_an_innocent() {
    let (mut b, mut o, mut t) = (book(), MarshalOffice::default(), Tethers::default());
    let scan = Some(Cause::ScanHit);
    assert_eq!(t.throw(p(9), p(1), 0.0, scan, "oru", &mut o, &mut b, 0), Err(LawError::NotAMarshal));
    for n in [2, 3] {
        o.join(p(n), &mut b, 0).unwrap();
        o.set_shift(p(n), true, &mut b, 0).unwrap();
    }
    assert_eq!(t.throw(p(2), p(1), 0.0, None, "oru", &mut o, &mut b, 0), Err(LawError::NoCause));
    assert_eq!(t.throw(p(2), p(1), 0.0, scan, "grindstone", &mut o, &mut b, 0), Err(LawError::NoCause), "no law there");
    // Two marshals taking turns, throwing whenever they are allowed to, for an hour.
    let mut held = 0;
    for now in 0..3_600 {
        for n in [2, 3] {
            let _ = t.throw(p(n), p(1), 0.0, scan, "oru", &mut o, &mut b, now);
        }
        t.step(&b, now, |_, _| Some(0.0));
        held += Time::from(t.holds(p(1)));
    }
    assert!(held <= 3_600 * INNOCENT_HOLD / (INNOCENT_HOLD + LEFT_ALONE) + 1, "held {held} s of an hour");
    // Unless the search finds something serious.
    let now = 10_000;
    t.throw(p(2), p(1), 0.0, scan, "oru", &mut o, &mut b, now).unwrap();
    b.report(&crime(Crime::ShipTheft, p(1), p(8)), now).unwrap();
    t.step(&b, now + 10 * INNOCENT_HOLD, |_, _| Some(0.0));
    assert!(t.holds(p(1)));
    t.let_go(p(2));
    assert!(!t.holds(p(1)));
}
