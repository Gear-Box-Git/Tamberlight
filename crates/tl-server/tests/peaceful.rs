//! A bot plays every job that is not about fighting, from the board to the pay, in the running game: alone
//! and as a crew of two. It is carried between places, and everything else it does as a player does: it
//! flies through the points, walks up to people, holds tools, carries crates and trades.
//!
//! While writing jobs: `TL_DATA=folder JOBS=racing,surveying_ cargo test -p tl-server --test peaceful` reads
//! another data folder and plays only jobs whose key has one of the words.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::PathBuf, sync::Mutex};
use tl_core::{deal::*, msg::*, person::ToolHead, social::*, AccountId, EntityId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_foot::FootInput;
use tl_jobs::{marks::{next, By, Mark, Near}, Area, Content, Fact, Goal, JobDef, Verb, Work};
use tl_ledger::{Entry, Holder, MemoryStorage, MINT};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{pads, scene, Built};
use tl_world::body;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type G = Game<MemoryStorage>;

const PEACEFUL: [Work; 13] = [
    Work::Racing, Work::Hauling, Work::Courier, Work::Trading, Work::Surveying, Work::FuelSkimming, Work::Smuggling, Work::Mining, Work::Salvage, Work::Repair, Work::Passengers, Work::MedicalRescue, Work::Investigation,
];

fn data() -> PathBuf {
    std::env::var_os("TL_DATA").map_or_else(|| PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../data"), PathBuf::from)
}
fn wanted(key: &str) -> bool {
    std::env::var("JOBS").map_or(true, |w| w.split(',').any(|w| key.contains(w)))
}
fn jobs(c: &Content) -> Vec<String> {
    c.jobs.iter().filter(|(k, d)| (d.trial || d.open) && PEACEFUL.contains(&d.work) && !c.fights.contains_key(*k) && wanted(k)).map(|(k, _)| k.clone()).collect()
}

struct Play {
    g: G,
    /// Everybody on the job. The first leads it and flies.
    crew: Vec<AccountId>,
    job: u64,
    def: JobDef,
    ship: ItemId,
    hull: EntityId,
    /// Whether to try what is wrong first, and take the last of several choices.
    careless: bool,
    turn: usize,
}

impl Play {
    fn begin(content: &Content, key: &str, people: usize, careless: bool) -> Result<Play, String> {
        let specs = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
        let mut g = Game::open(MemoryStorage::new(), content.clone(), specs, 1_000).map_err(|e| e.to_string())?;
        g.start = Start::Seat;
        g.data = Some(data());
        g.market = Some(tl_market::MarketSpec::standard());
        g.social = Some(tl_social::Rules::load(&data())?);
        g.turn_on(Preview::Outposts)?;
        g.turn_on(Preview::Trade)?;
        g.turn_on(Preview::Social)?;
        g.offer_all_work(true);
        let crew: Vec<AccountId> = [ANN, BOB][..people].to_vec();
        for (who, name) in crew.iter().zip(["Ann", "Bob"]) {
            g.join(*who, name).map_err(|e| format!("{e:?}"))?;
            g.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(*who), 200_000));
            g.vouch(*who);
        }
        if people > 1 {
            let no = |e| format!("no party: {e:?}");
            g.request(ANN, TxId(1), Action::Social(SocialAsk::Invite(Whom::Named("Bob".into())))).map_err(no)?;
            (0..30).for_each(|_| g.step(|_, _| Control::None));
            let party = g.take_out().into_iter().find_map(|(to, m)| match m {
                ToClient::Event(GameEvent::Social(SocialNews::Circle(c))) if to == BOB => c.invites.first().map(|i| i.id),
                _ => None,
            });
            let party = party.ok_or("Bob was never asked")?;
            g.request(BOB, TxId(2), Action::Social(SocialAsk::AnswerParty { party, yes: true })).map_err(no)?;
            (0..30).for_each(|_| g.step(|_, _| Control::None));
        }
        g.step(|_, _| Control::None);
        let ship = g.jobs().player(ANN).unwrap().first_ship;
        let hull = g.ship(ship).unwrap().0;
        let mut p = Play { g, crew, job: 0, def: content.jobs[key].clone(), ship, hull, careless, turn: 0 };
        let job = p.g.jobs().offers(ANN).into_iter().find(|o| o.def == key).ok_or("nobody offers it")?.id;
        if p.ask(ANN, Action::AcceptJob { offer: job }).is_err() {
            // Somebody who is hurt does not wait for a flight from the other port.
            p.park(port(&content.sites[&p.def.from].station).ok_or("it is given out nowhere")?)?;
            p.ask(ANN, Action::AcceptJob { offer: job }).map_err(|e| format!("it cannot be taken: {e}"))?;
        }
        p.job = job;
        let on = p.g.jobs().job(job).map_or(0, |j| j.crew.len());
        if on != people {
            return Err(format!("{on} people are on it, not {people}"));
        }
        Ok(p)
    }

    fn state(&self) -> Option<(u8, u32)> {
        self.g.jobs().job(self.job).map(|j| (j.stage, j.count()))
    }
    /// Whoever's turn it is to do something, so that a crew shares the work.
    fn hand(&mut self) -> AccountId {
        self.turn += 1;
        self.crew[self.turn % self.crew.len()]
    }
    fn wait(&mut self, seconds: f64) {
        let was = self.state();
        for _ in 0..(seconds * 30.0) as u32 + 2 {
            self.g.step(|_, _| Control::None);
            if self.state() != was {
                break;
            }
        }
    }
    fn ask(&mut self, who: AccountId, a: Action) -> Result<(), String> {
        self.g.request(who, TxId(rand::random()), a).map_err(|e| format!("{e:?}"))
    }

    fn sit_down(&mut self) {
        let seat = tl_sim::cabin::cabin("tern").unwrap().seat("seat_pilot").unwrap().pos;
        self.g.move_person(ANN, Pose { frame: FrameId::Interior(self.hull), pos: seat, rot: DQuat::IDENTITY });
        let _ = self.ask(ANN, Action::Interact { target: self.hull, point: "seat_pilot".into() });
    }
    /// Puts the ship somewhere, moving as it is told to, until the point counts.
    fn fly(&mut self, at: Pose, speed: f64, seconds: f64) {
        self.sit_down();
        let was = self.state();
        for _ in 0..(seconds * 30.0) as u32 + 3 {
            let s = self.g.ship_mut(self.ship).unwrap();
            (s.pose, s.vel) = (at, Velocity { linear: at.rot * DVec3::NEG_Z * speed, angular: DVec3::ZERO });
            s.hull = 1.0;
            self.g.step(|_, _| Control::None);
            if self.state() != was {
                return;
            }
        }
    }
    /// On a pad or port of a place, at rest.
    fn park(&mut self, near: Near) -> Result<(), String> {
        if self.at_port(near.station()) {
            return Ok(());
        }
        if self.g.people() > 0 {
            self.sit_down();
        }
        let id = near.body();
        let pad = pads(id).first().copied().ok_or_else(|| format!("{} has no pad", near.station()))?;
        let at = Pose { pos: pad.pos + pad.up() * (ShipSpec::tern().standing_height() - 0.05), ..pad };
        let frame = tl_sim::frame_for(&self.g.world, &at, false, self.g.tick());
        let at = self.g.world.change_frame(&at, &Velocity::default(), frame, self.g.tick()).ok_or("no such place")?.0;
        // Far off first, or the server never sees it leave.
        let s = self.g.ship_mut(self.ship).unwrap();
        (s.pose, s.vel) = (Pose { pos: at.pos + at.up() * 3_000.0, ..at }, Velocity::default());
        self.g.step(|_, _| Control::None);
        let s = self.g.ship_mut(self.ship).unwrap();
        (s.pose, s.vel, s.visible.gear, s.visible.panels) = (at, Velocity::default(), 1.0, 0.0);
        s.visible.mode = if matches!(near, Near::At(_)) || id == body::VANTRY { tl_core::ship::FlightMode::Air } else { tl_core::ship::FlightMode::Work };
        for _ in 0..300 {
            self.g.step(|_, _| Control::None);
            if self.g.ship(self.ship).unwrap().1.on_ground() {
                return Ok(());
            }
        }
        Err(format!("the ship never stands at {}", near.station()))
    }
    fn at_port(&self, station: &str) -> bool {
        let s = self.g.ship(self.ship).unwrap().1;
        let port = match station {
            "corrin" => body::CORRIN,
            "vantry" => body::VANTRY,
            _ => return false,
        };
        let here = self.g.world.change_frame(&s.pose, &Velocity::default(), FrameId::Body(port), self.g.tick());
        s.on_ground() && here.is_some_and(|(p, _)| p.pos.length() < 400.0)
    }

    /// The floor under a place, or there itself where people float.
    fn floor(&self, at: Pose) -> Pose {
        let high = Pose { pos: at.pos + at.up() * 1.0, ..at };
        match tl_sim::ground_under(&self.g.world, &high, self.g.tick()) {
            Some(g) if g.height < 4.0 => Pose { pos: high.pos - at.up() * (g.height - 0.05), ..at },
            _ => at,
        }
    }

    /// From every side and a little nearer or further, until it counts.
    fn work(&mut self, who: AccountId, at: Pose, head: Option<ToolHead>, seconds: f64, radius: f64) -> bool {
        let was = self.state();
        let lost = |p: &Play| p.g.jobs().job(p.job).map(|j| j.lost);
        let before = lost(self);
        for far in [1.6, 0.9, 2.6].into_iter().filter(|f| *f < radius + 0.4) {
            for side in [DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z] {
                let by = Pose { pos: at.pos + at.rot * side * far, ..at };
                let feet = if let FrameId::Interior(_) = at.frame { Pose { pos: by.pos - DVec3::Y * 1.2, ..by } } else { self.floor(by) };
                self.g.move_person(who, feet);
                let look = at.rot.inverse() * (at.pos - (feet.pos + at.up() * 1.5));
                let input = FootInput { tool: head, trigger: head.is_some(), yaw: (-look.x).atan2(-look.z), pitch: (look.y / look.length()).asin(), ..Default::default() };
                for _ in 0..((seconds + 0.5) * 30.0) as u32 {
                    self.g.step(|a, _| if a == who { Control::Foot(input) } else { Control::None });
                    if self.state() != was || lost(self) != before {
                        return true;
                    }
                }
                if let FrameId::Body(_) = at.frame {
                    continue;
                }
            }
        }
        false
    }

    fn point(&mut self, m: &Mark) -> Result<(), String> {
        let was = self.state();
        let who = if matches!(m.by, By::Boarding) { ANN } else { self.hand() };
        // Kept moving by hand, so a part of what flows takes a part of the time.
        let most = m.seconds + 1.0;
        let aboard = m.near.aboard().map(|s| {
            let (words, seat) = s.find();
            Pose { frame: FrameId::Interior(self.hull), pos: tl_sim::cabin::cabin("tern").unwrap().spot(words, seat) + DVec3::from(m.at), rot: DQuat::IDENTITY }
        });
        match m.by {
            By::Ship => {
                let speed = m.least.map_or(0.0, |l| l + 1.0);
                self.fly(m.pose(), speed, most);
            }
            By::Landed => {
                self.park(m.near)?;
                self.wait(most);
            }
            By::Boarding => {
                self.park(m.near)?;
                let at = self.floor(m.pose());
                self.g.move_person(who, at);
                self.wait(most);
            }
            By::Foot => match aboard {
                Some(at) => drop(self.work(who, at, None, m.seconds, m.radius)),
                None => {
                    let at = self.floor(m.pose());
                    self.g.move_person(who, at);
                    self.wait(most);
                }
            },
            By::Tool(head) => drop(self.work(who, aboard.unwrap_or_else(|| m.aim()), Some(head), m.seconds, m.radius)),
        }
        if self.state() == was {
            return Err(format!("nobody can do the point {m:?}"));
        }
        Ok(())
    }

    fn choose(&mut self, c: &tl_jobs::twists::Choice) -> Result<(), String> {
        let right = if c.hidden() {
            self.g.twists().and_then(|t| t.right(self.job, c.step)).ok_or("the server picked no answer")?
        } else if self.careless {
            c.options.len() - 1
        } else {
            0
        };
        let wrong = (right + 1) % c.options.len();
        let order = if c.hidden() && self.careless { vec![wrong, right] } else { vec![right] };
        for i in order {
            let (m, before) = (c.mark(i).unwrap(), self.g.jobs().job(self.job).map(|j| j.lost));
            let was = self.state();
            match m.by {
                By::Ship => self.fly(m.pose(), 0.0, m.seconds + 1.0),
                By::Tool(head) => drop(self.work(self.crew[0], m.aim(), Some(head), m.seconds, m.radius)),
                _ => {
                    let at = self.floor(m.pose());
                    self.g.move_person(self.crew[0], at);
                    self.wait(m.seconds + 1.0);
                }
            }
            if i == right && self.state() == was {
                return Err(format!("{} cannot be picked", c.options[i].name));
            }
            if i != right {
                let Some(job) = self.g.jobs().job(self.job) else { return Ok(()) };
                if Some(job.lost) == before {
                    return Err(format!("picking {} costs nothing", c.options[i].name));
                }
            }
        }
        Ok(())
    }

    /// In the middle of where a job's crates are wanted.
    fn site(&self, site: &str) -> Result<(&'static Built, DVec3, DVec3), String> {
        let spot = self.g.jobs().content().spots.get(site).ok_or_else(|| format!("{site} is not in spots.ron"))?;
        let b = scene().iter().find(|b| b.name == spot.place).ok_or_else(|| format!("no place {}", spot.place))?;
        let (mid, half) = match spot.drop.as_ref().unwrap_or(&spot.area[0]) {
            Area::Box(at, half) => (DVec3::from(*at), DVec3::from(*half)),
            Area::Volume(name) => {
                let v = b.place.volumes.iter().find(|v| v.name == *name).ok_or_else(|| format!("{} has no volume {name}", spot.place))?;
                (v.at, v.half)
            }
        };
        Ok((b, mid, half))
    }
    fn lift(&mut self, item: ItemId) -> Result<AccountId, String> {
        let who = self.hand();
        let (id, at) = self.g.crates().crates().find(|(_, c)| c.item == item).map(|(id, c)| (id, c.pose)).ok_or("a crate is nowhere")?;
        let mut last = String::new();
        for side in [DVec3::Z, DVec3::NEG_Z, DVec3::X, DVec3::NEG_X] {
            let by = Pose { pos: at.pos + at.rot * (side * 1.1 + DVec3::Y * 0.05), ..at };
            self.g.move_person(who, by);
            match self.ask(who, Action::PickUp { item: id }) {
                Ok(()) => return Ok(who),
                Err(e) => last = e,
            }
        }
        Err(format!("a crate cannot be picked up: {last}"))
    }
    /// Whether the dock crew has seen to this crate. They walk while time passes for other things.
    fn crew_took(&mut self, item: ItemId) -> bool {
        let with_crew = |g: &G| g.crates().crates().any(|(_, c)| c.item == item && c.crew.is_some());
        let before = self.g.jobs().ledger().holder(item).cloned();
        for _ in 0..180 * 30 {
            if !with_crew(&self.g) {
                break;
            }
            self.g.step(|_, _| Control::None);
        }
        self.g.jobs().ledger().holder(item).cloned() != before
    }
    fn load(&mut self) -> Result<(), String> {
        let items: Vec<ItemId> = self.g.jobs().job(self.job).unwrap().waiting().collect();
        if !self.g.jobs().content().goods[&self.def.good].by_hand {
            let near = port(&self.def.from).ok_or("no dock hands there")?;
            self.park(near)?;
            return self.ask(ANN, Action::Deal(DealAsk::Shift { items, aboard: true }));
        }
        for (n, item) in items.into_iter().enumerate() {
            if self.crew_took(item) {
                continue;
            }
            let who = self.lift(item)?;
            let spots = &tl_sim::cabin::cabin("tern").unwrap().crates;
            let spot = spots.get(n).ok_or("the hold is full")?.pos;
            let pose = Pose { frame: FrameId::Interior(self.hull), pos: spot, rot: DQuat::IDENTITY };
            let mut put = Err(String::new());
            for side in [DVec3::NEG_X, DVec3::X, DVec3::Z, DVec3::NEG_Z] {
                self.g.move_person(who, Pose { pos: (spot + side * 1.2).with_y(-2.05), ..pose });
                put = self.ask(who, Action::Place { pose, strap: true });
                if put.is_ok() {
                    break;
                }
            }
            put.map_err(|e| format!("crate {n} cannot be put in the hold: {e}"))?;
            self.wait(61.0 / 12.0 / 2.0);
        }
        Ok(())
    }
    fn deliver(&mut self) -> Result<(), String> {
        let items: Vec<ItemId> = self.g.jobs().job(self.job).unwrap().waiting().collect();
        if !self.g.jobs().content().goods[&self.def.good].by_hand {
            let near = port(&self.def.to).ok_or("no dock hands there")?;
            self.park(near)?;
            return self.ask(ANN, Action::Deal(DealAsk::Shift { items, aboard: false }));
        }
        let (b, mid, half) = self.site(&self.def.to.clone())?;
        for item in items {
            if self.crew_took(item) {
                continue;
            }
            let who = self.lift(item)?;
            let mut put = Err("no room".to_owned());
            'put: for x in [0.0, -0.5, 0.5, -0.8, 0.8] {
                for z in [0.0, -0.5, 0.5, -0.8, 0.8] {
                    let at = b.out(mid + DVec3::new(x * half.x, 0.0, z * half.z), DQuat::IDENTITY);
                    let floor = self.floor(at);
                    let feet = Pose { pos: floor.pos + floor.rot * DVec3::Z, ..floor };
                    self.g.move_person(who, feet);
                    put = self.ask(who, Action::Place { pose: Pose { pos: floor.pos + floor.up() * 0.4, ..floor }, strap: false });
                    self.g.step(|_, _| Control::None);
                    if put.is_ok() && self.g.jobs().job(self.job).is_none_or(|j| j.waiting().all(|i| i != item)) {
                        break 'put;
                    }
                    if put.is_ok() {
                        put = Err("put down there, it is not handed over".to_owned());
                        self.lift(item)?;
                    }
                }
            }
            put.map_err(|e| format!("a crate cannot be handed over at {}: {e}", self.def.to))?;
            self.wait(61.0 / 12.0 / 2.0);
        }
        Ok(())
    }

    fn trade(&mut self, verb: Verb, good: &str, kg: u32) -> Result<(), String> {
        let at = if verb == Verb::Buy { self.def.from.clone() } else { self.def.to.clone() };
        self.park(port(&at).ok_or_else(|| format!("{at} has no shop"))?)?;
        let content = self.g.jobs().content();
        let freight = content.freight(good).to_owned();
        let each = content.goods[&freight].crate_mass_kg;
        if verb == Verb::Buy {
            return self.ask(ANN, Action::Deal(DealAsk::Buy { good: good.to_owned(), crates: (f64::from(kg) / each).ceil() as u32, at_most: i64::MAX, aboard: true }));
        }
        let of = |i: &ItemId| matches!(&self.g.jobs().item(*i).unwrap().kind, tl_jobs::ItemKind::Crate { good: g, .. } if content.traded(g) == good);
        let all: Vec<ItemId> = self.g.jobs().ledger().items_at(&tl_ledger::Place::Ship(self.ship)).filter(of).collect();
        let n = (f64::from(kg) / each).ceil() as usize;
        self.ask(ANN, Action::Deal(DealAsk::Sell { items: all.into_iter().take(n).collect(), at_least: 0 }))
    }

    fn step(&mut self) -> Result<(), String> {
        let (stage, done) = self.state().unwrap();
        let goal = self.def.steps[usize::from(stage)].goal.clone();
        let (ship, content) = (self.ship, self.g.jobs().content().clone());
        let key = self.g.jobs().job(self.job).unwrap().def.clone();
        match &goal {
            Goal::Enter(site) => self.g.tell_jobs(Fact::Entered { who: ANN, site }),
            Goal::Sit => self.g.tell_jobs(Fact::Sat { who: ANN, ship }),
            Goal::Clearance(station) => {
                self.g.tell_jobs(Fact::Sat { who: ANN, ship });
                self.g.tell_jobs(Fact::Cleared { ship, station });
            }
            Goal::Leave(station) => {
                self.g.tell_jobs(Fact::Sat { who: ANN, ship });
                self.g.tell_jobs(Fact::Left { ship, station });
            }
            Goal::Burn => self.g.tell_jobs(Fact::Burning { ship }),
            Goal::Air(body) => self.g.tell_jobs(Fact::InAir { ship, body }),
            Goal::Land(station) => {
                if !["corrin", "vantry", "ostrell_picket"].contains(&station.as_str()) {
                    return Err(format!("{station} has no tower, so nobody sees the ship land: use a point with `by: Landed`"));
                }
                self.g.tell_jobs(Fact::Landed { ship, station });
            }
            Goal::Load => self.load()?,
            Goal::Deliver => self.deliver()?,
            Goal::Do(verb, target, n) => {
                let marks = content.marks.get(&key).map_or(&[][..], Vec::as_slice);
                if let Some(c) = content.twists.get(&key).and_then(|t| t.choices.iter().find(|c| c.step == stage)) {
                    self.choose(c)?;
                } else if let Some((m, _, _)) = next(marks, stage, done) {
                    self.point(m)?;
                } else if content.cases.contains_key(&key) && *verb == Verb::Accuse {
                    let who = self.g.cases().and_then(|c| c.culprit(self.job)).ok_or("nobody did it")?;
                    let m = content.cases[&key].people(stage, 5.0).nth(who).unwrap();
                    self.work(ANN, m.aim(), Some(ToolHead::Scan), 5.0, m.radius);
                } else {
                    match verb {
                        // What was dug up by word alone cannot be sold over the counter either.
                        Verb::Sell if self.def.work == Work::Mining => self.g.tell_deed(ANN, self.job, *verb, target, n - done)?,
                        Verb::Buy | Verb::Sell => self.trade(*verb, target, *n)?,
                        // Strapping is a part of loading. Seams and furnaces have tests of their own.
                        Verb::Stow if *target == self.def.good => return Err("the crates were loaded, and not all of them strapped".into()),
                        Verb::Sample | Verb::Heat | Verb::Crack | Verb::Refine => self.g.tell_deed(ANN, self.job, *verb, target, n - done)?,
                        _ => return Err(format!("nobody would notice {goal:?}")),
                    }
                }
            }
        }
        if self.state() == Some((stage, done)) {
            return Err(format!("{goal:?} is not done after doing it"));
        }
        Ok(())
    }
}

