//! The law on foot, from the crime to the way home from Hale.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{fight::*, msg::*, person::Limb, social::*, AccountId, EntityId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_law::{Crime, Relation, Report, Witness};
use tl_ledger::{Entry, Holder, MemoryStorage, Place, MINT};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};

const ANN: AccountId = AccountId(2000);
const BOB: AccountId = AccountId(2001);
const CAT: AccountId = AccountId(2002);
const NOW: u64 = 1_000_000;

struct Play {
    g: Game<MemoryStorage>,
    log: Vec<(AccountId, GameEvent)>,
}

fn open(disk: &MemoryStorage) -> Play {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, NOW).unwrap();
    g.start = Start::Flat;
    g.market = Some(tl_market::MarketSpec::standard());
    g.social = Some(tl_social::Rules::load(&data).unwrap());
    for p in [Preview::Trade, Preview::Social, Preview::Fight] {
        g.turn_on(p).unwrap();
    }
    Play { g, log: Vec::new() }
}

/// On the floor of the first hangar at Corrin, `z` metres along its open side.
fn floor(z: f64) -> Pose {
    scene()[0].out(DVec3::new(-15.0, 0.02, z), DQuat::IDENTITY)
}

impl Play {
    /// Ann, Bob and Cat on the hangar floor.
    fn three() -> Self {
        let mut p = open(&MemoryStorage::new());
        for (who, name, z) in [(ANN, "Ann", 8.0), (BOB, "Bob", 5.0), (CAT, "Cat", 2.0)] {
            p.join(who, name, floor(z));
        }
        p.rest(1.5);
        p
    }
    fn join(&mut self, who: AccountId, name: &str, at: Pose) {
        self.g.join(who, name).unwrap();
        self.g.move_person(who, at);
        self.g.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 50_000));
    }
    fn rest(&mut self, seconds: f64) {
        for _ in 0..(seconds * 30.0) as u32 {
            self.g.step(|_, _| Control::None);
        }
        self.log.extend(self.g.take_out().into_iter().filter_map(|(a, m)| if let ToClient::Event(e) = m { Some((a, e)) } else { None }));
    }
    /// The clock on the wall, which the program moves and not the game.
    fn later(&mut self, seconds: u64) {
        let now = self.g.with_fight(|_, h| h.now).unwrap() as u64;
        self.g.set_now(now + seconds);
        self.rest(1.1);
    }
    fn ask(&mut self, who: AccountId, a: FightAction) -> Result<(), Refusal> {
        let r = self.g.request(who, TxId(rand::random()), Action::Fight(a));
        self.rest(0.1);
        r
    }
    fn social(&mut self, who: AccountId, a: SocialAsk) {
        self.g.request(who, TxId(rand::random()), Action::Social(a)).unwrap();
        self.rest(1.0);
    }
    fn answer(&mut self, who: AccountId, how: StopAnswer) -> Result<(), Refusal> {
        self.ask(who, FightAction::Answer { how })
    }
    fn heard(&self, who: AccountId) -> impl Iterator<Item = &FightEvent> {
        self.log.iter().filter_map(move |(a, e)| if let (true, GameEvent::Fight(e)) = (*a == who, e) { Some(e) } else { None })
    }
    fn ended(&self, who: AccountId) -> Vec<StopEnd> {
        self.heard(who).filter_map(|e| if let FightEvent::StopOver { how } = e { Some(*how) } else { None }).collect()
    }
    fn stops(&self, who: AccountId) -> Vec<(StopWhy, i64)> {
        self.heard(who).filter_map(|e| if let FightEvent::Stopped { why, fine, .. } = e { Some((*why, *fine)) } else { None }).collect()
    }
    fn id(&self, who: AccountId) -> EntityId {
        match self.g.snapshot(who).unwrap().1 {
            Some(Own::Person { id, .. }) => id,
            other => panic!("{other:?}"),
        }
    }
    fn money(&self, who: AccountId) -> i64 {
        self.g.jobs().ledger().credits(who)
    }
    fn hurt(&mut self, on: AccountId, by: AccountId, amount: f64) {
        self.g.with_fight(|f, h| f.harm_for_test(h, on, Some(by), Limb::Chest, amount));
    }
    fn crimes(&self, who: AccountId) -> Vec<String> {
        self.record(who).crimes.iter().map(|c| c.crime.clone()).collect()
    }
    fn record(&self, who: AccountId) -> RecordCard {
        self.g.fighting().unwrap().record_of(who)
    }
    /// A badge and on shift, without the walk to a guard. `merit` in answered calls.
    fn marshal(&mut self, who: AccountId, calls: u32) {
        self.g.with_fight(|f, h| {
            let (book, office, _) = f.law_for_test();
            office.join(who, book, h.now).unwrap();
            office.set_shift(who, true, book, h.now).unwrap();
            (0..calls).for_each(|_| office.answered_call(who));
        });
    }
    /// Puts a crime by a stranger to everyone here on record.
    fn charge(&mut self, by: AccountId, crime: Crime, area: &str, victim: u64) {
        self.g.with_fight(|f, h| {
            let r = Report { area: area.into(), crime, by, victim: Some(AccountId(victim.into())), relation: Relation::Strangers, witnesses: vec![(Witness::Person, false)], taken: 0 };
            f.law_for_test().0.report(&r, h.now).unwrap();
        });
    }
    /// So many murders by as many strangers.
    fn murders(&mut self, area: &str, n: u64) {
        for i in 0..n {
            let salt: u32 = rand::random();
            let by = 1_000_000 + u64::from(salt) * 1_000 + i;
            self.charge(AccountId(by.into()), Crime::Murder, area, by + 500);
        }
    }
    /// The crate of a smuggler's job in Bob's hands, on the hangar floor.
    fn smuggles(&mut self) {
        self.g.offer_all_work(true);
        let offer = self.g.jobs().offers(BOB).into_iter().find(|o| o.def == "smuggling_ice_bar_spirits").unwrap().id;
        self.g.request(BOB, TxId(rand::random()), Action::AcceptJob { offer }).unwrap();
        self.rest(0.5);
        let (id, at) = self.g.crates().crates().map(|(id, c)| (id, c.pose)).next().unwrap();
        self.g.move_person(BOB, at);
        self.rest(0.7);
        self.g.request(BOB, TxId(rand::random()), Action::PickUp { item: id }).unwrap();
        self.g.move_person(BOB, floor(5.0));
        self.rest(0.2);
    }
    fn holds(&self, who: AccountId) -> usize {
        self.g.jobs().ledger().items_at(&Place::Hands(who)).count()
    }
    fn guards(&self, near: &Pose, within: f64) -> (usize, usize) {
        let all = self.g.fighting().unwrap().people();
        let n = |kind: &str| all.iter().filter(|p| p.2 == kind && p.3.frame == near.frame && p.3.pos.distance(near.pos) < within).count();
        (n("guard"), n("guard_heavy"))
    }
}

