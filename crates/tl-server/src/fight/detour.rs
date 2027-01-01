//! The way round something that stands between one of the computer's people and where they are
//! going, such as a ship parked in the middle of a hangar.

use super::*;

use std::{cmp::Reverse, collections::{BinaryHeap, HashMap}};

/// Heights above the feet at which the way has to be clear, and how far to each side, metres.
const HEIGHTS: [f64; 4] = [0.45, 0.9, 1.35, 1.8];
const WIDE: f64 = 0.45;
/// Length of a step of the search, metres, and the most spots it looks from.
const STEP: f64 = 2.5;
const MOST: u32 = 400;
/// Of those, how many in one tick.
const AT_ONCE: u32 = 8;

/// Whether someone could walk straight from one spot to the other.
fn walkable(around: &Around, frame: FrameId, a: DVec3, b: DVec3, up: DVec3) -> bool {
    let side = (b - a).cross(up).normalize_or_zero() * WIDE;
    // No hole in the floor on the way.
    let steps = ((b - a).length() / 3.0).ceil().max(1.0) as u32;
    let floor = |i: u32| {
        let p = a + (b - a) * (f64::from(i) / f64::from(steps));
        !around.clear(frame, p + up * 0.4, p - up * 0.6)
    };
    HEIGHTS.iter().all(|h| [-1.0, 1.0].iter().all(|s| around.clear(frame, a + up * *h + side * *s, b + up * *h + side * *s))) && (1..=steps).all(floor)
}

type Spot = (i32, i32);

/// A search for a way round that goes on over some ticks. Only on the level: nobody takes stairs or a
/// lift this way.
#[derive(Clone, Debug)]
pub(super) struct Search {
    frame: FrameId,
    from: DVec3,
    to: DVec3,
    up: DVec3,
    /// The shortest way to each spot found so far, in cm, and the spot before it.
    best: HashMap<Spot, (u64, Spot)>,
    open: BinaryHeap<Reverse<(u64, u64, Spot)>>,
    looked: u32,
}

fn cm(m: f64) -> u64 {
    (m * 100.0) as u64
}

impl Search {
    pub fn new(frame: FrameId, from: DVec3, to: DVec3, up: DVec3) -> Self {
        let (best, open) = (HashMap::from([((0, 0), (0, (0, 0)))]), BinaryHeap::from([Reverse((cm(from.distance(to)), 0, (0, 0)))]));
        Self { frame, from, to, up, best, open, looked: 0 }
    }

    fn at(&self, (i, j): Spot) -> DVec3 {
        let ahead = (self.to - self.from).reject_from_normalized(self.up).normalize_or(self.up.any_orthonormal_vector());
        self.from + (ahead * f64::from(i) + ahead.cross(self.up) * f64::from(j)) * STEP
    }

    /// Looks a little further. Once it is done: the corners to walk by, one after the other, or none
    /// if there is no way that is short enough.
    pub fn go_on(&mut self, around: &Around) -> Option<Vec<DVec3>> {
        let (frame, to, up) = (self.frame, self.to, self.up);
        for _ in 0..AT_ONCE {
            self.looked += 1;
            let Some(Reverse((_, gone, here))) = self.open.pop().filter(|_| self.looked < MOST) else { return Some(Vec::new()) };
            if self.best[&here].0 < gone {
                continue;
            }
            let p = self.at(here);
            if p.distance(to) < 3.0 * STEP && walkable(around, frame, p, to, up) {
                let (mut way, mut k) = (vec![p], here);
                while k != (0, 0) {
                    k = self.best[&k].1;
                    way.push(self.at(k));
                }
                way.reverse();
                return Some(straightened(around, frame, &way, up));
            }
            for (i, j) in [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)] {
                let next = (here.0 + i, here.1 + j);
                let far = gone + cm(f64::from(i * i + j * j).sqrt() * STEP);
                if self.best.get(&next).is_none_or(|b| far < b.0) && walkable(around, frame, p, self.at(next), up) {
                    self.best.insert(next, (far, here));
                    self.open.push(Reverse((far + cm(self.at(next).distance(to)), far, next)));
                }
            }
        }
        None
    }
}

/// The same way without the spots that can be cut out. The first, where they stand, is left out too.
fn straightened(around: &Around, frame: FrameId, way: &[DVec3], up: DVec3) -> Vec<DVec3> {
    let mut out = Vec::new();
    let mut i = 0;
    while i + 1 < way.len() {
        i = (i + 2..way.len()).take_while(|j| walkable(around, frame, way[i], way[*j], up)).last().unwrap_or(i + 1);
        out.push(way[i]);
    }
    out
}
