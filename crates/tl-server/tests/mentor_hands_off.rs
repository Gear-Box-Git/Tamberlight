//! SOC-005: every road by which something could pass from a student to their mentor, during a lesson
//! and for the week after. Ann teaches. Bob, and in the fights Cat, are her students.
//!
//! Tested elsewhere: paying money (`social.rs`), searching a student's pack (`social.rs`), a student
//! paying for the mentor's fuel and repairs (`social.rs`), war stakes (`tl-social/tests/social.rs`).

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_combat::{encode, Ask};
use tl_core::{deal::*, make::*, msg::*, ship::PilotInput, social::*, AccountId, EntityId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, Entry, Holder, Ledger, MemoryStorage, RecordChange, MINT};
use tl_server::{
    game::{Game, Start, PILOT},
    preview::Preview,
};
use tl_systems::Status;
use tl_world::{body, World};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const CAT: AccountId = AccountId(1002);
const DAY: u64 = 86_400;
const START: u64 = 1_000;
type G = Game<MemoryStorage>;

fn data() -> &'static Path {
    Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))
}
fn specs() -> HashMap<String, ShipSpec> {
    let files = std::fs::read_dir(data().join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect()
}
fn open(disk: &MemoryStorage, previews: &[Preview]) -> G {
    let mut g = Game::open(disk.clone(), Content::load(data()).unwrap(), specs(), START).unwrap();
    g.start = Start::Seat;
    g.social = Some(tl_social::Rules::load(data()).unwrap());
    g.market = Some(tl_market::MarketSpec::standard());
    g.turn_on(Preview::Social).unwrap();
    previews.iter().for_each(|p| g.turn_on(*p).unwrap());
    g
}

/// A disk on which `mentor` has finished enough jobs to teach, and has money.
fn with_a_mentor(mentor: AccountId, name: &str) -> MemoryStorage {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, &[]);
    g.join(mentor, name).unwrap();
    g.give(TxId(77), &Entry::credits(Holder::wallet(MINT), Holder::wallet(mentor), 20_000));
    g.save();
    drop(g);
    let mut l = Ledger::open(disk.clone()).unwrap();
    let kind = tl_jobs::KIND_PLAYER;
    let (key, was) = l.records(kind).unwrap().into_iter().next().unwrap();
    let mut player: serde_json::Value = serde_json::from_slice(&was).unwrap();
    player["done"] = serde_json::json!({ "courier_cake_for_pim": tl_jobs::SETTLED_AFTER_JOBS });
    l.commit(Batch { tx: TxId(78), entries: vec![], records: vec![RecordChange::put(kind, key, serde_json::to_vec(&player).unwrap())] }).unwrap();
    disk
}

fn run(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::None);
    }
}
fn ask(g: &mut G, who: AccountId, a: Action) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), a)
}
fn deal(g: &mut G, who: AccountId, a: DealAsk) -> Result<(), Refusal> {
    ask(g, who, Action::Deal(a))
}
fn social(g: &mut G, who: AccountId, a: SocialAsk) -> Result<(), Refusal> {
    let done = ask(g, who, Action::Social(a));
    run(g, 2);
    done
}
fn money(g: &G, who: AccountId) -> i64 {
    g.jobs().ledger().credits(who)
}
fn owner(g: &G, item: ItemId) -> AccountId {
    g.jobs().ledger().holder(item).unwrap().owner
}
fn body_of(g: &mut G, who: AccountId, name: &str) -> EntityId {
    g.join(who, name).unwrap()
}
fn ship_of(g: &G, who: AccountId) -> (ItemId, EntityId) {
    let item = g.jobs().player(who).unwrap().first_ship;
    (item, g.ship(item).unwrap().0)
}
fn in_ship(g: &mut G, who: AccountId, ship: EntityId, pos: DVec3) {
    g.move_person(who, Pose { frame: FrameId::Interior(ship), pos, rot: DQuat::IDENTITY });
}
/// The mentor sits down beside the student in the student's ship.
fn sit_beside(g: &mut G, mentor: AccountId, student: AccountId) {
    let ship = ship_of(g, student).1;
    let cabin = tl_sim::cabin::cabin("tern").unwrap();
    let seat = cabin.seats.iter().find(|s| s.name != PILOT).unwrap();
    ask(g, mentor, Action::LeaveSeat).ok();
    in_ship(g, mentor, ship, seat.pos);
    ask(g, mentor, Action::Interact { target: ship, point: seat.name.clone() }).unwrap();
}
/// A lesson from now on, between two who are already in the world.
fn teach(g: &mut G, mentor: AccountId, student: AccountId) {
    social(g, student, SocialAsk::AskMentor(true)).unwrap();
    social(g, mentor, SocialAsk::Teach(true)).unwrap();
    sit_beside(g, mentor, student);
    run(g, 60);
    assert!(!g.friends().unwrap().may_take(mentor, student, START), "the lesson has begun");
}
/// By the freight lift of Corrin's first hangar.
fn hangar(aside: f64) -> Pose {
    tl_sim::scene()[0].out(DVec3::new(18.0 + aside, 0.0, 3.0), DQuat::IDENTITY)
}
fn stand(g: &mut G, who: AccountId, at: Pose) {
    ask(g, who, Action::LeaveSeat).ok();
    g.move_person(who, at);
    run(g, 1);
}

