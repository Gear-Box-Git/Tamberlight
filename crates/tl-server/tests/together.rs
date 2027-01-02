//! Friends, parties, companies and the law in a world of several copies, with no network.

use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, person::Limb, ship::PilotInput, social::*, AccountId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, Behind, Entry, Fault, Holder, Ledger, MemoryStorage, RecordChange, MINT};
use tl_match::{Limits, ShardId};
use tl_server::{cluster::{Cluster, Strangers}, game::{Game, Start}, preview::Preview};

const A: ShardId = ShardId(0);
const B: ShardId = ShardId(1);
const LIMITS: Limits = Limits { players: 4, spare: 1, strangers: 1, over: 1, keep: 300 };
type C = Cluster<Behind<MemoryStorage>>;

fn start(disks: &[MemoryStorage]) -> C {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let game = |d: &MemoryStorage| {
        let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
        let mut g = Game::open(Behind::new(d.clone()).unwrap(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
        g.start = Start::Seat;
        g.social = Some(tl_social::Rules::load(&data).unwrap());
        g.turn_on(Preview::Social).unwrap();
        g.turn_on(Preview::Fight).unwrap();
        g
    };
    let mut c = Cluster::new(disks.iter().map(game).collect(), LIMITS);
    c.set_now(1_000_000);
    c
}
/// Waits until all that was done is on the disks.
fn settle(c: &C) {
    while c.written() != c.queued() {
        std::thread::sleep(std::time::Duration::from_millis(1));
    }
}
/// Five people, of whom the last two did not fit in the first copy.
fn five() -> ([MemoryStorage; 2], C) {
    let disks = [MemoryStorage::new(), MemoryStorage::new()];
    let mut c = start(&disks);
    let on: Vec<_> = (0..5).map(|n| c.join(who(n), &format!("P{n}"), &Strangers).unwrap()).collect();
    assert_eq!(on, [A, A, A, B, B]);
    wait(&mut c, 60);
    c.take_out();
    (disks, c)
}
fn wait(c: &mut C, ticks: u32) {
    for _ in 0..ticks {
        c.step(|_, _| Control::Pilot(PilotInput { gear_down: true, ..Default::default() }));
    }
}
/// The same five another day, these of them no longer new.
fn old_hands(n: &[u128]) -> ([MemoryStorage; 2], C) {
    let (disks, mut c) = five();
    let homes: Vec<_> = n.iter().map(|n| (*n, c.home(who(*n)).unwrap())).collect();
    c.save();
    drop(c);
    for (n, home) in homes {
        let mut l = Ledger::open(disks[home.0 as usize].clone()).unwrap();
        let key = format!("{:032x}", who(n).0);
        let (_, row) = l.records("player").unwrap().into_iter().find(|(k, _)| *k == key).unwrap();
        let mut player: serde_json::Value = serde_json::from_slice(&row).unwrap();
        player["done"] = serde_json::json!({ "courier_cake_for_pim": tl_jobs::SETTLED_AFTER_JOBS });
        let records = vec![RecordChange::put("player", key, serde_json::to_vec(&player).unwrap())];
        l.commit(Batch { tx: TxId(rand::random()), entries: vec![], records }).unwrap();
    }
    let mut c = start(&disks);
    for n in 0..5 {
        assert_eq!(c.join(who(n), &format!("P{n}"), &Strangers), Ok(if n < 3 { A } else { B }));
    }
    wait(&mut c, 30);
    c.take_out();
    (disks, c)
}
fn who(n: u128) -> AccountId {
    AccountId(1_000 + n)
}
fn named(n: u128) -> Whom {
    Whom::Named(format!("P{n}"))
}
fn ask(c: &mut C, n: u128, ask: SocialAsk) -> Result<(), Refusal> {
    c.request(who(n), TxId(rand::random()), Action::Social(ask))
}
fn news(c: &mut C) -> Vec<(AccountId, SocialNews)> {
    c.take_out().into_iter().filter_map(|(a, m)| if let ToClient::Event(GameEvent::Social(n)) = m { Some((a, n)) } else { None }).collect()
}
/// The others hear within a second.
fn soon(c: &mut C) -> Vec<(AccountId, SocialNews)> {
    wait(c, 30);
    news(c)
}
fn circle(all: &[(AccountId, SocialNews)], n: u128) -> Circle {
    all.iter().rev().find_map(|(a, m)| if let SocialNews::Circle(c) = m { (*a == who(n)).then(|| (**c).clone()) } else { None }).expect("a circle")
}
/// Player 0 leads a party with this one, who says yes.
fn party(c: &mut C, with: u128) {
    c.take_out();
    ask(c, 0, SocialAsk::Invite(named(with))).unwrap();
    let invite = circle(&soon(c), with).invites[0].id;
    ask(c, with, SocialAsk::AnswerParty { party: invite, yes: true }).unwrap();
}
/// All the money there is, and that nobody is in two places.
fn money(disks: &[MemoryStorage], c: &C) -> i64 {
    settle(c);
    for n in 0..5 {
        assert_eq!(c.games().filter(|(_, g)| g.jobs().player(who(n)).is_some()).count(), 1, "player {n}");
    }
    let made = disks.iter().map(|d| Ledger::open(d.clone()).unwrap().credits(MINT) + Ledger::open(d.clone()).unwrap().credits(tl_ledger::AWAY));
    made.sum()
}
fn rich(c: &mut C, n: u128, credits: i64) {
    let home = c.home(who(n)).unwrap();
    c.game_mut(home).unwrap().give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who(n)), credits));
}
fn has(c: &C, n: u128) -> i64 {
    c.games().map(|(_, g)| g.credits(who(n))).sum()
}

