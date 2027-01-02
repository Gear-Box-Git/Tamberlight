//! Walks a careless beginner everywhere they can get to, on the real movement and the real solid
//! boxes, and looks for spots they can get into but not out of.
//!
//! Every spot is a cell of a grid. From each, someone walks, jumps, climbs and crouches in eight
//! directions, which gives the ways between cells. A trap is a cell with a way in from the door and
//! none back. Each one is then searched again on a finer grid with more moves before it counts.
//!
//! Buildings and ships that are not in the game yet have a survey instead of a test:
//! `EXPLORE=<part of a name> PATH_LENGTH=20 cargo test --release -p tl-bots --test explore survey --
//! --ignored --nocapture`. It prints traps, holes, doors that work from one side only, seats nobody can
//! leave and things nobody can reach, with the way there.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeMap, HashMap, HashSet, VecDeque}, path::{Path, PathBuf}};
use tl_core::{msg::{Action, Control, EntityKind, GameEvent, ToClient}, person::Stance, AccountId, EntityId, FrameId, Pose, Tick, TxId, Velocity};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, Start};
use tl_flight::ShipSpec;
use tl_foot::{testworld::{Gravity, Solid, TestWorld}, FootInput, FootState};
use tl_sim::{cabin::{Cabin, CabinDoors}, pads, place::{Block, Doors, Place}, scene, step_person, Aboard, AllDoors, Around, Own};
use tl_world::{body, World};

const DT: f64 = 1.0 / 30.0;
const WEIGHT: DVec3 = DVec3::new(0.0, -9.81, 0.0);
/// The server lets people use things this much further off than their radius.
const SLACK: f64 = 0.5;
const SHIP: EntityId = EntityId(1);

/// Somewhere to walk about, with its lifts at one end or the other.
trait Site: Sync {
    fn step(&self, lift: usize, s: &mut FootState, input: &FootInput);
    /// Where someone is in the site's own axes, and in which part of it.
    fn at(&self, s: &FootState) -> (u8, DVec3);
    /// A direction in the site's axes, in the person's frame.
    fn way(&self, s: &FootState, dir: DVec3) -> DVec3;
    /// Outside this nobody looks further.
    fn covers(&self, at: DVec3) -> bool;
    /// What using a lift from here does: the new state, if there is one in reach.
    fn ride(&self, _lift: usize, _s: &FootState) -> Option<FootState> {
        None
    }
}

// One building by itself, or the inside of a ship.

struct Alone {
    /// For the lifts down and up.
    solids: Vec<Vec<Solid>>,
    near: Vec<HashMap<(i64, i64), Vec<u32>>>,
    place: Option<Place>,
    /// Boxes with weight. Without any it weighs the same everywhere.
    weight: Vec<(DVec3, DVec3)>,
    low: DVec3,
    high: DVec3,
}

const PATCH: f64 = 3.0;

impl Alone {
    fn new(solids: Vec<Vec<Block>>, place: Option<Place>) -> Self {
        let turn = |b: &Block| Solid { centre: b.at, half: b.half, rot: b.rot, vel: DVec3::ZERO };
        let solids: Vec<Vec<Solid>> = solids.iter().map(|all| all.iter().map(turn).collect()).collect();
        let (mut low, mut high) = (DVec3::MAX, DVec3::MIN);
        let near = solids.iter().map(|all| {
            let mut map: HashMap<(i64, i64), Vec<u32>> = HashMap::new();
            for (i, s) in all.iter().enumerate() {
                let m = glam::DMat3::from_quat(s.rot);
                let r = m.x_axis.abs() * s.half.x + m.y_axis.abs() * s.half.y + m.z_axis.abs() * s.half.z;
                (low, high) = (low.min(s.centre - r), high.max(s.centre + r));
                let cell = |v: f64| (v / PATCH).floor() as i64;
                for x in cell(s.centre.x - r.x - 2.5)..=cell(s.centre.x + r.x + 2.5) {
                    for z in cell(s.centre.z - r.z - 2.5)..=cell(s.centre.z + r.z + 2.5) {
                        map.entry((x, z)).or_default().push(i as u32);
                    }
                }
            }
            map
        });
        let near = near.collect();
        let weight = place.iter().flat_map(|p| p.volumes("gravity").map(|v| (v.at, v.half)).collect::<Vec<_>>()).collect();
        Self { solids, near, place, weight, low, high }
    }

    fn building(place: Place) -> Self {
        let solids = [false, true].map(|up| {
            let mut doors = Doors::default();
            for p in place.points.iter().filter(|p| p.moves()) {
                let open = if p.kind == "lift" { up } else { place.landing(p).is_none_or(|(_, floor)| (floor == 1.0) == up) };
                doors.put(&place, &p.name, open);
            }
            doors.solid(&place).collect()
        });
        Self::new(solids.into(), Some(place))
    }

    /// Doors inside are open and those that lead outside are shut.
    fn cabin(c: &Cabin) -> Self {
        let mut doors = CabinDoors::default();
        c.doors.iter().for_each(|d| doors.set(&d.name, !d.is_outer()));
        (0..30 * 60).for_each(|_| drop(doors.step(c, DT, |_| false)));
        let all: Vec<_> = c.solid(&doors).collect();
        Self::new(vec![all], None)
    }

    fn world(&self, lift: usize, at: DVec3) -> TestWorld {
        let heavy = self.weight.is_empty() || self.weight.iter().any(|(c, h)| (at - *c).abs().cmple(*h).all());
        let mut w = TestWorld::new(if heavy { Gravity::Uniform(WEIGHT) } else { Gravity::None });
        let cell = ((at.x / PATCH).floor() as i64, (at.z / PATCH).floor() as i64);
        let all = &self.solids[lift];
        let near = self.near[lift].get(&cell).into_iter().flatten().map(|i| all[*i as usize]);
        w.solids.extend(near.filter(|s| (s.centre.y - at.y).abs() < s.half.length() + 5.0));
        w
    }

    fn overlap(&self, lift: usize, s: &FootState) -> f64 {
        self.world(lift, s.pos).overlap(s.capsule(), s.centre(), s.up())
    }

    fn under_roof(&self, lift: usize, at: DVec3) -> bool {
        self.solids[lift].iter().any(|s| {
            let b = Block { at: s.centre, half: s.half, rot: s.rot, point: None };
            b.top(at.x, at.z).is_some_and(|y| y > at.y + 1.5 && y < at.y + 12.0)
        })
    }
}

impl Site for Alone {
    fn step(&self, lift: usize, s: &mut FootState, input: &FootInput) {
        tl_foot::step(s, input, &self.world(lift, s.pos), DT);
    }
    fn at(&self, s: &FootState) -> (u8, DVec3) {
        (0, s.pos)
    }
    fn way(&self, _: &FootState, dir: DVec3) -> DVec3 {
        dir
    }
    fn covers(&self, at: DVec3) -> bool {
        at.cmpge(self.low - 1.0).all() && at.cmple(self.high + 3.0).all()
    }
    fn ride(&self, lift: usize, s: &FootState) -> Option<FootState> {
        self.place.as_ref().and_then(|p| ride(p, lift, s, s.pos).map(|by| FootState { pos: s.pos + by, ..*s }))
    }
}

