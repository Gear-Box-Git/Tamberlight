//! Gives those who stand about something to do. Run from the repository's top folder:
//! `cargo run --release -p tl-residents --example busy BUILDING...`
//! for those buildings, or for all of them without any,
//! writes `data/characters/setting/spots.ron` again, with the same spots: those who stand alone move a step to
//! the nearest worktop or wall that is free, and everyone gets a `busy`. Then it writes
//! `client/places/rounds.json`: people who walk from one thing to do to the next, in buildings that have spots
//! but nobody walking about.

use glam::DVec3;
use std::{collections::{BTreeMap, VecDeque}, fmt::Write, path::Path};
use tl_residents::{crowd::{clear_of, room_at, Stand}, stage::{Busy, Near}, Library, Stages};
use tl_sim::place::{Nearest, Place};

/// Somebody facing `yaw` degrees looks this way.
fn way(yaw: f64) -> DVec3 {
    DVec3::NEG_Z.rotate_y(yaw.to_radians())
}

fn solid(place: &Place, p: DVec3) -> bool {
    place.colliders.iter().any(|b| b.at.distance(p) < b.half.length() + 0.1 && matches!(b.nearest(p), Nearest::Inside { .. }))
}

/// A worktop for both hands, with air over it.
fn worktop(place: &Place, at: DVec3, yaw: f64) -> bool {
    let side = way(yaw).cross(DVec3::Y);
    [-0.17, 0.0, 0.17].iter().all(|x| {
        let p = at + way(yaw) * 0.47 + side * *x;
        solid(place, p + DVec3::Y * 0.9) && [1.03, 1.2, 1.5].iter().all(|y| !solid(place, p + DVec3::Y * *y))
    })
}

/// A flat wall just behind, as wide and as tall as a back. Scaffolding has thin sheets for walls, and nothing to see there.
fn wall(place: &Place, at: DVec3, yaw: f64) -> bool {
    let side = way(yaw).cross(DVec3::Y);
    [-0.2, 0.0, 0.2].iter().all(|x| {
        [0.95, 1.1, 1.2, 1.45].iter().all(|y| {
            let p = at + side * *x + DVec3::Y * *y;
            solid(place, p - way(yaw) * 0.385) && solid(place, p - way(yaw) * 0.48) && !solid(place, p - way(yaw) * 0.345)
        })
    })
}

fn usual(address: &str, n: usize) -> Busy {
    let drinks = ["noodles", "tea_house", "ice_bar", "long_table", "the_thaw", "kitchen", "cafe", "canteen", "diner", "tables", "stove", "table"];
    match () {
        () if drinks.iter().any(|d| address.ends_with(d)) => [Busy::Drink, Busy::Drink, Busy::Wait][n % 3],
        () => [Busy::Read, Busy::Wait, Busy::Read][n % 3],
    }
}

