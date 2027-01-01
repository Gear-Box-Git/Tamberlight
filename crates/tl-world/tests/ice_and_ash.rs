//! The open country of Sill and Hale: people get out of every hole they can fall into, and the ground
//! does not look as if it was drawn with a compass.

use glam::DVec3;
use std::collections::{BinaryHeap, HashMap, HashSet};
use tl_world::ground::compass;
use tl_world::{body, Environment, World};

/// Squares walked from one to the next, metres.
const STEP: f64 = 1.5;
/// The steepest ground feet hold on, as in `tl-foot`.
const WALKABLE: f64 = 0.695;

/// So many directions spread evenly over a ball.
fn spread(n: u32) -> impl Iterator<Item = DVec3> {
    (0..n).map(move |k| {
        let y = 1.0 - (f64::from(k) + 0.5) * 2.0 / f64::from(n);
        let (s, c) = (f64::from(k) * 2.399963).sin_cos();
        DVec3::new((1.0 - y * y).sqrt() * c, y, (1.0 - y * y).sqrt() * s)
    })
}

struct Moon<'a> {
    world: &'a World,
    id: u16,
    radius: f64,
}

impl Moon<'_> {
    fn height(&self, dir: DVec3) -> f64 {
        self.world.height(self.id, dir)
    }
    fn round(&self, dir: DVec3, far: f64) -> [DVec3; 8] {
        let (east, north) = compass(dir);
        std::array::from_fn(|k| {
            let (s, c) = (k as f64 * std::f64::consts::FRAC_PI_4).sin_cos();
            (dir * self.radius + (east * s + north * c) * far).normalize()
        })
    }
    /// The bottom of the hole that somebody here would roll into, if it has walls nearly all round.
    fn hole(&self, dir: DVec3, wide: f64, deep: f64) -> Option<DVec3> {
        let walled = |d: DVec3, h: f64| self.round(d, wide).iter().filter(|q| self.height(**q) > h + deep).count() > 4;
        let (mut h, mut at) = (self.height(dir), dir);
        if !walled(at, h) {
            return None;
        }
        for _ in 0..200 {
            let (low, to) = self.round(at, 2.0).map(|q| (self.height(q), q)).into_iter().min_by(|a, b| a.0.total_cmp(&b.0))?;
            if low >= h {
                break;
            }
            (h, at) = (low, to);
        }
        walled(at, h).then_some(at)
    }
    /// How far anyone gets from here on foot, up to `goal` metres: uphill only where feet hold, or
    /// with a jump of `hop` metres, and down anywhere.
    fn reach(&self, from: DVec3, goal: f64, hop: f64) -> f64 {
        let (east, north) = compass(from);
        let mut known: HashMap<(i32, i32), f64> = HashMap::new();
        let mut height = |c: (i32, i32)| {
            *known.entry(c).or_insert_with(|| self.height((from * self.radius + (east * f64::from(c.0) + north * f64::from(c.1)) * STEP).normalize()))
        };
        let mut next = BinaryHeap::from([(0i64, (0, 0))]);
        let mut seen = HashSet::from([(0, 0)]);
        let mut best = 0;
        while let Some((far, c)) = next.pop() {
            best = best.max(far);
            if (best as f64).sqrt() * STEP > goal || seen.len() > 1_500_000 {
                break;
            }
            let here = height(c);
            let mut holds = |c: (i32, i32)| {
                let h = height(c);
                let (a, b) = ((height((c.0 + 1, c.1)) - h) / STEP, (height((c.0, c.1 + 1)) - h) / STEP);
                // Or wedged in a notch, where one may jump.
                1.0 / (1.0 + a * a + b * b).sqrt() >= WALKABLE || (0..9).all(|k| height((c.0 + k % 3 - 1, c.1 + k / 3 - 1)) >= h)
            };
            let firm = holds(c);
            let around: Vec<(i32, i32)> = (0..25).map(|k| (c.0 + k % 5 - 2, c.1 + k / 5 - 2)).filter(|to| !seen.contains(to)).collect();
            let level: Vec<bool> = around.iter().map(|to| firm && holds(*to)).collect();
            for (to, level) in around.into_iter().zip(level) {
                let near = (to.0 - c.0).abs() < 2 && (to.1 - c.1).abs() < 2;
                let h = height(to);
                if near && h < here || level && (near || h < here + hop) {
                    seen.insert(to);
                    next.push((i64::from(to.0).pow(2) + i64::from(to.1).pow(2), to));
                }
            }
        }
        (best as f64).sqrt() * STEP
    }
}

