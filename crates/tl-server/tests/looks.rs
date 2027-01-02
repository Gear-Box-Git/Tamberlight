//! How players look: asked for, kept, and told to those who see them.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{
    look::{Beard, Build, Hair, Look, Work},
    msg::{Action, Control, EntityKind, GameEvent, Refusal, ToClient},
    AccountId, EntityId, TxId,
};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, Entry, Fault, Holder, MemoryStorage, RecordChange, Storage, MINT};
use tl_server::{game::Game, save::KIND_PERSON};
use tl_sim::scene;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type G = Game<MemoryStorage>;

fn open(disk: &MemoryStorage) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap()
}

/// Joins, and gives the look that the server tells them they have.
fn join(g: &mut G, who: AccountId, name: &str) -> (EntityId, Option<Look>) {
    let id = g.join(who, name).unwrap();
    (id, seen(g, who, id).expect("everyone is told about themselves"))
}

/// The look in the `Spawn` that `who` was sent about `about`.
fn seen(g: &mut G, who: AccountId, about: EntityId) -> Option<Option<Look>> {
    g.take_out().into_iter().rev().find_map(|(a, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Person { look, .. }, .. } if a == who && id == about => Some(look),
        _ => None,
    })
}

fn told(g: &mut G, who: AccountId) -> Vec<(EntityId, Look)> {
    g.take_out().into_iter().filter(|(a, _)| *a == who).filter_map(|(_, m)| if let ToClient::Event(GameEvent::Look { who, look }) = m { Some((who, look)) } else { None }).collect()
}

fn ask(g: &mut G, who: AccountId, look: Look) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), Action::Look(look))
}

/// Stands them `off` metres from the counter where this is done, and gives the building.
fn stand(g: &mut G, who: AccountId, place: &str, work: Work, off: f64) -> EntityId {
    let b = scene().iter().find(|b| b.name == place).unwrap();
    g.move_person(who, b.out(b.place.point(work.point()).unwrap().at + DVec3::X * off, DQuat::IDENTITY));
    g.building_named(place).unwrap()
}

fn restyle(g: &mut G, tx: TxId, target: EntityId, work: Work, look: Look) -> Result<(), Refusal> {
    g.request(ANN, tx, Action::Restyle { target, point: work.point().into(), look })
}

fn purse(g: &mut G, who: AccountId, credits: i64) {
    let (me, mint) = (Holder::wallet(who), Holder::wallet(MINT));
    let has = money(g, who);
    let entries = if credits >= has { Entry::credits(mint, me, credits - has) } else { Entry::credits(me, mint, has - credits) };
    g.give(TxId(rand::random()), &entries);
}

fn money(g: &G, who: AccountId) -> i64 {
    g.jobs().ledger().credits(who)
}

fn wanted() -> Look {
    let mut look = Look { body: Build::BodyF2, hair: Hair::Curls, beard: Beard::Full, skin: 80, hair_colour: [200, 40, 30], glasses: true, ..Look::default() };
    look.heads.chen = 60;
    look.shape.jaw = -35;
    look.marks.scar_cheek = 90;
    look
}

#[test]
fn a_face_made_once_is_the_same_after_a_kill_and_everyone_sees_it() {
    let disk = MemoryStorage::default();
    let mut g = open(&disk);
    let (ann, look) = join(&mut g, ANN, "Ann");
    assert_eq!(look, None, "a new player has not been to the creator");
    ask(&mut g, ANN, wanted()).unwrap();
    assert_eq!(told(&mut g, ANN), [(ann, wanted())]);

    // Someone who comes along later sees it, and hears of a change.
    let (bob, _) = join(&mut g, BOB, "Bob");
    let at = g.snapshot(ANN).unwrap().0.entities.into_iter().find(|e| e.id == ann).unwrap().pose;
    g.move_person(BOB, at);
    for _ in 0..60 {
        g.step(|_, _| Control::None);
    }
    assert_eq!(seen(&mut g, BOB, ann), Some(Some(wanted())));
    let mut next = wanted();
    next.hair = Hair::Bald;
    let hall = stand(&mut g, ANN, "corrin_hall", Work::Stylist, 0.0);
    let at = g.snapshot(ANN).unwrap().0.entities.into_iter().find(|e| e.id == ann).unwrap().pose;
    g.move_person(BOB, at);
    for _ in 0..60 {
        g.step(|_, _| Control::None);
    }
    g.take_out();
    purse(&mut g, ANN, 100);
    restyle(&mut g, TxId(1), hall, Work::Stylist, next).unwrap();
    assert_eq!(told(&mut g, BOB), [(ann, next)]);
    assert_ne!(ann, bob);

    drop(g); // killed: nothing is saved on the way out
    let mut g = open(&disk);
    assert_eq!(join(&mut g, ANN, "Ann").1, Some(next));
    assert_eq!(join(&mut g, BOB, "Bob").1, None);
}

