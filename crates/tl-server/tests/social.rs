//! Friends, parties and companies in the world, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, social::*, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, Entry, Fault, Holder, Ledger, MemoryStorage, RecordChange, MINT};
use tl_server::{
    game::{Game, Start, PILOT},
    preview::Preview,
};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const CAT: AccountId = AccountId(1002);
const ALL: [(AccountId, &str); 3] = [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat")];

struct Play {
    game: Game<MemoryStorage>,
    /// The latest of each, as a client would have it.
    circles: HashMap<AccountId, Circle>,
    crews: HashMap<AccountId, Vec<Whereabouts>>,
    log: Vec<(AccountId, GameEvent)>,
}

fn open(disk: &MemoryStorage, on: bool) -> Play {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    if on {
        game.social = Some(tl_social::Rules::load(&data).unwrap());
        game.turn_on(Preview::Social).unwrap();
    }
    Play { game, circles: HashMap::new(), crews: HashMap::new(), log: Vec::new() }
}

/// Ann with enough jobs behind her to give money freely, and 20,000 credits.
fn settled_ann(disk: &MemoryStorage) -> Play {
    let mut p = open(disk, true);
    p.game.join(ANN, "Ann").unwrap();
    p.game.give(TxId(77), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 20_000));
    p.game.save();
    drop(p);
    let mut l = Ledger::open(disk.clone()).unwrap();
    let kind = tl_jobs::KIND_PLAYER;
    let (key, was) = l.records(kind).unwrap().into_iter().next().unwrap();
    let mut player: serde_json::Value = serde_json::from_slice(&was).unwrap();
    player["done"] = serde_json::json!({ "courier_cake_for_pim": tl_jobs::SETTLED_AFTER_JOBS });
    l.commit(Batch { tx: TxId(78), entries: vec![], records: vec![RecordChange::put(kind, key, serde_json::to_vec(&player).unwrap())] }).unwrap();
    drop(l);
    three(disk)
}

/// Three people online, each in their own ship.
fn three(disk: &MemoryStorage) -> Play {
    let mut p = open(disk, true);
    for (who, name) in ALL {
        p.game.join(who, name).unwrap();
    }
    p.run(10);
    p
}

impl Play {
    fn listen(&mut self) {
        for (to, m) in self.game.take_out() {
            let ToClient::Event(e) = m else { continue };
            match &e {
                GameEvent::Social(SocialNews::Circle(c)) => drop(self.circles.insert(to, (**c).clone())),
                GameEvent::Social(SocialNews::Crew(c)) => drop(self.crews.insert(to, c.clone())),
                _ => {}
            }
            self.log.push((to, e));
        }
    }
    fn run(&mut self, ticks: u32) {
        for _ in 0..ticks {
            self.game.step(|_, _| Control::None);
        }
        self.listen();
    }
    fn ask_as(&mut self, who: AccountId, tx: u128, ask: SocialAsk) -> Result<(), Refusal> {
        let r = self.game.request(who, TxId(tx), Action::Social(ask));
        self.listen();
        r
    }
    fn ask(&mut self, who: AccountId, ask: SocialAsk) -> Result<(), Refusal> {
        self.ask_as(who, rand::random(), ask)
    }
    fn who(&self, a: AccountId) -> Who {
        self.circles[&a].you
    }
    fn party(&mut self, leader: AccountId, other: AccountId, name: &str) {
        self.ask(leader, SocialAsk::Invite(Whom::Named(name.into()))).unwrap();
        self.run(30);
        let by = self.who(leader);
        let party = self.circles[&other].invites.iter().find(|i| i.by == by).unwrap().id;
        self.ask(other, SocialAsk::AnswerParty { party, yes: true }).unwrap();
        self.run(30);
    }
    fn heard(&self, who: AccountId, f: impl Fn(&GameEvent) -> bool) -> bool {
        self.log.iter().any(|(a, e)| *a == who && f(e))
    }
    fn body(&mut self, who: AccountId, name: &str) -> EntityId {
        self.game.join(who, name).unwrap()
    }
    fn ship(&self, who: AccountId) -> (tl_core::ItemId, EntityId) {
        let item = self.game.jobs().player(who).unwrap().first_ship;
        (item, self.game.ship(item).unwrap().0)
    }
}

#[test]
fn with_the_switch_off_nothing_is_there() {
    let disk = MemoryStorage::new();
    let mut p = open(&disk, false);
    p.game.join(ANN, "Ann").unwrap();
    p.run(60);
    assert_eq!(p.ask(ANN, SocialAsk::Lend(true)), Err(Refusal::Invalid));
    assert_eq!(p.game.request(ANN, TxId(9), Action::Say { channel: Channel::Party, text: "hi".into() }), Err(Refusal::Invalid));
    assert!(!p.heard(ANN, |e| matches!(e, GameEvent::Social(_))));
    assert!(!p.game.blocked(ANN, BOB));
    assert_eq!(p.game.crew(ANN), [ANN]);
}

#[test]
fn a_save_from_before_opens_with_the_switch_on_and_off_again() {
    let disk = MemoryStorage::new();
    let mut p = open(&disk, false);
    p.game.join(ANN, "Ann").unwrap();
    p.game.save();
    let mut p = open(&disk, true);
    p.game.join(ANN, "Ann").unwrap();
    p.game.join(BOB, "Bob").unwrap();
    p.listen();
    p.party(ANN, BOB, "Bob");
    p.game.save();
    // Without it for a while, and with it again: nothing is lost or there twice.
    let mut p = open(&disk, false);
    p.game.join(ANN, "Ann").unwrap();
    p.run(30);
    p.game.save();
    let mut p = open(&disk, true);
    p.game.join(ANN, "Ann").unwrap();
    p.game.join(BOB, "Bob").unwrap();
    p.run(30);
    assert_eq!(p.circles[&ANN].parties.len(), 1);
    assert_eq!(p.circles[&ANN].parties[0].members.iter().map(|m| m.name.as_str()).collect::<Vec<_>>(), ["Ann", "Bob"]);
}

/// A world somebody has played in for long, opened with friends on, off and on again.
#[test]
fn a_company_and_all_money_outlast_a_time_without_them() {
    let disk = MemoryStorage::new();
    let mut p = settled_ann(&disk);
    p.ask(ANN, SocialAsk::Found { name: "Lamp".into(), tag: "LAMP".into() }).unwrap();
    p.ask(BOB, SocialAsk::Befriend(Whom::Named("ann".into()))).unwrap();
    let bob = p.who(BOB);
    p.ask(ANN, SocialAsk::Befriend(Whom::Known(bob))).unwrap();
    let bank = tl_social::company_account(p.circles[&ANN].company.as_ref().unwrap().id);
    let money = |p: &Play| [ANN, BOB, bank].map(|a| p.game.jobs().ledger().credits(a));
    let had = money(&p);
    assert_eq!(had[2], 5_000);
    p.game.save();
    for on in [false, true] {
        p = open(&disk, on);
        // The bank is not in the way of a world without companies, and nobody is paid out of it.
        for (who, name) in ALL {
            p.game.join(who, name).unwrap();
        }
        p.run(60);
        assert_eq!(money(&p), had, "friends on: {on}");
        p.game.save();
    }
    let ann = &p.circles[&ANN];
    assert_eq!((ann.company.as_ref().unwrap().name.as_str(), ann.friends.len(), ann.friends[0].name.as_str()), ("Lamp", 1, "Bob"));
    Ledger::open(disk).unwrap().audit().unwrap();
}