fn port(site: &str) -> Option<Near> {
    match site.split('.').next()? {
        "corrin" => Some(Near::Corrin),
        "vantry" => Some(Near::Vantry),
        scene => tl_jobs::outposts::named(scene).map(Near::At),
    }
}

/// Plays one job. Says how much of its pay was earned.
fn play(content: &Content, key: &str, people: usize, careless: bool) -> Result<i64, String> {
    let mut p = Play::begin(content, key, people, careless)?;
    let before: i64 = p.crew.iter().map(|w| p.g.jobs().ledger().credits(*w)).sum();
    let gain = |p: &Play| p.crew.iter().map(|w| p.g.jobs().ledger().credits(*w)).sum::<i64>() - before;
    let trades = p.def.steps.iter().any(|s| matches!(s.goal, Goal::Do(Verb::Buy | Verb::Sell, ..)));
    for _ in 0..400 {
        let Some((stage, _)) = p.state() else { break };
        p.step().map_err(|e| format!("step {stage}, {:?}: {e}", p.def.steps[usize::from(stage)].title))?;
    }
    if p.g.jobs().job(p.job).is_some() {
        return Err("it never ends".into());
    }
    let lost = p.g.take_out().into_iter().find_map(|(_, m)| if let ToClient::Event(GameEvent::JobLost { why, .. }) = m { Some(why) } else { None });
    if let Some(why) = lost {
        return Err(format!("it was lost: {why:?}"));
    }
    if trades {
        return Ok(100);
    }
    // No deposit is missing: it was taken before `before`, and is back.
    Ok((gain(&p) - p.def.deposit) * 100 / p.def.pay)
}