/// How far a lift takes someone who uses it here. Zero if it comes to them instead.
fn ride(place: &Place, lift: usize, s: &FootState, at: DVec3) -> Option<DVec3> {
    let mut doors = Doors::default();
    let mut found = None;
    for l in place.points.iter().filter(|p| p.kind == "lift") {
        doors.put(place, &l.name, lift == 1);
        let on = doors.parts(place, l).any(|b| b.top(at.x, at.z).is_some_and(|y| (-SLACK..2.0).contains(&(at.y - y))));
        if on && s.grounded {
            return Some(l.travel * if lift == 1 { -1.0 } else { 1.0 });
        }
        let calls = place.points.iter().filter(|p| p.name == l.name || place.landing(p).is_some_and(|(q, _)| q.name == l.name));
        if calls.into_iter().any(|p| p.at.distance(at) < p.radius + SLACK) {
            found = Some(DVec3::ZERO);
        }
    }
    found
}

// The game as it is: every building, the land and a parked Tern, moved by the code the server runs.

struct Live {
    world: World,
    doors: [AllDoors; 2],
    cabin: CabinDoors,
    ship: Pose,
    home: usize,
    far: f64,
    crates: Vec<(FrameId, Block)>,
}

impl Live {
    fn new(home: usize, pad: Pose, far: f64) -> Self {
        let tern = tl_sim::cabin::cabin("tern").unwrap();
        let mut cabin = CabinDoors::default();
        tern.doors.iter().for_each(|d| cabin.set(&d.name, true));
        (0..30 * 30).for_each(|_| drop(cabin.step(tern, DT, |_| false)));
        let doors = [false, true].map(|up| {
            let mut all = AllDoors::default();
            for (b, doors) in scene().iter().zip(&mut all.0) {
                for p in b.place.points.iter().filter(|p| p.moves()) {
                    let open = if p.kind == "lift" { up } else { b.place.landing(p).is_none_or(|(_, floor)| (floor == 1.0) == up) };
                    doors.put(&b.place, &p.name, open);
                }
            }
            all
        });
        let ship = Pose { pos: pad.pos + pad.up() * ShipSpec::tern().standing_height(), ..pad };
        Self { world: World::tamber(), doors, cabin, ship, home, far, crates: vec![] }
    }
}

impl Site for Live {
    fn step(&self, lift: usize, s: &mut FootState, input: &FootInput) {
        let ship = Aboard { id: SHIP, model: "tern", pose: self.ship, vel: Velocity::default(), doors: &self.cabin, air: None };
        step_person(s, input, &Around { world: &self.world, doors: &self.doors[lift], ships: vec![ship], crates: self.crates.clone(), tick: Tick(1000) });
    }
    fn at(&self, s: &FootState) -> (u8, DVec3) {
        if let FrameId::Interior(_) = s.frame {
            return (1, s.pos);
        }
        let b = &scene()[self.home];
        (0, b.pose.rot.inverse() * (s.pos - b.pose.pos))
    }
    fn way(&self, s: &FootState, dir: DVec3) -> DVec3 {
        if let FrameId::Interior(_) = s.frame { dir } else { scene()[self.home].pose.rot * dir }
    }
    fn covers(&self, at: DVec3) -> bool {
        at.length() < self.far && at.y > -7.0
    }
    fn ride(&self, lift: usize, s: &FootState) -> Option<FootState> {
        let (part, at) = self.at(s);
        let b = &scene()[self.home];
        (part == 0).then(|| ride(&b.place, lift, s, at)).flatten().map(|by| FootState { pos: s.pos + b.pose.rot * by, ..*s })
    }
}

// Exploring

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
enum Move {
    Walk,
    Crouch,
    Run,
    /// Jump straight at it, which also climbs.
    Jump,
    Leap,
    Ride,
}

type Cell = (usize, u8, i32, i32, i32);

/// How a move ended.
#[allow(clippy::large_enum_variant)]
enum End {
    At(FootState),
    /// Still falling after ten seconds, or beyond the edge. Where the fall began.
    Gone(DVec3),
    /// Drifting without weight.
    Afloat,
}

fn go(site: &dyn Site, lift: usize, from: &FootState, dir: DVec3, how: Move) -> End {
    let mut s = *from;
    let far = |s: &FootState| (site.at(s).1 - site.at(from).1).with_y(0.0).length();
    let (long, most) = match how {
        Move::Walk => (0.45, 14),
        Move::Crouch => (0.45, 20),
        Move::Run => (1.5, 25),
        Move::Jump => (0.6, 40),
        _ => (9.0, 24),
    };
    let mut yaw = s.last_input_yaw;
    let mut same = site.at(&s).0;
    let mut edge = from.pos;
    let mut stop = false;
    for t in 0..330 {
        if s.stance == Stance::Float {
            return End::Afloat;
        }
        let (part, at) = site.at(&s);
        if !site.covers(at) {
            return End::Gone(edge);
        }
        if s.grounded {
            edge = s.pos;
        }
        stop |= t >= most || far(&s) >= long || part != same;
        same = part;
        let still = (s.vel - s.floor_vel).length() < 0.05;
        if stop && s.grounded && still && s.climb.is_none() && t > 2 {
            return End::At(s);
        }
        let way = s.basis.inverse() * site.way(&s, dir);
        yaw += (-way.x).atan2(-way.z) - s.look_yaw;
        let input = FootInput {
            move_dir: if stop { DVec3::ZERO } else { DVec3::NEG_Z },
            yaw,
            run: matches!(how, Move::Run | Move::Leap),
            crouch: how == Move::Crouch,
            jump: match how {
                Move::Jump => (1..12).contains(&t),
                Move::Leap => (9..20).contains(&t),
                _ => false,
            },
            ..Default::default()
        };
        site.step(lift, &mut s, &input);
        yaw = s.last_input_yaw;
    }
    // Rocking on an edge for ten seconds is standing; falling for so long is not.
    if (s.pos - edge).length() < 3.0 { End::At(s) } else { End::Gone(edge) }
}

struct Found {
    cells: Vec<Cell>,
    states: Vec<FootState>,
    ways: Vec<Vec<(u32, Move)>>,
    /// How each was first reached.
    from: Vec<Option<(u32, usize, Move)>>,
    index: HashMap<Cell, u32>,
    gone: Vec<(DVec3, u32)>,
    afloat: Vec<u32>,
    full: bool,
}

struct How {
    /// Falling out counts as a way out.
    outdoors: bool,
    size: f64,
    /// Try everything from everywhere, in sixteen directions.
    thorough: bool,
    most: usize,
}

fn dir(i: usize, of: usize) -> DVec3 {
    DQuat::from_rotation_y(i as f64 * std::f64::consts::TAU / of as f64) * DVec3::NEG_Z
}

