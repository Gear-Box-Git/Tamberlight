use std::path::Path;
use tl_core::{msg::Refusal, AccountId, FrameId, ItemId, Pose, TxId};
use tl_ledger::{derive_id, Entry, Fault, Holder, Ledger, MemoryStorage, Place, MINT};
use tl_social::*;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const CAT: AccountId = AccountId(1002);
const DAN: AccountId = AccountId(1003);
const EVE: AccountId = AccountId(1004);
const FAY: AccountId = AccountId(1005);
const GUS: AccountId = AccountId(1006);
const SHIP: ItemId = ItemId(77);
const HOUR: u64 = 3600;
const DAY: u64 = 24 * HOUR;
/// Midnight, so that daily limits are easy to follow.
const T0: u64 = 20_000 * DAY;

struct World {
    l: Ledger<MemoryStorage>,
    s: Social,
}
type Done = Result<(), SocialError>;

fn rules() -> Rules {
    Rules::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap()
}
fn at(name: &str, now: u64) -> Ctx {
    Ctx::new(TxId(derive_id(name, &[])), now)
}
fn id(name: &str) -> u64 {
    at(name, 0).id()
}
fn yard() -> Place {
    Place::Site("corrin.hangar".into())
}
fn open(disk: &MemoryStorage) -> Result<World, SocialError> {
    let mut l = Ledger::open(disk.clone())?;
    let s = Social::open(&mut l, rules())?;
    Ok(World { l, s })
}
/// Seven people with 10,000 credits, and Ann has a ship.
fn world() -> (MemoryStorage, World) {
    let disk = MemoryStorage::default();
    let mut w = open(&disk).unwrap();
    for (i, who) in [ANN, BOB, CAT, DAN, EVE, FAY, GUS].into_iter().enumerate() {
        w.l.apply(TxId(i as u128 + 1), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 10_000)).unwrap();
    }
    w.l.apply(TxId(50), &Entry::item(Holder::wallet(MINT), Holder::new(ANN, yard()), SHIP)).unwrap();
    (disk, w)
}
fn refused<T: std::fmt::Debug>(r: Result<T, SocialError>) -> Refusal {
    match r {
        Err(SocialError::Refused(r)) => r,
        other => panic!("expected a refusal, got {other:?}"),
    }
}

impl World {
    fn party(&mut self, leader: AccountId, others: &[AccountId]) -> Done {
        for who in others {
            let name = format!("{}+{}", leader.0, who.0);
            self.s.invite(&mut self.l, at(&name, T0), leader, *who)?;
            let party = self.s.party_of(leader).ok_or(Refusal::Gone)?.0;
            self.s.join(&mut self.l, at(&format!("{name} yes"), T0), *who, party)?;
        }
        Ok(())
    }
    fn company(&mut self, name: &str, tag: &str, head: AccountId, others: &[AccountId]) -> Result<u64, SocialError> {
        self.s.found(&mut self.l, at(name, T0), head, name, tag)?;
        for who in others {
            self.s.recruit(&mut self.l, at(&format!("{name}{}", who.0), T0), head, *who)?;
            self.s.join_company(&mut self.l, at(&format!("{name}{} yes", who.0), T0), *who, id(name), true)?;
        }
        Ok(id(name))
    }
    fn lesson(&mut self, name: &str, mentor: AccountId, student: AccountId, start: u64, minutes: u64) -> Done {
        self.s.ask_for_mentor(&mut self.l, at(&format!("{name} ask"), start), student, true)?;
        self.s.start_lesson(&mut self.l, at(&format!("{name} start"), start), mentor, student)?;
        self.s.end_lesson(&mut self.l, at(&format!("{name} end"), start + minutes * 60), student, minutes * 60)?;
        Ok(())
    }
}
fn terms(goal: Goal) -> Terms {
    Terms { goal, hours: 48, allies: 1, stakes: [Stake { credits: 1000, items: vec![SHIP] }, Stake { credits: 2000, items: vec![] }] }
}
/// Nothing staked, so that an officer may agree to it.
fn free(allies: usize) -> Terms {
    Terms { goal: Goal::SinkCargo, hours: 48, allies, stakes: Default::default() }
}
fn rank(may: &[Right], daily: i64) -> Rank {
    Rank { name: "Officer".into(), may: may.iter().copied().collect(), daily }
}

#[test]
fn parties_fill_split_pay_and_pass_on() {
    let (_, mut w) = world();
    w.party(ANN, &[BOB, CAT]).unwrap();
    let pay = |w: &World| w.s.pay_split(ANN, T0);
    assert_eq!(pay(&w), (1, vec![(BOB, 1), (CAT, 1)]));
    assert_eq!(refused(w.s.set_split(&mut w.l, at("s1", T0), BOB, &[])), Refusal::NotAllowed);
    assert_eq!(refused(w.s.set_split(&mut w.l, at("s2", T0), ANN, &[(ANN, 2), (BOB, 1)])), Refusal::Invalid);
    w.s.set_split(&mut w.l, at("s3", T0), ANN, &[(ANN, 2), (BOB, 3), (CAT, 1)]).unwrap();
    assert_eq!(pay(&w), (2, vec![(BOB, 3), (CAT, 1)]));

    // Only the leader asks, four is full, and an old invitation is worth nothing.
    assert_eq!(refused(w.s.invite(&mut w.l, at("i1", T0), BOB, DAN)), Refusal::NotAllowed);
    w.s.invite(&mut w.l, at("i2", T0), ANN, DAN).unwrap();
    assert_eq!(refused(w.s.invite(&mut w.l, at("i3", T0), ANN, EVE)), Refusal::NoSpace);
    let party = w.s.party_of(ANN).unwrap().0;
    assert_eq!(refused(w.s.join(&mut w.l, at("j1", T0 + 121), DAN, party)), Refusal::Gone);
    assert_eq!(refused(w.s.join(&mut w.l, at("j2", T0), EVE, party)), Refusal::Gone);

    // Markers go with their owner. When the leader leaves, the next in line leads.
    let m = Marker { at: Pose { frame: FrameId::System, pos: Default::default(), rot: Default::default() }, label: "Fuel".into() };
    w.s.mark(&mut w.l, at("m1", T0), ANN, Some(m.clone())).unwrap();
    assert_eq!(w.s.party(party).unwrap().markers[&ANN], m);
    w.s.leave_party(&mut w.l, at("l1", T0), ANN).unwrap();
    let p = w.s.party(party).unwrap();
    assert!(p.leader == BOB && p.markers.is_empty() && !p.has(ANN));
    w.s.kick(&mut w.l, at("k1", T0 + 121), BOB, CAT).unwrap();
    assert!(w.s.party(party).is_none(), "one person is not a party");
}

#[test]
fn linked_parties_travel_as_one_crew() {
    let (_, mut w) = world();
    w.party(ANN, &[BOB]).unwrap();
    w.party(CAT, &[DAN]).unwrap();
    w.s.offer_link(&mut w.l, at("o", T0), ANN, CAT).unwrap();
    assert_eq!(refused(w.s.accept_link(&mut w.l, at("a", T0), DAN)), Refusal::NotAllowed);
    w.s.accept_link(&mut w.l, at("b", T0), CAT).unwrap();
    let mut crew = w.s.crew_of(DAN);
    crew.sort();
    assert_eq!(crew, [ANN, BOB, CAT, DAN]);

    // When the leading party ends, the one that followed goes its own way.
    w.s.leave_party(&mut w.l, at("c", T0), BOB).unwrap();
    assert_eq!(w.s.party_of(CAT).unwrap().1.follows, None);
}

#[test]
fn joining_from_the_party_that_leads_yours_leaves_no_loose_end() {
    let (_, mut w) = world();
    w.party(ANN, &[BOB]).unwrap();
    w.party(CAT, &[DAN]).unwrap();
    w.s.offer_link(&mut w.l, at("o", T0), ANN, CAT).unwrap();
    w.s.accept_link(&mut w.l, at("b", T0), CAT).unwrap();
    w.s.invite(&mut w.l, at("i", T0), CAT, BOB).unwrap();
    let (cats, _) = w.s.party_of(CAT).unwrap();
    w.s.join(&mut w.l, at("j", T0), BOB, cats).unwrap();
    let (_, p) = w.s.party_of(BOB).unwrap();
    assert!(p.follows.is_none() && p.members.len() == 3 && w.s.party_of(ANN).is_none());
}

