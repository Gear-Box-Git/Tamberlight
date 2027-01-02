//! Players on foot who sprint, jump, leap, crouch and climb into everything for minutes on end, on the
//! real server's game, while the doors, ramps and lifts round them move and they sit down and get up.
//! `explore.rs` searches the same places with every door standing still, one move at a time.
//!
//! Every tick, nobody may have gone through anything solid, be stuck in a ceiling, get through a hull
//! without a door, or fall for long. Whoever stops getting anywhere tries everything to get out.
//!
//! `SCRAMBLE=<parts of names> SECS=300 SEED=2 cargo test --release -p tl-bots --test scramble survey --
//! --ignored --nocapture` looks longer, and tells of every spot.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeMap, HashMap, HashSet}, path::Path, sync::{atomic::{AtomicUsize, Ordering}, Mutex}};
use tl_bots::sim_link::Rng;
use tl_core::{msg::*, person::Stance, test::TestAsk, AccountId, EntityId, FrameId, Pose, TxId, Velocity, TICK_DT};
use tl_foot::FootState;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::Game, preview::Preview};
use tl_sim::{cabin::{cabin, ship_spec, Cabin, CabinDoors, SHIPS}, place::{Block, Nearest}, scene, Own};

const PLAYERS: usize = 6;
const SECOND: u32 = 30;
/// Metres in a cell of the lists of what is near.
const PATCH: f64 = 3.0;

fn account(i: usize) -> AccountId {
    AccountId(1000 + i as u128)
}

/// What never moves, in the axes of the ship or building, by where it is.
struct Walls {
    all: Vec<Block>,
    near: HashMap<(i64, i64, i64), Vec<u32>>,
}

fn patch(p: DVec3) -> (i64, i64, i64) {
    let c = (p / PATCH).floor();
    (c.x as i64, c.y as i64, c.z as i64)
}

impl Walls {
    fn new(all: Vec<Block>) -> Self {
        let mut near: HashMap<_, Vec<u32>> = HashMap::new();
        for (i, b) in all.iter().enumerate() {
            let m = glam::DMat3::from_quat(b.rot);
            let r = m.x_axis.abs() * b.half.x + m.y_axis.abs() * b.half.y + m.z_axis.abs() * b.half.z + 1.5;
            let (low, high) = (patch(b.at - r), patch(b.at + r));
            for x in low.0..=high.0 {
                for y in low.1..=high.1 {
                    for z in low.2..=high.2 {
                        near.entry((x, y, z)).or_default().push(i as u32);
                    }
                }
            }
        }
        Self { all, near }
    }
    fn near(&self, at: DVec3) -> impl Iterator<Item = &Block> {
        self.near.get(&patch(at)).into_iter().flatten().map(|i| &self.all[*i as usize])
    }
    /// The solid thing this point is well inside of.
    fn inside(&self, at: DVec3) -> Option<&Block> {
        self.near(at).find(|b| matches!(b.nearest(at), Nearest::Inside { depth, .. } if depth > 0.08))
    }
    /// The solid thing on the straight line between two points.
    fn between(&self, from: DVec3, to: DVec3) -> Option<&Block> {
        self.near(from).find(|b| {
            let turn = b.rot.inverse();
            let (a, d, half) = (turn * (from - b.at), turn * (to - from), b.half - 0.02);
            let (mut enter, mut leave) = (0.0_f64, 1.0_f64);
            for k in 0..3 {
                if d[k].abs() < 1e-9 {
                    if a[k].abs() > half[k] {
                        return false;
                    }
                    continue;
                }
                let (p, q) = ((-half[k] - a[k]) / d[k], (half[k] - a[k]) / d[k]);
                (enter, leave) = (enter.max(p.min(q)), leave.min(p.max(q)));
            }
            half.min_element() > 0.0 && enter <= leave
        })
    }
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum Way {
    Walk,
    Run,
    Crouch,
    Hop,
    Leap,
    Stand,
}

struct Player {
    way: Way,
    /// Heading in the frame's axes, and how fast it turns.
    head: f64,
    turn: f64,
    until: u32,
    /// Seconds in a ship or building before they start somewhere else.
    moves_on: u32,
    was: Option<(FrameId, DVec3)>,
    /// Ticks since they last asked for something that may move them.
    asked: u32,
    falling: u32,
    edge: DVec3,
    jammed: u32,
    low: DVec3,
    high: DVec3,
    since: u32,
    struggles: Option<u32>,
    story: Vec<String>,
}

struct Den {
    name: String,
    game: Game<MemoryStorage>,
    target: EntityId,
    ship: Option<(&'static Cabin, CabinDoors)>,
    pose: Pose,
    walls: Walls,
    /// Where someone may start, and what can be used, with its reach.
    starts: Vec<Pose>,
    uses: Vec<(String, DVec3, f64)>,
    players: Vec<Player>,
    rng: Rng,
    now: u32,
    seq: u128,
    faults: BTreeMap<String, (u32, String)>,
    /// Cells of a metre stood in, and requests granted, to see that they do get about.
    seen: HashSet<(i64, i64, i64)>,
    granted: u32,
}

fn open(flight: bool) -> Game<MemoryStorage> {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let specs = SHIPS.iter().map(|m| (m.to_string(), ship_spec(m).unwrap().clone())).collect();
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), specs, 1_800_000_000).unwrap();
    g.turn_on(Preview::Outposts).unwrap();
    if flight {
        g.allow_tests();
    } else {
        g.turn_on(Preview::Ships).unwrap();
    }
    g
}

