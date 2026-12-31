//! Plays what the real server can host so far: take the job, call the tower, fly out of
//! the hangar, burn to Oru, and call and land at Vantry. Uses only `tl_core::msg`.
//! [`crate::bot::Bot`] takes over the rest when the server has walking and crates.

use crate::link::{Incoming, Link};
use glam::DVec3;
use std::collections::HashMap;
use tl_core::{msg::*, ship::{Assists, FlightMode, PilotInput}, EntityId, FrameId, Pose, Tick, TICK_HZ};
use tl_world::body;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stage {
    Joining,
    TakingJob,
    LeavingCorrin,
    /// Clear of Corrin, plotting the long burn or under way.
    Burning,
    CallingVantry,
    /// Every pad is taken: told to wait.
    Queueing,
    Landing,
    Landed,
}

const JOB: &str = "first_delivery";
const PLOT: &str = "plotting a burn";
/// The hangar door takes 14 seconds.
const DOOR_TICKS: u64 = 15 * TICK_HZ as u64;
/// Height of the ship's middle over the hangar floor on the way out, metres. It stands at 4.
const HOVER: f64 = 5.0;

pub struct Pilot {
    pub stage: Stage,
    pub balance: Option<i64>,
    /// Stage of the first delivery, as last told.
    pub job_stage: Option<u8>,
    pub refusals: Vec<String>,
    pub faults: Vec<String>,
    pub(crate) me: Option<EntityId>,
    pub(crate) ship: Option<EntityId>,
    pub(crate) seen: HashMap<EntityId, (Pose, DVec3)>,
    /// Hangars, and when each was told that its main door is opening.
    hangars: HashMap<EntityId, (Pose, Option<u64>)>,
    now: u64,
    /// When we were last seen to move, or joined.
    moving: u64,
    plotted: bool,
    tick: Tick,
    pub(crate) offers: Vec<JobCard>,
    pub(crate) job: Option<u64>,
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
            balance: None,
            job_stage: None,
            refusals: vec![],
            faults: vec![],
            me: None,
            ship: None,
            seen: HashMap::new(),
            hangars: HashMap::new(),
            now: 0,
            moving: u64::MAX / 2,
            plotted: false,
            tick: Tick(0),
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
    pub fn step(&mut self, now: u64, link: &mut impl Link) {
        if !link.connected() {
            // What was seen is out of date; what was done is not.
            let stage = if self.stage == Stage::Landed { Stage::Landed } else { Stage::Joining };
            let (refusals, faults) = (std::mem::take(&mut self.refusals), std::mem::take(&mut self.faults));
            *self = Self { stage, refusals, faults, balance: self.balance, job_stage: self.job_stage, ..Self::default() };
            link.connect();
            return;
        }
        for m in link.poll() {
            self.hear(now, m);
        }
        let (input, ask) = self.decide();
        // Neutral levers would drop a ship out of its burn, so say nothing until we can see it.
        self.act(now, link, input.map_or(Control::None, Control::Pilot), ask);
    }

    pub(crate) fn hear(&mut self, now: u64, m: Incoming) {
        self.now = now;
        self.learn(now, m);
    }

