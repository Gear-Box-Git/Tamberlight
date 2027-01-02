//! Who hears whom on each channel, in speech and in text, without a network. `online.rs` has four players
//! on a real one.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, social::*, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, Entry, Holder, Ledger, MemoryStorage, RecordChange, MINT};
use tl_net::voice::{Over, Talking};
use tl_server::{
    game::{Game, Start},
    preview::Preview,
};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const CAT: AccountId = AccountId(1002);
const DAN: AccountId = AccountId(1003);
const ALL: [(AccountId, &str); 4] = [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat"), (DAN, "Dan")];

struct Play {
    game: Game<MemoryStorage>,
    log: Vec<(AccountId, GameEvent)>,
}

/// Four people online, each in their own ship, out of each other's sight.
fn four(social: bool) -> Play {
    play(&MemoryStorage::new(), social)
}

/// The same, with this one rich and experienced enough to found a company.
fn four_and_a_head(head: AccountId) -> Play {
    let disk = MemoryStorage::new();
    let mut p = play(&disk, true);
    p.game.give(TxId(77), &Entry::credits(Holder::wallet(MINT), Holder::wallet(head), 200_000));
    p.game.save();
    drop(p);
    let mut l = Ledger::open(disk.clone()).unwrap();
    let kind = tl_jobs::KIND_PLAYER;
    let records = l.records(kind).unwrap().into_iter().map(|(key, was)| {
        let mut player: serde_json::Value = serde_json::from_slice(&was).unwrap();
        player["done"] = serde_json::json!({ "courier_cake_for_pim": tl_jobs::SETTLED_AFTER_JOBS });
        RecordChange::put(kind, key, serde_json::to_vec(&player).unwrap())
    });
    let records = records.collect();
    l.commit(Batch { tx: TxId(78), entries: vec![], records }).unwrap();
    drop(l);
    play(&disk, true)
}

fn play(disk: &MemoryStorage, social: bool) -> Play {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    if social {
        game.social = Some(tl_social::Rules::load(&data).unwrap());
        game.turn_on(Preview::Social).unwrap();
    }
    for (who, name) in ALL {
        game.join(who, name).unwrap();
    }
    let mut p = Play { game, log: Vec::new() };
    p.run(10);
    p
}

impl Play {
    fn run(&mut self, ticks: u32) {
        for _ in 0..ticks {
            self.game.step(|_, _| Control::None);
        }
        self.listen();
    }
    fn listen(&mut self) {
        self.log.extend(self.game.take_out().into_iter().filter_map(|(to, m)| if let ToClient::Event(e) = m { Some((to, e)) } else { None }));
    }
    fn ask(&mut self, who: AccountId, action: Action) -> Result<(), Refusal> {
        let r = self.game.request(who, TxId(rand::random()), action);
        self.listen();
        r
    }
    fn social(&mut self, who: AccountId, ask: SocialAsk) {
        self.ask(who, Action::Social(ask)).unwrap();
        self.run(30);
    }
    fn tune(&mut self, who: AccountId, to: u16) {
        self.ask(who, Action::Tune { to: Some(to) }).unwrap();
    }
    fn circle(&self, who: AccountId) -> Circle {
        let found = self.log.iter().rev().find_map(|(a, e)| match e {
            GameEvent::Social(SocialNews::Circle(c)) if *a == who => Some((**c).clone()),
            _ => None,
        });
        found.unwrap()
    }
    fn party(&mut self, leader: AccountId, other: AccountId, name: &str) {
        self.social(leader, SocialAsk::Invite(Whom::Named(name.into())));
        let party = self.circle(other).invites[0].id;
        self.social(other, SocialAsk::AnswerParty { party, yes: true });
    }
    /// Side by side in Ann's ship, two metres apart.
    fn gather(&mut self, who: &[AccountId], apart: f64) {
        let ship = self.game.ship(self.game.jobs().player(ANN).unwrap().first_ship).unwrap().0;
        for (i, a) in who.iter().enumerate() {
            let _ = self.ask(*a, Action::LeaveSeat);
            self.game.move_person(*a, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(-1.0, -2.05, -10.0 + apart * i as f64), rot: DQuat::IDENTITY });
        }
        self.run(30);
    }
    /// Who hears this person speak, and how.
    fn hears(&mut self, who: AccountId, over: Over) -> Vec<(AccountId, Channel)> {
        let mut to = self.game.on_air(&[Talking { who, over }])[&who].to.clone();
        to.sort_by_key(|(a, _)| *a);
        self.listen();
        to
    }
    /// Who gets what this person writes, besides themselves.
    fn reads(&mut self, who: AccountId, channel: Channel) -> Result<Vec<AccountId>, Refusal> {
        self.run(40);
        self.log.clear();
        self.ask(who, Action::Say { channel, text: "hey".into() })?;
        let mut to: Vec<_> = self.log.iter().filter(|(_, e)| matches!(e, GameEvent::Said { channel: c, .. } if *c == channel)).map(|(a, _)| *a).collect();
        to.sort();
        assert!(to.contains(&who), "the writer sees their own words");
        to.retain(|a| *a != who);
        Ok(to)
    }
    fn names(&self, to: AccountId) -> Vec<(EntityId, String)> {
        self.log.iter().filter(|(a, _)| *a == to).filter_map(|(_, e)| if let GameEvent::OnAir { who, name } = e { Some((*who, name.clone())) } else { None }).collect()
    }
}

