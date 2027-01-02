use glam::{DVec3, Vec3};
use std::collections::{HashMap, HashSet, VecDeque};
use std::sync::OnceLock;
use tl_core::{FrameId, Pose, Tick};
use tl_world::cave::{Cave, CaveKind};
use tl_world::terrain::{PieceId, FINEST};
use tl_world::{body, ground, Chunk, Environment, World};

/// The world with caves, and the shipped one without.
fn worlds() -> (&'static World, &'static World) {
    static W: OnceLock<(World, World)> = OnceLock::new();
    let w = W.get_or_init(|| {
        let open = World::tamber();
        open.open_caves();
        (open, World::tamber())
    });
    (&w.0, &w.1)
}

fn caves() -> &'static [Cave] {
    worlds().0.caves().unwrap().all()
}

/// Metres above the ground as it is without holes.
fn above(c: &Cave, p: DVec3) -> f64 {
    let plain = worlds().1;
    let pos = c.body(p);
    pos.length() - plain.body(c.on).unwrap().radius - plain.surface(c.on, pos).unwrap().0
}

fn chunks(c: &Cave, level: u8) -> Vec<Chunk> {
    let all = worlds().0.caves().unwrap();
    c.chunks_near(DVec3::ZERO, 1e4, level).filter_map(|id| all.chunk(id)).collect()
}

/// Walks a body over a grid of points from in front of one mouth. Says which mouths it gets to.
struct Walk<'a> {
    cave: &'a Cave,
    /// Grid spacing across and up.
    step: (f64, f64),
    /// Points of the body, in grid steps from its feet.
    body: Vec<[i32; 3]>,
    /// Points that hold it up if any of them is solid.
    feet: Vec<[i32; 3]>,
    swim: bool,
    dive: bool,
    open: HashMap<[i32; 3], bool>,
}

impl Walk<'_> {
    fn at(&self, k: [i32; 3]) -> DVec3 {
        DVec3::new(k[0] as f64 * self.step.0, k[1] as f64 * self.step.1, k[2] as f64 * self.step.0)
    }
    fn open(&mut self, k: [i32; 3]) -> bool {
        let p = self.at(k);
        let c = self.cave;
        *self.open.entry(k).or_insert_with(|| {
            let outside = c.mouths.iter().any(|m| m.at.distance(p) < 20.0) && above(c, p) > 0.0;
            c.field(p) < 0.0 || outside
        })
    }
    fn stands(&mut self, k: [i32; 3]) -> bool {
        let add = |a: [i32; 3], b: [i32; 3]| [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
        let p = self.at(k);
        // Chest deep is swimming. Without diving, the head stays out.
        let swims = self.cave.under_water(p + DVec3::Y * 1.2);
        if (swims && !self.swim) || (!self.dive && self.cave.under_water(p + DVec3::Y * 1.6)) {
            return false;
        }
        (0..self.body.len()).all(|i| self.open(add(k, self.body[i]))) && (swims || (0..self.feet.len()).any(|i| !self.open(add(k, self.feet[i]))))
    }
    fn reaches(&mut self) -> Vec<bool> {
        let start = |w: &mut Self, m: usize| {
            let m = &w.cave.mouths[m];
            let p = m.at + m.out * 2.0;
            let k = [(p.x / w.step.0).round() as i32, (p.y / w.step.1).round() as i32, (p.z / w.step.0).round() as i32];
            let up = (3.0 / w.step.1) as i32;
            (-up..=up).map(|y| [k[0], k[1] + y, k[2]]).find(|k| w.stands(*k)).expect("room to stand in front of the mouth")
        };
        let first = start(self, 0);
        let (mut seen, mut next) = (HashSet::from([first]), VecDeque::from([first]));
        while let Some(k) = next.pop_front() {
            for (x, z) in [(1, 0), (-1, 0), (0, 1), (0, -1), (0, 0)] {
                for y in [0, 1, -1] {
                    let n = [k[0] + x, k[1] + y, k[2] + z];
                    if !seen.contains(&n) && self.at(n).length() < self.cave.reach + 10.0 && self.stands(n) {
                        seen.insert(n);
                        next.push_back(n);
                    }
                }
            }
        }
        (0..self.cave.mouths.len()).map(|m| seen.contains(&start(self, m))).collect()
    }
}

