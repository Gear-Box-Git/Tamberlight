//! Ways on foot through a building, worked out from its solid boxes alone, so that a changed layout needs no
//! new ones. Only for people who are there for show. Doors count as shut, because those people open none.

use glam::{DVec2, DVec3};
use std::{cmp::Reverse, collections::{BinaryHeap, HashMap, HashSet}};
use tl_sim::place::{Block, Nearest, Place};

/// Metres between the points looked at.
const CELL: f64 = 0.25;
/// Room a walker needs on each side, and overhead.
const WIDE: f64 = 0.3;
const TALL: f64 = 1.85;
/// What they step up or down without breaking stride.
const STEP: f64 = 0.22;
/// They keep this far from where others stand, if they can.
const APART: f64 = 0.8;
/// How many steps of the way standing that near to others is worth going round for.
const ROUND: u32 = 12;
/// People keep this far to the right, where there is room, so that two can pass.
const RIGHT: f64 = 0.28;
/// They go no further than this from where somebody stands, metres. Some places have kilometres of canyon floor.
const ROAM: f64 = 16.0;
const BUCKET: f64 = 2.0;

type Key = (i32, i32, i32);

struct Solid<'a> {
    near: HashMap<(i32, i32), Vec<&'a Block>>,
}

impl<'a> Solid<'a> {
    fn new(blocks: impl Iterator<Item = &'a Block>) -> Self {
        let mut near: HashMap<_, Vec<_>> = HashMap::new();
        for b in blocks {
            let r = (0..3).map(|i| (b.rot * (DVec3::AXES[i] * b.half[i])).abs()).sum::<DVec3>() + DVec3::splat(WIDE);
            let cell = |v: f64| (v / BUCKET).floor() as i32;
            for x in cell(b.at.x - r.x)..=cell(b.at.x + r.x) {
                for z in cell(b.at.z - r.z)..=cell(b.at.z + r.z) {
                    near.entry((x, z)).or_default().push(b);
                }
            }
        }
        Self { near }
    }

    fn at(&self, x: f64, z: f64) -> &[&'a Block] {
        self.near.get(&((x / BUCKET).floor() as i32, (z / BUCKET).floor() as i32)).map_or(&[], Vec::as_slice)
    }

    /// The floor within a step of height `y`.
    fn floor(&self, x: f64, z: f64, y: f64) -> Option<f64> {
        self.at(x, z).iter().filter_map(|b| b.top(x, z)).filter(|t| (t - y).abs() <= STEP).reduce(f64::max)
    }

    fn clear(&self, feet: DVec3) -> bool {
        self.at(feet.x, feet.z).iter().all(|b| {
            (2..=10).map(|i| feet + DVec3::Y * (TALL * f64::from(i) / 10.0)).all(|p| match b.nearest(p) {
                Nearest::Outside(q) => (q - p).with_y(0.0).length() > WIDE || (q.y - p.y).abs() > 0.1,
                Nearest::Inside { .. } => false,
            })
        })
    }

    /// Floor to walk on, and none of it at the edge of a drop.
    fn walkable(&self, x: f64, z: f64, y: f64) -> Option<f64> {
        let y = self.floor(x, z, y)?;
        let held = [(WIDE, 0.0), (-WIDE, 0.0), (0.0, WIDE), (0.0, -WIDE)].iter().all(|(a, b)| self.floor(x + a, z + b, y).is_some());
        (held && self.clear(DVec3::new(x, y, z))).then_some(y)
    }
}

/// Everywhere in one building that can be walked to from where people stand in it.
pub struct Ways {
    /// Height of the floor, and whether someone stands there.
    floor: HashMap<Key, (f64, bool)>,
    /// Which part of the building each belongs to, by the number of the first stand found in it.
    part: HashMap<Key, u32>,
    /// Where people come from and go to: before doors and lifts, and the far ends of each part.
    pub exits: Vec<DVec3>,
}

fn cell(p: DVec3) -> (i32, i32) {
    ((p.x / CELL).round() as i32, (p.z / CELL).round() as i32)
}
fn key(x: i32, z: i32, y: f64) -> Key {
    (x, z, (y / 1.5).round() as i32)
}
fn spot(k: Key, y: f64) -> DVec3 {
    DVec3::new(f64::from(k.0) * CELL, y, f64::from(k.1) * CELL)
}
const ROUNDABOUT: [(i32, i32); 8] = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)];