fn all(people: usize, careless: bool, least: i64) {
    tl_world::set_outposts(true);
    let mut content = Content::load(&data()).unwrap();
    // Each is played by somebody new, who has done nothing that it may come after.
    content.jobs.values_mut().for_each(|d| d.after = None);
    // What somebody begins with is theirs alone.
    let list = Mutex::new(jobs(&content).into_iter().filter(|k| people == 1 || content.begun_with(k).is_none()).collect::<Vec<_>>());
    let (bad, n) = (Mutex::new(Vec::new()), list.lock().unwrap().len());
    std::thread::scope(|s| {
        for _ in 0..std::thread::available_parallelism().map_or(2, usize::from).min(4) {
            s.spawn(|| loop {
                let Some(key) = list.lock().unwrap().pop() else { break };
                let played = std::panic::catch_unwind(|| play(&content, &key, people, careless)).unwrap_or_else(|_| Err("it crashed".into()));
                match played {
                    Ok(p) if p >= least => println!("ok {key}: {p} percent"),
                    Ok(p) => bad.lock().unwrap().push(format!("{key}: only {p} percent of the pay")),
                    Err(e) => bad.lock().unwrap().push(format!("{key}: {e}")),
                }
            });
        }
    });
    let bad = bad.into_inner().unwrap();
    assert!(bad.is_empty(), "{} of {n} jobs failed:\n{}", bad.len(), bad.join("\n"));
}