fn round(radius: f64, across: f64, layers: impl Iterator<Item = i32> + Clone) -> Vec<[i32; 3]> {
    let n = (radius / across).round() as i32;
    let flat = (-n..=n).flat_map(move |x| (-n..=n).map(move |z| (x, z))).filter(move |(x, z)| ((x * x + z * z) as f64).sqrt() * across <= radius + 1e-9);
    flat.flat_map(|(x, z)| layers.clone().map(move |y| [x, y, z])).collect()
}

fn walker(cave: &Cave, swim: bool, dive: bool) -> Walk<'_> {
    // 0.4 m round and 1.8 m tall with rounded feet, climbing no more than 45 degrees.
    let mut body = round(0.4, 0.2, 2..=9);
    body.extend(round(0.2, 0.2, 1..=1));
    Walk { cave, step: (0.2, 0.2), body, feet: round(0.4, 0.2, -1..=0), swim, dive, open: HashMap::new() }
}

#[test]
fn a_person_can_get_from_every_mouth_to_every_other() {
    std::thread::scope(|s| {
        for c in caves() {
            s.spawn(move || {
                // The prison mine is shut off. Its own test walks it, with what stands in it.
                if c.kind == CaveKind::Mine {
                    assert!(c.mouths.is_empty());
                    return;
                }
                assert!(c.mouths.len() >= 2, "{}", c.name);
                assert!(walker(c, true, true).reaches().iter().all(|r| *r), "{} is blocked", c.name);
            });
        }
    });
    let kinds: HashSet<CaveKind> = caves().iter().map(|c| c.kind).collect();
    assert_eq!(kinds.len(), 5);
}

#[test]
fn floors_of_the_mine_stay_level_where_tunnels_meet() {
    let c = caves().iter().find(|c| c.kind == CaveKind::Mine).unwrap();
    // The weigh hall, the faces of blocks A and C, and the great chamber: five tunnels and more run into each.
    for (x, y, z) in [(4.0, 0.0, -2.6), (4.0, 0.0, 3.0), (0.0, 0.0, 2.0), (-45.6, 0.0, 25.0), (28.4, 0.0, 25.0), (5.5, -15.0, 60.5), (13.0, -15.0, 48.6), (18.0, -15.0, 58.0)] {
        let (at, _) = c.floor(DVec3::new(x, y + 1.0, z)).unwrap();
        assert!((at.y - y).abs() < 0.04, "the floor at ({x}, {z}) is at {:.2}, not {y}", at.y);
    }
}

#[test]
fn the_lava_tube_takes_a_rover_from_mouth_to_mouth() {
    let c = caves().iter().find(|c| c.kind == CaveKind::Lava).unwrap();
    // 6 m across whichever way it turns, and 4 m clear above bumps a wheel rolls over. Slopes to 27 degrees.
    let mut rover = Walk { cave: c, step: (0.4, 0.2), body: round(3.0, 0.4, (2..=20).step_by(3).chain([20])), feet: round(1.6, 0.4, -1..=1), swim: false, dive: false, open: HashMap::new() };
    assert_eq!(rover.reaches(), [true, true]);
}

#[test]
fn the_flooded_cave_needs_a_dive_and_has_air_on_the_way() {
    let (open, _) = worlds();
    let c = caves().iter().find(|c| c.kind == CaveKind::Flooded).unwrap();
    let level = c.water.unwrap();
    assert_eq!(walker(c, true, false).reaches(), [true, false], "swimming with the head out should not be enough");
    // Water stays in: nowhere does its surface reach the open air.
    let (points, _) = c.water_mesh();
    let wet: Vec<_> = points.iter().filter(|p| c.field(**p) < 0.0).collect();
    assert!(wet.len() > 100);
    for p in &wet {
        assert_eq!(p.y, level);
        assert!(above(c, **p) < -3.0, "water in the open at {p}");
    }
    for m in &c.mouths {
        assert!(m.at.y > level + 1.0);
    }
    // Deep in, there is somewhere to breathe between two dives.
    let pocket = wet.iter().filter(|p| c.depth(***p) > 25.0 && c.inside(open, ***p + DVec3::Y * 0.6)).count();
    assert!(pocket > 40, "{pocket}");
    assert!(c.air(DVec3::new(0.0, level - 0.1, 0.0)).under_water && !c.air(DVec3::new(0.0, level + 0.1, 0.0)).under_water);
}