fn cell(site: &dyn Site, lift: usize, s: &FootState, size: f64) -> Cell {
    let (part, p) = site.at(s);
    let at = |v: f64, by: f64| (v / by).floor() as i32;
    // Floors are often at round heights, so do not put a boundary there.
    (lift, part, at(p.x, size), at(p.y + 0.17, 0.4), at(p.z, size))
}

fn moves_from(site: &dyn Site, lift: usize, s: &FootState, how: &How) -> Vec<(usize, usize, Move, End)> {
    let mut out = vec![];
    let of = if how.thorough { 16 } else { 8 };
    let here = site.at(s).1;
    for i in 0..of {
        let d = dir(i, of);
        let walk = go(site, lift, s, d, Move::Walk);
        let (held, drop) = match &walk {
            End::At(t) => {
                let by = site.at(t).1 - here;
                (by.with_y(0.0).length() < 0.35, by.y < -0.45)
            }
            _ => (false, true),
        };
        out.push((i, lift, Move::Walk, walk));
        if held || how.thorough {
            out.push((i, lift, Move::Crouch, go(site, lift, s, d, Move::Crouch)));
            out.push((i, lift, Move::Jump, go(site, lift, s, d, Move::Jump)));
        }
        if drop || how.thorough {
            out.push((i, lift, Move::Leap, go(site, lift, s, d, Move::Leap)));
        }
        if how.thorough {
            out.push((i, lift, Move::Run, go(site, lift, s, d, Move::Run)));
        }
    }
    if let Some(up) = site.ride(lift, s) {
        // Settle on the floor there.
        let mut t = up;
        wait(site, 1 - lift, &mut t, 15);
        out.push((0, 1 - lift, Move::Ride, End::At(t)));
    }
    out
}

fn explore(site: &dyn Site, starts: &[(usize, FootState)], how: &How, enough: impl Fn(&Cell, &FootState) -> bool) -> Found {
    let mut f = Found { cells: vec![], states: vec![], ways: vec![], from: vec![], index: HashMap::new(), gone: vec![], afloat: vec![], full: false };
    let add = |f: &mut Found, lift: usize, s: FootState, from| {
        let c = cell(site, lift, &s, how.size);
        if let Some(i) = f.index.get(&c) {
            return (*i, false);
        }
        let i = f.cells.len() as u32;
        f.index.insert(c, i);
        f.cells.push(c);
        f.states.push(s);
        f.ways.push(vec![]);
        f.from.push(from);
        (i, enough(&c, &s))
    };
    let mut next: Vec<u32> = starts.iter().map(|(lift, s)| add(&mut f, *lift, *s, None).0).collect();
    next.dedup();
    while !next.is_empty() {
        let threads = if next.len() < 32 { 1 } else { std::thread::available_parallelism().map_or(1, |n| n.get()) };
        let states = &f.states;
        let cells = &f.cells;
        let work: Vec<_> = std::thread::scope(|scope| {
            let parts: Vec<_> = next.chunks(next.len().div_ceil(threads)).map(|part| {
                scope.spawn(move || part.iter().map(|i| (*i, moves_from(site, cells[*i as usize].0, &states[*i as usize], how))).collect::<Vec<_>>())
            }).collect();
            parts.into_iter().flat_map(|p| p.join().unwrap()).collect()
        });
        let was = f.cells.len();
        for (i, ends) in work {
            for (d, lift, m, end) in ends {
                match end {
                    End::At(s) => {
                        let (to, done) = add(&mut f, lift, s, Some((i, d, m)));
                        if to != i && !f.ways[i as usize].contains(&(to, m)) {
                            f.ways[i as usize].push((to, m));
                        }
                        if done {
                            return f;
                        }
                    }
                    End::Gone(edge) => f.gone.push((edge, i)),
                    End::Afloat => f.afloat.push(i),
                }
            }
        }
        if f.cells.len() > how.most {
            f.full = true;
            break;
        }
        next = (was as u32..f.cells.len() as u32).collect();
    }
    f
}

impl Found {
    /// The last few moves on the way to a cell.
    fn path(&self, site: &dyn Site, mut i: u32) -> String {
        let mut path = vec![];
        while let Some((j, _, m)) = self.from[i as usize] {
            let (part, at) = site.at(&self.states[i as usize]);
            path.push(format!("{m:?} to {}({:.2} {:.2} {:.2})", if part == 1 { "ship" } else { "" }, at.x, at.y, at.z));
            i = j;
        }
        path.reverse();
        let last = std::env::var("PATH_LENGTH").ok().and_then(|n| n.parse().ok()).unwrap_or(8);
        path[path.len().saturating_sub(last)..].join(", ")
    }
    /// Which cells have a way to one of `goals`.
    fn back(&self, goals: &[u32], ok: impl Fn(Move) -> bool) -> Vec<bool> {
        let mut into = vec![vec![]; self.cells.len()];
        for (i, ways) in self.ways.iter().enumerate() {
            ways.iter().filter(|w| ok(w.1)).for_each(|w| into[w.0 as usize].push(i as u32));
        }
        self.flood(goals, |i| into[i as usize].clone())
    }
    fn flood(&self, from: &[u32], next: impl Fn(u32) -> Vec<u32>) -> Vec<bool> {
        let mut seen = vec![false; self.cells.len()];
        let mut todo: VecDeque<u32> = from.iter().copied().collect();
        from.iter().for_each(|i| seen[*i as usize] = true);
        while let Some(i) = todo.pop_front() {
            for j in next(i) {
                if !std::mem::replace(&mut seen[j as usize], true) {
                    todo.push_back(j);
                }
            }
        }
        seen
    }
    /// Groups of cells next to each other.
    fn groups(&self, of: &[u32]) -> Vec<Vec<u32>> {
        let mut left: HashSet<u32> = of.iter().copied().collect();
        let mut out = vec![];
        for i in of {
            if !left.remove(i) {
                continue;
            }
            let (mut group, mut k) = (vec![*i], 0);
            while k < group.len() {
                let c = self.cells[group[k] as usize];
                for (dx, dy, dz) in (-1..=1).flat_map(|x| (-2..=2).flat_map(move |y| (-1..=1).map(move |z| (x, y, z)))) {
                    if let Some(j) = self.index.get(&(c.0, c.1, c.2 + dx, c.3 + dy, c.4 + dz)).filter(|j| left.remove(j)) {
                        group.push(*j);
                    }
                }
                k += 1;
            }
            out.push(group);
        }
        out
    }
}

struct Trap {
    path: String,
    part: u8,
    at: DVec3,
    cells: usize,
}

struct Report {
    traps: Vec<Trap>,
    /// Walked into, and only a jump gets out.
    jump_out: Vec<Trap>,
    /// Fell out of the building through its floor.
    through: Vec<DVec3>,
    found: Found,
}