#[test]
fn two_with_one_name_can_be_told_apart_and_found() {
    let disk = MemoryStorage::new();
    let mut p = open(&disk, true);
    for (who, name) in [(ANN, "Ann"), (BOB, "ann"), (CAT, "А n n")] {
        p.game.join(who, name).unwrap(); // the last begins with a Cyrillic letter
    }
    p.run(10);
    p.ask(ANN, SocialAsk::Befriend(Whom::Named("ANN 2".into()))).unwrap();
    p.ask(BOB, SocialAsk::Befriend(Whom::Named("Ann".into()))).unwrap();
    p.run(30);
    assert_eq!(p.circles[&ANN].friends[0].name, "ann 2");
    assert!(p.heard(ANN, |e| matches!(e, GameEvent::Here { name, .. } if name == "А n n 3")));
    // Whoever had it keeps it, also when the other comes first the next time.
    p.game.save();
    let mut p = open(&disk, true);
    p.game.join(BOB, "ann").unwrap();
    p.game.join(ANN, "Ann").unwrap();
    p.run(30);
    assert_eq!((p.circles[&ANN].friends[0].name.as_str(), p.circles[&BOB].friends[0].name.as_str()), ("ann 2", "Ann"));
    // Another name is free, and there is room for the number behind a long one.
    p.game.join(BOB, "Bob").unwrap();
    p.game.join(CAT, &"b".repeat(32)).unwrap();
    p.game.join(ANN, &"b".repeat(32)).unwrap();
    p.run(30);
    assert_eq!(p.circles[&ANN].friends[0].name, "Bob");
    let long = format!("{} 2", "b".repeat(30));
    p.ask(CAT, SocialAsk::Befriend(Whom::Named(long))).unwrap();
    p.run(30);
    assert_eq!(p.circles[&ANN].asking.len(), 1);
}

#[test]
fn friends_see_each_other_come_and_go_and_strangers_do_not() {
    let disk = MemoryStorage::new();
    let mut p = three(&disk);
    let bob = p.body(BOB, "Bob");
    p.ask(ANN, SocialAsk::Befriend(Whom::Near(bob))).unwrap();
    assert!(p.heard(BOB, |e| *e == GameEvent::Social(SocialNews::Asked { by: "Ann".into(), what: Asking::Friend })));
    p.run(30);
    let ann = p.circles[&BOB].asking[0].clone();
    assert_eq!((ann.name.as_str(), ann.online), ("Ann", false), "nothing about being online until they agree");
    p.ask(BOB, SocialAsk::Befriend(Whom::Known(ann.who))).unwrap();
    p.run(30);
    assert!(p.circles[&ANN].friends[0].online && p.circles[&BOB].friends[0].online);
    p.game.quit(BOB);
    p.run(30);
    assert_eq!(p.circles[&ANN].friends, [Contact { who: p.who(BOB), name: "Bob".into(), online: false, body: None }]);

    // After a restart, before Bob is back.
    drop(p);
    let mut p = open(&disk, true);
    p.game.join(ANN, "Ann").unwrap();
    p.listen();
    assert_eq!(p.circles[&ANN].friends[0].name, "Bob");
    p.game.join(BOB, "Robert").unwrap();
    p.run(30);
    assert_eq!((p.circles[&ANN].friends[0].name.as_str(), p.circles[&ANN].friends[0].online), ("Robert", true));
}

#[test]
fn a_party_talks_marks_and_knows_where_everyone_is() {
    let mut p = three(&MemoryStorage::new());
    p.party(ANN, BOB, "bob");
    let (ann, bob) = (p.who(ANN), p.who(BOB));
    let card = &p.circles[&BOB].parties[0];
    assert_eq!((card.leader, card.members.iter().map(|m| m.who).collect::<Vec<_>>()), (ann, vec![ann, bob]));
    assert!(p.circles[&CAT].parties.is_empty() && !p.crews.contains_key(&CAT));

    let (_, ship) = p.ship(BOB);
    let at = p.crews[&ANN].iter().find(|w| w.who == bob).unwrap();
    assert_eq!(at.doing, Doing::Flying);
    assert!(matches!(at.at.unwrap().frame, FrameId::Body(_)), "never inside {ship:?}");

    let mark = Marked { at: at.at.unwrap(), label: "Here".into() };
    let inside = Pose { frame: FrameId::Interior(ship), ..mark.at };
    assert_eq!(p.ask(BOB, SocialAsk::Mark(Some(Marked { at: inside, label: "Here".into() }))), Err(Refusal::Invalid));
    p.ask(BOB, SocialAsk::Mark(Some(mark.clone()))).unwrap();
    p.run(30);
    assert_eq!(p.crews[&ANN].iter().find(|w| w.who == bob).unwrap().mark, Some(mark));

    p.log.clear();
    p.game.request(ANN, TxId(1), Action::Say { channel: Channel::Party, text: "ready?".into() }).unwrap();
    p.listen();
    let said = |e: &GameEvent| matches!(e, GameEvent::Said { channel: Channel::Party, .. });
    assert!(p.heard(BOB, said) && p.heard(ANN, said) && !p.heard(CAT, said));

    p.ask(BOB, SocialAsk::LeaveParty).unwrap();
    p.run(30);
    assert!(p.circles[&ANN].parties.is_empty() && p.circles[&BOB].parties.is_empty(), "a party of one is over");
    assert!(p.crews[&ANN].is_empty());
    assert_eq!(p.circles[&ANN].played_with[0].who, bob);
}

/// A changed client could ask for every name there is.
#[test]
fn asking_by_name_does_not_tell_who_is_online_or_in_a_party() {
    let mut p = three(&MemoryStorage::new());
    let named = |n: &str| Whom::Named(n.into());
    p.party(ANN, BOB, "Bob");
    // To Cat, Ann is a stranger who leads a party.
    let tries = |p: &mut Play| {
        let invited = p.ask(CAT, SocialAsk::Invite(named("Ann")));
        p.run(30);
        let card = p.circles[&CAT].parties.clone();
        let links = ["Ann", "Bob"].map(|n| p.ask(CAT, SocialAsk::Link(named(n))));
        p.run(30);
        (invited, links, card, p.circles[&CAT].parties.clone())
    };
    let here = tries(&mut p);
    assert_eq!((here.0, here.1), (Ok(()), [Ok(()); 2]));
    assert_eq!(p.circles[&ANN].invites.len(), 1, "she is asked when she is there");
    p.ask(ANN, SocialAsk::LeaveParty).unwrap();
    p.game.quit(ANN);
    p.game.quit(BOB);
    p.run(30);
    assert_eq!(tries(&mut p), here, "nothing differs now that both are away");
    assert_eq!(p.ask(CAT, SocialAsk::Invite(named("Nobody"))), Err(Refusal::Gone));
    // Friends see each other's state anyway, so they get a plain answer.
    p.body(ANN, "Ann");
    p.ask(CAT, SocialAsk::Befriend(named("Ann"))).unwrap();
    p.run(30);
    let cat = p.circles[&ANN].asking[0].who;
    p.ask(ANN, SocialAsk::Befriend(Whom::Known(cat))).unwrap();
    p.game.quit(ANN);
    assert_eq!(p.ask(CAT, SocialAsk::Invite(named("Ann"))), Err(Refusal::Gone));
}

