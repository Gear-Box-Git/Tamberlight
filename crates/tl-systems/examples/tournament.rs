//! Crew strengths in one-seat Stoats, from simulated battles flown with tl-flight, on every core.
//! `cargo run --release -p tl-systems --example tournament [fights] [ship...]`
#[path = "../tests/flight/mod.rs"]
mod flight;

use tl_systems::{spec::HULLS, SystemsSpec};

fn main() {
    let mut args = std::env::args().skip(1).peekable();
    let fights = args.next_if(|a| a.parse::<u64>().is_ok()).map_or(60, |a| a.parse().unwrap());
    let ships: Vec<_> = args.collect();
    println!("ship         crew 1 to 4, then full  (Ostrell targets 0.90 2.40 3.70 5.00)");
    for (file, _) in HULLS {
        if file == "stoat" || !ships.is_empty() && !ships.iter().any(|s| s == file) {
            continue;
        }
        let ship = SystemsSpec::named(file).unwrap();
        print!("{file:<12}");
        let full = ship.seats.len();
        for crew in (1..=full).filter(|&c| c <= 4 || c == full) {
            print!(" {:.2}", flight::strength(&ship, crew, fights));
        }
        println!();
    }
    if ships.is_empty() || ships.iter().any(|s| s == "stoat") {
        let solo = SystemsSpec::stoat();
        let (mut lost, mut first, mut burst, mut time) = (0, 0, 0, 0.0);
        for i in 0..fights {
            let o = flight::fight(&solo, 1, 1.0, 5000 + i);
            lost += o.lost;
            first += o.disabled_first;
            burst += o.exploded;
            time += o.seconds;
        }
        println!("one on one: {:.0} s, {lost} lost, {first} disabled first, {burst} blown up", time / fights as f64);
    }
}
