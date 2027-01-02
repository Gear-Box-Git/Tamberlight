//! Every ship on the real server's game, the way a player would use one: borrow it, board from the
//! ground, sit in every seat, take off, fly, land and get out. Someone does this through requests
//! and controls alone; only what they see is read straight from the game.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_bots::decks::{heading, Decks, Leg};
use tl_combat::{encode, Ask};
use tl_core::{msg::*, ship::{FlightMode, PilotInput}, AccountId, EntityId, FrameId, Pose, TxId, Velocity, TICK_DT};
use tl_flight::ShipState;
use tl_foot::{Climb, FootState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, PILOT}, preview::Preview};
use tl_systems::{Job, Order, PartKind, Status, Systems};
use tl_sim::{cabin::{cabin, ship_spec, Cabin, CabinDoor, CabinDoors, SHIPS}, Own};

const ANN: AccountId = AccountId(1000);

struct Trip {
    game: Game<MemoryStorage>,
    ship: EntityId,
    model: String,
    cabin: &'static Cabin,
    decks: Decks,
    doors: CabinDoors,
    /// Where the ship stood when last seen, and what this player last asked of it.
    pose: Pose,
    levers: PilotInput,
    seconds: f64,
    /// The one room allowed to burn.
    only: Option<usize>,
}

fn open_game(disk: &MemoryStorage, lend: bool) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let specs = SHIPS.iter().map(|m| (m.to_string(), ship_spec(m).unwrap().clone())).collect::<HashMap<_, _>>();
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), specs, 1_800_000_000).unwrap();
    if lend {
        game.turn_on(Preview::Ships).unwrap();
    }
    game
}

fn ask(game: &mut Game<MemoryStorage>, action: Action) -> Result<(), Refusal> {
    game.request(ANN, TxId(rand()), action)
}

fn rand() -> u128 {
    use std::sync::atomic::{AtomicU64, Ordering};
    static NEXT: AtomicU64 = AtomicU64::new(1);
    NEXT.fetch_add(1, Ordering::Relaxed).into()
}

fn borrow(game: &mut Game<MemoryStorage>, model: &str) -> Result<(EntityId, Pose), String> {
    game.take_out();
    let say = Action::Say { channel: Channel::Nearby, text: format!("/ship {model}") };
    ask(game, say).map_err(|e| format!("not lent: {e:?}"))?;
    let mut out = Vec::new();
    for _ in 0..10 {
        game.step(|_, _| Control::None);
        out.extend(game.take_out());
    }
    let found = out.iter().rev().find_map(|(_, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Ship { model: m }, pose, .. } if m == model => Some((*id, *pose)),
        _ => None,
    });
    found.ok_or("the ship never came into view".into())
}

impl Trip {
    fn start(model: &str) -> Result<Self, String> {
        let mut game = open_game(&MemoryStorage::new(), true);
        game.join(ANN, "Ann").unwrap();
        let (ship, pose) = borrow(&mut game, model)?;
        let cabin = cabin(model).unwrap();
        let decks = Decks::new(cabin, -ship_spec(model).unwrap().standing_height());
        Ok(Self { game, ship, model: model.into(), cabin, decks, doors: CabinDoors::default(), pose, levers: PilotInput::default(), seconds: 0.0, only: None })
    }

    fn step(&mut self, control: Control) {
        self.game.step(|_, _| control.clone());
        self.seconds += TICK_DT;
        for (_, m) in self.game.take_out() {
            if let ToClient::Event(GameEvent::PointChanged { target, point, open }) = m {
                if target == self.ship {
                    self.doors.set(&point, open > 0.5);
                }
            }
        }
        self.doors.step(self.cabin, TICK_DT, |_| false);
        if let Some(e) = self.game.sight().state(self.ship) {
            self.pose = e.pose;
        }
    }

    fn me(&self) -> Result<FootState, String> {
        match self.game.own_view(ANN) {
            Some((_, Some(Own::Person { state, .. }))) => Ok(*state),
            _ => Err("not on foot".into()),
        }
    }

    fn flying(&self) -> Result<ShipState, String> {
        match self.game.own_view(ANN) {
            Some((_, Some(Own::Ship { state, .. }))) => Ok(*state),
            _ => Err("not at the controls".into()),
        }
    }

