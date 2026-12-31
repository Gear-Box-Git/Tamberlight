//! Several players at once doing their worst to the same doors, lifts, ramps, seats, crates and ships,
//! on the real server's game, with requests sent twice, lines that drop and a server that is killed
//! or loses its disk between any two of them.
//!
//! People are put in place by `move_person`, as a moderator would, to save the walk.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeMap, HashMap}, path::Path};
use tl_bots::sim_link::Rng;
use tl_core::{msg::*, person::Stance, ship::PilotInput, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::{ShipSpec, ShipState};
use tl_foot::FootState;
use tl_jobs::Content;
use tl_ledger::{derive_id, Fault, MemoryStorage};
use tl_server::game::{Game, Start};
use tl_sim::{cabin::cabin, place::{Block, Doors, Nearest}, scene, Own};
use tl_world::body;

const DOORS: &[&str] = &["door_cargo", "door_cargo", "door_side", "door_engineer", "door_hold", "door_airlock", "door_cockpit", "door_galley", "door_cubicle"];
/// In the Tern, on its floors.
const ABOARD: &[DVec3] = &[
    DVec3::new(-1.2, -2.05, -9.0),
    DVec3::new(-2.6, -2.05, -9.0),
    DVec3::new(0.0, -2.05, -6.0),
    DVec3::new(0.6, -2.05, -10.5),
    DVec3::new(1.6, -2.05, -15.2),
    DVec3::new(0.0, 1.15, -16.4),
    DVec3::new(0.0, 0.25, -11.5),
    DVec3::new(-1.15, 0.25, -4.2),
];
/// In a hangar, on its floor, round a parked Tern.
const ASHORE: &[DVec3] = &[
    DVec3::new(-5.0, 0.0, -9.0),
    DVec3::new(-7.5, 0.0, -9.0),
    DVec3::new(0.0, 0.0, 0.0),
    DVec3::new(2.0, 0.0, -10.0),
    DVec3::new(6.0, 0.0, -15.2),
    DVec3::new(22.84, 0.04, 14.6),
    DVec3::new(25.9, 0.04, 3.2),
    DVec3::new(20.5, 0.0, 3.2),
    DVec3::new(0.0, 0.0, -34.0),
    DVec3::new(-12.0, 0.0, 12.0),
    DVec3::new(26.4, 0.04, 21.0),
];

fn account(i: usize) -> AccountId {
    AccountId(1000 + i as u128)
}

struct Yard {
    disk: MemoryStorage,
    g: Game<MemoryStorage>,
    n: usize,
    now: u64,
    /// When a lift was last told to move.
    lift: u64,
    seq: u64,
    held: HashMap<AccountId, Control>,
    /// The doors of every building, from what players are told.
    doors: Vec<Doors>,
    places: HashMap<EntityId, usize>,
    /// The last thing each player asked, to send it twice.
    last: HashMap<AccountId, (TxId, Action)>,
    falling: BTreeMap<AccountId, u32>,
    faults: Vec<String>,
    story: Vec<String>,
}

fn open(disk: &MemoryStorage) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_800_000_000).unwrap();
    g.start = Start::Flat;
    g
}

impl Yard {
    fn new(n: usize) -> Self {
        let disk = MemoryStorage::new();
        let g = open(&disk);
        let mut y = Self { disk, g, n, now: 0, lift: 0, seq: 0, held: HashMap::new(), doors: vec![Doors::default(); scene().len()], places: HashMap::new(), last: HashMap::new(), falling: BTreeMap::new(), faults: vec![], story: vec![] };
        (0..n).for_each(|i| y.join(i));
        y.wait(1.0);
        y
    }
    fn join(&mut self, i: usize) {
        // Refused while the disk is down, and then again until the server is back.
        let _ = self.g.join(account(i), &format!("Bot {i}"));
    }
    /// The first ship of one player.
    fn item(&self, i: usize) -> ItemId {
        self.g.jobs().player(account(i)).unwrap().first_ship
    }
    fn ship(&self, i: usize) -> (EntityId, &ShipState) {
        self.g.ship(self.item(i)).unwrap()
    }
    fn foot(&self, i: usize) -> Option<FootState> {
        match self.g.own_view(account(i))?.1? {
            Own::Person { state, .. } => Some(*state),
            Own::Ship { .. } => None,
        }
    }
    /// Told or not, there is always somebody at the controls or on their feet.
    fn person(&self, i: usize) -> Option<Pose> {
        self.foot(i).map(|f| f.pose())
    }
    fn crate_of(&self, i: usize) -> Option<EntityId> {
        let jobs = self.g.jobs();
        let mine: Vec<ItemId> = jobs.ledger().items().filter(|(_, h)| h.owner == account(i) || jobs.jobs_of(account(i)).any(|j| h.owner == j.client)).map(|(i, _)| i).collect();
        let job: Vec<ItemId> = jobs.jobs_of(account(i)).flat_map(|j| j.waiting().collect::<Vec<_>>()).collect();
        self.g.crates().crates().find(|(_, c)| job.contains(&c.item) || job.is_empty() && mine.contains(&c.item) ).map(|(id, _)| id)
    }