#[test]
fn someone_blocked_is_not_heard() {
    let mut p = three(&MemoryStorage::new());
    p.ask(ANN, SocialAsk::Block { who: Whom::Named("Bob".into()), yes: true }).unwrap();
    for (who, _) in ALL {
        p.game.request(who, TxId(70 + who.0), Action::Tune { to: Some(1) }).unwrap();
    }
    p.log.clear();
    for (i, channel) in [Channel::Nearby, Channel::Radio(1)].into_iter().enumerate() {
        p.game.request(BOB, TxId(i as u128), Action::Say { channel, text: "hey".into() }).unwrap();
    }
    p.listen();
    let said = |e: &GameEvent| matches!(e, GameEvent::Said { .. });
    assert!(!p.heard(ANN, said) && p.heard(CAT, said));
    // Nothing tells Bob that he is blocked, or whether Ann is here.
    let ann = p.who(ANN);
    let tries = |p: &mut Play| {
        [
            SocialAsk::Invite(Whom::Known(ann)),
            SocialAsk::Befriend(Whom::Named("Ann".into())),
            SocialAsk::Block { who: Whom::Named("Ann".into()), yes: false },
        ]
        .map(|a| p.ask(BOB, a))
    };
    p.log.clear();
    let here = tries(&mut p);
    assert_eq!(here, [Ok(()); 3]);
    p.run(60);
    assert!(!p.heard(ANN, |e| matches!(e, GameEvent::Social(_))) && p.circles[&ANN].asking.is_empty());
    p.game.quit(ANN);
    p.run(60);
    assert_eq!(tries(&mut p), here);
}

#[test]
fn someone_blocked_is_not_heard_speaking_either_way() {
    let mut p = three(&MemoryStorage::new());
    let ship = p.ship(ANN).1;
    for (i, (who, _)) in ALL.into_iter().enumerate() {
        p.game.request(who, TxId(500 + i as u128), Action::LeaveSeat).unwrap();
        let pos = DVec3::new(-1.0, -2.05, -9.0 + 2.0 * i as f64);
        p.game.move_person(who, Pose { frame: FrameId::Interior(ship), pos, rot: DQuat::IDENTITY });
    }
    p.run(30);
    let hear = |p: &Play, who| {
        let mut to = p.game.hearing(&[who])[&who].1.clone();
        to.sort();
        to
    };
    assert_eq!((hear(&p, ANN), hear(&p, BOB)), (vec![BOB, CAT], vec![ANN, CAT]));
    p.ask(ANN, SocialAsk::Block { who: Whom::Named("Bob".into()), yes: true }).unwrap();
    p.run(30);
    assert_eq!((hear(&p, ANN), hear(&p, BOB), hear(&p, CAT)), (vec![CAT], vec![CAT], vec![ANN, BOB]));
}

#[test]
fn blocking_someone_in_the_party_takes_them_out_and_hides_you_from_them() {
    let mut p = three(&MemoryStorage::new());
    p.party(ANN, BOB, "Bob");
    p.party(ANN, CAT, "Cat");
    p.ask(ANN, SocialAsk::Lend(true)).unwrap();
    p.ask(ANN, SocialAsk::Block { who: Whom::Named("Bob".into()), yes: true }).unwrap();
    p.run(60);
    assert_eq!(p.game.crew(ANN), [ANN, CAT]);
    assert!(p.crews[&BOB].is_empty() && p.circles[&BOB].parties.is_empty());

    // Cat may not bring them together again, neither in one party nor in two.
    p.ask(ANN, SocialAsk::Lead(p.who(CAT))).unwrap();
    p.ask(CAT, SocialAsk::Invite(Whom::Named("Bob".into()))).unwrap();
    p.run(30);
    let party = p.circles[&BOB].invites[0].id;
    assert_eq!(p.ask(BOB, SocialAsk::AnswerParty { party, yes: true }), Err(Refusal::Gone));
    let dan = AccountId(1003);
    p.game.join(dan, "Dan").unwrap();
    p.party(dan, BOB, "Bob");
    p.ask(CAT, SocialAsk::Link(Whom::Named("Dan".into()))).unwrap();
    p.ask(dan, SocialAsk::AnswerLink(true)).unwrap();
    p.run(60);
    let ann = p.who(ANN);
    let cat = p.who(CAT);
    assert!(p.crews[&BOB].iter().any(|w| w.who == cat) && p.crews[&BOB].iter().all(|w| w.who != ann));
    let shown = p.circles[&BOB].parties.iter().flat_map(|c| &c.members).find(|m| m.who == ann).unwrap();
    assert_eq!(shown.body, None);

    // The leading party hears when one that follows it ends.
    assert_eq!(p.circles[&CAT].parties.len(), 2);
    p.ask(BOB, SocialAsk::LeaveParty).unwrap();
    p.run(60);
    assert_eq!(p.circles[&CAT].parties.len(), 1);
}

#[test]
fn asking_again_and_again_pops_up_once_and_lapses() {
    let mut p = three(&MemoryStorage::new());
    p.log.clear();
    let ann = p.who(ANN);
    for _ in 0..2 {
        p.ask(BOB, SocialAsk::Invite(Whom::Named("Ann".into()))).unwrap();
        p.ask(BOB, SocialAsk::Befriend(Whom::Known(ann))).unwrap();
        p.ask(BOB, SocialAsk::Unfriend(ann)).unwrap();
        p.ask(BOB, SocialAsk::LeaveParty).unwrap();
    }
    assert_eq!(p.log.iter().filter(|(a, e)| *a == ANN && matches!(e, GameEvent::Social(SocialNews::Asked { .. }))).count(), 1);
    p.party(CAT, BOB, "Bob");
    p.ask(CAT, SocialAsk::Invite(Whom::Named("Ann".into()))).unwrap();
    p.run(60);
    assert_eq!(p.circles[&ANN].invites.iter().map(|i| i.by).collect::<Vec<_>>(), [p.who(CAT)]);
    p.game.set_now(1_000 + 200);
    p.run(60);
    assert!(p.circles[&ANN].invites.is_empty() && p.game.crew(CAT).len() == 2);
}

#[test]
fn a_request_that_worked_still_works_when_sent_again() {
    let mut p = three(&MemoryStorage::new());
    p.party(ANN, BOB, "Bob");
    p.ask_as(BOB, 9, SocialAsk::LeaveParty).unwrap();
    p.ask_as(BOB, 9, SocialAsk::LeaveParty).unwrap();
    assert_eq!(p.ask(BOB, SocialAsk::LeaveParty), Err(Refusal::Gone));
}

