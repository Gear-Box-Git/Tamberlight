//! What makes jobs play differently, as `tl_jobs::twists` lists it: choices, some with a hidden right answer,
//! whatever does not travel well, and eyes to stay out of. Switched on with trade.

use crate::marks::Visitor;
use rand::Rng;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashMap};
use tl_core::{msg::GameEvent, AccountId, FrameId, ItemId, Pose, TxId};
use tl_jobs::{marks::Mark, twists::{Choice, Sees, Twist, SURE}, Ctx, Goal, Job, JobError, Jobs, Verb};
use tl_ledger::{RecordChange, Storage};

/// What was picked and what is right, by the job's id.
pub const KIND_TWIST: &str = "job_twist";
/// Care is saved each time it has changed by this much.
const SAVED_EVERY: f64 = 5.0;
/// Somebody seen has to get this many times further away than they are seen from before they can be seen again.
const LOST_SIGHT: f64 = 1.3;

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
struct Made {
    /// The right option of each choice that has one, by its step.
    #[serde(default)]
    right: BTreeMap<u8, usize>,
    #[serde(default)]
    wrong: Vec<(u8, usize)>,
    #[serde(default)]
    picked: BTreeMap<u8, usize>,
}

struct Cared {
    left: f64,
    /// How whole the ship was that they were in, and which that was.
    hull: Option<(ItemId, f64)>,
    stage: u8,
}

#[derive(Default)]
pub struct Twists {
    made: HashMap<u64, Made>,
    /// The option somebody is busy with, and for how long.
    held: HashMap<u64, (usize, f64)>,
    cared: HashMap<u64, Cared>,
    /// Seconds in the reach of an eye, by job and eye. `SURE` or more means seen and not yet lost sight of.
    eyed: HashMap<(u64, usize), f64>,
    /// As in `Marks`.
    pub doing: Vec<(AccountId, f64)>,
}

fn read((job, v): (String, Vec<u8>)) -> Option<(u64, Made)> {
    Some((job.parse().ok()?, serde_json::from_slice(&v).ok()?))
}
fn record(job: u64, m: &Made) -> RecordChange {
    RecordChange::put(KIND_TWIST, job.to_string(), serde_json::to_vec(m).expect("numbers"))
}
fn ctx(now: u64) -> Ctx {
    Ctx::new(TxId(rand::random()), now)
}
fn crew(job: &Job) -> Vec<AccountId> {
    job.crew.iter().map(|c| c.who).collect()
}

/// What happened in a tick, to be written down once nothing is being read.
enum Did {
    Picked { who: AccountId, job: u64, step: u8, pick: usize },
    Scored { job: u64, left: u32 },
    Zero { who: AccountId, job: u64, verb: Verb, what: String },
    Seen { who: AccountId, job: u64, what: String },
}

impl Twists {
    pub fn open<S: Storage>(jobs: &mut Jobs<S>) -> Result<Self, JobError> {
        let saved = jobs.ledger_mut().records(KIND_TWIST)?;
        let made = saved.into_iter().filter_map(read).filter(|(job, _)| jobs.job(*job).is_some()).collect();
        Ok(Self { made, ..Self::default() })
    }

    /// Jobs that came with someone from another server.
    pub fn moved_in(&mut self, records: Vec<(String, Vec<u8>)>) {
        self.made.extend(records.into_iter().filter_map(read));
    }
    /// One that went to another server.
    pub fn gone(&mut self, job: u64) {
        self.made.remove(&job);
        self.held.remove(&job);
        self.cared.remove(&job);
        self.eyed.retain(|k, _| k.0 != job);
    }