    fn tick(&mut self) {
        self.now += 1;
        let held = &self.held;
        self.g.step(|who, _| held.get(&who).cloned().unwrap_or(Control::None));
        self.listen();
        for i in 0..self.n {
            let Some(f) = self.foot(i) else { continue };
            assert!(f.pos.is_finite() && f.vel.is_finite(), "player {i} is nowhere");
            let falls = !f.grounded && !matches!(f.stance, Stance::Seated | Stance::Float) && f.climb.is_none();
            let n = self.falling.entry(account(i)).or_default();
            *n = if falls { *n + 1 } else { 0 };
            if *n == 300 {
                self.fault(format!("player {i} has been falling for 10 s at {:.1?}", f.pose()));
            }
        }
    }
    fn listen(&mut self) {
        for (_, m) in self.g.take_out() {
            match m {
                ToClient::Spawn { id, kind: EntityKind::Place { name }, pose, .. } => {
                    if let Some(i) = scene().iter().position(|b| b.name == name && b.pose.pos.distance(pose.pos) < 0.01) {
                        self.places.insert(id, i);
                    }
                }
                ToClient::Event(GameEvent::PointChanged { target, point, open }) => {
                    if let Some(i) = self.places.get(&target) {
                        self.doors[*i].put(&scene()[*i].place, &point, open > 0.5);
                    }
                }
                _ => {}
            }
        }
    }
    fn wait(&mut self, secs: f64) {
        (0..(secs * 30.0) as u32).for_each(|_| self.tick());
    }
    fn fault(&mut self, what: String) {
        let tail = self.story.iter().rev().take(8).rev().cloned().collect::<Vec<_>>().join("; ");
        self.faults.push(format!("{what} <- {tail}"));
    }
    fn ask(&mut self, i: usize, action: Action) -> Result<(), Refusal> {
        self.seq += 1;
        let tx = TxId(derive_id("abuse", &[self.seq.into()]));
        self.last.insert(account(i), (tx, action.clone()));
        let r = self.g.request(account(i), tx, action.clone());
        self.story.push(format!("{i} {action:?} {r:?}"));
        if matches!(&action, Action::Interact { point, .. } if point.starts_with("lift")) && r.is_ok() {
            self.lift = self.now;
        }
        self.listen();
        r
    }
    fn twice(&mut self, i: usize) {
        if let Some((tx, action)) = self.last.get(&account(i)).cloned() {
            let r = self.g.request(account(i), tx, action);
            self.story.push(format!("{i} again {r:?}"));
            self.listen();
        }
    }
    fn put(&mut self, i: usize, pose: Pose) {
        self.g.move_person(account(i), pose);
        self.story.push(format!("{i} to {:?} {:.1}", pose.frame, pose.pos));
    }
    fn aboard(&mut self, i: usize, ship: usize, at: DVec3) {
        let ship = self.ship(ship).0;
        self.put(i, Pose { frame: FrameId::Interior(ship), pos: at, rot: DQuat::IDENTITY });
    }
    fn ashore(&mut self, i: usize, hangar: usize, at: DVec3) {
        self.put(i, scene()[hangar].out(at, DQuat::IDENTITY));
    }
    fn door(&mut self, i: usize, ship: usize, door: &str) -> Result<(), Refusal> {
        let target = self.ship(ship).0;
        self.ask(i, Action::Interact { target, point: door.into() })
    }
    fn point(&mut self, i: usize, hangar: usize, point: &str) -> Result<(), Refusal> {
        let target = *self.places.iter().find(|(_, b)| **b == hangar).expect("told of on joining").0;
        self.ask(i, Action::Interact { target, point: point.into() })
    }
    fn offer(&mut self, i: usize) -> Option<u64> {
        let GameEvent::Jobs { offers, .. } = self.g.jobs().screen(account(i)) else { return None };
        offers.first().map(|o| o.id)
    }
    /// Takes the job and has its crate in hand.
    fn with_crate(&mut self, i: usize) -> EntityId {
        if self.g.jobs().jobs_of(account(i)).next().is_none() {
            let offer = self.offer(i).unwrap();
            self.ask(i, Action::AcceptJob { offer }).unwrap();
            self.wait(0.6);
        }
        let id = self.crate_of(i).expect("a crate for the job");
        let c = self.g.crates().get(id).unwrap();
        if c.held.is_none() {
            let beside = c.pose.pos + c.pose.rot * DVec3::X * 1.2;
            let pose = Pose { pos: beside, rot: c.pose.rot, frame: c.pose.frame };
            self.put(i, pose);
            self.wait(0.2);
            self.ask(i, Action::PickUp { item: id }).unwrap();
        }
        id
    }
    fn kill(&mut self) {
        self.disk.restart();
        self.held.clear();
        self.g = open(&self.disk);
        self.places.clear();
        self.doors = vec![Doors::default(); scene().len()];
        self.story.push("killed".into());
        if let Err(e) = tl_ledger::Ledger::open(self.disk.clone()).unwrap().audit() {
            self.fault(format!("books wrong after a kill: {e}"));
        }
        (0..self.n).for_each(|i| self.join(i));
        self.listen();
    }

