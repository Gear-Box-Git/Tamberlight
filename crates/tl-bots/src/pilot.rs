//! Plays the first delivery on the real server from start to pay: takes the job, walks to the crate,
//! loads it, flies to Vantry, and carries it to the clinic. Uses only `tl_core::msg`, and decides
//! each tick from what it last saw, so it carries on after a cut line or a server restart.

use crate::{link::{Incoming, Link}, walker::{Door, Goal, Sight, Step, Walker, Whose}};
use glam::{DQuat, DVec3};
use std::collections::HashMap;
use tl_core::{
    msg::*,
    person::{PersonVisible, Stance},
    ship::{Assists, FlightMode, PilotInput},
    EntityId, FrameId, ItemId, Pose, Tick, Velocity, TICK_HZ,
};
use tl_world::{body, World};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stage {
    Joining,
    TakingJob,
    Loading,
    Boarding,
    LeavingCorrin,
    /// Clear of Corrin, plotting the long burn or under way.
    Burning,
    CallingVantry,
    /// Every pad is taken: told to wait.
    Queueing,
    Landing,
    /// As far as it goes if it was told only to fly.
    Landed,
    Delivering,
    Paid,
}

/// Steps of `data/jobs/board/first_delivery.ron` that are done on foot.
const LOAD: u8 = 1;
const DELIVER: u8 = 8;
const JOB: &str = "first_delivery";