fn names() -> Vec<String> {
    drop(open(false));
    let mut all: Vec<String> = scene().iter().map(|b| b.name.to_string()).collect();
    all.dedup();
    ["ship", "flight"].iter().flat_map(|how| SHIPS.iter().map(move |s| format!("{how} {s}"))).chain(all).collect()
}

impl Den {
    fn new(name: &str, seed: u64) -> Self {
        let flight = name.starts_with("flight ");
        let mut game = open(flight);
        (0..PLAYERS).for_each(|i| { game.join(account(i), &format!("Bot {i}")).unwrap(); });
        game.step(|_, _| Control::None);
        let (target, ship, pose, mut walls, starts, uses);
        if let Some(model) = name.strip_prefix("ship ").or(name.strip_prefix("flight ")) {
            game.take_out();
            let get = if flight { Action::Test(TestAsk::Ship { model: model.into() }) } else { Action::Say { channel: Channel::Nearby, text: format!("/ship {model}") } };
            game.request(account(0), TxId(1), get).unwrap();
            let mut told = vec![];
            for _ in 0..10 {
                game.step(|_, _| Control::None);
                told.extend(game.take_out());
            }
            target = told.iter().rev().find_map(|(_, m)| match m {
                ToClient::Spawn { id, kind: EntityKind::Ship { model: m }, .. } if m == model => Some(*id),
                _ => None,
            }).expect("lent");
            if flight {
                game.request(account(0), TxId(2), Action::Test(TestAsk::Go { to: "flight/near".into(), ship: true })).unwrap();
                game.step(|_, _| Control::None);
            }
            let c = cabin(model).unwrap();
            pose = game.sight().state(target).unwrap().pose;
            let (shut, open) = (CabinDoors::default(), c.all_open());
            let open: Vec<_> = c.solid(&open).collect();
            walls = c.solid(&shut).filter(|b| open.iter().any(|o| o.at == b.at && o.half == b.half)).collect();
            let inside = |pos| Pose { frame: FrameId::Interior(target), pos, rot: DQuat::IDENTITY };
            // On the ground: from the ship, which does not stay where it is in every frame.
            let ground = c.entries.iter().map(|e| Pose { frame: FrameId::Beside(target), pos: e.pos + DVec3::Y * 0.05, rot: DQuat::IDENTITY });
            // In flight only what is inside, with the ways out left shut.
            let within = |at: DVec3| !flight || c.room(at + DVec3::Y * 0.3).is_some();
            let solid = Walls::new(walls);
            let clear = |at: &DVec3| [0.3, 0.9, 1.6].into_iter().all(|h| [DVec3::ZERO, DVec3::X * 0.25, DVec3::NEG_X * 0.25, DVec3::Z * 0.25, DVec3::NEG_Z * 0.25].into_iter().all(|d| solid.near(*at + d).all(|b| matches!(b.nearest(*at + d + DVec3::Y * h), Nearest::Outside(p) if p.distance(*at + d + DVec3::Y * h) > 0.05))));
            // All over the decks, and at both ends of what leads from one to the next.
            let decks = c.rooms.iter().flat_map(|r| {
                let size = r.max - r.min;
                let (nx, nz) = ((size.x / 1.2).ceil() as i32, (size.z / 1.2).ceil() as i32);
                (0..nx * nz).filter_map(move |k| {
                    let at = r.min + DVec3::new((f64::from(k % nx) + 0.5) / f64::from(nx) * size.x, 0.3, (f64::from(k / nx) + 0.5) / f64::from(nz) * size.z);
                    c.deck_under(at).filter(|y| at.y - y < 0.6).map(|y| at.with_y(y + 0.05))
                })
            });
            let inner: Vec<_> = decks.chain(c.ladders.iter().flat_map(|l| [l.foot, l.top])).filter(|at| within(*at) && clear(at)).map(inside).collect();
            starts = ground.filter(|_| !flight).cycle().take(if flight { 0 } else { inner.len() / 3 }).chain(inner).collect::<Vec<_>>();
            walls = solid.all;
            uses = c.doors.iter().filter(|d| !flight || !d.is_outer()).map(|d| (d.name.clone(), d.pos, 2.0)).chain(c.seats.iter().map(|s| (s.name.clone(), s.pos, 1.8))).chain(c.ladders.iter().filter(|l| within(l.foot) && within(l.top)).flat_map(|l| [(l.name.clone(), l.foot, 1.5), (l.name.clone(), l.top, 1.5)])).collect::<Vec<_>>();
            ship = Some((c, CabinDoors::default()));
        } else {
            let b = scene().iter().find(|b| b.name == name).unwrap();
            target = game.building_named(name).unwrap();
            pose = b.pose;
            walls = b.place.colliders.iter().filter(|c| c.point.is_none()).cloned().collect::<Vec<_>>();
            // Doors and lifts twice as often.
            starts = b.place.points.iter().chain(b.place.points.iter().filter(|p| p.moves())).map(|p| b.out(p.at + DVec3::Y * 0.05, DQuat::IDENTITY)).chain(b.place.spawns.iter().map(|s| b.out(s.at + DVec3::Y * 0.05, s.rot()))).collect();
            uses = b.place.points.iter().filter(|p| p.moves() || p.kind == "seat").map(|p| (p.name.clone(), p.at, p.radius)).collect();
            ship = None;
        }
        // To see that the checks work: with the walls moved, everybody goes through them.
        let shift = DVec3::X * std::env::var("SHIFT").ok().and_then(|s| s.parse().ok()).unwrap_or(0.0);
        let player = |_| Player { way: Way::Stand, head: 0.0, turn: 0.0, until: 0, moves_on: 0, was: None, asked: 0, falling: 0, edge: DVec3::ZERO, jammed: 0, low: DVec3::MAX, high: DVec3::MIN, since: 0, struggles: None, story: vec![] };
        Self { name: name.into(), game, target, ship, pose, walls: Walls::new(walls.into_iter().map(|b: Block| Block { at: b.at + shift, ..b }).collect()), starts, uses, players: (0..PLAYERS).map(player).collect(), rng: Rng(seed), now: 0, seq: 10, faults: BTreeMap::new(), seen: HashSet::new(), granted: 0 }
    }
    fn n(&mut self, n: usize) -> usize {
        (self.rng.unit() * n as f64) as usize % n.max(1)
    }
    fn foot(&self, i: usize) -> Option<FootState> {
        match self.game.own_view(account(i))?.1? {
            Own::Person { state, .. } => Some(*state),
            Own::Ship { .. } | Own::Rover { .. } => None,
        }
    }
    /// In the axes of the ship or building.
    fn local(&self, frame: FrameId, pos: DVec3) -> Option<DVec3> {
        if frame == FrameId::Interior(self.target) {
            return Some(pos);
        }
        let home = if frame == self.pose.frame { self.pose } else { self.game.world.change_frame(&self.pose, &Velocity::default(), frame, self.game.tick())?.0 };
        Some(home.rot.inverse() * (pos - home.pos))
    }
    fn fault(&mut self, i: usize, what: &str, at: DVec3, more: &str) {
        let key = format!("{what} at {:.0}", at);
        let p = &self.players[i];
        let tail = p.story[p.story.len().saturating_sub(5)..].join("; ");
        let others: Vec<_> = (0..PLAYERS).filter(|n| *n != i).filter_map(|n| self.foot(n)).filter_map(|o| self.local(o.frame, o.pos)).filter(|o| o.distance(at) < 2.0).map(|o| format!("{o:.2}")).collect();
        self.faults.entry(key).or_insert((0, format!("{at:.2} {more}, others at {others:?} <- {tail}"))).0 += 1;
    }
    fn ask(&mut self, i: usize, a: Action) -> bool {
        self.seq += 1;
        let said = match &a {
            Action::Interact { point, .. } => point.clone(),
            a => format!("{a:?}"),
        };
        let r = self.game.request(account(i), TxId(self.seq), a);
        self.granted += u32::from(r.is_ok());
        let p = &mut self.players[i];
        p.asked = 0;
        p.story.push(format!("{} {said} {}", self.now, if r.is_ok() { "yes" } else { "no" }));
        r.is_ok()
    }
    fn restart(&mut self, i: usize) {
        let k = self.n(self.starts.len());
        let mut to = self.starts[k];
        if let FrameId::Beside(_) = to.frame {
            to = Pose { frame: self.pose.frame, pos: self.pose.pos + self.pose.rot * to.pos, rot: self.pose.rot * to.rot };
        }
        self.game.move_person(account(i), to);
        let moves_on = self.now + SECOND * (20 + self.n(50) as u32);
        let now = self.now;
        let p = &mut self.players[i];
        p.story = vec![format!("{now} put at {:?} {:.2}", to.frame, to.pos)];
        (p.was, p.asked, p.falling, p.jammed, p.struggles, p.moves_on, p.since) = (None, 0, 0, 0, None, moves_on, now);
        (p.low, p.high) = (DVec3::MAX, DVec3::MIN);
        // Half of those who start in a seat take it, to see where they get up.
        if self.n(2) == 0 {
            if let Some(f) = self.foot(i) {
                self.use_near(i, &f);
            }
        }
    }
    fn use_near(&mut self, i: usize, f: &FootState) {
        let Some(at) = self.local(f.frame, f.pos) else { return };
        let near: Vec<String> = self.uses.iter().filter(|(_, p, r)| p.distance(at) < r + 0.4).map(|u| u.0.clone()).collect();
        if !near.is_empty() {
            let point = near[self.n(near.len())].clone();
            self.ask(i, Action::Interact { target: self.target, point });
        }
    }
    fn decide(&mut self, i: usize) {
        let Some(f) = self.foot(i) else {
            // At the controls.
            if self.n(40) == 0 {
                self.ask(i, Action::LeaveSeat);
            }
            return;
        };
        if self.now >= self.players[i].moves_on && self.players[i].struggles.is_none() {
            return self.restart(i);
        }
        if f.stance == Stance::Seated {
            if self.n(30) == 0 {
                self.ask(i, Action::LeaveSeat);
            }
            return;
        }
        if self.now < self.players[i].until {
            return;
        }
        if let Some(k) = self.players[i].struggles {
            let ways = [Way::Walk, Way::Crouch, Way::Hop, Way::Leap];
            let p = &mut self.players[i];
            (p.way, p.turn, p.until) = (ways[k as usize % 4], 0.0, self.now + 40);
            p.head = f64::from(k / 4) * std::f64::consts::TAU / 12.0;
            p.struggles = Some(k + 1);
            return;
        }
        if self.n(3) == 0 {
            self.use_near(i, &f);
        }
        let way = [Way::Walk, Way::Run, Way::Run, Way::Crouch, Way::Hop, Way::Hop, Way::Leap, Way::Leap, Way::Stand][self.n(9)];
        let (head, turn, long) = (self.rng.unit() * std::f64::consts::TAU, (self.rng.unit() - 0.5) * 0.06, 15 + self.n(75) as u32);
        let round = self.n(2) == 0;
        let (now, at) = (self.now, self.local(f.frame, f.pos));
        let p = &mut self.players[i];
        (p.way, p.until) = (way, now + if way == Way::Stand { 20 } else { long });
        p.head = if round { head } else { p.head + 0.7 };
        p.turn = if round { 0.0 } else { turn };
        p.story.push(format!("{now} {way:?} {:.1} from {}", p.head, at.map_or(String::new(), |a| format!("{a:.1}"))));
    }
    fn control(&mut self, i: usize) -> Control {
        let Some(f) = self.foot(i) else { return Control::None };
        let p = &mut self.players[i];
        p.head += p.turn;
        let way = f.basis.inverse() * (DQuat::from_rotation_y(p.head) * DVec3::NEG_Z);
        let yaw = if p.way == Way::Stand { f.last_input_yaw } else { f.last_input_yaw + (-way.x).atan2(-way.z) - f.look_yaw };
        let t = self.now % 20;
        Control::Foot(FootInput {
            move_dir: if p.way == Way::Stand { DVec3::ZERO } else { DVec3::NEG_Z },
            yaw,
            pitch: f.last_input_pitch,
            run: matches!(p.way, Way::Run | Way::Leap),
            crouch: p.way == Way::Crouch,
            jump: p.way == Way::Hop && t < 12 || p.way == Way::Leap && t > 9,
            ..Default::default()
        })
    }
    fn step(&mut self) {
        self.now += 1;
        (0..PLAYERS).for_each(|i| self.decide(i));
        let held: HashMap<_, _> = (0..PLAYERS).map(|i| (account(i), self.control(i))).collect();
        self.game.step(|who, _| held.get(&who).cloned().unwrap_or(Control::None));
        for (who, m) in self.game.take_out() {
            if let (ToClient::Event(GameEvent::PointChanged { target, point, open }), Some((_, doors))) = (m, &mut self.ship) {
                if target == self.target && who == account(0) {
                    doors.set(&point, open > 0.5);
                }
            }
        }
        if let Some((c, doors)) = &mut self.ship {
            doors.step(c, TICK_DT, |_| false);
            if let Some(e) = self.game.sight().state(self.target) {
                self.pose = e.pose;
            }
        }
        (0..PLAYERS).for_each(|i| self.watch(i));
    }
    fn watch(&mut self, i: usize) {
        let Some(f) = self.foot(i) else {
            self.players[i].was = None;
            return;
        };
        if self.name.starts_with("flight") && f.frame != FrameId::Interior(self.target) {
            if let Some((_, from)) = self.players[i].was {
                self.fault(i, "OUT IN SPACE", from, &format!("now {:?} {:.2}, every way out is shut", f.frame, f.pos));
            }
            return self.restart(i);
        }
        let Some(at) = self.local(f.frame, f.pos) else { return };
        let up = self.local(f.frame, f.pos + f.up()).map_or(DVec3::Y, |u| u - at);
        let aboard = f.frame == FrameId::Interior(self.target);
        let was = self.players[i].was.replace((f.frame, at));
        self.players[i].asked += 1;
        if matches!(f.stance, Stance::Seated | Stance::Float) || f.climb.is_some() {
            let p = &mut self.players[i];
            (p.was, p.falling, p.jammed, p.since, p.struggles) = (None, 0, 0, self.now, None);
            (p.low, p.high) = (DVec3::MAX, DVec3::MIN);
            return;
        }
        // Out of the game's own ship there are no walls of hers to go by, only her hull.
        let here = aboard || self.ship.is_none();
        let waist = up * (f.height * 0.5);
        if let Some((frame, before)) = was.filter(|_| self.players[i].asked > 3) {
            let gone = before.distance(at);
            let hit = self.walls.between(before + waist, at + waist).map(|b| format!("the box at {:.2}, half {:.2}, from {before:.2}", b.at, b.half));
            // Whoever is wedged in a narrow gap is set free beside it, up to a metre off, and
            // whoever falls into Vantry's canyon is brought back up.
            // Corrin's hall turns, so whoever rides up to it goes round its hangar all the while.
            if here && frame == f.frame && (aboard || frame == self.pose.frame) && (1.4..40.0).contains(&(gone - f.vel.length() * TICK_DT)) {
                self.fault(i, "MOVED", at, &format!("{gone:.1} m in one tick, from {before:.2}"));
            } else if let Some(more) = hit.filter(|_| here && frame == f.frame && gone < 2.2) {
                self.fault(i, "THROUGH", at, &more);
            }
            if let (Some((c, doors)), true) = (&self.ship, frame != f.frame && (aboard || frame == FrameId::Interior(self.target))) {
                // The hole under a ramp can be as long as a hangar.
                let open = c.doors.iter().any(|d| d.is_outer() && doors.open(&d.name) > 0.0);
                // Some ladders are on the outside, and lead from one to the other.
                let rungs = c.ladders.iter().any(|l| l.foot.distance(at) < 2.0 || l.top.distance(at) < 2.0);
                // Whoever hops about under her stairs while a door is open may count as outside until they
                // land, also when it has shut meanwhile. That is no way in.
                let returns = aboard && c.room(before + DVec3::Y * 0.3).is_some();
                if !open && !rungs && !returns {
                    self.fault(i, if aboard { "IN THROUGH THE HULL" } else { "OUT THROUGH THE HULL" }, at, &format!("from {before:.2}, every door is shut"));
                }
            }
        }
        if here {
            let head = self.walls.inside(at + up * (f.height - 0.15));
            let more = head.or_else(|| self.walls.inside(at + waist)).map(|b| format!("the box at {:.2}, half {:.2}, {:?} {:.2} high", b.at, b.half, f.stance, f.height));
            self.players[i].jammed = if more.is_some() { self.players[i].jammed + 1 } else { 0 };
            if self.players[i].jammed == 20 {
                self.fault(i, "INSIDE", at, &more.unwrap());
            }
        }
        if f.grounded {
            (self.players[i].falling, self.players[i].edge) = (0, at);
            let c = at.floor();
            self.seen.insert((c.x as i64, c.y as i64, c.z as i64));
        } else {
            self.players[i].falling += 1;
            let edge = self.players[i].edge;
            // Whoever hangs in a gap is stuck, not falling. Vantry's canyon is a long way down.
            if self.players[i].falling > 12 * SECOND && at.y < edge.y - 3.0 {
                // Off the edge of a pad there is only space, which `rescue` sees to.
                if !here {
                    return self.restart(i);
                }
                self.fault(i, "FALLS", edge, &format!("now at {at:.1}"));
                return self.restart(i);
            }
        }
        let p = &mut self.players[i];
        (p.low, p.high) = (p.low.min(at), p.high.max(at));
        let spread = (p.high - p.low).with_y(0.0).length();
        match p.struggles {
            Some(k) if spread > 0.7 || k > 48 => {
                if spread <= 0.7 {
                    self.fault(i, "STUCK", at, &format!("{:?} {:.2} high, grounded {}", f.stance, f.height, f.grounded));
                    return self.restart(i);
                }
                p.struggles = None;
            }
            None if spread > 0.7 => (p.low, p.high, p.since) = (at, at, self.now),
            None if self.now - p.since > 8 * SECOND => {
                (p.struggles, p.until, p.low, p.high) = (Some(0), 0, at, at);
            }
            _ => {}
        }
    }
    fn run(mut self, secs: u32) -> (String, Vec<String>) {
        (0..secs * SECOND).for_each(|_| self.step());
        let faults = self.faults.into_iter().map(|(k, (n, more))| format!("{k}: {n} times, {more}")).collect();
        (format!("{} ({} cells, {} requests granted)", self.name, self.seen.len(), self.granted), faults)
    }
}