#[test]
fn only_the_first_look_is_free_from_anywhere() {
    let disk = MemoryStorage::default();
    let mut g = open(&disk);
    join(&mut g, ANN, "Ann");
    ask(&mut g, ANN, wanted()).unwrap();
    ask(&mut g, ANN, wanted()).expect("asked twice, as after a lost answer");
    let other = Look { skin: 10, ..wanted() };
    assert_eq!(ask(&mut g, ANN, other), Err(Refusal::NotAllowed));
    drop(g);
    let mut g = open(&disk);
    assert_eq!(join(&mut g, ANN, "Ann").1, Some(wanted()));
    assert_eq!(ask(&mut g, ANN, other), Err(Refusal::NotAllowed), "nor after coming back");
}

#[test]
fn a_test_world_lets_anyone_change_everything_from_anywhere() {
    let mut g = open(&MemoryStorage::default());
    g.allow_tests();
    let (ann, _) = join(&mut g, ANN, "Ann");
    for look in [wanted(), Look { body: Build::BodyM, skin: 3, ..wanted() }] {
        ask(&mut g, ANN, look).unwrap();
        assert_eq!(told(&mut g, ANN), [(ann, look)]);
    }
}

#[test]
fn a_counter_changes_what_it_does_once_and_for_its_price() {
    for (place, work, body, hair) in [("corrin_hall", Work::Stylist, Build::BodyF2, Hair::Bob), ("vantry", Work::Stylist, Build::BodyF2, Hair::Bob), ("vantry", Work::Clinic, Build::BodyM, Hair::Curls)] {
        let what = format!("{place}, {work:?}");
        let mut g = open(&MemoryStorage::default());
        join(&mut g, ANN, "Ann");
        ask(&mut g, ANN, wanted()).unwrap();
        g.take_out();
        // Everything is asked for, and each counter does its own part.
        let mut all = Look { body: Build::BodyM, hair: Hair::Bob, skin: 20, ..wanted() };
        all.marks.lipstick = 50;
        all.marks.scar_cheek = 0;
        let target = stand(&mut g, ANN, place, work, 0.0);
        purse(&mut g, ANN, work.price() - 1);
        assert_eq!(restyle(&mut g, TxId(1), target, work, all), Err(Refusal::NotEnoughMoney), "{what}");
        purse(&mut g, ANN, 1_000);
        stand(&mut g, ANN, place, work, 30.0);
        assert!(restyle(&mut g, TxId(2), target, work, all).is_err(), "{what}: from thirty metres away");
        stand(&mut g, ANN, place, work, 0.0);
        assert_eq!(restyle(&mut g, TxId(3), target, work, wanted()), Err(Refusal::NotAllowed), "{what}: nothing changed");
        assert!(told(&mut g, ANN).is_empty() && money(&g, ANN) == 1_000, "{what}");
        for _ in 0..2 {
            restyle(&mut g, TxId(4), target, work, all).unwrap();
        }
        assert_eq!(money(&g, ANN), 1_000 - work.price(), "{what}: paid once");
        let (_, now) = told(&mut g, ANN)[0];
        assert_eq!(now, wanted().changed_at(work, all), "{what}");
        assert_eq!((now.body, now.hair), (body, hair), "{what}");
        assert_eq!(now.marks.lipstick == 50, work == Work::Stylist, "{what}");
        assert_eq!(now.marks.scar_cheek == 0, work == Work::Clinic, "{what}");
        assert_eq!(g.request(ANN, TxId(5), Action::Restyle { target, point: "term_outfitter".into(), look: all }), Err(Refusal::Invalid), "{what}");
    }
}