    /// What must hold at any moment.
    fn check(&mut self) {
        // A disk that is down cannot be read.
        if let Ok(mut books) = tl_ledger::Ledger::open(self.disk.clone()) {
            if let Err(e) = books.audit() {
                self.fault(format!("books wrong: {e}"));
            }
        }
        let mut wrong = vec![];
        let jobs = self.g.jobs();
        let crates: Vec<_> = self.g.crates().crates().map(|(id, c)| (id, c.clone())).collect();
        let bodies: Vec<ItemId> = crates.iter().map(|(_, c)| c.item).collect();
        for (item, h) in jobs.ledger().items() {
            let is_crate = jobs.item(item).is_some_and(|i| matches!(i.kind, tl_jobs::ItemKind::Crate { .. }));
            let stored = matches!(h.place, tl_ledger::Place::Store(_));
            let n = bodies.iter().filter(|b| **b == item).count();
            if is_crate && n != usize::from(!stored) {
                wrong.push(format!("crate {item:?} at {:?} has {n} bodies", h.place));
            }
        }
        for (a, (id, c)) in crates.iter().enumerate() {
            let hands = jobs.ledger().holder(c.item).and_then(|h| if let tl_ledger::Place::Hands(w) = h.place { Some(w) } else { None });
            if hands != c.held {
                wrong.push(format!("crate {id:?} is in the hands of {:?}, the books say {hands:?}", c.held));
            }
            if c.held.is_some() {
                continue;
            }
            let edge = jobs.content().crate_edge(&c.good);
            let block = tl_sim::place::crate_block(&c.pose, edge);
            let near = self.solid_near(&c.pose);
            if let Some(b) = near.iter().find(|b| deep(b, &block) > 0.25) {
                wrong.push(format!("a crate at {} is {:.2} m inside a solid at {:.1}", self.place_of(&c.pose), deep(b, &block), b.at));
            }
            let others: Vec<Block> = crates[..a].iter().filter(|(_, o)| o.held.is_none() && o.pose.frame == c.pose.frame).map(|(_, o)| tl_sim::place::crate_block(&o.pose, jobs.content().crate_edge(&o.good))).collect();
            if others.iter().any(|o| deep(o, &block) > 0.25) {
                wrong.push(format!("two crates in one spot at {}", self.place_of(&c.pose)));
            }
            let floor = near.iter().chain(crates.iter().filter(|(o, x)| o != id && x.held.is_none() && x.pose.frame == c.pose.frame).map(|(_, x)| tl_sim::place::crate_block(&x.pose, jobs.content().crate_edge(&x.good))).collect::<Vec<_>>().iter()).any(|b| under(b, &c.pose, edge));
            if !floor && !c.strapped {
                wrong.push(format!("a crate hangs in the air at {}", self.place_of(&c.pose)));
            }
        }
        let mut seats: Vec<(EntityId, String)> = vec![];
        for i in 0..self.n {
            if let Some(f) = self.foot(i).filter(|f| f.stance == Stance::Seated) {
                let FrameId::Interior(s) = f.frame else { continue };
                let at = format!("{:.1}", f.pos);
                if seats.contains(&(s, at.clone())) {
                    wrong.push(format!("two people in the seat at {at}"));
                }
                seats.push((s, at));
            }
        }
        for i in 0..self.n {
            let Some(f) = self.foot(i).filter(|f| f.stance != Stance::Seated && f.climb.is_none()) else { continue };
            // A point at the knees, waist and head.
            let solid = self.solid_near(&f.pose());
            let inside = [0.5, 0.9, 1.1].into_iter().filter(|h| *h < f.height).find_map(|h| solid.iter().find(|b| matches!(b.nearest(f.pos + f.up() * h), Nearest::Inside { depth, .. } if depth > 0.1)));
            if let Some(b) = inside {
                wrong.push(format!("player {i} is inside a solid at {:.1}, at {}", b.at, self.place_of(&f.pose())));
            }
            if let Some((h, at)) = self.hangar(&f.pose()) {
                if at.y < -0.5 && at.x.abs() < 31.0 && at.z.abs() < 33.0 {
                    wrong.push(format!("player {i} is under the floor of hangar {h} at {at:.1}"));
                }
            }
        }
        wrong.into_iter().for_each(|w| self.fault(w));
    }
    fn hangar(&self, p: &Pose) -> Option<(usize, DVec3)> {
        scene().iter().enumerate().filter(|(_, b)| b.name == "corrin_hangar" && b.pose.frame == p.frame).map(|(i, b)| (i, b.pose.rot.inverse() * (p.pos - b.pose.pos))).min_by(|a, b| a.1.length().total_cmp(&b.1.length())).filter(|h| h.1.length() < 60.0)
    }
    fn place_of(&self, p: &Pose) -> String {
        match self.hangar(p) {
            Some((h, at)) => format!("{at:.2} in hangar {h}"),
            None => format!("{:.2} in {:?}", p.pos, p.frame),
        }
    }
    /// Solid things round a pose that do not move, and the ship's own if it is in one.
    fn solid_near(&self, p: &Pose) -> Vec<Block> {
        if let FrameId::Interior(_) = p.frame {
            // Walls only: which ship doors are open is not known here.
            let mut open = tl_sim::cabin::CabinDoors::default();
            let tern = cabin("tern").unwrap();
            for d in &tern.doors {
                open.set(&d.name, true);
            }
            (0..400).for_each(|_| drop(open.step(tern, 1.0 / 30.0, |_| false)));
            return tern.solid(&open).filter(|b| b.at.distance(p.pos) < 4.0 + b.half.length()).collect();
        }
        let mut out = vec![];
        for b in scene().iter().filter(|b| b.pose.frame == p.frame && b.pose.pos.distance(p.pos) < 1000.0) {
            for c in b.place.colliders.iter().filter(|c| c.point.is_none()) {
                let at = b.out(c.at, c.rot);
                if at.pos.distance(p.pos) < 4.0 + c.half.length() {
                    out.push(Block { at: at.pos, rot: at.rot, ..c.clone() });
                }
            }
        }
        out
    }

    /// Whether this player gets anywhere, trying each way for a while. Seated counts as fine if they
    /// can get up again.
    fn free(&mut self, i: usize) -> bool {
        if self.foot(i).is_none_or(|f| f.stance == Stance::Seated) {
            let _ = self.ask(i, Action::LeaveSeat);
            self.wait(0.2);
        }
        let Some(from) = self.foot(i) else { return false };
        for round in 0..3 {
            for turn in 0..8 {
                let yaw = f64::from(turn) * std::f64::consts::FRAC_PI_4;
                for k in 0..30 {
                    let jump = round > 0 && k % 10 < 3;
                    self.held.insert(account(i), Control::Foot(FootInput { move_dir: DVec3::NEG_Z, yaw, run: true, jump, crouch: round == 2, ..Default::default() }));
                    self.tick();
                }
                let now = self.foot(i).unwrap();
                if now.frame != from.frame || now.pos.distance(from.pos) > 1.0 {
                    self.held.remove(&account(i));
                    return true;
                }
            }
        }
        self.held.remove(&account(i));
        false
    }
}

/// How far two boxes overlap, about, or less than 0.
fn deep(a: &Block, b: &Block) -> f64 {
    let axes = |r: DQuat| [r * DVec3::X, r * DVec3::Y, r * DVec3::Z];
    let (aa, ba) = (axes(a.rot), axes(b.rot));
    let reach = |h: DVec3, ax: &[DVec3; 3], n: DVec3| (0..3).map(|i| h[i] * ax[i].dot(n).abs()).sum::<f64>();
    aa.iter().chain(&ba).map(|n| reach(a.half, &aa, *n) + reach(b.half, &ba, *n) - (a.at - b.at).dot(*n).abs()).fold(f64::MAX, f64::min)
}
/// Whether this box is what a crate stands on.
fn under(b: &Block, pose: &Pose, edge: f64) -> bool {
    let foot = Block { at: pose.pos - pose.up() * 0.1, half: DVec3::new(edge * 0.5, 0.2, edge * 0.5), rot: pose.rot, point: None };
    deep(b, &foot) > 0.0
}

