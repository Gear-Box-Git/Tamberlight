//! A new player who earns a first ship, with every flight flown: the first delivery, then freight both
//! ways between Corrin and Vantry, and the ship seller. Then each ship for sale is flown there and back.

use glam::DVec3;
use std::{collections::HashMap, path::Path};
use tl_bots::{link::Incoming, pilot::{Pilot, Stage}, sim_link::{Quality, SimLink, Wire}};
use tl_core::{deal::*, msg::*, person::Stance, ship::{Assists, FlightMode, PilotInput}, AccountId, EntityId, FrameId, ItemId, TxId, Velocity};
use tl_flight::{ShipSpec, ShipState};
use tl_foot::FootState;
use tl_jobs::Content;
use tl_ledger::{derive_id, MemoryStorage};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};
use tl_world::{body, World};

const ME: AccountId = AccountId(1000);

struct Sim {
    game: Game<MemoryStorage>,
    world: World,
    now: u64,
    pilot: Pilot,
    wire: Wire,
    seq: u32,
    held: HashMap<AccountId, Control>,
    /// What the player was told since the last look.
    news: Vec<GameEvent>,
    refused: Vec<String>,
    faults: Vec<String>,
    falling: u32,
    /// The ship they bought, once it is out.
    bought: Option<(ItemId, &'static str)>,
    /// Comes in on her legs instead of the lift engines.
    slides: bool,
    /// Brings herself in with \"Land for me\".
    auto: bool,
}

fn open(disk: &MemoryStorage) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = tl_sim::cabin::SHIPS.iter().map(|m| (m.to_string(), tl_sim::cabin::ship_spec(m).unwrap().clone())).collect();
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_800_000_000).unwrap();
    game.start = Start::Flat;
    game.market = Some(tl_market::MarketSpec::standard());
    game.turn_on(Preview::Trade).unwrap();
    game
}

impl Sim {
    fn new() -> Self {
        let disk = MemoryStorage::new();
        let game = open(&disk);
        Self { game, world: World::tamber(), now: 0, pilot: Pilot::default(), wire: Wire::new(Quality::GOOD, 1), seq: 0, held: HashMap::new(), news: vec![], refused: vec![], faults: vec![], falling: 0, bought: None, slides: false, auto: false }
    }

    fn item(&self) -> ItemId {
        self.bought.map_or_else(|| self.game.jobs().player(ME).unwrap().first_ship, |b| b.0)
    }
    fn ship_id(&self) -> EntityId {
        self.game.ship(self.item()).unwrap().0
    }
    fn ship(&self) -> &ShipState {
        self.game.ship(self.item()).unwrap().1
    }
    fn foot(&self, who: AccountId) -> Option<FootState> {
        match self.game.own_view(who)?.1? {
            Own::Person { state, .. } => Some(*state),
            Own::Ship { .. } => None,
        }
    }
    fn flying(&self) -> bool {
        matches!(self.game.own_view(ME), Some((_, Some(Own::Ship { .. }))))
    }

    /// One tick of the world, and a look for things that must never happen.
    fn tick(&mut self) {
        self.now += 1;
        let held = &self.held;
        self.game.step(|who, _| held.get(&who).cloned().unwrap_or(Control::None));
        for (who, m) in self.game.take_out() {
            if who != ME {
                continue;
            }
            if let ToClient::Event(e) = &m {
                self.news.push(e.clone());
            }
            if self.wire.up {
                self.wire.to_client(self.now, Incoming::Msg(m));
            }
        }
        if self.now.is_multiple_of(2) && self.wire.up {
            if let Some((snap, _)) = self.game.snapshot(ME) {
                self.wire.to_client(self.now, Incoming::Snapshot(snap));
            }
        }
        let Some((_, ship)) = self.game.jobs().player(ME).and_then(|p| self.game.ship(p.first_ship)) else { return };
        if !ship.pose.pos.is_finite() || !ship.pose.rot.is_finite() || !ship.vel.linear.is_finite() {
            panic!("the ship is nowhere: {:?}", ship.pose);
        }
        let Some(foot) = self.foot(ME) else { return };
        assert!(foot.pos.is_finite() && foot.vel.is_finite(), "the player is nowhere: {foot:?}");
        let falls = !foot.grounded && !matches!(foot.stance, Stance::Seated | Stance::Float) && foot.climb.is_none();
        self.falling = if falls { self.falling + 1 } else { 0 };
        if self.falling == 300 {
            self.faults.push(format!("has been falling for 10 s at {:?}, {:.0} m/s", foot.pose(), foot.vel.length()));
        }
    }

