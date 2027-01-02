//! The small wrecks: a log that pays once, and cases that hold one crate each and fill again after a day.
//! A file of its own, because outposts are switched on for the whole program.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, story::LocalNews, AccountId, EntityId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Ctx, Jobs};
use tl_ledger::{Ledger, MemoryStorage, Place};
use tl_server::game::Game;
use tl_sim::{scene, Built};

const ANN: AccountId = AccountId(7_001);
const DAY: u64 = 24 * 3600;

fn content() -> Content {
    Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap()
}

struct Visit {
    game: Game<MemoryStorage>,
    ids: HashMap<String, EntityId>,
    told: Vec<ToClient>,
}

fn visit(disk: &MemoryStorage, now: u64) -> Visit {
    tl_world::set_outposts(true);
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), content(), ships, now).unwrap();
    game.join(ANN, "Ann").unwrap();
    Visit { game, ids: HashMap::new(), told: Vec::new() }
}

fn wrecks() -> Vec<&'static Built> {
    tl_world::set_outposts(true);
    scene().iter().filter(|b| b.name.starts_with("wreck_")).collect()
}

fn cases(b: &Built) -> Vec<&str> {
    b.place.points.iter().map(|p| p.name.as_str()).filter(|n| n.starts_with("term_find_")).collect()
}

impl Visit {
    fn wait(&mut self, ticks: u64) {
        for _ in 0..ticks {
            self.game.step(|_, _| Control::None);
        }
        for (_, m) in self.game.take_out().into_iter().filter(|(a, _)| *a == ANN) {
            if let ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } = &m {
                self.ids.insert(name.clone(), *id);
            }
            self.told.push(m);
        }
    }
    fn stand(&mut self, b: &Built, point: &str) {
        self.game.move_person(ANN, b.out(b.place.point(point).unwrap().at, DQuat::IDENTITY));
        self.wait(if self.ids.contains_key(b.name) { 2 } else { 60 }); // until the client is told of it
    }
    fn press(&mut self, b: &Built, point: &str) -> Result<(), Refusal> {
        self.stand(b, point);
        self.told.clear();
        let asked = self.game.request(ANN, TxId(rand::random()), Action::Interact { target: self.ids[b.name], point: point.into() });
        self.wait(1);
        asked
    }
    fn said(&self) -> Option<&str> {
        self.told.iter().find_map(|m| match m {
            ToClient::Event(GameEvent::Local(LocalNews::Says { line, .. })) => Some(line.text.as_str()),
            _ => None,
        })
    }
    fn moved(&self) -> Vec<(&str, f32)> {
        self.told.iter().filter_map(|m| match m {
            ToClient::Event(GameEvent::PointChanged { point, open, .. }) if point.starts_with("term_find_") => Some((point.as_str(), *open)),
            _ => None,
        }).collect()
    }
    fn carried(&self) -> usize {
        self.game.jobs().ledger().items_at(&Place::Hands(ANN)).count()
    }
    fn credits(&self) -> i64 {
        self.game.credits(ANN)
    }
}

#[test]
fn every_wreck_has_a_log_that_pays_once_even_after_a_restart() {
    let disk = MemoryStorage::new();
    let mut v = visit(&disk, 1_000);
    let all = wrecks();
    assert_eq!(all.len(), 20);
    for (n, b) in all.iter().enumerate() {
        let had = v.credits();
        v.press(b, "term_log").unwrap_or_else(|e| panic!("{}: {e:?}", b.name));
        let said = v.said().unwrap_or_else(|| panic!("{} has no log", b.name)).to_owned();
        assert!(said.contains(&format!("(Wreck {} of 20. The register pays {} credits", n + 1, v.credits() - had)), "{}: {said}", b.name);
        assert!(v.credits() > had && said.len() < 480, "{}: {said}", b.name);
        v.press(b, "term_log").unwrap();
        assert!(!v.said().unwrap().contains("register pays"), "{} pays twice", b.name);
    }
    let had = v.credits();
    drop(v); // as in a crash, with no last save
    let mut v = visit(&disk, 2_000);
    v.press(all[0], "term_log").unwrap();
    assert_eq!((v.credits(), v.said().unwrap().contains("register pays")), (had, false));
    // Not from across the ship.
    let far = all[0].place.point("term_log").unwrap().at + DVec3::Y * 9.0;
    v.game.move_person(ANN, all[0].out(far, DQuat::IDENTITY));
    let ask = Action::Interact { target: v.ids[all[0].name], point: "term_log".into() };
    assert_eq!(v.game.request(ANN, TxId(77), ask), Err(Refusal::TooFar));
}