#[test]
fn a_member_who_left_is_not_blamed_for_the_leaders_jobs() {
    let mut p = three(&MemoryStorage::new());
    p.party(ANN, BOB, "Bob");
    p.game.offer_all_work(true);
    p.game.give(TxId(77), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 5_000));
    let offer = p.game.jobs().offers(ANN).into_iter().find(|o| o.def == "courier_cake_for_pim").unwrap().id;
    p.game.request(ANN, TxId(1), Action::AcceptJob { offer }).unwrap();
    p.ask(BOB, SocialAsk::LeaveParty).unwrap();
    p.game.request(ANN, TxId(2), Action::AbandonJob { job: offer }).unwrap();
    let trust = |who| p.game.jobs().player(who).unwrap().trust.len();
    assert_eq!((trust(ANN), trust(BOB)), (1, 0));
}

#[test]
fn a_new_account_cannot_give_money_away_through_a_company() {
    let mut p = three(&MemoryStorage::new());
    p.game.give(TxId(77), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 20_000));
    assert_eq!(p.ask(ANN, SocialAsk::Found { name: "Mule".into(), tag: "MULE".into() }), Err(Refusal::NotAllowed));
}

#[test]
fn a_company_tells_its_readers_and_loses_no_deposit() {
    let disk = MemoryStorage::new();
    let mut p = settled_ann(&disk);
    p.ask(ANN, SocialAsk::Found { name: "Lamp".into(), tag: "LAMP".into() }).unwrap();
    for name in ["Bob", "Cat"] {
        p.ask(ANN, SocialAsk::Recruit(Whom::Named(name.into()))).unwrap();
    }
    p.run(30);
    let company = p.circles[&BOB].offers[0].id;
    p.ask(CAT, SocialAsk::Block { who: Whom::Known(p.circles[&CAT].offers[0].by), yes: true }).unwrap();
    assert!(p.circles[&CAT].offers.is_empty(), "blocking takes away what they asked");
    p.ask(BOB, SocialAsk::AnswerCompany { company, yes: true }).unwrap();
    p.run(60);

    let changed = |e: &GameEvent| matches!(e, GameEvent::Social(SocialNews::CompanyChanged));
    p.ask(ANN, SocialAsk::ShowCompany).unwrap();
    p.log.clear();
    p.game.quit(BOB);
    p.run(90);
    assert_eq!(p.log.iter().filter(|(a, e)| *a == ANN && changed(e)).count(), 1);
    // Many asks in one second are answered twice at most.
    p.log.clear();
    (0..10).for_each(|_| p.ask(ANN, SocialAsk::ShowCompany).unwrap());
    p.run(60);
    assert!((1..=2).contains(&p.log.iter().filter(|(_, e)| matches!(e, GameEvent::Social(SocialNews::Company(_)))).count()));

    // The save worked but the server could not tell, and Ann pays in before anything else happens.
    p.game.set_now(1_100);
    disk.fail_after(0, Fault::AfterCommit);
    assert!(p.ask(ANN, SocialAsk::Disband).is_err());
    disk.restart();
    assert_eq!(p.ask(ANN, SocialAsk::PayIn(500)), Err(Refusal::Gone));
    p.run(60);
    assert!(p.circles[&ANN].company.is_none());
    assert_eq!(p.game.jobs().ledger().credits(tl_social::company_account(company)), 0);
}

#[test]
fn a_lent_ship_is_flown_by_the_party_and_given_back_on_the_ground() {
    let mut p = three(&MemoryStorage::new());
    let (_, ship) = p.ship(ANN);
    let sit = |p: &mut Play| {
        let r = p.game.request(BOB, TxId(rand::random()), Action::Interact { target: ship, point: PILOT.into() });
        p.listen();
        r
    };
    p.game.request(ANN, TxId(1), Action::LeaveSeat).unwrap();
    let seat = tl_sim::cabin::cabin("tern").unwrap().seat(PILOT).unwrap().pos;
    let beside = Pose { frame: FrameId::Interior(ship), pos: seat, rot: DQuat::IDENTITY };
    p.game.move_person(BOB, beside);
    p.game.move_person(ANN, Pose { pos: seat + DVec3::new(0.0, 0.0, 4.0), ..beside });
    p.party(ANN, BOB, "Bob");
    assert_eq!(sit(&mut p), Err(Refusal::NotAllowed));
    p.ask(ANN, SocialAsk::Lend(true)).unwrap();
    sit(&mut p).unwrap();
    p.run(60);
    let flies = |p: &Play| p.crews[&ANN].iter().any(|w| w.doing == Doing::Flying);
    assert!(flies(&p));

    // Taken back in the air: nobody is thrown out of the seat until the ship is down, unless the owner
    // is there to take it.
    let item = p.ship(ANN).0;
    let home = p.game.ship(item).unwrap().1.clone();
    p.game.ship_mut(item).unwrap().pose.pos += DVec3::Y * 3_000.0;
    let aboard = Pose { pos: seat + DVec3::new(0.0, 0.0, 4.0), ..beside };
    p.game.move_person(ANN, home.pose);
    p.run(1);
    p.ask(ANN, SocialAsk::Lend(false)).unwrap();
    p.run(60);
    assert!(!p.game.ship(item).unwrap().1.on_ground() && flies(&p));
    *p.game.ship_mut(item).unwrap() = home;
    p.run(90);
    assert!(!flies(&p));
    assert_eq!(sit(&mut p), Err(Refusal::NotAllowed));

    p.ask(ANN, SocialAsk::Lend(true)).unwrap();
    sit(&mut p).unwrap();
    p.game.ship_mut(item).unwrap().pose.pos += DVec3::Y * 3_000.0;
    p.game.move_person(ANN, aboard);
    p.run(1);
    p.ask(ANN, SocialAsk::Lend(false)).unwrap();
    p.run(60);
    assert!(!p.game.ship(item).unwrap().1.on_ground() && !flies(&p));
}

#[test]
fn someone_who_stays_away_leaves_the_party_also_after_a_restart() {
    let disk = MemoryStorage::new();
    let mut p = three(&disk);
    p.party(ANN, BOB, "Bob");
    p.party(ANN, CAT, "Cat");
    drop(p);
    let mut p = open(&disk, true);
    p.game.join(ANN, "Ann").unwrap();
    p.game.join(CAT, "Cat").unwrap();
    p.run(30);
    let card = &p.circles[&ANN].parties[0];
    assert_eq!(card.members.iter().map(|m| (m.name.as_str(), m.body.is_some())).collect::<Vec<_>>(), [("Ann", true), ("Bob", false), ("Cat", true)]);
    p.game.set_now(1_000 + 299);
    p.run(30);
    assert_eq!(p.circles[&ANN].parties[0].members.len(), 3);
    p.game.set_now(1_000 + 400);
    p.run(30);
    assert_eq!(p.circles[&ANN].parties[0].members.len(), 2);
}