    /// Sends this tick's controls, and a request unless one is still waiting for its answer.
    pub(crate) fn act(&mut self, now: u64, link: &mut impl Link, control: Control, ask: Option<(&'static str, Action)>) {
        self.now = now;
        if let Some((_, what, since)) = self.pending {
            if now > since + 20 * u64::from(TICK_HZ) {
                self.faults.push(format!("no answer to \"{what}\" in 20 s"));
                self.pending = None;
            }
        }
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
                    self.plotted |= what == PLOT && result.is_ok();
                    if let Err(why) = result {
                        self.refusals.push(format!("{what}: {why:?}"));
                    }
                }
                None => self.faults.push(format!("answer to request {seq}, which is not open")),
            },
            Incoming::Msg(ToClient::Spawn { id, pose, kind, .. }) => {
                if matches!(kind, EntityKind::Place { name } if name == "corrin_hangar") {
                    self.hangars.insert(id, (pose, None));
                }
                if self.seen.insert(id, (pose, DVec3::ZERO)).is_some() {
                    self.faults.push(format!("{id:?} appeared twice"));
                }
            }
            Incoming::Msg(ToClient::Despawn { id }) => {
                if self.seen.remove(&id).is_none() {
                    self.faults.push(format!("{id:?} went without having appeared"));
                }
            }
            Incoming::Msg(ToClient::Combat(_)) => {} // these bots do not fight
            Incoming::Msg(ToClient::Event(e)) => match e {
                GameEvent::PointChanged { target, point, open } if point == "door_main_3" => {
                    if let Some(h) = self.hangars.get_mut(&target) {
                        h.1 = (open > 0.5).then_some(now);
                    }
                }
                GameEvent::Seated { who, ship, .. } if Some(who) == self.me => (self.ship, self.moving) = (Some(ship), now),
                GameEvent::Tower { station, line: TowerLine::Cleared { .. } } => (self.cleared, self.queued) = (Some(station), None),
                GameEvent::Tower { station, line: TowerLine::Queue { .. } } => self.queued = Some(station),
                GameEvent::Tower { station, line: TowerLine::Landed } => {
                    self.cleared = None;
                    if station == body::VANTRY {
                        self.stage = Stage::Landed;
                    }
                }
                GameEvent::Jobs { offers, active, balance } => {
                    self.balance = Some(balance);
                    let ours = active.iter().find(|j| j.key == JOB);
                    self.offers = offers.into_iter().filter(|j| j.key == JOB).collect();
                    self.job = ours.map(|j| j.id);
                    self.job_stage = ours.map(|j| j.stage);
                }
                GameEvent::JobChanged { job, stage, .. } if self.job == Some(job) || self.offers.iter().any(|o| o.id == job) => (self.job, self.job_stage) = (Some(job), Some(stage)),
                GameEvent::Paid { amount, balance } => {
                    if self.balance.is_some_and(|b| b + amount != balance) {
                        self.faults.push(format!("paid {amount} but balance went from {:?} to {balance}", self.balance));
                    }
                    self.balance = Some(balance);
                }
                _ => {}
            },
            Incoming::Snapshot(s) if s.tick > self.tick => {
                self.tick = s.tick;
                for e in s.entities {
                    if let Some(seen) = self.seen.get_mut(&e.id) {
                        *seen = (e.pose, e.vel.linear);
                    }
                }
            }
            Incoming::Snapshot(_) | Incoming::Info(_) => {}
        }
    }

    pub(crate) fn decide(&mut self) -> (Option<PilotInput>, Option<(&'static str, Action)>) {
        let Some((pose, vel)) = self.ship.and_then(|s| self.seen.get(&s)).copied().filter(|_| self.tick.0 > 0) else { return (None, None) };
        // Our jobs are not known yet, just after joining. Neutral levers would end a burn under way.
        if self.job.is_none() && self.offers.is_empty() {
            return (None, None);
        }
        let (input, ask) = self.fly(pose, vel);
        (Some(input), ask)
    }

    fn fly(&mut self, pose: Pose, vel: DVec3) -> (PilotInput, Option<(&'static str, Action)>) {
        let idle = PilotInput::default();
        if self.stage == Stage::Landed {
            return (PilotInput { gear_down: true, mode: FlightMode::Air, ..idle }, None);
        }
        let Some(_) = self.job else {
            self.stage = Stage::TakingJob;
            let offer = self.offers.first().map(|o| o.id);
            return (idle, offer.map(|offer| ("accepting the job", Action::AcceptJob { offer })));
        };
        match pose.frame {
            FrameId::Body(body::CORRIN) => {
                self.stage = Stage::LeavingCorrin;
                if pose.pos.length() > 3000.0 {
                    return self.burn();
                }
                let near = self.hangars.values().min_by(|a, b| a.0.pos.distance(pose.pos).total_cmp(&b.0.pos.distance(pose.pos)));
                let Some(&(home, opening)) = near else { return (idle, None) };
                let at = home.rot.inverse() * (pose.pos - home.pos);
                if at.z < -70.0 {
                    return (PilotInput { translate: DVec3::NEG_Z, ..idle }, None);
                }
                // On the floor until the way out is open. If the server was killed on our way out, stay in the air.
                let flying = at.y > 4.5;
                let up = ((HOVER - at.y) * 0.4).clamp(-0.3, 0.3);
                let hover = DVec3::new((-at.x * 0.3).clamp(-0.3, 0.3), up, 0.0);
                let parked = PilotInput { gear_down: true, lift_engines: flying, translate: if flying { hover } else { DVec3::ZERO }, ..idle };
                if self.cleared != Some(body::CORRIN) {
                    return (parked, Some(("calling Corrin tower", Action::HailTower { station: body::CORRIN })));
                }
                if opening.is_none_or(|t| self.now < t + DOOR_TICKS) {
                    return (parked, None);
                }
                let on = if at.y > HOVER - 0.5 { -0.3 } else { 0.0 };
                (PilotInput { translate: hover.with_z(on), lift_engines: true, ..parked }, None)
            }
            FrameId::Body(body::ORU) => {
                // Hover until there is a pad, or the ship falls.
                let hold = PilotInput { lift_engines: true, ..idle };
                let assists = Assists { autoland: true, ..Default::default() };
                let input = PilotInput { mode: FlightMode::Air, assists, ..idle };
                if self.cleared == Some(body::VANTRY) {
                    // Down already, if the server was killed before it could say so.
                    if vel.length() > 0.01 || pose.pos.length() > 2.01e5 {
                        self.moving = self.now;
                    }
                    self.stage = if self.now > self.moving + 60 { Stage::Landed } else { Stage::Landing };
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
    fn burn(&mut self) -> (PilotInput, Option<(&'static str, Action)>) {
        self.stage = Stage::Burning;
        let go = PilotInput { mode: FlightMode::Travel, throttle: if self.plotted { 1.0 } else { 0.0 }, ..Default::default() };
        // After a reconnect the ship may be under way already, and the answer is then "busy".
        (go, (!self.plotted).then_some((PLOT, Action::PlotBurn { to: Some(body::ORU) })))
    }
}
