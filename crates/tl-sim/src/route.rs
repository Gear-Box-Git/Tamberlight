//! The way on foot from one spot to another: round walls, through doors, up ramps and ladders, and by lift.

use crate::{
    cabin::Cabin,
    place::{Block, Nearest},
    scene::{scene, Built},
};
use glam::{DQuat, DVec3};
use std::{
    cmp::Reverse,
    collections::{BinaryHeap, HashMap},
};
use tl_core::Pose;

/// The ground is looked at in squares this wide, metres.
const CELL: f64 = 0.25;
/// Boxes are filed by squares this wide.
const FILE: f64 = 2.0;
/// Someone walks up this much without a jump, or this much on to a ramp, whose side is in the way higher up,
/// and hops down this much.
const UP: f64 = 0.42;
const UP_RAMP: f64 = 0.2;
const DOWN: f64 = 0.7;
/// Room is felt for at these heights over the floor, this far round.
const BODY: [f64; 3] = [0.72, 1.1, 1.5];
const ROUND: f64 = 0.27;
/// With less room than this round them people brush the walls, so they go another way if it is hardly longer.
const ROOMY: f64 = 0.45;
const TIGHT: f64 = 1.7;
/// Going through a door is worth this much of a walk, metres, and through a ship much more.
const A_DOOR: f64 = 1.5;
const A_SHIP: f64 = 25.0;
/// Feet bridge gaps in a floor, and stand a little past its edge.
const SOLE: DVec3 = DVec3::new(0.11, 0.0, 0.11);
/// Near enough to use what they came for.
const THERE: f64 = 1.2;
/// The same for the middle of something big and solid, such as a wagon.
const BESIDE: f64 = 3.5;
/// Floors looked at before giving up. The longest walk across Vantry takes a third of this.
const MOST: usize = 400_000;
/// A lift is worth a walk this long, metres; so is a ladder for each of its own.
const LIFT: f64 = 12.0;
const LADDER: f64 = 2.0;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum By {
    Door,
    /// Out of or into a ship, by her ramp, stair or airlock.
    Ship,
    LiftUp,
    LiftDown,
    LadderUp,
    LadderDown,
}

/// A corner of the way, on the floor. `by` is what is here: a door to go through, or a lift or ladder to
/// take to the next stop.
#[derive(Clone, Copy, Debug)]
pub struct Stop {
    pub at: DVec3,
    pub by: Option<By>,
}

struct Doorway {
    at: DVec3,
    /// Half its width and a little.
    wide: f64,
    by: By,
}

struct Link {
    from: DVec3,
    to: DVec3,
    by: By,
    cost: f64,
}

/// Everything solid round a building, with its doors out of the way.
pub struct Ways {
    boxes: Vec<Block>,
    files: HashMap<(i32, i32), Vec<u32>>,
    doors: Vec<Doorway>,
    links: Vec<Link>,
    /// Heights to stand at, by square.
    floors: HashMap<(i32, i32), Vec<Floor>>,
    roomy: HashMap<Node, bool>,
}

#[derive(Clone, Copy)]
struct Floor {
    y: f64,
    ramp: bool,
}

type Node = (i32, i32, u8);
/// From where, and by what.
type Step = (Node, Option<By>);