/// A case without a good could not be opened, and a good without a case would never be found.
#[test]
fn every_case_of_every_wreck_gives_something_that_can_be_carried_and_sold() {
    let market = tl_market::MarketSpec::standard();
    for b in wrecks() {
        assert!(!cases(b).is_empty(), "{} has nothing in her", b.name);
        // Somebody new for each, whose hands are empty.
        let mut v = visit(&MemoryStorage::new(), 1_000);
        for case in cases(b) {
            v.press(b, case).unwrap_or_else(|e| panic!("{case} of {}: {e:?}", b.name));
            assert_eq!((v.carried(), v.moved()), (1, vec![(case, 1.0)]), "{case} of {}", b.name);
            let ledger = v.game.jobs().ledger();
            let (item, held) = ledger.items_at(&Place::Hands(ANN)).next().map(|i| (i, ledger.holder(i).unwrap())).unwrap();
            assert_eq!(held.owner, ANN);
            let tl_jobs::ItemKind::Crate { good, job: None } = &v.game.jobs().item(item).unwrap().kind else { panic!("not a crate") };
            let good = v.game.jobs().content().traded(good);
            assert!(market.places.iter().any(|p| p.shelves.iter().any(|s| s.good == good)), "nobody buys {good}");
            // Full hands cannot take another, and an open case is empty.
            assert_eq!(v.press(b, case), Err(Refusal::Gone));
            if let Some(other) = cases(b).into_iter().find(|c| *c > case) {
                assert_eq!(v.press(b, other), Err(Refusal::Busy), "{other} of {}", b.name);
                assert!(v.moved().is_empty());
            }
            v = visit(&MemoryStorage::new(), 1_000);
        }
        let past = format!("term_find_{}", cases(b).len() + 1);
        assert!(b.place.point(&past).is_none());
    }
    let held: HashMap<String, serde::de::IgnoredAny> = ron::from_str(include_str!("../../../data/world/wrecks.ron")).unwrap();
    assert_eq!(held.len(), wrecks().len());
}

#[test]
fn an_empty_case_stays_empty_for_a_day_through_a_restart_and_fills_when_nobody_is_near() {
    let disk = MemoryStorage::new();
    let b = wrecks()[0];
    let case = cases(b)[0];
    let mut v = visit(&disk, 1_000);
    v.press(b, case).unwrap();
    drop(v);
    let mut v = visit(&disk, 2_000);
    v.stand(b, case);
    assert_eq!(v.press(b, case), Err(Refusal::Gone), "empty after a restart");
    drop(v);
    // A day later, with somebody standing there, it does not fill before their eyes.
    let mut v = visit(&disk, 1_000 + DAY + 1);
    v.stand(b, case);
    v.wait(200);
    assert_eq!(v.press(b, case), Err(Refusal::Gone));
    v.game.move_person(ANN, b.out(DVec3::new(600.0, 5.0, 0.0), DQuat::IDENTITY));
    v.wait(200);
    let gone = v.carried();
    assert!(gone <= 1);
    v.stand(b, case);
    v.told.clear();
    if gone == 1 {
        assert_eq!(v.press(b, case), Err(Refusal::Busy), "full again, but her hands are not empty");
    } else {
        v.press(b, case).unwrap();
    }
}

/// The same request twice, as after a lost answer, brings one crate.
#[test]
fn a_case_opened_twice_by_one_request_gives_one_crate() {
    let disk = MemoryStorage::new();
    let mut j = Jobs::open(Ledger::open(disk).unwrap(), content()).unwrap();
    j.new_player(ANN).unwrap();
    for _ in 0..2 {
        j.found(Ctx::new(TxId(5), 1), ANN, "food").unwrap();
    }
    assert_eq!(j.ledger().items_at(&Place::Hands(ANN)).count(), 1);
    assert!(j.found(Ctx::new(TxId(6), 1), ANN, "food").is_err(), "hands are full");
    assert!(j.found(Ctx::new(TxId(7), 1), ANN, "nothing_like_it").is_err());
}