fn look(site: &dyn Site, starts: &[(usize, FootState)], how: &How) -> Report {
    let found = explore(site, starts, how, |_, _| false);
    let goals: Vec<u32> = (0..starts.len() as u32).filter(|i| found.from.get(*i as usize).is_some_and(Option::is_none)).collect();
    // All starts are joined to the first, or are looked at as their own homes.
    let good = found.back(&goals, |_| true);
    // Whoever can leave the place altogether is not shut in.
    let mut free = goals.clone();
    if how.outdoors {
        free.extend(found.gone.iter().map(|g| g.1).chain(found.afloat.iter().copied()));
    }
    let good = if free.len() > goals.len() { found.back(&free, |_| true) } else { good };
    let trap = |g: &Vec<u32>| {
        let i = g[0] as usize;
        Trap { path: found.path(site, g[0]), part: found.cells[i].1, at: site.at(&found.states[i]).1, cells: g.len() }
    };
    let shut_in: Vec<u32> = (0..found.cells.len() as u32).filter(|i| !good[*i as usize]).collect();
    let fine = How { outdoors: true, size: 0.25, thorough: true, most: 1500 };
    let mut traps = vec![];
    let mut groups = found.groups(&shut_in);
    groups.sort_by_key(|g| std::cmp::Reverse(g.len()));
    if groups.len() > 40 {
        println!("  {} groups to check, looking at the biggest 40", groups.len());
        groups.truncate(40);
    }
    for g in groups {
        // Again on a finer grid, from the first and last cells of the group.
        let out = |i: u32| {
            let start = (found.cells[i as usize].0, found.states[i as usize]);
            let free = |s: &FootState, lift: usize| found.index.get(&cell(site, lift, s, how.size)).is_some_and(|j| good[*j as usize]);
            let again = explore(site, &[start], &fine, |c, s| free(s, c.0));
            (how.outdoors && !(again.gone.is_empty() && again.afloat.is_empty())) || again.cells.iter().zip(&again.states).any(|(c, s)| free(s, c.0))
        };
        if !out(g[0]) || !out(g[g.len() - 1]) {
            traps.push(trap(&g));
        }
    }
    let feet = |m: Move| matches!(m, Move::Walk | Move::Ride);
    let on_foot = found.flood(&goals, |i| found.ways[i as usize].iter().filter(|w| feet(w.1)).map(|w| w.0).collect());
    let mut home = goals.clone();
    home.extend(found.gone.iter().map(|g| g.1).chain(found.afloat.iter().copied()));
    let back = found.back(&home, feet);
    let low: Vec<u32> = (0..found.cells.len() as u32).filter(|i| on_foot[*i as usize] && !back[*i as usize] && good[*i as usize]).collect();
    let jump_out = found.groups(&low).iter().map(trap).collect();
    Report { traps, jump_out, through: vec![], found }
}

fn standing(at: DVec3) -> FootState {
    let mut s = FootState::new(FrameId::Body(0), at, DVec3::Y, 0.0);
    s.grounded = false;
    s
}

fn wait(site: &dyn Site, lift: usize, s: &mut FootState, ticks: u32) {
    for _ in 0..ticks {
        let still = FootInput { yaw: s.last_input_yaw, ..Default::default() };
        site.step(lift, s, &still);
    }
}

/// Lets someone put down here come to rest.
fn rest(site: &dyn Site, lift: usize, mut s: FootState) -> Option<FootState> {
    wait(site, lift, &mut s, 90);
    s.grounded.then_some(s)
}

fn assets() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../client/assets")
}

fn say(name: &str, r: &Report) {
    println!("{name}: {} cells{}, {} traps, {} need a jump, {} edges to fall from, {} float", r.found.cells.len(), if r.found.full { " (stopped)" } else { "" }, r.traps.len(), r.jump_out.len(), r.found.gone.len(), r.found.afloat.len());
    for t in &r.traps {
        println!("  TRAP at {}{:.1}, {} cells, after {}", if t.part == 1 { "ship " } else { "" }, t.at, t.cells, t.path);
    }
    let mut j: Vec<_> = r.jump_out.iter().filter(|t| t.cells > 1).collect();
    j.sort_by_key(|t| std::cmp::Reverse(t.cells));
    for t in j.iter().take(12) {
        println!("  needs a jump: {:.1}, {} cells, after {}", t.at, t.cells, t.path);
    }
    for p in &r.through {
        println!("  THROUGH {p:.2}");
    }
}

fn wanted(name: &str) -> bool {
    std::env::var("EXPLORE").map_or(true, |w| w.split(',').any(|w| name.contains(w)))
}

fn live_starts(site: &Live, lift: usize) -> Vec<(usize, FootState)> {
    let b = &scene()[site.home];
    let mut out = vec![];
    for s in b.place.spawns.iter().filter(|s| ["hangar", "flat", "arrive"].iter().any(|n| s.name.starts_with(n))) {
        let at = b.out(s.at, s.rot());
        let mut t = FootState::new(at.frame, at.pos + at.up() * 0.05, at.up(), 0.0);
        t.grounded = false;
        match rest(site, lift, t) {
            Some(t) if site.at(&t).1.distance(s.at) < 1.0 => out.push((lift, t)),
            t => println!("{}: spawn {} {} does not hold: {:?}", b.name, s.name, s.at, t.map(|t| site.at(&t))),
        }
    }
    out
}

// The same moves in the real server's game, to be sure.

struct Real {
    game: Game<MemoryStorage>,
    ship: EntityId,
    item: tl_core::ItemId,
    seq: u128,
    yaw: f64,
}

const ME: AccountId = AccountId(1000);

/// The building whose axes count in a frame. The town comes after everything else that stands near it.
fn home(frame: FrameId) -> Option<&'static tl_sim::Built> {
    scene().iter().rfind(|b| b.pose.frame == frame)
}