impl Ways {
    /// In the axes of `built`. `ships` are in its station's or town's frame.
    pub fn new(built: &Built, ships: &[(Pose, &Cabin)]) -> Self {
        let mut w = Self { boxes: vec![], files: HashMap::new(), doors: vec![], links: vec![], floors: HashMap::new(), roomy: HashMap::new() };
        for b in &built.place.colliders {
            match b.point.as_ref().and_then(|n| built.place.point(n)) {
                None => w.add(b.clone()),
                Some(p) if p.kind == "lift" => [0.0, 1.0].into_iter().for_each(|open| w.add(p.moved(b, open))),
                // Hangar doors are the tower's to open.
                Some(p) if p.name.starts_with("door_main") => w.add(b.clone()),
                Some(_) => {
                    let across = b.rot * b.half;
                    let foot = b.at - DVec3::Y * across.y.abs();
                    w.doors.push(Doorway { at: foot, wide: b.half.x.max(b.half.z) + 0.3, by: By::Door });
                }
            }
        }
        for p in &built.place.points {
            let (up, down, cost) = match p.kind.as_str() {
                "lift" => (By::LiftUp, By::LiftDown, LIFT),
                "ladder" => (By::LadderUp, By::LadderDown, LADDER * p.travel.length()),
                _ => continue,
            };
            let from = if p.kind == "lift" { p.origin } else { p.at };
            w.link(from, from + p.travel, up, down, cost);
        }
        let turn = built.pose.rot.inverse();
        for (pose, cabin) in ships {
            let (at, rot) = (turn * (pose.pos - built.pose.pos), turn * pose.rot);
            if at.length() > built.reach + cabin.reach || (rot * DVec3::Y).y < 0.95 {
                continue;
            }
            let open = cabin.all_open();
            for b in cabin.solid(&open) {
                w.add(Block { at: at + rot * b.at, rot: rot * b.rot, ..b });
            }
            for d in &cabin.doors {
                let by = if d.is_outer() { By::Ship } else { By::Door };
                w.doors.push(Doorway { at: at + rot * d.pos, wide: d.size[0] * 0.5 + 0.2, by });
            }
            for l in &cabin.ladders {
                let (foot, top) = (at + rot * l.foot, at + rot * l.top);
                w.link(foot, top, By::LadderUp, By::LadderDown, LADDER * (top.y - foot.y));
            }
        }
        w
    }

    fn link(&mut self, low: DVec3, high: DVec3, up: By, down: By, cost: f64) {
        let (low, high, up, down) = if high.y >= low.y { (low, high, up, down) } else { (high, low, up, down) };
        self.links.push(Link { from: low, to: high, by: up, cost });
        self.links.push(Link { from: high, to: low, by: down, cost });
    }

    fn add(&mut self, b: Block) {
        let half = spread(b.rot, b.half);
        let file = |v: f64| (v / FILE).floor() as i32;
        let n = self.boxes.len() as u32;
        for x in file(b.at.x - half.x - ROUND)..=file(b.at.x + half.x + ROUND) {
            for z in file(b.at.z - half.z - ROUND)..=file(b.at.z + half.z + ROUND) {
                self.files.entry((x, z)).or_default().push(n);
            }
        }
        self.boxes.push(b);
    }

    fn near(&self, x: f64, z: f64) -> impl Iterator<Item = &Block> {
        let file = |v: f64| (v / FILE).floor() as i32;
        self.files.get(&(file(x), file(z))).into_iter().flatten().map(|n| &self.boxes[*n as usize])
    }

    fn clear(&self, at: DVec3, round: f64) -> bool {
        self.near(at.x, at.z).all(|b| match b.nearest(at) {
            Nearest::Outside(p) => p.distance_squared(at) >= round * round,
            Nearest::Inside { .. } => false,
        })
    }

    fn floors(&mut self, c: (i32, i32)) -> &[Floor] {
        if !self.floors.contains_key(&c) {
            let (x, z) = (f64::from(c.0) * CELL, f64::from(c.1) * CELL);
            let one = |b: &Block| {
                let y = Block { half: b.half + SOLE, ..b.clone() }.top(x, z)?;
                // Straight up is one of its own sides, unless it leans.
                let up = (b.rot.inverse() * DVec3::Y).abs().max_element();
                Some(Floor { y, ramp: up < 0.999 })
            };
            let mut all: Vec<Floor> = self.near(x, z).filter_map(one).collect();
            all.sort_by(|a, b| a.y.total_cmp(&b.y));
            all.dedup_by(|a, b| (a.y - b.y).abs() < 0.02);
            all.retain(|f| BODY.iter().all(|h| self.clear(DVec3::new(x, f.y + h, z), ROUND)));
            self.floors.insert(c, all);
        }
        &self.floors[&c]
    }

    fn at(&mut self, n: Node) -> DVec3 {
        let y = self.floors((n.0, n.1))[usize::from(n.2)].y;
        DVec3::new(f64::from(n.0) * CELL, y, f64::from(n.1) * CELL)
    }

    /// The floor in a square that someone at this height steps on to.
    fn step(&mut self, c: (i32, i32), from: Floor) -> Option<u8> {
        let up = |f: &Floor| if f.ramp && !from.ramp { UP_RAMP } else { UP };
        let ok = |f: &Floor| f.y <= from.y + up(f) && f.y >= from.y - DOWN;
        self.floors(c).iter().rposition(ok).map(|k| k as u8)
    }