fn by(channel: Channel, to: &[AccountId]) -> Vec<(AccountId, Channel)> {
    to.iter().map(|a| (*a, channel)).collect()
}

#[test]
fn a_numbered_channel_reaches_those_tuned_to_it_at_any_distance() {
    for social in [false, true] {
        let mut p = four(social);
        let (four_, five) = (Channel::Radio(4), Channel::Radio(5));
        assert_eq!(p.reads(ANN, four_), Err(Refusal::NotAllowed), "her own radio is off");
        assert_eq!(p.hears(ANN, Over::only(four_)), []);
        for (who, n) in [(ANN, 4), (BOB, 4), (CAT, 5)] {
            p.tune(who, n);
        }
        assert_eq!(p.reads(ANN, four_), Ok(vec![BOB]));
        p.log.clear();
        assert_eq!(p.hears(ANN, Over::only(four_)), by(four_, &[BOB]));
        assert_eq!(p.hears(ANN, Over::NEAR), [], "nobody is near");
        assert_eq!(p.hears(ANN, Over::only(five)), [], "she is not on that one, whatever her packets say");
        assert_eq!(p.reads(ANN, five), Err(Refusal::NotAllowed));
        for n in [0, 1000, u16::MAX] {
            assert_eq!(p.ask(ANN, Action::Tune { to: Some(n) }), Err(Refusal::Invalid));
            assert_eq!(p.reads(ANN, Channel::Radio(n)), Err(Refusal::Invalid));
            assert_eq!(p.hears(ANN, Over::only(Channel::Radio(n))), []);
        }
        p.tune(BOB, 5);
        assert_eq!(p.reads(ANN, four_), Ok(vec![]));
        assert_eq!(p.hears(BOB, Over::only(five)), by(five, &[CAT]));
        p.ask(CAT, Action::Tune { to: None }).unwrap();
        assert_eq!(p.hears(BOB, Over::only(five)), []);
        // Connecting again begins with the radio off.
        p.tune(ANN, 5);
        p.game.leave(ANN);
        assert_eq!(p.hears(BOB, Over::only(five)), []);
        p.game.join(ANN, "Ann").unwrap();
        assert_eq!(p.hears(BOB, Over::only(five)), []);
    }
}