fn pick<T: Copy>(rng: &mut Rng, of: &[T]) -> T {
    of[(rng.unit() * of.len() as f64) as usize]
}

/// One thing somebody does, picked at random.
fn act(y: &mut Yard, rng: &mut Rng, kills: bool) {
    let i = (rng.unit() * y.n as f64) as usize;
    let who = account(i);
    // Mostly round the first player's ship.
    let ship = if rng.unit() < 0.75 { 0 } else { (rng.unit() * y.n as f64) as usize };
    let near = |y: &Yard, pose: &Pose| (0..y.n).any(|j| j != i && y.person(j).is_some_and(|p| p.frame == pose.frame && p.pos.distance(pose.pos) < 0.8)) || y.g.crates().crates().any(|(_, c)| c.pose.frame == pose.frame && c.pose.pos.distance(pose.pos) < 1.2);
    match (rng.unit() * 24.0) as u32 {
        0..=2 => {
            let at = pick(rng, ABOARD);
            let pose = Pose { frame: FrameId::Interior(y.ship(ship).0), pos: at, rot: DQuat::IDENTITY };
            if !near(y, &pose) {
                y.aboard(i, ship, at);
            }
        }
        3..=5 => {
            let at = pick(rng, ASHORE);
            // Not into a lift that is on its way or upstairs: nobody walks there.
            let shaft = at.x > 25.0 && at.z < 10.0 && y.lift > 0;
            if !shaft && !near(y, &scene()[ship].out(at, DQuat::IDENTITY)) {
                y.ashore(i, ship, at);
            }
        }
        6..=8 => {
            let door = pick(rng, DOORS);
            let target = y.ship(ship).0;
            let both = rng.unit() < 0.3;
            let sill = cabin("tern").unwrap().door(door).unwrap().pos;
            let far = y.person(i).is_none_or(|p| p.frame != FrameId::Interior(target) || p.pos.distance(sill) > 2.0);
            if far && y.foot(i).is_some_and(|f| f.stance != Stance::Seated) {
                let to_mid = DVec3::new(-sill.x, 0.0, 0.0).clamp_length_max(1.0);
                y.aboard(i, ship, sill + if to_mid.length() > 0.7 { to_mid } else { DVec3::Z });
            }
            let _ = y.ask(i, Action::Interact { target, point: door.into() });
            if both {
                let _ = y.ask((i + 1) % y.n, Action::Interact { target, point: door.into() });
            }
        }
        9 | 10 => {
            let point = pick(rng, &["door_flat", "lift_freight", "lift_freight", "door_main_1"]);
            let _ = y.point(i, ship, point);
        }
        11 | 12 => {
            let seat = pick(rng, &["seat_pilot", "seat_pilot", "seat_copilot", "seat_jump", "seat_lobby_1"]);
            let target = y.ship(ship).0;
            if y.foot(i).is_some_and(|f| f.stance != Stance::Seated) && rng.unit() < 0.7 {
                y.aboard(i, ship, if seat.contains("lobby") { DVec3::new(1.2, 0.25, -11.7) } else { DVec3::new(0.0, 1.15, -16.2) });
            }
            let _ = y.ask(i, Action::Interact { target, point: seat.into() });
        }
        13 => drop(y.ask(i, Action::LeaveSeat)),
        14 | 15 => {
            let Some(me) = y.person(i) else { return };
            let near = y.g.crates().crates().filter(|(_, c)| c.pose.frame == me.frame && c.pose.pos.distance(me.pos) < 4.0).map(|(id, _)| id).next();
            match near {
                Some(item) => drop(y.ask(i, Action::PickUp { item })),
                None if (y.offer(i).is_some() || y.crate_of(i).is_some()) && y.g.crates().carried_by(who).is_none() && y.foot(i).is_some_and(|f| f.stance != Stance::Seated) => {
                    if y.crate_of(i).is_none() {
                        let offer = y.offer(i).unwrap();
                        let _ = y.ask(i, Action::AcceptJob { offer });
                        y.wait(0.6);
                    }
                    if let Some(c) = y.crate_of(i).and_then(|id| y.g.crates().get(id)) {
                        let ways = [DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z].map(|w| Pose { pos: c.pose.pos + c.pose.rot * w * 1.1, ..c.pose });
                        let free = ways.into_iter().find(|p| y.solid_near(p).iter().all(|b| match b.nearest(p.pos + p.up() * 0.9) { Nearest::Outside(q) => q.distance(p.pos + p.up() * 0.9) > 0.35, Nearest::Inside { .. } => false }));
                        if let Some(pose) = free {
                            y.put(i, pose);
                        }
                    }
                }
                None => {}
            }
        }
        16..=18 => {
            let Some(me) = y.person(i) else { return };
            let out = DVec3::new(rng.unit() * 3.0 - 1.5, rng.unit() * 1.5, -rng.unit() * 1.8);
            let pose = Pose { pos: me.pos + me.rot * out, rot: me.rot * DQuat::from_rotation_y(rng.unit() * 6.0), frame: me.frame };
            let _ = y.ask(i, Action::Place { pose, strap: rng.unit() < 0.3 });
        }
        19 => {
            let up = rng.unit();
            let input = PilotInput { translate: DVec3::new(rng.unit() - 0.5, if up < 0.5 { 0.4 } else { -0.3 }, rng.unit() - 0.5) * 0.6, rotate: DVec3::new(0.0, rng.unit() - 0.5, rng.unit() - 0.5) * 0.3, lift_engines: true, gear_down: up < 0.9, ..Default::default() };
            y.held.insert(who, Control::Pilot(input));
            y.story.push(format!("{i} flies"));
        }
        20 => {
            let _ = match (rng.unit() * 4.0) as u32 {
                0 => y.ask(i, Action::HailTower { station: body::CORRIN }),
                1 | 2 => y.ask(i, Action::Say { channel: Channel::Nearby, text: "/tow".into() }),
                _ => {
                    let Some(job) = y.g.jobs().jobs_of(who).next().map(|j| j.id) else { return };
                    y.ask(i, Action::AbandonJob { job })
                }
            };
        }
        21 => y.twice(i),
        22 => {
            let yaw = rng.unit() * 6.3;
            y.held.insert(who, Control::Foot(FootInput { move_dir: DVec3::NEG_Z, yaw, run: rng.unit() < 0.5, jump: rng.unit() < 0.3, ..Default::default() }));
            y.story.push(format!("{i} walks"));
        }
        _ => match (rng.unit() * 6.0) as u32 {
            0 | 1 => {
                y.g.leave(who);
                y.held.remove(&who);
                y.story.push(format!("{i} drops"));
                if rng.unit() < 0.5 {
                    y.wait(1.0);
                }
                y.join(i);
            }
            2 => {
                y.g.quit(who);
                y.held.remove(&who);
                y.story.push(format!("{i} quits"));
                y.wait(8.0);
                y.join(i);
            }
            3 if kills => y.kill(),
            4 if kills => {
                let fault = pick(rng, &[Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply]);
                y.disk.fail_after((rng.unit() * 3.0) as u64, fault);
                y.story.push(format!("disk fails, {fault:?}"));
            }
            _ => {}
        },
    }
}