fn open_edges(triangles: impl Iterator<Item = [usize; 3]>) -> Vec<(usize, usize)> {
    let mut count: HashMap<(usize, usize), i32> = HashMap::new();
    for t in triangles {
        for (a, b) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] {
            if a != b {
                *count.entry((a.min(b), a.max(b))).or_default() += if a < b { 1 } else { -1 };
            }
        }
    }
    count.into_iter().filter(|(_, n)| *n != 0).map(|(e, _)| e).collect()
}

#[test]
fn chunks_fit_together_and_follow_the_field() {
    for c in caves() {
        for level in 0..2 {
            let (mut ids, mut points, mut triangles) = (HashMap::new(), Vec::new(), Vec::new());
            let (mut wrong, mut total, mut offs) = (0.0, 0.0, Vec::new());
            let (mut looked, mut astray) = (0, 0);
            for m in chunks(c, level) {
                let place: Vec<usize> = m.points.iter().map(|p| *ids.entry(p.to_array().map(f32::to_bits)).or_insert_with(|| {
                    points.push(p.as_dvec3());
                    points.len() - 1
                })).collect();
                for t in m.triangles[..m.solid].chunks(3) {
                    let q = [0, 1, 2].map(|k| m.points[t[k] as usize].as_dvec3());
                    let across = (q[1] - q[0]).cross(q[2] - q[0]);
                    let facing: Vec3 = t.iter().map(|k| m.normals[*k as usize]).sum();
                    total += across.length();
                    wrong += if across.dot(facing.as_dvec3()) < 0.0 { across.length() } else { 0.0 };
                    triangles.push([0, 1, 2].map(|k| place[t[k] as usize]));
                }
                // Skirts come after every point of the wall itself.
                let walls = *m.triangles[..m.solid].iter().max().unwrap() as usize + 1;
                for (p, n) in m.points[..walls].iter().zip(&m.normals).step_by(7) {
                    let (p, n) = (p.as_dvec3(), n.as_dvec3());
                    let off = c.field(p);
                    offs.push(off.abs());
                    looked += 1;
                    astray += (c.field(p + n * 0.03) >= off) as u32;
                }
            }
            offs.sort_unstable_by(f64::total_cmp);
            let (most, worst) = (offs[offs.len() * 99 / 100], offs[offs.len() - 1]);
            println!("{} level {level}: {} triangles, facing wrong {:.5}, 99% within {most:.3} m of the field and all within {worst:.3} m", c.name, triangles.len(), wrong / total);
            // Right on a crease in ice a normal can go either way.
            assert!(astray * 200 < looked, "{}: {astray} of {looked} normals point into rock", c.name);
            assert!(wrong / total < 0.003, "{}: {}", c.name, wrong / total);
            let size = c.voxel * (1 << level) as f64;
            assert!(most < 0.15 * size && worst < size, "{}: {most} {worst}", c.name);
            // The only way out of the mesh is along the ground at a mouth, or where a coarse chunk meets a
            // fine one kept for a mouth.
            for (a, b) in open_edges(triangles.into_iter()) {
                let far = c.mouths.iter().map(|m| m.at.distance(points[a])).fold(f64::MAX, f64::min);
                if level == 0 {
                    assert!([a, b].iter().all(|k| above(c, points[*k]).abs() < 0.01), "{} is torn at {}", c.name, points[a]);
                } else {
                    assert!(far < 20.0 + 2.0 * c.chunk_size(), "{} is torn at {}", c.name, points[a]);
                }
            }
            // Away from the mouths there is always ground overhead.
            for p in points.iter().step_by(5).filter(|p| c.mouths.iter().all(|m| m.at.distance(**p) > m.width + m.height + 6.0)) {
                assert!(above(c, *p) < -2.0, "{} breaks through at {p}", c.name);
            }
        }
    }
}