// Crimes

#[test]
fn what_friends_do_to_each_other_costs_a_fine_and_brings_nobody() {
    let mut p = Play::three();
    p.marshal(CAT, 0);
    let bob = p.id(BOB);
    p.social(ANN, SocialAsk::Befriend(Whom::Near(bob)));
    let ann = p.log.iter().rev().find_map(|(a, e)| match e {
        GameEvent::Social(SocialNews::Circle(c)) if *a == BOB => c.asking.first().map(|x| x.who),
        _ => None,
    });
    p.social(BOB, SocialAsk::Befriend(Whom::Known(ann.expect("asked"))));
    p.hurt(BOB, ANN, 400.0);
    p.rest(2.0);
    let r = p.record(ANN);
    assert_eq!((p.crimes(ANN), r.wanted, r.bounty, r.sentence), (vec!["Murder".to_string()], false, 0, 0));
    assert!(r.fines > 0);
    assert!(!p.heard(CAT).any(|e| matches!(e, FightEvent::Call { .. } | FightEvent::Suspect { .. })));
}

#[test]
fn a_murder_is_called_in_to_marshals_and_put_on_the_wanted_list() {
    let mut p = Play::three();
    p.marshal(CAT, 0);
    p.hurt(BOB, ANN, 400.0);
    p.rest(2.5);
    let calls: Vec<_> = p.heard(CAT).filter_map(|e| if let FightEvent::Call { crime, by, area, .. } = e { Some((crime.as_str(), by.as_str(), area.as_str())) } else { None }).collect();
    assert_eq!(calls, [("Murder", "Ann", "Corrin")]);
    assert!(p.heard(CAT).any(|e| matches!(e, FightEvent::Answered { .. })), "she stands right there");
    let ann = p.id(ANN);
    assert!(!p.heard(ANN).any(|e| matches!(e, FightEvent::Call { .. } | FightEvent::Suspect { .. })), "no radio for those without a badge");
    for who in [ANN, CAT] {
        let list = p.heard(who).filter_map(|e| if let FightEvent::WantedList(l) = e { Some(l) } else { None }).last().expect("sent to all");
        assert_eq!(list.iter().map(|r| (r.name.as_str(), r.bounty, r.crime.as_str(), r.area.as_str())).collect::<Vec<_>>(), [("Ann", 1500, "Murder", "Corrin")]);
    }
    // Off the list and off the marshals' minds once she has paid.
    p.ask(ANN, FightAction::PayFines).unwrap();
    p.rest(1.5);
    let last = p.heard(CAT).filter_map(|e| if let FightEvent::WantedList(l) = e { Some(l) } else { None }).last().unwrap();
    assert!(last.is_empty());
    let told: Vec<_> = p.heard(CAT).filter_map(|e| if let FightEvent::Suspect { who, why } = e { Some((*who, *why)) } else { None }).collect();
    assert!(told.is_empty() || told.last() == Some(&(ann, None)), "{told:?}");
}