fn moons(world: &World) -> [(Moon<'_>, f64); 2] {
    // And how high a jump carries there.
    [(body::SILL, 1.0), (body::HALE, 1.5)].map(|(id, hop)| (Moon { world, id, radius: world.body(id).unwrap().radius }, hop))
}

/// Geyser throats were pits with walls all round, and crevasses ran on for miles without a way out.
#[test]
fn people_walk_out_of_crevasses_throats_and_pits() {
    let world = World::tamber();
    for (moon, hop) in moons(&world) {
        for (wide, deep) in [(25.0, 8.0), (80.0, 25.0)] {
            let holes: Vec<DVec3> = spread(30_000).filter_map(|d| moon.hole(d, wide, deep)).take(60).collect();
            let stuck: Vec<f64> = holes.iter().map(|h| moon.reach(*h, 1_000.0, hop)).filter(|far| *far < 1_000.0).collect();
            println!("moon {}: {} holes {deep} m deep, no way out of {}: {stuck:.0?}", moon.id, holes.len(), stuck.len());
            assert!(stuck.len() * 10 <= holes.len().max(10), "moon {}: stuck in {} of {} holes", moon.id, stuck.len(), holes.len());
        }
    }
}

/// Terraces a few metres high covered the whole of every large crater, like the lines on a map.
#[test]
fn large_craters_on_hale_are_not_covered_in_ledges() {
    let world = World::tamber();
    for (moon, _) in moons(&world).into_iter().skip(1) {
        let n = 1_500;
        let busy = spread(n).filter(|d| {
            let (east, _) = compass(*d);
            let line: Vec<f64> = (0..=200).map(|k| moon.height((*d * moon.radius + east * f64::from(k) * 2.0).normalize())).collect();
            // Edges: the slope changes by more than a third within four metres.
            line.windows(3).filter(|w| (w[2] - 2.0 * w[1] + w[0]).abs() > 0.7).count() > 12
        });
        let share = busy.count() as f64 / f64::from(n);
        println!("moon {}: {share:.3} of the ground is full of ledges", moon.id);
        assert!(share < 0.15, "moon {}: {share:.2}", moon.id);
    }
}

#[test]
fn nobody_is_put_down_in_the_air_or_in_the_ground() {
    let world = World::tamber();
    let mut seen = 0;
    for line in include_str!("../../../data/world/places.json").lines().filter(|l| l.contains("\"foot\"")) {
        let after = |key: &str| line.split_once(key).unwrap().1.trim_start_matches([':', ' ', '[']);
        let Ok(id) = after("\"body\"").split(',').next().unwrap().trim().parse::<u16>() else { continue };
        for (key, low, high) in [("\"foot\"", 0.0, 0.1), ("\"ship\"", 4.1, 81.0)] {
            let at: Vec<f64> = after(key).split(']').next().unwrap().split(',').map(|n| n.trim().parse().unwrap()).collect();
            let at = DVec3::from_slice(&at);
            let over = at.length() - world.body(id).unwrap().radius - world.surface(id, at).unwrap().0;
            assert!(over > low && over < high, "{key} {over:.2} m up: {line}");
            seen += 1;
        }
    }
    assert!(seen > 30);
}

/// "Pressure ridge" is at the bottom of a geyser's throat, and people put down there had 20 m to walk in.
#[test]
fn people_put_down_on_sill_and_hale_can_walk_away() {
    let world = World::tamber();
    let all: serde_json::Value = serde_json::from_str(include_str!("../../../data/world/places.json")).unwrap();
    for (moon, hop) in moons(&world) {
        // Cinder Way opens into an old pit near which nothing may change. It has another mouth.
        for p in all.as_array().unwrap().iter().filter(|p| p["body"] == moon.id && p["id"] != "mouth_of_cinder_way") {
            let foot: Vec<f64> = p["foot"].as_array().unwrap().iter().map(|n| n.as_f64().unwrap()).collect();
            let far = moon.reach(DVec3::from_slice(&foot).normalize(), 2_000.0, hop);
            // The deepest crater lies in a mine pit, and together their walls are too steep.
            let least = if p["id"] == "floor_of_a_deep_crater" { 1_000.0 } else { 2_000.0 };
            assert!(far > least, "{}: no further than {far:.0} m", p["name"]);
        }
    }
}