impl Real {
    fn new(start: Start) -> Self {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
        let mut game = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_800_000_000).unwrap();
        game.start = start;
        game.join(ME, "Careless").unwrap();
        let item = game.jobs().player(ME).unwrap().first_ship;
        let ship = game.ship(item).unwrap().0;
        Self { game, ship, item, seq: 0, yaw: 0.0 }
    }
    fn foot(&self) -> FootState {
        match self.game.own_view(ME).unwrap().1 {
            Some(Own::Person { state, .. }) => *state,
            other => panic!("not on foot: {other:?}"),
        }
    }
    fn tick(&mut self, input: FootInput) {
        self.game.step(|_, _| Control::Foot(input));
        self.game.take_out();
    }
    fn wait(&mut self, ticks: u32) {
        let yaw = self.yaw;
        (0..ticks).for_each(|_| self.tick(FootInput { yaw, ..Default::default() }));
    }
    fn ask(&mut self, action: Action) -> Result<(), tl_core::msg::Refusal> {
        self.seq += 1;
        self.game.request(ME, TxId(self.seq), action)
    }
    /// In the axes of the hangar, or of the ship.
    fn at(&self) -> (u8, DVec3) {
        let s = self.foot();
        if let FrameId::Interior(_) = s.frame {
            return (1, s.pos);
        }
        let home = home(s.frame).map_or(Pose { frame: s.frame, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, |b| b.pose);
        (0, home.rot.inverse() * (s.pos - home.pos))
    }
    /// Straight at a spot in the axes of `at`. Says whether they got there.
    fn head(&mut self, to: DVec3, how: Move, ticks: u32) -> bool {
        for t in 0..ticks {
            let s = self.foot();
            let (part, at) = self.at();
            let way = (to - at).with_y(0.0);
            if way.length() < 0.15 && s.grounded {
                return true;
            }
            let turn = if part == 1 { DQuat::IDENTITY } else { home(s.frame).map_or(DQuat::IDENTITY, |b| b.pose.rot) };
            let way = s.basis.inverse() * (turn * way);
            self.yaw = s.last_input_yaw + (-way.x).atan2(-way.z) - s.look_yaw;
            let input = FootInput { move_dir: DVec3::NEG_Z, yaw: self.yaw, run: how == Move::Leap, crouch: how == Move::Crouch, jump: matches!(how, Move::Jump | Move::Leap) && t % 20 > 9, ..Default::default() };
            self.tick(input);
        }
        false
    }
    fn put(&mut self, pose: Pose) {
        self.game.move_person(ME, pose);
        self.yaw = 0.0;
        self.wait(30);
    }
    /// Whether they can get half a metre away in any direction.
    fn moves(&mut self) -> bool {
        let from = self.at();
        (0..8).any(|i| {
            [Move::Walk, Move::Jump, Move::Crouch].into_iter().any(|m| {
                self.head(self.at().1 + dir(i, 8) * 2.0, m, 30);
                let now = self.at();
                now.0 != from.0 || now.1.distance(from.1) > 0.5
            })
        })
    }
}

/// Hops on the furniture of the flat, over its wall and into the space behind the hangar.
#[test]
fn nobody_jumps_out_of_the_flat() {
    let mut r = Real::new(Start::Flat);
    r.wait(30);
    r.put(scene()[0].out(DVec3::new(27.6, 0.04, 25.4), DQuat::IDENTITY));
    for (x, z, how) in [(28.13, 25.93, Move::Walk), (28.55, 26.40, Move::Jump), (28.18, 26.24, Move::Walk), (30.30, 23.67, Move::Leap), (30.3, 22.9, Move::Jump), (31.2, 22.5, Move::Jump), (31.3, 20.0, Move::Walk), (36.0, 20.0, Move::Walk)] {
        r.head(DVec3::new(x, 0.0, z), how, 120);
    }
    assert!(r.at().1.x < 30.9, "outside the hangar at {:.1}, {:?}", r.at().1, r.foot().stance);
}

/// Jumps the parapet beside a pad, then tries to come back.
#[test]
fn whoever_jumps_a_parapet_at_vantry_can_come_back() {
    let mut r = Real::new(Start::Flat);
    let town = &scene()[scene().len() - 1];
    r.put(town.out(DVec3::new(32.2, 0.05, -10.48), DQuat::IDENTITY));
    r.head(DVec3::new(33.2, 0.0, -10.6), Move::Jump, 200);
    r.head(DVec3::new(36.67, 0.0, -17.36), Move::Leap, 200);
    assert!(r.at().1.y < -1.0, "the parapet holds now: {:?}", r.at());
    for (x, z) in [(36.7, -36.0), (31.0, -34.5), (29.0, -33.7), (24.7, -33.7), (20.0, -33.7)] {
        r.head(DVec3::new(x, 0.0, z), Move::Leap, 30 * 15);
    }
    assert!(r.at().1.y > -0.5, "still below at {:?}", r.at());
}

/// The Tern's own doors, from in the doorway, on the ramp and under it.
#[test]
fn the_terns_doors_leave_everyone_free() {
    let tern = tl_sim::cabin::cabin("tern").unwrap();
    for d in &tern.doors {
        let mut r = Real::new(Start::Flat);
        r.wait(30);
        let (ship, pose) = (r.ship, r.game.ship(r.item).unwrap().1.pose);
        let mut bad = vec![];
        let mut n = 0;
        for (i, j, low) in (-5..=5).flat_map(|i| (-5..=5).flat_map(move |j| [0.0, 1.0, 1.9].map(|low| (i, j, low)))) {
            for open_first in [true, false] {
                if cfg!(debug_assertions) && (i * 11 + j) % 37 != 0 {
                    continue;
                }
                let at = d.pos + DVec3::new(f64::from(i) * 0.6, 0.05 - low, f64::from(j) * 0.6);
                // Below the sill, and out on the hull beside a door inside, there is nothing to try.
                let aboard = tern.room(at + DVec3::Y * 0.3).is_some();
                if low > 0.0 && (!d.is_outer() || aboard) || !d.is_outer() && !aboard {
                    continue;
                }
                r.put(Pose { frame: FrameId::Interior(ship), pos: d.pos + DVec3::new(-d.pos.x.signum() * 1.0, 0.05, 0.0), rot: DQuat::IDENTITY });
                let secs = (d.seconds * 30.0) as u32 + 60;
                // Whichever way it was left, bring it to where this case wants it.
                let mut open = false;
                for _ in 0..2 {
                    if r.door_is_open(&d.name) != open_first {
                        let _ = r.ask(Action::Interact { target: ship, point: d.name.clone() });
                        r.wait(secs);
                    }
                    open = r.door_is_open(&d.name);
                }
                let spot = if aboard { Pose { frame: FrameId::Interior(ship), pos: at, rot: DQuat::IDENTITY } } else { Pose { frame: pose.frame, pos: pose.pos + pose.rot * at, rot: pose.rot } };
                r.put(spot);
                // Put inside something solid, such as a leg, or a wall that pushes them out of the ship.
                if aboard && r.foot().frame != FrameId::Interior(ship) || !r.moves() {
                    continue;
                }
                r.put(spot);
                let was = r.in_ship();
                let asked = r.ask(Action::Interact { target: ship, point: d.name.clone() });
                r.wait(secs);
                let now = r.in_ship();
                n += 1;
                // Under a ramp that shuts it is two metres down to the floor.
                if !r.moves() || now.y < was.y - 2.5 || r.foot().stance == Stance::Float {
                    bad.push(format!("{}: put at {at:.1}, stood at {was:.1}, then {now:.1}, asked {asked:?}, was open: {open}", d.name));
                }
            }
        }
        println!("{}: {n} cases", d.name);
        assert_eq!(bad, Vec::<String>::new());
    }
}