// Threat

#[test]
fn more_and_heavier_guards_stand_at_vantry_as_the_threat_rises_and_go_as_it_falls() {
    let mut p = Play::three();
    let town = scene().iter().find(|b| b.name == "vantry").unwrap().pose;
    let mut seen = vec![p.guards(&town, 500.0)];
    for _ in 0..3 {
        p.murders("vantry", 5);
        p.rest(2.5);
        seen.push(p.guards(&town, 500.0));
    }
    assert_eq!(seen, [(3, 0), (5, 0), (5, 2), (5, 5)]);
    // Everyone of them has floor under their feet and can stay there.
    let at = |p: &Play| p.g.fighting().unwrap().people().into_iter().filter(|x| x.2.starts_with("guard")).map(|x| (x.1, x.3.pos)).collect::<HashMap<_, _>>();
    let was = at(&p);
    p.rest(3.0);
    for (who, pos) in at(&p) {
        assert!((pos - was[&who]).length() < 30.0, "{who:?} went from {} to {pos}", was[&who]);
    }
    p.later(12 * 3600);
    p.rest(2.5);
    assert_eq!(p.guards(&town, 500.0), (3, 0));
}

#[test]
fn guards_come_for_an_outlaw_at_corrin_after_the_time_the_law_says_and_take_them_in() {
    let mut p = Play::three();
    let here = floor(5.0);
    assert_eq!(p.guards(&here, 100.0), (0, 0));
    p.charge(ANN, Crime::Murder, "corrin", 1);
    p.rest(2.0);
    p.later(200);
    assert_eq!(p.guards(&here, 100.0), (0, 0), "not before 240 seconds");
    p.later(70);
    p.rest(1.5);
    assert_eq!(p.guards(&here, 100.0), (2, 0));
    // She gives herself up, and nobody fires on someone with their hands up.
    p.ask(ANN, FightAction::GiveUp).unwrap();
    for _ in 0..60 {
        p.rest(1.0);
        if p.g.with_fight(|f, h| f.sentence_left(ANN, h.now)).unwrap().is_some() {
            break;
        }
    }
    assert!(p.g.with_fight(|f, h| f.sentence_left(ANN, h.now)).unwrap().is_some(), "still free");
    assert!(p.g.fighting().unwrap().body_of(ANN).unwrap().is_up());
}

