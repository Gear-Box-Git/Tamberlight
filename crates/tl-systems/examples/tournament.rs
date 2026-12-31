//! Crew strengths from simulated battles, on every core.
//! `cargo run --release -p tl-systems --example tournament [fights]`
use tl_systems::{arena::*, SystemsSpec};

fn main() {
    let fights = std::env::args().nth(1).and_then(|a| a.parse().ok()).unwrap_or(200);
    let solo = SystemsSpec::stoat();
    println!("target        0.90 2.40 3.70 5.00");
    std::thread::scope(|scope| {
        let ships = [SystemsSpec::stoat_crew(), SystemsSpec::mastiff()];
        let rows = ships.map(|ship| {
            let jobs: Vec<_> = (1..=ship.seats.len())
                .map(|crew| {
                    let (ship, solo) = (ship.clone(), &solo);
                    scope.spawn(move || strength(&ship, crew, solo, fights, 1))
                })
                .collect();
            (ship.name, jobs)
        });
        for (name, jobs) in rows {
            print!("{name:<13}");
            for j in jobs {
                print!(" {:.2}", j.join().unwrap());
            }
            println!();
        }
    });
    let (mut lost, mut first, mut burst, mut time) = (0, 0, 0, 0.0);
    for i in 0..fights {
        let o = duel(&solo, 1, &solo, 1.0, 5000 + i);
        lost += o.lost;
        first += o.disabled_first;
        burst += o.exploded;
        time += o.seconds;
    }
    println!("one on one: {:.0} s, {lost} lost, {first} disabled first, {burst} blown up", time / fights as f64);
}
