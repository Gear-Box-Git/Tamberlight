//! How the computer's fighters fight, and fights inside a ship, in the real game with the network left out.

use glam::DVec3;
use std::{collections::HashMap, path::Path};
use tl_core::{fight::*, msg::*, test::TestAsk, AccountId, EntityId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::Own;

const ANN: AccountId = AccountId(3000);
type G = Game<MemoryStorage>;

fn open() -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = ["tern", "magpie"].map(|m| (m.to_string(), ShipSpec::from_ron(&std::fs::read_to_string(data.join(format!("ships/{m}.ron"))).unwrap()).unwrap()));
    let mut game = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), HashMap::from(ships), 1_000_000).unwrap();
    game.start = Start::Flat;
    game.allow_tests();
    game.turn_on(Preview::Fight).unwrap();
    game.join(ANN, "Ann").unwrap();
    game
}

fn foot(g: &G) -> FootState {
    match g.snapshot(ANN).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    }
}

fn test(g: &mut G, ask: TestAsk) {
    g.request(ANN, TxId(rand::random()), Action::Test(ask)).unwrap();
}

fn heard(g: &mut G) -> Vec<FightEvent> {
    g.take_out().into_iter().filter(|(a, _)| *a == ANN).filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(e)) = m { Some(e) } else { None }).collect()
}


fn at_the_gorge() -> G {
    let mut g = open();
    test(&mut g, TestAsk::Mend);
    test(&mut g, TestAsk::Arm { guns: vec!["ostrell_p9".into(), "ostrell_sp2".into()] });
    test(&mut g, TestAsk::Go { to: "gorge_camp/arrive_1".into(), ship: false });
    g
}

#[test]
fn robbers_hide_shout_and_take_their_time_to_hit() {
    let mut g = at_the_gorge();
    let (mut shouts, mut shots, mut stung, mut first_hit) = (HashMap::<Shout, u32>::new(), 0, 0, None);
    let (mut hidden, mut seen, mut crouched) = (0, 0, 0);
    let mut spots: HashMap<EntityId, Vec<DVec3>> = HashMap::new();
    let at = foot(&g).pos;
    let ahead = FootInput { yaw: foot(&g).last_input_yaw, ..FootInput::default() };
    for tick in 0..60 * 30 {
        // She walks a third of the way in, then stands there and does nothing.
        let walk = foot(&g).pos.distance(at) < 9.0;
        let input = FootInput { move_dir: if walk { DVec3::NEG_Z } else { DVec3::ZERO }, ..ahead };
        g.step(|_, _| Control::Foot(input));
        g.with_fight(|f, h| {
            let eye = |who| f.fighter(who).map(|f| Pose { pos: f.eye(), ..f.foot.pose() }).unwrap();
            let me = eye(ANN);
            for (id, who, kind, pose) in f.people() {
                if !kind.starts_with("robber") || f.fighter(who).unwrap().mind.as_ref().unwrap().foe.is_none() {
                    continue;
                }
                seen += 1;
                let chest = eye(who);
                let frame = h.around.open_frame(&me);
                let (a, b) = (h.around.pose_in(&me, frame).unwrap().pos, h.around.pose_in(&chest, frame).unwrap().pos);
                hidden += u32::from(!h.around.clear(frame, a, b));
                crouched += u32::from(chest.pos.distance(pose.pos) < 1.3);
                if tick % 30 == 0 {
                    spots.entry(id).or_default().push(pose.pos);
                }
            }
        });
        for e in heard(&mut g) {
            match e {
                FightEvent::Shout { what, .. } => *shouts.entry(what).or_default() += 1,
                FightEvent::Shots { burst, .. } => shots += burst.shots.len(),
                FightEvent::Stung { .. } => {
                    stung += 1;
                    first_hit = first_hit.or(Some((tick, shots)));
                }
                _ => {}
            }
        }
        if !g.fighting().unwrap().body_of(ANN).unwrap().is_up() {
            println!("down after {} s", tick / 30);
            break;
        }
    }
    println!("shouts {shouts:?}, shots {shots}, hits {stung}, first {first_hit:?}, hidden {hidden} and crouched {crouched} of {seen}");
    for (id, at) in &spots {
        println!("{id:?} went {:.1} m", at.windows(2).map(|w| w[0].distance(w[1])).sum::<f64>());
    }
    assert!(shouts.contains_key(&Shout::Found));
    assert!(hidden * 4 > seen, "they keep behind things");
    let (_, before) = first_hit.expect("whoever stands in the open is hit in the end");
    assert!(before > 5, "but not by the first shots: {before}");
}