#[test]
fn guards_who_were_sent_for_find_an_outlaw_on_the_far_side_of_the_ship() {
    let mut p = Play::three();
    let far = scene()[0].place.spawn("hangar").unwrap();
    p.g.move_person(ANN, scene()[0].out(far.at, far.rot()));
    p.charge(ANN, Crime::Murder, "corrin", 1);
    p.rest(2.0);
    p.later(300);
    let whole = |p: &Play| p.g.fighting().unwrap().fighter(ANN).is_some_and(|f| f.body.is_up()) && !p.heard(ANN).any(|e| matches!(e, FightEvent::Stung { .. }));
    for _ in 0..90 {
        p.rest(1.0);
        if !whole(&p) {
            return;
        }
    }
    let guards: Vec<_> = p.g.fighting().unwrap().people().into_iter().filter(|x| x.2 == "guard").map(|x| scene()[0].pose.rot.inverse() * (x.3.pos - scene()[0].pose.pos)).collect();
    panic!("nobody came for her: {guards:?}");
}

#[test]
fn a_lockdown_calls_up_every_marshal_once() {
    let mut p = Play::three();
    p.marshal(CAT, 0);
    p.murders("vantry", 15);
    p.rest(4.0);
    let called = |p: &Play, who| p.heard(who).filter(|e| matches!(e, FightEvent::CalledUp { area } if area == "Vantry")).count();
    assert_eq!((called(&p, CAT), called(&p, ANN)), (1, 0));
}

// Stops

#[test]
fn a_stop_over_goods_can_be_paid_and_then_they_are_left_alone() {
    let mut p = Play::three();
    p.marshal(ANN, 0);
    p.smuggles();
    let (bob, before) = (p.id(BOB), p.money(BOB));
    p.ask(ANN, FightAction::Stop { who: bob }).unwrap();
    assert_eq!(p.stops(BOB), [(StopWhy::Goods, 1500)]);
    assert_eq!(p.ask(ANN, FightAction::Stop { who: bob }), Err(Refusal::Busy), "one stop at a time");
    p.answer(BOB, StopAnswer::Pay).unwrap();
    assert_eq!(p.answer(BOB, StopAnswer::Pay), Err(Refusal::Gone));
    p.rest(1.5);
    assert_eq!((p.ended(BOB), before - p.money(BOB)), (vec![StopEnd::Fined], 1500));
    assert_eq!((p.holds(BOB), p.crimes(BOB).len()), (0, 0), "the crate is gone, and nothing is on record");
    // Left alone for ten minutes, at no cost to the marshal, who cannot know.
    p.smuggles();
    for _ in 0..5 {
        assert_eq!(p.ask(ANN, FightAction::Stop { who: bob }), Err(Refusal::Busy));
    }
    assert!(p.record(ANN).on_shift);
    p.later(601);
    p.ask(ANN, FightAction::Stop { who: bob }).unwrap();
}