/// Each right alone lets a rank do what it guards, and without it the same requests are refused.
#[test]
fn every_right_is_needed_for_what_it_allows() {
    type Try = fn(&mut Social, &mut Ledger<MemoryStorage>, Ctx) -> Result<tl_ledger::Outcome, SocialError>;
    // Two open offers from Dan's and Eve's companies wait for Bob's, and one war with Fay's is signed.
    let tries: &[(Right, Try)] = &[
        (Right::Invite, |s, l, c| s.recruit(l, c, BOB, GUS)),
        (Right::Dismiss, |s, l, c| s.dismiss(l, c, BOB, CAT)),
        (Right::Ranks, |s, l, c| s.edit_rank(l, c, BOB, Some(2), Rank { name: "Crew".into(), may: [].into(), daily: 0 })),
        (Right::Ranks, |s, l, c| s.edit_rank(l, c, BOB, None, Rank { name: "Crew".into(), may: [].into(), daily: 0 })),
        (Right::Ranks, |s, l, c| s.set_rank(l, c, BOB, CAT, 2)),
        (Right::Spend, |s, l, c| s.withdraw(l, c, BOB, BOB, 100)),
        (Right::Remove, |s, l, c| s.take_out(l, c, BOB, SHIP, BOB)),
        (Right::Paint, |s, l, c| s.set_paint(l, c, BOB, Some("paint_grey".into()))),
        (Right::Station, |s, l, c| s.set_station(l, c, BOB, Some("patchwork.wheel".into()))),
        (Right::War, |s, l, c| s.offer_war(l, c, BOB, id("Gus and Co"), free(0))),
        (Right::War, |s, l, c| s.change_terms(l, c, BOB, id("open"), free(3))),
        (Right::War, |s, l, c| s.refuse_war(l, c, BOB, id("open"))),
        (Right::War, |s, l, c| s.sign_war(l, c, BOB, id("open"), &free(1))),
        (Right::War, |s, l, c| s.ask_ally(l, c, BOB, id("signed"), GUS)),
        (Right::War, |s, l, c| s.surrender(l, c, BOB, id("signed"))),
    ];
    for (n, (right, go)) in tries.iter().enumerate() {
        for has in [true, false] {
            let (_, mut w) = world();
            let a = w.company("Grey Heron", "GH", ANN, &[BOB, CAT]).unwrap();
            for (name, tag, head) in [("Long Night", "LN", DAN), ("Red Fern", "RF", FAY), ("Gus and Co", "GC", GUS)] {
                w.company(name, tag, head, &[]).unwrap();
            }
            w.s.offer_war(&mut w.l, at("open", T0), DAN, a, free(1)).unwrap();
            w.s.offer_war(&mut w.l, at("signed", T0), FAY, a, free(1)).unwrap();
            w.s.sign_war(&mut w.l, at("sign", T0), ANN, id("signed"), &free(1)).unwrap();
            let may: Vec<_> = Right::ALL.into_iter().filter(|r| (r == right) == has).collect();
            w.s.edit_rank(&mut w.l, at("rank", T0), ANN, None, rank(&may, 100)).unwrap();
            w.s.set_rank(&mut w.l, at("raise", T0), ANN, BOB, 1).unwrap();
            w.s.edit_rank(&mut w.l, at("low", T0), ANN, Some(2), rank(&[], 0)).unwrap();
            w.s.donate(&mut w.l, at("ship", T0), ANN, SHIP).unwrap();
            let done = go(&mut w.s, &mut w.l, at("try", T0));
            if has {
                done.unwrap_or_else(|e| panic!("{right:?} {n}: {e}"));
            } else {
                assert_eq!(refused(done), Refusal::NotAllowed, "{right:?} {n}");
            }
            w.l.audit().unwrap();
        }
    }
    // The server asks about this one before it opens a door or a seat.
    let (_, mut w) = world();
    let a = w.company("Grey Heron", "GH", ANN, &[BOB]).unwrap();
    assert!(w.s.company(a).unwrap().may(BOB, Right::Use) && !w.s.company(a).unwrap().may(CAT, Right::Use));
    w.s.edit_rank(&mut w.l, at("low", T0), ANN, Some(1), rank(&[], 0)).unwrap();
    assert!(!w.s.company(a).unwrap().may(BOB, Right::Use));
    assert_eq!(refused(w.s.disband(&mut w.l, at("end", T0), BOB)), Refusal::NotAllowed, "only the head");
}

#[test]
fn nobody_climbs_past_their_own_rank() {
    let (_, mut w) = world();
    let a = w.company("Grey Heron", "GH", ANN, &[BOB, CAT, DAN]).unwrap();
    let officer = Rank { name: "Officer".into(), may: [Right::Ranks, Right::Dismiss, Right::Spend].into(), daily: 100 };
    w.s.edit_rank(&mut w.l, at("r", T0), ANN, None, officer.clone()).unwrap();
    w.s.set_rank(&mut w.l, at("b", T0), ANN, BOB, 1).unwrap();
    w.s.set_rank(&mut w.l, at("c", T0), ANN, CAT, 1).unwrap();
    let (l, s) = (&mut w.l, &mut w.s);
    assert_eq!(refused(s.set_rank(l, at("1", T0), BOB, DAN, 1)), Refusal::NotAllowed, "up to his own rank");
    assert_eq!(refused(s.set_rank(l, at("2", T0), BOB, BOB, 0)), Refusal::NotAllowed);
    assert_eq!(refused(s.dismiss(l, at("3", T0), BOB, CAT)), Refusal::NotAllowed, "an equal");
    assert_eq!(refused(s.dismiss(l, at("4", T0), BOB, ANN)), Refusal::NotAllowed);
    assert_eq!(refused(s.edit_rank(l, at("5", T0), BOB, Some(1), Rank { daily: 9999, ..officer.clone() })), Refusal::NotAllowed);
    let strong = Rank { name: "Friend".into(), may: [Right::Remove].into(), daily: 0 };
    assert_eq!(refused(s.edit_rank(l, at("6", T0), BOB, Some(2), strong)), Refusal::NotAllowed, "a right he lacks");
    let rich = Rank { name: "Friend".into(), may: [Right::Spend].into(), daily: 101 };
    assert_eq!(refused(s.edit_rank(l, at("7", T0), BOB, Some(2), rich)), Refusal::NotAllowed, "more than his own limit");

    // Nor can he raise a friend to a rank that may do more than he may.
    for (n, more) in [rank(&[Right::Remove], 0), rank(&[Right::Spend], 101)].into_iter().enumerate() {
        s.edit_rank(l, at(&format!("more{n}"), T0), ANN, (n > 0).then_some(2), more).unwrap();
        assert_eq!(refused(s.set_rank(l, at(&format!("up{n}"), T0), BOB, DAN, 2)), Refusal::NotAllowed);
    }

    // The head hands over, and is never missing.
    assert_eq!(refused(s.leave_company(l, at("8", T0), ANN)), Refusal::NotAllowed);
    s.set_rank(l, at("9", T0), ANN, CAT, 0).unwrap();
    assert_eq!(s.company(a).unwrap().head(), Some(CAT));
    s.leave_company(l, at("10", T0), ANN).unwrap();
}

#[test]
fn the_bank_keeps_daily_limits_and_every_credit() {
    let (_, mut w) = world();
    let a = w.company("Grey Heron", "GH", ANN, &[BOB]).unwrap();
    let bank = company_account(a);
    assert_eq!((w.l.credits(ANN), w.l.credits(bank)), (5000, 5000));
    let officer = Rank { name: "Officer".into(), may: [Right::Spend].into(), daily: 100 };
    w.s.edit_rank(&mut w.l, at("r", T0), ANN, None, officer).unwrap();
    w.s.set_rank(&mut w.l, at("b", T0), ANN, BOB, 1).unwrap();
    let (l, s) = (&mut w.l, &mut w.s);
    s.withdraw(l, at("1", T0), BOB, BOB, 60).unwrap();
    assert_eq!(refused(s.withdraw(l, at("2", T0 + 5), BOB, BOB, 60)), Refusal::NotAllowed);
    s.withdraw(l, at("3", T0 + DAY), BOB, CAT, 100).unwrap();
    s.deposit(l, at("4", T0), BOB, 10).unwrap();
    for bad in [0, -5] {
        assert_eq!(refused(s.deposit(l, at("5", T0), BOB, bad)), Refusal::Invalid);
        assert_eq!(refused(s.withdraw(l, at("6", T0), ANN, ANN, bad)), Refusal::Invalid);
    }
    assert_eq!(refused(s.withdraw(l, at("7", T0), ANN, ANN, 1_000_000)), Refusal::NotEnoughMoney);
    assert_eq!(l.credits(bank), 5000 - 160 + 10);

    // A company with a ship in its hangar cannot vanish. Without one, the head gets the money.
    s.donate(l, at("8", T0), ANN, SHIP).unwrap();
    assert_eq!(l.holder(SHIP), Some(&Holder::new(bank, yard())));
    assert_eq!(refused(s.donate(l, at("9", T0), ANN, SHIP)), Refusal::NotAllowed, "no longer hers");
    assert_eq!(refused(s.disband(l, at("10", T0), ANN)), Refusal::Busy);
    s.take_out(l, at("11", T0), ANN, SHIP, ANN).unwrap();
    s.disband(l, at("12", T0), ANN).unwrap();
    assert_eq!((l.credits(ANN), l.credits(bank)), (5000 + 4850, 0));
    assert!(s.company_of(BOB).is_none());
    l.audit().unwrap();
}