#[test]
fn a_careful_pilot_alone_finishes_every_job() {
    all(1, false, 80);
}

/// They share the work between them, pick what is wrong first and the last of several choices.
#[test]
fn a_careless_crew_of_two_finishes_every_job_for_less() {
    all(2, true, 10);
}

/// Metres from a spot to the nearest solid box of any building. Doors and lifts count as shut.
fn room(at: &Pose) -> f64 {
    let gap = |b: &Built| {
        let here = b.pose.rot.inverse() * (at.pos - b.pose.pos);
        b.place.colliders.iter().map(move |c| ((c.rot.inverse() * (here - c.at)).abs() - c.half).max(DVec3::ZERO).length()).fold(f64::INFINITY, f64::min)
    };
    scene().iter().filter(|b| b.pose.frame == at.frame).map(gap).fold(f64::INFINITY, f64::min)
}

/// What is wrong with where a point is.
fn unclear(world: &tl_world::World, m: &Mark) -> Option<String> {
    if m.near.aboard().is_some() || m.by == By::Landed {
        return None;
    }
    let at = m.pose();
    let ground = tl_sim::ground_under(world, &at, tl_core::Tick(0)).map(|g| g.height);
    if m.by == By::Ship {
        // Half of a wide gate at least, and room for the ship.
        let wants = (m.tall.unwrap_or(m.radius) * 0.5).max(20.0);
        return (room(&at) < wants || ground.is_some_and(|g| g < wants)).then(|| format!("{:.0} m from a building and {ground:?} m from the ground, and a ship wants {wants}", room(&at)));
    }
    // Places in free space have no floor outdoors, and people float there.
    let floats = ground.is_none_or(|g| g > 30.0) && matches!(m.near, Near::At(_));
    if let By::Tool(_) = m.by {
        if m.look == Some(tl_jobs::marks::Look::Person) {
            return standing(&at, ground);
        }
        return (!floats && ground.is_none_or(|g| !(-0.3..3.0).contains(&g))).then(|| format!("nobody can stand by it: {ground:?} m from the ground"));
    }
    if floats { None } else { standing(&at, ground) }
}
fn standing(at: &Pose, ground: Option<f64>) -> Option<String> {
    let chest = Pose { pos: at.pos + at.up() * 1.0, ..*at };
    let on_floor = ground.is_some_and(|g| g.abs() < 0.6);
    (!on_floor || room(&chest) < 0.3).then(|| format!("nobody can stand there: {ground:?} m from the floor, {:.1} m from a wall", room(&chest)))
}