#[test]
fn friends_in_two_copies_see_talk_and_come_together() {
    let (_, mut c) = five();
    ask(&mut c, 0, SocialAsk::Befriend(named(4))).unwrap();
    let asked = circle(&soon(&mut c), 4).asking[0].who;
    ask(&mut c, 4, SocialAsk::Befriend(Whom::Known(asked))).unwrap();
    let all = soon(&mut c);
    for (me, other) in [(0, "P4"), (4, "P0")] {
        let f = &circle(&all, me).friends[0];
        assert_eq!((f.name.as_str(), f.online, f.body), (other, true, None), "online, but nowhere here");
    }
    party(&mut c, 4);
    wait(&mut c, 60);
    let all = news(&mut c);
    for me in [0, 4] {
        let crew = all.iter().rev().find_map(|(a, n)| if let SocialNews::Crew(w) = n { (*a == who(me)).then(|| w.clone()) } else { None }).unwrap();
        assert!(crew[0].doing == Doing::Elsewhere && crew[0].at.is_none(), "{crew:?}");
    }
    c.request(who(4), TxId(8), Action::Say { channel: Channel::Party, text: "Where are you?".into() }).unwrap();
    assert!(news(&mut c).contains(&(who(0), SocialNews::CrewSaid { by: "P4".into(), text: "Where are you?".into() })));

    assert_eq!(ask(&mut c, 4, SocialAsk::Reunite), Err(Refusal::NotAllowed), "only the leader calls");
    assert_eq!(ask(&mut c, 1, SocialAsk::Reunite), Err(Refusal::Gone), "in no party");
    ask(&mut c, 0, SocialAsk::Reunite).unwrap();
    assert_eq!((c.home(who(4)), c.take_moved()), (Some(A), vec![who(4)]));
    assert!(news(&mut c).contains(&(who(0), SocialNews::Called { waiting: vec![] })));
    // As after the client has connected again.
    c.leave(who(4), false);
    assert_eq!(c.join(who(4), "P4", &Strangers), Ok(A));
    let all = news(&mut c);
    assert!(circle(&all, 4).friends[0].body.is_some() && circle(&all, 4).parties.len() == 1, "the party is still one");
    wait(&mut c, 60);
    assert!(news(&mut c).iter().any(|(a, n)| *a == who(0) && matches!(n, SocialNews::Crew(w) if w[0].doing == Doing::Flying)));
}

#[test]
fn whoever_comes_back_is_put_with_friends_and_never_with_the_blocked() {
    let (_, mut c) = five();
    ask(&mut c, 1, SocialAsk::Befriend(named(3))).unwrap();
    let asked = circle(&soon(&mut c), 3).asking[0].who;
    ask(&mut c, 3, SocialAsk::Befriend(Whom::Known(asked))).unwrap();
    c.leave(who(1), true);
    wait(&mut c, 300);
    assert_eq!(c.join(who(1), "P1", &Strangers), Ok(B), "where the friend is");
    wait(&mut c, 60);
    ask(&mut c, 1, SocialAsk::Block { who: named(4), yes: true }).unwrap();
    assert!(c.game(B).unwrap().blocked(who(1), who(4)) && c.game(A).unwrap().blocked(who(1), who(4)));
    ask(&mut c, 1, SocialAsk::Unfriend(asked)).unwrap_or(());
    c.leave(who(1), true);
    wait(&mut c, 300);
    assert_eq!(c.join(who(1), "P1", &Strangers), Ok(A), "away from who they blocked");
}