fn main() {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    tl_world::set_outposts(true);
    let library = Library::load(&data).unwrap();
    let stages = Stages::load(&data, &library).unwrap();
    let mut stands = library.setting.stands.clone();
    let old: Vec<(String, DVec3)> = stands.iter().map(|s| (building(s).to_string(), DVec3::from(s.spot.at))).collect();
    let mut tally: BTreeMap<String, usize> = BTreeMap::new();
    let only: Vec<String> = std::env::args().skip(1).collect();
    let asked = |name: &str| only.is_empty() || only.iter().any(|o| o == name);
    for i in 0..stands.len() {
        if !asked(&old[i].0) {
            continue;
        }
        let (name, at) = old[i].clone();
        let place = &tl_sim::scene().iter().find(|b| b.name == name).unwrap().place;
        let n = stands[..i].iter().filter(|s| s.address == stands[i].address).count();
        let pair = old.iter().enumerate().any(|(j, o)| j != i && o.0 == name && o.1.distance(at) < 1.6);
        stands[i].busy = usual(&stands[i].address, n);
        if !pair {
            let free = |p: DVec3| {
                let others = stands.iter().enumerate().filter(|(j, s)| *j != i && building(s) == name);
                room_at(place, p).filter(|q| q.distance(p) < 0.1).is_some() && clear_of(&stages, &name, p).is_none() && others.into_iter().all(|(_, s)| DVec3::from(s.spot.at).distance(p) > 1.5)
            };
            let mut best: Option<(f64, DVec3, f64, Busy)> = None;
            for (x, z) in (-30..=30).flat_map(|x| (-30..=30).map(move |z| (x, z))) {
                let p = at + DVec3::new(f64::from(x), 0.0, f64::from(z)) * 0.05;
                let far = p.distance(at);
                if far > 1.5 || best.is_some_and(|b| b.0 <= far) {
                    continue;
                }
                for k in 0..4 {
                    let yaw = f64::from(k) * 90.0;
                    // Work is worth a longer walk than a rest.
                    for (busy, cost, fits) in [(Busy::Work, 0.0, worktop as fn(&Place, DVec3, f64) -> bool), (Busy::Lean, 0.5, wall)] {
                        if best.is_none_or(|b| far + cost < b.0) && fits(place, p, yaw) && free(p) {
                            best = Some((far + cost, p, yaw, busy));
                        }
                    }
                }
            }
            if let Some((_, p, yaw, busy)) = best {
                stands[i].spot.at = (p.x, p.y, p.z);
                stands[i].spot.yaw = yaw;
                stands[i].busy = busy;
            }
        }
        *tally.entry(format!("{:?}{}", stands[i].busy, if pair { " in twos" } else { "" })).or_default() += 1;
    }
    eprintln!("{tally:?}");
    let mut out = String::from("// Where simulated residents stand, by the address they are at (see places.ron), and what they are busy with\n// there when nobody faces them to talk to (`Busy` in crates/tl-residents/src/stage.rs).\n// Found with the examples `spots` and then `busy` of tl-residents; the tests hold them clear of walls and of the\n// named characters. Add or move any by hand.\n{\n");
    let mut last = "";
    for s in &stands {
        if s.address != last {
            if !last.is_empty() {
                out.push_str("    ],\n");
            }
            writeln!(out, "    {:?}: [", s.address).unwrap();
            last = &s.address;
        }
        let (x, y, z) = s.spot.at;
        writeln!(out, "        (near: Place({:?}), at: ({x:.2}, {y:.2}, {z:.2}), yaw: {:.1}, busy: {:?}),", building(s), s.spot.yaw, s.busy).unwrap();
    }
    out.push_str("    ],\n}\n");
    std::fs::write(data.join("characters/setting/spots.ron"), out).unwrap();
    rounds(&data, &library, &stages, &stands, &asked);
}

fn building(s: &Stand) -> &str {
    let Near::Place(name) = &s.spot.near else { panic!("{s:?} is not in a building") };
    name
}

const CELL: f64 = 0.25;
type At = (i32, i32);

