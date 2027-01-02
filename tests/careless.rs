//! Beginners who do everything wrong, on the real server's game, with real controls and requests:
//! they ram walls, land on their roof, run dry, wander off in flight and quit at awkward moments.
//! Afterwards somebody sensible takes over. Whatever they cannot put right is a dead end.

use glam::DVec3;
use std::{collections::HashMap, path::Path};
use tl_bots::{link::Incoming, pilot::{Pilot, Stage}, sim_link::{Quality, Rng, SimLink, Wire}};
use tl_core::{msg::*, person::Stance, ship::{Assists, FlightMode, PilotInput}, AccountId, EntityId, FrameId, ItemId, TxId, Velocity};
use tl_flight::{ShipSpec, ShipState};
use tl_foot::FootState;
use tl_jobs::Content;
use tl_ledger::{derive_id, MemoryStorage};
use tl_server::game::{Game, Start};
use tl_sim::{scene, Own};
use tl_world::{body, Environment, World};

const ME: AccountId = AccountId(1000);
const FRIEND: AccountId = AccountId(1001);
/// A delivery takes a sensible bot about twenty minutes from the flat.
const ENOUGH: f64 = 2700.0;

struct Sim {
    disk: MemoryStorage,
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
}

fn open(disk: &MemoryStorage) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_800_000_000).unwrap();
    game.start = Start::Flat;
    game
}

impl Sim {
    fn new() -> Self {
        let disk = MemoryStorage::new();
        let game = open(&disk);
        Self { disk, game, world: World::tamber(), now: 0, pilot: Pilot::default(), wire: Wire::new(Quality::GOOD, 1), seq: 0, held: HashMap::new(), news: vec![], refused: vec![], faults: vec![], falling: 0 }
    }