#[test]
fn whoever_cannot_be_moved_is_greeted_once() {
    let (_, mut c) = five();
    ask(&mut c, 1, SocialAsk::Befriend(named(3))).unwrap();
    let asked = circle(&soon(&mut c), 3).asking[0].who;
    ask(&mut c, 3, SocialAsk::Befriend(Whom::Known(asked))).unwrap();
    // Somebody else stands in the ship, so it cannot go along to where the friend is.
    c.leave(who(1), true);
    wait(&mut c, 300);
    let game = c.game_mut(A).unwrap();
    let ship = game.ship(game.jobs().player(who(1)).unwrap().first_ship).unwrap().0;
    let inside = tl_core::Pose { frame: tl_core::FrameId::Interior(ship), pos: glam::DVec3::new(-1.0, -2.05, -6.0), rot: glam::DQuat::IDENTITY };
    game.move_person(who(0), inside);
    c.take_out();
    assert_eq!(c.join(who(1), "P1", &Strangers), Ok(A), "the friend is in the other, but the move is refused");
    let mine: Vec<_> = c.take_out().into_iter().filter(|(a, _)| *a == who(1)).map(|m| m.1).collect();
    assert_eq!(mine.iter().filter(|m| matches!(m, ToClient::Welcome { .. })).count(), 1);
    let mut spawned: Vec<_> = mine.iter().filter_map(|m| if let ToClient::Spawn { id, .. } = m { Some(*id) } else { None }).collect();
    let all = spawned.len();
    spawned.sort_unstable();
    spawned.dedup();
    assert!(all > 1 && spawned.len() == all, "nothing is sent twice");
}

#[test]
fn nobody_changes_copy_to_get_away() {
    let (_, mut c) = five();
    party(&mut c, 4);
    c.take_out();
    // Hurt a moment ago, in the other copy.
    c.game_mut(B).unwrap().with_fight(|f, h| f.harm_for_test(h, who(4), Some(who(3)), Limb::Chest, 0.05));
    // The leader is free, so the leader goes to the one who is not.
    c.leave(who(4), true);
    assert_eq!(c.join(who(4), "P4", &Strangers), Ok(B), "whoever else is in the other");
    c.game_mut(A).unwrap().with_fight(|f, h| f.harm_for_test(h, who(0), Some(who(1)), Limb::Chest, 0.05));
    ask(&mut c, 0, SocialAsk::Reunite).unwrap();
    assert_eq!((c.home(who(0)), c.home(who(4))), (Some(A), Some(B)));
    assert!(news(&mut c).contains(&(who(0), SocialNews::Called { waiting: vec![("P4".into(), WhyNot::Fighting)] })));
    c.leave(who(0), true);
    assert_eq!(c.join(who(0), "P0", &Strangers), Ok(A));
}

#[test]
fn nobody_changes_copy_to_get_away_from_the_law() {
    let (_, mut c) = five();
    party(&mut c, 4);
    c.game_mut(B).unwrap().with_fight(|f, h| f.charge_for_test(h, tl_law::Crime::Murder, who(4), who(3)));
    ask(&mut c, 0, SocialAsk::Reunite).unwrap();
    assert_eq!((c.home(who(4)), c.home(who(0))), (Some(B), Some(B)), "their hunters are here, so the leader comes");
    // The leader is told once their client has connected again.
    c.leave(who(0), false);
    assert_eq!(c.join(who(0), "P0", &Strangers), Ok(B));
    assert!(news(&mut c).contains(&(who(0), SocialNews::Called { waiting: vec![] })));
    // Nor by going away and coming back, however long after.
    c.leave(who(4), true);
    wait(&mut c, 30 * 400);
    assert_eq!(c.join(who(4), "P4", &Strangers), Ok(B));
}

