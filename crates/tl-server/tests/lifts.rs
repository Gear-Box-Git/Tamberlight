//! Lifts with people on and under them. A file of its own, because outposts are there for the whole program.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::{Action, Control}, AccountId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::Game;
use tl_sim::Own;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

#[test]
fn a_lift_comes_down_with_a_rider_at_its_rail_but_not_on_someone_below() {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    let bastion = tl_sim::scene().iter().find(|b| b.name == "ostrell_bastion").unwrap();
    let lift = bastion.place.point("lift_command").unwrap();
    let target = g.building_named("ostrell_bastion").unwrap();
    let height_of = |g: &Game<MemoryStorage>, who| {
        let Some((_, Some(Own::Person { state, .. }))) = g.own_view(who) else { panic!("seated") };
        (bastion.pose.rot.inverse() * (state.pos - bastion.pose.pos)).y
    };
    let height = |g: &Game<MemoryStorage>| height_of(g, ANN);
    let stand = |g: &mut Game<MemoryStorage>, who, at| g.move_person(who, bastion.out(lift.origin + at, DQuat::IDENTITY));
    let ride = |g: &mut Game<MemoryStorage>| {
        g.request(ANN, TxId(rand::random()), Action::Interact { target, point: "lift_command".into() }).unwrap();
        // Long enough to come down, turn back and be up again. The lowest she was.
        (0..(lift.seconds as u32 * 2 + 5) * 30).fold(f64::MAX, |low, _| {
            g.step(|_, _| Control::None);
            low.min(height(g))
        })
    };
    // As near to the rail as she can get.
    stand(&mut g, ANN, DVec3::new(1.25, 0.05, 0.0));
    ride(&mut g);
    let top = lift.travel.y;
    assert!((height(&g) - top).abs() < 0.3, "up at {}", height(&g));
    ride(&mut g);
    assert!(height(&g).abs() < 0.3, "still at {}", height(&g));

    ride(&mut g);
    stand(&mut g, BOB, DVec3::new(0.0, 0.05, 0.0));
    let low = ride(&mut g);
    let floor = height_of(&g, BOB);
    assert!(low - floor > 1.7 && (height(&g) - top).abs() < 0.3, "it went down to {low} on someone at {floor}, then to {}", height(&g));
}