struct Three {
    g: G,
    ids: [EntityId; 3],
}
/// Ann, Bob and Cat by the same freight lift. Bob and Cat are new, and may trade.
fn three(previews: &[Preview]) -> Three {
    let disk = with_a_mentor(ANN, "Ann");
    let mut g = open(&disk, previews);
    let ids = [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat")].map(|(who, name)| body_of(&mut g, who, name));
    run(&mut g, 10);
    [BOB, CAT].into_iter().for_each(|w| g.vouch(w));
    Three { g, ids }
}
/// Bob has had a lesson from Ann, and both stand by the lift again.
fn taught(previews: &[Preview]) -> Three {
    let mut t = three(previews);
    teach(&mut t.g, ANN, BOB);
    by_the_lift(&mut t.g);
    t
}
fn by_the_lift(g: &mut G) {
    for (i, who) in [ANN, BOB, CAT].into_iter().enumerate() {
        stand(g, who, hangar(i as f64));
    }
}
/// Runs `check` during the lesson, after it, and on the last day of the week after. Then `free` past it.
fn through_the_week(t: &mut Three, mut check: impl FnMut(&mut Three, &str), free: impl FnOnce(&mut Three)) {
    check(t, "during the lesson");
    social(&mut t.g, BOB, SocialAsk::EndLesson).unwrap();
    assert!(t.g.friends().unwrap().lesson_with(BOB).is_none());
    check(t, "just after");
    t.g.set_now(START + 7 * DAY - 60);
    run(&mut t.g, 1);
    check(t, "on the last day of the week");
    t.g.set_now(START + 8 * DAY);
    run(&mut t.g, 1);
    free(t);
}
fn buy(g: &mut G, who: AccountId, good: &str, aboard: bool) -> ItemId {
    let tx = TxId(rand::random());
    g.request(who, tx, Action::Deal(DealAsk::Buy { good: good.into(), crates: 1, at_most: 1_000_000, aboard })).unwrap();
    tl_jobs::bought_id(tx, 0)
}
fn news(g: &mut G, who: AccountId) -> Vec<DealNews> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == who);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Deal(n)) = m { Some(n) } else { None }).collect()
}