fn scramble(names: Vec<String>, seed: u64, secs: u32) -> BTreeMap<String, Vec<String>> {
    let (next, out) = (AtomicUsize::new(0), Mutex::new(BTreeMap::new()));
    std::thread::scope(|s| {
        for _ in 0..std::thread::available_parallelism().map_or(1, |n| n.get()).min(8) {
            s.spawn(|| while let Some(name) = names.get(next.fetch_add(1, Ordering::Relaxed)) {
                let (name, faults) = Den::new(name, seed).run(secs);
                println!("{name}: {} spots", faults.len());
                let mut kinds: BTreeMap<&str, Vec<&String>> = BTreeMap::new();
                faults.iter().for_each(|f| kinds.entry(f.split(" at ").next().unwrap()).or_default().push(f));
                for (kind, all) in kinds {
                    println!("  {kind} in {} spots", all.len());
                    all.iter().take(6).for_each(|f| println!("    {f}"));
                }
                out.lock().unwrap().insert(name, faults);
            });
        }
    });
    out.into_inner().unwrap()
}

#[test]
#[ignore = "by hand, prints what it finds"]
fn survey() {
    let get = |k: &str, d: u64| std::env::var(k).ok().and_then(|v| v.parse().ok()).unwrap_or(d);
    let wanted = std::env::var("SCRAMBLE").unwrap_or_default();
    let names = names().into_iter().filter(|n| wanted.split(',').any(|w| n.contains(w))).collect();
    scramble(names, get("SEED", 1), get("SECS", 120) as u32);
}

