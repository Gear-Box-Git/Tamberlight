//! Prints the floor of a cave, for a plan of it: `cargo run --example mine_plan -- "Hale Mine"`.
//! Each line is one triangle of floor: x, y, z of its three corners.
fn main() {
    let name = std::env::args().nth(1).expect("a cave's name");
    let world = tl_world::World::tamber();
    let caves = world.open_caves();
    let c = caves.all().iter().find(|c| c.name == name).expect("no such cave");
    let ids: Vec<_> = c.chunks_near(glam::DVec3::ZERO, 1e4, 1).collect();
    eprintln!("{} chunks", ids.len());
    for chunk in ids.into_iter().filter_map(|id| caves.chunk(id)) {
        for t in chunk.triangles[..chunk.solid].chunks(3) {
            if t.iter().all(|k| chunk.normals[*k as usize].y > 0.7) {
                let at = t.iter().map(|k| chunk.points[*k as usize]).map(|p| format!("{:.2} {:.2} {:.2}", p.x, p.y, p.z));
                println!("{}", at.collect::<Vec<_>>().join(" "));
            }
        }
    }
}
