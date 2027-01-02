//! Seams of ore in the walls of built places, worked with the cutter and the drill. Switched on with
//! trade. The rules of heat are in `tl_market::dig`, and the seams of outposts in `tl_market::seams`. This finds who is working on what, and turns a
//! cracked seam into a crate that belongs to whoever cracked it.

use crate::work::{Around, Work};
use glam::{DQuat, DVec3};
use std::collections::BTreeMap;
use tl_core::{
    msg::{Broke, GameEvent, SeamState},
    person::ToolHead,
    AccountId, EntityId, Pose, TxId,
};
use tl_jobs::{Ctx, JobError, Jobs, Verb};
use tl_ledger::{RecordChange, Storage};
use tl_market::{dig::{Event, Seam, Tool}, seams::{Lode, Seams}};
use tl_sim::Built;

pub const KIND_SEAM: &str = "seam";
/// From the eyes to the rock, metres.
const REACH: f64 = 2.6;
/// How far from the middle of a seam a tool still works on it.
const ACROSS: f64 = 0.7;
/// Where the crate goes: this far out from the rock.
const OUT: f64 = 1.2;
/// Ticks between two tellings of the same seam, and of one that somebody works, who steers by it.
const TELL_EVERY: u64 = 6;
const TELL_WORKED: u64 = 4;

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
    /// Level, with -Z the way to step back from it.
    out: Pose,
    lode: &'static Lode,
    /// Crates in it when it is fresh, and now.
    rich: u8,
    left: u8,
    /// A clean break has left one more crate in it since it was fresh. That happens once.
    held: bool,
    hands: u8,
    now: Seam,
    /// Unix seconds. Before this there is nothing to work on.
    back: u64,
    told: SeamState,
    told_at: u64,
}

/// What the save keeps of a seam: when it is back, and how many crates are left in one that is not empty.
/// Older saves have only the first.
#[derive(serde::Serialize, serde::Deserialize)]
#[serde(untagged)]
enum Saved {
    Back(u64),
    Left {
        back: u64,
        left: u8,
        #[serde(default, skip_serializing_if = "std::ops::Not::not")]
        held: bool,
    },
}

#[derive(Default)]
pub struct Mining {
    spots: Vec<Spot>,
}

impl Mining {
    /// `buildings` are the ids of `scene`, in the same order.
    pub fn open<S: Storage>(jobs: &mut Jobs<S>, buildings: &[EntityId], scene: &[Built], now: u64) -> Result<Self, JobError> {
        let saved: BTreeMap<String, Vec<u8>> = jobs.ledger_mut().records(KIND_SEAM)?.into_iter().collect();
        let mut it = Self::default();
        for (id, b) in buildings.iter().zip(scene) {
            let mut add = |name: &str, at: DVec3, yaw: f64, tilt: f64, rich: u8| {
                let level = b.out(at, DQuat::from_rotation_y(yaw.to_radians()));
                let key = format!("{}/{name}", b.name);
                let (back, left, held) = match saved.get(&key).and_then(|v| serde_json::from_slice(v).ok()) {
                    Some(Saved::Back(back)) => (back, rich, false),
                    Some(Saved::Left { back, left, held }) => (back, left.clamp(1, rich), held),
                    None => (0, rich, false),
                };
                let told = SeamState { gone: back > now, ..Default::default() };
                it.spots.push(Spot { back, left, held, told, ..Spot::new(key, *id, name, level, tilt, Seams::standard().lode(b.name, name), rich) });
            };
            for p in b.place.points.iter().filter(|p| p.kind == "seam") {
                add(&p.name, p.at, p.yaw, 0.0, 1);
            }
            for s in Seams::standard().at(b.name) {
                add(&s.name, s.at.into(), s.yaw, s.tilt, s.rich);
            }
        }
        Ok(it)
    }

    /// For tests, to have a seam exactly where one is wanted.
    pub fn add(&mut self, place: EntityId, point: &str, face: Pose) {
        self.spots.push(Spot::new(point.into(), place, point, face, 0.0, Seams::standard().lode("", point), 1));
    }