    fn roomy(&mut self, n: Node) -> bool {
        if let Some(known) = self.roomy.get(&n) {
            return *known;
        }
        let at = self.at(n);
        let is = BODY.iter().all(|h| self.clear(at + DVec3::Y * *h, ROOMY));
        self.roomy.insert(n, is);
        is
    }

    /// Where someone at `feet` stands, or the nearest spot to it with room.
    fn stand(&mut self, feet: DVec3, reach: f64) -> Option<Node> {
        let c = cell(feet);
        let far = (reach / CELL).ceil() as i32;
        let mut best: Option<(f64, Node)> = None;
        for x in c.0 - far..=c.0 + far {
            for z in c.1 - far..=c.1 + far {
                let Some(k) = self.step((x, z), Floor { y: feet.y + 0.1, ramp: true }) else { continue };
                // On the same floor first: beside a stair is not on it.
                let off = self.at((x, z, k)) - feet;
                let away = (off * DVec3::new(1.0, 4.0, 1.0)).length();
                if away <= reach && best.is_none_or(|b| away < b.0) {
                    best = Some((away, (x, z, k)));
                }
            }
        }
        best.map(|b| b.1)
    }

    /// Whether `to` can be reached for from this floor: nothing solid is between.
    fn in_reach(&self, from: DVec3, to: DVec3, itself: &[Block]) -> bool {
        let eye = from + DVec3::Y * 1.3;
        let way = to - eye;
        let flat = way.with_y(0.0).length();
        if flat > if itself.is_empty() { THERE } else { BESIDE } || to.y < from.y - 0.4 || to.y > from.y + 2.4 {
            return false;
        }
        // What they came for may be solid itself.
        let far = way.length() - 0.4;
        let mut d = 0.0;
        while d < far {
            let p = eye + way.normalize() * d;
            if itself.iter().any(|b| matches!(b.nearest(p), Nearest::Inside { .. })) {
                return true;
            }
            if !self.clear(p, 0.02) {
                return false;
            }
            d += 0.1;
        }
        true
    }

