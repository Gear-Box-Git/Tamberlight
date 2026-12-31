//! Simulated battles. Full figures: `cargo run --release -p tl-systems --example tournament`.

use tl_systems::{arena::*, SystemsSpec};

/// Splits work over the machine's cores and adds up the answers.
fn sum(fights: u64, f: impl Fn(u64) -> f64 + Sync) -> f64 {
    let cores = std::thread::available_parallelism().map_or(2, |n| n.get() as u64);
    std::thread::scope(|s| {
        let f = &f;
        let jobs: Vec<_> =
            (0..cores).map(|c| s.spawn(move || (c..fights).step_by(cores as usize).map(f).sum::<f64>())).collect();
        jobs.into_iter().map(|j| j.join().unwrap()).sum()
    })
}

fn wins(ship: &SystemsSpec, crew: usize, worth: f64, fights: u64) -> f64 {
    let solo = SystemsSpec::stoat();
    sum(fights, |i| win_share(ship, crew, &solo, worth, 1, 900 + i * 31)) / fights as f64
}

/// SYS-019: 1, 2, 3 and 4 people are worth 0.9, 2.4, 3.7 and 5 one-seaters, within a tenth. So a
/// ship beats a tenth fewer more often than not, and loses to a tenth more.
#[test]
fn sys_019_crew_strength() {
    let targets = [0.9, 2.4, 3.7, 5.0];
    for ship in [SystemsSpec::stoat_crew(), SystemsSpec::mastiff()] {
        for (i, target) in targets.iter().take(ship.seats.len()).enumerate() {
            let (fewer, more) = (wins(&ship, i + 1, target * 0.9, 60), wins(&ship, i + 1, target * 1.1, 60));
            assert!(fewer > 0.5 && more < 0.5, "{} with {}: won {fewer:.2} and {more:.2}", ship.name, i + 1);
        }
    }
}

/// SYS-016: nearly every ship lost in 1,000 fights was dead in space before anything worse.
#[test]
fn sys_016_ships_are_disabled_before_they_explode() {
    let solo = SystemsSpec::stoat();
    let lost = std::sync::atomic::AtomicU32::new(0);
    let first = sum(1000, |i| {
        let o = duel(&solo, 1, &solo, 1.0, i);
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
    let time = sum(60, |i| duel(&solo, 1, &solo, 1.0, i).seconds) / 60.0;
    assert!((20.0..=90.0).contains(&time), "{time}");
}

#[test]
fn the_same_seed_gives_the_same_battle() {
    let ship = SystemsSpec::mastiff();
    let fight = || duel(&ship, 4, &SystemsSpec::stoat(), 4.0, 77);
    assert_eq!(fight(), fight());
}
