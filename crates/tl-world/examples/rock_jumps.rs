//! How far the rocks of the belt slide on the screen when a piece gives way to its four finer ones, in pixels of a 1920
//! wide picture of 75 degrees. `cargo run -p tl-world --example rock_jumps -- [detail]`
use tl_world::{rock::ROCK_CELLS, terrain::PieceId, belt::Belt, World};

fn main() {
    let detail: f64 = std::env::args().nth(1).and_then(|a| a.parse().ok()).unwrap_or(0.75);
    let (w, n) = (World::tamber(), ROCK_CELLS);
    let b = Belt::grindstone(&w);
    let lens = 960.0 / 37.5f64.to_radians().tan();
    for (size, s) in b.data().sizes.iter().enumerate() {
        let all = b.rocks_of_size(size, b.station().0, f64::min(40.0 * s.least + 20_000.0, 300_000.0));
        for rock in all.iter().take(3) {
            print!("radius {:6.0} m, form {:2}", rock.radius, rock.form);
            for depth in 1..rock.finest() {
                let far = rock.piece(PieceId { depth, ..PieceId::under(glam::DVec3::new(0.3, 0.5, 0.81).normalize(), depth) });
                let gap = far.id.edge(rock.radius) * detail;
                let mut off = Vec::new();
                for near in far.id.children().map(|c| rock.piece(c)) {
                    let (x0, y0) = ((near.id.x - far.id.x * 2) as usize * n, (near.id.y - far.id.y * 2) as usize * n);
                    for k in 0..(n + 1) * (n + 1) {
                        let (x, y) = (x0 + k % (n + 1), y0 + k / (n + 1));
                        let (a, c) = ((y / 2) * (n + 1) + x / 2, y.div_ceil(2) * (n + 1) + x.div_ceil(2));
                        let was = far.origin + (far.points[a] + far.points[c]).as_dvec3() * 0.5;
                        off.push((near.origin + near.points[k].as_dvec3()).distance(was));
                    }
                }
                off.sort_by(f64::total_cmp);
                let of = |q: f64| off[((off.len() - 1) as f64 * q) as usize] / gap * lens;
                print!("  {gap:4.0}m {:3.0}/{:3.0}", of(0.9), of(0.999));
            }
            println!();
        }
    }
}