#[test]
fn a_failing_disk_takes_neither_the_money_nor_the_look_alone() {
    let work = Work::Stylist;
    let next = Look { hair: Hair::Bald, ..wanted() };
    for (fault, paid) in [(Fault::BeforeCommit, false), (Fault::AfterCommit, true), (Fault::LostReply, true)] {
        for killed in [false, true] {
            let what = format!("{fault:?}, killed: {killed}");
            let disk = MemoryStorage::default();
            let mut g = open(&disk);
            join(&mut g, ANN, "Ann");
            ask(&mut g, ANN, wanted()).unwrap();
            let target = stand(&mut g, ANN, "corrin_hall", work, 0.0);
            purse(&mut g, ANN, 100);
            disk.fail_after(0, fault);
            let answer = restyle(&mut g, TxId(5), target, work, next);
            assert_eq!(answer, if fault == Fault::LostReply { Ok(()) } else { Err(Refusal::Busy) }, "{what}");
            g.save(); // must not write over what is not known yet
            disk.restart();
            if !killed {
                g.save();
                // Asking again ends the same way, paid once.
                restyle(&mut g, TxId(5), target, work, next).unwrap();
                assert_eq!(money(&g, ANN), 60, "{what}");
                g.save();
            }
            drop(g);
            let mut g = open(&disk);
            let has = join(&mut g, ANN, "Ann").1;
            let done = paid || !killed;
            assert_eq!((has, money(&g, ANN)), if done { (Some(next), 60) } else { (Some(wanted()), 100) }, "{what}");
        }
    }
}

#[test]
fn a_look_is_cleaned_and_cannot_be_changed_without_end() {
    let mut g = open(&MemoryStorage::default());
    let (ann, _) = join(&mut g, ANN, "Ann");
    let mut wild = wanted();
    wild.shape.nose = -128;
    wild.heads.each().into_iter().for_each(|x| *x = 255);
    ask(&mut g, ANN, wild).unwrap();
    assert_eq!(told(&mut g, ANN), [(ann, wild.cleaned())]);
    let refused = (0..40).filter(|_| matches!(ask(&mut g, ANN, wild), Err(Refusal::Busy))).count();
    assert!(refused > 20, "{refused}");
}

#[test]
fn an_old_save_has_no_look_and_an_unreadable_one_costs_nothing_else() {
    let mut disk = MemoryStorage::default();
    let mut g = open(&disk);
    let (ann, _) = join(&mut g, ANN, "Ann");
    ask(&mut g, ANN, wanted()).unwrap();
    let at = g.snapshot(ANN).unwrap().0.entities.into_iter().find(|e| e.id == ann).unwrap().pose;
    drop(g);
    let (key, row) = disk.records(KIND_PERSON).unwrap().remove(0);
    for (look, what) in [(None, "before looks"), (Some(serde_json::json!({"body": "body_from_later"})), "from a later version")] {
        let mut saved: serde_json::Value = serde_json::from_slice(&row).unwrap();
        match look {
            None => drop(saved.as_object_mut().unwrap().remove("look")),
            Some(l) => saved["look"] = l,
        }
        let records = vec![RecordChange::put(KIND_PERSON, key.clone(), serde_json::to_vec(&saved).unwrap())];
        disk.commit(&Batch { tx: TxId(rand::random()), entries: Vec::new(), records }).unwrap();
        let mut g = open(&disk);
        let (id, look) = join(&mut g, ANN, "Ann");
        assert_eq!(look, None, "{what}");
        let now = g.snapshot(ANN).unwrap().0.entities.into_iter().find(|e| e.id == id).unwrap().pose;
        assert!(now.frame == at.frame && now.pos.distance(at.pos) < 0.5, "{what}: {now:?}");
    }
}