#[test]
fn mouths_join_the_ground_with_no_gap_and_nothing_in_the_way() {
    let (open, plain) = worlds();
    for c in caves() {
        for m in &c.mouths {
            let reach = m.width * 0.5 + m.height;
            // Everything solid round the mouth, in the cave's frame, with points under 1 mm apart made one.
            let mut points: Vec<DVec3> = Vec::new();
            let mut grid: HashMap<[i64; 3], Vec<usize>> = HashMap::new();
            let mut merge = |p: DVec3| {
                let k = (p * 100.0).floor().as_i64vec3();
                for d in 0..27 {
                    let at = [k.x + d % 3 - 1, k.y + d / 3 % 3 - 1, k.z + d / 9 - 1];
                    if let Some(i) = grid.get(&at).and_then(|g| g.iter().find(|i| points[**i].distance(p) < 0.001)) {
                        return *i;
                    }
                }
                points.push(p);
                grid.entry(k.to_array()).or_default().push(points.len() - 1);
                points.len() - 1
            };
            let mut triangles: Vec<[usize; 3]> = Vec::new();
            for id in c.chunks_near(m.at, reach + 6.0, 0) {
                let Some(k) = open.caves().unwrap().chunk(id) else { continue };
                let place: Vec<usize> = k.points.iter().map(|p| merge(p.as_dvec3())).collect();
                triangles.extend(k.triangles[..k.solid].chunks(3).map(|t| [0, 1, 2].map(|i| place[t[i] as usize])));
            }
            let before = triangles.len();
            for id in open.solid_near(c.on, c.body(m.at), reach + 10.0) {
                let g = open.piece(c.on, id).unwrap();
                let place: Vec<usize> = g.points.iter().map(|p| merge(c.local(g.origin + p.as_dvec3()))).collect();
                triangles.extend(g.triangles[..g.solid].chunks(3).map(|t| [0, 1, 2].map(|i| place[t[i] as usize])));
            }
            assert!(before > 100 && triangles.len() > before);
            for (a, _) in open_edges(triangles.iter().copied()) {
                assert!(points[a].distance(m.at) > reach, "{} {}: gap at {}", c.name, m.name, points[a]);
            }
            // Straight in at chest height, on five lines side by side.
            let side = DVec3::Y.cross(m.out);
            for k in -2..=2 {
                let across = side * (k as f64 * 0.12 * m.width);
                let to = m.at - m.out * 4.0 + across + DVec3::Y * 1.4;
                let from = m.at + m.out * 2.0 + across + DVec3::Y * 1.4;
                if above(c, from) < 0.3 || c.field(to) > -0.1 {
                    assert!(k != 0, "{} {}", c.name, m.name);
                    continue;
                }
                for t in &triangles {
                    let [p, q, r] = t.map(|i| points[i]);
                    let n = (q - p).cross(r - p);
                    let (a, b) = ((from - p).dot(n), (to - p).dot(n));
                    if a * b < 0.0 {
                        let x = from.lerp(to, a / (a - b));
                        let hit = [(p, q), (q, r), (r, p)].iter().all(|(u, v)| (*v - *u).cross(x - *u).dot(n) >= 0.0);
                        assert!(!hit, "{} {}: something in the way at {x}", c.name, m.name);
                    }
                }
            }
            // The ground is asked the same question and gives the same answer.
            assert!(above(c, m.at).abs() < 1.0, "{} {} is {:.1} m off the ground", c.name, m.name, above(c, m.at));
            let hole = c.body(m.at - m.out * 1.0);
            assert!(open.surface(c.on, hole).is_none() && plain.surface(c.on, hole).is_some(), "{} {}", c.name, m.name);
        }
    }
}

#[test]
fn patched_ground_is_what_surface_reports() {
    let (open, plain) = worlds();
    for c in caves().iter().filter(|c| !c.mouths.is_empty()) {
        let m = &c.mouths[0];
        let hole = PieceId::under(c.body(m.at).normalize(), FINEST);
        let (new, old) = (open.piece(c.on, hole).unwrap(), plain.piece(c.on, hole).unwrap());
        assert!(new.solid != old.solid && new.points[..old.points.len()] == old.points[..]);
        let radius = open.body(c.on).unwrap().radius;
        let mut moved: f64 = 0.0;
        for t in new.triangles[..new.solid].chunks(3) {
            let q = [0, 1, 2].map(|k| new.origin + new.points[t[k] as usize].as_dvec3());
            let middle = (q[0] + q[1] + q[2]) / 3.0;
            if (q[1] - q[0]).cross(q[2] - q[0]).length() < 0.02 {
                continue;
            }
            let (h, n) = open.surface(c.on, middle).unwrap_or_else(|| panic!("{} has no ground at {}", c.name, c.local(middle)));
            assert!((radius + h - middle.length()).abs() < 0.01 && n.dot(middle) > 0.0);
            moved = moved.max((h - plain.surface(c.on, middle).unwrap().0).abs());
        }
        // Filling round the hole keeps the shape of the land.
        assert!(moved < 0.5, "{} moved the ground by {moved}", c.name);
        // No stone floats over the hole.
        assert!(new.props.iter().all(|p| open.surface(c.on, new.origin + p.at.as_dvec3()).is_some()));
    }
}