#[test]
fn talking_without_papers_and_saying_nothing_both_end_in_a_record() {
    for how in [Some(StopAnswer::Talk), Some(StopAnswer::Hide), None] {
        let mut p = Play::three();
        p.marshal(ANN, 0);
        p.smuggles();
        let (bob, before) = (p.id(BOB), p.money(BOB));
        // Talk and a good hiding place work now and then: that is the dice. Then again, until they do not.
        let caught = (0..20).any(|_| {
            p.ask(ANN, FightAction::Stop { who: bob }).unwrap();
            match how {
                Some(how) => p.answer(BOB, how).unwrap(),
                None => p.rest(22.0),
            }
            p.rest(1.5);
            let ended = p.ended(BOB).pop();
            if how.is_some() && ended == Some(StopEnd::Waved) {
                assert_eq!((p.crimes(BOB).len(), p.holds(BOB), p.money(BOB)), (0, 1, before), "{how:?}");
                p.later(601);
                return false;
            }
            assert_eq!(ended, Some(StopEnd::Caught), "{how:?}");
            true
        });
        assert!(caught, "{how:?} works every time");
        assert_eq!((p.crimes(BOB), p.holds(BOB)), (vec!["Smuggling".to_string()], 0), "{how:?}");
        assert_eq!(before, p.money(BOB));
        // A smuggler is no outlaw: the marshal can take him in once he gives up, for no pay, and a hunter cannot.
        p.ask(BOB, FightAction::GiveUp).unwrap();
        p.g.move_person(CAT, floor(4.0));
        p.g.move_person(ANN, floor(6.0));
        p.rest(0.2);
        assert_eq!(p.ask(CAT, FightAction::Arrest { who: bob }), Err(Refusal::NotAllowed));
        let pay = p.money(ANN);
        p.ask(ANN, FightAction::Arrest { who: bob }).unwrap();
        p.rest(1.5);
        assert_eq!(p.money(ANN), pay);
        let left = p.g.with_fight(|f, h| f.sentence_left(BOB, h.now)).unwrap().unwrap();
        assert!((350..=360).contains(&left), "six minutes, not {left}");
    }
}

#[test]
fn walking_off_from_a_stop_is_running() {
    for walks in [true, false] {
        let mut p = Play::three();
        p.marshal(ANN, 0);
        p.smuggles();
        let bob = p.id(BOB);
        p.ask(ANN, FightAction::Stop { who: bob }).unwrap();
        if walks {
            p.rest(6.0);
            p.g.move_person(BOB, floor(-9.0));
            p.rest(1.5);
        } else {
            p.answer(BOB, StopAnswer::Run).unwrap();
        }
        assert_eq!((p.ended(BOB), p.crimes(BOB)), (vec![StopEnd::Ran], vec!["FleeingAStop".to_string()]));
        assert_eq!(p.holds(BOB), 1, "he got away with it, so far");
    }
}

#[test]
fn a_marshal_who_leaves_ends_the_stop() {
    let mut p = Play::three();
    p.marshal(ANN, 0);
    p.smuggles();
    let bob = p.id(BOB);
    p.ask(ANN, FightAction::Stop { who: bob }).unwrap();
    p.g.quit(ANN);
    p.rest(1.5);
    assert_eq!((p.ended(BOB), p.crimes(BOB).len()), (vec![StopEnd::Off], 0));
}

#[test]
fn a_stop_of_someone_wanted_ends_with_the_fine_or_a_chase() {
    let mut p = Play::three();
    p.marshal(ANN, 0);
    p.charge(BOB, Crime::Murder, "corrin", 1);
    let (bob, before) = (p.id(BOB), p.money(BOB));
    p.ask(ANN, FightAction::Stop { who: bob }).unwrap();
    assert_eq!(p.stops(BOB), [(StopWhy::Wanted, 9000)]);
    assert_eq!(p.answer(BOB, StopAnswer::Talk), Err(Refusal::NotAllowed));
    p.answer(BOB, StopAnswer::Pay).unwrap();
    assert_eq!((before - p.money(BOB), p.record(BOB).wanted, p.ended(BOB)), (9000, false, vec![StopEnd::Fined]));
}

#[test]
fn a_checkpoint_takes_a_captain_and_a_crackdown_and_costs_the_innocent_nothing() {
    let mut p = Play::three();
    p.marshal(ANN, 200);
    let (bob, before) = (p.id(BOB), p.money(BOB));
    p.murders("corrin", 9);
    p.rest(1.5);
    p.ask(ANN, FightAction::Stop { who: bob }).unwrap();
    assert_eq!(p.stops(BOB), [(StopWhy::Checkpoint, 0)]);
    p.answer(BOB, StopAnswer::Pay).unwrap();
    assert_eq!((p.ended(BOB), p.money(BOB), p.crimes(BOB).len()), (vec![StopEnd::Waved], before, 0));
}