    /// Every tick, before any point can be reached. `seconds` is how long the world has been there. Returns the
    /// crews whose notes have changed.
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, visitors: &HashMap<AccountId, Visitor>, into: impl Fn(&Pose, FrameId) -> Option<Pose>, seconds: f64, now: u64, dt: f64) -> Result<Vec<AccountId>, JobError> {
        let hidden = |t: &Twist| t.choices.iter().any(Choice::hidden);
        let new: Vec<_> = jobs.with_twists().filter(|j| !self.made.contains_key(&j.id)).filter_map(|j| Some((j.id, jobs.content().twists.get(&j.def).filter(|t| hidden(t))?))).collect();
        let new: Vec<_> = new.into_iter().map(|(id, t)| {
            let right = t.choices.iter().filter(|c| c.hidden()).map(|c| (c.step, rand::rng().random_range(0..c.options.len()))).collect();
            (id, Made { right, ..Made::default() })
        }).collect();
        for (job, made) in new {
            jobs.ledger_mut().commit(tl_ledger::Batch { tx: TxId(rand::random()), entries: Vec::new(), records: vec![record(job, &made)] })?;
            self.made.insert(job, made);
        }

        self.doing.clear();
        let mut did = Vec::new();
        let mut told = Vec::new();
        let mut held = HashMap::new();
        let mut eyed = HashMap::new();
        for job in jobs.with_twists() {
            // Time stands still while nobody of the crew is there.
            if !job.crew.iter().any(|c| visitors.contains_key(&c.who)) {
                continue;
            }
            let t = &jobs.content().twists[&job.def];
            let here = || job.crew.iter().filter_map(|c| Some((c.who, visitors.get(&c.who)?)));
            let steps = &jobs.content().jobs[&job.def].steps;
            let now_open: Vec<u8> = job.open_steps(steps).collect();
            let wrong = self.made.get(&job.id).map_or(&[][..], |m| &m.wrong);
            let on = t.choices.iter().filter(|c| now_open.contains(&c.step)).find_map(|c| {
                let open = (0..c.options.len()).filter(|i| !wrong.contains(&(c.step, *i)));
                let at = open.filter_map(|i| Some((i, c.mark(i)?))).find_map(|(i, m)| here().find(|(_, v)| v.is_at(&m, &into)).map(|(who, _)| (who, i)))?;
                Some((c, at))
            });
            {
                if let Some((c, (who, i))) = on {
                    let spent = self.held.get(&job.id).filter(|h| h.0 == i).map_or(0.0, |h| h.1) + dt;
                    if spent >= c.seconds {
                        did.push(Did::Picked { who, job: job.id, step: c.step, pick: i });
                    } else {
                        held.insert(job.id, (i, spent));
                        if c.seconds >= crate::marks::SLOW {
                            self.doing.push((who, spent / c.seconds));
                        }
                    }
                }
            }
            if let Some(care) = t.care.as_ref().filter(|c| c.on(job.stage)) {
                let c = self.cared.entry(job.id).or_insert_with(|| Cared { left: job.score.map_or(100.0, f64::from), hull: None, stage: job.stage });
                let before = c.left;
                if job.stage != c.stage {
                    c.left += care.gains.iter().filter(|g| (c.stage..job.stage).contains(&g.0) && job.count_at(g.0) > 0).map(|g| g.1).sum::<f64>();
                    c.stage = job.stage;
                }
                if let Some((who, _)) = here().next() {
                    // The ship the job is flown in, if somebody is in it, or else any that one of them is in.
                    let rides = || here().filter_map(|(_, v)| v.rides);
                    let flown = rides().find(|s| Some(s.item) == job.ship).or_else(|| rides().next());
                    let hurt = flown.map_or(0.0, |s| c.hull.filter(|h| h.0 == s.item).map_or(0.0, |h| (h.1 - s.hull).max(0.0)));
                    c.hull = flown.map(|s| (s.item, s.hull)).or(c.hull);
                    c.left -= care.harm(job.stage, flown.map_or(0.0, |s| s.felt), hurt, dt);
                    c.left = c.left.clamp(0.0, 100.0);
                    if let Some((verb, what)) = care.zero.as_ref().filter(|_| c.left <= 0.0 && before > 0.0) {
                        did.push(Did::Zero { who, job: job.id, verb: *verb, what: what.clone() });
                    }
                }
                let saved = job.score.map_or(-SAVED_EVERY, f64::from);
                if (c.left - saved).abs() >= SAVED_EVERY || (c.left <= 0.0) != (saved <= 0.0) {
                    did.push(Did::Scored { job: job.id, left: c.left.round() as u32 });
                    told.extend(crew(job));
                }
            }
            if let Some(w) = t.watch.as_ref().filter(|w| w.on(job.stage)) {
                for (i, eye) in w.eyes.iter().enumerate() {
                    let (at, _) = eye.at(seconds);
                    // How near somebody is, and how near they may come.
                    let near = |v: &Visitor| {
                        let (pose, quiet) = match eye.sees {
                            Sees::Ships => v.rides.map(|s| (s.pose, s.quiet))?,
                            Sees::People => v.feet.map(|f| (f, v.crouched))?,
                        };
                        Some((into(&pose, at.frame)?.pos.distance(at.pos), if quiet { eye.quiet } else { eye.reach }))
                    };
                    let spent = self.eyed.get(&(job.id, i)).copied().unwrap_or(0.0);
                    let close = here().filter_map(|(who, v)| Some((who, near(v)?))).min_by(|a, b| (a.1.0 / a.1.1.max(0.01)).total_cmp(&(b.1.0 / b.1.1.max(0.01))));
                    let Some((who, (far, reach))) = close else { continue };
                    let now_spent = if spent >= SURE {
                        if far > eye.reach * LOST_SIGHT { 0.0 } else { spent }
                    } else if far < reach {
                        spent + dt
                    } else {
                        (spent - dt).max(0.0)
                    };
                    if spent < SURE && now_spent >= SURE {
                        did.push(Did::Seen { who, job: job.id, what: w.what.clone() });
                        told.extend(crew(job));
                    }
                    if now_spent > 0.0 {
                        eyed.insert((job.id, i), now_spent);
                    }
                }
            }
        }
        self.held = held;
        self.eyed = eyed;
        for d in did {
            let (Did::Picked { job, .. } | Did::Scored { job, .. } | Did::Zero { job, .. } | Did::Seen { job, .. }) = &d;
            // Something else in this very tick may have ended it.
            if jobs.job(*job).is_none() {
                continue;
            }
            let done = match d {
                Did::Picked { who, job, step, pick } => self.picked(jobs, who, job, step, pick, now).map(|crew| told.extend(crew)),
                Did::Scored { job, left } => jobs.score(ctx(now), job, left).map(drop),
                Did::Zero { who, job, verb, what } => jobs.did(ctx(now), who, Some(job), verb, &what, 1).map(drop),
                Did::Seen { who, job, what } => jobs.did(ctx(now), who, Some(job), Verb::Seen, &what, 1).map(drop),
            };
            // One job that cannot go on must not hold up the others.
            if let Err(e) = done {
                eprintln!("twists: {e}");
            }
        }
        self.cared.retain(|job, _| jobs.job(*job).is_some());
        let over: Vec<u64> = self.made.keys().filter(|j| jobs.job(**j).is_none()).copied().collect();
        if !over.is_empty() {
            let records = over.iter().map(|j| RecordChange::delete(KIND_TWIST, j.to_string())).collect();
            jobs.ledger_mut().commit(tl_ledger::Batch { tx: TxId(rand::random()), entries: Vec::new(), records })?;
            over.iter().for_each(|j| self.gone(*j));
        }
        Ok(told)
    }

    fn picked<S: Storage>(&mut self, jobs: &mut Jobs<S>, who: AccountId, id: u64, step: u8, pick: usize, now: u64) -> Result<Vec<AccountId>, JobError> {
        let Some(job) = jobs.job(id) else { return Ok(Vec::new()) };
        let crew = crew(job);
        let content = jobs.content();
        let Some(c) = content.twists.get(&job.def).and_then(|t| t.choices.iter().find(|c| c.step == step)) else { return Ok(Vec::new()) };
        let Goal::Do(verb, target, _) = content.jobs[&job.def].steps[usize::from(step)].goal.clone() else { return Ok(Vec::new()) };
        let (c, option) = (c.clone(), c.options[pick].clone());
        let mut made = self.made.get(&id).cloned().unwrap_or_default();
        let mut with = ctx(now);
        if c.hidden() && made.right.get(&step) != Some(&pick) {
            made.wrong.push((step, pick));
            with.records.push(record(id, &made));
            let (verb, what) = c.wrong.expect("checked when read");
            jobs.did(with, who, Some(id), verb, &what, 1)?;
        } else {
            made.picked.insert(step, pick);
            if let Some(score) = option.score {
                jobs.score(ctx(now), id, score)?;
            }
            if !option.thanks.is_empty() {
                jobs.thank(ctx(now), id, &option.thanks)?;
            }
            with.records.push(record(id, &made));
            jobs.did(with, who, Some(id), verb, &target, 1)?;
        }
        self.made.insert(id, made);
        Ok(crew)
    }

    /// Everything a crew has read, seen and picked so far, in the order of the steps.
    fn notes(&self, t: Option<&Twist>, marks: &[Mark], job: &Job) -> Vec<String> {
        let none = Made::default();
        let made = self.made.get(&job.id).unwrap_or(&none);
        let mut notes = Vec::new();
        for step in 0..=job.stage {
            let of: Vec<&Mark> = marks.iter().filter(|m| m.step == step).collect();
            let mut had = job.progress.get(&step).copied().unwrap_or(0);
            let done = of.iter().take_while(|m| { let yes = had >= m.counts; had = had.saturating_sub(m.counts); yes }).count();
            notes.extend(of[..done].iter().filter_map(|m| m.tells.clone()));
            for c in t.into_iter().flat_map(|t| &t.choices) {
                if c.hidden() && c.clue_step == step {
                    if let Some(right) = made.right.get(&c.step) {
                        notes.extend((0..done).filter_map(|i| c.clue(i, *right)));
                    }
                }
                if c.step == step {
                    notes.extend(made.wrong.iter().filter(|w| w.0 == step).filter_map(|w| c.options.get(w.1)).map(|o| format!("It was not this one: {}.", o.name)));
                    notes.extend(made.picked.get(&step).and_then(|i| c.options.get(*i)?.tells.clone()));
                }
            }
        }
        if let Some(care) = t.and_then(|t| t.care.as_ref()).filter(|c| c.on(job.stage)) {
            let left = self.cared.get(&job.id).map_or_else(|| job.score.map_or(100.0, f64::from), |c| c.left);
            notes.push(format!("{}: {:.0} of 100.", care.what, left));
        }
        notes
    }

    /// Adds what they know to their job cards.
    pub fn add_notes<S: Storage>(&self, jobs: &Jobs<S>, screen: &mut GameEvent) {
        let GameEvent::Jobs { active, .. } = screen else { return };
        for card in active {
            let Some(job) = jobs.job(card.id) else { continue };
            let c = jobs.content();
            let marks = c.marks.get(&job.def).map_or(&[][..], Vec::as_slice);
            card.notes.splice(0..0, self.notes(c.twists.get(&job.def), marks, job));
        }
    }

    /// For tests: the right answer of the choice at a step.
    pub fn right(&self, job: u64, step: u8) -> Option<usize> {
        self.made.get(&job)?.right.get(&step).copied()
    }
    /// For tests: how whoever is looked after is, out of 100.
    pub fn care(&self, job: u64) -> Option<f64> {
        self.cared.get(&job).map(|c| c.left)
    }
}
