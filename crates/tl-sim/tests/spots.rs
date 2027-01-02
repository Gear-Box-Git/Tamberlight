//! Places that the test menu sends people and ships to.

use tl_core::Tick;
use tl_sim::spots::{anywhere, find_spot};
use tl_world::World;

/// A row that named the ship seller's desk was refused, and left the player in their seat.
#[test]
fn every_row_of_the_test_menu_goes_to_a_place_that_is_there() {
    tl_world::set_outposts(true); // test mode has every preview on
    let (world, rows, mut seen) = (World::current(), include_str!("../../../client/test/try_list.gd"), 0);
    for what in ["foot", "ship"] {
        for to in rows.split(&format!("[\"{what}\", \"")).skip(1).map(|r| r.split('"').next().unwrap()) {
            // The server finds these itself.
            if to == "story" || to.starts_with("animal/") || to.starts_with("beaten/") || to.starts_with("raider/") {
                continue;
            }
            let spot = find_spot(&world, to).or_else(|| anywhere(&world, Tick(0), to)).unwrap_or_else(|| panic!("{what} {to}: no such place"));
            assert!(if what == "foot" { spot.foot.is_some() } else { spot.ship.is_some() }, "{what} {to}: not for that");
            seen += 1;
        }
    }
    assert!(seen > 30, "only {seen} found");
}
