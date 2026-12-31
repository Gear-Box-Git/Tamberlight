//! Plays what the real server can host so far: take the job, call the tower, leave Corrin, and
//! call and land at Vantry. Uses only `tl_core::msg`. [`crate::bot::Bot`] takes over the rest when
//! the server has floors, doors and crates.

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
    /// Clear of Corrin. The server cannot plot a long burn for a player yet.
    WaitingForBurn,
    CallingVantry,
    Landing,
    Landed,
}

pub struct Pilot {
    pub stage: Stage,
    pub balance: Option<i64>,
    /// Stage of the first delivery, as last told.
    pub job_stage: Option<u8>,
    pub refusals: Vec<String>,
    pub faults: Vec<String>,
    me: Option<EntityId>,
    ship: Option<EntityId>,
    seen: HashMap<EntityId, (Pose, DVec3)>,
    tick: Tick,
    offers: Vec<JobCard>,
    job: Option<u64>,
    /// Station whose tower has cleared us, since we last joined.
    cleared: Option<u16>,
    pending: Option<(u32, &'static str, u64)>,
    wait_until: u64,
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
            tick: Tick(0),
            offers: vec![],
            job: None,
            cleared: None,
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
            self.learn(now, m);
        }
        if let Some((_, what, since)) = self.pending {
            if now > since + 20 * u64::from(TICK_HZ) {
                self.faults.push(format!("no answer to \"{what}\" in 20 s"));
                self.pending = None;
            }
        }
        let (input, ask) = self.decide();
        if let Some((what, action)) = ask.filter(|_| self.pending.is_none() && now >= self.wait_until) {
            self.pending = Some((link.request(action), what, now));
        }
        link.send_input(InputFrame { tick: Tick(now), control: Control::Pilot(input) });
    }

    fn learn(&mut self, now: u64, m: Incoming) {
        match m {
            Incoming::Msg(ToClient::Welcome { you, .. }) => self.me = Some(you),
            Incoming::Msg(ToClient::Reply { seq, result }) => match self.pending.take_if(|p| p.0 == seq) {
                Some((_, what, _)) => {
                    self.wait_until = now + 15;
                    if let Err(why) = result {
                        self.refusals.push(format!("{what}: {why:?}"));
                    }
                }
                None => self.faults.push(format!("answer to request {seq}, which is not open")),
            },
            Incoming::Msg(ToClient::Spawn { id, pose, .. }) => {
                if self.seen.insert(id, (pose, DVec3::ZERO)).is_some() {
                    self.faults.push(format!("{id:?} appeared twice"));
                }
            }
            Incoming::Msg(ToClient::Despawn { id }) => {
                if self.seen.remove(&id).is_none() {
                    self.faults.push(format!("{id:?} went without having appeared"));
                }
            }
            Incoming::Msg(ToClient::Event(e)) => match e {
                GameEvent::Seated { who, ship, .. } if Some(who) == self.me => self.ship = Some(ship),
                GameEvent::Tower { station, line: TowerLine::Cleared { .. } } => self.cleared = Some(station),
                GameEvent::Tower { station, line: TowerLine::Landed } => {
                    self.cleared = None;
                    if station == body::VANTRY {
                        self.stage = Stage::Landed;
                    }
                }
                GameEvent::Jobs { offers, active, balance } => {
                    self.balance = Some(balance);
                    self.offers = offers;
                    self.job = active.first().map(|j| j.id);
                    self.job_stage = active.first().map(|j| j.stage);
                }
                GameEvent::JobChanged { job, stage, .. } => (self.job, self.job_stage) = (Some(job), Some(stage)),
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

    fn decide(&mut self) -> (PilotInput, Option<(&'static str, Action)>) {
        let idle = PilotInput::default();
        let Some((pose, _)) = self.ship.and_then(|s| self.seen.get(&s)).filter(|_| self.tick.0 > 0) else { return (idle, None) };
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
                // Berths float at z = 700, so +Z leads away from the hub.
                if pose.pos.length() > 3000.0 {
                    self.stage = Stage::WaitingForBurn;
                    return (idle, None);
                }
                self.stage = Stage::LeavingCorrin;
                if self.cleared == Some(body::CORRIN) || pose.pos.length() > 1500.0 {
                    return (PilotInput { translate: DVec3::Z, ..idle }, None);
                }
                (idle, Some(("calling Corrin tower", Action::HailTower { station: body::CORRIN })))
            }
            FrameId::Body(body::ORU) => {
                let assists = Assists { autoland: true, ..Default::default() };
                let input = PilotInput { mode: FlightMode::Air, assists, ..idle };
                if self.cleared == Some(body::VANTRY) {
                    self.stage = Stage::Landing;
                    return (input, None);
                }
                self.stage = Stage::CallingVantry;
                (input, Some(("calling Vantry tower", Action::HailTower { station: body::VANTRY })))
            }
            _ => {
                self.stage = Stage::WaitingForBurn;
                (idle, None)
            }
        }
    }
}