/// No point, choice or guard is inside a building or the ground, and the next gate of a race is in sight.
#[test]
fn every_point_is_in_the_clear() {
    tl_world::set_outposts(true);
    let (content, world) = (Content::load(&data()).unwrap(), tl_world::World::with_sites());
    let mut bad = Vec::new();
    for key in jobs(&content) {
        let (marks, twist) = (content.marks.get(&key).cloned().unwrap_or_default(), content.twists.get(&key));
        let picks = twist.iter().flat_map(|t| &t.choices).flat_map(|c| (0..c.options.len()).filter_map(|i| c.mark(i)));
        let guards = twist.iter().filter_map(|t| t.watch.as_ref()).flat_map(|w| &w.eyes).flat_map(|e| {
            let by = if e.sees == tl_jobs::twists::Sees::Ships { By::Ship } else { By::Foot };
            e.path.iter().map(move |at| Mark { near: e.near, at: *at, by, radius: 30.0, ..Mark::default() })
        });
        for m in marks.iter().cloned().chain(picks).chain(guards) {
            if let Some(why) = unclear(&world, &m) {
                bad.push(format!("{key}, step {}, {:?} {:?}: {why}", m.step, m.near, m.at));
            }
        }
        for w in marks.windows(2).filter(|w| w[0].step == w[1].step && w.iter().all(|m| m.by == By::Ship) && w[0].tall.is_none()) {
            let (a, b) = (w[0].pose(), w[1].pose());
            let apart = a.pos.distance(b.pos);
            if a.frame == b.frame && !(w[0].radius..20_000.0).contains(&apart) {
                bad.push(format!("{key}, step {}: {apart:.0} m from {:?} to {:?}", w[0].step, w[0].at, w[1].at));
            }
            if w[1].under.is_some_and(|y| y <= b.pos.y + w[1].radius) {
                bad.push(format!("{key}, step {}: seen while going through {:?}", w[0].step, w[1].at));
            }
        }
    }
    assert!(bad.is_empty(), "{} points:\n{}", bad.len(), bad.join("\n"));
}