/// Ann's company against Dan's, signed at `T0`. Bob is Ann's, Eve is Dan's, Cat is nobody's.
fn war(w: &mut World, goal: Goal) -> Result<u64, SocialError> {
    w.company("Grey Heron", "GH", ANN, &[BOB])?;
    let b = w.company("Long Night", "LN", DAN, &[EVE])?;
    w.s.donate(&mut w.l, at("ship", T0), ANN, SHIP)?;
    w.s.offer_war(&mut w.l, at("war", T0), ANN, b, terms(goal.clone()))?;
    w.s.sign_war(&mut w.l, at("sign", T0), DAN, id("war"), &terms(goal))?;
    Ok(id("war"))
}

#[test]
fn a_war_needs_both_signatures_on_the_same_terms() {
    let (_, mut w) = world();
    w.company("Grey Heron", "GH", ANN, &[BOB]).unwrap();
    let b = w.company("Long Night", "LN", DAN, &[]).unwrap();
    w.s.donate(&mut w.l, at("ship", T0), ANN, SHIP).unwrap();
    let (l, s) = (&mut w.l, &mut w.s);
    let (first, war) = (terms(Goal::SinkCargo), id("war"));
    s.offer_war(l, at("war", T0), ANN, b, first.clone()).unwrap();
    assert!(!s.may_fight(ANN, DAN, T0 + DAY), "an offer alone allows nothing");
    assert_eq!(refused(s.sign_war(l, at("1", T0), ANN, war, &first)), Refusal::NotAllowed, "her own offer");
    assert_eq!(refused(s.sign_war(l, at("2", T0), CAT, war, &first)), Refusal::NotAllowed, "a stranger");
    let harder = Terms { hours: 24, ..first.clone() };
    s.change_terms(l, at("3", T0), DAN, war, harder.clone()).unwrap();
    assert_eq!(refused(s.sign_war(l, at("4", T0), ANN, war, &first)), Refusal::Invalid, "not what she read");
    assert_eq!(refused(s.sign_war(l, at("5", T0), DAN, war, &harder)), Refusal::NotAllowed, "his own change");
    s.sign_war(l, at("6", T0), ANN, war, &harder).unwrap();
    assert_eq!(l.credits(company_account(b)), 3000);
    assert_eq!(l.holder(SHIP).unwrap().place, Place::Store(format!("war.{war}")));
    assert_eq!(refused(s.disband(l, at("7", T0), ANN)), Refusal::Busy);

    // Offers nobody answers lapse, and endless or empty wars cannot be offered.
    for hours in [0, 1, 10_000] {
        let bad = Terms { hours, ..first.clone() };
        assert!(matches!(refused(s.offer_war(l, at("8", T0), DAN, b, bad)), Refusal::Invalid));
    }
}

#[test]
fn a_stake_that_is_missing_stops_the_whole_signing() {
    let (_, mut w) = world();
    let a = w.company("Grey Heron", "GH", ANN, &[]).unwrap();
    let b = w.company("Long Night", "LN", DAN, &[]).unwrap();
    // Ann's ship is still her own, not the company's.
    let t = terms(Goal::SinkCargo);
    w.s.offer_war(&mut w.l, at("war", T0), ANN, b, t.clone()).unwrap();
    assert_eq!(refused(w.s.sign_war(&mut w.l, at("1", T0), DAN, id("war"), &t)), Refusal::Gone);
    assert_eq!((w.l.credits(company_account(a)), w.l.credits(company_account(b))), (5000, 5000));
    w.s.update(&mut w.l, T0 + 72 * HOUR).unwrap();
    assert!(w.s.war(id("war")).is_none(), "lapsed");
}

#[test]
fn only_the_two_sides_may_fire_and_quitters_stay_targets_for_a_day() {
    let (_, mut w) = world();
    let war = war(&mut w, Goal::SinkCargo).unwrap();
    let fight = |w: &World, a, b, now| {
        assert_eq!(w.s.may_fight(a, b, now), w.s.may_fight(b, a, now));
        w.s.may_fight(a, b, now)
    };
    let on = T0 + HOUR;
    assert!(!fight(&w, ANN, DAN, T0 + 60), "everyone gets notice first");
    assert!(fight(&w, ANN, DAN, on) && fight(&w, BOB, EVE, on));
    assert!(!fight(&w, ANN, BOB, on), "own side");
    assert!(!fight(&w, ANN, CAT, on) && !fight(&w, CAT, EVE, on), "bystanders");

    // One ally each, as agreed.
    w.s.ask_ally(&mut w.l, at("a1", on), ANN, war, CAT).unwrap();
    assert!(!fight(&w, CAT, DAN, on), "asked is not joined");
    let a = w.s.company_of(ANN).unwrap().0;
    w.s.join_war(&mut w.l, at("a2", on), CAT, war, a).unwrap();
    assert!(fight(&w, CAT, DAN, on));
    assert_eq!(refused(w.s.ask_ally(&mut w.l, at("a3", on), ANN, war, FAY)), Refusal::NoSpace);
    assert_eq!(refused(w.s.ask_ally(&mut w.l, at("a4", on), DAN, war, CAT)), Refusal::Invalid);

    w.s.leave_war(&mut w.l, at("q1", on), CAT, war).unwrap();
    w.s.leave_company(&mut w.l, at("q2", on), EVE).unwrap();
    for who in [(CAT, DAN), (EVE, ANN)] {
        assert!(fight(&w, who.0, who.1, on + DAY - 1));
        assert!(!fight(&w, who.0, who.1, on + DAY));
    }
    // Cat still fills the one place, and nobody can change sides or join as a member instead.
    assert_eq!(refused(w.s.ask_ally(&mut w.l, at("a5", on), ANN, war, FAY)), Refusal::NoSpace);
    w.s.ask_ally(&mut w.l, at("a6", on + DAY), ANN, war, FAY).unwrap();
    w.s.recruit(&mut w.l, at("q3", on), ANN, EVE).unwrap();
    assert_eq!(refused(w.s.join_company(&mut w.l, at("q4", on), EVE, a, true)), Refusal::Busy);
    assert!(!fight(&w, ANN, DAN, T0 + 48 * HOUR), "the end date");
}

#[test]
fn stakes_pay_the_winner_and_a_draw_gives_them_back() {
    let bank = |w: &World, n: &str| w.l.credits(company_account(id(n)));
    let ship = |w: &World| w.l.holder(SHIP).cloned().unwrap();
    let end = T0 + 48 * HOUR;
    for (ann, dan, banks, owner) in [(5, 3, (7000, 3000), "Grey Heron"), (3, 5, (4000, 6000), "Long Night"), (4, 4, (5000, 5000), "Grey Heron")] {
        let (_, mut w) = world();
        let war = war(&mut w, Goal::SinkCargo).unwrap();
        let (a, b) = (id("Grey Heron"), id("Long Night"));
        assert_eq!(refused(w.s.score_war(&mut w.l, at("early", T0 + 60), war, a, 9)), Refusal::Gone);
        w.s.score_war(&mut w.l, at("a", T0 + HOUR), war, a, ann).unwrap();
        w.s.score_war(&mut w.l, at("b", T0 + HOUR), war, b, dan).unwrap();
        w.s.update(&mut w.l, end - 1).unwrap();
        assert!(w.s.war(war).is_some());
        w.s.update(&mut w.l, end).unwrap();
        assert!(w.s.war(war).is_none());
        assert_eq!((bank(&w, "Grey Heron"), bank(&w, "Long Night")), banks);
        assert_eq!(ship(&w), Holder::new(company_account(id(owner)), yard()));
        w.l.audit().unwrap();
    }
    // Giving up hands the other side both stakes.
    let (_, mut w) = world();
    let war = war(&mut w, Goal::SinkCargo).unwrap();
    w.s.edit_rank(&mut w.l, at("rank", T0), ANN, None, Rank { name: "Officer".into(), may: [Right::War].into(), daily: 0 }).unwrap();
    w.s.set_rank(&mut w.l, at("raise", T0), ANN, BOB, 1).unwrap();
    assert_eq!(refused(w.s.surrender(&mut w.l, at("bob", T0 + HOUR), BOB, war)), Refusal::NotAllowed, "the stake is Ann's to lose");
    w.s.surrender(&mut w.l, at("up", T0 + HOUR), ANN, war).unwrap();
    assert_eq!((bank(&w, "Grey Heron"), bank(&w, "Long Night")), (4000, 6000));
    assert_eq!(ship(&w).owner, company_account(id("Long Night")));
}