    fn wait(&mut self, secs: f64) {
        (0..(secs * 30.0) as u32).for_each(|_| self.tick());
    }
    fn hold(&mut self, secs: f64, control: Control) {
        self.held.insert(ME, control);
        self.wait(secs);
    }
    fn fly(&mut self, secs: f64, input: PilotInput) {
        self.hold(secs, Control::Pilot(input));
    }
    fn ask_as(&mut self, who: AccountId, action: Action) -> Result<(), Refusal> {
        self.seq += 1;
        let r = self.game.request(who, TxId(derive_id("careless", &[who.0, self.seq.into()])), action.clone());
        if let (true, Err(e)) = (who == ME, &r) {
            self.refused.push(format!("{action:?}: {e:?}"));
        }
        r
    }
    fn ask(&mut self, action: Action) -> Result<(), Refusal> {
        self.ask_as(ME, action)
    }
    fn hail(&mut self, station: u16) {
        let _ = self.ask(Action::HailTower { station });
    }

    fn join(&mut self) {
        self.game.join(ME, "Bot").unwrap();
    }

    /// The sensible bot has the controls for one tick.
    fn bot(&mut self) {
        let was_up = self.wire.up;
        let mut joined = false;
        self.pilot.step(self.now, &mut SimLink { now: self.now, wire: &mut self.wire, seq: &mut self.seq, joined: &mut joined });
        if joined && !was_up {
            self.join();
        }
        let (inputs, requests) = self.wire.at_server(self.now);
        if let Some(i) = inputs.into_iter().max_by_key(|i| i.tick) {
            self.held.insert(ME, i.control);
        }
        for r in requests {
            let result = self.game.request(ME, TxId(derive_id("request", &[ME.0, r.seq.into()])), r.action);
            self.wire.to_client(self.now, Incoming::Msg(ToClient::Reply { seq: r.seq, result }));
        }
        self.tick();
    }
    fn bot_until(&mut self, secs: f64, done: impl Fn(&Sim) -> bool) -> bool {
        for _ in 0..(secs * 30.0) as u32 {
            self.bot();
            if done(self) {
                return true;
            }
        }
        false
    }
    /// The game as it is when a delivery first gets this far.
    fn get_to(&mut self, what: &str, done: impl Fn(&Sim) -> bool) {
        assert!(self.bot_until(1500.0, done), "never got to {what}: {:?} {:?}, step {:?}, player at {:.2?}, ship at {:.1?}", self.pilot.stage, self.pilot.refusals, self.pilot.job_stage, self.foot(ME).map(|f| (scene()[0].pose.rot.inverse() * (f.pos - scene()[0].pose.pos), f.stance, f.carrying)), self.in_hangar());
    }
    fn stage(&mut self, stage: Stage) {
        self.get_to(&format!("{stage:?}"), |s| s.pilot.stage == stage);
    }


    fn up(&self) -> DVec3 {
        let p = self.ship().pose;
        match p.frame {
            FrameId::Body(b) if b == body::ORU => p.pos.normalize_or(DVec3::Y),
            _ => DVec3::Y,
        }
    }
    /// The nearest hangar, and where the ship is in its axes.
    fn in_hangar(&self) -> Option<(usize, DVec3)> {
        let p = self.ship().pose;
        let at = |b: &tl_sim::Built| b.pose.rot.inverse() * (p.pos - b.pose.pos);
        let all = scene().iter().enumerate().filter(|(_, b)| b.name == "corrin_hangar" && b.pose.frame == p.frame);
        all.map(|(i, b)| (i, at(b))).min_by(|a, b| a.1.length().total_cmp(&b.1.length()))
    }

    /// One tick of levelling the ship, and turning it to face `nose`, while pushing it `way`.
    fn steer(&mut self, way: DVec3, nose: Option<DVec3>) {
        let (p, up) = (self.ship().pose, self.up());
        let inv = p.rot.inverse();
        let mut turn = DVec3::Y.cross(inv * up);
        // Upside down there is no telling which way to roll.
        if (inv * up).y < -0.99 {
            turn = DVec3::Z;
        }
        if let Some(nose) = nose.filter(|_| (inv * up).y > 0.9) {
            let to = inv * nose;
            turn += DVec3::Y * (-to.x).atan2(-to.z);
        }
        let mode = self.ship().visible.mode;
        let mode = if mode == FlightMode::Travel { FlightMode::Work } else { mode };
        self.fly(1.0 / 30.0, PilotInput { translate: inv * way, rotate: turn.clamp_length_max(1.0), lift_engines: true, gear_down: true, mode, ..Default::default() });
    }

    /// Levels the ship and pushes it one way, given in the axes of its frame. True once it has gone `far`.
    fn push(&mut self, secs: f64, way: DVec3, far: f64) -> bool {
        let start = self.ship().pose;
        for _ in 0..(secs * 30.0) as u32 {
            self.steer(way, None);
            if self.ship().pose.frame != start.frame || self.ship().pose.pos.distance(start.pos) > far {
                return true;
            }
        }
        false
    }

