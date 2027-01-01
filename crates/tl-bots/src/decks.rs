//! Finding the way about inside a ship, on a grid of everywhere a person could stand with every
//! door open. The same rules as `art/ships/check.py`, with the route kept.

use glam::{DQuat, DVec3};
use std::{
    cmp::Reverse,
    collections::{BinaryHeap, HashMap},
};
use tl_sim::cabin::Cabin;

const CELL: f64 = 0.1;
/// Higher steps than this stop someone walking.
const STEP: f64 = 0.415;
const TALL: f64 = 1.82;
/// Half as wide as a person.
const HALF: f64 = 0.3;

type Cell = (i32, i32, i32);
/// How far a cell is from the start, the one before it, and the ladder between them.
type Reached = (u32, Option<(Cell, Option<usize>)>);

/// The decks, stairs and ramps of one ship standing on level ground, in its own axes.
pub struct Decks {
    low: DVec3,
    wide: (i32, i32),
    /// For each column of the grid, what is solid, lowest first.
    solid: Vec<Vec<(f32, f32)>>,
    disc: Vec<(i32, i32)>,
    /// The highest step to take, metres.
    pub step: f64,
}

/// A stretch of the way.
#[derive(Clone, Debug, PartialEq)]
pub enum Leg {
    Walk(Vec<DVec3>),
    /// The ladder's name, and whether to go up it.
    Climb(String, bool),
}

impl Decks {
    pub fn new(cabin: &Cabin, ground: f64) -> Self {
        Self::on_grid(cabin, ground, 0.0)
    }

    /// The same with the grid moved over by part of a cell. A crack between two floors that nobody
    /// would notice can swallow a whole row of one grid, and not of the other.
    pub fn on_grid(cabin: &Cabin, ground: f64, over: f64) -> Self {
        let open = cabin.all_open();
        let ends = cabin.entries.iter().map(|e| e.pos).chain(cabin.rooms.iter().flat_map(|r| [r.min, r.max]));
        let (low, high) = ends.fold((DVec3::INFINITY, DVec3::NEG_INFINITY), |(a, b), p| (a.min(p), b.max(p)));
        let (low, high) = (low - 3.0 + over, high + 3.0);
        let wide = (((high.x - low.x) / CELL) as i32 + 1, ((high.z - low.z) / CELL) as i32 + 1);
        let mut solid = vec![vec![(ground as f32 - 1.0, ground as f32)]; (wide.0 * wide.1) as usize];
        for b in cabin.solid(&open) {
            let turn = b.rot.inverse();
            let up = turn * DVec3::Y;
            // Or a thin rail would slip between the columns.
            let half = DVec3::from_array([0, 1, 2].map(|k| if up[k].abs() < 0.7 { b.half[k].max(CELL / 2.0 + 0.001) } else { b.half[k] }));
            let reach = [DVec3::X, DVec3::Y, DVec3::Z].iter().map(|a| (b.rot * *a * half.dot(*a)).abs()).sum::<DVec3>();
            let from = ((b.at - reach - low) / CELL).floor().max(DVec3::ZERO);
            let to = ((b.at + reach - low) / CELL).ceil();
            for i in from.x as i32..=(to.x as i32).min(wide.0 - 1) {
                for j in from.z as i32..=(to.z as i32).min(wide.1 - 1) {
                    let foot = DVec3::new(low.x + f64::from(i) * CELL, 0.0, low.z + f64::from(j) * CELL);
                    let p = turn * (foot - b.at);
                    let (mut near, mut far) = (f64::NEG_INFINITY, f64::INFINITY);
                    for k in 0..3 {
                        if up[k].abs() < 1e-9 {
                            if p[k].abs() > half[k] {
                                (near, far) = (1.0, -1.0);
                            }
                        } else {
                            let (a, c) = ((-half[k] - p[k]) / up[k], (half[k] - p[k]) / up[k]);
                            (near, far) = (near.max(a.min(c)), far.min(a.max(c)));
                        }
                    }
                    if far - near > 1e-6 {
                        solid[(i * wide.1 + j) as usize].push((near as f32, far as f32));
                    }
                }
            }
        }
        solid.iter_mut().for_each(|c| c.sort_by(|a, b| a.0.total_cmp(&b.0)));
        let k = (HALF / CELL).ceil() as i32;
        let near = |a: &(i32, i32)| f64::from(a.0).hypot(f64::from(a.1)) * CELL <= HALF + 0.005;
        let disc = (-k..=k).flat_map(|a| (-k..=k).map(move |b| (a, b))).filter(near).collect();
        Self { low, wide, solid, disc, step: STEP }
    }

    fn column(&self, i: i32, j: i32) -> &[(f32, f32)] {
        let inside = (0..self.wide.0).contains(&i) && (0..self.wide.1).contains(&j);
        if inside { &self.solid[(i * self.wide.1 + j) as usize] } else { &[] }
    }

    /// Room for a person whose feet are at `h`.
    fn room(&self, i: i32, j: i32, h: f64) -> bool {
        let (low, high) = ((h + self.step) as f32, (h + TALL) as f32);
        self.disc.iter().all(|(a, b)| !self.column(i + a, j + b).iter().any(|(c, e)| *c < high && *e > low))
    }