#[test]
fn a_station_must_be_held_without_a_break() {
    let (_, mut w) = world();
    let war = war(&mut w, Goal::TakeStation { site: "patchwork.wheel".into(), hours: 10 }).unwrap();
    let (a, b) = (id("Grey Heron"), id("Long Night"));
    let t = T0 + HOUR;
    let (l, s) = (&mut w.l, &mut w.s);
    s.station_held(l, at("1", t), war, Some(b)).unwrap();
    s.station_held(l, at("2", t + 9 * HOUR), war, None).unwrap();
    s.station_held(l, at("3", t + 9 * HOUR), war, Some(b)).unwrap();
    s.update(l, t + 11 * HOUR).unwrap();
    assert!(s.war(war).is_some(), "the count starts again");
    s.station_held(l, at("4", t + 12 * HOUR), war, Some(a)).unwrap();
    s.station_held(l, at("5", t + 15 * HOUR), war, Some(a)).unwrap();
    s.take_notices();
    s.update(l, t + 22 * HOUR).unwrap();
    assert!(s.take_notices().contains(&Notice::WarOver { war, winner: Some(a) }));
}

#[test]
fn mentors_earn_looks_and_take_nothing() {
    let (_, mut w) = world();
    // Without asking, nobody is taught.
    assert_eq!(refused(w.s.start_lesson(&mut w.l, at("0", T0), ANN, BOB)), Refusal::Gone);
    w.s.ask_for_mentor(&mut w.l, at("1", T0), BOB, true).unwrap();
    assert_eq!(w.s.asking(), [BOB]);
    w.s.start_lesson(&mut w.l, at("2", T0), ANN, BOB).unwrap();
    assert!(!w.s.may_take(ANN, BOB, T0 + 100 * DAY), "however long the lesson");
    assert!(w.s.may_take(BOB, ANN, T0), "a mentor may still give");
    w.s.end_lesson(&mut w.l, at("3", T0 + 20 * 60), ANN, 20 * 60).unwrap();
    let after = T0 + 20 * 60;
    assert!(!w.s.may_take(ANN, BOB, after + 7 * DAY - 1) && w.s.may_take(ANN, BOB, after + 7 * DAY));
    let looks = |w: &World| w.s.person(ANN).unwrap().looks.iter().cloned().collect::<Vec<_>>();
    assert_eq!(looks(&w), ["patch_first_lesson"]);
    assert_eq!(w.l.credits(ANN), 10_000);

    // Nor through a shared job.
    w.party(BOB, &[ANN, CAT]).unwrap();
    assert_eq!(w.s.pay_split(BOB, after).1, [(CAT, 1)]);

    // Bob is still here a month later.
    for d in 1..=30 {
        w.s.played(&mut w.l, at(&format!("day{d}"), T0 + d * DAY + HOUR), BOB).unwrap();
        w.s.played(&mut w.l, at(&format!("day{d} again"), T0 + d * DAY + 2 * HOUR), BOB).unwrap();
        assert_eq!(w.s.person(ANN).unwrap().stayed, u32::from(d == 30), "day {d}");
    }
    assert_eq!(looks(&w), ["patch_first_lesson", "patch_still_flying"]);

    // She wears one patch at a time, and only what she earned. It is still on after a restart.
    let wear = |w: &mut World, n: &str, who, look: &str, on| w.s.wear_look(&mut w.l, at(n, after), who, look, on);
    let wears = |w: &World| w.s.person(ANN).unwrap().wears.iter().cloned().collect::<Vec<_>>();
    assert_eq!(refused(wear(&mut w, "w1", ANN, "jacket_instructor", true)), Refusal::NotAllowed);
    assert_eq!(refused(wear(&mut w, "w2", BOB, "patch_first_lesson", true)), Refusal::NotAllowed);
    wear(&mut w, "w3", ANN, "patch_first_lesson", true).unwrap();
    wear(&mut w, "w4", ANN, "patch_still_flying", true).unwrap();
    assert_eq!(wears(&w), ["patch_still_flying"]);
    wear(&mut w, "w5", ANN, "patch_first_lesson", false).unwrap();
    assert_eq!(wears(&w), ["patch_still_flying"], "that one was not on");
    let rules = w.s.rules().clone();
    w.s = Social::open(&mut w.l, rules).unwrap();
    assert_eq!(wears(&w), ["patch_still_flying"]);
    wear(&mut w, "w6", ANN, "patch_still_flying", false).unwrap();
    assert!(wears(&w).is_empty());
}

#[test]
fn short_or_repeated_lessons_earn_nothing_more() {
    let (_, mut w) = world();
    w.lesson("short", ANN, BOB, T0, 19).unwrap();
    assert!(w.s.person(ANN).is_none_or(|p| p.looks.is_empty()));
    assert_eq!(refused(w.s.rate(&mut w.l, at("r", T0), BOB, ANN, 5)), Refusal::NotAllowed);
    for n in 0..8 {
        w.lesson(&format!("n{n}"), ANN, BOB, T0 + n * HOUR, 30).unwrap();
    }
    assert_eq!(w.s.person(ANN).unwrap().students, 1);

    // A student counts for two mentors, and nobody who teaches counts as one.
    for (n, mentor) in [CAT, DAN].into_iter().enumerate() {
        w.lesson(&format!("m{n}"), mentor, BOB, T0 + DAY, 20).unwrap();
        assert_eq!(w.s.person(mentor).unwrap().students, 1 - n as u32);
    }
    w.lesson("back", BOB, ANN, T0 + DAY, 20).unwrap();
    assert_eq!(w.s.person(BOB).unwrap().students, 0);
}

#[test]
fn a_ring_of_friends_earns_one_jacket_at_most() {
    let (_, mut w) = world();
    let ring: Vec<_> = (0..21).map(|i| AccountId(4000 + i)).collect();
    for m in &ring {
        for s in ring.iter().filter(|s| *s != m) {
            w.lesson(&format!("{} {}", m.0, s.0), *m, *s, T0, 20).unwrap();
        }
    }
    // The first to teach has 20 real beginners, as far as anyone can tell.
    assert_eq!(ring.iter().filter(|x| w.s.person(**x).unwrap().looks.contains("jacket_instructor")).count(), 1);
}

/// The month and the visits both count from the first proper lesson with that mentor.
#[test]
fn a_student_who_stays_must_have_been_taught_and_come_back() {
    let (_, mut w) = world();
    let play = |w: &mut World, day| {
        w.s.played(&mut w.l, at(&format!("day{day}"), T0 + day * DAY + HOUR), BOB).unwrap();
    };
    let stayed = |w: &World, who| w.s.person(who).unwrap().stayed;
    w.lesson("short", ANN, BOB, T0, 1).unwrap();
    (1..=5).for_each(|d| play(&mut w, d));
    w.lesson("proper", ANN, BOB, T0 + 30 * DAY, 20).unwrap();
    (30..34).for_each(|d| play(&mut w, d));
    play(&mut w, 59);
    assert_eq!(stayed(&w, ANN), 0, "not a month yet");
    w.lesson("other", CAT, BOB, T0 + 59 * DAY + 2 * HOUR, 20).unwrap();
    play(&mut w, 61);
    assert_eq!((stayed(&w, ANN), stayed(&w, CAT)), (1, 0));
    (90..94).for_each(|d| {
        play(&mut w, d);
        assert_eq!(stayed(&w, CAT), u32::from(d == 93), "five visits, day {d}");
    });
}

#[test]
fn one_lesson_at_a_time_in_either_seat() {
    let (_, mut w) = world();
    for (n, who) in [ANN, BOB, CAT].into_iter().enumerate() {
        w.s.ask_for_mentor(&mut w.l, at(&format!("ask{n}"), T0), who, true).unwrap();
    }
    w.s.start_lesson(&mut w.l, at("1", T0), ANN, BOB).unwrap();
    for (mentor, student) in [(DAN, ANN), (ANN, CAT), (BOB, CAT), (DAN, BOB)] {
        assert_eq!(refused(w.s.start_lesson(&mut w.l, at("2", T0), mentor, student)), Refusal::Busy);
    }
    w.s.end_lesson(&mut w.l, at("3", T0 + HOUR), ANN, HOUR).unwrap();
    w.s.start_lesson(&mut w.l, at("4", T0 + HOUR), ANN, CAT).unwrap();
}