    fn state(&self) -> String {
        let s = self.ship();
        let h = self.in_hangar().map(|(i, p)| format!("{i} {p:.1}"));
        format!("{:.0} s, {:?} {:.0} speed {:.1} fuel {:.0} hull {:.3} down {} landing {} hangar {h:?} refused {:?}", self.secs(), s.pose.frame, s.pose.pos, s.vel.linear.length(), s.fuel, s.hull, s.on_ground(), s.landing.is_some(), self.refused.iter().rev().take(3).collect::<Vec<_>>())
    }
    fn ship_spec(&self) -> &'static ShipSpec {
        tl_sim::cabin::ship_spec(self.bought.map_or("tern", |b| b.1)).unwrap()
    }
    fn secs(&self) -> f64 {
        self.now as f64 / 30.0
    }
    fn money(&self) -> i64 {
        self.game.jobs().ledger().credits(ME)
    }
    fn at_corrin(&self) -> bool {
        self.ship().pose.frame == FrameId::Body(body::CORRIN)
    }

    // On foot: put where they are going, after the time the walk takes.

    fn walk_to(&mut self, building: usize, at: DVec3) {
        let there = scene()[building].out(at, glam::DQuat::IDENTITY);
        self.wait(40.0);
        self.game.move_person(ME, there);
        self.wait(1.0);
    }
    fn sit(&mut self) -> Result<(), String> {
        self.wait(40.0);
        let seat = tl_sim::cabin::cabin(self.bought.map_or("tern", |b| b.1)).unwrap().seats.iter().find(|s| s.name == "seat_pilot").unwrap().pos;
        self.stand_aboard(if self.bought.is_some() { seat } else { DVec3::new(0.0, 1.15, -16.4) });
        let target = self.ship_id();
        self.ask(Action::Interact { target, point: "seat_pilot".into() }).map_err(|e| format!("no seat: {e:?}"))
    }
    fn stand_aboard(&mut self, at: DVec3) {
        let pose = tl_core::Pose { frame: FrameId::Interior(self.ship_id()), pos: at, rot: glam::DQuat::IDENTITY };
        self.game.move_person(ME, pose);
        self.wait(0.5);
    }
    /// Out to the nearest pump, and back to the seat. What it cost.
    fn refuel(&mut self) -> Result<i64, String> {
        if self.flying() {
            self.ask(Action::LeaveSeat).map_err(|e| format!("cannot get up: {e:?}"))?;
        }
        let ship = self.ship().pose;
        let there = |b: &tl_sim::Built, p: &tl_sim::place::Point| self.world.change_frame(&b.out(p.at, glam::DQuat::IDENTITY), &Velocity::default(), ship.frame, self.game.tick()).map_or(f64::MAX, |x| x.0.pos.distance(ship.pos));
        let pumps = scene().iter().enumerate().flat_map(|(i, b)| b.place.points.iter().filter(|p| p.name.starts_with("term_fuel") || p.name == "term_ship").map(move |p| (i, p.clone(), there(b, p))));
        let (i, p, _) = pumps.min_by(|a, b| a.2.total_cmp(&b.2)).ok_or("no pump")?;
        self.walk_to(i, p.at + DVec3::Y * 0.05);
        let had = self.money();
        let target = self.game.building_named(scene()[i].name).unwrap();
        let target = if scene()[i].name == "corrin_hangar" { EntityId(i as u64 + 1) } else { target };
        let r = self.ask(Action::Interact { target, point: p.name.clone() });
        self.wait(1.0);
        r.map_err(|e| format!("pump {}: {e:?}", p.name))?;
        Ok(had - self.money())
    }

    // Jobs and the shop, from the seat.

    fn listen(&mut self, a: Action) -> Result<(), String> {
        self.news.clear();
        let what = format!("{a:?}");
        self.ask(a).map_err(|e| format!("{what}: {e:?}"))?;
        self.wait(0.3);
        Ok(())
    }
    fn jobs(&mut self) -> (Vec<JobCard>, Vec<JobCard>) {
        self.listen(Action::ListJobs).unwrap();
        self.news.iter().rev().find_map(|e| if let GameEvent::Jobs { offers, active, .. } = e { Some((offers.clone(), active.clone())) } else { None }).unwrap()
    }
    fn shop(&mut self) -> Result<Shop, String> {
        self.listen(Action::Deal(DealAsk::Shop))?;
        self.news.iter().rev().find_map(|e| if let GameEvent::Deal(DealNews::Shop(s)) = e { Some(s.clone()) } else { None }).ok_or("no shop".into())
    }
    fn shift(&mut self, aboard: bool) -> Result<usize, String> {
        self.wait(3.0);
        let shop = self.shop()?;
        if shop.cargo.is_empty() {
            return Err(format!("no job cargo to shift at {}: job {:?}, {}", shop.place, self.jobs().1, self.state()));
        }
        let items: Vec<_> = shop.cargo.iter().filter(|c| c.aboard != aboard).map(|c| c.item).collect();
        let n = items.len();
        self.listen(Action::Deal(DealAsk::Shift { items, aboard }))?;
        self.wait(5.0);
        Ok(n)
    }

    // Flying. Everything on the stick, throttle and switches.

    /// The ship in the axes of the hangar it was given: where it is, how fast it goes and how it is turned.
    fn by_hangar(&self, i: usize) -> (DVec3, DVec3, glam::DQuat) {
        let s = self.ship();
        let (p, v) = self.world.change_frame(&s.pose, &s.vel, FrameId::Body(body::CORRIN), self.game.tick()).unwrap();
        let h = scene()[i].pose;
        let inv = h.rot.inverse();
        (inv * (p.pos - h.pos), inv * v.linear, inv * p.rot)
    }
    /// One tick towards a speed given in the hangar's axes, facing out of it.
    fn towards(&mut self, i: usize, want: DVec3) {
        let (_, v, rot) = self.by_hangar(i);
        let inv = rot.inverse();
        let turn = {
            let (axis, angle) = inv.to_axis_angle();
            axis * if angle > std::f64::consts::PI { angle - std::f64::consts::TAU } else { angle }
        };
        let push = inv * (want - v) * 0.4;
        let help = Assists { hold_velocity: false, ..Default::default() };
        self.fly(1.0 / 30.0, PilotInput { mode: FlightMode::Work, translate: push.clamp(DVec3::NEG_ONE, DVec3::ONE), rotate: turn.clamp_length_max(1.0), assists: help, gear_down: true, ..Default::default() });
    }
    /// How high her middle goes through the hangar's door. The big ships stand higher than the small
    /// ones fly, and the Drudge has a metre to spare there, over and under together.
    fn high(&self) -> f64 {
        let legs = self.ship_spec().gear.feet.iter().map(|f| -f.y).fold(0.0, f64::max);
        (legs + 0.5).max(5.0)
    }
    fn fly_to_vantry(&mut self) -> Result<(), String> {
        self.news.clear();
        self.hail(body::CORRIN);
        self.fly(16.0, PilotInput { gear_down: true, ..Default::default() });
        let (i, _) = self.in_hangar().unwrap();
        let start = self.now;
        let high = self.high();
        while self.at_corrin() && self.ship().pose.pos.length() < 3000.0 {
            let (at, v, _) = self.by_hangar(i);
            if self.now > start + 30 * 300 {
                return Err(format!("never got out of the hangar: {}", self.state()));
            }
            let far = at.z < -56.0;
            let up = ((high - at.y) * 0.4 - v.y * 0.5).clamp(-0.3, 0.3);
            let on = if far { -1.0 } else if at.y > high - 0.4 || at.z < -3.0 { -0.3 } else { 0.0 };
            self.fly(1.0 / 30.0, PilotInput { translate: DVec3::new(0.0, if far { 0.0 } else { up }, on), lift_engines: !far, gear_down: true, ..Default::default() });
        }
        self.burn(body::ORU)?;
        self.hail(body::VANTRY);
        self.fly(0.5, PilotInput { lift_engines: true, ..Default::default() });
        for k in 0..4000 {
            self.fly(0.5, PilotInput { mode: FlightMode::Air, assists: Assists { autoland: true, ..Default::default() }, ..Default::default() });
            if self.ship().on_ground() && self.ship().vel.linear.length() < 0.5 || self.ship().hull <= 0.0 || self.ship().fuel <= 0.0 && k > 3000 {
                break;
            }
        }
        self.fly(5.0, PilotInput { gear_down: true, ..Default::default() });
        if self.ship().on_ground() && self.ship().hull > 0.0 { Ok(()) } else { Err(format!("did not land at Vantry: {}", self.state())) }
    }
    fn burn(&mut self, to: u16) -> Result<(), String> {
        if self.ship().burn.is_none() {
            self.ask(Action::PlotBurn { to: Some(to) }).map_err(|e| format!("no burn: {e:?}, {}", self.state()))?;
        }
        let (plan, had, t) = (self.ship().burn.unwrap().fuel(self.ship_spec()), self.ship().fuel, self.secs());
        for _ in 0..1500 {
            self.fly(0.5, PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() });
            if self.ship().burn.is_none() {
                println!("      burn: planned {plan:.0} kg, had {had:.0}, used {:.0}, {:.0} s", had - self.ship().fuel, self.secs() - t);
                return Ok(());
            }
        }
        Err(format!("the burn never ended: {}", self.state()))
    }
    fn fly_to_corrin(&mut self) -> Result<(), String> {
        self.hail(body::VANTRY);
        let up = self.up();
        self.push(120.0, up, 800.0);
        let (mut asked, start) = (0, self.now);
        while self.ship().burn.is_none() {
            let turn = DVec3::NEG_Z.cross(self.ship().pose.rot.inverse() * self.up());
            self.fly(1.0, PilotInput { rotate: turn.clamp_length_max(1.0), throttle: 1.0, mode: FlightMode::Air, ..Default::default() });
            asked += 1;
            if self.ask(Action::PlotBurn { to: Some(body::CORRIN) }).is_err() && (self.ship().fuel <= 0.0 || self.now > start + 30 * 900) {
                return Err(format!("no way home after {asked} tries: {}", self.state()));
            }
        }
        println!("      burn allowed after {:.0} s of climbing, fuel {:.0}, {:.0} km up", (self.now - start) as f64 / 30.0, self.ship().fuel, self.world.change_frame(&self.ship().pose, &Velocity::default(), FrameId::Body(body::ORU), self.game.tick()).unwrap().0.pos.length() / 1000.0 - 200.0);
        self.burn(body::CORRIN)?;
        self.dock()
    }
    /// The last ten kilometres by hand, backwards into the hangar the tower names.
    fn dock(&mut self) -> Result<(), String> {
        self.news.clear();
        self.hail(body::CORRIN);
        self.fly(0.1, PilotInput { assists: Assists { hold_velocity: false, ..Default::default() }, ..Default::default() });
        let pad = self.news.iter().find_map(|e| if let GameEvent::Tower { line: TowerLine::Cleared { pad }, .. } = e { Some(*pad) } else { None }).ok_or_else(|| format!("no pad: {:?}", self.news))?;
        let i = scene().iter().enumerate().filter(|(_, b)| b.name == "corrin_hangar").nth(pad.into()).unwrap().0;
        let start = self.now;
        // As in the game, she is down when the tower says so: a touch in the doorway is not the end.
        let landed = |s: &Self| s.news.iter().any(|e| matches!(e, GameEvent::Tower { line: TowerLine::Landed, .. }));
        while self.auto && !landed(self) {
            if self.now > start + 30 * 900 {
                return Err(format!("still up at {:.0}: {}", self.by_hangar(i).0, self.state()));
            }
            self.fly(1.0, PilotInput { mode: FlightMode::Air, assists: Assists { autoland: true, ..Default::default() }, gear_down: true, ..Default::default() });
        }
        if self.auto {
            self.fly(3.0, PilotInput { gear_down: true, ..Default::default() });
            let (at, hull) = (self.by_hangar(i).0, self.ship().hull);
            return if at.y < 8.0 && at.x.hypot(at.z) < 3.0 && hull == 1.0 { Ok(()) } else { Err(format!("landed at {at:.1}, hull {hull:.2}")) };
        }
        let high = self.high();
        while self.now < start + 30 * 900 {
            let at = self.by_hangar(i).0;
            // Well out in front first, then along the middle, then down on to the floor.
            let side = DVec3::new(at.x, at.y - high, 0.0);
            let aim = if at.z > -150.0 && side.length() > 8.0 && at.z < -40.0 || at.z > -900.0 && side.length() > 60.0 { DVec3::new(at.x, at.y, -2000.0) } else if side.length() > 4.0 && at.z < -100.0 { DVec3::new(0.0, high, at.z.min(-300.0)) } else { DVec3::new(0.0, high, 0.0) };
            let gap = aim - at;
            if at.z.abs() < 0.6 && at.x.abs() < 0.6 && at.length() < high + 3.0 {
                break;
            }
            let most = if at.length() < 90.0 { 6.0 } else { 250.0 };
            let speed = (gap.length() * 2.0 * 1.0).sqrt().min(most).min(gap.length() * 0.5 + 0.1);
            // Over the floor the lift engines carry her. Without them she slides in on her legs.
            if at.z > -70.0 && at.z < 60.0 && at.x.abs() < 20.0 && !self.slides {
                let (_, v, rot) = self.by_hangar(i);
                let way = rot.inverse() * DVec3::new(-at.x * 0.3, 0.0, (-at.z * 0.4).clamp(-4.0, 4.0)) / 30.0;
                let up = ((high - at.y) * 0.4 - v.y * 0.5).clamp(-0.3, 0.3);
                self.fly(1.0 / 30.0, PilotInput { translate: DVec3::new(way.x, up, way.z), lift_engines: true, gear_down: true, ..Default::default() });
                continue;
            }
            self.towards(i, gap.normalize_or_zero() * speed);
            if self.ship().hull <= 0.0 {
                return Err(format!("wrecked coming in: {}", self.state()));
            }
        }
        for _ in 0..60 {
            self.fly(0.5, PilotInput { translate: DVec3::NEG_Y * 0.1, lift_engines: true, gear_down: true, ..Default::default() });
            if self.ship().on_ground() {
                break;
            }
        }
        self.fly(3.0, PilotInput { gear_down: true, ..Default::default() });
        if self.ship().on_ground() && self.in_hangar().is_some_and(|h| h.1.length() < 8.0) { Ok(()) } else { Err(format!("did not land in the hangar: {}", self.state())) }
    }
}

