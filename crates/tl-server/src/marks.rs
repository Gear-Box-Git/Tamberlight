//! The points of a job, as `tl_jobs::marks` lists them: gates a ship flies through and things somebody
//! holds a tool on. Switched on with trade. Each one reached is a deed of the job, which also saves how far the
//! crew has got.

use glam::DVec3;
use std::collections::{HashMap, HashSet};
use tl_core::{person::ToolHead, AccountId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_jobs::{marks::{next, By, Mark}, Ctx, Goal, JobError, Jobs, Verb};
use tl_ledger::{RecordChange, Storage};

/// Unix seconds at which the clock of a job with a score started, by its id.
pub const KIND_CLOCK: &str = "job_clock";

/// A ship as its pilot's job sees it.
#[derive(Clone, Copy, Debug)]
pub struct Flown {
    pub item: ItemId,
    pub pose: Pose,
    pub vel: Velocity,
    /// No thrust and no lift engines.
    pub quiet: bool,
    /// The hottest part of the hull, kelvin.
    pub skin: f64,
    /// What is felt aboard, in g.
    pub felt: f64,
    /// 1 is whole.
    pub hull: f64,
}

/// Someone who might be at a point.
pub struct Visitor {
    /// The ship they fly.
    pub ship: Option<Flown>,
    /// The ship they are in, whoever flies it, and if nobody does.
    pub rides: Option<Flown>,
    /// The kind of ship they are in on foot, if it is their crew's.
    pub inside: Option<String>,
    pub crouched: bool,
    /// Their eyes and the tool, while it is working.
    pub works: Option<(ToolHead, Pose)>,
    /// Where they stand, unless seated.
    pub feet: Option<Pose>,
    /// Ships of theirs, and of others on the same job, that stand at a port or an outpost, and which.
    pub docked: Vec<(ItemId, &'static str)>,
}

impl Visitor {
    /// Is this head working on that point?
    pub fn holds(&self, mark: &Mark, head: ToolHead, into: impl Fn(&Pose, FrameId) -> Option<Pose>) -> bool {
        let works = self.works.as_ref().filter(|w| w.0 == head);
        let (at, eyes) = match mark.near.aboard() {
            Some(_) => {
                let Some((at, w)) = self.aboard(mark).zip(works) else { return false };
                (Pose { pos: at, ..w.1 }, Some(w.1))
            }
            None => {
                let at = mark.aim();
                (at, works.and_then(|w| into(&w.1, at.frame)))
            }
        };
        eyes.is_some_and(|e| {
            let to = at.pos - e.pos;
            to.length() < mark.radius && (e.rot * DVec3::NEG_Z).dot(to.normalize_or_zero()) > 0.9
        })
    }
    /// A point of the ship they are in, in its axes.
    fn aboard(&self, mark: &Mark) -> Option<DVec3> {
        let (words, seat) = mark.near.aboard()?.find();
        Some(tl_sim::cabin::cabin(self.inside.as_ref()?)?.spot(words, seat) + DVec3::from(mark.at))
    }
    /// On foot and at it.
    fn stands_at(&self, mark: &Mark, into: impl Fn(&Pose, FrameId) -> Option<Pose>) -> bool {
        let Some(feet) = &self.feet else { return false };
        match mark.near.aboard() {
            // From the chest, as the point is at a panel's height.
            Some(_) => self.aboard(mark).is_some_and(|at| (feet.pos + DVec3::Y * 1.2).distance(at) < mark.radius),
            None => {
                let there = mark.pose();
                into(feet, there.frame).is_some_and(|p| p.pos.distance(there.pos) < mark.radius)
            }
        }
    }
    /// At a point that somebody else has to have picked, or that stands for itself.
    pub fn is_at(&self, mark: &Mark, into: impl Fn(&Pose, FrameId) -> Option<Pose>) -> bool {
        match mark.by {
            By::Ship => self.flies_in(mark, into) == Some(true),
            By::Tool(head) => self.holds(mark, head, into),
            _ => self.stands_at(mark, into),
        }
    }
    /// Whether they fly inside it as it asks. `None` outside.
    fn flies_in(&self, mark: &Mark, into: impl Fn(&Pose, FrameId) -> Option<Pose>) -> Option<bool> {
        let s = self.ship.as_ref()?;
        let there = mark.pose();
        let at = into(&s.pose, there.frame)?;
        if !mark.holds(there.rot.inverse() * (at.pos - there.pos)) {
            return None;
        }
        // The frames of stations turn and those of moons do too, so speed is over the ground or hull there.
        let speed = s.vel.linear.length();
        Some(mark.most.is_none_or(|m| speed <= m) && mark.least.is_none_or(|m| speed >= m) && (!mark.quiet || s.quiet) && mark.hot.is_none_or(|k| s.skin <= k))
    }
}

fn read((job, v): (String, Vec<u8>)) -> Option<(u64, u64)> {
    Some((job.parse().ok()?, serde_json::from_slice(&v).ok()?))
}

#[derive(Default)]
pub struct Marks {
    /// Seconds spent at the point in hand, by job, step and point.
    spent: HashMap<(u64, u8, u32), f64>,
    clocks: HashMap<u64, u64>,
    /// Jobs whose ship is up where it is seen.
    high: HashSet<u64>,
    /// Jobs whose ship is too hot where it is.
    hot: HashSet<u64>,
    /// Which side of the next gate the ship was on, by job: the gate, and metres in front of it.
    before: HashMap<u64, (u32, f64)>,
    /// How far those are who are at a point that takes a while, 0 to 1.
    pub doing: Vec<(AccountId, f64)>,
}

/// A point that takes less than this is over before anybody could read how far it is, seconds.
pub const SLOW: f64 = 1.0;
/// How much of a flowing point is counted at once.
const PARTS: u32 = 20;
/// Going past a gate this many times its radius away is missing it. Further off, it is only flying about.
const MISSED: f64 = 8.0;

impl Marks {
    pub fn open<S: Storage>(jobs: &mut Jobs<S>) -> Result<Self, JobError> {
        let saved = jobs.ledger_mut().records(KIND_CLOCK)?;
        let clocks: HashMap<u64, u64> = saved.into_iter().filter_map(read).filter(|(job, _)| jobs.job(*job).is_some()).collect();
        Ok(Self { clocks, ..Self::default() })
    }

    /// Jobs that came with someone from another server.
    pub fn moved_in(&mut self, records: Vec<(String, Vec<u8>)>) {
        self.clocks.extend(records.into_iter().filter_map(read));
    }
    /// A job that went to another server.
    pub fn gone(&mut self, job: u64) {
        self.clocks.remove(&job);
        self.spent.retain(|k, _| k.0 != job);
        self.high.remove(&job);
        self.hot.remove(&job);
        self.before.remove(&job);
    }

    /// Every tick. `into` gives a pose in another frame. Returns the crews who have just lost pay.
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, visitors: &HashMap<AccountId, Visitor>, into: impl Fn(&Pose, FrameId) -> Option<Pose>, now: u64, dt: f64) -> Vec<AccountId> {
        let mut on = HashSet::new();
        let mut due = Vec::new();
        let mut high = HashSet::new();
        let mut hot = HashSet::new();
        let mut before = HashMap::new();
        let mut seen = Vec::new();
        self.doing.clear();
        let content = jobs.content();
        for job in jobs.with_marks() {
            // Nothing happens while nobody of the crew is there.
            if !job.crew.iter().any(|c| visitors.contains_key(&c.who)) {
                continue;
            }
            let def = &content.jobs[&job.def];
            let marks = &content.marks[&job.def];
            let crew = || job.crew.iter().filter_map(|c| Some((c.who, visitors.get(&c.who)?)));
            let reaches = |mark: &Mark, v: &Visitor| match mark.by {
                By::Ship | By::Tool(_) | By::Foot => v.is_at(mark, &into),
                By::Boarding => v.stands_at(mark, &into) && v.docked.iter().any(|d| d.1 == mark.near.station()),
                // The ship the job is flown in, once it is known: another one parked there brings nobody.
                By::Landed => v.docked.iter().any(|d| d.1 == mark.near.station() && job.ship.is_none_or(|s| s == d.0)),
            };
            // The step in hand, or one after it that somebody has gone on to past what is optional.
            let open = || job.open_steps(&def.steps).filter_map(|step| Some((step, next(marks, step, job.count_at(step))?)));
            let there_now = open().find_map(|(step, m)| crew().find(|(_, v)| reaches(m.0, v)).map(|(who, _)| (step, m, who)));
            let Some((stage, (mark, n, of))) = there_now.map(|t| (t.0, t.1)).or_else(|| open().next().filter(|o| o.0 == job.stage)) else { continue };
            let there = mark.pose();
            if let Some(under) = mark.under.filter(|_| n > 0) {
                let up = |v: &Visitor| v.rides.as_ref().and_then(|s| into(&s.pose, there.frame)).is_some_and(|p| mark.near.height(p.pos) > under);
                if let Some(c) = job.crew.iter().find(|c| visitors.get(&c.who).is_some_and(up)) {
                    high.insert(job.id);
                    if !self.high.contains(&job.id) {
                        seen.push((c.who, job.id, Verb::Seen, job.crew.iter().map(|c| c.who).collect::<Vec<_>>()));
                    }
                }
            }
            if let Some(limit) = mark.hot {
                let over = |v: &Visitor| v.ship.is_some_and(|s| s.skin > limit) && v.flies_in(mark, &into).is_some();
                if let Some((who, _)) = crew().find(|c| over(c.1)) {
                    hot.insert(job.id);
                    if !self.hot.contains(&job.id) {
                        seen.push((who, job.id, Verb::Overheat, job.crew.iter().map(|c| c.who).collect::<Vec<_>>()));
                    }
                }
            }
            // A gate has two sides, and going from one to the other outside it is missing it.
            let last = marks.iter().filter(|m| m.step == stage).nth((n as usize).wrapping_sub(1)).filter(|_| n > 0);
            if let Some(from) = last.filter(|_| mark.by == By::Ship && mark.seconds == 0.0 && def.mishaps.iter().any(|m| m.when == Verb::Miss)) {
                let through = (there.pos - from.pose().pos).normalize_or_zero();
                let side = |v: &Visitor| {
                    let off = into(&v.ship?.pose, there.frame)?.pos - there.pos;
                    Some((off.dot(through), off.length()))
                };
                if let Some((who, (ahead, off))) = crew().find_map(|(w, v)| Some((w, side(v)?))) {
                    let was = self.before.get(&job.id).filter(|b| b.0 == n).map_or(f64::NEG_INFINITY, |b| b.1);
                    // Once for each gate: whoever has been past it stays past it.
                    before.insert(job.id, (n, was.max(ahead)));
                    if was.is_finite() && was < 0.0 && ahead >= 0.0 && off > mark.radius && off < mark.radius * MISSED {
                        seen.push((who, job.id, Verb::Miss, job.crew.iter().map(|c| c.who).collect::<Vec<_>>()));
                    }
                }
            }
            let Some((_, _, who)) = there_now else { continue };
            on.insert((job.id, stage, n));
            let spent = self.spent.entry((job.id, stage, n)).or_default();
            *spent += dt;
            // What flows is counted in parts, and the last one is whatever is left of it.
            let part = if mark.flows { mark.counts.div_ceil(PARTS) } else { mark.counts };
            let needs = mark.seconds * f64::from(part) / f64::from(mark.counts);
            let had: u32 = marks.iter().filter(|m| m.step == stage).take(n as usize).map(|m| m.counts).sum();
            if *spent < needs {
                if mark.seconds >= SLOW {
                    let whole = f64::from(job.count_at(stage).saturating_sub(had)) + f64::from(part) * *spent / needs;
                    self.doing.push((who, whole / f64::from(mark.counts)));
                }
                continue;
            }
            let counts = part.min((had + mark.counts).saturating_sub(job.count_at(stage))).max(1);
            on.remove(&(job.id, stage, n));
            let timed = def.score.is_some() && content.twists.get(&job.def).is_none_or(|t| t.timed());
            if let Goal::Do(verb, target, _) = &def.steps[usize::from(stage)].goal {
                let clock = def.score.as_ref().and_then(|s| s.clock);
                let starts = timed && n == 0 && clock.is_none_or(|c| c.0 == stage);
                let stops = timed && n + 1 == of && clock.is_none_or(|c| c.1 == stage);
                due.push((who, job.id, *verb, target.clone(), (starts, stops), counts));
            }
        }
        // Leave a point early and it starts again.
        self.spent.retain(|job, _| on.contains(job));
        self.high = high;
        self.hot = hot;
        self.before = before;
        let mut told = Vec::new();
        for (who, job, verb, crew) in seen {
            let by = jobs.job(job).and_then(|j| jobs.content().jobs[&j.def].mishaps.iter().find(|m| m.when == verb)).map(|m| m.what.clone());
            let Some(by) = by else { continue };
            match jobs.did(Ctx::new(TxId(rand::random()), now), who, Some(job), verb, &by, 1) {
                Ok(_) => told.extend(crew),
                Err(e) => eprintln!("marks: {e}"),
            }
        }
        for (who, job, verb, target, clock, counts) in due {
            if let Err(e) = self.reached(jobs, who, job, (verb, &target), clock, counts, now) {
                eprintln!("marks: {e}");
            }
        }
        told
    }

    #[allow(clippy::too_many_arguments)]
    fn reached<S: Storage>(&mut self, jobs: &mut Jobs<S>, who: AccountId, job: u64, (verb, target): (Verb, &str), (starts, stops): (bool, bool), counts: u32, now: u64) -> Result<(), JobError> {
        let mut ctx = Ctx::new(TxId(rand::random()), now);
        if starts {
            ctx.records.push(RecordChange::put(KIND_CLOCK, job.to_string(), serde_json::to_vec(&now).expect("a number")));
        }
        if stops {
            if let Some(from) = self.clocks.get(&job) {
                jobs.score(Ctx::new(TxId(rand::random()), now), job, now.saturating_sub(*from) as u32)?;
            }
            ctx.records.push(RecordChange::delete(KIND_CLOCK, job.to_string()));
            self.clocks.remove(&job);
        }
        jobs.did(ctx, who, Some(job), verb, target, counts)?;
        if starts {
            self.clocks.insert(job, now);
        }
        Ok(())
    }
}