#[test]
fn party_and_company_reach_their_own_and_nobody_else() {
    let mut p = four_and_a_head(CAT);
    for (who, _) in ALL {
        p.tune(who, 4);
    }
    p.party(ANN, BOB, "Bob");
    found(&mut p, CAT, DAN);
    assert_eq!(p.hears(ANN, Over::only(Channel::Party)), by(Channel::Party, &[BOB]));
    assert_eq!(p.reads(ANN, Channel::Party), Ok(vec![BOB]));
    assert_eq!(p.hears(CAT, Over::only(Channel::Company)), by(Channel::Company, &[DAN]));
    assert_eq!(p.reads(CAT, Channel::Company), Ok(vec![DAN]));
    // No party of hers, and no company of Ann's.
    assert_eq!(p.hears(CAT, Over::only(Channel::Party)), []);
    assert_eq!(p.hears(ANN, Over::only(Channel::Company)), []);
    assert_eq!(p.reads(ANN, Channel::Company), Err(Refusal::NotAllowed));
    p.social(DAN, SocialAsk::LeaveCompany);
    p.social(BOB, SocialAsk::LeaveParty);
    assert_eq!((p.hears(CAT, Over::only(Channel::Company)), p.hears(ANN, Over::only(Channel::Party))), (vec![], vec![]));
}

/// A company of these two.
fn found(p: &mut Play, head: AccountId, other: AccountId) {
    p.social(head, SocialAsk::Found { name: "Cat's Haulage".into(), tag: "CAT".into() });
    let name = ALL.iter().find(|a| a.0 == other).unwrap().1;
    p.social(head, SocialAsk::Recruit(Whom::Named(name.into())));
    let company = p.circle(other).offers[0].id;
    p.social(other, SocialAsk::AnswerCompany { company, yes: true });
}

#[test]
fn with_the_preview_off_only_nearby_and_numbers_are_there() {
    let mut p = four(false);
    p.gather(&[ANN, BOB], 2.0);
    for c in [Channel::Party, Channel::Company] {
        assert_eq!(p.hears(ANN, Over::only(c)), []);
        assert_eq!(p.reads(ANN, c), Err(Refusal::Invalid));
    }
    assert_eq!(p.hears(ANN, Over::NEAR), by(Channel::Nearby, &[BOB]));
    assert!(p.reads(ANN, Channel::Nearby).unwrap().contains(&BOB));
}

#[test]
fn speech_by_both_ways_reaches_each_listener_once() {
    let mut p = four(true);
    let both = Over { near: true, radio: Some(Channel::Radio(7)) };
    p.gather(&[ANN, BOB, CAT], 2.0);
    for who in [ANN, BOB, DAN] {
        p.tune(who, 7);
    }
    assert_eq!(p.hears(ANN, both), [(BOB, Channel::Nearby), (CAT, Channel::Nearby), (DAN, Channel::Radio(7))]);
    // By radio alone, someone beside her without that channel hears nothing.
    assert_eq!(p.hears(ANN, Over { near: false, ..both }), by(Channel::Radio(7), &[BOB, DAN]));
    // Further off the radio is the clearer of the two.
    p.gather(&[ANN, BOB], 12.0);
    let heard = p.hears(ANN, both);
    assert!(heard.contains(&(BOB, Channel::Radio(7))) && heard.iter().filter(|(a, _)| *a == BOB).count() == 1, "{heard:?}");
}

#[test]
fn a_block_holds_on_every_channel_both_ways() {
    let mut p = four_and_a_head(ANN);
    found(&mut p, ANN, BOB);
    p.gather(&[ANN, BOB, CAT], 2.0);
    for who in [ANN, BOB, CAT] {
        p.tune(who, 7);
    }
    let channels = [Channel::Nearby, Channel::Company, Channel::Radio(7)];
    for c in channels {
        assert!(p.hears(ANN, Over::only(c)).contains(&(BOB, c)) && p.hears(BOB, Over::only(c)).contains(&(ANN, c)), "{c:?}");
    }
    p.social(ANN, SocialAsk::Block { who: Whom::Named("Bob".into()), yes: true });
    for c in channels {
        for (who, other) in [(ANN, BOB), (BOB, ANN)] {
            assert!(!p.hears(who, Over::only(c)).iter().any(|(a, _)| *a == other), "{c:?}");
            assert!(!p.reads(who, c).unwrap().contains(&other), "{c:?}");
            p.log.clear();
            p.ask(who, Action::Spoke { channel: c, text: "hey".into() }).unwrap();
            assert!(!p.log.iter().any(|(a, e)| *a == other && matches!(e, GameEvent::Said { .. })), "{c:?}");
        }
    }
    // A block also takes them out of a party, so linked ones are all that is left to ask about there.
    assert_eq!(p.hears(ANN, Over::only(Channel::Party)), []);
}