/// Bob is Ann's student. He owns a company with 10,000 credits and a ship.
#[test]
fn no_company_and_no_war_carries_a_students_things_to_their_mentor() {
    type Try = fn(&mut Social, &mut Ledger<MemoryStorage>, Ctx) -> Result<tl_ledger::Outcome, SocialError>;
    let bet: fn(usize) -> Terms = |side| {
        let mut t = free(0);
        t.stakes[side] = Stake { credits: 5, items: vec![] };
        t
    };
    let tries: &[(bool, Try)] = &[
        (true, |s, l, c| s.withdraw(l, c, BOB, ANN, 5)),
        (true, |s, l, c| s.take_out(l, c, BOB, SHIP, ANN)),
        (true, |s, l, c| s.withdraw(l, c, ANN, CAT, 5)),
        (true, |s, l, c| s.take_out(l, c, ANN, SHIP, CAT)),
        (true, |s, l, c| s.deposit(l, c, BOB, 5)),
        (true, |s, l, c| s.donate(l, c, BOB, ItemId(78))),
        (true, |s, l, c| s.set_rank(l, c, BOB, ANN, 0)),
        (false, |s, l, c| s.join_company(l, c, ANN, id("Grey Heron"), true)),
        (false, |s, l, c| s.join_company(l, c, BOB, id("Long Night"), true)),
        (false, |s, l, c| s.sign_war(l, c, DAN, id("war"), &s.war(id("war")).unwrap().terms.clone())),
    ];
    for (n, (inside, go)) in tries.iter().enumerate() {
        for taught in [true, false] {
            let (_, mut w) = world();
            w.l.apply(TxId(51), &Entry::item(Holder::wallet(MINT), Holder::new(BOB, yard()), ItemId(78))).unwrap();
            let a = w.company("Grey Heron", "GH", if n == 8 { CAT } else { BOB }, if *inside { &[ANN] } else { &[] }).unwrap();
            let b = w.company("Long Night", "LN", DAN, if n == 9 { &[ANN] } else { &[] }).unwrap();
            w.l.apply(TxId(52), &Entry::item(Holder::new(ANN, yard()), Holder::new(company_account(a), yard()), SHIP)).unwrap();
            if *inside {
                w.s.edit_rank(&mut w.l, at("rank", T0), BOB, Some(1), rank(&Right::ALL, 100)).unwrap();
            } else {
                w.s.recruit(&mut w.l, at("ask", T0), if n == 8 { CAT } else { BOB }, ANN).ok();
                w.s.recruit(&mut w.l, at("ask2", T0), DAN, BOB).unwrap();
            }
            if n == 9 {
                w.s.offer_war(&mut w.l, at("war", T0), BOB, b, bet(0)).unwrap();
            }
            if taught {
                w.lesson("n", ANN, BOB, T0, 20).unwrap();
            }
            // Dan's own company has the mentor in it for the case where Bob would join her.
            if n == 8 {
                w.s.recruit(&mut w.l, at("m1", T0), DAN, ANN).unwrap();
                w.s.join_company(&mut w.l, at("m2", T0), ANN, b, true).unwrap();
            }
            let done = go(&mut w.s, &mut w.l, at("try", T0 + HOUR));
            if taught {
                assert_eq!(refused(done), Refusal::NotAllowed, "{n}");
            } else {
                done.unwrap_or_else(|e| panic!("{n}: {e}"));
            }
        }
    }
    // A mentor who heads the company cannot end it for the money either.
    let (_, mut w) = world();
    w.company("Grey Heron", "GH", ANN, &[BOB]).unwrap();
    w.lesson("n", ANN, BOB, T0, 20).unwrap();
    assert_eq!(refused(w.s.disband(&mut w.l, at("1", T0 + HOUR), ANN)), Refusal::NotAllowed);
    w.s.disband(&mut w.l, at("2", T0 + 8 * DAY), ANN).unwrap();
}

#[test]
fn ratings_stay_private_and_stop_bad_mentors() {
    let (_, mut w) = world();
    for i in 0..10 {
        let who = AccountId(2000 + i);
        w.lesson(&format!("n{i}"), ANN, who, T0 + i as u64 * HOUR, 30).unwrap();
        // The average moves with every fifth new rating. Between those, nothing shows, nor when one is changed.
        for (n, stars) in [if i < 5 { 4 } else { 1 }, if i < 5 { 3 } else { 2 }].into_iter().enumerate() {
            w.s.rate(&mut w.l, at(&format!("r{i} {n}"), T0), who, ANN, stars).unwrap();
            let shown = [None, Some((3.0 * 4.0 + 4.0) / 5.0), Some((3.0 * 5.0 + 2.0 * 4.0 + 1.0) / 10.0)][(i as usize + 1) / 5];
            assert_eq!(w.s.stars(ANN), shown, "student {i}");
        }
    }
    w.s.ask_for_mentor(&mut w.l, at("a", T0), BOB, true).unwrap();
    assert_eq!(refused(w.s.start_lesson(&mut w.l, at("b", T0), ANN, BOB)), Refusal::NotAllowed);
    // Not for ever, so that a few cannot ban someone.
    assert!(w.s.paused(ANN, T0 + 14 * DAY - 1));
    w.s.start_lesson(&mut w.l, at("c", T0 + 14 * DAY), ANN, BOB).unwrap();
}

#[test]
fn blocking_ends_the_lesson_and_only_time_together_counts() {
    let (_, mut w) = world();
    for (n, by, whom) in [(0, BOB, ANN), (1, ANN, BOB)] {
        w.s.ask_for_mentor(&mut w.l, at(&format!("a{n}"), T0), BOB, true).unwrap();
        w.s.start_lesson(&mut w.l, at(&format!("s{n}"), T0), ANN, BOB).unwrap();
        w.s.block(&mut w.l, at(&format!("b{n}"), T0 + HOUR), by, whom, true).unwrap();
        assert!(w.s.lesson_with(BOB).is_none() && w.s.take_notices().contains(&Notice::LessonOver { mentor: ANN, student: BOB, counted: false }));
        assert!(!w.s.may_take(ANN, BOB, T0 + DAY), "still nothing for a week");
        w.s.block(&mut w.l, at(&format!("u{n}"), T0 + HOUR), by, whom, false).unwrap();
    }
    w.s.ask_for_mentor(&mut w.l, at("a", T0), BOB, true).unwrap();
    w.s.start_lesson(&mut w.l, at("s", T0), ANN, BOB).unwrap();
    w.s.end_lesson(&mut w.l, at("e", T0 + DAY), ANN, 19 * 60).unwrap();
    assert!(w.s.person(ANN).is_none_or(|p| p.looks.is_empty()), "a day apart is no lesson");
}

#[test]
fn whoever_asked_first_is_shown_first_and_a_stopped_server_forgets_lessons() {
    let (_, mut w) = world();
    for (n, who) in [CAT, BOB, DAN].into_iter().enumerate() {
        w.s.ask_for_mentor(&mut w.l, at(&format!("a{n}"), T0 + n as u64), who, true).unwrap();
    }
    w.s.ask_for_mentor(&mut w.l, at("again", T0 + 9), CAT, true).unwrap();
    assert_eq!(w.s.asking(), [CAT, BOB, DAN]);
    w.s.start_lesson(&mut w.l, at("s", T0 + 10), ANN, CAT).unwrap();
    w.s.cut_lessons(&mut w.l, at("cut", T0 + HOUR)).unwrap();
    assert_eq!((w.s.asking(), w.s.lessons().count()), (vec![BOB, DAN, CAT], 0));
    assert_eq!(w.s.hands_off(ANN, T0 + DAY), (vec![], vec![CAT]));
    assert_eq!(w.s.hands_off(CAT, T0 + DAY), (vec![ANN], vec![]));
    assert_eq!(w.s.hands_off(ANN, T0 + 8 * DAY), (vec![], vec![]));
}

/// What a student paid in stays out of their mentor's reach when the mentor sends them away.
#[test]
fn a_student_who_left_a_company_still_has_money_in_it() {
    let (_, mut w) = world();
    let a = w.company("Grey Heron", "GH", ANN, &[BOB]).unwrap();
    w.s.deposit(&mut w.l, at("in", T0), BOB, 100).unwrap();
    w.lesson("n", ANN, BOB, T0, 20).unwrap();
    w.s.dismiss(&mut w.l, at("out", T0 + HOUR), ANN, BOB).unwrap();
    assert_eq!(refused(w.s.withdraw(&mut w.l, at("1", T0 + HOUR), ANN, ANN, 5)), Refusal::NotAllowed);
    assert_eq!(refused(w.s.disband(&mut w.l, at("2", T0 + HOUR), ANN)), Refusal::NotAllowed);
    w.s.withdraw(&mut w.l, at("3", T0 + 8 * DAY), ANN, ANN, 5).unwrap();
    assert!(w.s.company(a).is_some());
}

#[test]
fn blocked_means_blocked() {
    let (_, mut w) = world();
    w.company("Grey Heron", "GH", ANN, &[]).unwrap();
    w.s.block(&mut w.l, at("b", T0), BOB, ANN, true).unwrap();
    w.s.take_notices();
    // Ann is not told, and Bob is not asked. Bob can lift it, so he is told.
    w.s.invite(&mut w.l, at("1", T0), ANN, BOB).unwrap();
    assert_eq!(w.s.invites(BOB, T0).count(), 0);
    assert_eq!(refused(w.s.invite(&mut w.l, at("1b", T0), BOB, ANN)), Refusal::NotAllowed);
    w.s.recruit(&mut w.l, at("2", T0), ANN, BOB).unwrap();
    assert!(!w.s.take_notices().iter().any(|n| matches!(n, Notice::Asked { .. })));
    assert_eq!(w.s.company_offers(BOB, T0).count(), 0);
    w.s.ask_for_mentor(&mut w.l, at("3", T0), BOB, true).unwrap();
    assert_eq!(refused(w.s.start_lesson(&mut w.l, at("4", T0), ANN, BOB)), Refusal::NotAllowed);
    w.s.block(&mut w.l, at("c", T0), BOB, ANN, false).unwrap();
    w.s.invite(&mut w.l, at("5", T0), ANN, BOB).unwrap();
}