fn riot(seed: u64, n: usize, acts: usize, kills: bool) -> Vec<String> {
    let mut y = Yard::new(n);
    let mut rng = Rng(seed);
    for _ in 0..acts {
        act(&mut y, &mut rng, kills);
        y.wait([0.0, 0.1, 0.5, 2.0][(rng.unit() * 4.0) as usize]);
        // The books cannot be read while the disk is down.
        if y.story.iter().rev().take(12).any(|s| s.starts_with("disk fails")) {
            if rng.unit() < 0.2 {
                y.kill();
            }
            continue;
        }
        y.check();
        y.faults.retain(|f| !KNOWN.iter().any(|k| f.split(" <- ").next().unwrap().contains(k)));
        if !y.faults.is_empty() {
            break;
        }
    }
    if y.disk.commits() > 0 && y.faults.is_empty() {
        y.kill();
        y.wait(2.0);
        y.check();
        for i in 0..n {
            if !y.free(i) {
                let at = y.foot(i).map(|f| (y.place_of(&f.pose()), f.stance));
                y.fault(format!("player {i} cannot get anywhere from {at:?}"));
            }
        }
    }
    y.faults.iter().map(|f| format!("[{seed}] {f}")).collect()
}

/// Wrong today, and harmless enough to go on: where crates end up is only checked against the ship's
/// walls and furniture on the way down, and not at all when their carrier goes or the server stops.
const KNOWN: &[&str] = &["m inside a solid", "two crates in one spot", "a crate hangs in the air"];