fn clean(wanted: impl Fn(&str) -> bool, secs: u32) {
    // Unoptimised, as in the quick checks: every fourth place, for a shorter time.
    let (every, secs) = if cfg!(debug_assertions) { (4, secs / 6) } else { (1, secs) };
    let found = scramble(names().into_iter().filter(|n| wanted(n)).step_by(every).collect(), 11, secs);
    assert!(found.len() > 5, "only {} places", found.len());
    let wrong: Vec<String> = found.into_iter().flat_map(|(name, f)| f.into_iter().map(move |f| format!("{name}: {f}"))).collect();
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

/// Nobody leaves a ship in flight with every way out shut, or gets stuck in her.
#[test]
fn nobody_falls_out_of_a_ship_in_flight() {
    clean(|n| n.starts_with("flight "), 120);
}

/// Letting go of a ladder half way up in flight drops you down the shaft, not out of the ship.
#[test]
#[cfg_attr(debug_assertions, ignore = "takes minutes unoptimised: the nightly release run does it")]
fn letting_go_of_a_ladder_in_flight_keeps_you_aboard() {
    let mut wrong = vec![];
    for name in names().iter().filter(|n| n.starts_with("flight ")) {
        let mut d = Den::new(name, 1);
        let c = d.ship.as_ref().unwrap().0;
        for l in c.ladders.iter().filter(|l| [l.foot, l.top].iter().all(|at| c.room(*at + DVec3::Y * 0.3).is_some())) {
            for part in [0.25, 0.5, 0.75] {
                let at = l.foot.lerp(l.top, part);
                d.game.move_person(account(0), Pose { frame: FrameId::Interior(d.target), pos: at, rot: DQuat::IDENTITY });
                (0..2 * SECOND).for_each(|_| d.game.step(|_, _| Control::None));
                let f = d.foot(0).unwrap();
                if f.frame != FrameId::Interior(d.target) {
                    wrong.push(format!("{name}: from {at:.1} on {} you end up {:?} {:.1}", l.name, f.frame, f.pos));
                }
            }
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

#[test]
fn nobody_gets_stuck_in_or_through_a_parked_ship() {
    clean(|n| n.starts_with("ship "), 120);
}

#[test]
fn nobody_gets_stuck_in_or_through_a_building() {
    clean(|n| !n.contains(' '), 60);
}

/// Six people in a car to the arrivals hall come out of the car at the other end, each where they stood. Back down
/// each comes out at the hangar their own ship is in. These lifts have no deck that moves: the server changes their
/// riders over (`tl_sim::ride`).
#[test]
fn every_lift_to_the_arrivals_hall_carries_six_there_and_each_to_their_own_hangar() {
    use tl_sim::ride::{cars, Car};
    let mut g = open(false);
    (0..PLAYERS).for_each(|i| { g.join(account(i), &format!("Bot {i}")).unwrap(); });
    g.step(|_, _| Control::None);
    let of = |halls: bool| cars().iter().filter(move |c| c.station == tl_world::body::CORRIN && c.pad.is_none() == halls);
    let bays: Vec<&Car> = (0..PLAYERS).map(|i| of(false).find(|c| c.pad == g.bay_of(account(i)).map(|b| b.1)).unwrap()).collect();
    let corner = |end: &Car, i: usize| end.floor.pos + end.floor.rot * DVec3::new((i % 3) as f64 * 0.7 - 0.7, 0.0, (i / 3) as f64 * 0.9 - 0.6);
    let mut tx = 77;
    let mut ride = |g: &mut Game<MemoryStorage>, from: &Car, by: usize| {
        (0..PLAYERS).for_each(|i| g.move_person(account(i), Pose { pos: corner(from, i), ..from.floor }));
        tx += 1;
        let target = g.building_at(from.built).unwrap();
        g.request(account(by), TxId(tx), Action::Interact { target, point: from.run.clone() }).unwrap();
        (0..14 * SECOND).for_each(|_| g.step(|_, _| Control::None));
        (0..PLAYERS).map(|i| match g.own_view(account(i)) { Some((_, Some(Own::Person { state, .. }))) => state, _ => panic!("seated") }).collect::<Vec<_>>()
    };
    for from in of(false) {
        let there = ride(&mut g, from, 0);
        let to = of(true).find(|c| c.holds(&there[0].pose())).unwrap_or_else(|| panic!("from {:?} to {:?}", from.pad, there[0].pos));
        for (i, f) in there.iter().enumerate() {
            assert!(f.pos.distance(corner(to, i)) < 0.1, "from {:?}: rider {i} is at {:?} {:.2}", from.pad, f.frame, f.pos);
        }
    }
    for (n, from) in of(true).enumerate() {
        for (i, f) in ride(&mut g, from, n).iter().enumerate() {
            assert!(f.pos.distance(corner(bays[i], i)) < 0.1, "car {}: rider {i} is at {:?} {:.2}", n + 1, f.frame, f.pos);
        }
    }
}

/// Two who stand close behind a lift's door do not keep it from leaving. It does not shut on someone in the doorway.
#[test]
fn riders_close_behind_the_door_do_not_keep_a_lift_waiting() {
    let mut g = open(false);
    (0..2).for_each(|i| { g.join(account(i), &format!("Bot {i}")).unwrap(); });
    g.step(|_, _| Control::None);
    let from = tl_sim::ride::cars().iter().find(|c| c.station == tl_world::body::CORRIN && c.pad.is_none()).unwrap();
    let target = g.building_at(from.built).unwrap();
    for (n, (z, leaves)) in [(1.265, false), (1.265 - 0.35, true)].into_iter().enumerate() { // the leaves slide 1.265 m from the middle of the car
        let spot = |x: f64, z: f64| Pose { pos: from.floor.pos + from.floor.rot * DVec3::new(x, 0.0, z), ..from.floor };
        let (at, beside) = (spot(-0.35, z), spot(0.35, 1.265 - 0.35));
        let ask = |g: &mut Game<MemoryStorage>, k: u128, point: &str| {
            g.move_person(account(0), from.floor);
            g.request(account(0), TxId(900 + 10 * n as u128 + k), Action::Interact { target, point: point.into() }).unwrap();
        };
        if n == 0 {
            ask(&mut g, 0, &from.door);
            (0..3 * SECOND).for_each(|_| g.step(|_, _| Control::None));
        }
        ask(&mut g, 1, &from.run);
        g.move_person(account(0), at);
        g.move_person(account(1), beside);
        (0..25 * SECOND).for_each(|_| g.step(|_, _| Control::None));
        for (who, at) in [(0, at), (1, beside)] {
            let Some((_, Some(Own::Person { state, .. }))) = g.own_view(account(who)) else { panic!("seated") };
            assert_eq!(state.pos.distance(at.pos) > 20.0, leaves, "rider {who}, the first {z} m from the middle of the car, is {:.2?} from there", state.pos - at.pos);
        }
    }
}

/// Six riders in different corners go to the far end of every other lift and back, and stay on it.
#[test]
#[cfg_attr(debug_assertions, ignore = "takes minutes unoptimised: the nightly release run does it")]
fn every_lift_carries_its_riders_there_and_back() {
    drop(open(false));
    let mut wrong = vec![];
    let mut done = HashSet::new();
    for b in scene().iter().filter(|b| done.insert(b.name.to_string())) {
        for lift in b.place.points.iter().filter(|p| p.kind == "lift" && !p.name.starts_with("ride_")) {
            let mut g = open(false);
            (0..PLAYERS).for_each(|i| { g.join(account(i), &format!("Bot {i}")).unwrap(); });
            g.step(|_, _| Control::None);
            let target = g.building_named(b.name).unwrap();
            let floor = lift.origin.y;
            let own: Vec<_> = b.place.colliders.iter().filter(|c| c.point.as_deref() == Some(&lift.name)).collect();
            let free = |at: DVec3| b.place.colliders.iter().all(|c| [0.4, 0.9, 1.6].into_iter().all(|h| !matches!(c.nearest(at + DVec3::Y * h), Nearest::Outside(p) if p.distance(at + DVec3::Y * h) < 0.35) && !matches!(c.nearest(at + DVec3::Y * h), Nearest::Inside { .. })));
            let deck = |x, z| own.iter().filter_map(|c| c.top(x, z)).map(|y| y - floor).filter(|y| *y < 0.3).max_by(f64::total_cmp);
            // Well on it, not half over its edge.
            let spots: Vec<_> = (0..49).filter_map(|k| {
                let at = lift.origin + DVec3::new(f64::from(k % 7 - 3) * 0.4, 0.0, f64::from(k / 7 - 3) * 0.4);
                let whole = [DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z].iter().all(|d| deck(at.x + d.x * 0.35, at.z + d.z * 0.35).is_some());
                deck(at.x, at.z).filter(|_| whole).map(|y| at + DVec3::Y * (y + 0.05)).filter(|at| free(*at))
            }).collect();
            // Whoever stands nearest its controls works it.
            let near = spots.iter().copied().min_by(|p, q| p.distance(lift.at).total_cmp(&q.distance(lift.at)));
            let name = format!("{} {}", b.name, lift.name);
            if spots.is_empty() {
                wrong.push(format!("{name}: nowhere to stand"));
                continue;
            }
            let from: Vec<_> = near.into_iter().chain((0..PLAYERS - 1).map(|i| spots[i * (spots.len() - 1) / (PLAYERS - 2)])).collect();
            (0..PLAYERS).for_each(|i| g.move_person(account(i), b.out(from[i], DQuat::IDENTITY)));
            for (go, end) in [("there", lift.travel), ("back", DVec3::ZERO)] {
                (0..SECOND).for_each(|_| g.step(|_, _| Control::None));
                if let Err(e) = g.request(account(0), TxId(end.y.to_bits() as u128 + 9), Action::Interact { target, point: lift.name.clone() }) {
                    wrong.push(format!("{name} {go}: {e:?}"));
                }
                (0..(lift.seconds as u32 + 5) * SECOND).for_each(|_| g.step(|_, _| Control::None));
                for (i, from) in from.iter().enumerate() {
                    let Some((_, Some(Own::Person { state, .. }))) = g.own_view(account(i)) else { panic!("seated") };
                    let at = b.pose.rot.inverse() * (state.pos - b.pose.pos);
                    if (at.y - floor - end.y).abs() > 0.3 {
                        wrong.push(format!("{name} {go}: a rider from {:.1} is at {at:.2}, not at height {:.1}", from, floor + end.y));
                    }
                }
            }
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

/// Six people in and out of the lifts between their hangars and the arrivals hall, leaning in the
/// doors, hopping and pressing everything while it goes. Nobody may end up in a wall, under the floor or left
/// in a shut car.
#[test]
fn nobody_comes_to_harm_in_the_lift_to_the_arrivals_hall() {
    use tl_sim::ride::{cars, Car};
    drop(open(false));
    // Those of the hall, then those of the six hangars in use.
    let here = || cars().iter().filter(|c| c.station == tl_world::body::CORRIN);
    let halls: Vec<&Car> = here().filter(|c| c.pad.is_none()).collect();
    let ends: Vec<&Car> = halls.iter().copied().chain(here().filter(|c| c.pad.is_some()).take(PLAYERS)).collect();
    let walls: Vec<_> = ends.iter().map(|e| Walls::new(scene()[e.built].place.colliders.iter().filter(|c| c.point.is_none()).cloned().collect())).collect();
    let nearest = |f: &FootState| (0..ends.len()).filter(|e| ends[*e].floor.frame == f.frame).min_by(|a, b| ends[*a].floor.pos.distance(f.pos).total_cmp(&ends[*b].floor.pos.distance(f.pos)));
    let (next, rides, wrong) = (AtomicUsize::new(0), AtomicUsize::new(0), Mutex::new(vec![]));
    let seeds = if cfg!(debug_assertions) { 2 } else { 12 };
    let one = |seed: u64| {
        let (mut g, mut rng) = (open(false), Rng(seed));
        (0..PLAYERS).for_each(|i| { g.join(account(i), &format!("Bot {i}")).unwrap(); });
        g.step(|_, _| Control::None);
        g.take_out();
        let ids: Vec<EntityId> = ends.iter().map(|e| g.building_at(e.built).unwrap()).collect();
        // Every other one begins in the hall, the rest at their own hangar.
        let from = |i: usize| if i.is_multiple_of(2) { 0 } else { halls.len() + i };
        let spot = |e: &Car, at: DVec3| Pose { pos: e.floor.pos + e.floor.rot * at, ..e.floor };
        (0..PLAYERS).for_each(|i| g.move_person(account(i), spot(ends[from(i)], DVec3::new(f64::from(i as u32 % 3) * 0.6 - 0.6, 0.05, 2.2 + f64::from(i as u32 / 2)))));
        let foot = |g: &Game<MemoryStorage>, i: usize| match g.own_view(account(i)).unwrap().1 {
            Some(Own::Person { state, .. }) => state,
            _ => panic!("nobody sits here"),
        };
        let (mut goal, mut jump, mut inside, mut trips, mut seq) = ([DVec3::ZERO; PLAYERS], [false; PLAYERS], [0; PLAYERS], 0, 100u128);
        let mut was: [usize; PLAYERS] = std::array::from_fn(from);
        for t in 0..SECOND * 400 {
            let calm = t > SECOND * 360;
            let mut held = HashMap::new();
            for i in 0..PLAYERS {
                let f = foot(&g, i);
                let Some(e) = nearest(&f) else { wrong.lock().unwrap().push(format!("seed {seed}, {t}: player {i} in {:?} {:.1}", f.frame, f.pos)); return 0 };
                let b = &scene()[ends[e].built];
                let at = b.pose.rot.inverse() * (f.pos - b.pose.pos);
                let car = ends[e].floor.rot.inverse() * (f.pos - ends[e].floor.pos);
                trips += u32::from(ends[e].floor.frame != ends[was[i]].floor.frame);
                was[i] = e;
                let up = b.pose.rot.inverse() * f.up();
                let hit = walls[e].inside(at + up * 0.9).or_else(|| walls[e].inside(at + up * (f.height - 0.15)));
                inside[i] = if hit.is_some() { inside[i] + 1 } else { 0 };
                if inside[i] == 20 || car.y < -1.0 || car.length() > 60.0 {
                    wrong.lock().unwrap().push(format!("seed {seed}, {t}: player {i} at end {e}, {car:.2} in the car's axes, in {:?}", hit.map(|h| h.at)));
                    return trips;
                }
                if rng.unit() < 0.02 {
                    // Mostly the car and its doorway, sometimes the floor in front.
                    goal[i] = DVec3::new(rng.unit() * 2.4 - 1.2, 0.0, if rng.unit() < 0.7 { rng.unit() * 2.6 - 1.3 } else { 1.3 + rng.unit() * 3.0 });
                    jump[i] = rng.unit() < 0.3;
                }
                if rng.unit() < 0.01 && !calm {
                    seq += 1;
                    let point = if rng.unit() < 0.6 { ends[e].run.clone() } else { ends[e].door.clone() };
                    let _ = g.request(account(i), TxId(seq), Action::Interact { target: ids[e], point });
                }
                let way = f.basis.inverse() * (ends[e].floor.rot * (goal[i] - car)).with_y(0.0);
                let way = DQuat::from_rotation_y(-f.look_yaw) * way;
                let input = FootInput { move_dir: if calm { DVec3::ZERO } else { way.clamp_length_max(1.0) }, run: rng.unit() < 0.2, jump: jump[i] && !calm && t % 30 < 10, yaw: f.last_input_yaw, pitch: f.last_input_pitch, ..Default::default() };
                held.insert(account(i), Control::Foot(input));
            }
            g.step(|who, _| held.get(&who).cloned().unwrap_or(Control::None));
            g.take_out();
        }
        // Everything has come to rest: whoever is in a car can have its door open.
        for i in 0..PLAYERS {
            let f = foot(&g, i);
            let Some(e) = ends.iter().position(|e| e.holds(&f.pose())) else { continue };
            seq += 1;
            if let Err(why) = g.request(account(i), TxId(seq), Action::Interact { target: ids[e], point: ends[e].door.clone() }) {
                wrong.lock().unwrap().push(format!("seed {seed}: player {i} cannot open the door at end {e}: {why:?}"));
            }
        }
        trips
    };
    std::thread::scope(|s| {
        for _ in 0..4 {
            s.spawn(|| loop {
                let seed = next.fetch_add(1, Ordering::Relaxed) as u64;
                if seed >= seeds {
                    break;
                }
                rides.fetch_add(one(seed + 1) as usize, Ordering::Relaxed);
            });
        }
    });
    let wrong = wrong.into_inner().unwrap();
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
    let rides = rides.into_inner();
    assert!(rides > seeds as usize * 3, "only {rides} rides");
    println!("{rides} rides");
}
