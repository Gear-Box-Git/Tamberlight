//! Seams of ore in the walls of built places, worked with the cutter and the drill. Switched on with
//! trade. The rules of heat are in `tl_market::dig`; this finds who is working on what, and turns a
//! cracked seam into a crate that belongs to whoever cracked it.

use crate::work::{Around, Work};
use glam::{DQuat, DVec3};
use std::collections::BTreeMap;
use tl_core::{
    msg::{GameEvent, SeamState},
    person::ToolHead,
    AccountId, EntityId, Pose, TxId,
};
use tl_jobs::{Ctx, JobError, Jobs, Verb};
use tl_ledger::{RecordChange, Storage};
use tl_market::dig::{Event, Rules, Seam, Tool};
use tl_sim::Built;

pub const KIND_SEAM: &str = "seam";
/// What a seam near a town holds. Richer places can say otherwise once they exist.
const GOOD: &str = "lampstone";
/// From the eyes to the rock, metres.
const REACH: f64 = 2.6;
/// How far from the middle of a seam a tool still works on it.
const ACROSS: f64 = 0.7;
/// Where the crate goes: this far out from the rock.
const OUT: f64 = 1.2;
/// Ticks between two tellings of the same seam.
const TELL_EVERY: u64 = 6;

/// Someone with a tool working.
pub struct Worker {
    pub who: AccountId,
    pub tool: ToolHead,
    /// Eyes and the way they look.
    pub eyes: Pose,
}

struct Spot {
    /// In the save. The same after a restart, unlike entity ids.
    key: String,
    /// The building it is in, and its name there.
    place: EntityId,
    point: String,
    /// On the rock, with -Z facing out of it.
    face: Pose,
    now: Seam,
    /// Unix seconds. Before this there is nothing to work on.
    back: u64,
    told: SeamState,
    told_at: u64,
}

pub struct Mining {
    rules: Rules,
    spots: Vec<Spot>,
}

impl Mining {
    /// `buildings` are the ids of `scene`, in the same order.
    pub fn open<S: Storage>(jobs: &mut Jobs<S>, buildings: &[EntityId], scene: &[Built], now: u64) -> Result<Self, JobError> {
        let saved: BTreeMap<String, Vec<u8>> = jobs.ledger_mut().records(KIND_SEAM)?.into_iter().collect();
        let mut spots = Vec::new();
        for (id, b) in buildings.iter().zip(scene) {
            for p in b.place.points.iter().filter(|p| p.kind == "seam") {
                let face = b.out(p.at, DQuat::from_rotation_y(p.yaw.to_radians()));
                let key = format!("{}/{}", b.name, p.name);
                let back: u64 = saved.get(&key).and_then(|v| serde_json::from_slice(v).ok()).unwrap_or(0);
                spots.push(Spot { key, place: *id, point: p.name.clone(), face, now: Seam::default(), back, told: SeamState { gone: back > now, ..Default::default() }, told_at: 0 });
            }
        }
        Ok(Self { rules: Rules::standard(), spots })
    }

    /// For tests, to have a seam exactly where one is wanted.
    pub fn add(&mut self, place: EntityId, point: &str, face: Pose) {
        self.spots.push(Spot { key: point.into(), place, point: point.into(), face, now: Seam::default(), back: 0, told: SeamState::default(), told_at: 0 });
    }

    fn state(&self, s: &Spot, now: u64) -> SeamState {
        SeamState {
            // Coarse, so that a cooling rock does not send a message every tick.
            heat: ((s.now.heat * 50.0).round() / 50.0) as f32,
            tested: s.now.tested.then(|| GOOD.to_owned()),
            drilled: ((s.now.drilled * 10.0).round() / 10.0) as f32,
            ready: if s.now.drilled > 0.0 { self.rules.is_ready(s.now.heat) } else { self.rules.stays_ready(s.now.heat) },
            gone: s.back > now,
            back_s: s.back.saturating_sub(now).min(u16::MAX.into()) as u16,
        }
    }

    /// For someone who has just come within sight of a place.
    pub fn seams_of(&self, place: EntityId, now: u64) -> Vec<GameEvent> {
        let here = self.spots.iter().filter(|s| s.place == place);
        here.map(|s| GameEvent::Seam { target: place, point: s.point.clone(), state: self.state(s, now) }).collect()
    }

