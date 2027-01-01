//! Finds the few solid boxes near a spot among the thousands of a town, without looking at each.

use glam::DVec3;

/// This many boxes or fewer are not split up any further.
const FEW: usize = 4;
/// Metres to spare, so that rounding never loses a box that a closer look would have kept.
const SPARE: f64 = 1e-3;

/// Balls round boxes, in groups within groups, each with the space that it fills.
#[derive(Debug, Default)]
pub(crate) struct Groups {
    groups: Vec<Group>,
    /// Places in the list the balls came from, those of one group side by side.
    order: Vec<u32>,
}

#[derive(Debug)]
struct Group {
    min: DVec3,
    max: DVec3,
    /// Its part of `order`.
    from: u32,
    to: u32,
    /// The second of the two groups it is made of. The first comes straight after it. 0 if it is not split.
    second: u32,
}

impl Groups {
    /// From the middle and reach of each.
    pub fn new(balls: &[(DVec3, f64)]) -> Self {
        let mut all = Self { groups: Vec::new(), order: (0..balls.len() as u32).collect() };
        if !balls.is_empty() {
            all.split(balls, 0, balls.len());
        }
        all
    }

    fn split(&mut self, balls: &[(DVec3, f64)], from: usize, to: usize) {
        let own = &mut self.order[from..to];
        let ball = |i: u32| balls[i as usize];
        let fold = |low: fn((DVec3, f64)) -> DVec3, high: fn((DVec3, f64)) -> DVec3| {
            own.iter().fold((DVec3::INFINITY, DVec3::NEG_INFINITY), |(a, b), i| (a.min(low(ball(*i))), b.max(high(ball(*i)))))
        };
        let (min, max) = fold(|(at, r)| at - r, |(at, r)| at + r);
        let (low, high) = fold(|b| b.0, |b| b.0);
        let me = self.groups.len();
        self.groups.push(Group { min: min - SPARE, max: max + SPARE, from: from as u32, to: to as u32, second: 0 });
        if to - from <= FEW {
            return;
        }
        let axis = (high - low).max_position();
        let half = own.len() / 2;
        own.select_nth_unstable_by(half, |a, b| ball(*a).0[axis].total_cmp(&ball(*b).0[axis]));
        self.split(balls, from, from + half);
        self.groups[me].second = self.groups.len() as u32;
        self.split(balls, from + half, to);
    }

    /// All that may come within `reach` of a spot, and some more, in the order of the list.
    pub fn near(&self, at: DVec3, reach: f64) -> Vec<u32> {
        self.find(|g| (g.min - at).max(at - g.max).max(DVec3::ZERO).length_squared() <= reach * reach)
    }

    /// The same for all that may be straight above or below a spot.
    pub fn column(&self, x: f64, z: f64) -> Vec<u32> {
        self.find(|g| g.min.x <= x && x <= g.max.x && g.min.z <= z && z <= g.max.z)
    }

    /// The same for all that may touch the line from `from` to `from + along`.
    pub fn line(&self, from: DVec3, along: DVec3) -> Vec<u32> {
        let per = along.recip();
        self.find(|g| {
            let (mut first, mut last) = (0.0f64, 1.0f64);
            for i in 0..3 {
                if along[i] == 0.0 {
                    if from[i] < g.min[i] || from[i] > g.max[i] {
                        return false;
                    }
                    continue;
                }
                let (a, b) = ((g.min[i] - from[i]) * per[i], (g.max[i] - from[i]) * per[i]);
                (first, last) = (first.max(a.min(b)), last.min(a.max(b)));
            }
            first <= last
        })
    }

    /// The one that `far` finds nearest, and how far that is, if it is less than `most` metres. `far` must never
    /// say less than the distance to the ball. Of two at the same distance, the first in the list.
    pub fn nearest(&self, at: DVec3, most: f64, far: impl Fn(u32) -> f64) -> Option<(f64, u32)> {
        let gap = |g: &Group| (g.min - at).max(at - g.max).max(DVec3::ZERO).length();
        let mut best: Option<(f64, u32)> = None;
        let mut later = vec![(0.0, 0u32)];
        while let Some((least, next)) = later.pop() {
            if least > best.map_or(most, |b| b.0) {
                continue;
            }
            let Some(g) = self.groups.get(next as usize) else { break };
            if g.second == 0 {
                for i in &self.order[g.from as usize..g.to as usize] {
                    let d = far(*i);
                    if d < most && best.is_none_or(|(b, k)| d < b || d == b && *i < k) {
                        best = Some((d, *i));
                    }
                }
                continue;
            }
            let (a, b) = (next + 1, g.second);
            let (a, b) = ((gap(&self.groups[a as usize]), a), (gap(&self.groups[b as usize]), b));
            // The nearer one is looked at first, and may spare the other.
            later.extend(if a.0 < b.0 { [b, a] } else { [a, b] });
        }
        best
    }

