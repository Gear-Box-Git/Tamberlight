//! Someone who is down can still talk, light a flare, press on a wound and be rescued, on a real game.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_body::Life;
use tl_core::{fight::*, msg::*, person::Limb, social::{SocialAsk, SocialNews, Whom}, AccountId, EntityId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};

const ANN: AccountId = AccountId(2000);
const BOB: AccountId = AccountId(2001);
const CAT: AccountId = AccountId(2002);
type G = Game<MemoryStorage>;

/// On the floor of the first hangar.
fn floor(x: f64, z: f64) -> Pose {
    scene()[0].out(DVec3::new(x, 0.02, z), DQuat::IDENTITY)
}
fn rest(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::None);
    }
}
/// Bob beside Ann, shot in the chest and down. Cat is far off.
fn down() -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    g.start = Start::Flat;
    g.social = Some(tl_social::Rules::load(&data).unwrap());
    g.turn_on(Preview::Social).unwrap();
    g.turn_on(Preview::Fight).unwrap();
    for (who, name, x, z) in [(ANN, "Ann", -15.0, 6.2), (BOB, "Bob", -15.0, 5.0), (CAT, "Cat", -15.0, 20.0)] {
        g.join(who, name).unwrap();
        g.move_person(who, floor(x, z));
    }
    rest(&mut g, 10);
    g.with_fight(|f, h| {
        f.harm_for_test(h, BOB, None, Limb::Chest, 110.0);
        f.harm_for_test(h, BOB, None, Limb::LeftLeg, 50.0);
    });
    rest(&mut g, 5);
    assert!(matches!(body(&g, BOB).life, Life::Down { .. }), "{:?}", body(&g, BOB).life);
    g.take_out();
    g
}
fn body(g: &G, who: AccountId) -> &tl_body::Body {
    g.fighting().unwrap().body_of(who).unwrap()
}
fn id(g: &G, who: AccountId) -> EntityId {
    match g.snapshot(who).unwrap().1 {
        Some(Own::Person { id, .. }) => id,
        other => panic!("{other:?}"),
    }
}
fn ask(g: &mut G, who: AccountId, a: FightAction) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), Action::Fight(a))
}
fn told(g: &mut G) -> Vec<(AccountId, GameEvent)> {
    g.take_out().into_iter().filter_map(|(a, m)| if let ToClient::Event(e) = m { Some((a, e)) } else { None }).collect()
}
/// Where the party's flare is marked for them.
fn flares(told: &[(AccountId, GameEvent)], to: AccountId) -> Vec<(String, Pose)> {
    told.iter().filter(|(a, _)| *a == to).filter_map(|(_, e)| if let GameEvent::Fight(FightEvent::Flare { by, at, .. }) = e { Some((by.clone(), *at)) } else { None }).collect()
}

#[test]
fn someone_down_can_still_be_heard_and_read() {
    let mut g = down();
    assert!(g.hearing(&[BOB])[&BOB].1.contains(&ANN), "a voice");
    g.request(BOB, TxId(1), Action::Say { channel: Channel::Nearby, text: "help".into() }).unwrap();
    assert!(told(&mut g).iter().any(|(a, e)| *a == ANN && matches!(e, GameEvent::Said { text, .. } if text == "help")), "text");
}

#[test]
fn a_flare_is_seen_by_those_about_and_marked_for_friends() {
    let mut g = down();
    ask(&mut g, BOB, FightAction::Flare).unwrap();
    let e = told(&mut g);
    assert!(e.iter().any(|(a, e)| *a == ANN && matches!(e, GameEvent::Fight(FightEvent::Thrown { kind, .. }) if kind == "flare")), "the light itself");
    for who in [ANN, CAT] {
        let marks = flares(&e, who);
        assert_eq!(marks.len(), 1, "{who:?}");
        assert_eq!(marks[0].0, "Bob");
        assert!(marks[0].1.pos.distance(floor(-15.0, 5.0).pos) < 1.0, "marked where he lies");
    }
    assert!(flares(&e, BOB).is_empty());
    assert!(ask(&mut g, BOB, FightAction::Flare).is_err(), "not another at once");
}

/// Somewhere further from Bob than a flare is seen.
fn far_off() -> Pose {
    let b = scene().iter().find(|b| b.pose.frame == tl_core::FrameId::Body(tl_world::body::VANTRY)).expect("the town");
    b.out(b.place.spawns[0].at, DQuat::IDENTITY)
}

#[test]
fn a_friend_in_the_party_sees_the_mark_however_far_off_and_a_stranger_does_not() {
    let mut g = down();
    let social = |g: &mut G, who, a| g.request(who, TxId(rand::random()), Action::Social(a));
    social(&mut g, CAT, SocialAsk::Invite(Whom::Named("Bob".into()))).unwrap();
    rest(&mut g, 30);
    let party = told(&mut g).into_iter().find_map(|(a, e)| if let GameEvent::Social(SocialNews::Circle(c)) = e { (a == BOB).then(|| c.invites.first().map(|i| i.id)).flatten() } else { None });
    social(&mut g, BOB, SocialAsk::AnswerParty { party: party.expect("asked"), yes: true }).unwrap();
    g.move_person(CAT, far_off());
    g.move_person(ANN, far_off());
    rest(&mut g, 5);
    g.take_out();
    ask(&mut g, BOB, FightAction::Flare).unwrap();
    let e = told(&mut g);
    assert_eq!(flares(&e, CAT).len(), 1, "the party");
    assert!(flares(&e, ANN).is_empty(), "a stranger a world away");
}

#[test]
fn pressing_on_a_wound_slows_the_bleeding_and_shows() {
    let blood = |press: bool| {
        let mut g = down();
        if press {
            ask(&mut g, BOB, FightAction::Press { on: true }).unwrap();
        }
        let before = body(&g, BOB).blood;
        rest(&mut g, 30 * 10);
        let shown = told(&mut g).iter().any(|(a, e)| *a == ANN && matches!(e, GameEvent::Fight(FightEvent::Fettle { who, how: Fettle::Pressing }) if *who == id(&g, BOB)));
        (before - body(&g, BOB).blood, shown)
    };
    let (free, shown) = blood(false);
    let (pressed, seen) = blood(true);
    assert!(pressed > 0.0 && pressed < free * 0.75, "lost {pressed} pressing and {free} not");
    assert!(seen && !shown, "others see which they are doing");
}

#[test]
fn a_friend_rescues_them() {
    let mut g = down();
    let bob = id(&g, BOB);
    ask(&mut g, ANN, FightAction::Treat { who: bob }).unwrap();
    rest(&mut g, 30 * 18);
    assert!(body(&g, BOB).is_up() && body(&g, BOB).bleed_rate() == 0.0, "{:?}", body(&g, BOB));
}