#[test]
fn a_mentor_gets_nothing_across_the_trade_table() {
    let mut t = taught(&[Preview::Trade]);
    let tea = buy(&mut t.g, BOB, "tea_and_coffee", false);
    let table = |t: &mut Three| {
        deal(&mut t.g, ANN, DealAsk::EndSwap).unwrap();
        by_the_lift(&mut t.g);
        deal(&mut t.g, ANN, DealAsk::Swap { with: t.ids[1] }).unwrap();
        deal(&mut t.g, BOB, DealAsk::Swap { with: t.ids[0] }).unwrap();
    };
    through_the_week(
        &mut t,
        |t, when| {
            table(t);
            assert_eq!(deal(&mut t.g, BOB, DealAsk::Offer { credits: 10, items: vec![] }), Err(Refusal::NotAllowed), "{when}");
            assert_eq!(deal(&mut t.g, BOB, DealAsk::Offer { credits: 0, items: vec![tea] }), Err(Refusal::NotAllowed), "{when}");
            assert_eq!(deal(&mut t.g, ANN, DealAsk::Offer { credits: 10, items: vec![] }), Ok(()), "{when}: a mentor may give");
        },
        |t| {
            table(t);
            deal(&mut t.g, BOB, DealAsk::Offer { credits: 10, items: vec![tea] }).unwrap();
        },
    );
    assert_eq!(owner(&t.g, tea), BOB);
}

/// The lesson begins while something already lies on the table: the agreement is refused.
#[test]
fn a_lesson_begun_over_a_laid_table_stops_the_swap() {
    let mut t = three(&[Preview::Trade]);
    let ship = ship_of(&t.g, BOB).1;
    let cabin = tl_sim::cabin::cabin("tern").unwrap();
    let seat = cabin.seats.iter().find(|s| s.name != PILOT).unwrap();
    for (who, off) in [(ANN, 0.0), (BOB, 0.8)] {
        ask(&mut t.g, who, Action::LeaveSeat).ok();
        in_ship(&mut t.g, who, ship, seat.pos + DVec3::Z * off);
    }
    run(&mut t.g, 1);
    deal(&mut t.g, ANN, DealAsk::Swap { with: t.ids[1] }).unwrap();
    t.g.take_out();
    deal(&mut t.g, BOB, DealAsk::Swap { with: t.ids[0] }).unwrap();
    deal(&mut t.g, BOB, DealAsk::Offer { credits: 10, items: vec![] }).unwrap();
    let rev = news(&mut t.g, BOB).into_iter().rev().find_map(|n| if let DealNews::Swap(v) = n { Some(v.rev) } else { None }).expect("a table");
    social(&mut t.g, BOB, SocialAsk::AskMentor(true)).unwrap();
    social(&mut t.g, ANN, SocialAsk::Teach(true)).unwrap();
    ask(&mut t.g, ANN, Action::Interact { target: ship, point: seat.name.clone() }).unwrap();
    run(&mut t.g, 60);
    let before = [money(&t.g, ANN), money(&t.g, BOB)];
    assert_eq!(deal(&mut t.g, ANN, DealAsk::Agree { rev }), Err(Refusal::NotAllowed));
    assert_eq!(deal(&mut t.g, BOB, DealAsk::Agree { rev }), Err(Refusal::NotAllowed));
    assert_eq!([money(&t.g, ANN), money(&t.g, BOB)], before);
}

#[test]
fn a_mentor_does_not_buy_from_a_students_stall_nor_the_student_from_theirs() {
    let mut t = taught(&[Preview::Trade]);
    let bobs = buy(&mut t.g, BOB, "tea_and_coffee", false);
    let anns = buy(&mut t.g, ANN, "tea_and_coffee", false);
    deal(&mut t.g, BOB, DealAsk::List { item: bobs, price: 70 }).unwrap();
    deal(&mut t.g, ANN, DealAsk::List { item: anns, price: 70 }).unwrap();
    let id = |g: &G, item| g.jobs().listings().find(|l| l.1.item == item).unwrap().0;
    let (hers, his) = (id(&t.g, anns), id(&t.g, bobs));
    through_the_week(
        &mut t,
        |t, when| {
            assert_eq!(deal(&mut t.g, ANN, DealAsk::BuyListed { id: his }), Err(Refusal::NotAllowed), "{when}");
            assert_eq!(deal(&mut t.g, BOB, DealAsk::BuyListed { id: hers }), Err(Refusal::NotAllowed), "{when}");
        },
        |t| deal(&mut t.g, ANN, DealAsk::BuyListed { id: his }).unwrap(),
    );
    assert_eq!((owner(&t.g, bobs), owner(&t.g, anns)), (ANN, ANN));
}