impl Ways {
    /// `stands` are all the places where anybody may be standing.
    pub fn new(place: &Place, stands: &[DVec3]) -> Self {
        let swung: Vec<Block> = place.colliders.iter().filter_map(|b| Some(place.point(b.point.as_ref()?)?.moved(b, 1.0))).collect();
        let solid = Solid::new(place.colliders.iter().chain(&swung));
        let bucket = |p: DVec3| ((p.x / BUCKET).floor() as i32, (p.z / BUCKET).floor() as i32);
        let n = (ROAM / BUCKET) as i32;
        let about: HashSet<(i32, i32)> = stands.iter().map(|s| bucket(*s)).flat_map(|(x, z)| (-n..=n).flat_map(move |i| (-n..=n).map(move |k| (x + i, z + k)))).collect();
        let mut ways = Self { floor: HashMap::new(), part: HashMap::new(), exits: Vec::new() };
        for (n, s) in (0..).zip(stands) {
            let (x, z) = cell(*s);
            // Somebody may stand closer to a wall than anyone would walk.
            let near = (-3..=3).flat_map(|i| (-3..=3).map(move |k| (x + i, z + k)));
            let near = near.filter_map(|(x, z)| Some(spot((x, z, 0), solid.walkable(f64::from(x) * CELL, f64::from(z) * CELL, s.y)?)));
            let Some(start) = near.min_by(|a, b| a.distance(*s).total_cmp(&b.distance(*s))) else { continue };
            let (y, (x, z)) = (start.y, cell(start));
            let first = key(x, z, y);
            if ways.part.contains_key(&first) {
                continue;
            }
            let (mut todo, mut ends) = (vec![(first, y)], [spot(first, y); 4]);
            ways.part.insert(first, n);
            while let Some((k, y)) = todo.pop() {
                let here = spot(k, y);
                ways.floor.insert(k, (y, stands.iter().any(|s| s.distance(here) < APART)));
                let further = [here.x > ends[0].x, here.x < ends[1].x, here.z > ends[2].z, here.z < ends[3].z];
                further.into_iter().zip(&mut ends).filter(|(f, _)| *f).for_each(|(_, e)| *e = here);
                for (dx, dz) in &ROUNDABOUT[..4] {
                    let (x, z) = (k.0 + dx, k.1 + dz);
                    if !about.contains(&bucket(spot((x, z, 0), 0.0))) {
                        continue;
                    }
                    let Some(y) = solid.walkable(f64::from(x) * CELL, f64::from(z) * CELL, y) else { continue };
                    let next = key(x, z, y);
                    if let std::collections::hash_map::Entry::Vacant(free) = ways.part.entry(next) {
                        free.insert(n);
                        todo.push((next, y));
                    }
                }
            }
            ways.exits.extend(ends.into_iter().filter(|e| e.distance(*s) > 6.0));
        }
        let doors = place.points.iter().filter(|p| ["door", "lift"].contains(&p.kind.as_str()));
        let doors: Vec<_> = doors.filter_map(|p| ways.nearest(p.at, 1.5)).map(|k| spot(k, ways.floor[&k].0)).collect();
        ways.exits.extend(doors);
        ways.exits.sort_by(|a, b| a.to_array().partial_cmp(&b.to_array()).expect("plain numbers"));
        ways.exits.dedup_by(|a, b| a.distance(*b) < 2.0);
        ways
    }

    fn nearest(&self, at: DVec3, within: f64) -> Option<Key> {
        let (x, z) = cell(at);
        let n = (within / CELL).ceil() as i32;
        let all = (-n..=n).flat_map(|i| (-n..=n).map(move |k| (x + i, z + k)));
        let all = all.flat_map(|(x, z)| [-0.7, 0.0, 0.7].map(|d| key(x, z, at.y + d))).filter_map(|k| Some((k, spot(k, self.floor.get(&k)?.0).distance(at))));
        all.filter(|(_, d)| *d <= within).min_by(|a, b| a.1.total_cmp(&b.1)).map(|(k, _)| k)
    }

    /// Whether `p` is somewhere to walk.
    fn open(&self, p: DVec3) -> Option<f64> {
        let (x, z) = cell(p);
        [-0.7, 0.0, 0.7].iter().filter_map(|d| self.floor.get(&key(x, z, p.y + d))).map(|f| f.0).find(|y| (y - p.y).abs() <= STEP * 1.5)
    }