    /// From someone's feet to within reach of something, both in the building's axes. The last stop is where
    /// they stand to use it. `None` where there is no way, or no floor.
    pub fn route(&mut self, feet: DVec3, to: DVec3) -> Option<Vec<Stop>> {
        let start = self.stand(feet, 0.8)?;
        let mut links: HashMap<Node, Vec<(Node, By, f64)>> = HashMap::new();
        for i in 0..self.links.len() {
            let l = &self.links[i];
            let (from, end, by, cost) = (l.from, l.to, l.by, l.cost);
            let (Some(a), Some(b)) = (self.stand(from, 1.0), self.stand(end, 1.0)) else { continue };
            links.entry(a).or_default().push((b, by, cost));
        }
        // What it costs to stand in a doorway: crossing it takes three squares or so.
        let mut sills: HashMap<(i32, i32), Vec<(f64, f64)>> = HashMap::new();
        for d in &self.doors {
            let (c, far) = (cell(d.at), (d.wide / CELL).ceil() as i32);
            for x in c.0 - far..=c.0 + far {
                for z in c.1 - far..=c.1 + far {
                    if DVec3::new(f64::from(x) * CELL, d.at.y, f64::from(z) * CELL).distance(d.at) < d.wide {
                        let squares = 2.0 * d.wide / CELL;
                        sills.entry((x, z)).or_default().push((d.at.y, if d.by == By::Ship { A_SHIP } else { A_DOOR } / squares));
                    }
                }
            }
        }
        let itself: Vec<Block> = self.near(to.x, to.z).filter(|b| matches!(b.nearest(to), Nearest::Inside { .. })).cloned().collect();
        let guess = |p: DVec3| p.with_y(0.0).distance(to.with_y(0.0));
        let mut came: HashMap<Node, (f64, Option<Step>)> = HashMap::from([(start, (0.0, None))]);
        let mut open = BinaryHeap::from([Reverse((0u64, start))]);
        let mut done = std::collections::HashSet::new();
        let end = loop {
            let Reverse((_, n)) = open.pop()?;
            if !done.insert(n) {
                continue;
            }
            if done.len() > MOST {
                return None;
            }
            let at = self.at(n);
            if self.in_reach(at, to, &itself) {
                break n;
            }
            let so_far = came[&n].0;
            let floor = self.floors((n.0, n.1))[usize::from(n.2)];
            let mut offer = |m: Node, by: Option<By>, cost: f64, p: DVec3| {
                let total = so_far + cost;
                if came.get(&m).is_none_or(|c| total < c.0 - 1e-9) {
                    came.insert(m, (total, Some((n, by))));
                    open.push(Reverse((((total + guess(p)) * 1000.0) as u64, m)));
                }
            };
            for (dx, dz) in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)] {
                let c = (n.0 + dx, n.1 + dz);
                // No cutting corners.
                if dx != 0 && dz != 0 && (self.step((n.0 + dx, n.1), floor).is_none() || self.step((n.0, n.1 + dz), floor).is_none()) {
                    continue;
                }
                let Some(k) = self.step(c, floor) else { continue };
                let m = (c.0, c.1, k);
                let p = self.at(m);
                let sill: f64 = sills.get(&c).map_or(0.0, |s| s.iter().filter(|s| (s.0 - p.y).abs() < 1.0).map(|s| s.1).fold(0.0, f64::max));
                let brush = if self.roomy(m) { 1.0 } else { TIGHT };
                offer(m, None, p.distance(at) * brush + sill, p);
            }
            for (m, by, cost) in links.get(&n).cloned().unwrap_or_default() {
                let p = self.at(m);
                offer(m, Some(by), cost, p);
            }
        };
        let mut path = vec![(end, None)];
        while let Some((before, by)) = came[&path[path.len() - 1].0].1 {
            path.push((before, by));
        }
        path.reverse();
        Some(self.pull(&path))
    }

    /// The walk through these stops, as spots on the floor a step apart. Ends at the first ladder or lift.
    pub fn footing(&mut self, stops: &[Stop]) -> Vec<DVec3> {
        let Some(first) = stops.first() else { return vec![] };
        let (mut on, mut out) = (Floor { y: first.at.y, ramp: true }, vec![first.at]);
        let mut from = *first;
        // Doorways only say what is on the way between two corners.
        for s in stops[1..].iter().filter(|s| !matches!(s.by, Some(By::Door | By::Ship))) {
            if from.by.is_some() {
                break;
            }
            let way = (s.at - from.at).with_y(0.0);
            let steps = (way.length() / CELL).ceil().max(1.0);
            for i in 1..=steps as u32 {
                let p = from.at + way * (f64::from(i) / steps);
                if let Some(k) = self.step(cell(p), on) {
                    on = self.floors(cell(p))[usize::from(k)];
                }
                out.push(p.with_y(on.y));
            }
            from = *s;
        }
        // Floors are known a square at a time, which makes stairs of a ramp.
        let y = |i: usize| out[i].y;
        let even: Vec<f64> = (0..out.len()).map(|i| if i == 0 || i + 1 == out.len() { y(i) } else { (y(i - 1) + y(i) + y(i + 1)) / 3.0 }).collect();
        out.iter().zip(even).map(|(p, y)| p.with_y(y)).collect()
    }

    /// Whether someone can walk straight from one floor to another, in no more than `tight` narrow spots.
    fn straight(&mut self, a: DVec3, b: DVec3, tight: usize) -> bool {
        let way = (b - a).with_y(0.0);
        let steps = (way.length() / (CELL * 0.5)).ceil().max(1.0);
        let (mut on, mut brushed, mut last) = (Floor { y: a.y, ramp: false }, 0, None);
        for i in 1..=steps as u32 {
            let p = a + way * (f64::from(i) / steps);
            let c = cell(p);
            let Some(k) = self.step(c, on) else { return false };
            on = self.floors(c)[usize::from(k)];
            if last.replace(c) != Some(c) && !self.roomy((c.0, c.1, k)) {
                brushed += 1;
                if brushed > tight {
                    return false;
                }
            }
        }
        (on.y - b.y).abs() < 0.05
    }

    /// Only the corners of a path, and what it goes through.
    fn pull(&mut self, path: &[Step]) -> Vec<Stop> {
        let spots: Vec<(DVec3, Option<By>)> = path.iter().map(|(n, by)| (self.at(*n), *by)).collect();
        // Where on the path each doorway is, by the step that comes nearest to it.
        let mut through: Vec<(usize, Stop)> = vec![];
        for d in &self.doors {
            let near = |p: DVec3| (p - d.at).with_y((p.y - d.at.y) * 0.5).length();
            let (i, away) = spots.iter().map(|s| near(s.0)).enumerate().min_by(|a, b| a.1.total_cmp(&b.1)).expect("a path has a start");
            // Ending in front of a door is not going through it.
            if away < d.wide.min(0.8) && i + 1 < spots.len() {
                through.push((i, Stop { at: d.at, by: Some(d.by) }));
            }
        }
        through.sort_by_key(|t| t.0);
        // The leaves of one door.
        through.dedup_by(|b, a| a.1.at.distance(b.1.at) < 2.0);
        let mut out = vec![];
        let mut from = 0;
        while from < spots.len() {
            // `from` is a corner. As far as one can see from it, but no further than the next lift or ladder.
            let (a, by) = spots[from];
            let mut next = from + 1;
            let mut tight = path.get(next).map_or(0, |p| usize::from(!self.roomy(p.0)));
            if by.is_none() {
                while next + 1 < spots.len() && spots[next].1.is_none() {
                    tight += usize::from(!self.roomy(path[next + 1].0));
                    if !self.straight(a, spots[next + 1].0, tight) {
                        break;
                    }
                    next += 1;
                }
            }
            out.push(Stop { at: a, by });
            // Each doorway on the walk between.
            if by.is_none() {
                let end = if next < spots.len() { next } else { usize::MAX };
                out.extend(through.iter().filter(|(i, _)| (from..end).contains(i)).map(|(_, s)| *s));
            }
            from = next;
        }
        out
    }
}