#[test]
fn a_standing_order_passes_nothing_between_the_two() {
    let mut t = taught(&[Preview::Trade]);
    let bobs = buy(&mut t.g, BOB, "tea_and_coffee", false);
    let anns = buy(&mut t.g, ANN, "tea_and_coffee", false);
    let want = |g: &mut G, who| {
        deal(g, who, DealAsk::Order { good: "tea_and_coffee_tonne".into(), price: 70, crates: 1, hours: 24 * 20 }).unwrap();
        g.jobs().orders().find(|o| o.1.buyer == who).unwrap().0
    };
    let (hers, his) = (want(&mut t.g, ANN), want(&mut t.g, BOB));
    through_the_week(
        &mut t,
        |t, when| {
            // The goods of the student would go to the mentor.
            assert_eq!(deal(&mut t.g, BOB, DealAsk::Fill { id: hers, item: bobs }), Err(Refusal::NotAllowed), "{when}");
            // The money of the student would go to the mentor.
            assert_eq!(deal(&mut t.g, ANN, DealAsk::Fill { id: his, item: anns }), Err(Refusal::NotAllowed), "{when}");
        },
        |t| deal(&mut t.g, BOB, DealAsk::Fill { id: hers, item: bobs }).unwrap(),
    );
    assert_eq!(owner(&t.g, bobs), ANN);
}

fn guard_wanted() -> ContractForm {
    let none = String::new;
    ContractForm { kind: "contract_guard".into(), about: none(), count: 3, from: none(), to: none(), crates: vec![], flat: 300, share_bp: 0, least_share: 0, costs: 0, bond: 0, hours: 24 * 20 }
}

#[test]
fn neither_signs_a_contract_of_the_other() {
    let mut t = taught(&[Preview::Trade]);
    deal(&mut t.g, ANN, DealAsk::Post(guard_wanted())).unwrap();
    deal(&mut t.g, BOB, DealAsk::Post(guard_wanted())).unwrap();
    let id = |g: &G, who| g.jobs().postings().find(|p| p.1.poster == who).unwrap().0;
    let (hers, his) = (id(&t.g, ANN), id(&t.g, BOB));
    through_the_week(
        &mut t,
        |t, when| {
            assert_eq!(deal(&mut t.g, ANN, DealAsk::Sign { id: his }), Err(Refusal::NotAllowed), "{when}");
            assert_eq!(deal(&mut t.g, BOB, DealAsk::Sign { id: hers }), Err(Refusal::NotAllowed), "{when}");
        },
        |t| deal(&mut t.g, ANN, DealAsk::Sign { id: his }).unwrap(),
    );
}

#[test]
fn a_mentor_cannot_touch_a_students_crates_loose_or_aboard() {
    let mut t = taught(&[Preview::Trade]);
    let loose = buy(&mut t.g, BOB, "suit_cloth", false);
    let stowed = buy(&mut t.g, BOB, "tea_and_coffee", true);
    let ship = ship_of(&t.g, BOB).0;
    let on_the_quay = |g: &G| g.crates().crates().find(|c| c.1.item == loose).map(|(id, c)| (id, c.pose)).unwrap();
    through_the_week(
        &mut t,
        |t, when| {
            let (id, at) = on_the_quay(&t.g);
            stand(&mut t.g, ANN, Pose { pos: at.pos + DVec3::Z * 0.9, ..at });
            assert_eq!(ask(&mut t.g, ANN, Action::PickUp { item: id }), Err(Refusal::NotAllowed), "{when}");
            stand(&mut t.g, ANN, hangar(0.0));
            for item in [loose, stowed] {
                assert!(deal(&mut t.g, ANN, DealAsk::Sell { items: vec![item], at_least: 0 }).is_err(), "{when}");
                assert!(deal(&mut t.g, ANN, DealAsk::List { item, price: 5 }).is_err(), "{when}");
                assert!(deal(&mut t.g, ANN, DealAsk::Shift { items: vec![item], aboard: false }).is_err() || owner(&t.g, item) == BOB, "{when}");
                assert_eq!(owner(&t.g, item), BOB, "{when}");
            }
            assert_eq!(t.g.jobs().ledger().holder(stowed).unwrap().place, tl_ledger::Place::Ship(ship), "{when}");
        },
        |t| {
            // Even after the week, they are Bob's.
            let (id, at) = on_the_quay(&t.g);
            stand(&mut t.g, ANN, Pose { pos: at.pos + DVec3::Z * 0.9, ..at });
            assert_eq!(ask(&mut t.g, ANN, Action::PickUp { item: id }), Err(Refusal::NotAllowed));
            stand(&mut t.g, BOB, Pose { pos: at.pos - DVec3::Z * 0.9, ..at });
            ask(&mut t.g, BOB, Action::PickUp { item: id }).expect("the owner can");
        },
    );
}

