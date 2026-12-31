//! Simulated battles, flown with tl-flight, with odds instead of rounds that fly. What each crew is
//! worth is measured with the real thing, in `crates/tl-combat/tests/strength.rs`.

mod flight;

use flight::{fight, sum, wins};
use tl_systems::SystemsSpec;

/// SYS-016: nearly every ship lost in 1,000 fights was dead in space before anything worse.
#[test]
fn sys_016_ships_are_disabled_before_they_explode() {
    let solo = SystemsSpec::stoat();
    let lost = std::sync::atomic::AtomicU32::new(0);
    let first = sum(1000, |i| {
        let o = fight(&solo, 1, 1.0, i);
        lost.fetch_add(o.lost, std::sync::atomic::Ordering::Relaxed);
        o.disabled_first as f64
    });
    let share = first / lost.into_inner() as f64;
    println!("disabled first: {:.1}%", share * 100.0);
    assert!(share > 0.97, "{share}");
}

/// SYS-021: the same ship against the same three enemies, with and without its engineer.
#[test]
fn sys_021_an_engineer_keeps_the_ship_alive() {
    let ship = SystemsSpec::stoat_crew();
    let (with, without) = (wins(&ship, 3, 3.0, 40), wins(&ship, 2, 3.0, 40));
    assert!(with > without + 0.3, "{with} {without}");
}

#[test]
fn an_even_fight_is_even_and_does_not_drag_on() {
    let solo = SystemsSpec::stoat();
    let share = wins(&solo, 1, 1.0, 300);
    assert!((0.4..=0.6).contains(&share), "{share}");
    let time = sum(60, |i| fight(&solo, 1, 1.0, i).seconds) / 60.0;
    assert!((20.0..=90.0).contains(&time), "{time}");
}

#[test]
fn the_same_seed_gives_the_same_battle() {
    let ship = SystemsSpec::mastiff();
    let run = || fight(&ship, 4, 4.0, 77);
    assert_eq!(run(), run());
}