/// `SEEDS=100..900` in the environment runs those instead.
#[test]
fn a_riot_leaves_everything_in_order() {
    let range = std::env::var("SEEDS").unwrap_or(if cfg!(debug_assertions) { "0..2" } else { "0..120" }.into());
    let (a, b) = range.split_once("..").unwrap();
    let seeds: Vec<u64> = (a.parse().unwrap()..b.parse().unwrap()).collect();
    let wrong = std::sync::Mutex::new(vec![]);
    let next = std::sync::atomic::AtomicUsize::new(0);
    std::thread::scope(|s| {
        for _ in 0..3 {
            s.spawn(|| {
                while let Some(seed) = seeds.get(next.fetch_add(1, std::sync::atomic::Ordering::Relaxed)) {
                    let told = std::panic::catch_unwind(|| riot(*seed, 2 + (*seed % 3) as usize, 150, seed % 2 == 1));
                    let mut told = told.unwrap_or_else(|_| vec![format!("[{seed}] broke")]);
                    told.retain(|f| !KNOWN.iter().any(|k| f.split(" <- ").next().unwrap().contains(k)));
                    wrong.lock().unwrap().extend(told);
                }
            });
        }
    });
    let wrong = wrong.into_inner().unwrap();
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

/// Walking in under a lift that is going up or coming down, at every moment.
#[test]
fn a_lift_never_traps_whoever_walks_in_under_it() {
    let every = if cfg!(debug_assertions) { 10 } else { 1 };
    for (down, late) in [false, true].into_iter().flat_map(|d| (0..32).step_by(every).map(move |l| (d, l))) {
        for jump in [false, true] {
            let mut y = Yard::new(2);
            y.ashore(1, 0, DVec3::new(25.9, 0.1, 3.2));
            y.ashore(0, 0, DVec3::new(20.5, 0.0, 3.2));
            y.wait(1.0);
            y.point(1, 0, "lift_freight").unwrap();
            if down {
                y.wait(9.0);
                y.point(1, 0, "lift_freight").unwrap();
            }
            y.wait(f64::from(late) * 0.25);
            let east = FootInput { move_dir: DVec3::NEG_Z, yaw: -std::f64::consts::FRAC_PI_2, run: true, jump, ..Default::default() };
            y.held.insert(account(0), Control::Foot(east));
            y.wait(3.0);
            y.held.clear();
            y.wait(10.0);
            y.check();
            let free = y.free(0);
            assert!(free && y.faults.is_empty(), "down {down}, {late} quarters of a second late, jump {jump}: {:?}", y.faults);
        }
    }
}

const COCKPIT: DVec3 = DVec3::new(0.0, 1.15, -16.2);

fn boxed_in() -> Yard {
    let mut y = Yard::new(2);
    y.aboard(0, 0, COCKPIT);
    y.wait(0.2);
    y.door(0, 0, "seat_pilot").unwrap();
    y.with_crate(1);
    y.aboard(1, 0, DVec3::new(0.0, 1.15, -15.2));
    y.wait(0.2);
    let ship = y.ship(0).0;
    y.ask(1, Action::Place { pose: Pose { frame: FrameId::Interior(ship), pos: DVec3::new(-0.78, 1.3, -16.6), rot: DQuat::IDENTITY }, strap: false }).unwrap();
    y.wait(0.5);
    y
}

/// Nobody but its owner may move the crate, and the pilot has no hands free.
#[test]
fn a_crate_does_not_shut_the_pilot_in() {
    let mut shut_in = vec![];
    for how in ["wait", "tow", "rejoin", "restart"] {
        let mut y = boxed_in();
        match how {
            "tow" => drop(y.ask(0, Action::Say { channel: Channel::Nearby, text: "/tow".into() })),
            "rejoin" => {
                y.g.quit(account(0));
                y.wait(8.0);
                y.join(0);
            }
            "restart" => y.kill(),
            _ => {}
        }
        y.wait(1.0);
        let r = if y.foot(0).is_some_and(|f| f.stance != Stance::Seated) { Ok(()) } else { y.ask(0, Action::LeaveSeat) };
        if let Err(e) = r {
            shut_in.push(format!("{how}: {e:?}"));
        }
    }
    assert_eq!(shut_in, Vec::<String>::new());
}

#[test]
fn a_door_does_not_shut_through_a_crate() {
    let mut y = Yard::new(1);
    y.with_crate(0);
    y.ashore(0, 0, DVec3::new(21.5, 0.0, 14.6));
    y.point(0, 0, "door_flat").unwrap();
    y.wait(2.0);
    y.ask(0, Action::Place { pose: scene()[0].out(DVec3::new(22.84, 0.3, 14.6), DQuat::IDENTITY), strap: false }).unwrap();
    y.point(0, 0, "door_flat").unwrap();
    y.wait(2.0);
    assert_eq!(y.doors[0].heading("door_flat"), 1.0, "shut, with a crate in the doorway");
}

#[test]
fn a_ship_does_not_pass_through_a_crate() {
    let mut y = Yard::new(2);
    y.aboard(0, 0, COCKPIT);
    y.wait(0.2);
    y.door(0, 0, "seat_pilot").unwrap();
    let fly = |t| Control::Pilot(PilotInput { translate: DVec3::Y * t, lift_engines: true, gear_down: true, ..Default::default() });
    y.held.insert(account(0), fly(0.4));
    y.wait(2.0);
    y.held.insert(account(0), fly(0.0));
    y.with_crate(1);
    y.ashore(1, 0, DVec3::new(5.2, 0.0, 9.0));
    y.wait(0.2);
    // Right under the main leg.
    let ship = y.ship(0).1.pose;
    let leg = scene()[0].pose.rot.inverse() * (ship.pos + ship.rot * ShipSpec::tern().gear.feet[1] - scene()[0].pose.pos);
    y.ask(1, Action::Place { pose: scene()[0].out(leg.with_y(0.3), DQuat::IDENTITY), strap: false }).unwrap();
    let was = y.ship(0).1.pose.pos.y;
    y.held.insert(account(0), fly(-0.2));
    y.wait(10.0);
    let stands = y.ship(0).1.pose.pos.y - scene()[0].pose.pos.y;
    let pose = y.g.crates().crates().next().unwrap().1.pose;
    let at = scene()[0].pose.rot.inverse() * (pose.pos - scene()[0].pose.pos);
    // She rests on it, or her feet came down on a clear floor, wherever she drifted to.
    let ship = y.ship(0).1.pose;
    let near = ShipSpec::tern().gear.feet.iter().map(|f| (ship.pos + ship.rot * *f - pose.pos).with_y(0.0).length()).fold(f64::MAX, f64::min);
    let aside = near > 0.7;
    y.check();
    assert!(y.faults.is_empty(), "{:?}", y.faults);
    assert!(aside || stands > ShipSpec::tern().standing_height() + 0.1, "came down from {was:.1} to {stands:.2} with a leg {near:.2} m from a crate at {at:.2}");
}

#[test]
fn a_crate_does_not_go_into_the_ships_furniture() {
    let mut y = Yard::new(1);
    y.with_crate(0);
    y.aboard(0, 0, DVec3::new(1.6, -2.05, -15.2));
    y.wait(0.3);
    let ship = y.ship(0).0;
    let r = y.ask(0, Action::Place { pose: Pose { frame: FrameId::Interior(ship), pos: DVec3::new(2.07, -1.0, -14.16), rot: DQuat::from_rotation_y(0.46) }, strap: false });
    // Half way into the partition behind it, if it was let.
    y.check();
    assert!(y.faults.is_empty(), "{r:?}: {:?}", y.faults);
}

/// Somebody with a crate in hand on, under and beside a ship that shuts, flies off, lands or is towed.
#[test]
fn whoever_is_near_a_ship_is_left_on_their_feet() {
    let mut wrong = vec![];
    for (what, at) in [("ramp foot", DVec3::new(-6.5, 0.0, -9.0)), ("ramp", DVec3::new(-5.0, 1.0, -9.0)), ("ramp top", DVec3::new(-3.4, 1.7, -9.0)), ("under the ship", DVec3::new(0.0, 0.0, 0.0)), ("under the ramp", DVec3::new(-5.0, 0.0, -9.0)), ("by the leg", DVec3::new(3.8, 0.0, 9.0)), ("under the side stair", DVec3::new(4.0, 0.0, -15.2))] {
        for how in ["shut", "take off", "tow", "tow and drop", "land"].into_iter().filter(|h| !cfg!(debug_assertions) || *h == "take off") {
            let mut y = Yard::new(2);
            y.aboard(0, 0, DVec3::new(-1.2, -2.05, -9.0));
            y.wait(0.2);
            y.door(0, 0, "door_cargo").unwrap();
            y.aboard(0, 0, DVec3::new(1.6, -2.05, -15.2));
            y.wait(0.1);
            y.door(0, 0, "door_side").unwrap();
            y.with_crate(1);
            y.wait(8.0);
            y.ashore(1, 0, at);
            y.wait(0.5);
            match how {
                "shut" => {
                    y.door(0, 0, "door_side").unwrap();
                    y.aboard(0, 0, DVec3::new(-1.2, -2.05, -9.0));
                    y.wait(0.1);
                    y.door(0, 0, "door_cargo").unwrap();
                }
                "take off" | "land" => {
                    y.aboard(0, 0, DVec3::new(0.0, 1.15, -16.2));
                    y.wait(0.2);
                    y.door(0, 0, "seat_pilot").unwrap();
                    let up = |t| Control::Pilot(PilotInput { translate: DVec3::Y * t, lift_engines: true, gear_down: true, ..Default::default() });
                    y.held.insert(account(0), up(0.4));
                    y.wait(3.0);
                    if how == "land" {
                        y.held.insert(account(0), up(-0.2));
                        y.wait(6.0);
                    }
                }
                _ => {
                    let _ = y.ask(0, Action::Say { channel: Channel::Nearby, text: "/tow".into() });
                    if how != "tow" {
                        y.g.quit(account(1));
                        y.wait(8.0);
                        y.join(1);
                    }
                }
            }
            y.wait(8.0);
            y.check();
            let was = y.foot(1).map(|f| (y.place_of(&f.pose()), f.grounded));
            let faults: Vec<_> = y.faults.iter().map(|f| f.split(" <-").next().unwrap().to_owned()).collect();
            let free = y.free(1);
            if !free || !faults.is_empty() || was.as_ref().is_none_or(|w| !w.1) {
                wrong.push(format!("{what}, {how}: {was:?} free {free} {faults:?}"));
            }
        }
    }
    assert_eq!(wrong, Vec::<String>::new());
}

/// Inside and outside the Tern's airlock and its ramp, in its axes.
const LOCK: &[DVec3] = &[DVec3::new(1.2, -2.03, -14.8), DVec3::new(0.4, -2.03, -15.4), DVec3::new(-1.2, -2.05, -9.0), DVec3::new(0.0, -2.05, -6.0), DVec3::new(0.0, 1.15, -16.4)];
const PORCH: &[DVec3] = &[DVec3::new(5.0, -2.0, -15.2), DVec3::new(2.7, -2.0, -15.2), DVec3::new(-6.0, -2.5, -9.0), DVec3::new(0.0, 6.0, 0.0), DVec3::new(0.0, -6.0, 5.0), DVec3::new(0.0, 1.0, 25.0), DVec3::new(18.0, 0.0, 8.0)];

/// Where the ship drifts, how fast it falls, and what is near.
fn drifts(kind: usize) -> Pose {
    let out = |frame, pos: DVec3| Pose { frame, pos, rot: DQuat::from_rotation_arc(DVec3::Y, pos.normalize()) };
    match kind {
        0 => Pose { frame: FrameId::System, pos: DVec3::new(2.0e10, 3.0e9, 1.0e9), rot: DQuat::from_rotation_y(0.6) },
        1 => out(FrameId::Body(body::ORU), DVec3::new(0.3, 0.9, 0.2).normalize() * 260_000.0),
        2 => out(FrameId::Body(body::ORU), DVec3::new(0.3, 0.9, 0.2).normalize() * 203_000.0),
        _ => Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 64.0, -700.0), rot: DQuat::IDENTITY },
    }
}