#[test]
fn a_mentor_takes_no_part_of_a_students_job_pay() {
    let mut t = taught(&[]);
    for (who, guest, name) in [(BOB, ANN, "Ann"), (BOB, CAT, "Cat")] {
        social(&mut t.g, who, SocialAsk::Invite(Whom::Named(name.into()))).unwrap();
        let party = t.g.friends().unwrap().parties().next().unwrap().0;
        social(&mut t.g, guest, SocialAsk::AnswerParty { party, yes: true }).unwrap();
    }
    t.g.offer_all_work(true);
    let sign = |g: &mut G, def: &str| {
        let offer = g.jobs().offers(BOB).into_iter().find(|o| o.def == def).unwrap().id;
        ask(g, BOB, Action::AcceptJob { offer }).unwrap();
        let mut crew: Vec<_> = g.jobs().job(offer).unwrap().crew.iter().map(|m| m.who).collect();
        ask(g, BOB, Action::AbandonJob { job: offer }).unwrap();
        crew.sort();
        crew
    };
    through_the_week(
        &mut t,
        |t, when| assert_eq!(sign(&mut t.g, "courier_cake_for_pim"), [BOB, CAT], "{when}"),
        |t| assert_eq!(sign(&mut t.g, "courier_cake_for_pim"), [ANN, BOB, CAT]),
    );
}

fn found(g: &mut G) {
    social(g, ANN, SocialAsk::Found { name: "Lamp & Line".into(), tag: "LAMP".into() }).unwrap();
}
fn join_company(g: &mut G, who: AccountId, name: &str) -> Result<(), Refusal> {
    social(g, ANN, SocialAsk::Recruit(Whom::Named(name.into()))).unwrap();
    let company = g.friends().unwrap().company_of(ANN).unwrap().0;
    social(g, who, SocialAsk::AnswerCompany { company, yes: true })
}

#[test]
fn a_student_cannot_join_the_company_their_mentor_is_in() {
    let mut t = taught(&[]);
    found(&mut t.g);
    through_the_week(
        &mut t,
        |t, when| assert_eq!(join_company(&mut t.g, BOB, "Bob"), Err(Refusal::NotAllowed), "{when}"),
        |t| join_company(&mut t.g, BOB, "Bob").unwrap(),
    );
}

/// The money went in before there was any lesson, and must not come out to the mentor during one.
#[test]
fn a_companys_bank_does_not_carry_a_students_money_to_their_mentor() {
    let mut t = three(&[]);
    found(&mut t.g);
    join_company(&mut t.g, BOB, "Bob").unwrap();
    join_company(&mut t.g, CAT, "Cat").unwrap();
    social(&mut t.g, BOB, SocialAsk::PayIn(100)).unwrap();
    teach(&mut t.g, ANN, BOB);
    by_the_lift(&mut t.g);
    let (ann, cat) = (member(&t.g, ANN), member(&t.g, CAT));
    through_the_week(
        &mut t,
        |t, when| {
            run(&mut t.g, 61 * 30);
            let had = money(&t.g, ANN);
            assert_eq!(social(&mut t.g, BOB, SocialAsk::PayIn(10)), Err(Refusal::NotAllowed), "{when}");
            assert_eq!(social(&mut t.g, ANN, SocialAsk::PayOut { to: ann, amount: 100 }), Err(Refusal::NotAllowed), "{when}");
            assert_eq!(social(&mut t.g, ANN, SocialAsk::PayOut { to: cat, amount: 100 }), Err(Refusal::NotAllowed), "{when}: nor by way of another");
            assert_eq!(social(&mut t.g, ANN, SocialAsk::Disband), Err(Refusal::NotAllowed), "{when}");
            assert_eq!(money(&t.g, ANN), had, "{when}");
        },
        |t| {
            run(&mut t.g, 61 * 30);
            social(&mut t.g, ANN, SocialAsk::PayOut { to: ann, amount: 100 }).unwrap();
        },
    );
}