    fn straight(&self, a: DVec3, b: DVec3) -> bool {
        let n = (a.distance(b) / (CELL * 0.5)).ceil().max(1.0) as i32;
        (0..=n).all(|i| {
            let p = a.lerp(b, f64::from(i) / f64::from(n));
            self.open(p).is_some_and(|y| (y - p.y).abs() < 0.06)
        })
    }

    /// The way from one place to another, a point every half metre or less, both ends included exactly.
    pub fn way(&self, from: DVec3, to: DVec3) -> Option<Vec<DVec3>> {
        let (a, b) = (self.nearest(from, 0.8)?, self.nearest(to, 0.8)?);
        if self.part[&a] != self.part[&b] {
            return None;
        }
        let guess = |k: Key| (DVec2::new(f64::from(k.0 - b.0), f64::from(k.1 - b.1)).length() * 10.0) as u32;
        let mut best: HashMap<Key, (u32, Key)> = HashMap::from([(a, (0, a))]);
        let mut todo = BinaryHeap::from([(Reverse(guess(a)), a)]);
        while let Some((Reverse(f), k)) = todo.pop() {
            if k == b {
                break;
            }
            let (gone, y) = (best[&k].0, self.floor[&k].0);
            if f > gone + guess(k) {
                continue;
            }
            for (dx, dz) in ROUNDABOUT {
                let step = |x: i32, z: i32| [-0.7, 0.0, 0.7].iter().map(|d| key(k.0 + x, k.1 + z, y + d)).find(|n| self.floor.get(n).is_some_and(|f| (f.0 - y).abs() <= STEP));
                let Some(n) = step(dx, dz) else { continue };
                if dx != 0 && dz != 0 && (step(dx, 0).is_none() || step(0, dz).is_none()) {
                    continue;
                }
                let cost = gone + if dx != 0 && dz != 0 { 14 } else { 10 } + if self.floor[&n].1 { ROUND * 10 } else { 0 };
                if best.get(&n).is_none_or(|b| cost < b.0) {
                    best.insert(n, (cost, k));
                    todo.push((Reverse(cost + guess(n)), n));
                }
            }
        }
        let mut cells = vec![b];
        while let Some((_, before)) = best.get(cells.last()?).filter(|b| b.1 != *cells.last().expect("never empty")) {
            cells.push(*before);
        }
        if *cells.last()? != a {
            return None;
        }
        cells.reverse();
        let line: Vec<DVec3> = cells.iter().map(|k| spot(*k, self.floor[k].0)).collect();
        Some(self.smooth(from, &line, to))
    }

    /// Cuts the corners that can be cut, keeps to the right and rounds what is left.
    fn smooth(&self, from: DVec3, line: &[DVec3], to: DVec3) -> Vec<DVec3> {
        let near_others = |a: DVec3, b: DVec3| {
            let n = (a.distance(b) / CELL).ceil() as i32;
            (1..n).any(|i| self.nearest(a.lerp(b, f64::from(i) / f64::from(n)), 0.3).is_some_and(|k| self.floor[&k].1))
        };
        let mut corners = vec![line[0]];
        let mut i = 0;
        while i + 1 < line.len() {
            let far = (i + 2..line.len().min(i + 60)).rev().find(|j| self.straight(line[i], line[*j]) && !near_others(line[i], line[*j]));
            i = far.unwrap_or(i + 1);
            corners.push(line[i]);
        }
        let mut out = vec![from];
        for w in corners.windows(2) {
            let n = (w[0].distance(w[1]) / 0.4).ceil().max(1.0);
            let way = (w[1] - w[0]).with_y(0.0).normalize_or_zero();
            let right = DVec3::new(-way.z, 0.0, way.x) * RIGHT;
            for i in 0..n as i32 {
                let p = w[0].lerp(w[1], f64::from(i) / n);
                let aside = p + right;
                out.push(self.open(aside).map_or(p, |y| aside.with_y(y)));
            }
        }
        // The ends are off the grid: no doubling back to reach it.
        out.retain(|p| p.distance(from) > 0.45 && p.distance(to) > 0.45);
        out.insert(0, from);
        out.push(to);
        for _ in 0..4 {
            for i in 1..out.len() - 1 {
                let mid = (out[i - 1] + out[i] * 2.0 + out[i + 1]) / 4.0;
                if let Some(y) = self.open(mid) {
                    out[i] = mid.with_y(y);
                }
            }
        }
        out
    }
}
