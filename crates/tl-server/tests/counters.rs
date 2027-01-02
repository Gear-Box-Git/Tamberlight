//! Every counter in the world sells something. A file of its own, because outposts are switched on for the whole program.

use glam::DQuat;
use std::{collections::{HashMap, HashSet}, path::Path};
use tl_core::{fight::*, msg::*, AccountId, EntityId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Entry, Holder, MemoryStorage, MINT};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::scene;

const ANN: AccountId = AccountId(2000);

#[test]
fn every_counter_sells_its_goods() {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    g.start = Start::Flat;
    g.turn_on(Preview::Outposts).unwrap();
    g.turn_on(Preview::Fight).unwrap();
    g.join(ANN, "Ann").unwrap();
    g.give(TxId(1), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 100_000));
    let (mut places, mut seen) = (Vec::<(String, Pose, EntityId)>::new(), 0);
    let mut bought = HashSet::new();
    for b in scene() {
        for p in &b.place.points {
            let sells = match p.name.as_str() {
                "term_gunsmith" => vec!["ammo", "blade", "gun", "part"],
                "term_outfitter" => vec!["armour"],
                "term_clinic" => vec!["care"],
                // The game offers these in the crew room of every medium hangar, as in the lodgings.
                "term_guns" => vec!["ammo", "blade", "gun", "part", "thrown"],
                "term_wardrobe" => vec!["armour"],
                _ => continue,
            };
            let at = format!("{} in {}", p.name, b.name);
            g.move_person(ANN, b.out(p.at, DQuat::IDENTITY));
            for _ in 0..5 {
                g.step(|_, _| Control::None);
            }
            // The client is told of a place once, on the way in.
            for (_, m) in g.take_out() {
                if let ToClient::Spawn { id, kind: EntityKind::Place { name }, pose, .. } = m {
                    places.push((name, pose, id));
                }
            }
            let here = |(name, pose, _): &&(String, Pose, EntityId)| name == b.name && pose.frame == b.pose.frame && pose.pos.distance(b.pose.pos) < 0.1;
            let target = places.iter().find(here).map(|p| p.2).unwrap_or_else(|| panic!("{at}: the client never heard of the place"));
            let point = p.name.clone();
            g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Browse { target, point: point.clone() })).unwrap_or_else(|e| panic!("{at}: {e:?}"));
            let rows = g.take_out().into_iter().find_map(|(_, m)| match m {
                ToClient::Event(GameEvent::Fight(FightEvent::Shelf { rows, .. })) => Some(rows),
                _ => None,
            }).unwrap();
            let cheap = rows.iter().min_by_key(|r| r.price).unwrap().id.clone();
            let mut kinds: Vec<String> = rows.into_iter().map(|r| r.kind).collect();
            kinds.sort();
            kinds.dedup();
            assert_eq!(kinds, sells, "{at}");
            seen += 1;
            if !bought.insert((b.name, p.name.as_str())) {
                continue; // one of each kind of place, or her locker would be full
            }
            let buy = FightAction::Buy { target, point, id: cheap, count: 1 };
            g.request(ANN, TxId(rand::random()), Action::Fight(buy)).unwrap_or_else(|e| panic!("{at}: {e:?}"));
        }
    }
    assert!(seen >= 40, "only {seen} counters");
}