/// The game with one more job, which has one of everything.
fn example() -> Content {
    tl_world::set_outposts(true);
    let ron = ron::Options::default().with_default_extension(ron::extensions::Extensions::IMPLICIT_SOME);
    let mut c = Content::load(&data()).unwrap();
    let twist: tl_jobs::twists::Twist = ron.from_str(include_str!("peaceful_example_twist.ron")).unwrap();
    c.jobs.insert("example".into(), ron.from_str(include_str!("peaceful_example.ron")).unwrap());
    c.marks.insert("example".into(), twist.marks.clone());
    c.twists.insert("example".into(), twist);
    c
}
fn lost(p: &Play) -> u32 {
    p.g.jobs().job(p.job).unwrap().lost.into()
}

#[test]
fn clues_choices_clouds_guests_and_seats_all_work() {
    let c = example();
    assert_eq!(play(&c, "example", 1, false), Ok(100));
    // The wrong valve costs a tenth.
    assert_eq!(play(&c, "example", 2, true), Ok(90));
}

#[test]
fn a_guard_sees_who_walks_up_and_not_who_creeps_by() {
    let mut p = Play::begin(&example(), "example", 1, false).unwrap();
    let mut stay = |far: f64, crouch: bool, seconds: u32| {
        let at = p.floor(Pose { frame: FrameId::Body(7), pos: DVec3::new(40.0, 0.5, 40.0 + far), rot: DQuat::IDENTITY });
        p.g.move_person(ANN, at);
        for _ in 0..seconds * 30 {
            p.g.step(|_, _| Control::Foot(FootInput { crouch, ..Default::default() }));
        }
        lost(&p)
    };
    assert_eq!(stay(5.0, true, 6), 0, "crouching 5 m away");
    assert_eq!(stay(5.0, false, 2), 0, "only for a moment");
    assert_eq!(stay(5.0, false, 3), 10);
    assert_eq!(stay(5.0, false, 6), 10, "once, until out of sight");
    stay(30.0, false, 1);
    assert_eq!(stay(5.0, false, 5), 20);
}