#[test]
fn a_company_has_one_bank_for_all_copies() {
    let (disks, mut c) = old_hands(&[0, 3]);
    rich(&mut c, 3, 100_000);
    rich(&mut c, 0, 100_000);
    let all = money(&disks, &c);
    let fee = c.game(A).unwrap().friends().unwrap().rules().company.founding_fee;
    let (three, four, none) = (has(&c, 3), has(&c, 4), has(&c, 0));
    let found = SocialAsk::Found { name: "Long Haul".into(), tag: "LONG".into() };
    assert_eq!(ask(&mut c, 4, found.clone()), Err(Refusal::NotAllowed), "too new, in whichever copy");
    wait(&mut c, 30);
    ask(&mut c, 3, found).unwrap();
    assert_eq!((has(&c, 3), c.game(A).unwrap().credits(who(3))), (three - fee, 0), "paid, and nothing left over in the wrong copy");
    for n in [0, 4] {
        ask(&mut c, 3, SocialAsk::Recruit(named(n))).unwrap();
        let offer = circle(&soon(&mut c), n).offers[0].id;
        ask(&mut c, n, SocialAsk::AnswerCompany { company: offer, yes: true }).unwrap();
    }
    ask(&mut c, 3, SocialAsk::PayIn(1_000)).unwrap();
    ask(&mut c, 0, SocialAsk::PayIn(500)).unwrap();
    c.take_out();
    ask(&mut c, 4, SocialAsk::ShowCompany).unwrap();
    let card = news(&mut c).into_iter().find_map(|(a, n)| if let SocialNews::Company(Some(card)) = n { (a == who(4)).then_some(card) } else { None }).unwrap();
    assert_eq!((card.bank, card.members.len(), card.members.iter().all(|m| m.online)), (fee + 1_500, 3, true));
    let p4 = card.members.iter().find(|m| m.name == "P4").unwrap().who;
    ask(&mut c, 3, SocialAsk::PayOut { to: p4, amount: 700 }).unwrap();
    assert_eq!((has(&c, 4), c.game(B).unwrap().credits(who(4))), (four + 700, four + 700), "where they are");
    assert_eq!(has(&c, 0), none - 500);
    assert_eq!(money(&disks, &c), all);
    // What they write to the company goes everywhere. An open channel is each copy's own.
    c.take_out();
    c.request(who(4), TxId(9), Action::Say { channel: Channel::Company, text: "All paid".into() }).unwrap();
    let said = c.take_out();
    let abroad = ToClient::Event(GameEvent::Social(SocialNews::FirmSaid { by: "P4".into(), text: "All paid".into() }));
    assert!(said.contains(&(who(0), abroad)), "P0 is in the other copy: {said:?}");
    let here = said.iter().any(|(a, m)| *a == who(3) && matches!(m, ToClient::Event(GameEvent::Said { channel: Channel::Company, .. })));
    assert!(here, "P3 is in the same one: {said:?}");
    for (n, tx) in [(0, 10), (4, 11)] {
        c.request(who(n), TxId(tx), Action::Tune { to: Some(4) }).unwrap();
    }
    c.take_out();
    c.request(who(4), TxId(12), Action::Say { channel: Channel::Radio(4), text: "Anyone?".into() }).unwrap();
    let to: Vec<_> = c.take_out().into_iter().filter(|(_, m)| matches!(m, ToClient::Event(GameEvent::Said { .. } | GameEvent::Social(_)))).map(|(a, _)| a).collect();
    assert_eq!(to, [who(4)], "only the one who wrote it");
}

#[test]
fn a_disk_that_fails_while_money_is_on_its_way_loses_none() {
    let mut founded = 0;
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for broken in 0..2 {
            for step in 0..5 {
                let (disks, mut c) = old_hands(&[3]);
                rich(&mut c, 3, 100_000);
                wait(&mut c, 30);
                let (all, had) = (money(&disks, &c), has(&c, 3));
                let fee = c.game(A).unwrap().friends().unwrap().rules().company.founding_fee;
                settle(&c);
                disks[broken].fail_after(step, fault);
                let _ = ask(&mut c, 3, SocialAsk::Found { name: "Long Haul".into(), tag: "LONG".into() });
                let _ = ask(&mut c, 3, SocialAsk::PayIn(1_000));
                drop(c);
                disks.iter().for_each(MemoryStorage::restart);
                let c = start(&disks);
                assert_eq!(money(&disks, &c), all, "{fault:?} at {step} on {broken}");
                let companies: Vec<_> = c.game(A).unwrap().friends().unwrap().company_ids().collect();
                founded += companies.len();
                let bank: i64 = companies.iter().map(|x| c.games().map(|(_, g)| g.credits(tl_social::company_account(*x))).sum::<i64>()).sum();
                assert!(bank == 0 || bank == fee || bank == fee + 1_000, "{bank}");
                assert_eq!(has(&c, 3) + bank, had, "{fault:?} at {step} on {broken}");
                assert_eq!(c.game(A).unwrap().credits(who(3)), 0, "what was not spent is back where they are");
            }
        }
    }
    assert!((1..30).contains(&founded), "some got through and some did not: {founded}");
}