    /// The seam this person points at, if it is near enough.
    fn aimed_at(&self, w: &Worker, now: u64) -> Option<usize> {
        let ahead = w.eyes.rot * DVec3::NEG_Z;
        let off = |s: &Spot| {
            let to = s.face.pos - w.eyes.pos;
            let along = to.dot(ahead);
            // From in front of the rock only.
            let front = (s.face.rot * DVec3::NEG_Z).dot(-to) > 0.0;
            let miss = (to - ahead * along).length();
            (s.face.frame == w.eyes.frame && s.back <= now && front && along > 0.0 && to.length() < REACH && miss < ACROSS).then_some(miss)
        };
        let near = self.spots.iter().enumerate().filter_map(|(i, s)| Some((i, off(s)?)));
        near.min_by(|a, b| a.1.total_cmp(&b.1)).map(|(i, _)| i)
    }

    /// The seam this person's tool is on, as anybody can see it.
    pub fn seam_at(&self, w: &Worker, now: u64) -> Option<SeamState> {
        self.aimed_at(w, now).map(|i| self.state(&self.spots[i], now))
    }

    /// Every tick. Returns what to tell everyone who can see each place.
    #[allow(clippy::too_many_arguments)]
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, work: &mut Work, around: &impl Around, workers: &[Worker], tick: u64, now: u64, dt: f64) -> Vec<(EntityId, GameEvent)> {
        let mut on: BTreeMap<usize, Vec<(AccountId, Tool)>> = BTreeMap::new();
        for w in workers {
            let tool = match w.tool {
                ToolHead::Cutter => Tool::Cutter,
                ToolHead::Drill => Tool::Drill,
                _ => continue,
            };
            if let Some(i) = self.aimed_at(w, now) {
                on.entry(i).or_default().push((w.who, tool));
            }
        }
        let mut out = Vec::new();
        for i in 0..self.spots.len() {
            let team = on.remove(&i).unwrap_or_default();
            let s = &mut self.spots[i];
            let before = s.now;
            let tools: Vec<Tool> = team.iter().map(|t| t.1).collect();
            let event = s.now.step(&self.rules, &tools, dt);
            let glows = !self.rules.is_ready(before.heat) && self.rules.is_ready(s.now.heat);
            let by = |tool: Tool| team.iter().find(|t| t.1 == tool).map(|t| t.0);
            let ends = matches!(event, Some(Event::Cracked | Event::Shattered));
            if ends {
                let who = by(if event == Some(Event::Cracked) { Tool::Drill } else { Tool::Cutter }).expect("a tool did this");
                let crack = event == Some(Event::Cracked);
                match self.used_up(i, jobs, work, around, who, crack, now) {
                    Ok(()) => {}
                    Err(e) => {
                        // The rock stays as it was, and the next tick tries again.
                        eprintln!("mining: {e}");
                        self.spots[i].now = before;
                        continue;
                    }
                }
            }
            let did = match event {
                Some(Event::Tested) => by(Tool::Drill).map(|w| (w, Verb::Sample)),
                Some(Event::Cracked) => by(Tool::Drill).map(|w| (w, Verb::Crack)),
                Some(Event::Shattered) => by(Tool::Cutter).map(|w| (w, Verb::Shatter)),
                None if glows => by(Tool::Cutter).map(|w| (w, Verb::Heat)),
                None => None,
            };
            if let Some((who, verb)) = did {
                if let Err(e) = jobs.did(Ctx::new(TxId(rand::random()), now), who, None, verb, GOOD, 1) {
                    eprintln!("mining: {e}");
                }
            }
            let state = self.state(&self.spots[i], now);
            let s = &mut self.spots[i];
            let due = event.is_some() || tick >= s.told_at + TELL_EVERY;
            // Whoever was told how long it takes can count for themselves.
            if due && s.told != (SeamState { back_s: s.told.back_s, ..state.clone() }) {
                (s.told, s.told_at) = (state.clone(), tick);
                out.push((s.place, GameEvent::Seam { target: s.place, point: s.point.clone(), state }));
            }
        }
        out
    }

    /// Saves that a seam is spent and, if it cracked well, the crate that came of it, all at once.
    #[allow(clippy::too_many_arguments)]
    fn used_up<S: Storage>(&mut self, i: usize, jobs: &mut Jobs<S>, work: &mut Work, around: &impl Around, who: AccountId, crack: bool, now: u64) -> Result<(), JobError> {
        let s = &self.spots[i];
        let back = now + self.rules.back_s;
        let record = RecordChange::put(KIND_SEAM, s.key.clone(), serde_json::to_vec(&back).expect("a number"));
        let mut ctx = Ctx::new(TxId(rand::random()), now);
        ctx.records.push(record);
        if crack {
            let front = Pose { pos: s.face.pos + s.face.rot * DVec3::new(0.0, 0.0, -OUT), ..s.face };
            work.dug(jobs, around, ctx, who, GOOD, front)?;
        } else {
            jobs.ledger_mut().commit(tl_ledger::Batch { tx: ctx.tx, entries: Vec::new(), records: ctx.records })?;
        }
        self.spots[i].back = back;
        Ok(())
    }
}