#[test]
fn a_company_keeps_its_money_through_a_crash_and_a_repeated_request() {
    let disk = MemoryStorage::new();
    let mut p = settled_ann(&disk);
    let had = p.game.jobs().ledger().credits(ANN);
    p.ask(ANN, SocialAsk::Found { name: "Lamp & Line".into(), tag: "LAMP".into() }).unwrap();
    let fee = tl_social::Rules::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap().company.founding_fee;
    assert!(p.heard(ANN, |e| *e == GameEvent::Paid { amount: -fee, balance: had - fee }));
    p.ask(ANN, SocialAsk::Recruit(Whom::Named("Bob".into()))).unwrap();
    p.run(30);
    let company = p.circles[&BOB].offers[0].id;
    p.ask(BOB, SocialAsk::AnswerCompany { company, yes: true }).unwrap();
    p.run(30);
    assert_eq!(p.circles[&BOB].company.as_ref().unwrap().tag, "LAMP");
    // A lowest rank cannot take money, and a new account can only give a little.
    let bob = p.who(BOB);
    p.game.give(TxId(79), &Entry::credits(Holder::wallet(MINT), Holder::wallet(BOB), 20_000));
    assert_eq!(p.ask(BOB, SocialAsk::PayOut { to: bob, amount: 1 }), Err(Refusal::NotAllowed));
    assert_eq!(p.ask(BOB, SocialAsk::PayIn(15_000)), Err(Refusal::NotAllowed));
    let bank = |p: &mut Play| {
        p.log.clear();
        p.ask(ANN, SocialAsk::ShowCompany).unwrap();
        p.log.iter().find_map(|(_, e)| if let GameEvent::Social(SocialNews::Company(c)) = e { Some(c.clone()) } else { None }).unwrap().unwrap()
    };
    assert_eq!(bank(&mut p).bank, fee);
    for _ in 0..2 {
        p.ask_as(ANN, 5, SocialAsk::PayOut { to: bob, amount: 100 }).unwrap();
    }
    p.ask_as(ANN, 6, SocialAsk::PayIn(50)).unwrap();
    drop(p);
    let mut p = three(&disk);
    p.ask_as(ANN, 5, SocialAsk::PayOut { to: bob, amount: 100 }).unwrap();
    let card = bank(&mut p);
    assert_eq!((card.bank, card.members.len()), (fee - 50, 2));

    p.ask(ANN, SocialAsk::Disband).unwrap();
    p.run(30);
    assert!(p.circles[&BOB].company.is_none() && p.circles[&ANN].company.is_none());
}

#[test]
fn requests_are_limited_and_must_name_someone_real() {
    let mut p = three(&MemoryStorage::new());
    assert_eq!(p.ask(ANN, SocialAsk::Befriend(Whom::Known(Who(5)))), Err(Refusal::Gone));
    assert_eq!(p.ask(ANN, SocialAsk::Befriend(Whom::Near(EntityId(9_999)))), Err(Refusal::Gone));
    assert_eq!(p.ask(ANN, SocialAsk::Befriend(Whom::Named("Nobody".into()))), Err(Refusal::Gone));
    let twin = AccountId(1003);
    p.game.join(twin, "bob").unwrap();
    p.run(30);
    assert_eq!(p.ask(ANN, SocialAsk::Befriend(Whom::Named("Bob".into()))), Ok(()));
    p.run(30);
    assert!(p.circles[&twin].asking.is_empty() && p.circles[&BOB].asking.len() == 1, "the one who had the name first");
    let last = (0..20).map(|i| p.ask(ANN, SocialAsk::Lend(i % 2 == 0))).last().unwrap();
    assert_eq!(last, Err(Refusal::Busy));
}

#[test]
fn a_job_pays_everyone_in_the_party_who_is_here() {
    let mut p = three(&MemoryStorage::new());
    p.party(ANN, BOB, "Bob");
    p.party(ANN, CAT, "Cat");
    let (ann, bob, cat) = (p.who(ANN), p.who(BOB), p.who(CAT));
    p.ask(ANN, SocialAsk::Split(vec![(ann, 2), (bob, 1), (cat, 1)])).unwrap();
    p.game.quit(CAT);
    p.game.offer_all_work(true);
    p.game.give(TxId(77), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 5_000));
    let offers = p.game.jobs().offers(ANN);
    let sign = |p: &mut Play, def: &str| {
        let offer = offers.iter().find(|o| o.def == def).unwrap_or_else(|| panic!("{def} is not in {offers:?}")).id;
        p.game.request(ANN, TxId(rand::random()), Action::AcceptJob { offer }).unwrap();
        p.game.jobs().job(offer).unwrap().crew.iter().map(|m| (m.who, m.weight)).collect::<Vec<_>>()
    };
    assert_eq!(sign(&mut p, "courier_cake_for_pim"), [(ANN, 2), (BOB, 1)]);
    let gift = &p.game.jobs().content().jobs["first_delivery"];
    assert!(gift.paid_by_mint);
    assert_eq!(sign(&mut p, "first_delivery"), [(ANN, 1)], "one-off pay is not shared");
}

// Mentors

const MINUTE: u64 = 60;

/// Ten seconds of the clock go by with every second of the game, so that a lesson does not take all day.
fn wait(p: &mut Play, now: &mut u64, seconds: u64) {
    for _ in 0..seconds / 10 {
        *now += 10;
        p.game.set_now(*now);
        p.run(30);
    }
}

/// Ann knows the game and teaches, Bob asked for a mentor, and she sits beside him in his ship.
fn lesson(disk: &MemoryStorage) -> Play {
    let mut p = settled_ann(disk);
    p.ask(BOB, SocialAsk::AskMentor(true)).unwrap();
    assert!(p.circles[&BOB].lessons.asking && p.circles[&ANN].lessons.waiting.is_empty(), "nobody teaches yet");
    assert_eq!(p.ask(CAT, SocialAsk::Teach(true)), Err(Refusal::NotAllowed), "Cat is new herself");
    assert_eq!(p.ask(ANN, SocialAsk::AskMentor(true)), Err(Refusal::NotAllowed), "Ann is not");
    p.ask(ANN, SocialAsk::Teach(true)).unwrap();
    assert_eq!(p.circles[&ANN].lessons.waiting.iter().map(|c| c.name.as_str()).collect::<Vec<_>>(), ["Bob"]);
    assert!(p.circles[&CAT].lessons.waiting.is_empty());
    sit_beside(&mut p, ANN, BOB);
    p.run(60);
    p
}

fn sit_beside(p: &mut Play, guest: AccountId, owner: AccountId) {
    let ship = p.ship(owner).1;
    let cabin = tl_sim::cabin::cabin("tern").unwrap();
    let seat = cabin.seats.iter().find(|s| s.name != PILOT).unwrap();
    p.game.move_person(guest, Pose { frame: FrameId::Interior(ship), pos: seat.pos, rot: DQuat::IDENTITY });
    p.game.request(guest, TxId(rand::random()), Action::Interact { target: ship, point: seat.name.clone() }).unwrap();
}

fn lessons(p: &Play, who: AccountId) -> Vec<LessonNews> {
    p.log.iter().filter(|l| l.0 == who).filter_map(|l| if let GameEvent::Social(SocialNews::Lesson(n)) = &l.1 { Some(n.clone()) } else { None }).collect()
}