#[test]
fn ground_away_from_mouths_and_the_shipped_world_do_not_change() {
    let (open, plain) = worlds();
    assert!(plain.caves().is_none());
    let same = |id: PieceId, on: u16| {
        let (a, b) = (open.piece(on, id).unwrap(), plain.piece(on, id).unwrap());
        assert!(a.points == b.points && a.triangles == b.triangles && a.solid == b.solid && a.props.len() == b.props.len());
    };
    for c in caves() {
        let holes: Vec<PieceId> = c.mouths.iter().map(|m| PieceId::under(c.body(m.at).normalize(), FINEST)).collect();
        for id in open.solid_near(c.on, c.body(DVec3::ZERO), 150.0).into_iter().filter(|id| !holes.contains(id)) {
            same(id, c.on);
        }
        same(PieceId::under(c.body(DVec3::ZERO).normalize(), FINEST - 1), c.on);
        assert!(c.on != body::ORU || c.body(DVec3::ZERO).distance(ground::direction(ground::vantry::LAT, 0.0) * 200_000.0) > 50_000.0);
    }
}

#[test]
fn it_gets_dark_and_still_inside_and_the_line_leads_through() {
    let (open, plain) = worlds();
    for c in caves() {
        for m in &c.mouths {
            let (near, deep) = (c.air(m.at + DVec3::Y), c.air(m.at - m.out * 14.0 + DVec3::Y));
            assert!(near.darkness < 0.3 && near.wind > 0.6 && deep.darkness > near.darkness + 0.4, "{} {} {near:?} {deep:?}", c.name, m.name);
        }
        for l in &c.lampstones {
            let p = l.at + l.out * 0.3;
            assert!(c.inside(open, p) && c.field(l.at).abs() < 0.02 && c.air(p).darkness > 0.9, "{} {:?}", c.name, l.at);
            let pose = |w: &World, up: f64| w.sample(&Pose { frame: FrameId::Body(c.on), pos: c.body(p + DVec3::Y * up), rot: glam::DQuat::IDENTITY }, Tick(5000));
            assert!(pose(open, 0.0).wind.length() == 0.0 && pose(plain, 0.0).wind.length() > 0.1);
            assert_eq!(pose(open, 300.0).wind, pose(plain, 300.0).wind);
        }
        let mut since = 0.0;
        for w in c.line.windows(2) {
            let hop = w[0].at.distance(w[1].at);
            since = if w[1].marker { 0.0 } else { since + hop };
            assert!(hop < 11.0 && since < 14.0, "{}: {hop} at {}", c.name, w[0].at);
            for k in 0..=10 {
                assert!(c.field(w[0].at.lerp(w[1].at, k as f64 / 10.0)) < 0.0, "{}: the line runs through rock near {}", c.name, w[0].at);
            }
        }
        for m in &c.mouths {
            assert!(c.line.iter().any(|a| a.at.distance(m.at) < 0.5 * m.width + 6.0), "{} {}", c.name, m.name);
        }
    }
}

#[test]
fn two_worlds_build_the_same_caves() {
    let other = World::tamber();
    let there = other.open_caves();
    for c in caves() {
        for id in c.chunks_near(c.mouths.first().map_or(DVec3::ZERO, |m| m.at), 15.0, 0).step_by(3) {
            let (a, b) = (worlds().0.caves().unwrap().chunk(id), there.chunk(id));
            assert_eq!(a.map(|m| (m.points, m.triangles)), b.map(|m| (m.points, m.triangles)));
        }
    }
}
