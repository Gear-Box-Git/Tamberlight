//! The points of a job, as `tl_jobs::marks` lists them: gates a ship flies through and things somebody
//! holds a tool on. Switched on with trade. Each one reached is a deed of the job, which also saves how far the
//! crew has got.

use glam::DVec3;
use std::collections::{HashMap, HashSet};
use tl_core::{person::ToolHead, AccountId, FrameId, ItemId, Pose, TxId};
use tl_jobs::{marks::{next, By, Mark}, Ctx, Goal, JobError, Jobs, Verb};
use tl_ledger::{RecordChange, Storage};

/// Unix seconds at which the clock of a job with a score started, by its id.
pub const KIND_CLOCK: &str = "job_clock";

/// Someone who might be at a point.
pub struct Visitor {
    /// The ship they fly.
    pub ship: Option<Pose>,
    /// Their eyes and the tool, while it is working.
    pub works: Option<(ToolHead, Pose)>,
    /// Where they stand, unless seated.
    pub feet: Option<Pose>,
    /// Their ships that stand at a port, and which port.
    pub docked: Vec<(ItemId, &'static str)>,
}

impl Visitor {
    /// Is this head working on that point?
    pub fn holds(&self, mark: &Mark, head: ToolHead, into: impl Fn(&Pose, FrameId) -> Option<Pose>) -> bool {
        let at = mark.aim();
        let eyes = self.works.as_ref().filter(|w| w.0 == head).and_then(|w| into(&w.1, at.frame));
        eyes.is_some_and(|e| {
            let to = at.pos - e.pos;
            to.length() < mark.radius && (e.rot * DVec3::NEG_Z).dot(to.normalize_or_zero()) > 0.9
        })
    }
}

#[derive(Default)]
pub struct Marks {
    /// Seconds spent at the point in hand, by job.
    spent: HashMap<u64, f64>,
    clocks: HashMap<u64, u64>,
    /// Jobs whose ship is up where it is seen.
    high: HashSet<u64>,
}

impl Marks {
    pub fn open<S: Storage>(jobs: &mut Jobs<S>) -> Result<Self, JobError> {
        let saved = jobs.ledger_mut().records(KIND_CLOCK)?;
        let read = |(k, v): (String, Vec<u8>)| Some((k.parse().ok()?, serde_json::from_slice(&v).ok()?));
        let clocks: HashMap<u64, u64> = saved.into_iter().filter_map(read).filter(|(job, _)| jobs.job(*job).is_some()).collect();
        Ok(Self { clocks, ..Self::default() })
    }

    /// A job that came from another server, with its clock as saved there.
    pub fn take_in(&mut self, job: u64, saved: &[u8]) {
        self.clocks.extend(serde_json::from_slice(saved).ok().map(|began| (job, began)));
    }
    /// A job that went to another server.
    pub fn gone(&mut self, job: u64) {
        self.clocks.remove(&job);
        self.spent.remove(&job);
        self.high.remove(&job);
    }

    /// Every tick. `into` gives a pose in another frame. Returns the crews who have just lost pay.
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, visitors: &HashMap<AccountId, Visitor>, into: impl Fn(&Pose, FrameId) -> Option<Pose>, now: u64, dt: f64) -> Vec<AccountId> {
        let mut on = HashSet::new();
        let mut due = Vec::new();
        let mut high = HashSet::new();
        let mut seen = Vec::new();
        let content = jobs.content();
        for job in jobs.with_marks() {
            let Some((mark, n, of)) = next(&content.marks[&job.def], job.stage, job.count()) else { continue };
            let there = mark.pose();
            if let Some(under) = mark.under.filter(|_| n > 0) {
                let up = |v: &Visitor| v.ship.as_ref().and_then(|p| into(p, there.frame)).is_some_and(|p| p.pos.y > under);
                if let Some(c) = job.crew.iter().find(|c| visitors.get(&c.who).is_some_and(up)) {
                    high.insert(job.id);
                    if !self.high.contains(&job.id) {
                        seen.push((c.who, job.id, job.crew.iter().map(|c| c.who).collect::<Vec<_>>()));
                    }
                }
            }
            let is_there = |p: &Pose| into(p, there.frame).is_some_and(|p| p.pos.distance(there.pos) < mark.radius);
            let reaches = |v: &Visitor| match mark.by {
                By::Ship => v.ship.as_ref().is_some_and(is_there),
                By::Tool(head) => v.holds(mark, head, &into),
                By::Foot => v.feet.as_ref().is_some_and(is_there),
                By::Boarding => v.feet.as_ref().is_some_and(is_there) && v.docked.iter().any(|d| d.1 == mark.near.station()),
                // The ship the job is flown in, once it is known: another one parked there brings nobody.
                By::Landed => v.docked.iter().any(|d| d.1 == mark.near.station() && job.ship.is_none_or(|s| s == d.0)),
            };
            let Some(who) = job.crew.iter().map(|c| c.who).find(|w| visitors.get(w).is_some_and(reaches)) else { continue };
            on.insert(job.id);
            let spent = self.spent.entry(job.id).or_default();
            *spent += dt;
            if *spent < mark.seconds {
                continue;
            }
            on.remove(&job.id);
            let def = &content.jobs[&job.def];
            if let Goal::Do(verb, target, _) = &def.steps[usize::from(job.stage)].goal {
                due.push((who, job.id, *verb, target.clone(), (n, of), mark.counts, def.score.is_some()));
            }
        }
        // Leave a point early and it starts again.
        self.spent.retain(|job, _| on.contains(job));
        self.high = high;
        let mut told = Vec::new();
        for (who, job, crew) in seen {
            let by = jobs.job(job).and_then(|j| jobs.content().jobs[&j.def].mishaps.iter().find(|m| m.when == Verb::Seen)).map(|m| m.what.clone());
            let Some(by) = by else { continue };
            match jobs.did(Ctx::new(TxId(rand::random()), now), who, Some(job), Verb::Seen, &by, 1) {
                Ok(_) => told.extend(crew),
                Err(e) => eprintln!("marks: {e}"),
            }
        }
        for (who, job, verb, target, place, counts, timed) in due {
            if let Err(e) = self.reached(jobs, who, job, (verb, &target), place, counts, timed, now) {
                eprintln!("marks: {e}");
            }
        }
        told
    }

    #[allow(clippy::too_many_arguments)]
    fn reached<S: Storage>(&mut self, jobs: &mut Jobs<S>, who: AccountId, job: u64, (verb, target): (Verb, &str), (n, of): (u32, u32), counts: u32, timed: bool, now: u64) -> Result<(), JobError> {
        let mut ctx = Ctx::new(TxId(rand::random()), now);
        if timed && n == 0 {
            ctx.records.push(RecordChange::put(KIND_CLOCK, job.to_string(), serde_json::to_vec(&now).expect("a number")));
        }
        if timed && n + 1 == of {
            if let Some(from) = self.clocks.get(&job) {
                jobs.score(Ctx::new(TxId(rand::random()), now), job, now.saturating_sub(*from) as u32)?;
            }
            ctx.records.push(RecordChange::delete(KIND_CLOCK, job.to_string()));
        }
        jobs.did(ctx, who, Some(job), verb, target, counts)?;
        if timed && n == 0 {
            self.clocks.insert(job, now);
        }
        Ok(())
    }
}
