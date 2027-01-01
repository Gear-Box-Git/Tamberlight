//! How far the ground moves on the screen when a piece gives way to its four finer ones, in pixels of a 1920 wide
//! picture of 75 degrees, at every named place. It slides there: see `Settling` in terrain.rs. `cargo run -p tl-world --example ground_jumps -- [detail]`
use tl_world::{terrain::{PieceId, ALWAYS_FINE, CELLS, FINEST}, World};

fn main() {
    let detail: f64 = std::env::args().nth(1).and_then(|a| a.parse().ok()).unwrap_or(1.3);
    let w = World::tamber();
    let lens = 960.0 / 37.5f64.to_radians().tan();
    let all: serde_json::Value = serde_json::from_str(include_str!("../../../data/world/places.json")).unwrap();
    for p in all.as_array().unwrap() {
        let (moon, foot) = (p["body"].as_u64().unwrap_or(0) as u16, &p["foot"]);
        let Some(b) = w.body(moon).filter(|b| b.ground.is_some()) else { continue };
        let foot = glam::DVec3::new(foot[0].as_f64().unwrap(), foot[1].as_f64().unwrap(), foot[2].as_f64().unwrap());
        print!("{:34}", p["id"].as_str().unwrap());
        for depth in 5..FINEST {
            let far = w.piece(moon, PieceId::under(foot.normalize(), depth)).unwrap();
            let gap = (far.id.edge(b.radius) * detail).max(ALWAYS_FINE);
            let mut off: Vec<f64> = Vec::new();
            for near in far.id.children().into_iter().filter_map(|c| w.piece(moon, c)) {
                let row = CELLS + 1;
                let (x0, y0) = ((near.id.x - far.id.x * 2) as usize * CELLS, (near.id.y - far.id.y * 2) as usize * CELLS);
                for k in 0..row * row {
                    let (x, y) = (x0 + k % row, y0 + k / row);
                    let (i, j) = ((x / 2).min(CELLS - 1), (y / 2).min(CELLS - 1));
                    let (s, t) = ((x - i * 2) as f32 * 0.5, (y - j * 2) as f32 * 0.5);
                    let c = j * row + i;
                    let (a, b, c, d) = (far.points[c], far.points[c + 1], far.points[c + row], far.points[c + row + 1]);
                    let was = if s >= t { a + (b - a) * s + (d - b) * t } else { a + (c - a) * t + (d - c) * s };
                    off.push(((near.origin + near.points[k].as_dvec3()).length() - (far.origin + was.as_dvec3()).length()).abs());
                }
            }
            off.sort_by(f64::total_cmp);
            let of = |q: f64| off[((off.len() - 1) as f64 * q) as usize] / gap * lens;
            print!(" {depth}:{:4.0}m {:4.1}/{:5.1}", gap, of(0.9), of(0.999));
        }
        println!();
    }
}
