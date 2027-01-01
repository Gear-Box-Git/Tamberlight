//! What each ship is worth in one-seat Stoats with 1 to 4 people aboard and then with every seat filled,
//! under the game's own rules. `cargo run --release -p tl-combat --example strength [fights] [ship...]`
use std::collections::HashMap;
use tl_combat::trial;
use tl_flight::ShipSpec;
use tl_systems::{spec::HULLS, SystemsSpec};

fn main() {
    let mut args = std::env::args().skip(1).peekable();
    let fights = args.next_if(|a| a.parse::<u64>().is_ok()).map_or(48, |a| a.parse().unwrap());
    let ships: Vec<_> = args.collect();
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let files = std::fs::read_dir(dir).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    let flights: HashMap<_, _> = files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect();
    println!("ship         crew 1 to 4, then full  (Ostrell targets 0.90 2.40 3.70 5.00)");
    for (file, _) in HULLS.iter().filter(|(f, _)| ships.is_empty() || ships.iter().any(|s| s == f)) {
        print!("{file:<12}");
        let full = SystemsSpec::named(file).unwrap().seats.len();
        for crew in (1..=full).filter(|c| *c <= 4 || *c == full) {
            print!(" {:.2}", trial::strength(&flights, file, crew, "stoat", fights));
        }
        println!();
    }
}
