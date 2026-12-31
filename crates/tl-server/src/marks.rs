//! The points of a job, as `tl_jobs::marks` lists them: gates a ship flies through and things somebody
//! holds a tool on. Switched on with trade. Each one reached is a deed of the job, which also saves how far the
//! crew has got.

use glam::DVec3;
use std::collections::{HashMap, HashSet};
use tl_core::{person::ToolHead, AccountId, FrameId, Pose, TxId};
use tl_jobs::{marks::{next, By}, Ctx, Goal, JobError, Jobs, Verb};
use tl_ledger::{RecordChange, Storage};

/// Unix seconds at which the clock of a job with a score started, by its id.
pub const KIND_CLOCK: &str = "job_clock";

/// Someone who might be at a point.
pub struct Visitor {
    pub who: AccountId,
    /// The ship they fly.
    pub ship: Option<Pose>,
    /// Their eyes and the tool, while it is working.
    pub works: Option<(ToolHead, Pose)>,
}

#[derive(Default)]
pub struct Marks {
    /// Seconds spent at the point in hand, by job.
    spent: HashMap<u64, f64>,
    clocks: HashMap<u64, u64>,
}

impl Marks {
    pub fn open<S: Storage>(jobs: &mut Jobs<S>) -> Result<Self, JobError> {
        let saved = jobs.ledger_mut().records(KIND_CLOCK)?;
        let read = |(k, v): (String, Vec<u8>)| Some((k.parse().ok()?, serde_json::from_slice(&v).ok()?));
        let clocks: HashMap<u64, u64> = saved.into_iter().filter_map(read).filter(|(job, _)| jobs.job(*job).is_some()).collect();
        Ok(Self { spent: HashMap::new(), clocks })
    }

    /// Every tick. `into` gives a pose in another frame.
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, visitors: &[Visitor], into: impl Fn(&Pose, FrameId) -> Option<Pose>, now: u64, dt: f64) {
        let mut on = HashSet::new();
        for v in visitors {
            let theirs = jobs.jobs_of(v.who).filter(|j| jobs.content().marks.contains_key(&j.def));
            let theirs: Vec<_> = theirs.map(|j| (j.id, j.def.clone(), j.stage, j.count())).collect();
            for (job, def, stage, done) in theirs {
                let content = jobs.content();
                let Some((mark, n, of)) = next(&content.marks[&def], stage, done) else { continue };
                let there = mark.pose();
                let is_there = |p: &Pose| into(p, there.frame).is_some_and(|p| p.pos.distance(there.pos) < mark.radius);
                let reached = match mark.by {
                    By::Ship => v.ship.as_ref().is_some_and(is_there),
                    By::Tool(head) => v.works.as_ref().filter(|(t, _)| *t == head).is_some_and(|(_, eyes)| {
                        let seen = into(eyes, there.frame).is_some_and(|e| (e.rot * DVec3::NEG_Z).dot((there.pos - e.pos).normalize_or_zero()) > 0.9);
                        seen && is_there(eyes)
                    }),
                };
                if !reached {
                    continue;
                }
                on.insert(job);
                let spent = self.spent.entry(job).or_default();
                *spent += dt;
                if *spent < mark.seconds {
                    continue;
                }
                self.spent.remove(&job);
                let def = &content.jobs[&def];
                let Goal::Do(verb, target, _) = def.steps[usize::from(stage)].goal.clone() else { continue };
                let timed = def.score.is_some();
                if let Err(e) = self.reached(jobs, v.who, job, (verb, &target), (n, of), mark.counts, timed, now) {
                    eprintln!("marks: {e}");
                }
            }
        }
        // Leave a point early and it starts again.
        self.spent.retain(|job, _| on.contains(job));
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
