//! Which spots of a building can be walked between: `cargo run -p tl-residents --example ways -- vantry`

use glam::DVec3;
use std::path::Path;
use tl_residents::{stage::Near, ways::Ways, Library};

fn main() {
    let name = std::env::args().nth(1).expect("a building");
    tl_world::set_outposts(true);
    let library = Library::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap();
    let stands: Vec<_> = library.setting.stands.iter().filter(|s| s.spot.near == Near::Place(name.clone())).collect();
    let at: Vec<DVec3> = stands.iter().map(|s| s.spot.at.into()).collect();
    let ways = Ways::new(&tl_sim::scene().iter().find(|b| b.name == name).expect("no such building").place, &at);
    let mut left: Vec<usize> = (0..at.len()).collect();
    while let Some(first) = left.first().copied() {
        let (with, rest): (Vec<_>, Vec<_>) = left.into_iter().partition(|i| *i == first || ways.way(at[first], at[*i]).is_some());
        println!("together:");
        with.iter().for_each(|i| println!("  {} {:.1}", stands[*i].address, at[*i]));
        ways.exits.iter().filter(|e| ways.way(at[first], **e).is_some()).for_each(|e| println!("  exit {e:.1}"));
        left = rest;
    }
}