/// Walks for buildings where nobody has one.
fn rounds(data: &Path, library: &Library, stages: &Stages, stands: &[Stand], asked: &dyn Fn(&str) -> bool) {
    const DYES: [&str; 8] = ["#8FA6B8", "#C9CDD0", "#5E6B72", "#A9B7A4", "#6B5442", "#D8A24A", "#7A5C6E", "#4F6A5B"];
    let mut by: BTreeMap<&str, Vec<&Stand>> = BTreeMap::new();
    stands.iter().for_each(|s| by.entry(building(s)).or_default().push(s));
    let file = data.join("../client/places/rounds.json");
    let mut out: BTreeMap<String, Vec<serde_json::Value>> = serde_json::from_str(&std::fs::read_to_string(&file).unwrap()).unwrap();
    for (name, all) in by {
        if !asked(name) {
            continue;
        }
        out.remove(name);
        let text = std::fs::read_to_string(data.join(format!("../client/assets/places/{name}.json"))).unwrap();
        let drawn: serde_json::Value = serde_json::from_str(&text).unwrap();
        if drawn.get("residents").is_some() {
            continue;
        }
        let place = &tl_sim::scene().iter().find(|b| b.name == name).unwrap().place;
        // No more of them than there are people to live there: an outpost is not a town.
        let most = library.setting.home(name).map_or(5, |h| (h.residents as usize).div_ceil(6).min(5));
        let mut made = Vec::new();
        let mut used: Vec<DVec3> = Vec::new();
        for s in &all {
            if made.len() >= most {
                break;
            }
            let from = DVec3::from(s.spot.at);
            if used.iter().any(|u| u.distance(from) < 6.0) {
                continue;
            }
            // Floor to walk on around here, all joined up. Nobody brushes past those who stand.
            let room = |p: DVec3| all.iter().map(|o| DVec3::from(o.spot.at).distance(p)).fold(9.0, f64::min);
            let clear = |p: DVec3| room(p) > 1.05 && clear_of(stages, name, p).is_none();
            let spot = |c: At| DVec3::new(from.x + f64::from(c.0) * CELL, from.y, from.z + f64::from(c.1) * CELL);
            let mut floor: BTreeMap<At, Option<At>> = BTreeMap::new();
            let good = |c: At| {
                let p = spot(c);
                p.distance(from) < 13.0 && clear(p) && room_at(place, p).is_some_and(|q| (q.y - from.y).abs() < 0.02)
            };
            let Some(start) = (-8..=8).flat_map(|x| (-8..=8).map(move |z| (x, z))).filter(|c| good(*c) && room(spot(*c)) > 1.6).min_by(|a, b| spot(*a).distance(from).total_cmp(&spot(*b).distance(from))) else { continue };
            floor.insert(start, None);
            let mut next = VecDeque::from([start]);
            while let Some(c) = next.pop_front() {
                for d in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
                    let to = (c.0 + d.0, c.1 + d.1);
                    if !floor.contains_key(&to) && good(to) {
                        floor.insert(to, Some(c));
                        next.push_back(to);
                    }
                }
            }
            let straight = |a: DVec3, b: DVec3| {
                let n = (a.distance(b) / 0.1).ceil() as i32;
                (0..=n).all(|i| {
                    let p = a.lerp(b, f64::from(i) / f64::from(n.max(1)));
                    clear(p) && room_at(place, p).is_some_and(|q| (q.y - from.y).abs() < 0.02)
                })
            };
            let worth = |c: &At| {
                let p = spot(*c);
                p.distance(spot(start)).min(9.0) + used.iter().map(|u| u.distance(p)).fold(5.0, f64::min) * 0.5
            };
            let Some(far) = floor.keys().copied().filter(|c| room(spot(*c)) > 1.6).max_by(|a, b| worth(a).total_cmp(&worth(b))) else { continue };
            let mut path = vec![far];
            while let Some(Some(c)) = floor.get(path.last().unwrap()) {
                path.push(*c);
            }
            path.reverse();
            let path: Vec<DVec3> = path.into_iter().map(spot).collect();
            // Only the corners that are needed.
            let (mut line, mut i) = (vec![path[0]], 0);
            while i + 1 < path.len() {
                let to = (i + 1..path.len()).rev().find(|j| straight(path[i], path[*j])).unwrap_or(i + 1);
                line.push(path[to]);
                i = to;
            }
            let long: f64 = line.windows(2).map(|w| w[0].distance(w[1])).sum();
            if long < 3.5 {
                continue;
            }
            used.extend([from, *line.last().unwrap()]);
            // At each end they turn to whatever is nearest: a wall, a rack, a machine.
            let face = |p: DVec3| {
                let free = |yaw: f64| (1..30).map(|i| f64::from(i) * 0.1).find(|d| solid(place, p + way(yaw) * *d + DVec3::Y * 1.1)).unwrap_or(3.0);
                (0..8).map(|k| f64::from(k) * 45.0).min_by(|a, b| free(*a).total_cmp(&free(*b))).unwrap()
            };
            let n = made.len();
            let ends = line.len() - 1;
            let stops: Vec<_> = line.iter().enumerate().map(|(k, p)| {
                let stay = if k == 0 || k == ends { [14.0, 9.0, 19.0, 11.0][(n + k) % 4] } else { 0.0 };
                serde_json::json!([round(p.x), round(p.y), round(p.z), stay, if stay > 0.0 { face(*p) } else { 0.0 }])
            }).collect();
            let look = (name.len() * 3 + n * 5) % 16;
            let body = ["m", "f", "m2", "f2"][look % 4];
            made.push(serde_json::json!({ "stops": stops, "body": body, "wear": if look % 5 == 0 { "dray" } else { "work" }, "dye": DYES[look % 8], "speed": 1.15 + 0.05 * (look % 5) as f64 }));
        }
        eprintln!("{name}: {} walk about", made.len());
        if !made.is_empty() {
            out.insert(name.into(), made);
        }
    }
    let mut text = String::from("{\n");
    for (i, (name, all)) in out.iter().enumerate() {
        let rows: Vec<String> = all.iter().map(|r| format!("    {r}")).collect();
        writeln!(text, "  {name:?}: [\n{}\n  ]{}", rows.join(",\n"), if i + 1 < out.len() { "," } else { "" }).unwrap();
    }
    text.push_str("}\n");
    std::fs::write(file, text).unwrap();
}

fn round(x: f64) -> f64 {
    (x * 1000.0).round() / 1000.0
}
