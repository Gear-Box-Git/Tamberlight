//! What a crew is worth, from whole fights under the game's own rules between computer-run crews of
//! equal skill. Full figures: `cargo run --release -p tl-combat --example strength`.

use std::collections::HashMap;
use tl_combat::trial::wins;
use tl_flight::ShipSpec;
use tl_systems::{spec::HULLS, SystemsSpec};

/// What each working ship is worth in one-seat Stoats with every seat filled. Our own figures: less
/// than an Ostrell warship of its size, and more for a bigger ship.
const FULL_CREW: [(&str, f64); 19] = [
    ("arc_44", 0.4),
    ("linnet", 0.5),
    ("pick", 0.5),
    ("fry", 0.6),
    ("wren", 0.6),
    ("tern", 0.7),
    ("stray", 0.75),
    ("conger", 1.1),
    ("magpie", 1.1),
    ("evensong", 1.2),
    ("relay", 1.2),
    ("drudge", 1.3),
    ("meridian", 1.6),
    ("gannet", 2.0),
    ("commons", 3.0),
    ("nocturne", 3.0),
    ("shoal", 3.5),
    ("slow_lorry", 4.0),
    ("patience", 13.0),
];

fn flights() -> HashMap<String, ShipSpec> {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let files = std::fs::read_dir(dir).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect()
}

/// How far 120 fights can be from the truth by luck alone.
const LUCK: f64 = 0.05;

/// SYS-019: 1, 2, 3 and 4 people are worth 0.9, 2.4, 3.7 and 5 one-seaters, within a tenth. So a
/// ship beats a tenth fewer more often than not, and loses to a tenth more.
#[test]
fn sys_019_crew_strength() {
    let flights = flights();
    let mut wrong = Vec::new();
    for (ship, seats) in [("stoat_crew", 3), ("mastiff", 4)] {
        for (i, target) in [0.9, 2.4, 3.7, 5.0].into_iter().take(seats).enumerate() {
            let win = |worth| wins(&flights, ship, i + 1, "stoat", worth, 120);
            let (fewer, more) = (win(target * 0.9), win(target * 1.1));
            println!("{ship} with {}: won {fewer:.2} and {more:.2}", i + 1);
            if fewer <= 0.5 - LUCK || more >= 0.5 + LUCK {
                wrong.push((ship, i + 1, fewer, more));
            }
        }
    }
    assert!(wrong.is_empty(), "{wrong:?}");
}

/// Every other ship, with all its seats filled, is within a quarter of what `FULL_CREW` says.
#[test]
fn working_ships_have_their_strength() {
    assert_eq!(FULL_CREW.len() + 3, HULLS.len(), "a ship has no strength to aim for");
    let flights = flights();
    let mut wrong = Vec::new();
    for (ship, target) in FULL_CREW {
        let crew = SystemsSpec::named(ship).unwrap().seats.len();
        let win = |worth| {
            let few = wins(&flights, ship, crew, "stoat", worth, 32);
            // Of 32 fights chance alone moves the share by a tenth either way, so near the limit many more decide.
            if (few - 0.5).abs() < 0.12 { wins(&flights, ship, crew, "stoat", worth, 240) } else { few }
        };
        let (fewer, more) = (win(target * 0.75), win(target * 1.25));
        println!("{ship}: won {fewer:.2} and {more:.2}");
        if fewer <= 0.5 || more >= 0.5 {
            wrong.push((ship, fewer, more));
        }
    }
    assert!(wrong.is_empty(), "{wrong:?}");
}

/// A pilot alone kept to the reach of the turret nobody sat in, and never fired the gun in the nose.
#[test]
fn a_pilot_alone_goes_near_enough_for_the_gun_they_have() {
    let flights = flights();
    for ship in ["magpie", "drudge"] {
        assert!(wins(&flights, ship, 1, "stoat", 0.3, 16) > 0.5, "{ship}");
    }
}