/// Members are named on the company's card by [`Who`].
fn member(g: &G, who: AccountId) -> Who {
    g.circles().unwrap().who(who)
}

#[test]
fn a_mentor_does_not_borrow_a_students_ship() {
    let mut t = taught(&[]);
    social(&mut t.g, BOB, SocialAsk::Invite(Whom::Named("Ann".into()))).unwrap();
    let party = t.g.friends().unwrap().parties().next().unwrap().0;
    social(&mut t.g, ANN, SocialAsk::AnswerParty { party, yes: true }).unwrap();
    social(&mut t.g, BOB, SocialAsk::Lend(true)).unwrap();
    let sit = |t: &mut Three| {
        let ship = ship_of(&t.g, BOB).1;
        let seat = tl_sim::cabin::cabin("tern").unwrap().seat(PILOT).unwrap().pos;
        ask(&mut t.g, BOB, Action::LeaveSeat).ok();
        ask(&mut t.g, ANN, Action::LeaveSeat).ok();
        stand(&mut t.g, BOB, hangar(1.0));
        in_ship(&mut t.g, ANN, ship, seat);
        ask(&mut t.g, ANN, Action::Interact { target: ship, point: PILOT.into() })
    };
    through_the_week(&mut t, |t, when| assert_eq!(sit(t), Err(Refusal::NotAllowed), "{when}"), |t| sit(t).unwrap());
}

/// Bob opens his ground to Ann before the lesson. From then she cannot use what is there.
#[test]
fn a_mentor_cannot_use_the_stores_of_a_students_base() {
    let mut t = three(&[Preview::Bases, Preview::Craft]);
    t.g.give(TxId(5), &Entry::credits(Holder::wallet(MINT), Holder::wallet(BOB), 100_000));
    let spot = oru();
    let beside = |aside: f64| {
        let up = spot.normalize();
        Pose { frame: FrameId::Body(body::ORU), pos: spot + DVec3::Y.cross(up).normalize() * aside, rot: DQuat::from_rotation_arc(DVec3::Y, up) }
    };
    let make = |g: &mut G, who, a: MakeAsk| ask(g, who, Action::Make(a));
    stand(&mut t.g, BOB, beside(0.0));
    stand(&mut t.g, ANN, beside(2.0));
    stand(&mut t.g, CAT, beside(-2.0));
    make(&mut t.g, BOB, MakeAsk::Claim { name: "Dust & Tea".into(), heading: 0.0, company: false }).unwrap();
    let [ann, _, cat] = t.ids;
    for who in [ann, cat] {
        make(&mut t.g, BOB, MakeAsk::Admit { who, role: GuestRole::Keeper }).unwrap();
    }
    by_the_lift(&mut t.g);
    let ship = ship_of(&t.g, BOB).1;
    in_ship(&mut t.g, BOB, ship, tl_sim::cabin::cabin("tern").unwrap().seat(PILOT).unwrap().pos);
    teach(&mut t.g, ANN, BOB);
    stand(&mut t.g, BOB, beside(0.0));
    // Looking is allowed. Using is not.
    let uses = || [
        MakeAsk::Pack { crate_of: "copper_wire".into(), aboard: false },
        MakeAsk::Bring { items: vec![ItemId(1)] },
        MakeAsk::Unrack { item: ItemId(1) },
        MakeAsk::Refine { process: "anything".into(), batches: 1 },
    ];
    let check = |t: &mut Three, when: &str| {
        stand(&mut t.g, ANN, beside(2.0));
        stand(&mut t.g, CAT, beside(-2.0));
        for a in uses() {
            assert_eq!(make(&mut t.g, ANN, a.clone()), Err(Refusal::NotAllowed), "{when}: {a:?}");
        }
        assert_eq!(make(&mut t.g, CAT, MakeAsk::Bench), Ok(()), "{when}: another guest can");
    };
    check(&mut t, "during the lesson");
    social(&mut t.g, BOB, SocialAsk::EndLesson).unwrap();
    check(&mut t, "just after");
    t.g.set_now(START + 7 * DAY - 60);
    check(&mut t, "on the last day of the week");
    t.g.set_now(START + 8 * DAY);
    stand(&mut t.g, ANN, beside(2.0));
    assert_eq!(make(&mut t.g, ANN, MakeAsk::Bench), Ok(()));
}