struct Leg {
    from: f64,
    fuel: f64,
    money: i64,
}
impl Sim {
    fn mark(&self) -> Leg {
        Leg { from: self.secs(), fuel: self.ship().fuel, money: self.money() }
    }
    fn say(&self, l: &Leg, what: &str) {
        println!("  {:>5.1} min  {:>4.0} s  {:>6} credits ({:+})  fuel {:>5.0} ({:+.0})  hull {:.2}  {what}", self.secs() / 60.0, self.secs() - l.from, self.money(), self.money() - l.money, self.ship().fuel, self.ship().fuel - l.fuel, self.ship().hull);
    }
    /// Takes the best paid freight here, has it loaded, flies it over and hands it in.
    fn freight(&mut self, keys: &[&str]) -> Result<(), String> {
        let l = self.mark();
        let (offers, active) = self.jobs();
        if !active.is_empty() {
            return Err(format!("still on {:?}", active.iter().map(|j| (&j.key, j.stage)).collect::<Vec<_>>()));
        }
        let offer = keys.iter().find_map(|k| offers.iter().find(|o| o.key == *k)).ok_or_else(|| format!("none of {keys:?} on the board, only {:?}", offers.iter().map(|o| &o.key).collect::<Vec<_>>()))?;
        self.listen(Action::AcceptJob { offer: offer.id })?;
        self.wait(20.0); // reading the board
        let n = self.shift(true)?;
        self.say(&l, &format!("took {} and {n} crates", offer.key));
        let l = self.mark();
        if self.at_corrin() { self.fly_to_vantry()? } else { self.fly_to_corrin()? }
        self.say(&l, "flown");
        let l = self.mark();
        let n = self.shift(false)?;
        self.wait(2.0);
        let left = self.jobs().1;
        self.say(&l, &format!("handed in {n}{}", if left.is_empty() { String::new() } else { format!(", but still on it: stage {} {:?}", left[0].stage, left[0].notes) }));
        if left.is_empty() { Ok(()) } else { Err(format!("not paid: {}", self.state())) }
    }
    /// Buys as many crates as asked, money and hold allow, and flies them over to sell, on a trading job if it is offered.
    fn trade(&mut self, key: &str, good: &str, crates: usize) -> Result<(), String> {
        let l = self.mark();
        if let Some(o) = self.jobs().0.iter().find(|o| o.key == key) {
            let id = o.id;
            self.listen(Action::AcceptJob { offer: id })?;
        }
        self.wait(20.0);
        let shop = self.shop()?;
        let row = shop.shelves.iter().find(|r| r.good == good).ok_or("not sold here")?.clone();
        let n = row.buy.iter().take(crates).filter(|c| **c <= self.money()).count();
        if n == 0 {
            return Err(format!("cannot afford one crate of {good}: {:?} with {}", row.buy.first(), self.money()));
        }
        self.listen(Action::Deal(DealAsk::Buy { good: good.into(), crates: n as u32, at_most: row.buy[n - 1], aboard: true }))?;
        self.say(&l, &format!("bought {n} crates of {good}"));
        let f = self.mark();
        if self.at_corrin() { self.fly_to_vantry()? } else { self.fly_to_corrin()? }
        self.say(&f, "flown");
        self.wait(3.0);
        let shop = self.shop()?;
        let items: Vec<_> = shop.crates.iter().map(|c| c.item).collect();
        self.listen(Action::Deal(DealAsk::Sell { items, at_least: 1 }))?;
        self.wait(2.0);
        let left = self.jobs().1.iter().map(|j| (j.key.clone(), j.stage, j.done)).collect::<Vec<_>>();
        self.say(&l, &format!("sold, this trip in all. Job left {left:?}"));
        if let Some(j) = self.jobs().1.first() { let job = j.id; let _ = self.ask(Action::AbandonJob { job }); }
        Ok(())
    }
    fn tank(&mut self) -> Result<(), String> {
        let l = self.mark();
        let r = self.refuel();
        self.sit()?;
        self.say(&l, &format!("fuel {r:?}"));
        r.map(drop)
    }
}

