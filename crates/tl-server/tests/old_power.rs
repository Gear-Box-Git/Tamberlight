//! First Landing: three switches, a generator, two doors that nobody has opened since year 9, and the next crew.
//! A file of its own, because outposts are switched on for the whole program.

use glam::DVec3;
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, AccountId, EntityId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::Game, old_power::RUNS, save::{KEY_TICK, KIND_WORLD}};
use tl_sim::{scene, Built};

const ANN: AccountId = AccountId(1000);
const SWITCHES: [&str; 3] = ["term_power_1", "term_power_2", "term_power_3"];
const DOORS: [&str; 2] = ["door_old_school", "door_old_store"];

fn ruin() -> &'static Built {
    scene().iter().find(|b| b.name == "first_landing").unwrap()
}

/// A server, somebody in the ruins, and what the client calls them.
struct Visit {
    game: Game<MemoryStorage>,
    id: EntityId,
}

fn visit(disk: &MemoryStorage) -> Visit {
    static OUTPOSTS: std::sync::Once = std::sync::Once::new();
    OUTPOSTS.call_once(|| tl_world::set_outposts(true));
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.join(ANN, "Ann").unwrap();
    let mut v = Visit { game, id: EntityId(0) };
    v.stand("term_start");
    v.wait(60);
    v.id = v.told().iter().find_map(|m| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "first_landing" => Some(*id),
        _ => None,
    }).expect("told about the ruins");
    v
}

impl Visit {
    fn told(&mut self) -> Vec<ToClient> {
        self.game.take_out().into_iter().filter(|(a, _)| *a == ANN).map(|(_, m)| m).collect()
    }
    fn wait(&mut self, ticks: u64) {
        (0..ticks).for_each(|_| self.game.step(|_, _| Control::None));
    }
    fn stand(&mut self, point: &str) {
        let b = ruin();
        let at = b.place.point(point).unwrap().at + DVec3::Y * 0.05;
        self.game.move_person(ANN, Pose { frame: b.pose.frame, pos: b.pose.pos + b.pose.rot * at, rot: b.pose.rot });
    }
    /// Goes there and uses it. What has moved since, as name and where it is heading.
    fn press(&mut self, point: &str) -> Result<Vec<(String, f32)>, Refusal> {
        self.stand(point);
        self.told();
        self.game.request(ANN, TxId(rand::random()), Action::Interact { target: self.id, point: point.into() })?;
        Ok(self.moved())
    }
    fn moved(&mut self) -> Vec<(String, f32)> {
        self.told().into_iter().filter_map(|m| match m {
            ToClient::Event(GameEvent::PointChanged { target, point, open }) if target == self.id => Some((point, open)),
            _ => None,
        }).collect()
    }
}

fn went(point: &str, to: f32) -> Result<Vec<(String, f32)>, Refusal> {
    Ok(vec![(point.to_owned(), to)])
}

#[test]
fn the_switches_come_first_then_the_generator_then_the_doors() {
    let mut v = visit(&MemoryStorage::new());
    for door in DOORS {
        assert_eq!(v.press(door), Err(Refusal::NotAllowed), "{door} without power");
    }
    for s in SWITCHES {
        assert_eq!(v.press("term_start"), Err(Refusal::NotAllowed), "the generator before {s}");
        assert_eq!(v.press(s), went(s, 1.0));
        assert_eq!(v.press(s), Ok(vec![]), "nobody puts {s} out again");
    }
    assert_eq!(v.press(DOORS[0]), Err(Refusal::NotAllowed), "before the generator runs");
    assert_eq!(v.press("term_start"), went("term_start", 1.0));
    for door in DOORS {
        assert_eq!(v.press(door), went(door, 1.0));
        v.wait(5 * 30);
        assert_eq!(v.press(door), Ok(vec![]), "{door} does not shut again");
    }
    v.stand("term_stone");
    let far = v.id;
    assert_eq!(v.game.request(ANN, TxId(1), Action::Interact { target: far, point: SWITCHES[0].into() }), Err(Refusal::TooFar));
}

#[test]
fn the_next_crew_finds_it_as_it_was_left() {
    let disk = MemoryStorage::new();
    let mut v = visit(&disk);
    v.press(SWITCHES[0]).unwrap();
    v.game.save();
    drop(v);
    // One switch was thrown, and another crew goes on from there.
    let mut v = visit(&disk);
    assert_eq!(v.press(SWITCHES[0]), Ok(vec![]));
    for p in [SWITCHES[1], SWITCHES[2], "term_start", DOORS[0]] {
        assert_eq!(v.press(p), went(p, 1.0));
    }
    v.game.save();
    drop(v);
    let mut v = visit(&disk);
    assert_eq!(v.press("term_start"), Ok(vec![]), "it still runs");
    assert_eq!(v.press(DOORS[0]), Ok(vec![]), "open already");
    assert_eq!(v.press(DOORS[1]), went(DOORS[1], 1.0), "and there is power for the other");
}

#[test]
fn sand_puts_the_power_out_and_the_doors_stay_open() {
    let disk = MemoryStorage::new();
    let mut v = visit(&disk);
    for p in [SWITCHES[0], SWITCHES[1], SWITCHES[2], "term_start", DOORS[0]] {
        v.press(p).unwrap();
    }
    v.wait(31);
    v.game.save();
    drop(v);
    // Two hours are long in a test, so the clock is put on in the save.
    use tl_ledger::{Batch, Ledger, RecordChange};
    let mut ledger = Ledger::open(disk.clone()).unwrap();
    let (key, v) = ledger.records("old_power").unwrap().remove(0);
    let mut saved: serde_json::Value = serde_json::from_slice(&v).unwrap();
    let stops = saved["stops"].as_u64().unwrap();
    assert!((RUNS - 60..=RUNS + 400).contains(&stops), "it runs for two hours: {stops}");
    let now: u64 = ledger.records(KIND_WORLD).unwrap().into_iter().find(|(k, _)| k == KEY_TICK).map(|(_, v)| serde_json::from_slice(&v).unwrap()).unwrap();
    saved["stops"] = (now + 150).into();
    let put = RecordChange::put("old_power", key, serde_json::to_vec(&saved).unwrap());
    ledger.commit(Batch { tx: TxId(7), entries: vec![], records: vec![put] }).unwrap();
    drop(ledger);

    let mut v = visit(&disk);
    v.wait(200);
    let mut off = v.moved();
    off.sort_by(|a, b| a.0.cmp(&b.0));
    let gone: Vec<_> = SWITCHES.iter().copied().chain(["term_start"]).map(|p| (p.to_owned(), 0.0)).collect();
    assert_eq!(off, gone);
    assert_eq!(v.press(DOORS[0]), Ok(vec![]), "the open door stays open");
    assert_eq!(v.press(DOORS[1]), Err(Refusal::NotAllowed), "the shut one stays shut");
    assert_eq!(v.press("term_start"), Err(Refusal::NotAllowed), "and somebody has to begin again");
    for p in [SWITCHES[0], SWITCHES[1], SWITCHES[2], "term_start", DOORS[1]] {
        assert_eq!(v.press(p), went(p, 1.0));
    }
}