/// Uses every door and lift while standing in it, under it and on it, then tries to walk away.
#[test]
fn doors_and_lifts_leave_everyone_free() {
    let places = [0, scene().len() - 1];
    for home in places {
        let place = &scene()[home].place;
        for p in place.points.iter().filter(|p| p.moves()) {
            let mut r = Real::new(Start::Flat);
            r.wait(30);
            let target = r.building(home);
            let boxes: Vec<Block> = place.colliders.iter().filter(|b| b.point.as_ref() == Some(&p.name)).cloned().collect();
            let mut bad = vec![];
            let mut n = 0;
            for b in &boxes {
                for (i, j) in (-3..=3).flat_map(|i| (-3..=3).map(move |j| (i, j))) {
                    for open_first in [true, false] {
                        if cfg!(debug_assertions) && (i * 7 + j) % 23 != 0 {
                            continue;
                        }
                        let reach = b.half + 0.7;
                        let at = DVec3::new(b.at.x + reach.x * f64::from(i) / 3.0, (b.at.y - b.half.y).max(p.at.y.min(0.0)) + 0.1, b.at.z + reach.z * f64::from(j) / 3.0);
                        let stand = scene()[home].out(p.at + DVec3::Y * 0.05, DQuat::IDENTITY);
                        r.put(stand);
                        if open_first {
                            let _ = r.ask(Action::Interact { target, point: p.name.clone() });
                            r.wait((p.seconds * 30.0) as u32 + 10);
                        }
                        r.put(scene()[home].out(at, DQuat::IDENTITY));
                        let was = r.at().1;
                        let asked = r.ask(Action::Interact { target, point: p.name.clone() });
                        r.wait((p.seconds * 30.0) as u32 + 60);
                        let now = r.at().1;
                        n += 1;
                        if !r.moves() || now.distance(was) > 1.0 && p.kind != "lift" || now.y < was.y - 1.0 {
                            bad.push(format!("put at {at:.1}, stood at {was:.1}, then {now:.1}, asked {asked:?}, opened first: {open_first}"));
                        }
                    }
                }
            }
            println!("{} {}: {n} cases", place.name, p.name);
            assert_eq!(bad, Vec::<String>::new(), "{} {}", place.name, p.name);
        }
    }
}

impl Real {
    fn in_ship(&self) -> DVec3 {
        let s = self.foot();
        let ship = self.game.ship(self.item).unwrap().1.pose;
        if let FrameId::Interior(_) = s.frame { s.pos } else { ship.rot.inverse() * (s.pos - ship.pos) }
    }
    /// From what the server tells someone who has just joined.
    fn door_is_open(&mut self, name: &str) -> bool {
        self.game.leave(ME);
        self.game.join(ME, "Careless").unwrap();
        let ship = self.ship;
        self.game.take_out().into_iter().any(|(_, m)| matches!(m, ToClient::Event(GameEvent::PointChanged { target, point, open }) if target == ship && point == name && open > 0.5))
    }
    /// The id of a building, from what the server says on joining.
    fn building(&mut self, home: usize) -> EntityId {
        self.game.leave(ME);
        self.game.take_out();
        self.put(scene()[home].out(DVec3::Y, DQuat::IDENTITY));
        self.game.join(ME, "Careless").unwrap();
        let near = scene()[home].pose;
        self.game.take_out().into_iter().find_map(|(_, m)| match m {
            ToClient::Spawn { id, kind: EntityKind::Place { name }, pose, .. } if name == scene()[home].name && pose.pos.distance(near.pos) < 1.0 => Some(id),
            _ => None,
        }).expect("the building is in sight")
    }
}

/// Faults that have been reported, as a box in the axes of the hangar, the town or the ship. Take one
/// out once it is mended.
struct Known {
    part: u8,
    low: DVec3,
    high: DVec3,
    why: &'static str,
}

const HANGAR: &[Known] = &[];
const VANTRY: &[Known] = &[];

/// Looks everywhere on foot and gives what is not a known fault.
fn traps(site: &Live, known: &[Known]) -> Vec<String> {
    let starts = live_starts(site, 0);
    assert!(starts.len() > 2, "nowhere to start");
    let r = look(site, &starts, &How { outdoors: false, size: 0.5, thorough: false, most: 400_000 });
    say("", &r);
    let mut out = vec![];
    let mut seen = vec![false; known.len()];
    let mut check = |part: u8, at: DVec3, what: String| match known.iter().position(|k| k.part == part && at.cmpge(k.low).all() && at.cmple(k.high).all()) {
        Some(i) => seen[i] = true,
        None => out.push(what),
    };
    for t in &r.traps {
        check(t.part, t.at, format!("no way back from {:.1}, {} cells, after {}", t.at, t.cells, t.path));
    }
    for i in &r.found.afloat {
        let (part, at) = site.at(&r.found.states[*i as usize]);
        check(part, at, format!("no weight beyond {at:.1}, after {}", r.found.path(site, *i)));
    }
    for (k, _) in known.iter().zip(seen).filter(|(_, seen)| !seen) {
        println!("not found any more: {}", k.why);
    }
    let place = &scene()[site.home].place;
    out.extend(one_sided(place, &r.found, site));
    out
}

/// Everywhere a pair of legs can get to in a hangar and in the ship that stands in it.
#[test]
#[cfg_attr(debug_assertions, ignore = "takes most of an hour unoptimised: the nightly release run does it")]
fn nobody_gets_stuck_in_the_hangar_or_the_tern() {
    let mut site = Live::new(0, pads(body::CORRIN)[0], 70.0);
    // The big door, which the tower works.
    for d in &mut site.doors {
        d.0[0].put(&scene()[0].place, "door_main_1", false);
    }
    assert_eq!(traps(&site, HANGAR), Vec::<String>::new());
}

#[test]
#[cfg_attr(debug_assertions, ignore = "takes most of an hour unoptimised: the nightly release run does it")]
fn nobody_gets_stuck_at_vantry() {
    let site = Live::new(scene().len() - 1, pads(body::VANTRY)[0], 90.0);
    assert_eq!(traps(&site, VANTRY), Vec::<String>::new());
}

/// With its outside doors shut there is no way out of a ship.
#[test]
fn nobody_climbs_out_of_a_shut_tern() {
    let c = tl_sim::cabin::cabin("tern").unwrap();
    let site = Alone::cabin(c);
    let start = rest(&site, 0, standing(DVec3::new(0.0, -2.0, -11.0))).unwrap();
    let f = explore(&site, &[(0, start)], &How { outdoors: false, size: 0.4, thorough: false, most: 100_000 }, |_, _| false);
    assert!(f.gone.is_empty(), "out after {}", f.path(&site, f.gone[0].1));
}

