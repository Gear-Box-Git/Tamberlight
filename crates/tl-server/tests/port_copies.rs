//! The halls of the outposts that are ports open copies too. A file of its own, because outposts are there
//! for the whole program.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::Control, AccountId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, Start};
use tl_sim::{ride, scene};

#[test]
fn a_full_hall_opens_a_copy_at_every_port_and_its_hangars_do_not() {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    g.start = Start::Hall;
    g.hall_holds(2);
    let who: Vec<_> = (0..4).map(|i| AccountId(3_500 + i)).collect();
    who.iter().for_each(|a| drop(g.join(*a, &format!("Guest {}", a.0)).unwrap()));
    assert_eq!(ride::halls().count(), 9);
    for hall in ride::halls() {
        let b = &scene()[hall];
        // In front of the ship desks, where everybody goes.
        let desk = b.place.points.iter().find(|p| p.name.starts_with("term_call")).unwrap_or_else(|| panic!("no ship desk at {}", b.name));
        for (i, a) in who.iter().enumerate() {
            g.move_person(*a, b.out(desk.at + DVec3::new(0.0, 0.05, 0.0) + DQuat::from_rotation_y(desk.yaw.to_radians()) * DVec3::new(0.3 * i as f64, 0.0, 0.0), DQuat::IDENTITY));
            (0..2).for_each(|_| g.step(|_, _| Control::None));
        }
        let at: Vec<_> = who.iter().map(|a| g.copy_of(*a)).collect();
        assert_eq!(at, [0, 0, 1, 1].map(|c| Some((hall, c))), "{}", b.name);
        // A lift brings them back together: a hangar has no copies.
        let station = ride::cars().iter().find(|c| c.built == hall).unwrap().station;
        let bay = ride::cars().iter().find(|c| c.station == station && c.pad.is_some()).unwrap();
        who.iter().for_each(|a| g.move_person(*a, bay.floor));
        (0..2).for_each(|_| g.step(|_, _| Control::None));
        assert!(who.iter().all(|a| g.copy_of(*a).is_none()), "a hangar of {} has copies", b.name);
    }
}