    fn item(&self) -> ItemId {
        self.game.jobs().player(ME).unwrap().first_ship
    }
    fn ship_id(&self) -> EntityId {
        self.game.ship(self.item()).unwrap().0
    }
    fn ship(&self) -> &ShipState {
        self.game.ship(self.item()).unwrap().1
    }
    fn ship_mut(&mut self) -> &mut ShipState {
        let item = self.item();
        self.game.ship_mut(item).unwrap()
    }
    fn foot(&self, who: AccountId) -> Option<FootState> {
        match self.game.own_view(who)?.1? {
            Own::Person { state, .. } => Some(*state),
            Own::Ship { .. } | Own::Rover { .. } => None,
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

    /// The player is gone, and comes back as whoever knows what they are doing.
    fn drop_line(&mut self) {
        self.wire.cut();
        self.held.remove(&ME);
        self.game.leave(ME);
    }
    fn kill_server(&mut self) {
        self.wire.cut();
        self.held.clear();
        self.game = open(&self.disk);
        if let Err(e) = tl_ledger::Ledger::open(self.disk.clone()).unwrap().audit() {
            self.faults.push(format!("books wrong after a kill: {e}"));
        }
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

    fn on_foot(&mut self, secs: f64, input: FootInput) {
        self.hold(secs, Control::Foot(input));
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

    /// What someone sensible does first with a ship in a bad spot. Says what is wrong if nothing helps.
    fn make_safe(&mut self) -> Result<(), String> {
        let wrecked = self.ship().hull <= 0.0 || self.ship().fuel <= 0.0;
        if wrecked || !self.flying() {
            return if wrecked { self.tow("dead ship") } else { Ok(()) };
        }
        let dead = |s: &Sim| s.ship().faults.engines_dead || s.ship().fuel <= 0.0;
        let frame = self.ship().pose.frame;
        if frame == FrameId::Body(body::ORU) && !self.pilot_is_home() {
            let up = self.up();
            if self.ship().pose.pos.length() - ground(self) < 200.0 && !self.push(60.0, up, 250.0) {
                return self.tow("cannot take off");
            }
            return Ok(());
        }
        if frame != FrameId::Body(body::CORRIN) {
            return Ok(());
        }
        let Some((i, at)) = self.in_hangar() else { return Ok(()) };
        let level = self.ship().pose.up().y > 0.98 && self.ship().pose.forward().dot(scene()[i].pose.forward()) > 0.98;
        // As it was parked, or lined up in the doorway.
        if level && at.x.abs() < 1.5 && at.y > 3.0 && at.y < 6.5 && at.z > -56.0 && at.z < 3.0 {
            return Ok(());
        }
        // Only the tower opens the main door.
        self.hail(body::CORRIN);
        self.push(14.0, DVec3::ZERO, 1000.0);
        let home = scene()[i].pose;
        let (mut best, mut since, mut detour) = (f64::INFINITY, self.now, DVec3::ZERO);
        let began = self.now;
        while self.now < began + 120 * 30 {
            let p = self.ship().pose;
            let at = home.rot.inverse() * (p.pos - home.pos);
            if dead(self) {
                return self.tow("died getting free");
            }
            // Fallen through the floor is outside too.
            if at.z < -70.0 || at.length() > 90.0 || at.y < -3.0 {
                let away = if at.z < -60.0 { home.forward() } else { p.pos.normalize() };
                self.push(200.0, away, 500.0);
                let away = self.ship().pose.pos.normalize();
                self.push(300.0, away, 3500.0);
                return if dead(self) { self.tow("died getting away") } else { Ok(()) };
            }
            let to_door = home.rot * DVec3::new(-at.x * 0.3, (5.0 - at.y) * 0.4, 0.0).clamp(DVec3::splat(-0.3), DVec3::splat(0.3));
            let turned = p.forward().dot(home.forward());
            let lined_up = at.x.abs() < 0.8 && (at.y - 5.0).abs() < 0.8 && turned > 0.99 && p.up().y > 0.98;
            let way = if detour != DVec3::ZERO { detour } else if lined_up { to_door + home.forward() * 0.4 } else { to_door };
            self.steer(way, Some(home.forward()));
            // Blocked: back off some other way for a moment.
            let left = at.x.abs() + (at.y - 5.0).abs() + (at.z + 70.0).max(0.0) + 10.0 * (1.0 - turned) + 10.0 * (1.0 - p.up().y);
            if left < best - 0.3 {
                (best, since) = (left, self.now);
            }
            let stuck = self.now - since;
            detour = match stuck / 90 {
                0 | 1 => DVec3::ZERO,
                n => home.rot * [DVec3::Z, DVec3::NEG_Z, DVec3::Y, DVec3::X, DVec3::NEG_X, DVec3::NEG_Y][(n / 2 % 6) as usize] * if n % 2 == 0 { 0.4 } else { 0.0 },
            };
        }
        self.tow("jammed")
    }
    /// Asks for a tow, which leaves the ship fit to fly.
    fn tow(&mut self, why: &str) -> Result<(), String> {
        let said = self.ask(Action::Say { channel: Channel::Nearby, text: "/tow".into() });
        self.wait(1.0);
        let s = self.ship();
        if said.is_ok() && s.hull > 0.0 && s.fuel > 0.0 {
            // Whoever flies on starts afresh from where she stands now.
            self.drop_line();
            return Ok(());
        }
        Err(format!("{why}, and the tow says {said:?}: hull {:.2}, fuel {:.0}, at {:.0?}, hangar {:?}", s.hull, s.fuel, s.pose, self.in_hangar().map(|h| (h.0, h.1.round()))))
    }
    fn pilot_is_home(&self) -> bool {
        self.pilot.job_stage.is_some_and(|s| s >= 8)
    }

    /// Hands the game to someone sensible. `Err` says why the delivery cannot be finished.
    fn recover(&mut self) -> Result<f64, String> {
        let began = self.now;
        self.drop_line();
        self.bot_until(0.5, |_| false);
        let (mut tried, mut lost, mut towed) = (0, 0, 0);
        // Long enough to get back to the seat from anywhere aboard or beside the ship.
        for _ in 0..40 {
            self.leave_lock();
            let was = self.ship().pose;
            let step = self.pilot.job_stage;
            let quiet = self.pilot.position();
            let dead = self.ship().hull <= 0.0 || self.ship().fuel <= 0.0;
            if dead {
                towed += 1;
                if towed > 4 {
                    return Err("towed four times and dead again".into());
                }
            }
            if dead || self.flying() && tried < 3 {
                self.make_safe()?;
                tried += 1;
            }
            let boarded = !self.flying();
            if self.bot_until(60.0, |s| s.pilot.stage == Stage::Paid || boarded && s.flying()) {
                if self.pilot.stage == Stage::Paid {
                    return Ok((self.now - began) as f64 / 30.0);
                }
                tried = 0;
                continue;
            }
            let ship = self.ship().pose;
            let moved = ship.frame != was.frame || ship.pos.distance(was.pos) > 1.0;
            let me = self.pilot.position();
            let walked = me.zip(quiet).is_none_or(|(a, b)| a.frame != b.frame || a.pos.distance(b.pos) > 0.5);
            let burning = self.ship().burn.is_some_and(|b| b.elapsed.is_some());
            if !moved && !walked && !burning && step == self.pilot.job_stage && self.pilot.stage != Stage::Queueing && tried >= 2 {
                // Such as a ship on the pad that has lost its legs.
                towed += 1;
                if towed > 4 {
                    break;
                }
                self.tow("stuck")?;
                tried = 0;
                continue;
            }
            if !moved && !walked && !self.flying() {
                // The bot only knows the ways it needs. A player looks round, opens the nearest door and tries again.
                lost += 1;
                if lost > 6 {
                    break;
                }
                if lost == 3 {
                    let _ = self.tow("shut in");
                }
                wander(self, &mut Rng(lost), 20.0);
                self.drop_line();
                continue;
            }
            if (self.now - began) as f64 > ENOUGH * 30.0 {
                break;
            }
        }
        let foot = self.foot(ME);
        Err(format!("{:?} at job step {:?}; hull {:.2}, fuel {:.0}, ship {:?} up {:.2}, hangar {:?}; me {:?} grounded {:?}; refused {:?}", self.pilot.stage, self.pilot.job_stage, self.ship().hull, self.ship().fuel, self.ship().pose.frame, self.ship().pose.up().dot(self.up()), self.in_hangar(), foot.map(|f| (f.frame, f.pos, f.stance)), foot.map(|f| f.grounded), self.pilot.refusals.iter().rev().take(3).collect::<Vec<_>>()))
    }
}

/// Distance from Oru's middle to the land under the ship.
fn ground(s: &Sim) -> f64 {
    s.world.body(body::ORU).unwrap().radius + s.world.height(body::ORU, s.ship().pose.pos.normalize_or(DVec3::Y))
}
/// Over whatever is below, roofs and pads too.
fn height(s: &Sim) -> f64 {
    tl_sim::ground_under(&s.world, &s.ship().pose, s.game.tick()).map_or(f64::INFINITY, |g| g.height)
}
fn go(z: f64) -> PilotInput {
    PilotInput { translate: DVec3::new(0.0, 0.0, -z), lift_engines: true, gear_down: true, ..Default::default() }
}
fn lift(y: f64) -> PilotInput {
    PilotInput { translate: DVec3::Y * y, lift_engines: true, gear_down: true, ..Default::default() }
}
fn axis(rng: &mut Rng) -> f64 {
    // Often nothing, often everything.
    (rng.unit() * 6.0 - 3.0).clamp(-1.0, 1.0)
}
/// Leans on random controls.
fn flail(s: &mut Sim, rng: &mut Rng, secs: f64) {
    let until = s.now + (secs * 30.0) as u64;
    while s.now < until {
        let input = PilotInput {
            translate: DVec3::new(axis(rng), axis(rng), axis(rng)),
            rotate: DVec3::new(axis(rng), axis(rng), axis(rng)),
            throttle: axis(rng).max(0.0),
            mode: [FlightMode::Work, FlightMode::Travel, FlightMode::Air][(rng.unit() * 3.0) as usize],
            gear_down: rng.unit() < 0.6,
            panels_open: rng.unit() < 0.3,
            lift_engines: rng.unit() < 0.6,
            boost: rng.unit() < 0.3,
            assists: Assists { hold_velocity: rng.unit() < 0.7, limit_g: rng.unit() < 0.7, landing: rng.unit() < 0.7, autoland: rng.unit() < 0.1, ..Default::default() },
            ..Default::default()
        };
        s.fly(0.5 + rng.unit() * 4.0, input);
        if rng.unit() < 0.15 {
            s.hail(if rng.unit() < 0.5 { body::CORRIN } else { body::VANTRY });
        }
    }
}
/// Wanders about on foot, using whatever is near.
fn wander(s: &mut Sim, rng: &mut Rng, secs: f64) {
    let until = s.now + (secs * 30.0) as u64;
    let mut yaw = 0.0;
    while s.now < until {
        yaw += axis(rng) * 2.0;
        s.on_foot(0.3 + rng.unit() * 2.0, FootInput { move_dir: DVec3::NEG_Z, yaw, run: rng.unit() < 0.5, jump: rng.unit() < 0.3, crouch: rng.unit() < 0.1, ..Default::default() });
        if rng.unit() < 0.5 {
            use_something(s, rng);
        }
    }
}
fn use_something(s: &mut Sim, rng: &mut Rng) {
    let ship = s.ship_id();
    let cabin = tl_sim::cabin::cabin("tern").unwrap();
    let Some(foot) = s.foot(ME) else { return };
    if foot.frame == FrameId::Interior(ship) {
        let near = cabin.doors.iter().filter(|d| d.pos.distance(foot.pos) < 2.0);
        let near: Vec<_> = near.map(|d| d.name.clone()).collect();
        if !near.is_empty() {
            let point = near[(rng.unit() * near.len() as f64) as usize].clone();
            let _ = s.ask(Action::Interact { target: ship, point });
        }
    }
}

type Mishap = fn(&mut Sim, &mut Rng);

fn loaded(s: &mut Sim) {
    s.stage(Stage::LeavingCorrin);
}
fn outside(s: &mut Sim) {
    s.get_to("the open", |s| s.in_hangar().is_some_and(|h| h.1.z < -90.0));
}
fn burning(s: &mut Sim) {
    s.get_to("the burn", |s| s.ship().burn.is_some_and(|b| b.elapsed.is_some_and(|t| t > 10.0)));
}
fn over_oru(s: &mut Sim, height: f64) {
    s.get_to("Oru", |s| s.ship().pose.frame == FrameId::Body(body::ORU) && s.ship().pose.pos.length() - ground(s) < height);
}

/// Everything a beginner might do, by name. Seeds change the numbers.
const ALL: &[(&str, u64, Mishap)] = &[
    ("nothing goes wrong", 1, |s, _| loaded(s)),
    ("full throttle in the hangar", 2, |s, r| {
        loaded(s);
        s.fly(0.5 + 4.0 * r.unit(), lift(0.5));
        s.fly(3.0 + 5.0 * r.unit(), PilotInput { throttle: 1.0, ..go(1.0) });
    }),
    ("gentle bump on the shut main door", 2, |s, r| {
        loaded(s);
        s.fly(1.0, lift(0.2));
        s.fly(10.0 + 10.0 * r.unit(), go(0.2 + 0.2 * r.unit()));
    }),
    ("sideways into the walls", 2, |s, r| {
        loaded(s);
        s.fly(1.0, lift(0.2));
        s.fly(6.0, PilotInput { translate: DVec3::new(if r.unit() < 0.5 { 1.0 } else { -1.0 }, 0.0, 0.0), ..go(0.0) });
    }),
    ("up into the roof", 1, |s, _| {
        loaded(s);
        s.fly(6.0, lift(1.0));
    }),
    ("spinning in the hangar", 2, |s, r| {
        loaded(s);
        s.fly(1.5, lift(0.3));
        s.fly(4.0 + 6.0 * r.unit(), PilotInput { rotate: DVec3::new(axis(r), axis(r), axis(r)), ..lift(0.0) });
    }),
    ("flailing in the hangar", 2, |s, r| {
        loaded(s);
        if r.unit() < 0.5 {
            s.hail(body::CORRIN);
        }
        flail(s, r, 40.0);
    }),
    ("crooked through the doorway", 2, |s, r| {
        loaded(s);
        s.hail(body::CORRIN);
        s.wait(15.0);
        s.fly(1.0, lift(0.3));
        s.fly(1.5, PilotInput { rotate: DVec3::Y * (r.unit() - 0.5) * 2.0, ..lift(0.0) });
        s.fly(12.0, go(0.3 + 0.7 * r.unit()));
    }),
    ("too high through the doorway", 2, |s, r| {
        loaded(s);
        s.hail(body::CORRIN);
        s.wait(15.0);
        s.fly(1.5 + 1.5 * r.unit(), lift(0.6));
        s.fly(12.0, go(0.5 + 0.5 * r.unit()));
    }),
    ("flailing outside the hangar", 2, |s, r| {
        outside(s);
        flail(s, r, 40.0);
    }),
    ("back into the hangar the wrong way round", 2, |s, r| {
        outside(s);
        s.fly(20.0 + 10.0 * r.unit(), PilotInput { translate: DVec3::Z, ..lift(0.0) });
    }),
    ("full speed into the hub", 2, |s, r| {
        outside(s);
        s.fly(5.0 + 5.0 * r.unit(), PilotInput { rotate: DVec3::Y, ..lift(0.0) });
        s.fly(20.0, PilotInput { throttle: 1.0, boost: true, ..go(1.0) });
    }),
    ("tank dry in open space", 1, |s, _| {
        outside(s);
        s.fly(20.0, go(1.0));
        s.ship_mut().fuel = 5.0;
        s.fly(20.0, PilotInput { throttle: 1.0, boost: true, ..go(1.0) });
    }),
    ("burned with too little fuel left to land", 1, |s, _| {
        burning(s);
        s.ship_mut().fuel = 60.0;
    }),
    ("out of the burn half way", 2, |s, r| {
        burning(s);
        s.bot_until(5.0 + 60.0 * r.unit(), |_| false);
        s.fly(10.0, PilotInput { mode: FlightMode::Work, ..Default::default() });
    }),
    ("out of the seat in a burn", 2, |s, r| {
        burning(s);
        let _ = s.ask(Action::LeaveSeat);
        wander(s, r, 30.0);
    }),
    ("out of the seat in open space", 2, |s, r| {
        outside(s);
        let _ = s.ask(Action::LeaveSeat);
        wander(s, r, 60.0);
    }),
    ("out of the seat while hovering in the hangar", 2, |s, r| {
        loaded(s);
        s.fly(1.5, lift(0.3));
        let _ = s.ask(Action::LeaveSeat);
        wander(s, r, 30.0);
    }),
    ("out of the seat during autoland", 2, |s, r| {
        s.stage(Stage::Landing);
        s.bot_until(5.0 + 60.0 * r.unit(), |_| false);
        let _ = s.ask(Action::LeaveSeat);
        wander(s, r, 60.0);
    }),
    ("let go of everything over Oru", 1, |s, _| {
        over_oru(s, 15_000.0);
        s.fly(120.0, PilotInput { mode: FlightMode::Air, assists: Assists { hold_velocity: false, ..Default::default() }, ..Default::default() });
    }),
    ("steep dive on Oru", 1, |s, _| {
        over_oru(s, 8_000.0);
        s.fly(5.0, PilotInput { rotate: DVec3::NEG_X, mode: FlightMode::Air, ..Default::default() });
        s.fly(40.0, PilotInput { throttle: 1.0, mode: FlightMode::Air, ..Default::default() });
    }),
    ("down on wild ground", 2, |s, r| {
        over_oru(s, 1_500.0);
        s.bot_until(300.0, |s| height(s) < 400.0);
        let way = PilotInput { mode: FlightMode::Air, translate: DVec3::new(r.unit() - 0.5, 0.0, -r.unit()), ..lift(0.0) };
        s.fly(20.0, way);
        for _ in 0..600 {
            let down = PilotInput { translate: DVec3::Y * if height(s) > 60.0 { -1.0 } else { -0.15 }, mode: FlightMode::Air, ..lift(0.0) };
            s.fly(0.5, down);
            if s.ship().on_ground() || s.ship().telemetry.touchdown > 0.0 {
                break;
            }
        }
        s.fly(5.0, PilotInput { mode: FlightMode::Air, gear_down: true, ..Default::default() });
    }),
    ("flailing over the port", 2, |s, r| {
        over_oru(s, 1_500.0);
        flail(s, r, 40.0);
    }),
    ("lands on its belly at the pad", 1, |s, _| {
        s.get_to("low over the pad", |s| s.pilot.stage == Stage::Landing && height(s) < 60.0);
        s.fly(8.0, PilotInput { gear_down: false, mode: FlightMode::Air, ..lift(0.0) });
        s.fly(40.0, PilotInput { gear_down: false, mode: FlightMode::Air, ..lift(-0.15) });
        s.fly(5.0, PilotInput { gear_down: false, mode: FlightMode::Air, ..Default::default() });
    }),
    ("comes down hard on the pad", 2, |s, r| {
        s.get_to("low over the pad", |s| s.pilot.stage == Stage::Landing && height(s) < 60.0);
        s.fly(6.0, PilotInput { gear_down: true, mode: FlightMode::Air, assists: Assists { landing: false, ..Default::default() }, ..lift(-0.4 - 0.6 * r.unit()) });
        s.fly(5.0, PilotInput { gear_down: true, mode: FlightMode::Air, ..Default::default() });
    }),
    ("rolls over on the pad", 2, |s, r| {
        s.get_to("low over the pad", |s| s.pilot.stage == Stage::Landing && height(s) < 40.0);
        s.fly(1.0 + 2.0 * r.unit(), PilotInput { rotate: DVec3::Z, mode: FlightMode::Air, ..lift(0.0) });
        s.fly(15.0, PilotInput { mode: FlightMode::Air, gear_down: true, ..Default::default() });
    }),
    ("wanders off with the ramp down at Vantry", 2, |s, r| {
        s.stage(Stage::Delivering);
        let _ = s.ask(Action::LeaveSeat);
        wander(s, r, 90.0);
    }),
    ("calls Vantry before the burn is over", 1, |s, _| {
        burning(s);
        s.hail(body::VANTRY);
    }),
    ("gives the job up before loading", 1, |s, _| {
        s.get_to("the job", |s| s.pilot.job_stage.is_some());
        s.give_up();
    }),
    ("gives the job up with the crate in hand", 1, |s, _| {
        s.get_to("the crate", |s| s.foot(ME).is_some_and(|f| f.carrying.is_some()));
        s.give_up();
    }),
    ("gives the job up with the crate aboard", 1, |s, _| {
        loaded(s);
        s.give_up();
    }),
    ("gives the job up over Oru", 1, |s, _| {
        over_oru(s, 8_000.0);
        s.give_up();
    }),
    ("gives the job up at Vantry", 1, |s, _| {
        s.stage(Stage::Delivering);
        s.give_up();
    }),
    ("gives the job up twice", 1, |s, _| {
        for _ in 0..2 {
            s.get_to("the job", |s| s.pilot.job_stage.is_some_and(|j| j > 0) && s.pilot.stage != Stage::TakingJob);
            s.give_up();
            s.bot_until(60.0, |_| false);
        }
    }),
    ("puts the crate down in the flat", 1, |s, _| s.leave_crate(0, DVec3::new(27.0, 0.04, 22.0))),
    ("puts the crate down in the doorway of the flat", 1, |s, _| s.leave_crate(0, DVec3::new(22.9, 0.04, 14.6))),
    ("puts the crate down under the ship", 1, |s, _| s.leave_crate(0, DVec3::new(0.0, 0.0, 0.0))),
    ("puts the crate down at the lip of the hangar", 1, |s, _| {
        s.hail(body::CORRIN);
        s.leave_crate(0, DVec3::new(0.0, 0.0, -33.5));
    }),
    ("puts the crate down on the freight lift, and sends it up", 1, |s, _| {
        s.leave_crate(0, DVec3::new(25.9, 0.1, 3.2));
        s.use_place(0, "lift_freight", DVec3::new(22.2, 0.0, 3.25));
        s.wait(20.0);
    }),
    ("rides the freight lift and quits half way", 1, |s, _| {
        s.get_to("the job", |s| s.pilot.job_stage.is_some());
        s.stand_at(0, DVec3::new(25.9, 0.1, 3.2));
        s.use_place(0, "lift_freight", DVec3::new(25.9, 0.1, 3.2));
        s.wait(4.0);
        s.game.save();
        s.kill_server();
    }),
    ("quits under the freight lift", 1, |s, _| {
        s.get_to("the job", |s| s.pilot.job_stage.is_some());
        s.use_place(0, "lift_freight", DVec3::new(22.2, 0.0, 3.25));
        s.wait(9.0);
        s.stand_at(0, DVec3::new(25.9, 0.1, 3.2));
        s.wait(1.0);
        s.game.save();
        s.kill_server();
    }),
    ("leaves the crate behind", 1, |s, _| {
        loaded(s);
        let _ = s.ask(Action::LeaveSeat);
        s.crate_to(DVec3::new(-11.5, 0.0, 12.0));
        s.stand_aboard(DVec3::new(0.0, 1.15, -16.4));
        let ship = s.ship_id();
        let _ = s.ask(Action::Interact { target: ship, point: "seat_pilot".into() });
        s.pilot = Pilot::default();
        s.drop_line();
        s.stage(Stage::Delivering);
    }),
    ("leaves the crate loose in the aisle and flips the ship", 1, |s, _| {
        loaded(s);
        s.fly(1.0, lift(0.2));
        s.fly(3.0, PilotInput { rotate: DVec3::Z * 0.2, ..lift(0.0) });
    }),
    ("wrecked in the main doorway", 2, |s, r| {
        loaded(s);
        s.fly(1.5, lift(0.3));
        s.hail(body::CORRIN);
        s.fly(5.0 + 4.0 * r.unit(), lift(0.0));
        s.fly(8.0, PilotInput { throttle: 1.0, boost: true, assists: Assists { hold_velocity: false, limit_g: false, ..Default::default() }, ..go(1.0) });
    }),
    ("tank dry while hovering in the hangar", 1, |s, _| {
        loaded(s);
        s.fly(1.5, lift(0.3));
        s.ship_mut().fuel = 100.0;
        s.fly(20.0, lift(0.0));
    }),
];

impl Sim {
    /// From Vantry's pumps to the plotted way back to Corrin.
    fn go_home(&mut self) -> Result<(), String> {
        let ship = self.ship_id();
        let vantry = scene().iter().position(|b| b.name == "vantry").unwrap();
        let pump = scene()[vantry].place.points.iter().find(|p| p.name.starts_with("term_fuel")).ok_or("no pump")?;
        self.stand_at(vantry, pump.at + DVec3::Y * 0.05);
        let target = self.building(vantry);
        // Refused with a full tank.
        let _ = self.ask(Action::Interact { target, point: pump.name.clone() });
        self.stand_aboard(DVec3::new(0.0, 1.15, -16.4));
        self.ask(Action::Interact { target: ship, point: "seat_pilot".into() }).map_err(|e| format!("no seat: {e:?}"))?;
        self.hail(body::VANTRY);
        let up = self.up();
        self.push(120.0, up, 800.0);
        // Straight up on the main engines until there is no air.
        while self.ship().fuel > 0.0 && self.ship().hull > 0.0 && self.ship().pose.frame == FrameId::Body(body::ORU) {
            let turn = DVec3::NEG_Z.cross(self.ship().pose.rot.inverse() * self.up());
            self.fly(0.2, PilotInput { rotate: turn.clamp_length_max(1.0), throttle: 1.0, mode: FlightMode::Air, ..Default::default() });
            if self.ask(Action::PlotBurn { to: Some(body::CORRIN) }).is_ok() {
                return Ok(());
            }
        }
        Err(format!("no way home, {:.0} m up, fuel {:.0}, hull {:.2}; refused {:?}", self.ship().pose.pos.length() - ground(self), self.ship().fuel, self.ship().hull, self.refused))
    }
    fn give_up(&mut self) {
        self.game.jobs().player(ME).unwrap();
        let _ = self.ask(Action::ListJobs);
        self.tick();
        let job = self.news.iter().rev().find_map(|e| match e {
            GameEvent::Jobs { active, .. } => active.first().map(|j| j.id),
            _ => None,
        });
        let job = job.expect("a job to give up");
        self.ask(Action::AbandonJob { job }).unwrap();
        self.wait(1.0);
        let offers = self.news.iter().rev().find_map(|e| match e {
            GameEvent::Jobs { offers, active, .. } => Some((offers.iter().map(|o| o.key.clone()).collect::<Vec<_>>(), active.len())),
            _ => None,
        });
assert_eq!(offers, Some((vec!["first_delivery".to_string()], 0)), "offered again");
    }
    /// Moved by hand, to save the walk.
    fn stand_at(&mut self, building: usize, at: DVec3) {
        let pose = scene()[building].out(at, glam::DQuat::IDENTITY);
        self.game.move_person(ME, pose);
        self.wait(0.5);
    }
    fn stand_aboard(&mut self, at: DVec3) {
        let pose = tl_core::Pose { frame: FrameId::Interior(self.ship_id()), pos: at, rot: glam::DQuat::IDENTITY };
        self.game.move_person(ME, pose);
        self.wait(0.5);
    }
    fn use_place(&mut self, building: usize, point: &str, from: DVec3) {
        self.stand_at(building, from);
        let target = self.building(building);
        self.ask(Action::Interact { target, point: point.into() }).unwrap();
    }
    /// The entity of a building, which the server numbers first, in order.
    fn building(&self, i: usize) -> EntityId {
        let sight = self.game.snapshot(ME).unwrap().0;
        let at = scene()[i].pose;
        sight.entities.iter().find(|e| e.pose.pos.distance(at.pos) < 0.01 && e.ship.is_none() && e.person.is_none()).map_or(EntityId(i as u64 + 1), |e| e.id)
    }
    fn leave_crate(&mut self, building: usize, at: DVec3) {
        self.get_to("the crate", |s| s.foot(ME).is_some_and(|f| f.carrying.is_some()));
        self.stand_at(building, at + DVec3::X * 1.1);
        let pose = scene()[building].out(at, glam::DQuat::IDENTITY);
        // Refused where there is no room, and then it stays in hand.
        let _ = self.ask(Action::Place { pose, strap: false });
        self.wait(1.0);
    }
    /// Takes the crate out of the hold to a spot in the hangar.
    fn crate_to(&mut self, at: DVec3) {
        let (item, bay) = self.game.crates().crates().find(|(_, c)| matches!(c.pose.frame, FrameId::Interior(_))).map(|(id, c)| (id, c.pose.pos)).unwrap();
        self.stand_aboard(DVec3::new(0.0, -2.05, bay.z));
        self.ask(Action::PickUp { item }).unwrap();
        self.stand_at(0, at + DVec3::X * 1.1);
        self.ask(Action::Place { pose: scene()[0].out(at, glam::DQuat::IDENTITY), strap: false }).unwrap();
        self.wait(1.0);
    }
    /// The bot doesn't know the airlock. Whoever stands in it opens the inner door, which waits for the air.
    fn leave_lock(&mut self) {
        let ship = self.ship_id();
        let there = self.foot(ME).is_some_and(|f| f.frame == FrameId::Interior(ship) && f.pos.y < -1.0 && f.pos.z < -13.9);
        let open = self.news.iter().rev().find_map(|e| match e {
            GameEvent::PointChanged { target, point, open } if *target == ship && point == "door_airlock" => Some(*open > 0.5),
            _ => None,
        });
        if there && open != Some(true) {
            let _ = self.ask(Action::Interact { target: ship, point: "door_airlock".into() });
            self.wait(10.0);
        }
    }
    /// Whether someone aboard can open a way out.
    fn way_out(&mut self) -> String {
        let ship = self.ship_id();
        self.join();
        let mut said = vec![];
        for (door, at) in [("door_cargo", DVec3::new(-1.6, -2.05, -9.0)), ("door_side", DVec3::new(1.5, -2.05, -15.2))] {
            self.stand_aboard(at);
            let r = self.ask(Action::Interact { target: ship, point: door.into() });
            said.push(format!("{door} {r:?} from {:?}", self.foot(ME).map(|f| (f.frame, f.pos.round()))));
        }
        said.join(", ")
    }
}

type When = fn(&Sim) -> bool;
/// Quits at an awkward moment, and what is done before it.
const QUITS: &[(&str, When)] = &[
    ("in the flat", |s| s.pilot.job_stage.is_some()),
    ("in the door of the flat", |s| s.foot(ME).is_some_and(|f| near_in(&f, 0, DVec3::new(22.8, 0.0, 14.625), 0.6))),
    ("carrying the crate", |s| s.foot(ME).is_some_and(|f| f.carrying.is_some())),
    ("on the ramp with the crate", |s| s.foot(ME).is_some_and(|f| f.carrying.is_some() && s.in_ship(&f).is_some_and(|p| p.x < -3.0 && p.x > -8.0 && (p.z + 9.0).abs() < 1.0))),
    ("in the doorway of the hold", |s| s.foot(ME).is_some_and(|f| f.frame == FrameId::Interior(s.ship_id()) && (f.pos - DVec3::new(0.6, -2.05, -10.5)).length() < 0.4)),
    ("on the stairs", |s| s.foot(ME).is_some_and(|f| f.frame == FrameId::Interior(s.ship_id()) && f.pos.y > -1.6 && f.pos.y < -0.2)),
    ("in the doorway of the cockpit", |s| s.foot(ME).is_some_and(|f| f.frame == FrameId::Interior(s.ship_id()) && (f.pos - DVec3::new(0.0, 1.15, -14.35)).length() < 0.4)),
    ("parked in the seat", |s| s.flying() && s.pilot.stage == Stage::LeavingCorrin),
    ("in the open main doorway", |s| s.flying() && s.in_hangar().is_some_and(|h| h.1.z < -30.0)),
    ("just outside", |s| s.flying() && s.in_hangar().is_some_and(|h| h.1.z < -90.0)),
    ("lining up for the burn", |s| s.ship().burn.is_some()),
    ("in the burn", |s| s.ship().burn.is_some_and(|b| b.elapsed.is_some_and(|t| t > 20.0))),
    ("arriving over Oru", |s| s.ship().pose.frame == FrameId::Body(body::ORU)),
    ("on the way down", |s| s.pilot.stage == Stage::Landing && s.ship().pose.pos.length() - ground(s) < 3000.0),
    ("just over the pad", |s| s.pilot.stage == Stage::Landing && height(s) < 30.0),
    ("landed", |s| s.pilot.stage == Stage::Delivering),
    ("in the street with the crate", |s| s.pilot.stage == Stage::Delivering && s.foot(ME).is_some_and(|f| f.carrying.is_some() && f.frame == FrameId::Body(body::VANTRY) && f.pos.x > 45.0 && f.pos.z.abs() < 5.0)),
    ("in the door of the clinic", |s| s.foot(ME).is_some_and(|f| f.frame == FrameId::Body(body::VANTRY) && (f.pos - DVec3::new(69.0, 0.3, 1.5)).length() < 0.5)),
];

fn near_in(f: &FootState, building: usize, at: DVec3, far: f64) -> bool {
    let b = &scene()[building].pose;
    f.frame == b.frame && (b.rot.inverse() * (f.pos - b.pos) - at).length() < far
}
impl Sim {
    fn in_ship(&self, f: &FootState) -> Option<DVec3> {
        let p = self.ship().pose;
        if f.frame == FrameId::Interior(self.ship_id()) {
            return Some(f.pos);
        }
        let (at, _) = self.world.change_frame(&f.pose(), &Velocity::default(), p.frame, self.game.tick())?;
        Some(p.rot.inverse() * (at.pos - p.pos))
    }
}

/// How they left, and for how long.
type Leave = fn(&mut Sim);
const HOW: &[(&str, Leave)] = &[
    ("line drops for a second", |s| {
        s.drop_line();
        s.wait(1.0);
    }),
    ("quits for a minute", |s| {
        s.wire.cut();
        s.held.remove(&ME);
        s.game.quit(ME);
        s.wait(60.0);
    }),
    ("line drops for ten minutes", |s| {
        s.drop_line();
        s.wait(600.0);
    }),
    ("server killed", |s| s.kill_server()),
    ("server stopped and started", |s| {
        s.game.save();
        s.kill_server();
    }),
];

struct Told {
    name: String,
    seed: u64,
    /// Seconds until paid, or why it never was.
    end: Result<f64, String>,
    faults: Vec<String>,
}

fn run(name: &str, seed: u64, body: impl Fn(&mut Sim, &mut Rng)) -> Told {
    let (mut s, mut rng) = (Sim::new(), Rng(seed));
    body(&mut s, &mut rng);
    let mut end = s.recover();
    // The first job starts at Corrin. Somebody without it, down at Vantry, has to fly home for it.
    if end.is_err() && s.pilot.job_stage == Some(0) && s.ship().pose.frame == FrameId::Body(body::ORU) {
        end = s.go_home().map(|_| s.now as f64 / 30.0);
    }
    let end = end.map_err(|e| format!("{e}; way out: {}", s.way_out()));
    drop(s.game);
    let mut faults = s.faults;
    if let Err(e) = tl_ledger::Ledger::open(s.disk).unwrap().audit() {
        faults.push(format!("books wrong: {e}"));
    }
    Told { name: name.into(), seed, end, faults }
}

type Case = (String, u64, Box<dyn Fn(&mut Sim, &mut Rng) + Send + Sync>);

/// `ONLY=<part of a name>` picks cases, to look into one.
fn run_all(cases: Vec<Case>) -> Vec<Told> {
    let only = std::env::var("ONLY").unwrap_or_default();
    let next = std::sync::Mutex::new(cases.into_iter().filter(|c| format!("{} [{}]", c.0, c.1).contains(&only)).collect::<Vec<_>>().into_iter());
    let worker = || {
        let mut out = vec![];
        loop {
            let Some((name, seed, body)) = next.lock().unwrap().next() else { return out };
            let ran = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| run(&name, seed, &body)));
            let told = ran.unwrap_or_else(|e| {
                let why = e.downcast_ref::<String>().cloned().or_else(|| e.downcast_ref::<&str>().map(|s| s.to_string())).unwrap_or_default();
                Told { name: name.clone(), seed, end: Err(format!("broke: {why}")), faults: vec![] }
            });
            println!("{} [{}]: {:?}{}", told.name, told.seed, told.end, told.faults.iter().map(|f| format!("\n    {f}")).collect::<String>());
            out.push(told);
        }
    };
    std::thread::scope(|s| {
        let all: Vec<_> = (0..std::thread::available_parallelism().map_or(2, |n| n.get())).map(|_| s.spawn(worker)).collect();
        all.into_iter().flat_map(|w| w.join().unwrap()).collect()
    })
}

/// A debug build is ten times slower, so it plays only a sample.
fn sample<T>(all: Vec<T>) -> Vec<T> {
    let every = if cfg!(debug_assertions) { all.len().div_ceil(2) } else { 1 };
    all.into_iter().step_by(every).collect()
}

#[test]
fn whatever_a_beginner_does_somebody_sensible_can_still_deliver() {
    let cases = ALL.iter().flat_map(|(name, seeds, f)| (0..*seeds).map(move |seed| (name.to_string(), seed, Box::new(*f) as _)));
    let mut wrong = vec![];
    for t in run_all(sample(cases.collect())) {
        wrong.extend(t.faults.iter().map(|f| format!("{} [{}]: {f}", t.name, t.seed)));
        if let Err(e) = &t.end {
            wrong.push(format!("{} [{}]: {e}", t.name, t.seed));
        }
    }
    assert_eq!(wrong, Vec::<String>::new());
}

fn quitting() -> Vec<Case> {
    let mut out: Vec<Case> = vec![];
    for (when, at) in QUITS {
        for (how, leave) in HOW {
            let f = move |s: &mut Sim, _: &mut Rng| {
                s.get_to(when, at);
                leave(s);
            };
            out.push((format!("{how}, {when}"), 0, Box::new(f)));
        }
    }
    out
}

#[test]
fn quitting_at_any_moment_and_coming_back_loses_nothing() {
    let told = run_all(sample(quitting()));
    let wrong: Vec<_> = told.iter().filter(|t| t.end.is_err() || !t.faults.is_empty()).map(|t| (&t.name, &t.end, &t.faults)).collect();
    assert!(wrong.is_empty(), "{wrong:#?}");
}

#[test]
fn a_pad_given_early_still_works_on_arrival() {
    let mut s = Sim::new();
    burning(&mut s);
    s.hail(body::VANTRY);
    s.tick();
    assert!(s.news.iter().any(|e| matches!(e, GameEvent::Tower { station: body::VANTRY, line: TowerLine::Cleared { .. } })));
    s.stage(Stage::Landing);
    s.bot_until(1.0, |_| false);
    assert!(s.ship().landing.is_some(), "told \"cleared to land\", and autoland has nowhere to go");
}

#[test]
fn after_the_first_delivery_the_ship_can_go_home() {
    let mut s = Sim::new();
    s.stage(Stage::Paid);
    s.wire.cut();
    s.go_home().unwrap();
}

#[test]
fn a_fifth_player_can_play() {
    let mut s = Sim::new();
    for i in 0..4 {
        s.game.join(AccountId(2000 + i), "Early").unwrap();
        s.game.quit(AccountId(2000 + i));
    }
    s.wait(10.0);
    assert_eq!(s.game.people(), 0, "the others have all gone");
    let done = s.bot_until(1500.0, |s| s.pilot.stage == Stage::Paid);
    s.stand_aboard(DVec3::new(0.0, 1.15, -16.4));
    let ship = s.ship_id();
    let _ = s.ask(Action::Interact { target: ship, point: "seat_pilot".into() });
    s.hail(body::CORRIN);
    s.wait(600.0);
    let tower = s.news.iter().rev().find(|e| matches!(e, GameEvent::Tower { .. }));
    assert!(done, "at job step {:?}, ship at {:.0}, the tower says {tower:?}", s.pilot.job_stage, s.ship().pose.pos);
}

#[test]
fn a_ship_does_not_go_through_the_floor() {
    for seed in 0..3 {
        let (mut s, mut rng) = (Sim::new(), Rng(seed));
        loaded(&mut s);
        s.fly(1.5, lift(0.3));
        let turn = DVec3::new(axis(&mut rng), axis(&mut rng), axis(&mut rng));
        for _ in 0..100 {
            s.fly(0.1, PilotInput { rotate: turn, ..lift(0.0) });
            let at = s.in_hangar().unwrap().1;
            assert!(at.y > 0.0, "seed {seed}: the ship is at {at:.1} in the hangar, under its floor");
        }
    }
}

/// The wreck Stephen found: engines dead, hanging in the hangar doorway on its belly.
fn wreck() -> Sim {
    let mut s = Sim::new();
    loaded(&mut s);
    s.fly(1.5, lift(0.3));
    // Through the ship's systems: they say what the hull is worth.
    let id = s.ship_id();
    s.game.combat_mut().unwrap().systems_mut(id).unwrap().hull = 0.0;
    s.fly(8.0, PilotInput { rotate: DVec3::Z, gear_down: false, ..Default::default() });
    s
}

#[test]
fn a_wreck_lets_its_crew_out() {
    let mut s = wreck();
    s.wait(30.0);
    let said = s.way_out();
    assert!(said.contains("Ok"), "{said}, ship at {:.1}, {} feet down", s.in_hangar().unwrap().1, s.ship().telemetry.feet_down);
}

#[test]
fn a_passenger_is_not_marooned_when_the_pilot_quits() {
    let mut s = Sim::new();
    outside(&mut s);
    s.game.join(FRIEND, "Friend").unwrap();
    let ship = s.ship_id();
    s.game.move_person(FRIEND, tl_core::Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 1.15, -16.4), rot: glam::DQuat::IDENTITY });
    s.held.remove(&ME);
    s.game.quit(ME);
    s.wait(10.0);
    let seat = s.ask_as(FRIEND, Action::Interact { target: ship, point: "seat_pilot".into() });
    assert_eq!(seat, Ok(()));
}

/// A server ticks thirty times a second for everybody, and nobody's getting up may hold the others up.
#[test]
fn getting_up_holds_nobody_up() {
    let mut s = Sim::new();
    s.get_to("the seat", |s| s.flying());
    s.wire.cut();
    let from = std::time::Instant::now();
    s.ask(Action::LeaveSeat).unwrap();
    s.tick();
    let took = from.elapsed().as_secs_f64();
    // Debug builds are some ten times slower.
    assert!(took < if cfg!(debug_assertions) { 0.5 } else { 0.05 }, "{took:.3} s");
}