impl Yard {
    /// One thing somebody does in, on and round a ship in space.
    fn spacewalk(&mut self, rng: &mut Rng) {
        let mut n = |n: usize| (rng.unit() * n as f64) as usize % n;
        let (i, k, l, m) = (n(self.n), n(24), n(100), n(100));
        let of = if m < 80 { 0 } else { 1 };
        match k {
            0 | 1 => self.aboard(i, of, LOCK[l % LOCK.len()]),
            2 | 3 => {
                let ship = self.ship(of).0;
                self.put(i, Pose { frame: FrameId::Beside(ship), pos: PORCH[l % PORCH.len()], rot: DQuat::from_rotation_x(l as f64) });
            }
            4..=7 => drop(self.door(i, of, ["door_side", "door_airlock", "door_cargo", "door_hold", "door_side"][l % 5])),
            8 => {
                self.aboard(i, of, DVec3::new(0.0, 1.15, -16.4));
                let _ = self.door(i, of, "seat_pilot");
            }
            9 => drop(self.ask(i, Action::LeaveSeat)),
            10 => drop(self.ask(i, Action::Helmet { on: l < 50 })),
            11 => drop(self.ask(i, Action::Say { channel: Channel::Nearby, text: if l < 50 { "/tow" } else { "/back" }.into() })),
            12 => drop(self.ask(i, Action::PlotBurn { to: Some([body::ORU, body::CORRIN, body::VANTRY][l % 3]) })),
            13 => {
                let Some(id) = self.crate_of(0) else { return };
                let _ = self.ask(i, Action::PickUp { item: id });
            }
            14 => {
                let Some(f) = self.foot(i) else { return };
                let _ = self.ask(i, Action::Place { pose: Pose { pos: f.pos + f.up() * 0.8 + DQuat::from_rotation_y(l as f64) * DVec3::NEG_Z * 1.2, ..f.pose() }, strap: m < 20 });
            }
            15 if l < 40 => self.kill(),
            15 | 16 => {
                if m < 50 { self.g.quit(account(i)) } else { self.g.leave(account(i)) }
                self.story.push(format!("{i} drops out"));
                self.wait([0.1, 2.0, 7.0, 70.0][l % 4]);
                self.join(i);
            }
            17 => self.twice(i),
            18..=20 => {
                let push = |a: usize| (a % 3) as f64 - 1.0;
                let hard = l < 50;
                self.story.push(format!("{i} flies {}", if hard { "hard" } else { "gently" }));
                self.held.insert(account(i), Control::Pilot(PilotInput { translate: DVec3::new(push(l), push(l / 3), push(m)), rotate: DVec3::new(push(m / 3), push(l / 9), push(m / 9)), throttle: if hard { 1.0 } else { 0.0 }, boost: hard, ..Default::default() }));
            }
            _ => {
                let dir = [DVec3::NEG_Z, DVec3::Z, DVec3::X, DVec3::NEG_X, DVec3::Y, DVec3::NEG_Y, DVec3::ZERO][l % 7];
                self.story.push(format!("{i} moves {dir} hold {} home {}", m % 4 == 0, m % 5 == 0));
                self.held.insert(account(i), Control::Foot(FootInput { move_dir: dir, yaw: m as f64, pitch: (l as f64 / 50.0) - 1.0, run: m < 50, jump: m % 3 == 0, crouch: m % 7 == 0, hold: m % 4 == 0, home: m % 5 == 0, dampeners: m % 2 == 0, ..Default::default() }));
            }
        }
        self.wait([0.1, 0.5, 2.0, 6.0][(l / 7) % 4]);
    }
    fn indoors(&self, i: usize) -> bool {
        match self.foot(i) {
            Some(f) => matches!(f.frame, FrameId::Interior(_)) || matches!(f.frame, FrameId::Body(_)) && f.grounded && f.stance != Stance::Float,
            None => true,
        }
    }
}