    /// The ship as seen from the frame someone is in.
    fn ship_from(&self, frame: FrameId) -> Pose {
        if frame == FrameId::Interior(self.ship) {
            return Pose { frame, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
        }
        self.game.world.change_frame(&self.pose, &Velocity::default(), frame, self.game.tick()).expect("a frame there is").0
    }

    /// Where the player is in the ship's own axes.
    fn at(&self) -> Result<DVec3, String> {
        let me = self.me()?;
        let ship = self.ship_from(me.frame);
        Ok(ship.rot.inverse() * (me.pos - ship.pos))
    }

    fn use_point(&mut self, point: &str) -> Result<(), String> {
        let at = self.at()?;
        ask(&mut self.game, Action::Interact { target: self.ship, point: point.into() }).map_err(|e| format!("{point} refused from {at:.1}: {e:?}"))
    }

    fn wait(&mut self, seconds: f64) {
        (0..(seconds / TICK_DT) as u32).for_each(|_| self.step(Control::Foot(self.look(DVec3::ZERO))));
    }

    /// The controls for walking `way`, in the ship's own axes, or for standing still.
    fn look(&self, way: DVec3) -> FootInput {
        let Ok(me) = self.me() else { return FootInput::default() };
        let still = FootInput { yaw: me.last_input_yaw, pitch: me.last_input_pitch, ..Default::default() };
        if way == DVec3::ZERO {
            return still;
        }
        let turn = heading(me.basis, self.ship_from(me.frame).rot * way) - me.look_yaw;
        FootInput { yaw: me.last_input_yaw + turn, move_dir: DVec3::NEG_Z, ..still }
    }

    fn open(&mut self, door: &CabinDoor) -> Result<(), String> {
        if self.doors.heading(&door.name) == 0.0 {
            self.use_point(&door.name)?;
        }
        self.wait(door.seconds + 0.2);
        if self.doors.open(&door.name) < 0.99 { Err(format!("{} did not open", door.name)) } else { Ok(()) }
    }

    fn go(&mut self, what: &str, there: impl Fn(DVec3) -> bool) -> Result<(), String> {
        let from = self.at()?;
        let mut legs = self.decks.way(self.cabin, from, &there);
        if legs.is_none() {
            let other = Decks::on_grid(self.cabin, -ship_spec(&self.model).unwrap().standing_height(), 0.03);
            legs = other.way(self.cabin, from, &there);
        }
        let Some(legs) = legs else {
            return Err(format!("no way from {from:.1} to {what}{}", self.hint(from, there)));
        };
        for leg in legs {
            match leg {
                Leg::Walk(way) => self.walk(&way).map_err(|e| format!("on the way to {what}: {e}"))?,
                Leg::Climb(name, up) => self.climb(&name, up).map_err(|e| format!("on the way to {what}: {e}"))?,
            }
        }
        Ok(())
    }

    /// The highest step on the way there, if that is all that is wrong.
    fn hint(&mut self, from: DVec3, there: impl Fn(DVec3) -> bool) -> String {
        let step = std::mem::replace(&mut self.decks.step, 0.6);
        let legs = self.decks.way(self.cabin, from, there).unwrap_or_default();
        self.decks.step = step;
        let mut out = String::new();
        for l in &legs {
            if let Leg::Walk(w) = l {
                for p in w.windows(2).filter(|p| (p[1].y - p[0].y).abs() > step) {
                    out += &format!(", {:.2} m step at {:.2}", p[1].y - p[0].y, p[1]);
                }
            }
        }
        out
    }

    fn walk(&mut self, way: &[DVec3]) -> Result<(), String> {
        let (mut i, mut goal, mut stuck, mut was) = (0, 0, 0_usize, DVec3::INFINITY);
        let last = *way.last().unwrap();
        let late = self.seconds + 10.0 + way.len() as f64 * 0.2;
        loop {
            let at = self.at()?;
            let window = i..(i + 15).min(way.len());
            let passed = |k: &usize| (at.y - way[*k].y).abs() < 0.45 && at.with_y(0.0).distance(way[*k].with_y(0.0)) < 0.2;
            i = window.clone().rev().find(passed).unwrap_or(i);
            // The furthest place a little way on that can be walked straight to.
            // Not cutting corners on stairs, where the other flight is just a gap away.
            let beside = |k: usize| {
                let line = (way[k] - at).with_y(0.0);
                let off = |p: &DVec3| (p - at).with_y(0.0).reject_from(line).length();
                (way[k].y - at.y).abs() < 0.1 || line == DVec3::ZERO || way[i..k].iter().all(|p| off(p) < 0.15)
            };
            let clear = |step: f64| window.clone().rev().find(|k| *k > i + 1 && beside(*k) && self.decks.straight(at, way[*k], step));
            // And having set off for one, on to it, not back to the line.
            goal = clear(0.25).or_else(|| clear(self.decks.step)).unwrap_or((i + 4).min(way.len() - 1)).max(goal);
            // Caught on a post or a corner, it tries the planned way for half a second, which is clear of
            // them, then the other again.
            if stuck / 15 % 2 == 1 {
                goal = (i + 2).min(way.len() - 1);
            }
            let to = way[goal];
            if at.with_y(0.0).distance(last.with_y(0.0)) < 0.2 && (at.y - last.y).abs() < 0.6 {
                return Ok(());
            }
            let soon = &way[i.saturating_sub(12)..(i + 12).min(way.len())];
            let shut = |d: &&CabinDoor| {
                let near = at.distance(d.pos) < 1.9 && soon.iter().any(|p| (p.y - d.pos.y).abs() < 0.6 && p.with_y(0.0).distance(d.pos.with_y(0.0)) < f64::max(0.7, d.size[0] * 0.5));
                // Or back at the foot of a ramp that is up, with the way leading on to it.
                let under = self.cabin.at_foot(d, at) && soon.last().is_some_and(|p| p.y > at.y + 0.4);
                self.doors.open(&d.name) < 0.9 && (near || under)
            };
            if let Some(d) = self.cabin.doors.iter().find(shut) {
                self.open(d)?;
                continue;
            }
            // Wedged between a step and the top of a door, as in the Relay's, it stoops as anybody would.
            let crouch = stuck > 45;
            self.step(Control::Foot(FootInput { crouch, ..self.look((to - at).with_y(0.0).normalize_or_zero()) }));
            stuck = if at.distance(was) < 0.01 { stuck + 1 } else { 0 };
            was = at;
            if stuck > 90 || self.seconds > late {
                if std::env::var("FLEET").is_ok() {
                    println!("{i} of {:.2?}", &way[i.saturating_sub(12)..(i + 12).min(way.len())]);
                }
                return Err(format!("stuck at {at:.2} walking to {to:.2}, {:?}", self.me()?.stance));
            }
        }
    }

    fn climb(&mut self, name: &str, up: bool) -> Result<(), String> {
        self.use_point(name)?;
        let rungs = self.cabin.ladder(name).unwrap();
        let end = if up { rungs.top } else { rungs.foot };
        for _ in 0..30 * 90 {
            let me = self.me()?;
            if me.climb.is_none() && me.grounded {
                let at = self.at()?;
                return if (at.y - end.y).abs() < 0.6 { Ok(()) } else { Err(format!("left {name} at {at:.1}, not at {end:.1}")) };
            }
            let way = if matches!(me.climb, Some(Climb::Ladder(_))) { if up { DVec3::NEG_Z } else { DVec3::Z } } else { DVec3::ZERO };
            self.step(Control::Foot(FootInput { move_dir: way, ..self.look(DVec3::ZERO) }));
        }
        Err(format!("still on {name} at {:.1}", self.at()?))
    }

    fn board(&mut self) -> Result<(), String> {
        self.wait(1.0);
        let at = self.at()?;
        let door = self.cabin.entries.iter().filter(|e| e.pos.distance(at) < 3.0).find_map(|e| self.cabin.way_in(e));
        let door = door.ok_or(format!("lent at {at:.1}, not at a way in"))?;
        self.open(door)?;
        let cabin = self.cabin;
        let (lift, well_in) = (DVec3::Y * 0.05, DVec3::new(0.45, 0.0, 0.45));
        let way = self.go("the first room", |p| cabin.room(p + lift + well_in).is_some() && cabin.room(p + lift - well_in).is_some());
        // The way is worked out for level ground. Where the land comes up over
        // the foot of the ramp, straight on up it, as anyone would.
        let inside = door.pos + (door.pos - at).with_y(0.0).normalize_or_zero() * 2.0;
        for _ in 0..(40.0 / TICK_DT) as u32 {
            if way.is_ok() || self.me()?.frame == FrameId::Interior(self.ship) {
                break;
            }
            let on = (inside - self.at()?).with_y(0.0).normalize_or_zero();
            self.step(Control::Foot(self.look(on)));
        }
        if self.me()?.frame != FrameId::Interior(self.ship) {
            way?;
        }
        for _ in 0..30 {
            // A ramp may end a little short of the first room.
            if self.me()?.frame == FrameId::Interior(self.ship) {
                break;
            }
            let mid = cabin.room(self.at()? + DVec3::Y * 0.3).map_or(door.pos, |r| (r.min + r.max) / 2.0);
            let way = (mid - self.at()?).with_y(0.0).normalize_or_zero();
            self.step(Control::Foot(self.look(way)));
        }
        if self.me()?.frame != FrameId::Interior(self.ship) {
            return Err(format!("not aboard at {:.1}", self.at()?));
        }
        Ok(())
    }

    fn sit(&mut self, name: &str) -> Result<(), String> {
        let seat = self.cabin.seat(name).unwrap().pos;
        self.go(name, |p| p.with_y(0.0).distance(seat.with_y(0.0)) < 0.9 && p.distance(seat) < 1.75 && seat.y - p.y > -0.7).or_else(|e| if self.at()?.distance(seat) < 1.8 { Ok(()) } else { Err(e) })?;
        self.use_point(name)
    }

    fn stand(&mut self, name: &str) -> Result<(), String> {
        self.wait(0.2);
        ask(&mut self.game, Action::LeaveSeat).map_err(|e| format!("cannot get up from {name}: {e:?}"))?;
        self.wait(0.3);
        let me = self.me()?;
        if me.grounded { Ok(()) } else { Err(format!("fell on getting up from {name}: {:?} at {:.1}", me.stance, self.at()?)) }
    }

    fn seats(&mut self) -> Vec<String> {
        let mut faults = vec![];
        let cabin = self.cabin;
        for s in &cabin.seats {
            let tried = self.sit(&s.name).and_then(|()| if s.name == PILOT { ask(&mut self.game, Action::LeaveSeat).map_err(|e| format!("cannot get up from {PILOT}: {e:?}")) } else { self.stand(&s.name) });
            if let Err(e) = tried {
                faults.push(e);
                let _ = ask(&mut self.game, Action::LeaveSeat);
            }
        }
        faults
    }

    fn steer(&mut self, seconds: f64, input: PilotInput) -> Result<ShipState, String> {
        self.levers = input;
        for _ in 0..(seconds / TICK_DT) as u32 {
            self.step(Control::Pilot(input));
        }
        self.flying()
    }

    fn height(&self) -> f64 {
        tl_sim::ground_under(&self.game.world, &self.pose, self.game.tick()).map_or(f64::INFINITY, |g| g.height) - ship_spec(&self.model).unwrap().standing_height()
    }

    /// Whether what is under the ship's feet, land or roof, is level enough to stand on.
    fn level(&self) -> bool {
        let spec = ship_spec(&self.model).unwrap();
        // Roofs count as well: over a town, a narrow ship could come down into the gap between two houses.
        let ground = |p: DVec3| {
            let over = Pose { pos: self.pose.pos + self.pose.rot * p.with_y(0.0), ..self.pose };
            tl_sim::ground_under(&self.game.world, &over, self.game.tick()).map_or(0.0, |g| -g.height)
        };
        let feet: Vec<(DVec3, f64)> = spec.gear.feet.iter().map(|f| (*f, ground(*f))).collect();
        // A ship drifts a little on her way down, so no edge or rock within a few metres of her feet either.
        let round = |f: &DVec3| (0..8).map(|k| f64::from(k) * std::f64::consts::FRAC_PI_4).map(|a| ground(*f + DVec3::new(a.cos(), 0.0, a.sin()) * 4.0)).collect::<Vec<_>>();
        if feet.iter().any(|(f, high)| round(f).iter().any(|h| (h - high).abs() > 1.0)) {
            return false;
        }
        // Between any two feet, not only over the whole length: a narrow ship tips over on a side slope that a long one
        // would not notice.
        feet.iter().enumerate().all(|(i, (a, high))| {
            feet[i + 1..].iter().all(|(b, other)| (high - other).abs() < (0.06 * (*a - *b).with_y(0.0).length()).min(0.6))
        })
    }

    fn fly(&mut self) -> Result<String, String> {
        let hover = PilotInput { mode: FlightMode::Air, lift_engines: true, gear_down: true, ..Default::default() };
        let from = self.pose.pos;
        self.steer(1.0, hover)?;
        // Over whatever stands ahead, as anyone would who looks out.
        let ahead = (0..60).filter_map(|i| self.game.world.surface(tl_world::body::ORU, from + self.pose.rot * DVec3::NEG_Z * 50.0 * f64::from(i))).map(|s| s.0).fold(0.0, f64::max);
        let clear = ahead + self.game.world.body(tl_world::body::ORU).unwrap().radius + 60.0;
        let mut up = 0.0;
        while self.height() < 60.0 || self.pose.pos.length() < clear {
            self.steer(0.5, PilotInput { translate: DVec3::Y * 0.6, ..hover })?;
            up += 0.5;
            if up > 90.0 {
                return Err(format!("only {:.1} m up after {up} s", self.height()));
            }
        }
        let shut = self.doors.not_shut().filter(|(n, to)| *to > 0.0 && self.cabin.door(n).is_some_and(CabinDoor::is_outer)).count();
        if shut > 0 {
            return Err("an outside door stayed open in flight".into());
        }
        let s = self.steer(10.0, PilotInput { throttle: 0.5, gear_down: false, ..hover })?;
        let speed = s.vel.linear.length();
        if speed < 5.0 {
            return Err(format!("only {speed:.1} m/s after ten seconds of half throttle"));
        }
        let mut slowing = 0.0;
        while self.flying()?.vel.linear.length() > 0.5 {
            // On her wings a ship coasts on when the stick is let go: back, for the air brakes. And
            // the legs stay up until she is slow enough for them, as the autopilot has it.
            let s = self.flying()?;
            let back = if s.on_wings { DVec3::Z } else { DVec3::ZERO };
            let gear_down = s.vel.linear.length() < ship_spec(&self.model).unwrap().gear.max_speed * 0.8;
            self.steer(0.5, PilotInput { translate: back + DVec3::Y * ((70.0 - self.height()) / 20.0).clamp(0.0, 1.0), gear_down, ..hover })?;
            slowing += 0.5;
            if slowing > 120.0 {
                return Err(format!("still at {:.1} m/s two minutes after letting go", self.flying()?.vel.linear.length()));
            }
        }
        // On to level ground, as anyone would look for.
        let (mut looked, mut lent) = (0.0, false);
        while !self.level() {
            // Failing that, back to where it was lent.
            let home = (self.pose.rot.inverse() * (from - self.pose.pos)).with_y(0.0);
            if looked > 60.0 && home.length() < 15.0 {
                lent = true;
                break;
            }
            let way = if looked > 60.0 { (home / 60.0).clamp_length_max(1.0) } else { DVec3::NEG_Z * 0.3 };
            // Over rising land, up as well.
            let climb = DVec3::Y * ((70.0 - self.height()) / 20.0).clamp(0.0, 1.0);
            self.steer(1.0, PilotInput { translate: way + climb, ..hover })?;
            looked += 1.0;
            if looked > 1800.0 {
                return Err(format!("no level ground to land on, {:.0} m from home", home.length()));
            }
            if self.level() {
                self.steer(6.0, hover)?;
            }
        }
        let far = self.pose.pos.distance(from);
        // Down as a careful player would, slower near the ground.
        let mut down = 0.0;
        while self.flying()?.telemetry.feet_down < 3 {
            // Roofs only show from nearer, and the gaps between them: on past those before going lower.
            if !lent && (20.0..200.0).contains(&self.height()) && !self.level() {
                self.steer(1.0, PilotInput { translate: DVec3::NEG_Z * 0.3, ..hover })?;
                looked += 1.0;
                if looked > 1800.0 {
                    return Err("nowhere level to come down among the roofs".into());
                }
                continue;
            }
            let sink = if self.height() > 150.0 { 1.0 } else if self.height() > 15.0 { 0.5 } else { 0.15 };
            // One foot down: let the ship settle on the others.
            let down_now = if self.flying()?.telemetry.feet_down > 0 { PilotInput { translate: DVec3::NEG_Y * 0.5, ..hover } } else { PilotInput { translate: DVec3::NEG_Y * sink, ..hover } };
            self.steer(0.25, down_now)?;
            down += 0.25;
            if std::env::var("FLEET").is_ok() && (down % 5.0 == 0.0 || self.height() < 14.0) {
                let s = self.flying()?;
                println!("{} {down} s: {:.1} m up, {:.1} m/s, sink {sink}, reserve {:.0}, fuel {:.0}, gear {:.1}, feet {}", self.model, self.height(), s.vel.linear.dot(s.pose.pos.normalize()), s.reserve, s.fuel, s.visible.gear, s.telemetry.feet_down);
            }
            if down > 300.0 {
                let s = self.flying()?;
                return Err(format!("not down after {down} s, {:.1} m up at {:.2?}, {} feet down, reserve {:.0}, up {:.2?}", self.height(), s.vel.linear, s.telemetry.feet_down, s.reserve, s.pose.rot.inverse() * s.pose.pos.normalize()));
            }
        }
        let s = self.steer(3.0, PilotInput { mode: FlightMode::Air, gear_down: true, ..Default::default() })?;
        // A stone under the belly may scratch it, no more than that.
        if s.hull < 0.99 || !s.on_ground() {
            return Err(format!("landed badly: hull {:.4}, touched at {:.2} m/s, {} feet down", s.hull, s.telemetry.touchdown, s.telemetry.feet_down));
        }
        Ok(format!("up in {up:.0} s, {speed:.0} m/s, {far:.0} m away, stopped in {slowing:.0} s, down in {down:.0} s"))
    }

    fn leave(&mut self) -> Result<(), String> {
        self.stand(PILOT)?;
        let out = tl_server::fleet::doorstep(self.cabin).unwrap().pos;
        let door = self.cabin.entries.iter().find_map(|e| self.cabin.way_in(e)).unwrap();
        // The ground is seldom as flat here as the way is planned for, and may come up over the
        // foot of the ramp, so only where it ends counts.
        let tried = self
            .go("the way out", |p| p.with_y(0.0).distance(door.pos.with_y(0.0)) < 1.6 && (p.y - door.pos.y).abs() < 0.6)
            .and_then(|()| self.open(door))
            .and_then(|()| self.go("the ground", |p| p.distance(out) < 0.4));
        self.wait(1.0);
        let me = self.me()?;
        if !matches!(me.frame, FrameId::Body(_)) {
            tried?;
        }
        if matches!(me.frame, FrameId::Body(_)) && me.grounded { Ok(()) } else { Err(format!("not on the ground: {:?} {:?}", me.frame, me.stance)) }
    }
}

// Everything that breaks aboard, mended by hand.
impl Trip {
    fn systems(&mut self) -> &mut Systems {
        self.game.combat_mut().unwrap().systems_mut(self.ship).unwrap()
    }