const DOWN: [&str; 2] = ["hauling_twenty_tonnes_of_plate", "trading_tea_for_the_tea_house"];
const UP: [&str; 1] = ["hauling_food_by_the_tonne"];

fn whole_loop(tank_up: bool, price: i64) -> Result<(), String> {
    let mut s = Sim::new();
    s.join();
    s.wait(1.0);
    let l = s.mark();
    s.stage(Stage::Paid);
    s.say(&l, "first delivery, from the flat to its pay");
    s.held.clear();
    s.wire.cut();
    let l = s.mark();
    s.sit()?;
    s.say(&l, "back in the seat");
    for _ in 0..std::env::var("TRIPS").map_or(40, |t| t.parse().unwrap()) {
        if s.at_corrin() && s.money() >= price {
            break;
        }
        if tank_up {
            s.tank()?;
        }
        let r = if std::env::var("TRADE").is_ok() {
            if s.at_corrin() { s.trade("trading_tea_for_the_tea_house", "tea_and_coffee", 10) } else { s.trade("trading_water_for_the_ring", "drinking_water", 12) }
        } else if s.at_corrin() { s.freight(&DOWN) } else { s.freight(&UP) };
        if let Some(e) = r.as_ref().err().filter(|_| s.ship().fuel <= 0.0) {
            let l = s.mark();
            println!("  dry: {}", e.chars().take(60).collect::<String>());
            println!("  tow: {:?}", s.ask(Action::Say { channel: Channel::Nearby, text: "/tow".into() }));
            s.fly(5.0, PilotInput { gear_down: true, ..Default::default() });
            s.say(&l, &format!("towed. {:.0} {:?}", s.ship().pose.pos, s.ship().pose.frame));
            println!("  cargo: {:?}, job left {:?}", s.shift(false), s.jobs().1.iter().map(|j| (&j.key, j.stage)).collect::<Vec<_>>());
            s.say(&l, "after the tow");
            continue;
        }
        r.map_err(|e| format!("{e}\n    refused {:?}", s.refused.iter().rev().take(4).collect::<Vec<_>>()))?;
    }
    s.ask(Action::LeaveSeat).map_err(|e| format!("{e:?}"))?;
    s.walk_to(0, DVec3::new(25.0, 0.1, 3.0));
    let l = s.mark();
    s.listen(Action::Deal(DealAsk::BuyShip { model: "stray".into(), at_most: price }))?;
    let new = s.news.iter().rev().find_map(|e| if let GameEvent::Deal(DealNews::Ships { mine, .. }) = e { mine.iter().find(|m| m.in_store).map(|m| m.ship) } else { None }).ok_or("no new ship in the list")?;
    s.listen(Action::Deal(DealAsk::BringShip { ship: new }))?;
    s.wait(2.0);
    let (id, st) = s.game.ship(new).ok_or("not brought out")?;
    let ok = st.on_ground();
    println!("  {:>5.1} min  bought a Stray for {}, {} credits left, standing in the hangar {ok}, fuel {:.0}, {id:?}", s.secs() / 60.0, l.money - s.money(), s.money(), st.fuel);
    println!("  her tank holds {:.0}", tl_sim::cabin::ship_spec("stray").unwrap().fuel_capacity);
    let seat = tl_sim::cabin::cabin("stray").unwrap().seats.iter().find(|s| s.name == "seat_pilot").unwrap().pos;
    s.game.move_person(ME, tl_core::Pose { frame: FrameId::Interior(id), pos: seat, rot: glam::DQuat::IDENTITY });
    s.ask(Action::Interact { target: id, point: "seat_pilot".into() }).map_err(|e| format!("{e:?}"))?;
    s.wait(1.0);
    for o in s.jobs().0.into_iter().filter(|o| o.key.starts_with("hauling") || o.key.starts_with("trading")) {
        let r = s.ask(Action::AcceptJob { offer: o.id });
        println!("  in the Stray, {} for {}: {r:?}", o.key, o.pay);
        if r.is_ok() {
            s.wait(1.0);
            let Some(j) = s.jobs().1.first().cloned() else { continue };
            let shop = s.shop();
            println!("     {:?}", shop.map(|p| p.cargo.len()));
            let r = s.shop().map(|p| p.cargo.iter().map(|c| c.item).collect::<Vec<_>>()).map(|items| s.ask(Action::Deal(DealAsk::Shift { items, aboard: true })));
            println!("     loading: {r:?}");
            println!("     given up {:?}, credits {}", s.ask(Action::AbandonJob { job: j.id }), s.money());
            s.wait(1.0);
        }
    }
    if !s.faults.is_empty() { println!("  faults {:?}", s.faults); }
    Ok(())
}