#[test]
fn a_lesson_begins_in_the_spare_seat_and_earns_a_look_after_twenty_minutes() {
    let disk = MemoryStorage::new();
    let (mut p, mut now) = (lesson(&disk), 1_000);
    assert_eq!(lessons(&p, ANN), [LessonNews::Began { with: "Bob".into(), teaching: true, minutes: 20 }]);
    assert_eq!(lessons(&p, BOB), [LessonNews::Began { with: "Ann".into(), teaching: false, minutes: 20 }]);
    let card = p.circles[&BOB].lessons.now.clone().unwrap();
    assert_eq!((card.with.name.as_str(), card.teaching, card.counts), ("Ann", false, false));
    assert!(p.circles[&ANN].lessons.waiting.is_empty() && !p.circles[&BOB].lessons.asking);
    let ann = p.who(ANN);
    assert_eq!(p.ask(BOB, SocialAsk::Rate { who: ann, stars: 5 }), Err(Refusal::NotAllowed), "not before it was a lesson");
    wait(&mut p, &mut now, 20 * MINUTE + 10);
    assert!(p.circles[&ANN].lessons.now.as_ref().unwrap().counts);
    p.ask(BOB, SocialAsk::EndLesson).unwrap();
    p.run(30);
    assert!(lessons(&p, ANN).ends_with(&[LessonNews::Counts { with: "Bob".into(), teaching: true }, LessonNews::Earned { look: "patch_first_lesson".into() }, LessonNews::Over { with: "Bob".into(), teaching: true, counted: true }]), "{:?}", lessons(&p, ANN));
    let mine = &p.circles[&ANN].lessons;
    assert_eq!((mine.students, mine.looks.as_slice(), mine.now.is_none(), mine.stars), (1, &["patch_first_lesson".to_string()][..], true, None));
    p.ask(BOB, SocialAsk::Rate { who: ann, stars: 5 }).unwrap();
    assert_eq!(p.circles[&BOB].lessons.mentors.iter().map(|m| (m.name.as_str(), m.stars)).collect::<Vec<_>>(), [("Ann", Some(5))]);
    assert_eq!(p.circles[&ANN].lessons.stars, None, "one rating stays private");

    // She puts it on, and Bob sees it. He cannot wear one himself.
    let patch = |on| SocialAsk::WearLook { look: "patch_first_lesson".into(), on };
    assert_eq!(p.ask(BOB, patch(true)), Err(Refusal::NotAllowed));
    let body = p.log.iter().find_map(|l| if let GameEvent::Seated { who, .. } = &l.1 { Some(*who) } else { None }).unwrap();
    let seen = |p: &Play, by| {
        let all = p.log.iter().filter(|l| l.0 == by).filter_map(|l| if let GameEvent::Social(SocialNews::Wears { who, looks }) = &l.1 { Some((*who, looks.clone())) } else { None });
        all.collect::<Vec<_>>()
    };
    assert!(seen(&p, BOB).is_empty());
    p.ask(ANN, patch(true)).unwrap();
    p.run(2);
    let on = (body, vec!["patch_first_lesson".to_string()]);
    assert_eq!((seen(&p, BOB), seen(&p, ANN)), (vec![on.clone()], vec![on.clone()]));
    assert_eq!(p.circles[&ANN].lessons.wears, on.1);

    // Whoever comes to see her later hears it too, and after a restart it is still on.
    p.game.save();
    drop(p);
    let mut p = three(&disk);
    p.run(30);
    let hers = seen(&p, ANN);
    let body = hers.last().unwrap().0;
    assert_eq!((hers, seen(&p, BOB)), (vec![(body, on.1.clone())], vec![(body, on.1)]));
    p.ask(ANN, patch(false)).unwrap();
    p.run(2);
    assert_eq!(seen(&p, BOB).last(), Some(&(body, vec![])));
}

#[test]
fn a_lesson_ends_when_the_two_part_and_that_time_does_not_count() {
    let disk = MemoryStorage::new();
    let (mut p, mut now) = (lesson(&disk), 1_000);
    wait(&mut p, &mut now, 19 * MINUTE);
    // Ann goes home. Two minutes later it is over, a little short of twenty.
    let far = Pose { frame: FrameId::Body(tl_world::body::VANTRY), pos: DVec3::new(0.0, 900.0, 0.0), rot: DQuat::IDENTITY };
    p.game.move_person(ANN, far);
    wait(&mut p, &mut now, MINUTE);
    assert!(p.circles[&BOB].lessons.now.is_some(), "she may come back");
    wait(&mut p, &mut now, 2 * MINUTE);
    assert_eq!(lessons(&p, BOB).last(), Some(&LessonNews::Over { with: "Ann".into(), teaching: false, counted: false }));
    assert!(p.circles[&ANN].lessons.looks.is_empty());
}

#[test]
fn a_server_that_stopped_forgets_the_time() {
    let disk = MemoryStorage::new();
    let (mut p, mut now) = (lesson(&disk), 1_000);
    wait(&mut p, &mut now, 15 * MINUTE);
    p.game.save();
    drop(p);
    // Both are still in their seats, so it begins afresh.
    let (mut p, mut now) = (three(&disk), 5_000);
    p.game.set_now(now);
    p.run(30);
    assert_eq!(lessons(&p, ANN), [LessonNews::Began { with: "Bob".into(), teaching: true, minutes: 20 }]);
    wait(&mut p, &mut now, 10 * MINUTE);
    p.ask(BOB, SocialAsk::EndLesson).unwrap();
    assert_eq!(lessons(&p, BOB).last(), Some(&LessonNews::Over { with: "Ann".into(), teaching: false, counted: false }));
}

#[test]
fn a_mentor_takes_no_money_from_a_student_but_may_give() {
    let disk = MemoryStorage::new();
    let mut p = settled_ann(&disk);
    p.game.market = Some(tl_market::MarketSpec::standard());
    p.game.turn_on(Preview::Trade).unwrap();
    p.ask(BOB, SocialAsk::AskMentor(true)).unwrap();
    p.ask(ANN, SocialAsk::Teach(true)).unwrap();
    let (ann, bob) = (p.body(ANN, "Ann"), p.body(BOB, "Bob"));
    sit_beside(&mut p, ANN, BOB);
    p.run(60);
    let beside = p.game.where_is(BOB).unwrap();
    p.game.move_person(ANN, Pose { pos: beside.pos + DVec3::Z, ..beside });
    p.game.vouch(BOB);
    let mut pay = |from, to, amount| p.game.request(from, TxId(rand::random()), Action::Deal(tl_core::deal::DealAsk::Pay { to, amount }));
    assert_eq!(pay(BOB, ann, 5), Err(Refusal::NotAllowed));
    assert_eq!(pay(ANN, bob, 5), Ok(()));
    // Also after the lesson, for a week.
    p.ask(ANN, SocialAsk::EndLesson).unwrap();
    assert_eq!(p.game.request(BOB, TxId(3), Action::Deal(tl_core::deal::DealAsk::Pay { to: ann, amount: 5 })), Err(Refusal::NotAllowed));
    p.game.set_now(1_000 + 9 * 86_400);
    assert_eq!(p.game.request(BOB, TxId(4), Action::Deal(tl_core::deal::DealAsk::Pay { to: ann, amount: 5 })), Ok(()));
}