    /// A wall here, or a drop.
    fn edge(&self, i: i32, j: i32, h: f64) -> bool {
        let wall = |c: f64, e: f64| c < h + 1.5 && e > h + self.step;
        let col = || self.column(i, j).iter().map(|(c, e)| (f64::from(*c), f64::from(*e)));
        col().any(|(c, e)| wall(c, e)) || !col().any(|(_, e)| (e - h).abs() <= self.step)
    }

    /// Tops in a column within `STEP` of `h` where a person fits.
    fn floors(&self, i: i32, j: i32, h: f64, step: f64) -> impl Iterator<Item = f64> + '_ {
        let near = self.column(i, j).iter().map(|s| f64::from(s.1)).filter(move |t| (t - h).abs() <= step);
        near.filter(move |t| self.room(i, j, *t))
    }

    fn cell(&self, p: DVec3) -> (i32, i32) {
        let at = ((p - self.low) / CELL).round();
        (at.x as i32, at.z as i32)
    }
    fn at(&self, c: Cell) -> DVec3 {
        DVec3::new(self.low.x + f64::from(c.0) * CELL, f64::from(c.2) / 1000.0, self.low.z + f64::from(c.1) * CELL)
    }

    fn around(&self, p: DVec3) -> Vec<Cell> {
        let (i, j) = self.cell(p);
        let mut out: Vec<Cell> = Vec::new();
        for a in -6..=6 {
            for b in -6..=6 {
                out.extend(self.floors(i + a, j + b, p.y, 0.5).map(|h| (i + a, j + b, (h * 1000.0).round() as i32)));
            }
        }
        out.sort_by(|a, b| self.at(*a).distance_squared(p).total_cmp(&self.at(*b).distance_squared(p)));
        out
    }

    /// A short and easy way from where someone stands to a place `there` says yes to. `None` if there
    /// is no way.
    pub fn way(&self, cabin: &Cabin, from: DVec3, there: impl Fn(DVec3) -> bool) -> Option<Vec<Leg>> {
        let mut before: HashMap<Cell, Reached> = HashMap::new();
        let mut next = BinaryHeap::new();
        let start = *self.around(from).first()?;
        before.insert(start, (0, None));
        next.push(Reverse((0, start)));
        let mut end = None;
        while let Some(Reverse((far, c))) = next.pop() {
            if before[&c].0 < far {
                continue;
            }
            let here = self.at(c);
            if there(here) {
                end = Some(c);
                break;
            }
            let mut go = |to: Cell, by: Option<usize>, cost: u32| {
                let far = far + cost;
                let e = before.entry(to).or_insert((u32::MAX, None));
                if far < e.0 {
                    *e = (far, Some((c, by)));
                    next.push(Reverse((far, to)));
                }
            };
            for (a, b) in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
                for h in self.floors(c.0 + a, c.1 + b, here.y, self.step) {
                    // Up stairs from the front, not over the side, and not brushing walls and edges.
                    let steep = ((h - here.y).abs() / 0.1).powi(2) as u32;
                    let tight = u32::from([(4, 0), (-4, 0), (0, 4), (0, -4)].iter().any(|(x, z)| self.edge(c.0 + a + x, c.1 + b + z, h)));
                    go((c.0 + a, c.1 + b, (h * 1000.0).round() as i32), None, 2 + steep * 2 + tight * 4 + if (h - here.y).abs() > 0.26 { 200 } else { 0 });
                }
            }
            for (n, l) in cabin.ladders.iter().enumerate() {
                for (p, q, up) in [(l.foot, l.top, 1), (l.top, l.foot, 0)] {
                    if here.distance(p) < 0.6 {
                        if let Some(to) = self.around(q).first() {
                            go(*to, Some(n * 2 + up), 100);
                        }
                    }
                }
            }
        }
        let mut legs = Vec::new();
        let mut walk = Vec::new();
        let mut c = end?;
        loop {
            walk.push(self.at(c));
            let Some((from, by)) = before[&c].1 else { break };
            if let Some(by) = by {
                walk.reverse();
                legs.push(Leg::Walk(std::mem::take(&mut walk)));
                legs.push(Leg::Climb(cabin.ladders[by / 2].name.clone(), by % 2 == 1));
            }
            c = from;
        }
        walk.reverse();
        legs.push(Leg::Walk(walk));
        legs.reverse();
        Some(legs)
    }

    /// Whether someone can go straight from one place on a way to another, taking no higher steps
    /// than this.
    pub fn straight(&self, from: DVec3, to: DVec3, step: f64) -> bool {
        let steps = ((to - from).with_y(0.0).length() / CELL).ceil().max(1.0);
        let mut h = from.y;
        for n in 1..=steps as i32 {
            let p = from.lerp(to, f64::from(n) / steps);
            let (i, j) = self.cell(p);
            let Some(t) = self.floors(i, j, h, step).min_by(|a, b| (a - h).abs().total_cmp(&(b - h).abs())) else { return false };
            h = t;
        }
        (h - to.y).abs() < 0.2
    }
}

/// Which way to turn to walk along `way`, about +Y, for someone turned by `basis`.
pub fn heading(basis: DQuat, way: DVec3) -> f64 {
    let l = basis.inverse() * way;
    (-l.x).atan2(-l.z)
}