/// A flat, open place on Oru, far from any port, in the moon's own frame.
fn oru() -> DVec3 {
    use tl_bases::{Spot, Survey};
    let world = World::tamber();
    let r = tl_bases::Rules::standard();
    let s = Survey { world: &world, belt: None };
    let spots = (0..60).map(|k| Spot::Moon { body: body::ORU, lat: -50.0 + f64::from(k % 10) * 10.0, lon: f64::from(k / 10) * 57.0 + 3.0, heading: 0.0 });
    let steep = |spot: &Spot| s.depths(spot, s.level(spot, r.base.plot_cells).unwrap(), (0, 0), r.base.plot_cells).unwrap().into_iter().fold(0.0, f64::max);
    let open = spots.filter(|p| s.to_places(p) > r.base.from_places);
    let best = open.map(|p| (steep(&p), p)).min_by(|a, b| a.0.total_cmp(&b.0)).unwrap().1;
    Survey::place(&best, s.level(&best, r.base.plot_cells).unwrap(), DVec3::ZERO)
}

#[test]
fn a_mentor_earns_the_bigger_look_when_the_student_is_still_playing_after_a_month() {
    let mut t = three(&[]);
    teach(&mut t.g, ANN, BOB);
    let mut now = START;
    // Twenty minutes side by side.
    for _ in 0..125 {
        now += 10;
        t.g.set_now(now);
        run(&mut t.g, 30);
    }
    social(&mut t.g, BOB, SocialAsk::EndLesson).unwrap();
    let stayed = |g: &G| g.friends().unwrap().person(ANN).unwrap().looks.contains("patch_still_flying");
    for day in [3, 8, 15, 22, 29, 31, 33] {
        assert!(!stayed(&t.g), "before day {day}");
        t.g.set_now(START + day * DAY);
        run(&mut t.g, 31);
        t.g.set_now(START + day * DAY + 3_600);
        run(&mut t.g, 31);
        if stayed(&t.g) {
            assert!(day >= 30, "day {day}");
            return;
        }
    }
    panic!("never thanked: {:?}", t.g.friends().unwrap().person(BOB));
}

// Fights. Here Ann is the student, at the controls of her own ship, and Bob teaches in the other seat.

/// Empty space, far from any port.
const EMPTY: DVec3 = DVec3::new(1.0e8, 2.0e7, 5.0e7);