    /// Presses the button beside whatever wants mending here until nothing does, or `done`.
    fn mend(&mut self, what: &str, done: impl Fn(&Systems) -> bool) -> Result<(), String> {
        let late = self.seconds + 120.0;
        while !done(self.systems()) {
            let pressed = ask(&mut self.game, Action::Combat(encode(&Ask::FixHere)));
            if let Err(e) = pressed {
                let at = self.at()?;
                let who = self.game.where_is(ANN).unwrap();
                let (s, spec) = self.game.combat_mut().unwrap().systems(self.ship).unwrap();
                let parts: Vec<_> = PartKind::ALL.iter().map(|k| (s.part(*k).health, s.part(*k).fuses)).collect();
                let mine = s.people.first().map(|p| spec.rooms[p.room].name.clone());
                return Err(format!("{what} refused from {at:.2} {:?} {mine:?}: {e:?}, hull {:.0}, {parts:?}", who.frame, s.hull));
            }
            self.wait(0.5);
            if let Some(only) = self.only {
                self.systems().rooms.iter_mut().enumerate().filter(|(i, _)| *i != only).for_each(|(_, r)| r.fire = 0.0);
            }
            if self.seconds > late {
                let s = self.systems();
                let now = format!("hull {:.0}, {:?}, {:?}", s.hull, s.stores, s.rooms.iter().map(|r| (r.fire * 100.0) as i32).collect::<Vec<_>>());
                return Err(format!("{what} not mended after two minutes at {:.2}: {now}", self.at()?));
            }
        }
        Ok(())
    }