/// Between the basin and the toilet there was a pocket that people could hop into, and only a well aimed hop
/// led out again. So whoever stands anywhere on the washroom's floor can leave without one.
#[test]
fn nobody_gets_stuck_in_the_terns_washroom() {
    let c = tl_sim::cabin::cabin("tern").unwrap();
    let mut site = Alone::cabin(c);
    let room = c.rooms.iter().find(|r| r.name == "washroom").unwrap();
    let mut starts: Vec<(usize, FootState)> = vec![];
    for x in 0..=((room.max.x - room.min.x) / 0.1) as i32 {
        for z in 1..((room.max.z - room.min.z) / 0.1) as i32 {
            let s = standing(DVec3::new(room.min.x + f64::from(x) * 0.1, room.min.y + 0.02, room.min.z + f64::from(z) * 0.1));
            let clear = site.overlap(0, &s) < 0.01;
            starts.extend(clear.then(|| rest(&site, 0, s)).flatten().filter(|s| (s.pos.y - room.min.y).abs() < 0.1).map(|s| (0, s)));
        }
    }
    assert!(starts.len() > 30, "only {} places to stand", starts.len());
    // Half a metre past its doors is out.
    (site.low, site.high) = (room.min + DVec3::new(0.0, 0.0, 0.5), room.max - DVec3::new(0.0, 0.0, 2.5));
    let f = explore(&site, &starts, &How { outdoors: true, size: 0.1, thorough: false, most: 20_000 }, |_, _| false);
    let out: Vec<u32> = f.gone.iter().map(|g| g.1).collect();
    let free = f.back(&out, |m| !matches!(m, Move::Jump | Move::Leap));
    let floor = |s: &FootState| (s.pos.y - room.min.y).abs() < 0.1;
    let stuck: Vec<_> = f.states.iter().zip(&free).filter(|(s, free)| floor(s) && !**free).map(|(s, _)| format!("{:.2}", s.pos)).collect();
    println!("{} places to stand, {} looked at", starts.len(), f.cells.len());
    assert!(stuck.is_empty(), "no way out of the washroom without a hop from {}", stuck.join(", "));
}

/// The same for every room of a ship: from anywhere on a floor there is a way to the middle of the ship without a hop.
fn needs_a_hop(model: &str, from: DVec3) -> Vec<String> {
    let c = tl_sim::cabin::cabin(model).unwrap();
    let site = Alone::cabin(c);
    // Rooms are boxes, wider than a round hull, so only spots close to where someone can get count.
    let how = How { outdoors: false, size: 0.3, thorough: false, most: 100_000 };
    let inside = explore(&site, &[(0, rest(&site, 0, standing(from)).unwrap())], &how, |_, _| false).states;
    let mut starts: Vec<(usize, FootState)> = vec![];
    for room in &c.rooms {
        for x in 0..=((room.max.x - room.min.x) / 0.15) as i32 {
            for z in 0..=((room.max.z - room.min.z) / 0.15) as i32 {
                let s = standing(DVec3::new(room.min.x + f64::from(x) * 0.15, room.min.y + 0.05, room.min.z + f64::from(z) * 0.15));
                let clear = site.overlap(0, &s) < 0.01;
                starts.extend(clear.then(|| rest(&site, 0, s)).flatten().filter(|s| (s.pos.y - room.min.y).abs() < 0.1 && inside.iter().any(|t| t.pos.distance(s.pos) < 0.4)).map(|s| (0, s)));
            }
        }
    }
    let f = explore(&site, &starts, &How { size: 0.15, ..how }, |_, _| false);
    // Whichever spot most others can walk to is the middle of a deck, and ladders may ask for a jump between decks.
    let walk = |m: Move| !matches!(m, Move::Jump | Move::Leap);
    let (mut free, mut middles) = (vec![false; f.cells.len()], vec![]);
    loop {
        let left: Vec<u32> = (0..f.cells.len() as u32).filter(|i| !free[*i as usize]).collect();
        let tries = left.iter().step_by(left.len() / 40 + 1).map(|i| (*i, f.back(&[*i], walk)));
        let Some((i, more)) = tries.max_by_key(|(_, b)| b.iter().filter(|b| **b).count()) else { break };
        // A pocket is no deck.
        if more.iter().filter(|b| **b).count() < 1000 {
            break;
        }
        free.iter_mut().zip(more).for_each(|(a, b)| *a |= b);
        middles.push(i);
    }
    println!("{model}: {} places to stand, {} looked at, {} free, decks from {:.1?}", starts.len(), f.cells.len(), free.iter().filter(|b| **b).count(), middles.iter().map(|i| f.states[*i as usize].pos).collect::<Vec<_>>());
    let reached = f.flood(&middles, |i| f.ways[i as usize].iter().map(|w| w.0).collect());
    let shut: Vec<u32> = (0..f.cells.len() as u32).filter(|i| !free[*i as usize] && reached[*i as usize]).collect();
    let floor = |s: &FootState| c.rooms.iter().find(|r| (s.pos.y - r.min.y).abs() < 0.1 && (s.pos + DVec3::Y * 0.2).cmpge(r.min).all() && s.pos.cmple(r.max).all());
    f.groups(&shut).iter().filter_map(|g| {
        let on: Vec<_> = g.iter().map(|i| &f.states[*i as usize]).filter(|s| floor(s).is_some()).collect();
        on.first().map(|s| format!("{}: {:.2} and {} more", floor(s).unwrap().name, s.pos, on.len() - 1))
    }).collect()
}

