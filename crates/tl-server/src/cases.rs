//! Investigations in the running game. For each one taken the server picks who did it, saves that, and
//! tells the crew only what they have found out so far. They name someone by holding the scanner on them.

use crate::marks::Visitor;
use rand::seq::IndexedRandom;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use tl_core::{msg::GameEvent, person::ToolHead, AccountId, FrameId, Pose, TxId};
use tl_jobs::{cases::Case, Ctx, Job, JobError, Jobs, Verb};
use tl_ledger::{Batch, RecordChange, Storage};

/// Who did it, by the job's id.
pub const KIND_CASE: &str = "job_case";
/// Longer than a look, so that nobody is named by mistake.
pub const NAMING: f64 = 5.0;

#[derive(Clone, Debug, Serialize, Deserialize)]
struct Truth {
    culprit: usize,
    /// Wrongly named so far.
    wrong: Vec<usize>,
}

#[derive(Default)]
pub struct Cases {
    truth: HashMap<u64, Truth>,
    /// Who the scanner is on, and for how long.
    held: HashMap<u64, (usize, f64)>,
}

fn record(job: u64, t: &Truth) -> RecordChange {
    RecordChange::put(KIND_CASE, job.to_string(), serde_json::to_vec(t).expect("numbers"))
}

fn under_way<S: Storage>(jobs: &Jobs<S>) -> impl Iterator<Item = &Job> {
    jobs.with_marks().filter(|j| jobs.content().cases.contains_key(&j.def))
}

impl Cases {
    pub fn open<S: Storage>(jobs: &mut Jobs<S>) -> Result<Self, JobError> {
        let saved = jobs.ledger_mut().records(KIND_CASE)?;
        let read = |(k, v): (String, Vec<u8>)| Some((k.parse().ok()?, serde_json::from_slice(&v).ok()?));
        let truth = saved.into_iter().filter_map(read).filter(|(job, _)| jobs.job(*job).is_some()).collect();
        Ok(Self { truth, held: HashMap::new() })
    }

    /// An investigation that came from another server. Whoever did it there did it here.
    pub fn take_in(&mut self, job: u64, saved: &[u8]) {
        self.truth.extend(serde_json::from_slice(saved).ok().map(|t| (job, t)));
    }
    /// One that went to another server.
    pub fn gone(&mut self, job: u64) {
        self.truth.remove(&job);
        self.held.remove(&job);
    }

    /// Every tick, before anything can be scanned. Returns the crews whose notes have changed.
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, visitors: &HashMap<AccountId, Visitor>, into: impl Fn(&Pose, FrameId) -> Option<Pose>, now: u64, dt: f64) -> Result<Vec<AccountId>, JobError> {
        let new: Vec<_> = under_way(jobs).filter(|j| !self.truth.contains_key(&j.id)).map(|j| (j.id, jobs.content().cases[&j.def].suspects.len())).collect();
        for (job, suspects) in new {
            let culprit = *(0..suspects).collect::<Vec<_>>().choose(&mut rand::rng()).expect("checked when read");
            let t = Truth { culprit, wrong: Vec::new() };
            jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records: vec![record(job, &t)] })?;
            self.truth.insert(job, t);
        }

        let mut held = HashMap::new();
        let mut named = Vec::new();
        for job in under_way(jobs).filter(|j| j.stage == 2) {
            let case = &jobs.content().cases[&job.def];
            let wrong = &self.truth[&job.id].wrong;
            let people: Vec<_> = case.people(2, NAMING).collect();
            let on = job.crew.iter().find_map(|c| {
                let v = visitors.get(&c.who)?;
                let i = (0..people.len()).find(|i| !wrong.contains(i) && v.holds(&people[*i], ToolHead::Scan, &into))?;
                Some((c.who, i))
            });
            let Some((who, i)) = on else { continue };
            let before = self.held.get(&job.id).filter(|h| h.0 == i).map_or(0.0, |h| h.1);
            held.insert(job.id, (i, before + dt));
            if before + dt >= NAMING {
                named.push((who, job.id, i, job.crew.iter().map(|c| c.who).collect::<Vec<_>>()));
            }
        }
        self.held = held;
        let mut told = Vec::new();
        for (who, job, i, crew) in named {
            self.held.remove(&job);
            let t = &self.truth[&job];
            let mut ctx = Ctx::new(TxId(rand::random()), now);
            if i == t.culprit {
                ctx.records.push(RecordChange::delete(KIND_CASE, job.to_string()));
                jobs.did(ctx, who, Some(job), Verb::Accuse, "culprit", 1)?;
                self.truth.remove(&job);
            } else {
                let mut t = t.clone();
                t.wrong.push(i);
                ctx.records.push(record(job, &t));
                jobs.did(ctx, who, Some(job), Verb::Accuse, "innocent", 1)?;
                self.truth.insert(job, t);
                told.extend(crew);
            }
        }
        Ok(told)
    }

    /// Everything they know, in the order they found it out.
    fn notes(&self, case: &Case, job: &Job) -> Vec<String> {
        let Some(t) = self.truth.get(&job.id) else { return Vec::new() };
        let done = |step: u8, all: usize| if job.stage > step { all } else if job.stage == step { job.count() as usize } else { 0 };
        let clues = (0..done(0, case.clues.len())).filter_map(|i| case.clue(i, t.culprit));
        let people = (0..done(1, case.suspects.len())).filter_map(|i| case.about(i));
        let wrong = t.wrong.iter().map(|i| format!("It was not {}.", case.suspects[*i].name));
        clues.chain(people).chain(wrong).collect()
    }

    /// Adds what they know to their job cards.
    pub fn add_notes<S: Storage>(&self, jobs: &Jobs<S>, screen: &mut GameEvent) {
        let GameEvent::Jobs { active, .. } = screen else { return };
        for card in active {
            if let (Some(case), Some(job)) = (jobs.content().cases.get(&card.key), jobs.job(card.id)) {
                card.notes.splice(0..0, self.notes(case, job));
            }
        }
    }

    /// For tests: who did it.
    pub fn culprit(&self, job: u64) -> Option<usize> {
        self.truth.get(&job).map(|t| t.culprit)
    }
}