    /// From where they stand: open the bay, take out what is in it, put it back and shut the hatch. What
    /// nobody can lift waits for a port.
    fn swap(&mut self, kind: PartKind) -> Result<(), String> {
        self.game.combat_mut().unwrap().dock_everywhere(false);
        let heavy = self.systems().part(kind).part.size > 2;
        let work = |t: &mut Self, job: Job| {
            let asked = ask(&mut t.game, Action::Combat(encode(&Ask::Order(Order::Start(job)))));
            if asked.is_ok() {
                t.wait(job.seconds() + 0.2);
            }
            asked.map_err(|e| format!("{job:?} refused at {:.2?}: {e:?}", t.at()))
        };
        if self.systems().part(kind).open {
            work(self, Job::ShutBay(kind))?;
        }
        if work(self, Job::PullPart(kind)).is_ok() {
            return Err(format!("the {kind:?} came out through a shut hatch"));
        }
        work(self, Job::OpenBay(kind))?;
        if heavy {
            if work(self, Job::PullPart(kind)).is_ok() {
                return Err(format!("the heavy {kind:?} was pulled with no crane near"));
            }
            self.game.combat_mut().unwrap().dock_everywhere(true);
            self.wait(0.1);
        }
        work(self, Job::PullPart(kind))?;
        let s = self.systems();
        let one = |s: &Systems| s.loose.len() == 1 && s.loose[0].kind == kind;
        if !s.part(kind).out || !one(s) || s.loose[0].held.is_none() != heavy {
            let p = *s.part(kind);
            return Err(format!("the {kind:?} did not come out at {:.2?}: {p:?}, {:?}", self.at(), self.systems().loose));
        }
        if !heavy {
            // Put down and picked up again, it is still in reach.
            let (id, feet) = (s.loose[0].id, self.at()?);
            for order in [Order::PutDown(feet), Order::Take(id)] {
                ask(&mut self.game, Action::Combat(encode(&Ask::Order(order)))).map_err(|e| format!("{order:?} of the {kind:?}: {e:?}"))?;
            }
            self.wait(0.1);
        }
        work(self, Job::FitPart(kind))?;
        work(self, Job::ShutBay(kind))?;
        let s = self.systems();
        if s.part(kind).out || s.part(kind).open || !s.loose.is_empty() { Err(format!("the {kind:?} did not go back in")) } else { Ok(()) }
    }