fn cell(p: DVec3) -> (i32, i32) {
    ((p.x / CELL).round() as i32, (p.z / CELL).round() as i32)
}

/// Half the size of the upright box round a turned one.
fn spread(rot: DQuat, half: DVec3) -> DVec3 {
    let m = glam::DMat3::from_quat(rot);
    m.x_axis.abs() * half.x + m.y_axis.abs() * half.y + m.z_axis.abs() * half.z
}

/// Someone aboard a ship, or on a lift, is no higher than this over the floor of the building they are in, metres.
const OVER: f64 = 15.0;

/// The building someone is in or nearest to, by its place in `scene()`. Halls and hangars stand under, over and
/// inside the same port, some with one middle, so it is the one whose floor is next beneath their feet.
pub fn built_round(at: &Pose) -> Option<(usize, &'static Built)> {
    let away = |b: &Built| b.pose.pos.distance(at.pos);
    let over = |b: &Built| b.above_floor(at.pos).filter(|h| *h < OVER).unwrap_or(OVER);
    // Vantry's far tram stops are up to a kilometre from its middle.
    let near = scene().iter().enumerate().filter(|(_, b)| b.pose.frame == at.frame && (away(b) < 400.0 || over(b) < OVER));
    near.map(|(n, b)| (over(b), away(b), n, b)).min_by(|a, b| a.0.total_cmp(&b.0).then(a.1.total_cmp(&b.1))).map(|(_, _, n, b)| (n, b))
}