#[test]
fn names_come_once_to_those_who_hear_a_stranger_by_radio() {
    let mut p = four(false);
    (p.tune(ANN, 4), p.tune(BOB, 4));
    p.log.clear();
    (p.hears(ANN, Over::only(Channel::Radio(4))), p.hears(ANN, Over::only(Channel::Radio(4))));
    p.reads(ANN, Channel::Radio(4)).unwrap();
    p.log.clear();
    p.hears(BOB, Over::only(Channel::Radio(4)));
    assert_eq!(p.names(ANN).iter().map(|n| &n.1[..]).collect::<Vec<_>>(), ["Bob"]);
    assert!(p.names(CAT).is_empty() && p.names(BOB).is_empty());
    p.log.clear();
    p.hears(BOB, Over::only(Channel::Radio(4)));
    assert!(p.names(ANN).is_empty(), "once is enough");
}

#[test]
fn written_speech_goes_where_the_voice_does_and_orders_nothing() {
    let mut p = four(false);
    p.gather(&[ANN, BOB], 2.0);
    p.log.clear();
    p.ask(ANN, Action::Spoke { channel: Channel::Nearby, text: "/back".into() }).unwrap();
    let got: Vec<_> = p.log.iter().filter(|(_, e)| matches!(e, GameEvent::Said { spoken: true, text, .. } if text == "/back")).map(|(a, _)| *a).collect();
    assert_eq!(got.len(), 2, "{got:?}");
    assert!(got.contains(&BOB) && got.contains(&ANN));
    assert!(!p.log.iter().any(|(_, e)| matches!(e, GameEvent::Back(_))));
}

#[test]
fn a_flood_of_words_on_a_channel_is_cut_short() {
    let mut p = four(false);
    (p.tune(ANN, 4), p.tune(BOB, 4));
    p.log.clear();
    let say = |p: &mut Play| p.ask(ANN, Action::Say { channel: Channel::Radio(4), text: "spam".into() });
    let passed = (0..100).filter(|_| say(&mut p).is_ok()).count();
    assert!((5..=10).contains(&passed), "{passed} of 100");
    assert_eq!(say(&mut p), Err(Refusal::Busy));
    p.run(60);
    assert_eq!(say(&mut p), Ok(()), "and a moment later it works again");
}

#[test]
fn nobody_is_sent_more_than_twelve_voices_and_the_party_comes_first() {
    let mut p = four(true);
    p.party(ANN, BOB, "Bob");
    let crowd: Vec<AccountId> = (0..20).map(|i| AccountId(2000 + i)).collect();
    for (i, a) in crowd.iter().enumerate() {
        p.game.join(*a, &format!("P{i}")).unwrap();
        p.tune(*a, 9);
    }
    (p.tune(ANN, 9), p.tune(DAN, 9));
    p.gather(&[ANN, CAT], 2.0);
    let air = |who, over| Talking { who, over };
    // Bob and Cat begin last, and still are heard: he is in the party, and she stands beside Ann.
    let mut talking: Vec<_> = crowd.iter().map(|a| air(*a, Over::only(Channel::Radio(9)))).collect();
    talking.extend([air(CAT, Over::NEAR), air(BOB, Over::only(Channel::Party))]);
    let out = p.game.on_air(&talking);
    let whom = |to: AccountId| talking.iter().map(|t| t.who).filter(|s| out[s].to.iter().any(|(a, _)| *a == to)).collect::<Vec<_>>();
    let ann = whom(ANN);
    assert_eq!(ann.len(), 12);
    assert!(ann.contains(&BOB) && ann.contains(&CAT) && ann[..10] == crowd[..10], "{ann:?}");
    assert_eq!(whom(DAN), crowd[..12], "who began first is heard out");
    // And one person is not sent on for ever, however many listen.
    let many: Vec<AccountId> = (0..300).map(|i| AccountId(5000 + i)).collect();
    for (i, a) in many.iter().enumerate() {
        p.game.join(*a, &format!("M{i}")).unwrap();
        p.tune(*a, 9);
    }
    assert_eq!(p.hears(DAN, Over::only(Channel::Radio(9))).len(), 200);
}