/// Officers and crew change at the wrong moment, and nobody gains by it.
#[test]
fn a_company_keeps_its_limits_when_people_come_and_go() {
    let (_, mut w) = world();
    let a = w.company("Grey Heron", "GH", ANN, &[BOB]).unwrap();
    w.s.edit_rank(&mut w.l, at("r", T0), ANN, Some(1), rank(&[Right::Spend], 100)).unwrap();
    w.s.withdraw(&mut w.l, at("1", T0), BOB, BOB, 100).unwrap();
    w.s.leave_company(&mut w.l, at("2", T0), BOB).unwrap();
    w.s.recruit(&mut w.l, at("3", T0), ANN, BOB).unwrap();
    w.s.join_company(&mut w.l, at("4", T0), BOB, a, true).unwrap();
    assert_eq!(refused(w.s.withdraw(&mut w.l, at("5", T0), BOB, BOB, 1)), Refusal::NotAllowed, "still the same day");
    w.s.withdraw(&mut w.l, at("6", T0 + DAY), BOB, BOB, 100).unwrap();
    assert_eq!(w.s.company(a).unwrap().spent.1.len(), 1);

    // One company each. Unanswered invitations fill it for two weeks, no longer.
    let b = w.company("Long Night", "LN", DAN, &[]).unwrap();
    w.s.recruit(&mut w.l, at("7", T0), DAN, BOB).unwrap();
    assert_eq!(refused(w.s.join_company(&mut w.l, at("8", T0), BOB, b, true)), Refusal::Busy);
    for i in 0..498 {
        w.s.recruit(&mut w.l, at(&format!("i{i}"), T0), ANN, AccountId(9000 + i)).unwrap();
    }
    let late = T0 + 14 * DAY;
    assert_eq!(refused(w.s.recruit(&mut w.l, at("9", late - 1), ANN, CAT)), Refusal::NoSpace);
    w.s.recruit(&mut w.l, at("10", late - 1), ANN, AccountId(9000)).unwrap();
    assert_eq!(refused(w.s.join_company(&mut w.l, at("11", late), AccountId(9001), a, true)), Refusal::Gone);
    w.s.recruit(&mut w.l, at("12", late), ANN, CAT).unwrap();
    assert_eq!(w.s.company(a).unwrap().invited.len(), 2);

    // One station each, and nothing endless to save.
    w.s.set_station(&mut w.l, at("13", T0), ANN, Some("wheel".into())).unwrap();
    assert_eq!(refused(w.s.set_station(&mut w.l, at("14", T0), DAN, Some("wheel".into()))), Refusal::Busy);
    w.s.set_station(&mut w.l, at("15", T0), ANN, Some("wheel".into())).unwrap();
    for bad in ["".to_owned(), "x".repeat(65)] {
        assert_eq!(refused(w.s.set_station(&mut w.l, at("16", T0), ANN, Some(bad.clone()))), Refusal::Invalid);
        assert_eq!(refused(w.s.set_paint(&mut w.l, at("17", T0), ANN, Some(bad))), Refusal::Invalid);
    }
}

#[test]
fn only_a_head_can_risk_what_the_company_owns() {
    let stake = |side: usize| {
        let mut t = free(0);
        t.stakes[side] = Stake { credits: 5000, items: vec![] };
        t
    };
    let start = || {
        let (_, mut w) = world();
        let a = w.company("Grey Heron", "GH", ANN, &[BOB, CAT]).unwrap();
        let b = w.company("Long Night", "LN", DAN, &[]).unwrap();
        w.s.edit_rank(&mut w.l, at("r", T0), ANN, None, rank(&[Right::War], 0)).unwrap();
        w.s.set_rank(&mut w.l, at("up", T0), ANN, BOB, 1).unwrap();
        (w, a, b)
    };
    let (mut w, a, b) = start();
    assert_eq!(refused(w.s.offer_war(&mut w.l, at("war", T0), BOB, b, stake(0))), Refusal::NotAllowed);
    w.s.offer_war(&mut w.l, at("war", T0), DAN, a, stake(1)).unwrap();
    assert_eq!(refused(w.s.sign_war(&mut w.l, at("1", T0), BOB, id("war"), &stake(1))), Refusal::NotAllowed);
    assert_eq!(refused(w.s.change_terms(&mut w.l, at("2", T0), BOB, id("war"), stake(1))), Refusal::NotAllowed);
    w.s.change_terms(&mut w.l, at("3", T0), BOB, id("war"), stake(0)).unwrap();
    w.s.sign_war(&mut w.l, at("4", T0), DAN, id("war"), &stake(0)).unwrap();

    // Nobody can sign what was offered by someone who may no longer offer it.
    for (by, t) in [(ANN, stake(0)), (BOB, free(0))] {
        let (mut w, _, b) = start();
        w.s.offer_war(&mut w.l, at("war", T0), by, b, t.clone()).unwrap();
        match by {
            ANN => w.s.set_rank(&mut w.l, at("down", T0), ANN, BOB, 0).unwrap(),
            _ => w.s.dismiss(&mut w.l, at("out", T0), ANN, BOB).unwrap(),
        };
        assert_eq!(refused(w.s.sign_war(&mut w.l, at("s", T0), DAN, id("war"), &t)), Refusal::Gone);
    }
}

#[test]
fn a_stake_stays_put_and_one_stuck_war_does_not_hold_up_others() {
    let (_, mut w) = world();
    let war = war(&mut w, Goal::SinkCargo).unwrap();
    assert_eq!(refused(w.s.take_out(&mut w.l, at("1", T0), ANN, SHIP, ANN)), Refusal::Busy);
    // Something else in the server took it all the same. Every later war still ends.
    let held = w.l.holder(SHIP).cloned().unwrap();
    w.l.apply(TxId(60), &Entry::item(held, Holder::new(ANN, yard()), SHIP)).unwrap();
    let c = w.company("Red Fern", "RF", FAY, &[]).unwrap();
    w.company("Gus and Co", "GC", GUS, &[]).unwrap();
    let later = (0..).map(|n| format!("later{n}")).find(|n| id(n) > war).unwrap();
    w.s.offer_war(&mut w.l, at(&later, T0), GUS, c, free(0)).unwrap();
    w.s.sign_war(&mut w.l, at("2", T0), FAY, id(&later), &free(0)).unwrap();
    assert!(w.s.update(&mut w.l, T0 + 48 * HOUR).is_err());
    assert!(w.s.war(war).is_some() && w.s.war(id(&later)).is_none());
}

#[test]
fn stakes_must_be_parked_empty_and_named_once() {
    let (_, mut w) = world();
    let a = w.company("Grey Heron", "GH", ANN, &[]).unwrap();
    let b = w.company("Long Night", "LN", DAN, &[]).unwrap();
    let t = terms(Goal::SinkCargo);
    let with = |f: &dyn Fn(&mut Terms)| {
        let mut t = t.clone();
        f(&mut t);
        t
    };
    let bad = [
        with(&|t| t.stakes[1].items = vec![SHIP]),
        with(&|t| t.stakes[0].items = (0..21).map(ItemId).collect()),
        with(&|t| t.stakes[0].credits = -1),
        with(&|t| t.allies = 51),
        with(&|t| t.goal = Goal::HoldPlace { site: "x".repeat(65) }),
        with(&|t| t.goal = Goal::TakeStation { site: "x".repeat(65), hours: 5 }),
    ];
    for (n, t) in bad.into_iter().enumerate() {
        assert_eq!(refused(w.s.offer_war(&mut w.l, at("war", T0), ANN, b, t)), Refusal::Invalid, "{n}");
    }
    w.s.donate(&mut w.l, at("ship", T0), ANN, SHIP).unwrap();
    w.s.offer_war(&mut w.l, at("war", T0), ANN, b, t.clone()).unwrap();
    assert_eq!(refused(w.s.sign_war(&mut w.l, at("late", T0 + 72 * HOUR), DAN, id("war"), &t)), Refusal::NotAllowed, "lapsed");
    let crate_at = |place| Holder::new(company_account(a), place);
    w.l.apply(TxId(61), &Entry::item(Holder::wallet(MINT), crate_at(Place::Ship(SHIP)), ItemId(9))).unwrap();
    assert_eq!(refused(w.s.sign_war(&mut w.l, at("1", T0), DAN, id("war"), &t)), Refusal::Busy, "a crate aboard");
    w.l.apply(TxId(62), &Entry::item(crate_at(Place::Ship(SHIP)), crate_at(yard()), ItemId(9))).unwrap();
    w.s.sign_war(&mut w.l, at("2", T0), DAN, id("war"), &t).unwrap();
}