/// How long the way is from `feet` through every stop.
pub fn length(feet: DVec3, stops: &[Stop]) -> f64 {
    stops.iter().fold((0.0, feet), |(sum, at), s| (sum + s.at.distance(at), s.at)).0
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{cabin::cabin, pads};
    use tl_flight::ShipSpec;
    use tl_world::body;

    fn tern(station: u16, pad: usize) -> (Pose, &'static Cabin) {
        let pad = pads(station)[pad];
        (Pose { pos: pad.pos + pad.up() * ShipSpec::tern().standing_height(), ..pad }, cabin("tern").unwrap())
    }

    /// Every walk of the first delivery.
    #[test]
    fn the_first_delivery_can_be_walked() {
        let home = &scene()[0];
        let ship = tern(body::CORRIN, 0);
        let mut w = Ways::new(home, &[ship]);
        let aboard = |b: &Built, ship: &(Pose, &Cabin), at: DVec3| b.pose.rot.inverse() * (ship.0.pos + ship.0.rot * at - b.pose.pos);
        let flat = home.place.spawn("flat_1").unwrap().at;
        let board = home.place.point("term_jobs").unwrap().at;
        let lift = DVec3::new(18.4, 0.6, 3.2);
        let seat = aboard(home, &ship, ship.1.seat("seat_pilot").unwrap().pos);
        let hold = aboard(home, &ship, DVec3::new(-1.2, -2.05, -9.0));
        for (name, from, to, ways) in [
            ("board", flat, board + DVec3::Y * 1.2, &[][..]),
            ("crates", board, lift, &[By::Door][..]),
            ("hold", lift.with_y(0.0), hold + DVec3::Y * 0.6, &[By::Ship][..]),
            ("seat", hold, seat, &[By::Door][..]),
        ] {
            let t = std::time::Instant::now();
            let r = w.route(from, to);
            println!("{name} {:?} {}", t.elapsed(), short(r.as_deref()));
            let r = r.unwrap_or_else(|| panic!("no way to the {name}"));
            assert!(ways.iter().all(|b| r.iter().any(|s| s.by == Some(*b))), "{name}: {r:?}");
        }
        let town = scene().iter().find(|b| b.name == "vantry").unwrap();
        let ship = tern(body::VANTRY, 0);
        let mut w = Ways::new(town, &[ship]);
        // Just up from the pilot's seat.
        let up = aboard(town, &ship, DVec3::new(0.0, 1.2, -15.2));
        // The crate strapped down in the hold, a deck below.
        let r = w.route(up, aboard(town, &ship, DVec3::new(-2.3, -2.1, -4.1))).expect("a way to the crate");
        assert!(r.iter().any(|s| s.by == Some(By::Door)) && !r.iter().any(|s| s.by == Some(By::Ship)), "{r:?}");
        // A power cart and both fuel wagons, which are solid where a job marks them. And the tram, up its stair.
        for at in [DVec3::new(0.5, 0.7, -18.8), DVec3::new(13.5, 0.7, -22.3), DVec3::new(8.0, 1.2, -100.4), DVec3::new(10.5, 1.2, 100.4), DVec3::new(31.66, 7.2, 79.34)] {
            let r = w.route(DVec3::new(30.0, 0.0, 2.0), at);
            println!("to {at} {}", short(r.as_deref()));
            assert!(r.is_some_and(|r| r[r.len() - 1].at.distance(at) < 4.0), "no way to {at}");
        }
        let t = std::time::Instant::now();
        let r = w.route(up, DVec3::new(71.6, 1.2, 4.95)).expect("a way to the clinic");
        println!("clinic {:?} {}", t.elapsed(), short(Some(&r)));
        assert!(r.iter().any(|s| s.by == Some(By::Ship)) && r.iter().any(|s| s.by == Some(By::Door)));
    }

    fn short(r: Option<&[Stop]>) -> String {
        r.map_or("no way".into(), |r| r.iter().map(|s| format!("{:.1},{:.1},{:.1}{}", s.at.x, s.at.y, s.at.z, s.by.map_or(String::new(), |b| format!(" {b:?}")))).collect::<Vec<_>>().join(" > "))
    }

    /// Prints what cannot be walked to anywhere. For looking at, with `--ignored --nocapture`.
    #[test]
    #[ignore = "a list to read"]
    fn every_place() {
        tl_world::set_outposts(true);
        for b in scene() {
            let mut w = Ways::new(b, &[]);
            let starts: Vec<_> = b.place.spawns.iter().filter(|s| s.name.starts_with("arrive") || s.name == "flat_1" || s.name.starts_with("ship_")).collect();
            let Some(start) = starts.first() else { continue };
            let (mut good, mut bad, mut slow) = (0, vec![], 0.0f64);
            let spots = b.place.points.iter().filter(|p| !p.moves() && p.kind != "ladder").map(|p| (&p.name, p.at + DVec3::Y)).chain(b.place.spawns.iter().map(|s| (&s.name, s.at + DVec3::Y)));
            for (name, at) in spots {
                let t = std::time::Instant::now();
                let r = w.route(start.at, at);
                slow = slow.max(t.elapsed().as_secs_f64());
                if r.is_some() { good += 1 } else { bad.push(format!("{name} {:.0}", at)) }
            }
            println!("{} from {}: {good} good, slowest {:.0} ms, no way to {}: {bad:?}", b.name, start.name, slow * 1000.0, bad.len());
        }
    }
}