/// Coming back every two minutes for a moment is no lesson.
#[test]
fn only_the_time_near_each_other_counts() {
    let disk = MemoryStorage::new();
    let (mut p, mut now) = (lesson(&disk), 1_000);
    let seat = p.game.where_is(ANN).unwrap();
    let far = Pose { frame: FrameId::Body(tl_world::body::VANTRY), pos: DVec3::new(0.0, 900.0, 0.0), rot: DQuat::IDENTITY };
    for _ in 0..16 {
        p.game.move_person(ANN, far);
        wait(&mut p, &mut now, 100);
        p.game.move_person(ANN, seat);
        wait(&mut p, &mut now, 10);
    }
    let card = p.circles[&BOB].lessons.now.clone().expect("never two minutes apart");
    assert!(!card.counts, "half an hour on the clock, three minutes together");
}

#[test]
fn no_lesson_while_one_still_owes_the_other_for_work() {
    let disk = MemoryStorage::new();
    let mut p = settled_ann(&disk);
    p.party(ANN, BOB, "Bob");
    p.game.offer_all_work(true);
    let offer = p.game.jobs().offers(ANN).into_iter().find(|o| o.def == "courier_cake_for_pim").unwrap().id;
    p.game.request(ANN, TxId(rand::random()), Action::AcceptJob { offer }).unwrap();
    let job = p.game.jobs().jobs_of(BOB).next().expect("Bob shares it").id;
    p.ask(BOB, SocialAsk::AskMentor(true)).unwrap();
    p.ask(ANN, SocialAsk::Teach(true)).unwrap();
    sit_beside(&mut p, ANN, BOB);
    p.run(150);
    assert_eq!(lessons(&p, ANN), [LessonNews::NotYet { with: "Bob".into(), teaching: true }], "said once");
    p.game.request(ANN, TxId(rand::random()), Action::AbandonJob { job }).unwrap();
    p.run(60);
    assert!(matches!(lessons(&p, BOB).last(), Some(LessonNews::Began { .. })));
}

#[test]
fn a_mentor_does_not_search_the_pack_of_a_student() {
    let disk = MemoryStorage::new();
    let floor = tl_sim::scene()[0].out(DVec3::new(-15.0, 0.02, 5.0), DQuat::IDENTITY);
    let pack = serde_json::json!({ "owner": BOB, "name": "Bob", "pose": floor, "since": 1_000, "pack": { "pouch": { "belt": [], "pack": [], "loose": [] }, "thrown": {}, "dressings": 2 } });
    let mut l = Ledger::open(disk.clone()).unwrap();
    l.commit(Batch { tx: TxId(5), entries: vec![], records: vec![RecordChange::put("remains", "x", serde_json::to_vec(&pack).unwrap())] }).unwrap();
    drop(l);
    let mut p = lesson(&disk);
    p.game.turn_on(Preview::Fight).unwrap();
    for (who, name) in ALL {
        p.game.join(who, name).unwrap();
    }
    p.run(5);
    let id = p.game.fighting().unwrap().others().find(|o| matches!(o.1, EntityKind::Pack { .. })).expect("a pack").0;
    let search = |p: &mut Play, who| p.game.request(who, TxId(rand::random()), Action::Fight(tl_core::fight::FightAction::Search { who: id }));
    p.game.request(ANN, TxId(6), Action::LeaveSeat).unwrap();
    for who in [ANN, CAT] {
        p.game.request(who, TxId(rand::random()), Action::LeaveSeat).ok();
        p.game.move_person(who, floor);
    }
    p.run(2);
    assert_eq!(search(&mut p, ANN), Err(Refusal::NotAllowed));
    assert_eq!(search(&mut p, CAT), Ok(()));
}

/// Bob presses a pump beside Ann's ship, and the button for repairs in it.
#[test]
fn a_student_does_not_pay_for_the_ship_of_their_mentor() {
    let disk = MemoryStorage::new();
    let mut p = lesson(&disk);
    p.party(ANN, BOB, "Bob");
    p.ask(ANN, SocialAsk::Lend(true)).unwrap();
    p.game.turn_on(Preview::Combat).unwrap();
    let (ship, item) = (p.ship(ANN).1, p.ship(ANN).0);
    p.game.request(BOB, TxId(rand::random()), Action::LeaveSeat).unwrap();
    p.game.move_person(BOB, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 0.3, -11.0), rot: DQuat::IDENTITY });
    let repair = |p: &mut Play| p.game.request(BOB, TxId(rand::random()), Action::Combat(tl_combat::encode(&tl_combat::Ask::Repair)));
    assert_eq!(repair(&mut p), Err(Refusal::NotAllowed));

    let hangar = tl_sim::scene().iter().find(|b| b.name == "corrin_hangar").unwrap();
    let desk = hangar.place.point("term_ship").unwrap().at;
    let out = |x: DVec3| Pose { frame: hangar.pose.frame, pos: hangar.pose.pos + hangar.pose.rot * x, rot: hangar.pose.rot };
    p.game.move_person(BOB, out(desk + DVec3::Y * 0.02));
    // Only Ann's ship is near.
    let bobs = p.ship(BOB).0;
    p.game.ship_mut(bobs).unwrap().pose.pos += DVec3::Y * 5_000.0;
    let here = out(desk + DVec3::Z * 10.0).pos;
    let s = p.game.ship_mut(item).unwrap();
    (s.pose.pos, s.fuel) = (here, s.fuel / 2.0);
    let target = p.game.building_named("corrin_hangar").unwrap();
    let fill = |p: &mut Play| p.game.request(BOB, TxId(rand::random()), Action::Interact { target, point: "term_ship".into() });
    assert_eq!(fill(&mut p), Err(Refusal::TooFar), "as if it were not there");
    p.game.set_now(1_000 + 9 * 86_400);
    p.ask(BOB, SocialAsk::EndLesson).unwrap();
    p.game.set_now(1_000 + 18 * 86_400);
    assert_eq!(fill(&mut p), Ok(()), "between friends it is fine");
}