#[test]
fn allies_keep_to_one_side_and_to_the_agreed_number() {
    let (_, mut w) = world();
    let war = war(&mut w, Goal::SinkCargo).unwrap();
    let (a, b, on) = (id("Grey Heron"), id("Long Night"), T0 + HOUR);
    for (n, (by, who)) in [(ANN, CAT), (DAN, CAT), (ANN, FAY), (ANN, GUS)].into_iter().enumerate() {
        w.s.ask_ally(&mut w.l, at(&format!("ask{n}"), T0), by, war, who).unwrap();
    }
    // Whoever goes home before the first shot is out of it, and frees the place.
    w.s.join_war(&mut w.l, at("g1", T0), GUS, war, a).unwrap();
    w.s.leave_war(&mut w.l, at("g2", T0), GUS, war).unwrap();
    w.s.leave_company(&mut w.l, at("e", T0), EVE).unwrap();
    assert!(!w.s.may_fight(GUS, DAN, on) && !w.s.may_fight(EVE, ANN, on));
    w.s.join_war(&mut w.l, at("1", T0), CAT, war, a).unwrap();
    assert_eq!(refused(w.s.join_war(&mut w.l, at("2", on), CAT, war, b)), Refusal::Busy, "both sides");
    assert_eq!(refused(w.s.join_war(&mut w.l, at("3", on), FAY, war, a)), Refusal::NoSpace);
    w.s.leave_war(&mut w.l, at("4", on), CAT, war).unwrap();
    assert_eq!(refused(w.s.leave_war(&mut w.l, at("5", on + HOUR), CAT, war)), Refusal::Gone, "the day does not start again");
    assert_eq!(refused(w.s.join_war(&mut w.l, at("6", on), CAT, war, b)), Refusal::Busy, "still a target");
    assert_eq!(refused(w.s.join_war(&mut w.l, at("7", on), FAY, war, a)), Refusal::NoSpace, "still counts");
    w.s.join_war(&mut w.l, at("8", on + DAY), FAY, war, a).unwrap();

    // No outsider gets in as a member, and someone sent away is a target like anyone who leaves.
    w.s.recruit(&mut w.l, at("9", on), ANN, GUS).unwrap();
    assert_eq!(refused(w.s.join_company(&mut w.l, at("10", on), GUS, a, true)), Refusal::Busy);
    w.s.dismiss(&mut w.l, at("11", on), ANN, BOB).unwrap();
    assert!(w.s.may_fight(DAN, BOB, on + DAY - 1) && !w.s.may_fight(DAN, BOB, on + DAY));
    // The end of the war ends that too.
    w.s.surrender(&mut w.l, at("12", on), ANN, war).unwrap();
    assert!(!w.s.may_fight(DAN, BOB, on + 1));
}

#[test]
fn a_station_counts_from_the_start_and_only_until_the_end() {
    for (taken, needs, winner) in [(60, 10, Some("Long Night")), (47 * HOUR, 2, None)] {
        let (_, mut w) = world();
        let war = war(&mut w, Goal::TakeStation { site: "wheel".into(), hours: needs }).unwrap();
        w.s.station_held(&mut w.l, at("1", T0 + taken), war, Some(id("Long Night"))).unwrap();
        w.s.take_notices();
        if winner.is_some() {
            // The notice itself does not count.
            w.s.update(&mut w.l, T0 + needs * HOUR + 1799).unwrap();
            assert!(w.s.war(war).is_some());
        }
        assert_eq!(refused(w.s.station_held(&mut w.l, at("2", T0 + 48 * HOUR), war, None)), Refusal::Gone);
        w.s.update(&mut w.l, T0 + 60 * HOUR).unwrap();
        assert!(w.s.take_notices().contains(&Notice::WarOver { war, winner: winner.map(id) }), "{taken}");
    }
}

#[test]
fn parties_and_crews_keep_their_size_and_tidy_up() {
    let (_, mut w) = world();
    // Twelve full parties and a pair make 50.
    let p = |i: u128| AccountId(6000 + i);
    for g in 0..14 {
        let size = if g == 12 { 2 } else { 4 };
        w.party(p(g * 4), &(1..size).map(|i| p(g * 4 + i)).collect::<Vec<_>>()).unwrap();
        if g > 0 {
            w.s.offer_link(&mut w.l, at(&format!("o{g}"), T0), p(0), p(g * 4)).unwrap();
            let done = w.s.accept_link(&mut w.l, at(&format!("a{g}"), T0), p(g * 4));
            assert_eq!(done.is_ok(), g < 13, "party {g}");
        }
    }
    assert_eq!(w.s.crew_of(p(5)).len(), 50);
    let pair = w.s.party_of(p(48)).unwrap().0;
    w.s.invite(&mut w.l, at("i", T0), p(48), CAT).unwrap();
    assert_eq!(refused(w.s.join(&mut w.l, at("j", T0), CAT, pair)), Refusal::NoSpace);

    // The head can let one go, and nobody else's head can.
    assert_eq!(refused(w.s.unlink(&mut w.l, at("u1", T0), p(4), Some(pair))), Refusal::Gone);
    w.s.unlink(&mut w.l, at("u2", T0), p(0), Some(pair)).unwrap();
    w.s.join(&mut w.l, at("j", T0), CAT, pair).unwrap();
    w.s.unlink(&mut w.l, at("u3", T0), p(4), None).unwrap();
    assert_eq!(w.s.crew_of(p(0)).len(), 44);

    // One person waits for an answer, but not for ever.
    w.party(ANN, &[BOB]).unwrap();
    let anns = w.s.party_of(ANN).unwrap().0;
    w.s.invite(&mut w.l, at("d", T0), ANN, DAN).unwrap();
    w.s.leave_party(&mut w.l, at("l1", T0), BOB).unwrap();
    w.s.update(&mut w.l, T0 + 119).unwrap();
    w.s.join(&mut w.l, at("dj", T0 + 119), DAN, anns).unwrap();
    w.s.invite(&mut w.l, at("e", T0), EVE, FAY).unwrap();
    w.s.update(&mut w.l, T0 + 120).unwrap();
    assert!(w.s.party_of(EVE).is_none() && w.s.party_of(ANN).is_some());
}

/// Everything above in one go, every request sent again after a crash.
fn story(w: &mut World) -> Done {
    w.party(CAT, &[FAY])?;
    war(w, Goal::SinkCargo)?;
    let (l, s) = (&mut w.l, &mut w.s);
    s.score_war(l, at("a", T0 + HOUR), id("war"), id("Grey Heron"), 5)?;
    s.update(l, T0 + 48 * HOUR)?;
    s.withdraw(l, at("out", T0 + 3 * DAY), ANN, BOB, 500)?;
    s.take_out(l, at("mine", T0 + 3 * DAY), ANN, SHIP, ANN)?;
    s.disband(l, at("end", T0 + 3 * DAY), ANN)?;
    w.lesson("n", CAT, FAY, T0, 30)?;
    w.s.rate(&mut w.l, at("rate", T0), FAY, CAT, 4)?;
    Ok(())
}

#[test]
fn a_crash_at_any_save_loses_and_copies_nothing() {
    let end = |w: &mut World| {
        let people = [ANN, BOB, CAT, DAN, EVE, FAY].map(|who| (w.l.credits(who), w.s.person(who).cloned()));
        (people, w.l.holder(SHIP).cloned(), w.l.credits(company_account(id("Long Night"))), w.s.party_of(CAT).map(|p| p.1.clone()), w.l.audit().unwrap())
    };
    let (disk, mut calm) = world();
    let opened = disk.commits();
    story(&mut calm).unwrap();
    let (want, saves) = (end(&mut calm), disk.commits() - opened);
    assert_eq!(calm.l.credits(ANN), 5000 + 7000 - 500);
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for restart in [true, false] {
            for n in 0..saves {
                let (disk, mut w) = world();
                disk.fail_after(n, fault);
                let _ = story(&mut w);
                disk.restart();
                if restart {
                    w = open(&disk).unwrap();
                }
                story(&mut w).unwrap_or_else(|e| panic!("{fault:?} at save {n}, restart {restart}: {e}"));
                assert_eq!(end(&mut w), want, "{fault:?} at save {n}, restart {restart}");
            }
        }
    }
}

// Friends

