//! Finds free places near a point of a building for a named character's `evening`:
//! `cargo run -p tl-residents --example evenings -- vantry 59.5 0.3 0`

use glam::DVec3;
use std::path::Path;
use tl_residents::{crowd::{clear_of, room_at}, stage::Near, Library, Stages};

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let middle = DVec3::from_array([1, 2, 3].map(|i| args[i].parse().expect("a number")));
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    tl_world::set_outposts(true);
    let library = Library::load(&data).unwrap();
    let stages = Stages::load(&data, &library).unwrap();
    let place = &tl_sim::scene().iter().find(|b| b.name == args[0]).expect("no such building").place;
    let mut taken: Vec<DVec3> = library.setting.stands.iter().filter(|s| s.spot.near == Near::Place(args[0].clone())).map(|s| s.spot.at.into()).collect();
    let mut near: Vec<DVec3> = (-20..=20).flat_map(|i| (-20..=20).map(move |k| middle + DVec3::new(f64::from(i), 0.0, f64::from(k)) * 0.25)).collect();
    near.sort_by(|a, b| a.distance(middle).total_cmp(&b.distance(middle)));
    // Nothing stands nearer than 1.5 m to a named character, except whoever they talk to.
    for p in near.into_iter().filter_map(|p| room_at(place, p)) {
        if clear_of(&stages, &args[0], p).is_none() && taken.iter().all(|t| t.distance(p) > 1.55) {
            println!("({:.2}, {:.2}, {:.2})", p.x, p.y, p.z);
            taken.push(p);
        }
    }
}