#[test]
fn a_new_player_flies_from_nothing_to_a_first_ship() {
    whole_loop(std::env::var("DRY").is_err(), 24_000).unwrap();
}

/// Ready to go home from Vantry with a full tank, or over the ring after the burn.
fn off_the_ring() -> Sim {
    let mut s = Sim::new();
    s.game.start = Start::Seat;
    s.join();
    s.wait(1.0);
    s.fly_to_vantry().unwrap();
    s.refuel().unwrap();
    s.sit().unwrap();
    s.hail(body::VANTRY);
    let up = s.up();
    s.push(120.0, up, 800.0);
    while s.ship().burn.is_none() {
        let turn = DVec3::NEG_Z.cross(s.ship().pose.rot.inverse() * s.up());
        s.fly(1.0, PilotInput { rotate: turn.clamp_length_max(1.0), throttle: 1.0, mode: FlightMode::Air, ..Default::default() });
        let _ = s.ask(Action::PlotBurn { to: Some(body::CORRIN) });
    }
    s.burn(body::CORRIN).unwrap();
    s
}

/// "Land for me" has to end on the floor of the hangar, not on its roof.
#[test]
fn the_landing_computer_brings_a_ship_into_the_hangar() {
    let mut wrong = vec![];
    let auto = |mode| PilotInput { mode, assists: Assists { autoland: true, ..Default::default() }, gear_down: true, ..Default::default() };
    for (what, way) in [("as the burn leaves you", None), ("in front of the hangar", Some(DVec3::new(0.0, 5.0, -600.0))), ("in front and above", Some(DVec3::new(0.0, 300.0, -500.0))), ("beside", Some(DVec3::new(500.0, 100.0, -200.0)))] {
        let mut s = off_the_ring();
        s.hail(body::CORRIN);
        s.fly(0.3, PilotInput::default());
        if let Some(way) = way {
            for _ in 0..30 * 500 {
                let gap = way - s.by_hangar(0).0;
                if gap.length() < 10.0 { break; }
                s.towards(0, gap.normalize_or_zero() * gap.length().mul_add(0.3, 0.2).min(80.0));
            }
        }
        let from = s.by_hangar(0).0;
        for k in 0..600 {
            s.fly(1.0, auto(FlightMode::Air));
            if s.ship().is_down() { break; }
            if k == 599 { break; }
        }
        let at = s.by_hangar(0).0;
        if !s.ship().is_down() || at.y > 6.0 || at.length() > 25.0 || s.ship().hull < 1.0 {
            wrong.push(what);
        }
        println!("AUTO {what}, from {from:.0}: down {} at {:.1} after {:.0} s, hull {:.2}, landing still set {}", s.ship().is_down(), s.by_hangar(0).0, s.secs(), s.ship().hull, s.ship().landing.is_some());
    }
    assert!(wrong.is_empty(), "{wrong:?}");
}