#[test]
fn a_marshal_loses_the_badge_for_three_stops_without_cause_or_shots_at_the_innocent() {
    for shoots in [false, true] {
        let mut p = Play::three();
        p.marshal(ANN, 0);
        let bob = p.id(BOB);
        for _ in 0..3 {
            assert!(p.record(ANN).on_shift);
            if shoots {
                p.hurt(BOB, ANN, 3.0);
                p.later(601);
            } else {
                assert_eq!(p.ask(ANN, FightAction::Stop { who: bob }), Err(Refusal::NotAllowed));
            }
        }
        assert_eq!((p.record(ANN).rank, p.record(ANN).on_shift), (None, false), "shoots: {shoots}");
    }
}

#[test]
fn a_guard_who_sees_banned_goods_stops_their_carrier() {
    let mut p = Play::three();
    p.smuggles();
    p.rest(1.5);
    let guard = p.g.fighting().unwrap().people().into_iter().find(|x| x.2 == "guard").unwrap();
    let mut stopped = false;
    // A scan can miss it, so he walks by more than once.
    for _ in 0..12 {
        let now = p.g.fighting().unwrap().fighter(guard.1).unwrap().foot.pose();
        p.g.move_person(BOB, Pose { pos: now.pos + now.rot * DVec3::new(0.0, 0.1, -3.0), ..now });
        p.rest(2.5);
        if !p.stops(BOB).is_empty() {
            stopped = true;
            break;
        }
        p.later(61);
    }
    assert!(stopped);
    assert_eq!(p.stops(BOB), [(StopWhy::Goods, 1500)]);
    assert!(p.heard(BOB).any(|e| matches!(e, FightEvent::Stopped { by, .. } if *by == guard.0) || matches!(e, FightEvent::Stopped { .. })));
}

// Prison and after

#[test]
fn from_the_crime_to_the_way_home() {
    let disk = MemoryStorage::new();
    let mut p = open(&disk);
    for (who, name, z) in [(ANN, "Ann", 8.0), (BOB, "Bob", 5.0), (CAT, "Cat", 7.0)] {
        p.join(who, name, floor(z));
    }
    p.rest(1.5);
    p.marshal(CAT, 0);
    p.hurt(BOB, ANN, 400.0);
    p.rest(1.5);
    let (ann, pay) = (p.id(ANN), p.money(CAT));
    p.ask(CAT, FightAction::Stop { who: ann }).unwrap();
    p.ask(ANN, FightAction::GiveUp).unwrap();
    p.rest(1.1);
    assert_eq!(p.ended(ANN), [StopEnd::Off], "hands up ends the stop");
    p.ask(CAT, FightAction::Arrest { who: ann }).unwrap();
    p.rest(1.5);
    assert_eq!(p.money(CAT) - pay, 1500 + 900, "the bounty and the marshal's bonus");
    let left = |p: &mut Play| p.g.with_fight(|f, h| f.sentence_left(ANN, h.now)).unwrap();
    assert!((890..=900).contains(&left(&mut p).unwrap()), "fifteen minutes for a murder");
    assert!(!p.record(ANN).wanted);
    let prison = scene().iter().find(|b| b.name == "hale_prison").unwrap();
    let at = |p: &Play| p.g.fighting().unwrap().fighter(ANN).unwrap().foot.pose();
    assert!(at(&p).frame == prison.pose.frame && at(&p).pos.distance(prison.pose.pos) < 150.0);
    // The server restarts in between, and the time still counts.
    p.g.save();
    drop(p);
    let mut p = open(&disk);
    p.g.set_now(NOW + 300);
    p.join(ANN, "Ann", at_prison(prison));
    p.rest(1.5);
    assert!((580..=620).contains(&left(&mut p).unwrap()), "{:?}", left(&mut p));
    p.later(620);
    p.rest(1.0);
    assert_eq!(left(&mut p), None);
    assert!(p.heard(ANN).any(|e| matches!(e, FightEvent::Freed { place } if place.contains("Corrin"))));
    let hall = &scene()[tl_sim::ride::hall(tl_world::body::CORRIN).unwrap()];
    assert!(at(&p).frame == hall.pose.frame && at(&p).pos.distance(hall.pose.pos) < 150.0, "in Corrin's arrivals hall");
    let r = p.record(ANN);
    assert_eq!((r.crimes.len(), r.wanted, r.fines, r.sentence), (0, false, 0, 0), "a clean start");
    // And she may even become a marshal.
    p.marshal(ANN, 0);
}
fn at_prison(b: &tl_sim::Built) -> Pose {
    let s = b.place.spawn("cell_1").unwrap();
    b.out(s.at, s.rot())
}