struct Fight {
    g: G,
    goal: Option<(EntityId, DVec3)>,
}
impl Fight {
    fn new() -> Self {
        let disk = with_a_mentor(BOB, "Bob");
        let mut g = open(&disk, &[Preview::Combat]);
        g.join(ANN, "Ann").unwrap();
        g.join(BOB, "Bob").unwrap();
        g.vouch(ANN);
        let mut p = Self { g, goal: None };
        p.run(10);
        teach(&mut p.g, BOB, ANN);
        let pose = Pose { frame: FrameId::System, pos: EMPTY, rot: DQuat::from_rotation_y(0.7) };
        p.fly_to(pose);
        p.run(5);
        p
    }
    fn ship(&self) -> EntityId {
        ship_of(&self.g, ANN).1
    }
    fn fly_to(&mut self, pose: Pose) {
        let item = ship_of(&self.g, ANN).0;
        let s = self.g.ship_mut(item).unwrap();
        (s.pose, s.vel) = (pose, Velocity::default());
    }
    fn run(&mut self, ticks: u32) {
        for _ in 0..ticks {
            let mut feet = FootInput { dampeners: true, ..Default::default() };
            if let Some((id, to)) = self.goal {
                if let Some(me) = self.g.where_is(BOB).filter(|m| m.frame == FrameId::Interior(id)) {
                    feet.move_dir = (me.rot.inverse() * (to - me.pos)).clamp_length_max(1.0);
                }
            }
            self.g.step(|who, _| if who == ANN { Control::Pilot(PilotInput::default()) } else { Control::Foot(feet) });
        }
    }
    fn pose(&mut self, id: EntityId) -> Pose {
        self.g.ships_mut().find(|s| s.0 == id).unwrap().1.pose
    }
    fn combat(&mut self, who: AccountId, ask_: Ask) -> Result<(), Refusal> {
        ask(&mut self.g, who, Action::Combat(encode(&ask_)))
    }
    /// A raider near Ann's ship, shot to a standstill by it.
    fn beaten(&mut self, kind: &str) -> EntityId {
        let me = self.pose(self.ship());
        let mut n = 900_000;
        let at = Pose { pos: me.pos + DVec3::new(45.0, 12.0, -30.0), rot: DQuat::from_euler(glam::EulerRot::XYZ, 0.4, 2.0, -0.8), ..me };
        let id = self.g.combat_mut().unwrap().raider(&World::tamber(), kind, &at, Velocity::default(), &mut || { n += 1; EntityId(n) }).unwrap();
        self.run(2);
        let mine = self.ship();
        for _ in 0..200 {
            let c = self.g.combat_mut().unwrap();
            let (s, spec) = c.systems(id).unwrap();
            if s.status(spec) == Status::Disabled {
                break;
            }
            c.harm(mine, id, 60.0);
        }
        self.run(30 * 13);
        id
    }
}

#[test]
fn a_mentor_takes_no_part_of_the_bounty_a_students_ship_earns() {
    let mut p = Fight::new();
    let (ann, bob) = (money(&p.g, ANN), money(&p.g, BOB));
    p.beaten("scrap");
    assert!(money(&p.g, ANN) > ann, "the student is paid");
    assert_eq!(money(&p.g, BOB), bob, "the mentor is not");
}

#[test]
fn a_mentor_takes_no_part_of_the_prize_a_students_ship_brings_in() {
    let mut p = Fight::new();
    let id = p.beaten("scrap");
    p.combat(ANN, Ask::Target(Some(id))).unwrap();
    p.combat(ANN, Ask::Clamp).unwrap();
    p.run(30 * 12);
    let model = p.g.combat_mut().unwrap().introduce(id).map(|t| match t { tl_combat::Tell::Contact(c) => c.model, _ => panic!() }).unwrap();
    let cabin = tl_sim::cabin::cabin(&model).unwrap();
    let seat = cabin.seat(PILOT).unwrap().pos;
    // The mentor goes over and takes her controls. Her crew give up after a second.
    ask(&mut p.g, BOB, Action::LeaveSeat).ok();
    in_ship(&mut p.g, BOB, id, seat);
    p.run(31);
    in_ship(&mut p.g, BOB, id, seat);
    ask(&mut p.g, BOB, Action::Interact { target: id, point: PILOT.into() }).unwrap();
    p.run(40);
    let (ann, bob) = (money(&p.g, ANN), money(&p.g, BOB));
    p.fly_to(Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 900.0, 5_000.0), rot: DQuat::IDENTITY });
    let mine = p.pose(p.ship());
    p.g.ships_mut().find(|s| s.0 == id).unwrap().1.pose = mine;
    p.run(90);
    assert!(money(&p.g, ANN) > ann, "the student is paid");
    assert_eq!(money(&p.g, BOB), bob, "the mentor is not");
}