    fn find(&self, meets: impl Fn(&Group) -> bool) -> Vec<u32> {
        let (mut found, mut next) = (Vec::new(), 0);
        // Those still to be looked at. They halve each time, so this is plenty for any list.
        let (mut later, mut waiting) = ([0u32; 40], 0);
        if self.groups.is_empty() {
            return found;
        }
        loop {
            let g = &self.groups[next as usize];
            if meets(g) {
                if g.second != 0 {
                    later[waiting] = g.second;
                    waiting += 1;
                    next += 1;
                    continue;
                }
                found.extend_from_slice(&self.order[g.from as usize..g.to as usize]);
            }
            if waiting == 0 {
                break;
            }
            waiting -= 1;
            next = later[waiting];
        }
        found.sort_unstable();
        found
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{outposts::FILES, place::Place, scene};

    /// Nothing that a look at every box would find is missing, and the order is the same.
    #[test]
    fn it_finds_what_a_look_at_every_box_finds() {
        let mut seed = 11u64;
        let mut dice = || {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            (seed >> 33) as f64 / f64::from(1 << 30) - 1.0
        };
        let (mut looked, mut all) = (0, 0);
        // The outposts are switched on for the whole program, so here they come straight from their files.
        let outposts = FILES.iter().map(|(name, text)| {
            let place = Place::from_ron(text).unwrap();
            (*name, place.colliders.iter().map(|c| (c.at, c.half.length())).collect::<Vec<_>>())
        });
        for (name, balls) in scene().iter().map(|b| (b.name, b.round.clone())).chain(outposts) {
            let balls = &balls;
            let groups = Groups::new(balls);
            for n in 0..300 {
                let spot = balls[((dice() + 1.0) * 0.5 * balls.len() as f64) as usize % balls.len()];
                // Some just at the edge of one, where rounding could decide.
                let off = DVec3::new(dice(), dice(), dice());
                let reach = [0.0, 4.0, 30.0, 500.0][n % 4];
                let at = spot.0 + if n % 3 == 0 { off.normalize_or(DVec3::X) * (spot.1 + reach) } else { off * 60.0 };
                let exact = |found: &[u32], keep: &dyn Fn(&(DVec3, f64)) -> bool| found.iter().copied().filter(|i| keep(&balls[*i as usize])).collect::<Vec<_>>();
                let every: Vec<u32> = (0..balls.len() as u32).collect();
                let near = |(c, r): &(DVec3, f64)| c.distance(at) <= reach + r;
                let found = groups.near(at, reach);
                assert_eq!(exact(&found, &near), exact(&every, &near), "{} at {at}, {reach} m", name);
                let over = |(c, r): &(DVec3, f64)| (c.x - at.x).powi(2) + (c.z - at.z).powi(2) <= r * r;
                assert_eq!(exact(&groups.column(at.x, at.z), &over), exact(&every, &over), "{} over {at}", name);
                let along = DVec3::new(dice(), if n % 5 == 0 { 0.0 } else { dice() }, dice()) * 150.0;
                let on = |(c, r): &(DVec3, f64)| (*c - at - along * ((*c - at).dot(along) / along.length_squared()).clamp(0.0, 1.0)).length() <= *r;
                assert_eq!(exact(&groups.line(at, along), &on), exact(&every, &on), "{} from {at} along {along}", name);
                // As whoever goes through all of them has it: the first of the nearest.
                let far = |i: u32| (balls[i as usize].0.distance(at) - balls[i as usize].1).max(0.0);
                let first = every.iter().fold(None, |a: Option<(f64, u32)>, i| if far(*i) < a.map_or(reach, |a| a.0) { Some((far(*i), *i)) } else { a });
                assert_eq!(groups.nearest(at, reach, far), first, "{} nearest to {at}", name);
                if reach < 5.0 && balls.len() > 500 {
                    (looked, all) = (looked + found.len(), all + balls.len());
                }
            }
        }
        assert!(looked * 10 < all, "looked at {looked} of {all}");
        assert!(Groups::new(&[]).near(DVec3::ZERO, 1e9).is_empty());
        // A place that is no number is near everything, as it is for a look at each.
        let many = [(DVec3::ZERO, 1.0), (DVec3::X * 50.0, 1.0)];
        assert_eq!(Groups::new(&many).near(DVec3::NAN, 1.0), [0, 1]);
    }
}