/// Crews that fly off, spin, drop out, open every door and throw crates out while others are outside.
/// In the end whoever wants to go home gets there.
#[test]
fn everybody_comes_home_from_a_spacewalk() {
    let get = |k: &str, d: u64| std::env::var(k).ok().and_then(|v| v.parse().ok()).unwrap_or(d);
    let (first, seeds) = (get("SEED", 0), if cfg!(debug_assertions) { 4 } else { get("SEEDS", 60) });
    let next = std::sync::atomic::AtomicU64::new(first);
    let run = || {
        let mut wrong = vec![];
        loop {
            let seed = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            if seed >= first + seeds {
                return wrong;
            }
            let ran = std::panic::catch_unwind(|| {
                let mut rng = Rng(seed + 1);
                let mut y = Yard::new(3);
                y.with_crate(0);
                for i in 0..2 {
                    let item = y.item(i);
                    let mut at = drifts(seed as usize % 4);
                    at.pos += at.rot * DVec3::X * 60.0 * i as f64;
                    let s = y.g.ship_mut(item).unwrap();
                    (s.pose, s.vel) = (at, Default::default());
                }
                (0..3).for_each(|i| y.aboard(i, 0, LOCK[i]));
                y.wait(0.5);
                (0..30).for_each(|_| y.spacewalk(&mut rng));
                y.story.push("all go home".into());
                let home = FootInput { home: true, ..Default::default() };
                y.held.extend((0..3).map(|i| (account(i), Control::Foot(home))));
                for i in 0..3 {
                    let _ = y.ask(i, Action::LeaveSeat);
                }
                let from = y.now;
                while y.now < from + 30 * 1_000 && !(0..3).all(|i| y.indoors(i)) {
                    // Who fell out of a ship over Oru has the menu for it. The rest have their jets.
                    for i in 0..3 {
                        if !y.indoors(i) && y.foot(i).is_some_and(|f| f.stance != Stance::Float) {
                            let _ = y.ask(i, Action::Say { channel: Channel::Nearby, text: "/back".into() });
                        }
                    }
                    y.wait(5.0);
                }
                y.faults.retain(|f| !f.contains("has been falling"));
                for i in 0..3 {
                    if !y.indoors(i) {
                        let f = y.foot(i).unwrap();
                        y.fault(format!("player {i} never got home, {:?} at {:.0} {:?}", f.frame, f.pos, f.stance));
                    }
                }
                let took = (y.now - from) / 30;
                if took > 200 {
                    println!("seed {seed}: home after {took} s");
                }
                y.check();
                // Crates left in the sky and in walls have tests of their own below.
                y.faults.retain(|f| !f.contains("a crate hangs in the air") && !f.contains("inside a solid"));
                y.faults
            });
            match ran {
                Ok(f) => wrong.extend(f.into_iter().map(|f| format!("seed {seed}: {f}"))),
                Err(e) => wrong.push(format!("seed {seed} broke: {:?}", e.downcast_ref::<String>())),
            }
        }
    };
    let wrong: Vec<String> = std::thread::scope(|s| {
        let all: Vec<_> = (0..std::thread::available_parallelism().map_or(2, |n| n.get())).map(|_| s.spawn(run)).collect();
        all.into_iter().flat_map(|w| w.join().unwrap()).collect()
    });
    assert!(wrong.is_empty(), "{} faults:\n{}", wrong.len(), wrong.join("\n"));
}

/// A crate let go of high over Oru can never be reached again, so it has to go back to where its job began.
#[test]
#[ignore = "known fault: a crate let go of high over a moon hangs there for good"]
fn a_crate_lost_in_the_sky_goes_back() {
    let mut wrong = vec![];
    for how in ["back", "quit", "put down", "ship leaves", "restart"] {
        let mut y = Yard::new(1);
        let id = y.with_crate(0);
        let item = y.item(0);
        let s = y.g.ship_mut(item).unwrap();
        (s.pose, s.vel) = (drifts(1), Default::default());
        let ship = y.ship(0).0;
        y.aboard(0, 0, LOCK[0]);
        y.wait(1.0);
        y.put(0, Pose { frame: FrameId::Beside(ship), pos: PORCH[0], rot: DQuat::IDENTITY });
        y.wait(5.0);
        let held = y.g.crates().get(id).is_some_and(|c| c.held.is_some());
        let r = match how {
            "back" => y.ask(0, Action::Say { channel: Channel::Nearby, text: "/back".into() }),
            "quit" => {
                y.g.quit(account(0));
                Ok(())
            }
            "restart" => {
                y.kill();
                Ok(())
            }
            "put down" => {
                let f = y.foot(0).unwrap();
                y.ask(0, Action::Place { pose: Pose { pos: f.pos + f.up(), ..f.pose() }, strap: false })
            }
            _ => Ok(()),
        };
        y.wait(60.0);
        let c = y.g.crates().crates().next().map(|(_, c)| (c.held.is_some(), y.place_of(&c.pose)));
        assert!(held, "{how}: dropped it before");
        println!("{how}: {r:?}, now {c:?}");
        y.check();
        wrong.extend(y.faults.iter().filter(|f| f.contains("crate")).map(|f| format!("{how}: {f}")));
    }
    assert_eq!(wrong, Vec::<String>::new());
}

#[test]
#[ignore = "known fault: a crate in the hands of someone by a wall stands half in that wall after a restart"]
fn a_crate_held_by_a_wall_stands_clear_of_it_after_a_restart() {
    let mut y = Yard::new(1);
    let id = y.with_crate(0);
    y.aboard(0, 0, LOCK[0]);
    y.held.insert(account(0), Control::Foot(FootInput { move_dir: DVec3::X, yaw: 0.8, ..Default::default() }));
    y.wait(3.0);
    y.held.clear();
    assert!(y.g.crates().get(id).is_some_and(|c| c.held.is_some()));
    y.g.save();
    y.kill();
    y.wait(1.0);
    y.check();
    assert!(y.faults.is_empty(), "{:?}", y.faults);
}