#[test]
fn a_rough_ride_and_a_hot_hull_cost_pay() {
    let mut p = Play::begin(&example(), "example", 1, false).unwrap();
    while p.state().unwrap().0 < 2 {
        p.step().unwrap();
    }
    p.sit_down();
    let cloud = p.g.jobs().content().marks["example"][2].clone();
    let fly = |p: &mut Play, hull: f64, skin: f64, ticks: u32| {
        for _ in 0..ticks {
            let s = p.g.ship_mut(p.ship).unwrap();
            (s.pose, s.vel) = (cloud.pose(), Velocity { linear: DVec3::X * 200.0, angular: DVec3::ZERO });
            s.visible.skin_temp = skin as f32;
            p.g.combat_mut().unwrap().systems_mut(p.hull).unwrap().hull = tl_systems::SystemsSpec::tern().hull * hull;
            p.g.step(|_, _| Control::None);
        }
    };
    let care = |p: &Play| p.g.twists().unwrap().care(p.job).unwrap();
    fly(&mut p, 1.0, 400.0, 90);
    let (calm, (_, some)) = (care(&p), p.state().unwrap());
    assert!(some > 20 && some < 40, "{some} kg in 3 seconds of 10");
    fly(&mut p, 1.0, 1_500.0, 30);
    assert_eq!((lost(&p), p.state().unwrap().1), (5, some), "too hot to scoop");
    let whole = care(&p);
    assert!(whole < calm && calm < 90.0, "3.3 g is too much for them");
    fly(&mut p, 0.9, 400.0, 2);
    assert!((whole - care(&p) - 20.0).abs() < 2.0, "a tenth of the hull is 20 points: {whole} and then {}", care(&p));
    assert!(p.g.jobs().job(p.job).unwrap().score.is_some_and(|s| s < 85));
    // Hurt so badly that it is the job's mishap.
    fly(&mut p, 0.2, 400.0, 2);
    assert_eq!((care(&p), lost(&p)), (0.0, 25));
}