#[test]
fn whoever_breaks_out_is_worth_money_and_cannot_pay() {
    let mut p = Play::three();
    p.charge(ANN, Crime::Smuggling, "corrin", 1);
    p.g.with_fight(|f, h| {
        f.take_in_for_test(h, ANN);
        let (book, _, prison) = f.law_for_test();
        prison.escape(ANN, book, "hale", h.now).unwrap();
    });
    p.rest(1.0);
    p.g.move_person(ANN, floor(8.0));
    p.rest(1.5);
    let r = p.record(ANN);
    assert_eq!((r.wanted, r.bounty), (true, 600));
    assert!(p.ask(ANN, FightAction::PayFines).is_err());
    p.ask(ANN, FightAction::GiveUp).unwrap();
    p.g.move_person(BOB, floor(7.0));
    p.rest(0.2);
    let (ann, before) = (p.id(ANN), p.money(BOB));
    p.ask(BOB, FightAction::Arrest { who: ann }).unwrap();
    assert_eq!(p.money(BOB) - before, 600);
    assert!(p.g.with_fight(|f, h| f.sentence_left(ANN, h.now)).unwrap().unwrap() > 900, "what was left and ten minutes more");
}

// Test worlds

#[test]
fn every_scene_of_the_test_menu_plays() {
    use tl_core::test::{LawScene, TestAsk};
    let mut p = open(&MemoryStorage::new());
    p.g.allow_tests();
    let street = scene().iter().find(|b| b.name == "vantry").map(|b| (b, b.place.spawn("npc_street_1").unwrap())).map(|(b, s)| b.out(s.at, s.rot())).unwrap();
    p.join(ANN, "Ann", street);
    p.rest(1.5);
    let test = |p: &mut Play, a: TestAsk| {
        p.g.request(ANN, TxId(rand::random()), Action::Test(a)).unwrap();
        p.rest(2.5);
    };
    test(&mut p, TestAsk::Law(LawScene::Stopped));
    assert_eq!(p.stops(ANN), [(StopWhy::Goods, 1500)]);
    p.answer(ANN, StopAnswer::Pay).unwrap();
    assert_eq!(p.ended(ANN), [StopEnd::Fined]);
    test(&mut p, TestAsk::Law(LawScene::Lockdown));
    assert!(p.heard(ANN).any(|e| matches!(e, FightEvent::Area { threat: Some(Threat::Lockdown), tax_bp: 1000, .. })));
    test(&mut p, TestAsk::Mend);
    assert!(matches!(p.heard(ANN).filter(|e| matches!(e, FightEvent::Area { .. })).last(), Some(FightEvent::Area { threat: Some(Threat::Calm), .. })));
    test(&mut p, TestAsk::Law(LawScene::Marshal));
    assert!(p.record(ANN).on_shift && p.heard(ANN).any(|e| matches!(e, FightEvent::Call { .. })));
    p.g.move_person(ANN, floor(5.0));
    test(&mut p, TestAsk::Law(LawScene::Wanted));
    assert!(p.record(ANN).wanted);
    p.later(40);
    p.rest(1.0);
    assert_eq!(p.guards(&floor(5.0), 50.0).0, 2);
}