#[test]
fn every_ship_for_sale_flies_to_vantry_and_home() {
    let all: Vec<_> = tl_market::ships::ships();
    std::thread::scope(|t| {
        for (row, auto) in all.iter().flat_map(|row| [(row, false), (row, true)]) {
            t.spawn(move || {
                let mut out = vec![];
                let model: &'static str = tl_sim::cabin::SHIPS.iter().find(|m| **m == row.model).unwrap();
                let mut s = Sim::new();
                if row.fights {
                    s.game.turn_on(Preview::Combat).unwrap(); // or she is not for sale
                }
                s.join();
                s.wait(1.0);
                s.game.give(TxId(77), &tl_ledger::Entry::credits(tl_ledger::Holder::wallet(tl_ledger::MINT), tl_ledger::Holder::wallet(ME), 500_000));
                s.walk_to(0, DVec3::new(25.0, 0.1, 3.0));
                s.listen(Action::Deal(DealAsk::BuyShip { model: model.into(), at_most: row.price })).unwrap();
                let new = s.news.iter().rev().find_map(|e| if let GameEvent::Deal(DealNews::Ships { mine, .. }) = e { mine.iter().find(|m| m.in_store).map(|m| m.ship) } else { None }).unwrap();
                s.listen(Action::Deal(DealAsk::BringShip { ship: new })).unwrap();
                s.bought = Some((new, model));
                s.auto = auto;
                s.wait(2.0);
                let tank = s.ship_spec().fuel_capacity;
                out.push(format!("{model}: tank {tank:.0}, has {:.0}", s.ship().fuel));
                let mut go = || -> Result<(), String> {
                    s.sit()?;
                    let l = s.mark();
                    s.fly_to_vantry()?;
                    out.push(format!("down {:.0} s, fuel left {:.0} %, hull {:.2}", s.secs() - l.from, 100.0 * s.ship().fuel / tank, s.ship().hull));
                    out.push(format!("pump {:?}", s.refuel()));
                    s.sit()?;
                    let l = s.mark();
                    s.fly_to_corrin()?;
                    out.push(format!("home {:.0} s, fuel left {:.0} %, hull {:.2}", s.secs() - l.from, 100.0 * s.ship().fuel / tank, s.ship().hull));
                    Ok(())
                };
                if let Err(e) = go() { panic!("{model}, landing herself {auto}: {e}"); }
                println!("NEW landing herself {auto}, {}", out.join("; "));
            });
        }
    });
}

/// Touching the floor inside the door and sliding on to the pad is a landing like any other.
#[test]
fn a_ship_that_slides_on_to_its_pad_has_landed() {
    let mut s = off_the_ring();
    s.slides = true;
    s.dock().unwrap();
    s.wait(5.0);
    assert!(s.news.iter().any(|e| matches!(e, GameEvent::Tower { line: TowerLine::Landed, .. })), "{}", s.state());
}