const PLOT: &str = "plotting a burn";
type Ask = (&'static str, Action);

/// The hangar door takes 14 seconds.
const DOOR_TICKS: u64 = 15 * TICK_HZ as u64;
/// Height of the ship's middle over the hangar floor, metres: parked, and on the way out.
const STANDING: f64 = 4.0;
const HOVER: f64 = 5.0;
/// The three sizes of hangar at Corrin. All have their doors towards -Z, with leaves of the same names.
const HANGARS: [&str; 3] = ["corrin_hangar", "bay_small", "bay_large"];

pub struct Pilot {
    pub stage: Stage,
    /// Leaves the crate alone and stays in its seat, for bots with other business.
    pub only_fly: bool,
    /// Flies whatever other work is in hand, without waiting for the first delivery.
    pub other_work: bool,
    pub balance: Option<i64>,
    /// Stage of the first delivery, as last told.
    pub job_stage: Option<u8>,
    pub refusals: Vec<String>,
    pub faults: Vec<String>,
    /// What it had when it took the job.
    before: Option<i64>,
    /// Our ship. Its item number outlives a restart, its entity number does not.
    ship_item: Option<ItemId>,
    me: Option<EntityId>,
    looks: Option<PersonVisible>,
    ship: Option<EntityId>,
    /// Every ship in sight.
    ships: Vec<EntityId>,
    seen: HashMap<EntityId, (Pose, DVec3)>,
    items: HashMap<EntityId, ItemId>,
    crates: Vec<ItemId>,
    places: HashMap<EntityId, (String, Pose)>,
    /// Doors that are open or opening, and when we were told.
    open: HashMap<(EntityId, String), u64>,
    world: World,
    walker: Walker,
    under_way: bool,
    now: u64,
    plotted: bool,
    tick: Tick,
    /// Has had the job screen since it last joined.
    knows_jobs: bool,
    /// Steps in which a ship that is landing has not moved.
    at_rest: u32,
    offers: Vec<JobCard>,
    job: Option<u64>,
    /// Station whose tower has cleared us, since we last joined.
    cleared: Option<u16>,
    queued: Option<u16>,
    pending: Option<(u32, &'static str, u64)>,
    pub(crate) wait_until: u64,
}

impl Default for Pilot {
    fn default() -> Self {
        Self {
            stage: Stage::Joining,
            only_fly: false,
            other_work: false,
            balance: None,
            job_stage: None,
            refusals: vec![],
            faults: vec![],
            before: None,
            ship_item: None,
            me: None,
            looks: None,
            ship: None,
            ships: vec![],
            seen: HashMap::new(),
            items: HashMap::new(),
            crates: vec![],
            places: HashMap::new(),
            open: HashMap::new(),
            world: World::tamber(),
            walker: Walker::default(),
            under_way: false,
            now: 0,
            plotted: false,
            tick: Tick(0),
            knows_jobs: false,
            at_rest: 0,
            offers: vec![],
            job: None,
            cleared: None,
            queued: None,
            pending: None,
            wait_until: 0,
        }
    }
}

impl Pilot {
    /// For bots with other business than the first delivery.
    pub fn only_flying() -> Self {
        Self { only_fly: true, ..Self::default() }
    }

    /// Where it last saw itself.
    pub fn position(&self) -> Option<Pose> {
        self.seen.get(&self.me?).map(|s| s.0)
    }

    pub fn step(&mut self, now: u64, link: &mut impl Link) {
        if !link.connected() {
            // What was seen is out of date; what was done is not.
            let old = std::mem::take(self);
            *self = Self {
                stage: if matches!(old.stage, Stage::Paid | Stage::Landed) { old.stage } else { Stage::Joining },
                only_fly: old.only_fly,
                other_work: old.other_work,
                refusals: old.refusals,
                faults: old.faults,
                balance: old.balance,
                job_stage: old.job_stage,
                before: old.before,
                ship_item: old.ship_item,
                world: old.world,
                walker: old.walker.start_again(),
                ..Self::default()
            };
            link.connect();
            return;
        }
        self.now = now;
        for m in link.poll() {
            self.learn(now, m);
        }
        if let Some((_, what, since)) = self.pending {
            if now > since + 20 * u64::from(TICK_HZ) {
                self.faults.push(format!("no answer to \"{what}\" in 20 s"));
                self.pending = None;
            }
        }
        // Neutral levers would drop a ship out of its burn, so say nothing until we can see it.
        let (control, ask) = self.decide().unwrap_or((Control::None, None));
        if let Some((what, action)) = ask.filter(|_| self.pending.is_none() && now >= self.wait_until) {
            self.pending = Some((link.request(action), what, now));
        }
        link.send_input(InputFrame { tick: Tick(now), control });
    }

    fn learn(&mut self, now: u64, m: Incoming) {
        match m {
            Incoming::Msg(ToClient::Welcome { you, .. }) => self.me = Some(you),
            Incoming::Msg(ToClient::Reply { seq, result }) => match self.pending.take_if(|p| p.0 == seq) {
                Some((_, what, _)) => {
                    self.wait_until = now + 15;
                    // "Busy" means under way already.
                    self.plotted |= what == PLOT && matches!(result, Ok(()) | Err(Refusal::Busy));
                    if result == Err(Refusal::TooFar) {
                        self.walker.try_another_side();
                    }
                    if let Err(why) = result {
                        self.refusals.push(format!("{what}: {why:?}"));
                    }
                }
                None => self.faults.push(format!("answer to request {seq}, which is not open")),
            },
            Incoming::Msg(ToClient::Spawn { id, pose, kind, item }) => {
                match kind {
                    EntityKind::Place { name } => drop(self.places.insert(id, (name, pose))),
                    EntityKind::Ship { .. } => self.ships.push(id),
                    _ => {}
                }
                if let Some(item) = item {
                    if self.items.iter().any(|(other, i)| *other != id && *i == item) {
                        self.faults.push(format!("sees item {} twice", item.0));
                    }
                    self.items.insert(id, item);
                    if self.ship_item == Some(item) {
                        self.ship = Some(id);
                    }
                }
                if self.seen.insert(id, (pose, DVec3::ZERO)).is_some() {
                    self.faults.push(format!("{id:?} appeared twice"));
                }
            }
            Incoming::Msg(ToClient::Despawn { id }) => {
                self.items.remove(&id);
                self.ships.retain(|s| *s != id);
                if self.seen.remove(&id).is_none() {
                    self.faults.push(format!("{id:?} went without having appeared"));
                }
            }
            Incoming::Msg(ToClient::Combat(_)) => {} // these bots do not fight
            Incoming::Msg(ToClient::Event(e)) => match e {
                GameEvent::PointChanged { target, point, open } => {
                    if open > 0.5 {
                        self.open.entry((target, point)).or_insert(now);
                    } else {
                        self.open.remove(&(target, point));
                    }
                }
                GameEvent::Seated { who, ship, seat } if Some(who) == self.me && seat == "seat_pilot" => {
                    self.ship = Some(ship);
                    self.ship_item = self.items.get(&ship).copied().or(self.ship_item);
                }
                GameEvent::Tower { station, line: TowerLine::Cleared { .. } } => (self.cleared, self.queued) = (Some(station), None),
                GameEvent::Tower { station, line: TowerLine::Queue { .. } } => self.queued = Some(station),
                GameEvent::Tower { station, line: TowerLine::Landed } => {
                    self.cleared = None;
                    if self.only_fly && station == body::VANTRY {
                        self.stage = Stage::Landed;
                    }
                }
                GameEvent::Jobs { offers, active, balance } => {
                    self.balance = Some(balance);
                    // There may be other jobs, which are somebody else's business.
                    self.offers = offers.into_iter().filter(|j| j.key == JOB).collect();
                    self.knows_jobs = true;
                    let job = active.iter().find(|j| j.key == JOB);
                    self.job = job.map(|j| j.id);
                    if let Some(j) = job {
                        self.job_stage = Some(j.stage);
                        self.crates = j.crates.clone();
                        self.before.get_or_insert(balance);
                    } else if !self.only_fly && self.before.is_some_and(|b| balance > b) {
                        self.stage = Stage::Paid; // while we were away
                    }
                }
                GameEvent::JobChanged { job, stage, done } if self.job == Some(job) || self.offers.iter().any(|o| o.id == job) => {
                    (self.job, self.job_stage) = ((!done).then_some(job), Some(stage));
                    if done {
                        self.stage = Stage::Paid;
                    }
                }
                GameEvent::CrateDamaged { condition, .. } => self.faults.push(format!("crate damaged to {condition}")),
                GameEvent::Paid { amount, balance } => {
                    // The job screen may have shown the new balance already.
                    if self.balance.is_some_and(|b| b + amount != balance && b != balance) {
                        self.faults.push(format!("paid {amount} but balance went from {:?} to {balance}", self.balance));
                    }
                    self.balance = Some(balance);
                }
                _ => {}
            },
            // Several can share a tick, each with some of what is there.
            Incoming::Snapshot(s) if s.tick >= self.tick => {
                self.tick = s.tick;
                for e in s.entities {
                    if let Some(seen) = self.seen.get_mut(&e.id) {
                        *seen = (e.pose, e.vel.linear);
                    }
                    if Some(e.id) == self.me {
                        self.looks = e.person;
                    }
                }
            }
            Incoming::Snapshot(_) | Incoming::Info(_) => {}
        }
    }

    /// Someone new wakes beside their own ship. The neighbours' are further off.
    fn ship_beside_flat(&self) -> Option<EntityId> {
        let me = self.seen.get(&self.me?).filter(|_| self.tick.0 > 0)?.0;
        if let FrameId::Interior(ship) = me.frame {
            return Some(ship);
        }
        let far = |id: &EntityId| self.seen.get(id).filter(|s| s.0.frame == me.frame).map_or(f64::INFINITY, |s| s.0.pos.distance(me.pos));
        // Hangars stand over each other, and the one below can be nearer than one's own.
        let level = |id: &EntityId| self.seen.get(id).is_some_and(|s| (s.0.pos.y - me.pos.y).abs() < 12.0);
        self.ships.iter().copied().filter(|id| far(id) < 45.0 && level(id)).min_by(|a, b| far(a).total_cmp(&far(b)))
    }

    /// None while something needed is not known yet.
    fn decide(&mut self) -> Option<(Control, Option<Ask>)> {
        if self.ship_item.is_none() {
            self.ship = self.ship_beside_flat();
            self.ship_item = self.ship.and_then(|s| self.items.get(&s).copied());
        }
        let ship = self.ship?;
        let (pose, speed) = *self.seen.get(&ship).filter(|_| self.tick.0 > 0 && self.knows_jobs)?;
        let looks = self.looks?;
        let seated = looks.stance == Stance::Seated;
        let still = if seated { Control::Pilot(PilotInput { gear_down: true, ..Default::default() }) } else { Control::Foot(self.walker.stand()) };
        // A server killed just as she touched down never says that she has.
        self.at_rest = if self.only_fly && self.stage == Stage::Landing && speed.length() < 0.01 { self.at_rest + 1 } else { 0 };
        if self.at_rest > 10 * TICK_HZ {
            self.stage = Stage::Landed;
        }
        if matches!(self.stage, Stage::Paid | Stage::Landed) {
            return Some((still, None));
        }
        if self.job.is_none() {
            self.stage = Stage::TakingJob;
            let offer = self.offers.iter().find(|o| o.key == JOB).map(|o| o.id);
            // Somebody who began with other work is never offered this one. They can still fly.
            if !self.other_work || !seated {
                return Some((still, offer.map(|offer| ("accepting the job", Action::AcceptJob { offer }))));
            }
            let (input, ask) = self.fly(pose);
            return Some((Control::Pilot(input), ask));
        }
        let step = self.job_stage?;
        if (self.only_fly || step > LOAD && step < DELIVER) && seated {
            let (input, ask) = self.fly(pose);
            return Some((Control::Pilot(input), ask));
        }
        self.stage = match step {
            ..=LOAD => Stage::Loading,
            DELIVER.. => Stage::Delivering,
            _ => Stage::Boarding,
        };
        if seated {
            return Some((still, Some(("leaving the seat", Action::LeaveSeat))));
        }
        if self.crates.is_empty() {
            // Accepting tells us the job's number, and only its card says which crate is ours.
            return Some((still, Some(("asking which crate", Action::ListJobs))));
        }
        let ours = self.items.iter().find(|(_, i)| self.crates.contains(i)).and_then(|(id, _)| Some((*id, self.seen.get(id)?.0)));
        let aboard = FrameId::Interior(ship);
        let inside = |x, y, z| Pose { frame: aboard, pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY };
        // In the axes of the place the ship stands in.
        let home = if step < DELIVER { body::CORRIN } else { body::VANTRY };
        let here = |p: &Pose| {
            let p = if p.frame == aboard { p.out_of(&pose) } else { *p };
            self.world.change_frame(&p, &Velocity::default(), FrameId::Body(home), self.tick).map(|p| p.0)
        };
        // A restart drops what people carry. That counts as loaded, but lies in the way in the aisle.
        let loose = looks.carrying.is_some() || ours.is_some_and(|(_, p)| p.frame == aboard && p.pos.x.abs() < 1.2);
        let (goal, then) = if step > LOAD && step < DELIVER && !loose {
            (Goal::Seat, Some(("taking the seat", Action::Interact { target: ship, point: "seat_pilot".into() })))
        } else if looks.carrying.is_none() {
            match ours {
                Some((id, p)) => (Goal::Crate { at: here(&p)?.pos, aboard: p.frame == aboard }, Some(("lifting the crate", Action::PickUp { item: id }))),
                // Shut in the hold, where nobody outside can see it.
                None => (Goal::Bays, None),
            }
        } else if step == DELIVER {
            let counter = Pose { frame: FrameId::Body(home), pos: DVec3::new(71.6, 1.4, 4.95), rot: DQuat::IDENTITY };
            (Goal::Counter, Some(("handing over the crate", Action::Place { pose: counter, strap: false })))
        } else {
            (Goal::Bays, Some(("strapping in the crate", Action::Place { pose: inside(1.5, -1.5, -1.8), strap: true })))
        };
        let me = self.seen.get(&self.me?)?.0;
        let town = self.places.iter().find(|(_, (n, _))| n == "vantry").map(|(id, _)| *id);
        let ship_at = here(&pose)?;
        let hangars = self.places.iter().filter(|(_, (n, p))| HANGARS.contains(&n.as_str()) && p.frame == ship_at.frame);
        let hangar = hangars.map(|(id, (_, p))| (*id, *p)).filter(|(_, p)| p.pos.distance(ship_at.pos) < 10.0).min_by(|a, b| a.1.pos.distance(ship_at.pos).total_cmp(&b.1.pos.distance(ship_at.pos)));
        let of = |d: Door| match d.of {
            Whose::Ship => Some(ship),
            Whose::Hangar => hangar.map(|h| h.0),
            Whose::Town => town,
        };
        let opened = |d: Door| self.open.get(&(of(d)?, d.name.to_string())).copied();
        // Aboard a ship under way, the way to the seat only holds still in the ship's own axes.
        let under_way = goal == Goal::Seat && me.frame == aboard && (pose.frame != FrameId::Body(body::CORRIN) || speed.length() > 0.2);
        if under_way != self.under_way {
            self.under_way = under_way;
            self.walker = std::mem::take(&mut self.walker).start_again();
        }
        let (at, ship_at) = if under_way { (me, Pose { frame: aboard, pos: DVec3::ZERO, rot: DQuat::IDENTITY }) } else { (here(&me)?, ship_at) };
        let sight = Sight { now: self.now, me: at, looks, ship: ship_at, hangar: hangar.map(|h| h.1), aboard: me.frame == aboard, opened: &opened };
        Some(match self.walker.step(goal, &sight) {
            Step::Walk(input) => (Control::Foot(input), None),
            Step::Arrived => (Control::Foot(self.walker.stand()), then),
            Step::Use(d) => (Control::Foot(self.walker.stand()), Some(("opening a door", Action::Interact { target: of(d)?, point: d.name.into() }))),
        })
    }

    fn fly(&mut self, pose: Pose) -> (PilotInput, Option<Ask>) {
        let idle = PilotInput::default();
        match pose.frame {
            FrameId::Body(body::CORRIN) => {
                self.stage = Stage::LeavingCorrin;
                if pose.pos.length() > 3000.0 {
                    return self.burn();
                }
                let hangars = self.places.iter().filter(|(_, (n, _))| HANGARS.contains(&n.as_str())).map(|(id, (_, p))| (*id, *p));
                let near = hangars.min_by(|a, b| a.1.pos.distance(pose.pos).total_cmp(&b.1.pos.distance(pose.pos)));
                let Some((hangar, home)) = near else { return (idle, None) };
                let opening = self.open.get(&(hangar, "door_main_3".into())).copied();
                let at = home.rot.inverse() * (pose.pos - home.pos);
                // The tail is out of the door, which may have shut behind it.
                if at.z < -56.0 {
                    return (PilotInput { translate: DVec3::NEG_Z, ..idle }, None);
                }
                // On the floor, or hovering just off it, until the way out is open.
                let up = ((HOVER - at.y) * 0.4).clamp(-0.3, 0.3);
                let hover = PilotInput { translate: DVec3::new((-at.x * 0.3).clamp(-0.3, 0.3), up, 0.0), lift_engines: true, gear_down: true, ..idle };
                // After a dropped line it may be off the floor already.
                let wait = if at.y > STANDING + 0.2 { hover } else { PilotInput { gear_down: true, ..idle } };
                if self.cleared != Some(body::CORRIN) {
                    return (wait, Some(("calling Corrin tower", Action::HailTower { station: body::CORRIN })));
                }
                if opening.is_none_or(|t| self.now < t + DOOR_TICKS) {
                    return (wait, None);
                }
                let on = if at.y > HOVER - 0.5 { -0.3 } else { 0.0 };
                (PilotInput { translate: DVec3 { z: on, ..hover.translate }, ..hover }, None)
            }
            FrameId::Body(body::ORU) => {
                // Hover until there is a pad, or the ship falls.
                let hold = PilotInput { lift_engines: true, ..idle };
                let assists = Assists { autoland: true, ..Default::default() };
                let input = PilotInput { mode: FlightMode::Air, assists, ..idle };
                if self.cleared == Some(body::VANTRY) {
                    self.stage = Stage::Landing;
                    return (input, None);
                }
                if self.queued == Some(body::VANTRY) {
                    self.stage = Stage::Queueing;
                    return (hold, None);
                }
                self.stage = Stage::CallingVantry;
                (hold, Some(("calling Vantry tower", Action::HailTower { station: body::VANTRY })))
            }
            _ => self.burn(),
        }
    }

    /// Plots a burn to Oru and opens the throttle. The autopilot lines the ship up.
    fn burn(&mut self) -> (PilotInput, Option<Ask>) {
        self.stage = Stage::Burning;
        let go = PilotInput { mode: FlightMode::Travel, throttle: if self.plotted { 1.0 } else { 0.0 }, ..Default::default() };
        // After a reconnect the ship may be under way already, and the answer is then "busy".
        (go, (!self.plotted).then_some((PLOT, Action::PlotBurn { to: Some(body::ORU) })))
    }
}
