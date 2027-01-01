//! How players look: asked for, kept, and told to those who see them.

use std::{collections::HashMap, path::Path};
use tl_core::{
    look::{Beard, Build, Hair, Look},
    msg::{Action, Control, EntityKind, GameEvent, Refusal, ToClient},
    AccountId, EntityId, TxId,
};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, MemoryStorage, RecordChange, Storage};
use tl_server::{game::Game, save::KIND_PERSON};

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
    ask(&mut g, ANN, next).unwrap();
    assert_eq!(told(&mut g, BOB), [(ann, next)]);
    assert_ne!(ann, bob);

    drop(g); // killed: nothing is saved on the way out
    let mut g = open(&disk);
    assert_eq!(join(&mut g, ANN, "Ann").1, Some(next));
    assert_eq!(join(&mut g, BOB, "Bob").1, None);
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
    let refused = (0..40).filter(|_| ask(&mut g, ANN, wanted()).is_err()).count();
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