#[test]
fn friendship_needs_two_and_blocking_ends_it() {
    let (disk, mut w) = world();
    let World { l, s } = &mut w;
    s.named(l, at("name", T0), ANN, "Ann").unwrap();
    s.befriend(l, at("ask", T0), ANN, BOB).unwrap();
    assert!(!s.friends(ANN, BOB) && s.person(BOB).unwrap().asked_by.contains(&ANN));
    assert!(s.take_notices().contains(&Notice::Asked { to: BOB, by: ANN, what: Asking::Friend }));
    s.befriend(l, at("ask again", T0), ANN, BOB).unwrap();
    assert!(!s.take_notices().iter().any(|n| matches!(n, Notice::Asked { .. })), "asking twice does not nag");
    s.befriend(l, at("yes", T0), BOB, ANN).unwrap();
    assert!(s.friends(ANN, BOB) && s.friends(BOB, ANN));
    assert!(s.person(BOB).unwrap().asked_by.is_empty());
    assert_eq!(refused(s.befriend(l, at("already", T0), ANN, BOB)), Refusal::Invalid);

    let w = open(&disk).unwrap();
    assert!(w.s.friends(ANN, BOB) && w.s.person(ANN).unwrap().name == "Ann", "kept through a restart");
    let World { mut l, mut s } = w;
    s.invite(&mut l, at("party", T0), BOB, ANN).unwrap();
    s.block(&mut l, at("block", T0), ANN, BOB, true).unwrap();
    assert!(!s.friends(ANN, BOB) && !s.friends(BOB, ANN));
    assert_eq!(s.invites(ANN, T0).count(), 0);
    s.befriend(&mut l, at("blocked", T0), BOB, ANN).unwrap();
    assert!(s.person(ANN).unwrap().asked_by.is_empty(), "Ann is not asked, and Bob is not told why");
    s.block(&mut l, at("unblock", T0), ANN, BOB, false).unwrap();
    s.befriend(&mut l, at("sorry", T0), BOB, ANN).unwrap();
    s.unfriend(&mut l, at("no", T0), ANN, BOB).unwrap();
    assert!(s.person(ANN).unwrap().asked_by.is_empty());
    assert_eq!(refused(s.unfriend(&mut l, at("nothing", T0), ANN, BOB)), Refusal::Gone);
}

#[test]
fn a_ship_is_lent_to_the_party_only_and_ties_are_closest_first() {
    use tl_match::{Tie, Ties};
    let (_, mut w) = world();
    assert_eq!(w.s.tie(ANN, BOB), None);
    w.party(ANN, &[BOB]).unwrap();
    let World { l, s } = &mut w;
    assert!(s.may_fly(ANN, ANN, T0) && !s.may_fly(BOB, ANN, T0));
    s.lend(l, at("lend", T0), ANN, true).unwrap();
    assert!(s.may_fly(BOB, ANN, T0) && !s.may_fly(CAT, ANN, T0) && !s.may_fly(ANN, BOB, T0));
    assert_eq!(s.tie(BOB, ANN), Some(Tie::Group));
    s.leave_party(l, at("bye", T0), BOB).unwrap();
    assert!(!s.may_fly(BOB, ANN, T0));
    assert_eq!((s.tie(ANN, BOB), s.tie(BOB, ANN)), (Some(Tie::Contact), Some(Tie::Contact)));
    s.befriend(l, at("f1", T0), ANN, BOB).unwrap();
    s.befriend(l, at("f2", T0), BOB, ANN).unwrap();
    assert_eq!(s.tie(ANN, BOB), Some(Tie::Friend));
}

#[test]
fn an_invitation_can_be_refused() {
    let (_, mut w) = world();
    let World { l, s } = &mut w;
    s.invite(l, at("i", T0), ANN, BOB).unwrap();
    assert_eq!(s.invites(BOB, T0).map(|i| i.0).collect::<Vec<_>>(), [id("i")]);
    s.refuse_party(l, at("no", T0), BOB, id("i")).unwrap();
    assert!(s.party(id("i")).is_none(), "nobody left to wait for");
    assert_eq!(refused(s.join(l, at("late", T0), BOB, id("i"))), Refusal::Gone);
}

#[test]
fn a_ship_from_the_store_is_staked_won_and_taken_out() {
    let (_, mut w) = world();
    let (shelf, bank) = (Place::Store("ships".into()), company_account(id("Grey Heron")));
    w.company("Grey Heron", "GH", ANN, &[BOB]).unwrap();
    let b = w.company("Long Night", "LN", DAN, &[EVE]).unwrap();
    assert_eq!(refused(w.s.give_from_store(&mut w.l, at("0", T0), ANN, SHIP, "ships")), Refusal::Busy, "it is out");
    w.l.apply(TxId(60), &Entry::item(Holder::new(ANN, yard()), Holder::new(ANN, shelf.clone()), SHIP)).unwrap();
    assert_eq!(refused(w.s.give_from_store(&mut w.l, at("1", T0), BOB, SHIP, "ships")), Refusal::NotAllowed, "not his");
    w.s.give_from_store(&mut w.l, at("2", T0), ANN, SHIP, "ships").unwrap();
    assert_eq!(w.l.holder(SHIP), Some(&Holder::new(bank, shelf.clone())));
    assert_eq!(refused(w.s.take_to_store(&mut w.l, at("3", T0), BOB, SHIP, "ships")), Refusal::NotAllowed, "his rank");

    let t = terms(Goal::SinkCargo);
    w.s.offer_war(&mut w.l, at("war", T0), ANN, b, t.clone()).unwrap();
    w.s.sign_war(&mut w.l, at("sign", T0), DAN, id("war"), &t).unwrap();
    assert_eq!(refused(w.s.take_to_store(&mut w.l, at("4", T0), ANN, SHIP, "ships")), Refusal::Busy, "at stake");
    w.s.surrender(&mut w.l, at("up", T0 + HOUR), ANN, id("war")).unwrap();
    assert_eq!(w.l.holder(SHIP), Some(&Holder::new(company_account(b), shelf.clone())));
    w.s.take_to_store(&mut w.l, at("5", T0 + HOUR), DAN, SHIP, "ships").unwrap();
    assert_eq!(w.l.holder(SHIP), Some(&Holder::new(DAN, shelf)));
    w.l.audit().unwrap();
}

#[test]
fn time_when_nobody_looked_wins_no_station() {
    let (disk, mut w) = world();
    let war = war(&mut w, Goal::TakeStation { site: "wheel".into(), hours: 2 }).unwrap();
    let (b, t) = (id("Long Night"), T0 + HOUR);
    w.s.station_held(&mut w.l, at("1", t), war, Some(b)).unwrap();
    w.s.station_seen(&mut w.l, at("2", t + 600), war, 0).unwrap();
    // The server was down for five hours.
    let mut w = open(&disk).unwrap();
    let back = t + 600 + 5 * HOUR;
    w.s.update(&mut w.l, back).unwrap();
    assert!(w.s.war(war).is_some());
    w.s.station_seen(&mut w.l, at("3", back), war, 5 * HOUR).unwrap();
    w.s.station_seen(&mut w.l, at("4", back + 2 * HOUR - 601), war, 0).unwrap();
    w.s.update(&mut w.l, back + 2 * HOUR - 601).unwrap();
    assert!(w.s.war(war).is_some(), "ten minutes from before, and not yet two hours");
    w.s.station_seen(&mut w.l, at("5", back + 2 * HOUR - 600), war, 0).unwrap();
    w.s.update(&mut w.l, back + 2 * HOUR - 600).unwrap();
    assert!(w.s.take_notices().contains(&Notice::WarOver { war, winner: Some(b) }));
}

#[test]
fn what_the_other_side_has_and_whom_they_blocked_is_not_told() {
    let (_, mut w) = world();
    w.company("Grey Heron", "GH", ANN, &[]).unwrap();
    let b = w.company("Long Night", "LN", DAN, &[]).unwrap();
    let rich = |mine: i64, theirs: i64| Terms { stakes: [Stake { credits: mine, items: vec![] }, Stake { credits: theirs, items: vec![] }], ..terms(Goal::SinkCargo) };
    w.s.offer_war(&mut w.l, at("war", T0), ANN, b, rich(9_000, 1)).unwrap();
    assert_eq!(refused(w.s.sign_war(&mut w.l, at("1", T0), DAN, id("war"), &rich(9_000, 1))), Refusal::Gone);
    w.s.change_terms(&mut w.l, at("2", T0), DAN, id("war"), rich(1, 1)).unwrap();
    w.s.sign_war(&mut w.l, at("3", T0), ANN, id("war"), &rich(1, 1)).unwrap();
    w.s.block(&mut w.l, at("4", T0), CAT, ANN, true).unwrap();
    w.s.take_notices();
    w.s.ask_ally(&mut w.l, at("5", T0), ANN, id("war"), CAT).unwrap();
    assert!(!w.s.take_notices().iter().any(|n| matches!(n, Notice::Asked { .. })));
    w.s.leave_war(&mut w.l, at("5b", T0), CAT, id("war")).unwrap();
    // And whoever is asked can say no.
    w.s.ask_ally(&mut w.l, at("6", T0), ANN, id("war"), FAY).unwrap();
    w.s.leave_war(&mut w.l, at("7", T0), FAY, id("war")).unwrap();
    assert!(w.s.war(id("war")).unwrap().sides[0].asked.is_empty());
}