#[test]
fn nobody_needs_a_hop_to_leave_any_corner_of_the_tern() {
    let bad = needs_a_hop("tern", DVec3::new(0.0, -2.0, -11.0));
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

#[test]
#[ignore = "a survey of ships that are not in the game yet, by hand"]
fn survey_ships() {
    let mut files: Vec<_> = std::fs::read_dir(assets().join("ships")).unwrap().map(|e| e.unwrap().path()).collect();
    files.sort();
    for f in files {
        let name = f.file_name().unwrap().to_str().unwrap().to_owned();
        if !wanted(&name) {
            continue;
        }
        // As the game loads it, with the ceilings.
        let Some(c) = tl_sim::cabin::cabin(&name).cloned() else { continue };
        let site = Alone::cabin(&c);
        // From the middle of the deck of the roomiest room.
        let spots = c.rooms.iter().flat_map(|r| {
            let (mid, half) = ((r.min + r.max) * 0.5, (r.max - r.min) * 0.5);
            (0..25).map(move |i| DVec3::new(mid.x + half.x * 0.7 * (f64::from(i % 5) / 2.0 - 1.0), r.min.y + 0.05, mid.z + half.z * 0.7 * (f64::from(i / 5) / 2.0 - 1.0)))
        });
        let rested: Vec<_> = spots.filter_map(|at| rest(&site, 0, standing(at)).filter(|t| t.pos.distance(at) < 0.3)).collect();
        let Some(first) = rested.first() else {
            println!("{name}: nowhere to stand");
            continue;
        };
        let how = How { outdoors: false, size: 0.4, thorough: false, most: 100_000 };
        let mut r = look(&site, &[(0, *first)], &how);
        // Not from a corner behind a console, if it is one.
        for next in rested.iter().skip(1) {
            if r.found.cells.len() > 20 {
                break;
            }
            r = look(&site, &[(0, *next)], &how);
        }
        say(&name, &r);
        // The way there from the start, for the first and the last place where someone gets out.
        for (_, i) in r.found.gone.first().into_iter().chain(r.found.gone.last()) {
            println!("  FALLS OUT after {}", r.found.path(&site, *i));
        }
        for room in &c.rooms {
            if !r.found.states.iter().any(|s| (s.pos + DVec3::Y * 0.1).cmpge(room.min).all() && s.pos.cmple(room.max).all()) {
                println!("  UNREACHED room {} {:.2} {:.2}", room.name, room.min, room.max);
            }
        }
        for (what, at, far) in c.seats.iter().map(|s| (&s.name, s.pos, 2.0)).chain(c.doors.iter().map(|d| (&d.name, d.pos, 2.0))) {
            if !r.found.states.iter().any(|s| s.pos.distance(at) < far) {
                println!("  UNREACHED {what} at {at:.2}");
            }
        }
        for seat in &c.seats {
            match rise(&site, &c, seat) {
                None => println!("  SEAT {} at {:.2}: no way to get up", seat.name, seat.pos),
                Some(s) => {
                    let near = explore(&site, &[(0, s)], &How { outdoors: false, size: 0.4, thorough: false, most: 100_000 }, |c, _| r.found.index.contains_key(c));
                    if !near.cells.iter().any(|c| r.found.index.contains_key(c)) {
                        println!("  SEAT {} at {:.2}: gets up at {:.2}, {} cells, never joins the rest", seat.name, seat.pos, s.pos, near.cells.len());
                    }
                }
            }
        }
    }
}

/// Getting out of a seat as the game does it, for ships it does not have yet.
fn rise(site: &Alone, c: &Cabin, seat: &tl_sim::cabin::Seat) -> Option<FootState> {
    let mut s = standing(seat.pos);
    tl_foot::sit(&mut s, tl_sim::seat_pose(c, &seat.name, SHIP)?);
    s.frame = FrameId::Body(0);
    for far in [0.6, 0.8, 1.0, 1.2] {
        for way in [DVec3::NEG_Z, DVec3::X, DVec3::NEG_X, DVec3::Z] {
            let mut up = s;
            let exit = tl_foot::Exit { pos: s.pos + s.basis * way * far, yaw: 0.0 };
            let space = site.world(0, s.pos);
            if tl_foot::leave_seat(&mut up, &space, &[exit]) {
                let centre = up.centre() + up.up() * 0.35;
                let shape = tl_foot::Capsule { height: up.height - 0.35, ..up.capsule() };
                if (0..8).any(|i| tl_foot::Collision::sweep(&space, shape, centre, up.up(), up.basis * dir(i, 8)).is_none()) {
                    return Some(up);
                }
            }
        }
    }
    None
}

#[test]
#[ignore = "a survey of places that are not in the game yet, by hand"]
fn survey_places() {
    let mut files: Vec<_> = std::fs::read_dir(assets().join("places")).unwrap().map(|e| e.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron")).collect();
    files.sort();
    for f in files {
        let name = f.file_stem().unwrap().to_str().unwrap().to_owned();
        if !wanted(&name) || name == "vantry" || name == "corrin_hub" || name == "corrin_rim" {
            continue;
        }
        let place = match Place::from_ron(&std::fs::read_to_string(&f).unwrap()) {
            Ok(p) => p,
            Err(e) => {
                println!("{name}: {e}");
                continue;
            }
        };
        let site = Alone::building(place.clone());
        let mut starts = vec![];
        for s in place.spawns.iter().filter(|s| !s.name.starts_with("ship") && !s.name.starts_with("npc") && !s.name.starts_with("crate")) {
            match rest(&site, 0, standing(s.at + DVec3::Y * 0.05)) {
                Some(t) if t.pos.distance(s.at) < 1.0 => starts.push((0, t)),
                t => println!("{name}: spawn {} {} does not hold: {:?}", s.name, s.at, t.map(|t| t.pos)),
            }
        }
        let t0 = std::time::Instant::now();
        let mut r = look(&site, &starts, &How { outdoors: site.weight.is_empty(), size: 0.5, thorough: false, most: 150_000 });
        let mut thru: BTreeMap<(i64, i64), DVec3> = BTreeMap::new();
        for (edge, i) in &r.found.gone {
            let lift = r.found.cells[*i as usize].0;
            if site.under_roof(lift, *edge) {
                thru.entry(((edge.x / 2.0) as i64, (edge.z / 2.0) as i64)).or_insert(*edge);
            }
        }
        r.through = thru.into_values().collect();
        let roofed: Vec<_> = r.found.afloat.iter().filter(|i| site.under_roof(r.found.cells[**i as usize].0, r.found.states[**i as usize].pos)).collect();
        for i in roofed.iter().step_by(roofed.len() / 4 + 1) {
            println!("  AFLOAT under a roof ({} cells) after {}", roofed.len(), r.found.path(&site, **i));
        }
        say(&name, &r);
        for (c, s) in r.found.cells.iter().zip(&r.found.states) {
            let o = site.overlap(c.0, s);
            if o > 0.03 {
                println!("  INSIDE {o:.2} at {:.2} stance {:?}", s.pos, s.stance);
            }
        }
        let near = |at: DVec3, r_: f64| r.found.states.iter().any(|s| s.pos.distance(at) < r_ + SLACK);
        for p in &place.points {
            if !near(p.at, p.radius) {
                println!("  UNREACHED {} {} at {:.2} r {}", p.kind, p.name, p.at, p.radius);
            }
        }
        one_sided(&place, &r.found, &site);
        println!("  {:.1} s", t0.elapsed().as_secs_f64());
    }
}

/// Doors with someone on one side who cannot reach what opens them.
fn one_sided(place: &Place, f: &Found, site: &dyn Site) -> Vec<String> {
    let mut out = vec![];
    let at: Vec<DVec3> = f.states.iter().map(|s| site.at(s)).filter(|a| a.0 == 0).map(|a| a.1).collect();
    for p in place.points.iter().filter(|p| p.kind == "door" && p.moves() && place.landing(p).is_none()) {
        let leaves: Vec<&Block> = place.colliders.iter().filter(|b| b.point.as_ref() == Some(&p.name)).collect();
        let Some(leaf) = leaves.iter().max_by(|a, b| a.half.element_product().total_cmp(&b.half.element_product())) else {
            println!("  DOOR {} has nothing solid", p.name);
            continue;
        };
        let thin = leaf.half.min_position();
        let mut across = DVec3::ZERO;
        across[thin] = 1.0;
        let across = leaf.rot * across;
        if across.y.abs() > 0.5 {
            continue; // a hatch
        }
        for side in [-1.0, 1.0] {
            let there: Vec<f64> = at.iter().filter(|a| {
                let d = **a + DVec3::Y - leaf.at;
                let along = (d - across * d.dot(across)).length();
                (0.2..1.6).contains(&(d.dot(across) * side)) && along < leaf.half.max_element().min(1.5)
            }).map(|a| a.distance(p.at)).collect();
            if let Some(near) = there.iter().copied().min_by(f64::total_cmp).filter(|n| *n > p.radius + SLACK) {
                println!("  ONE-SIDED {} at {:.2}: from the side {:.1} the nearest is {near:.1} m, reach {}", p.name, p.at, across * side, p.radius);
                out.push(p.name.clone());
            }
        }
    }
    out
}