/// Plays a job whose ship runs dry on every flight once and is towed: near where it goes, or near Corrin.
fn towed(content: &Content, key: &str, near: bool) -> Result<(), String> {
    let mut p = Play::begin(content, key, 1, false)?;
    let mut flights = std::collections::BTreeSet::new();
    for _ in 0..400 {
        let Some((stage, _)) = p.state() else { return Ok(()) };
        let now = usize::from(stage);
        let steps = p.def.steps.clone();
        let flown = |s: &tl_jobs::Step| matches!(s.goal, Goal::Burn | Goal::Air(_) | Goal::Land(_));
        let lands = (now..steps.len()).take_while(|i| flown(&steps[*i])).find_map(|i| if let Goal::Land(to) = &steps[i].goal { Some((i, to.as_str())) } else { None });
        if let Some((_, to)) = lands.filter(|(i, _)| flights.insert(*i)) {
            let pad = pads(if near { port(to).ok_or("no such port")?.body() } else { body::CORRIN }).first().copied();
            let Some(pad) = pad else { continue }; // it docks, and has no pads to be towed to
            p.sit_down();
            let s = p.g.ship_mut(p.ship).unwrap();
            (s.pose, s.vel, s.fuel) = (Pose { pos: pad.pos + pad.up() * 20_000.0, ..pad }, Velocity::default(), 0.0);
            p.g.step(|_, _| Control::None);
            p.ask(ANN, Action::Say { channel: Channel::Nearby, text: "/tow".into() })?;
            (0..30).for_each(|_| p.g.step(|_, _| Control::None));
            let on_the_way = |s: &&tl_jobs::Step| flown(s) || matches!(s.goal, Goal::Clearance(_) | Goal::Leave(_));
            let from_corrin = steps[..now].iter().rev().take_while(on_the_way).any(|s| matches!(&s.goal, Goal::Leave(p) if p == "corrin"));
            let goal = p.state().map(|s| &steps[usize::from(s.0)].goal);
            match goal {
                // It never was at Corrin on this flight, so no step is for leaving it: the HUD says to, as long as she stands there.
                Some(Goal::Burn | Goal::Air(_) | Goal::Land(_)) if !p.at_port(to) && !from_corrin => continue,
                Some(Goal::Burn | Goal::Air(_) | Goal::Land(_)) => return Err(format!("towed from {:?} on the way to {to}, and told to {goal:?} while standing in port", steps[now].goal)),
                Some(Goal::Clearance(_) | Goal::Leave(_)) if p.at_port(to) => return Err(format!("towed to {to}, and told to {goal:?}")),
                _ => continue,
            }
        }
        p.step().map_err(|e| format!("step {stage}, {:?}: {e}", steps[now].title))?;
    }
    Err("it never ends".into())
}

#[test]
fn a_tow_never_leaves_a_job_stuck() {
    tl_world::set_outposts(true);
    let mut content = Content::load(&data()).unwrap();
    content.jobs.values_mut().for_each(|d| d.after = None);
    let flies = |key: &String| content.jobs[key].steps.iter().any(|s| matches!(s.goal, Goal::Land(_)));
    let all: Vec<_> = jobs(&content).into_iter().filter(flies).flat_map(|k| [(k.clone(), true), (k, false)]).collect();
    let bad: Vec<_> = all.iter().filter_map(|(key, near)| towed(&content, key, *near).err().map(|e| format!("{key}, near its end {near}: {e}"))).collect();
    assert!(all.len() > 20 && bad.is_empty(), "{} of {} failed:\n{}", bad.len(), all.len(), bad.join("\n"));
}

/// The stuck job of somebody who was towed back before the game knew what to do about it, in a save.
#[test]
fn a_job_stuck_after_a_tow_comes_right_when_the_game_opens() {
    tl_world::set_outposts(true);
    let disk = MemoryStorage::new();
    let content = Content::load(&data()).unwrap();
    let open = || {
        let mut g = Game::open(disk.clone(), content.clone(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), 1_000).unwrap();
        g.start = Start::Seat;
        g.offer_all_work(true);
        g.join(ANN, "Ann").unwrap();
        g
    };
    let mut g = open();
    let (ship, offer) = (g.jobs().player(ANN).unwrap().first_ship, g.jobs().offers(ANN).into_iter().find(|o| o.def == "first_repair").unwrap().id);
    g.request(ANN, TxId(7), Action::AcceptJob { offer }).unwrap();
    let goal = |g: &G| content.jobs["first_repair"].steps[usize::from(g.jobs().job(offer).unwrap().stage)].goal.clone();
    g.tell_jobs(Fact::Sat { who: ANN, ship });
    // Told that she left, she stands in her hangar all the same, as after such a tow.
    g.tell_jobs(Fact::Left { ship, station: "corrin" });
    assert_eq!(goal(&g), Goal::Burn);
    g.save();
    drop(g);
    let mut g = open();
    assert_eq!(goal(&g), Goal::Clearance("corrin".into()));
    // And by hand all the way, or with the Wick, she is there without a burn.
    g.tell_jobs(Fact::Left { ship, station: "corrin" });
    g.tell_jobs(Fact::Near { ship, station: "corrin" });
    assert_eq!(goal(&g), Goal::Burn, "only just out of the door");
    g.tell_jobs(Fact::Near { ship, station: "vantry" });
    assert_eq!(goal(&g), Goal::Air("oru".into()));
}