    fn mend_all(&mut self) -> Vec<String> {
        let spec = self.game.combat_mut().unwrap().systems(self.ship).unwrap().1.clone();
        // Well inside a room, as the ship's own plan has it.
        let within = |i: usize, p: DVec3| {
            let r = &spec.rooms[i];
            let off = (p + DVec3::Y * 0.9 - r.at).abs() - r.half;
            // The Nocturne's saloon is two decks high, with her bridge inside it. Who stands there is on the bridge.
            let other = spec.rooms[..i].iter().any(|r| ((p + DVec3::Y * 0.9 - r.at).abs() - r.half).max_element() < 0.1);
            off.x < -0.3 && off.z < -0.3 && off.y < -0.25 && !other
        };
        let mut faults = vec![];
        for kind in PartKind::ALL {
            let bay = spec.bay(kind);
            {
                let s = self.systems();
                *s = Systems::new(&spec, 1);
                s.part_mut(kind).health = 0.0;
                s.part_mut(kind).fuses = 0;
            }
            self.wait(0.2);
            let disabled = self.game.combat_mut().unwrap().systems(self.ship).map(|(s, spec)| s.status(spec));
            let vital = matches!(kind, PartKind::Reactor | PartKind::Engines);
            if disabled != Some(if vital { Status::Disabled } else { Status::Working }) {
                faults.push(format!("{kind:?} broken and the ship is {disabled:?}"));
            }
            let here = |p: DVec3| within(bay.room, p) && Job::PatchPart(kind).in_reach(&spec, p, false, -0.3);
            let tried = self.go(&format!("the {kind:?}"), here).and_then(|()| self.mend(&format!("{kind:?}"), |s| s.part(kind).patched && (s.part(kind).fuses == 0xFF || s.stores.fuses == 0)));
            if let Err(e) = tried {
                faults.push(e);
                continue;
            }
            if vital && self.game.combat_mut().unwrap().systems(self.ship).map(|(s, spec)| s.status(spec)) != Some(Status::Working) {
                faults.push(format!("she does not fly with the {kind:?} mended"));
            }
            // Cold again: nobody touches a part that blows its fuses.
            *self.systems() = Systems::new(&spec, 1);
            self.wait(0.2);
            faults.extend(self.swap(kind).err());
        }
        // A fire and a hole in every room that can be walked to, and a hull that gave way.
        for (i, r) in spec.rooms.iter().enumerate() {
            let there = |p: DVec3| within(i, p);
            let whole = |s: &Systems| s.rooms[i].fire < 0.01 && s.rooms[i].breach == 0.0 && s.hull > 0.0;
            // One room at a time: with the doors open fire gets about.
            self.only = Some(i);
            *self.systems() = Systems::new(&spec, 1);
            if let Err(e) = self.go(&format!("the {}", r.name), there) {
                faults.push(e);
                continue;
            }
            let s = self.systems();
            (s.rooms[i].fire, s.rooms[i].breach, s.hull) = (0.3, 0.004, 0.0);
            self.wait(0.2);
            let tried = self.mend(&r.name, whole);
            faults.extend(tried.err());
        }
        faults
    }
}

/// Somebody walks to each of the eight parts of every ship, and to every room, and mends what is broken
/// there with the one button a player has. Then they have each part out and in again. Set `FLEET` to some names to try only those.
#[test]
fn sys_001_everything_aboard_every_ship_is_mended_by_hand() {
    let only = std::env::var("FLEET").unwrap_or_default();
    let ships: Vec<_> = SHIPS.iter().filter(|m| only.is_empty() || only.split_whitespace().any(|o| o == **m)).collect();
    let all: Vec<_> = std::thread::scope(|s| {
        let runs: Vec<_> = ships.iter().map(|m| (m, s.spawn(move || {
            let mut t = match Trip::start(m) {
                Ok(t) => t,
                Err(e) => return vec![e],
            };
            t.game.turn_on(Preview::Combat).unwrap();
            if let Err(e) = t.board() {
                return vec![format!("boarding: {e}")];
            }
            t.mend_all()
        }))).collect();
        runs.into_iter().map(|(m, r)| (m, r.join().unwrap_or_else(|_| vec!["panicked".into()]))).collect()
    });
    let mut bad = 0;
    for (model, faults) in all {
        faults.iter().for_each(|f| println!("{model}: {f}"));
        bad += faults.len();
    }
    assert_eq!(bad, 0, "faults are listed above");
}

fn whole_trip(model: &str) -> (String, Vec<String>) {
    let mut faults = vec![];
    let mut t = match Trip::start(model) {
        Ok(t) => t,
        Err(e) => return (String::new(), vec![e]),
    };
    if let Err(e) = t.board() {
        return (String::new(), vec![format!("boarding: {e}")]);
    }
    let boarded = t.seconds;
    faults.extend(t.seats());
    let mut news = format!("aboard in {boarded:.0} s, {} seats", t.cabin.seats.len());
    let trip = t.sit(PILOT).and_then(|()| t.fly()).map(|how| news = format!("{news}, {how}")).and_then(|()| t.leave());
    faults.extend(trip.err());
    (news, faults)
}

/// Set `FLEET` to some names to try only those.
#[test]
fn every_ship_can_be_boarded_flown_and_left() {
    let only = std::env::var("FLEET").unwrap_or_default();
    let ships: Vec<_> = SHIPS.iter().filter(|m| only.is_empty() || only.split_whitespace().any(|o| o == **m)).collect();
    let all: Vec<_> = std::thread::scope(|s| {
        let runs: Vec<_> = ships.iter().map(|m| (m, s.spawn(move || {
            let begun = std::time::Instant::now();
            let done = whole_trip(m);
            eprintln!("{m} took {:.0?}", begun.elapsed());
            done
        }))).collect();
        runs.into_iter().map(|(m, r)| (m, r.join().unwrap_or_else(|_| (String::new(), vec!["panicked".into()])))).collect()
    });
    let mut bad = 0;
    for (model, (news, faults)) in all {
        println!("{model}: {news}");
        faults.iter().for_each(|f| println!("    {f}"));
        bad += faults.len();
    }
    assert_eq!(bad, 0, "faults are listed above");
}