    fn state(&self, s: &Spot, now: u64) -> SeamState {
        SeamState {
            // Coarse, so that a cooling rock does not send a message every tick.
            heat: if s.hands > 0 { ((s.now.heat * 200.0).round() / 200.0) as f32 } else { ((s.now.heat * 50.0).round() / 50.0) as f32 },
            tested: s.now.tested.then(|| s.lode.good.clone()),
            drilled: ((s.now.drilled * 10.0).round() / 10.0) as f32,
            ready: if s.now.drilled > 0.0 { s.lode.rules.is_ready(s.now.heat) } else { s.lode.rules.stays_ready(s.now.heat) },
            gone: s.back > now,
            back_s: s.back.saturating_sub(now).min(u16::MAX.into()) as u16,
            left: if s.now.tested { s.left } else { 0 },
            scorched: s.now.scorched,
            held: s.held,
            hands: s.hands,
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
            let (before, lode) = (s.now, s.lode);
            let rules = &lode.rules;
            let tools: Vec<Tool> = team.iter().map(|t| t.1).collect();
            s.hands = tools.len().min(u8::MAX.into()) as u8;
            let event = s.now.step(rules, &tools, dt);
            let glows = !rules.is_ready(before.heat) && rules.is_ready(s.now.heat);
            let by = |tool: Tool| team.iter().find(|t| t.1 == tool).map(|t| t.0);
            let ends = matches!(event, Some(Event::Cracked | Event::Shattered));
            let clean = s.now.clean && !s.held;
            if ends {
                // Brittle rock can be ruined with the drill too.
                let first = if event == Some(Event::Cracked) { Tool::Drill } else { Tool::Cutter };
                let who = by(first).or(by(Tool::Drill)).expect("a tool did this");
                let crack = event == Some(Event::Cracked);
                match self.used_up(i, jobs, work, around, who, if !crack { Broke::Shattered } else if clean { Broke::Clean } else { Broke::Plain }, now) {
                    Ok(told) => out.push(told),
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
                Some(Event::Shattered) => by(Tool::Cutter).or(by(Tool::Drill)).map(|w| (w, Verb::Shatter)),
                None if glows => by(Tool::Cutter).map(|w| (w, Verb::Heat)),
                None => None,
            };
            if let Some((who, verb)) = did {
                if let Err(e) = jobs.did(Ctx::new(TxId(rand::random()), now), who, None, verb, &lode.good, 1) {
                    eprintln!("mining: {e}");
                }
            }
            let state = self.state(&self.spots[i], now);
            let s = &mut self.spots[i];
            let due = event.is_some() || tick >= s.told_at + if s.hands > 0 { TELL_WORKED } else { TELL_EVERY };
            // Whoever was told how long it takes can count for themselves.
            if due && s.told != (SeamState { back_s: s.told.back_s, ..state.clone() }) {
                (s.told, s.told_at) = (state.clone(), tick);
                out.push((s.place, GameEvent::Seam { target: s.place, point: s.point.clone(), state }));
            }
        }
        out
    }

    /// Saves what is left of a seam and, if it cracked well, the crate that came of it, all at once.
    #[allow(clippy::too_many_arguments)]
    fn used_up<S: Storage>(&mut self, i: usize, jobs: &mut Jobs<S>, work: &mut Work, around: &impl Around, who: AccountId, how: Broke, now: u64) -> Result<(EntityId, GameEvent), JobError> {
        let s = &self.spots[i];
        // Too much heat spoils all of it, however much there was.
        let crack = how != Broke::Shattered;
        let left = if how == Broke::Clean { s.left } else if crack { s.left - 1 } else { 0 };
        let held = left > 0 && (s.held || how == Broke::Clean);
        let back = if left == 0 { now + s.lode.rules.back_s } else { 0 };
        let saved = if left == 0 { Saved::Back(back) } else { Saved::Left { back, left, held } };
        let record = RecordChange::put(KIND_SEAM, s.key.clone(), serde_json::to_vec(&saved).expect("numbers"));
        let mut ctx = Ctx::new(TxId(rand::random()), now);
        ctx.records.push(record);
        if crack {
            let front = Pose { pos: s.out.pos + s.out.rot * DVec3::new(0.0, 0.0, -OUT), ..s.out };
            work.dug(jobs, around, ctx, who, &s.lode.good, front)?;
        } else {
            jobs.ledger_mut().commit(tl_ledger::Batch { tx: ctx.tx, entries: Vec::new(), records: ctx.records })?;
        }
        let s = &mut self.spots[i];
        s.back = back;
        s.left = if left == 0 { s.rich } else { left };
        // The same rock, so what is in it is known.
        s.now.tested = left > 0;
        s.held = held;
        Ok((s.place, GameEvent::SeamBroke { target: s.place, point: s.point.clone(), how }))
    }
}

impl Spot {
    fn new(key: String, place: EntityId, point: &str, out: Pose, tilt: f64, lode: &'static Lode, rich: u8) -> Self {
        let face = Pose { rot: out.rot * DQuat::from_rotation_x(tilt.to_radians()), ..out };
        Self { key, place, point: point.into(), face, out, lode, rich, left: rich, held: false, hands: 0, now: Seam::default(), back: 0, told: SeamState::default(), told_at: 0 }
    }
}