/// Nothing that someone is told may tell them that whoever blocked them is here.
#[test]
fn someone_blocked_cannot_tell_who_is_here() {
    let disk = MemoryStorage::new();
    let mut p = settled_ann(&disk);
    p.ask(ANN, SocialAsk::Found { name: "Lamp".into(), tag: "LAMP".into() }).unwrap();
    for (who, name) in [(BOB, "Bob"), (CAT, "Cat")] {
        p.ask(ANN, SocialAsk::Recruit(Whom::Named(name.into()))).unwrap();
        p.run(30);
        let company = p.circles[&who].offers[0].id;
        p.ask(who, SocialAsk::AnswerCompany { company, yes: true }).unwrap();
    }
    p.ask(BOB, SocialAsk::Block { who: Whom::Named("Cat".into()), yes: true }).unwrap();
    let online = |p: &mut Play, by: AccountId| {
        p.log.clear();
        p.game.set_now(rand::random::<u32>().into());
        p.ask(by, SocialAsk::ShowCompany).unwrap();
        let card = p.log.iter().find_map(|l| if let GameEvent::Social(SocialNews::Company(Some(c))) = &l.1 { Some(c.clone()) } else { None }).unwrap();
        card.members.iter().filter(|m| m.online).map(|m| m.name.clone()).collect::<Vec<_>>()
    };
    assert_eq!(online(&mut p, CAT), ["Ann", "Cat"]);
    assert_eq!(online(&mut p, ANN), ["Ann", "Bob", "Cat"]);

    p.log.clear();
    p.game.leave(BOB);
    p.game.join(BOB, "Bob").unwrap();
    p.run(1);
    p.game.join(CAT, "Cat").unwrap();
    p.run(1);
    let names = |who| -> Vec<Vec<String>> {
        p.log.iter().filter(|l| l.0 == who).filter_map(|l| if let GameEvent::Here { players, .. } = &l.1 { Some(players.iter().map(|x| x.name.clone()).collect()) } else { None }).collect()
    };
    assert!(names(ANN).iter().any(|n| n.len() == 3));
    assert_eq!(names(CAT), [["Ann", "Cat"]], "only of herself, and without Bob");

    // Asked to his face or by name, it is the same as for somebody who is away.
    let bob = Whom::Named("Bob".into());
    let here = p.ask(CAT, SocialAsk::Invite(bob.clone()));
    p.game.quit(BOB);
    p.run(200);
    assert_eq!(here, p.ask(CAT, SocialAsk::Invite(bob)));
}

fn loans(p: &Play, who: AccountId) -> Vec<LoanNews> {
    p.log.iter().filter(|l| l.0 == who).filter_map(|l| if let GameEvent::Social(SocialNews::Loan(n)) = &l.1 { Some(n.clone()) } else { None }).collect()
}

/// Bob at the controls of Ann's ship, three kilometres up, and Ann outside where it stood.
fn lent(disk: &MemoryStorage) -> Play {
    let mut p = three(disk);
    let (item, ship) = p.ship(ANN);
    p.party(ANN, BOB, "Bob");
    p.ask(ANN, SocialAsk::Lend(true)).unwrap();
    p.game.request(ANN, TxId(1), Action::LeaveSeat).unwrap();
    let seat = tl_sim::cabin::cabin("tern").unwrap().seat(PILOT).unwrap().pos;
    p.game.move_person(BOB, Pose { frame: FrameId::Interior(ship), pos: seat, rot: DQuat::IDENTITY });
    p.game.request(BOB, TxId(2), Action::Interact { target: ship, point: PILOT.into() }).unwrap();
    let home = p.game.ship(item).unwrap().1.pose;
    p.game.move_person(ANN, home);
    p.game.ship_mut(item).unwrap().pose.pos += DVec3::Y * 3_000.0;
    p.run(60);
    p
}

#[test]
fn a_borrower_who_does_not_land_is_towed_in() {
    let mut p = lent(&MemoryStorage::new());
    let item = p.ship(ANN).0;
    let late = tl_server::game::loans::LAND_BY;
    p.game.set_now(1_000 + 2 * late);
    p.run(60);
    assert!(loans(&p, BOB).is_empty() && !p.game.ship(item).unwrap().1.on_ground(), "lent is lent");
    p.game.set_now(5_000);
    p.ask(ANN, SocialAsk::Lend(false)).unwrap();
    p.run(60);
    let over = LoanNews::Over { owner: "Ann".into(), minutes: 10 };
    assert_eq!((loans(&p, BOB), loans(&p, ANN)), (vec![over.clone()], vec![]));
    p.game.set_now(5_000 + late - 1);
    p.run(60);
    assert!(!p.game.ship(item).unwrap().1.on_ground());
    let money = |p: &Play| [ANN, BOB].map(|a| p.game.jobs().ledger().credits(a));
    let had = money(&p);
    p.game.set_now(5_000 + late);
    p.run(90);
    assert!(p.game.ship(item).unwrap().1.on_ground());
    assert_eq!(loans(&p, BOB), [over, LoanNews::Towed { owner: "Ann".into(), yours: false }]);
    assert_eq!(loans(&p, ANN), [LoanNews::Towed { owner: "Ann".into(), yours: true }]);
    assert!(money(&p)[0] == had[0] && money(&p)[1] < had[1], "who kept it pays: {had:?} {:?}", money(&p));
    let ship = p.ship(ANN).1;
    assert_eq!(p.game.request(BOB, TxId(7), Action::Interact { target: ship, point: PILOT.into() }), Err(Refusal::NotAllowed), "and is out of the seat");
}

#[test]
fn a_ship_that_a_borrower_left_far_away_can_be_towed_also_after_a_restart() {
    let disk = MemoryStorage::new();
    let mut p = lent(&disk);
    let item = p.ship(ANN).0;
    p.game.give(TxId(77), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 2_000));
    let tow = |p: &mut Play| p.game.request(ANN, TxId(rand::random()), Action::Say { channel: Channel::Nearby, text: "/tow".into() });
    assert_eq!(tow(&mut p), Err(Refusal::NotAllowed), "not with Bob in it");
    p.game.quit(BOB);
    p.run(200);
    p.game.save();
    drop(p);
    let mut p = open(&disk, true);
    p.game.join(ANN, "Ann").unwrap();
    p.run(30);
    assert!(!p.game.ship(item).unwrap().1.on_ground());
    tow(&mut p).unwrap();
    p.run(60);
    assert!(p.game.ship(item).unwrap().1.on_ground());
}

/// A company's bank counts as giving money away, however often it is filled and whoever takes it out.
#[test]
fn a_new_member_fills_the_bank_no_faster_than_they_may_give() {
    let mut p = settled_ann(&MemoryStorage::new());
    p.ask(ANN, SocialAsk::Found { name: "Lamp".into(), tag: "LAMP".into() }).unwrap();
    p.ask(ANN, SocialAsk::Recruit(Whom::Named("Bob".into()))).unwrap();
    p.run(30);
    let company = p.circles[&BOB].offers[0].id;
    p.ask(BOB, SocialAsk::AnswerCompany { company, yes: true }).unwrap();
    let day = tl_jobs::NEW_ACCOUNT_DAILY;
    p.game.give(TxId(79), &Entry::credits(Holder::wallet(MINT), Holder::wallet(BOB), 10 * day));
    assert_eq!(p.ask(BOB, SocialAsk::PayIn(1)), Err(Refusal::NotAllowed), "nothing before a first job");
    p.game.vouch(BOB);
    p.ask(BOB, SocialAsk::PayIn(day)).unwrap();
    assert_eq!(p.ask(BOB, SocialAsk::PayIn(1)), Err(Refusal::NotAllowed));
    assert_eq!(p.ask(BOB, SocialAsk::PayIn(-5)), Err(Refusal::Invalid));
    let bob = p.who(BOB);
    assert_eq!(p.ask(BOB, SocialAsk::PayOut { to: bob, amount: 1 }), Err(Refusal::NotAllowed), "nor takes any out");
}
