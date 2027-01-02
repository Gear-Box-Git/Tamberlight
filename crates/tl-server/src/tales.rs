//! The stories in the running game. Switched on with `--preview stories`; without it this does not exist.
//!
//! The rules and words are in `tl-residents`, and where everything happens is in `data/stories/stage`.
//! Each player has their own way through each story: this watches where they are and what they do, and
//! saves how far they have come together with any money that moves.

use crate::work::{Around, Work};
use glam::DVec3;
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, HashMap},
    path::Path,
};
use tl_core::{
    msg::Refusal,
    person::ToolHead,
    story::{Said, StoryAsk, StoryCard, StoryNews},
    AccountId, EntityId, FrameId, ItemId, Pose, Tick, TxId, Velocity, TICK_HZ,
};
use tl_jobs::{Ctx, JobError, Jobs, Purse};
use tl_ledger::{derive_id, Batch, Outcome, RecordChange, Storage};
use tl_residents::{
    stage::{Act, Spot, Stage, Stages, TALK},
    story::{ChoiceError, Money, Notice, Verb, PLAYER},
    Library, Memories, Story, StoryRun, STORY_GOOD,
};
use tl_world::World;

pub const KIND_STORY: &str = "story";
const DAY: u64 = 86_400;
/// Party members this near share what one of them does, metres.
const TOGETHER: f64 = 60.0;
/// Crates appear once their owner is this near to where they wait, metres.
const FETCH: f64 = 60.0;
/// Seconds before crates that were lost are put out again.
const AGAIN: u64 = 30;
/// A crate this far from its owner and from where it belongs is lost once they are back for another, metres.
const LOST: f64 = 1000.0;
/// How high somebody's eyes are, metres.
const EYES: f64 = 1.6;
/// The test mode puts a ship this far short of a gate, metres.
const SHORT: f64 = 60.0;
/// Things found that are kept for each story.
const MOST_NOTES: usize = 24;

/// Where one connected player is and what they are doing.
pub struct Visitor {
    pub who: AccountId,
    /// Their feet, measured from outside any ship.
    pub feet: Pose,
    pub aboard: Option<EntityId>,
    /// The ship they fly.
    pub flies: Option<Pose>,
    /// Their eyes and the tool, while it is working.
    pub works: Option<(ToolHead, Pose)>,
    /// Everyone in their party.
    pub crew: Vec<AccountId>,
}

/// Where a story goes on.
pub enum Next {
    /// On foot, near enough to `at`. A person is met from the front.
    Walk { at: Pose, within: f64, person: bool },
    /// At the controls there, looking that way.
    Fly(Pose, DVec3),
    Board,
}

/// One player's stories, as saved.
#[derive(Clone, Default, Serialize, Deserialize)]
#[serde(default)]
struct Tale {
    following: Option<String>,
    runs: BTreeMap<String, StoryRun>,
    notes: BTreeMap<String, Vec<String>>,
    /// Holds this player only.
    memories: Memories,
    /// When a race against the clock is lost. Not worth saving: the race starts again.
    #[serde(skip)]
    clock: Option<Tick>,
}

pub struct Tales {
    pub library: Library,
    pub stages: Stages,
    players: BTreeMap<AccountId, Tale>,
    /// Seconds spent at the task in hand.
    spent: HashMap<AccountId, f64>,
    /// As in `Marks`.
    pub doing: Vec<(AccountId, f64)>,
    /// When crates were last put out, in Unix seconds.
    fetched: HashMap<AccountId, u64>,
    /// The crates of the story each player was last told are theirs.
    known: HashMap<AccountId, Vec<EntityId>>,
    /// Those whose last greeting is not saved yet.
    greeted: Vec<AccountId>,
    out: Vec<(AccountId, StoryNews)>,
}

fn refused(r: Refusal) -> JobError {
    JobError::Refused(r)
}

fn into(world: &World, tick: Tick, pose: &Pose, frame: FrameId) -> Option<Pose> {
    world.change_frame(pose, &Velocity::default(), frame, tick).map(|(p, _)| p)
}

/// Metres from a pose outside any ship to a spot.
fn away(world: &World, tick: Tick, from: &Pose, spot: &Spot) -> f64 {
    let Some(at) = spot.pose(world, from, tick) else { return f64::INFINITY };
    into(world, tick, from, at.frame).map_or(f64::INFINITY, |p| p.pos.distance(at.pos))
}

/// Metres from the nearest part of a standing person to a spot, so that a board at eye height is no
/// further than a box on the floor.
fn reach(world: &World, tick: Tick, feet: &Pose, spot: &Spot) -> f64 {
    let Some(at) = spot.pose(world, feet, tick) else { return f64::INFINITY };
    let Some(feet) = into(world, tick, feet, at.frame) else { return f64::INFINITY };
    let to = at.pos - feet.pos;
    (to - feet.up() * to.dot(feet.up()).clamp(0.0, EYES)).length()
}

fn read(library: &Library, stages: &Stages, key: &str, bytes: &[u8]) -> Result<(AccountId, Tale), String> {
    let who = u128::from_str_radix(key, 16).map_err(|e| format!("story of {key}: {e}"))?;
    let mut tale: Tale = serde_json::from_slice(bytes).map_err(|e| format!("story of {key}: {e}"))?;
    // A story that has changed under someone starts again. What they did and were paid stays.
    tale.runs.retain(|id, run| library.stories.get(id).is_some_and(|s| run.ended.is_some() || s.beat(&run.beat).is_some()));
    for (id, run) in tale.runs.iter_mut().filter(|(_, run)| run.ended.is_none()) {
        mend(&library.stories[id], stages.of(id, &run.beat), run);
    }
    tale.following = tale.following.filter(|f| tale.runs.contains_key(f));
    Ok((AccountId(who), tale))
}

#[allow(clippy::too_many_arguments)]
impl Tales {
    pub fn open<S: Storage>(jobs: &mut Jobs<S>, data: &Path, world: &World) -> Result<Self, String> {
        let library = Library::load(data).map_err(|e| e.to_string())?;
        let stages = Stages::load(data, &library).map_err(|e| e.to_string())?;
        let missing = stages.missing(world);
        if !missing.is_empty() {
            return Err(format!("stories need places that are switched off:\n{}", missing.join("\n")));
        }
        let mut players = BTreeMap::new();
        for (key, bytes) in jobs.ledger_mut().records(KIND_STORY).map_err(|e| e.to_string())? {
            let (who, tale) = read(&library, &stages, &key, &bytes)?;
            players.insert(who, tale);
        }
        Ok(Self { library, stages, players, spent: HashMap::new(), doing: Vec::new(), fetched: HashMap::new(), known: HashMap::new(), greeted: Vec::new(), out: Vec::new() })
    }

    /// They have left for another server, and their stories go on there.
    pub fn moved_away(&mut self, who: AccountId) {
        self.left(who);
        self.players.remove(&who);
        self.fetched.remove(&who);
        self.known.remove(&who);
        self.greeted.retain(|w| *w != who);
    }
    pub fn moved_in(&mut self, key: &str, bytes: &[u8]) -> Result<(), String> {
        let (who, tale) = read(&self.library, &self.stages, key, bytes)?;
        self.players.insert(who, tale);
        Ok(())
    }

    pub fn take_out(&mut self) -> Vec<(AccountId, StoryNews)> {
        std::mem::take(&mut self.out)
    }

    /// Whether this request adds to the save.
    pub fn saves(ask: &StoryAsk) -> bool {
        !matches!(ask, StoryAsk::Talk { .. })
    }

    /// The story this player follows, their run and the stage of the beat they are on.
    fn now(&self, who: AccountId) -> Option<(&Story, &StoryRun, &Stage)> {
        let tale = self.players.get(&who)?;
        let id = tale.following.as_ref()?;
        let (story, run) = (self.library.stories.get(id)?, tale.runs.get(id)?);
        let beat = run.beat(story)?;
        Some((story, run, self.stages.of(id, &beat.id)?))
    }

    fn cast(&self, who: AccountId) -> Vec<(&str, &Spot)> {
        self.stages.cast(self.now(who).map(|(_, run, stage)| (stage, run.step))).into_iter().map(|(who, spot, _)| (who, spot)).collect()
    }

    /// Somebody's place in front of this player, if they are there at all.
    fn beside(&self, world: &World, tick: Tick, v: &Visitor, whom: &str) -> bool {
        let there = self.cast(v.who).into_iter().find(|(w, _)| *w == whom);
        // They may be on their way from work to where they spend the evening, so both will do. The player is
        // shown where they are.
        let usual = self.stages.looks.get(whom).filter(|l| there.is_some_and(|(_, spot)| l.home.as_ref() == Some(spot)));
        let spots = there.map(|(_, spot)| spot).into_iter().chain(usual.and_then(|l| l.evening.as_ref()));
        v.aboard.is_none() && spots.into_iter().any(|spot| away(world, tick, &v.feet, spot) < TALK)
    }

    /// Also after a short loss of the connection, so a race goes on.
    pub fn joined(&mut self, who: AccountId) {
        self.players.entry(who).or_default();
        self.known.remove(&who);
        self.tell(who);
    }

    pub fn left(&mut self, who: AccountId) {
        self.spent.remove(&who);
    }

    /// Greetings heard since the last save.
    pub fn records(&mut self) -> Vec<RecordChange> {
        let who = std::mem::take(&mut self.greeted);
        who.into_iter().filter_map(|w| Some(record(w, self.players.get(&w)?))).collect()
    }

    fn tell(&mut self, who: AccountId) {
        let Some(tale) = self.players.get(&who) else { return };
        let stories = tale.runs.iter().map(|(id, run)| StoryCard {
            story: id.clone(),
            beat: run.beat.clone(),
            step: run.step,
            brought: run.brought,
            asking: run.asking,
            ended: run.ended.clone(),
            notes: tale.notes.get(id).cloned().unwrap_or_default(),
        });
        let news = StoryNews::Journal { following: tale.following.clone(), stories: stories.collect(), clock: tale.clock };
        self.out.push((who, news));
    }

    // Requests

    pub fn ask<S: Storage>(&mut self, jobs: &mut Jobs<S>, world: &World, tick: Tick, ctx: Ctx, v: &Visitor, all: &[Visitor], ask: StoryAsk) -> Result<(), JobError> {
        self.players.entry(v.who).or_default();
        match ask {
            StoryAsk::Talk { who } => self.talk(jobs, world, tick, ctx.now, v, &who),
            StoryAsk::Choose { option } => self.choose(jobs, ctx.now, v.who, &option),
            StoryAsk::Follow { story } => self.follow(jobs, world, tick, ctx.now, v, &story),
            StoryAsk::Look => {
                let task = self.task(v.who).filter(|t| t.act == Act::Look).ok_or(refused(Refusal::Invalid))?;
                if v.aboard.is_some() || reach(world, tick, &v.feet, &task.spot) > task.radius {
                    return Err(refused(Refusal::TooFar));
                }
                self.done_by_all(jobs, world, ctx.now, tick, v, all)
            }
        }
    }

    fn talk<S: Storage>(&mut self, jobs: &mut Jobs<S>, world: &World, tick: Tick, now: u64, v: &Visitor, whom: &str) -> Result<(), JobError> {
        if !self.beside(world, tick, v, whom) {
            return Err(refused(Refusal::TooFar));
        }
        if let Some((story, run, stage)) = self.now(v.who) {
            let goal = &run.beat(story).expect("checked by `now`").goal;
            let theirs = goal.0 == Verb::Talk && goal.1 == whom && run.step as usize >= stage.tasks.len();
            if theirs && run.asking {
                // Said again, for someone who walked off or came back later.
                let beat = run.beat(story).expect("checked by `now`");
                let heard = |s: &&tl_residents::story::Speech| s.only_if.as_ref().is_none_or(|f| run.facts.contains(f));
                let last = if beat.done.is_empty() { &beat.say } else { &beat.done };
                let lines = last.iter().filter(heard).flat_map(|s| &s.lines).map(said).collect();
                self.out.push((v.who, StoryNews::Talk { who: whom.into(), lines, offer: None }));
                return Ok(());
            }
            if theirs {
                let goal = goal.clone();
                return self.change(jobs, now, v.who, Some(whom), |story, run| Ok(run.did(story, goal.0, &goal.1, goal.2)));
            }
        }
        // Whoever has a part in this chapter waits with their own story, or it would take the place of this one.
        let busy = self.now(v.who).is_some_and(|(_, _, stage)| stage.people.iter().any(|p| p.who == whom));
        let tale = self.players.get_mut(&v.who).ok_or(refused(Refusal::Gone))?;
        let theirs = self.library.stories.values().filter(|s| s.beat(&s.start).is_some_and(|b| b.goal.1 == whom) && self.stages.beats.contains_key(&s.id));
        let open = theirs.filter(|s| tale.following.as_ref() != Some(&s.id) && tale.runs.get(&s.id).is_none_or(|r| r.ended.is_none()));
        let offer = open.map(|s| s.id.clone()).next().filter(|_| !busy);
        let person = self.library.characters.get(whom).ok_or(refused(Refusal::Gone))?;
        let line = tale.memories.greeting(v.who.0, person, day(now));
        self.greeted.retain(|w| *w != v.who);
        self.greeted.push(v.who);
        self.out.push((v.who, StoryNews::Talk { who: whom.into(), lines: vec![said(line)], offer }));
        Ok(())
    }

    fn choose<S: Storage>(&mut self, jobs: &mut Jobs<S>, now: u64, who: AccountId, option: &str) -> Result<(), JobError> {
        let balance = jobs.ledger().credits(who);
        self.change(jobs, now, who, None, |story, run| {
            run.choose(story, option, balance).map_err(|e| match e {
                ChoiceError::CannotAfford => Refusal::NotEnoughMoney,
                ChoiceError::NothingAsked | ChoiceError::NoSuchOption | ChoiceError::OutOfDate => Refusal::Invalid,
            })
        })
    }

    fn follow<S: Storage>(&mut self, jobs: &mut Jobs<S>, world: &World, tick: Tick, now: u64, v: &Visitor, id: &str) -> Result<(), JobError> {
        let story = self.library.stories.get(id).filter(|_| self.stages.beats.contains_key(id)).ok_or(refused(Refusal::Invalid))?;
        let tale = self.players.get(&v.who).ok_or(refused(Refusal::Gone))?;
        if tale.following.as_deref() == Some(id) {
            return Ok(());
        }
        let first = story.beat(&story.start).map(|b| b.goal.1.clone()).unwrap_or_default();
        let mut tale = tale.clone();
        match tale.runs.get(id) {
            Some(run) if run.ended.is_some() => return Err(refused(Refusal::NotAllowed)),
            Some(_) => {}
            None if !self.beside(world, tick, v, &first) => return Err(refused(Refusal::TooFar)),
            None => drop(tale.runs.insert(id.into(), StoryRun::start(story).0)),
        }
        tale.following = Some(id.into());
        tale.clock = None;
        self.put(jobs, now, v.who, tale, Vec::new())?;
        self.start_over(v.who);
        self.tell(v.who);
        // Whoever offered it goes straight on.
        if self.beside(world, tick, v, &first) && self.now(v.who).is_some_and(|(s, r, _)| r.beat == s.start) {
            return self.talk(jobs, world, tick, now, v, &first);
        }
        Ok(())
    }

    /// Puts someone at the start of a chapter, or of the whole story, whatever they had done in it. For
    /// tests and the test mode. Money that moved before does not move again. Says where to stand.
    pub fn play<S: Storage>(&mut self, jobs: &mut Jobs<S>, world: &World, tick: Tick, now: u64, who: AccountId, from: &Pose, story: &str, chapter: &str) -> Result<Pose, JobError> {
        let s = self.library.stories.get(story).filter(|_| self.stages.beats.contains_key(story)).ok_or(refused(Refusal::Invalid))?;
        let run = StoryRun::at_chapter(s, if chapter.is_empty() { &s.start } else { chapter }).ok_or(refused(Refusal::Invalid))?;
        let spot = self.stages.of(story, &run.beat).and_then(|stage| stage.spot.pose(world, from, tick)).ok_or(refused(Refusal::Gone))?;
        let mut tale = self.players.get(&who).cloned().unwrap_or_default();
        tale.runs.insert(story.into(), run);
        tale.notes.remove(story);
        tale.following = Some(story.into());
        tale.clock = None;
        self.put(jobs, now, who, tale, Vec::new())?;
        self.start_over(who);
        self.tell(who);
        Ok(spot)
    }

    /// Time spent and crates put out belong to the story followed until now.
    fn start_over(&mut self, who: AccountId) {
        self.spent.remove(&who);
        self.fetched.remove(&who);
    }

    /// Where the next thing in the story in hand is, for the test mode. `full` if they carry a crate.
    pub fn next(&self, work: &Work, world: &World, tick: Tick, who: AccountId, from: &Pose, full: bool) -> Option<Next> {
        let (story, run, stage) = self.now(who)?;
        let Some(task) = stage.tasks.get(run.step as usize).filter(|_| !run.asking) else {
            let whom = &run.beat(story)?.goal.1;
            let there = self.cast(who).into_iter().find(|(w, _)| w == whom).map(|(_, spot)| spot);
            return Some(Next::Walk { at: there.unwrap_or(&stage.spot).pose(world, from, tick)?, within: TALK, person: there.is_some() });
        };
        match &task.act {
            Act::Aboard => Some(Next::Board),
            Act::Fly => {
                let gate = |i: usize| stage.tasks.get(i).filter(|t| t.act == Act::Fly)?.spot.pose(world, from, tick);
                let (i, at) = (run.step as usize, gate(run.step as usize)?);
                // Just short of it, coming from the gate before, or ready to go on to the next.
                let way = i.checked_sub(1).and_then(gate).map(|p| at.pos - p.pos).or_else(|| Some(gate(i + 1)?.pos - at.pos)).unwrap_or(at.forward()).normalize_or(at.forward());
                let short = if task.seconds > 0.0 { 0.0 } else { task.radius + SHORT };
                Some(Next::Fly(Pose { pos: at.pos - way * short, ..at }, way))
            }
            Act::Bring { from: store, .. } if !full => {
                let store = store.pose(world, from, tick)?;
                // Beside a crate that waits there, once they are out.
                let out = work.crates().filter(|(id, c)| self.known.get(&who).is_some_and(|k| k.contains(id)) && c.held.is_none() && c.pose.frame == store.frame);
                let near = out.map(|(_, c)| c.pose).filter(|p| p.pos.distance(store.pos) < LOST).min_by(|a, b| a.pos.distance(store.pos).total_cmp(&b.pos.distance(store.pos)));
                Some(Next::Walk { at: near.unwrap_or(store), within: 3.0, person: false })
            }
            _ => Some(Next::Walk { at: task.spot.pose(world, from, tick)?, within: task.radius, person: false }),
        }
    }

    // What happens in the world

    fn task(&self, who: AccountId) -> Option<&tl_residents::stage::Task> {
        let (_, run, stage) = self.now(who).filter(|(_, run, _)| !run.asking)?;
        stage.tasks.get(run.step as usize)
    }

    /// Where everyone is and what they do, `dt` seconds after the last time.
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, world: &World, tick: Tick, now: u64, dt: f64, visitors: &[Visitor]) {
        self.doing.clear();
        for v in visitors {
            if let Err(e) = self.visit(jobs, world, tick, now, dt, v, visitors) {
                eprintln!("stories: {e}");
            }
        }
    }

    fn visit<S: Storage>(&mut self, jobs: &mut Jobs<S>, world: &World, tick: Tick, now: u64, dt: f64, v: &Visitor, all: &[Visitor]) -> Result<(), JobError> {
        let Some((_, run, stage)) = self.now(v.who) else { return Ok(()) };
        if run.asking {
            return Ok(());
        }
        let on = v.flies.as_ref().unwrap_or(&v.feet);
        let hears = || stage.radio || away(world, tick, on, &stage.spot) < stage.earshot();
        // Someone you walk up to says it to your face instead.
        let waits = stage.tasks.is_empty();
        if !run.heard && !waits && hears() {
            return self.change(jobs, now, v.who, None, |story, run| Ok(run.arrive(story)));
        }
        let clock = self.players[&v.who].clock;
        if stage.clock.is_some() && run.step > 0 && clock.is_none_or(|end| tick >= end) {
            return self.again(jobs, now, v.who);
        }
        let Some(task) = stage.tasks.get(run.step as usize) else { return Ok(()) };
        let near = |p: &Pose| away(world, tick, p, &task.spot) < task.radius;
        let reached = match task.act {
            Act::Fly => v.flies.as_ref().is_some_and(near),
            Act::Go => near(on),
            Act::Aboard => v.aboard.is_some(),
            Act::Tool(head) => v.works.as_ref().filter(|(t, _)| *t == head).is_some_and(|(_, eyes)| near(eyes) && faces(world, tick, eyes, &task.spot)),
            Act::Look | Act::Bring { .. } => false,
        };
        if !reached {
            self.spent.remove(&v.who);
            return Ok(());
        }
        let seconds = task.seconds;
        let spent = self.spent.entry(v.who).or_default();
        *spent += dt;
        if *spent < seconds {
            if seconds >= crate::marks::SLOW {
                self.doing.push((v.who, *spent / seconds));
            }
            return Ok(());
        }
        self.done_by_all(jobs, world, now, tick, v, all)
    }

    /// Friends who are here for the same thing.
    fn with(&self, world: &World, tick: Tick, v: &Visitor, all: &[Visitor]) -> Vec<AccountId> {
        let here = |w: &&Visitor| w.who != v.who && v.crew.contains(&w.who) && into(world, tick, &w.feet, v.feet.frame).is_some_and(|p| p.pos.distance(v.feet.pos) < TOGETHER);
        let same = |w: &&Visitor| self.now(w.who).zip(self.now(v.who)).is_some_and(|(a, b)| a.1.story == b.1.story && a.1.beat == b.1.beat && a.1.step == b.1.step && !a.1.asking);
        all.iter().filter(here).filter(same).map(|w| w.who).collect()
    }

    /// The task in hand is done, for friends who are here too.
    fn done_by_all<S: Storage>(&mut self, jobs: &mut Jobs<S>, world: &World, now: u64, tick: Tick, v: &Visitor, all: &[Visitor]) -> Result<(), JobError> {
        for who in self.with(world, tick, v, all).into_iter().chain([v.who]) {
            self.done(jobs, now, tick, who)?;
        }
        Ok(())
    }

    /// The task in hand is done.
    fn done<S: Storage>(&mut self, jobs: &mut Jobs<S>, now: u64, tick: Tick, who: AccountId) -> Result<(), JobError> {
        self.spent.remove(&who);
        let Some((story, run, stage)) = self.now(who) else { return Ok(()) };
        let (id, goal) = (story.id.clone(), run.beat(story).expect("checked by `now`").goal.clone());
        let (step, last) = (run.step, stage.tasks.len() as u32);
        let (found, limit) = (stage.tasks[step as usize].found.clone(), stage.clock);
        self.change_with(jobs, now, who, None, |story, tale| {
            let run = tale.runs.get_mut(&id).expect("checked by `now`");
            let mut out = run.arrive(story);
            (run.step, run.brought) = (step + 1, 0);
            if let Some(text) = &found {
                let notes = tale.notes.entry(id.clone()).or_default();
                if !notes.contains(text) {
                    notes.push(text.clone());
                    notes.drain(..notes.len().saturating_sub(MOST_NOTES));
                }
            }
            if step == 0 {
                tale.clock = limit.map(|s| Tick(tick.0 + u64::from(s) * u64::from(TICK_HZ)));
            }
            if step + 1 >= last {
                tale.clock = None;
                if goal.0 != Verb::Talk {
                    out.extend(run.did(story, goal.0, &goal.1, goal.2));
                }
            }
            Ok(out)
        })?;
        if let Some(text) = found {
            self.out.push((who, StoryNews::Found { text }));
        }
        Ok(())
    }

    /// Too slow, or the server lost the clock: from the first task again.
    fn again<S: Storage>(&mut self, jobs: &mut Jobs<S>, now: u64, who: AccountId) -> Result<(), JobError> {
        self.spent.remove(&who);
        self.change_with(jobs, now, who, None, |story, tale| {
            tale.clock = None;
            let run = tale.runs.get_mut(&story.id).expect("the story they follow");
            (run.step, run.brought) = (0, 0);
            Ok(run.failed(story))
        })
    }

    // Crates

    /// Twice a second: puts out the crates a beat needs, and takes in those that were brought.
    pub fn carry<S: Storage>(&mut self, jobs: &mut Jobs<S>, work: &mut Work, around: &impl Around, world: &World, tick: Tick, now: u64, visitors: &[Visitor]) {
        for v in visitors {
            if let Err(e) = self.carry_for(jobs, work, around, world, tick, now, v, visitors) {
                eprintln!("story crates: {e}");
            }
        }
    }

    fn carry_for<S: Storage>(&mut self, jobs: &mut Jobs<S>, work: &mut Work, around: &impl Around, world: &World, tick: Tick, now: u64, v: &Visitor, all: &[Visitor]) -> Result<(), JobError> {
        let owner = |jobs: &Jobs<S>, item: ItemId| jobs.ledger().holder(item).map(|h| h.owner);
        let mine: Vec<_> = work.crates().filter(|(_, c)| c.good.starts_with(STORY_GOOD) && owner(jobs, c.item) == Some(v.who)).map(|(id, c)| (id, c.item, c.good.clone(), c.held.is_some(), c.pose)).collect();
        let ids: Vec<EntityId> = mine.iter().map(|m| m.0).collect();
        if self.known.get(&v.who).map_or(&[][..], |k| k) != ids {
            self.known.insert(v.who, ids.clone());
            self.out.push((v.who, StoryNews::Crates { yours: ids }));
        }
        let task = self.task(v.who).cloned();
        let bring = task.as_ref().and_then(|t| if let Act::Bring { good, crates, from } = &t.act { Some((good, *crates, from, &t.spot, t.radius)) } else { None });
        let ctx = |records| Ctx { records, ..Ctx::new(TxId(rand::random()), now) };
        // Left over from a beat that is done or a story that waits.
        for (_, item, ..) in mine.iter().filter(|(_, _, good, held, _)| !held && bring.is_none_or(|b| b.0 != good)) {
            jobs.destroy(ctx(Vec::new()), *item)?;
        }
        let Some((good, crates, from, to, radius)) = bring else { return Ok(()) };
        let brought = self.now(v.who).map_or(0, |(_, run, _)| run.brought);
        let mine: Vec<_> = mine.into_iter().filter(|m| m.2 == *good).collect();
        let down = |held: &bool, pose: &Pose| !held && !matches!(pose.frame, FrameId::Interior(_) | FrameId::System);
        if let Some((_, item, ..)) = mine.iter().find(|(_, _, _, held, pose)| down(held, pose) && away(world, tick, pose, to) < radius) {
            // Each one counts for the friends who are here as well.
            jobs.destroy(ctx(Vec::new()), *item)?;
            for who in self.with(world, tick, v, all).into_iter().chain([v.who]) {
                self.brought(jobs, now, tick, who, crates)?;
            }
            return Ok(());
        }
        let fetching = away(world, tick, &v.feet, from) <= FETCH;
        let goal = to.pose(world, &v.feet, tick);
        // Left on another moon or in a ship that is somewhere else, it would never be put out again.
        let lost = |pose: &Pose| around.apart(pose, &v.feet) > LOST && goal.is_none_or(|g| around.apart(pose, &g) > LOST);
        if let Some((_, item, ..)) = mine.iter().find(|(_, _, _, held, pose)| fetching && !held && lost(pose)) {
            jobs.destroy(ctx(Vec::new()), *item)?;
            self.fetched.remove(&v.who);
            return Ok(());
        }
        let missing = crates.saturating_sub(brought + mine.len() as u32);
        let lately = self.fetched.get(&v.who).is_some_and(|t| now < t + AGAIN) && !mine.is_empty();
        if missing == 0 || lately || !fetching {
            return Ok(());
        }
        let Some(spot) = from.pose(world, &v.feet, tick) else { return Ok(()) };
        // One at a time, so that each finds a free place on the floor.
        if missing == 1 {
            self.fetched.insert(v.who, now);
        }
        work.dug(jobs, around, ctx(Vec::new()), v.who, good, spot)
    }

    /// One more crate of `of` is where it belongs.
    fn brought<S: Storage>(&mut self, jobs: &mut Jobs<S>, now: u64, tick: Tick, who: AccountId, of: u32) -> Result<(), JobError> {
        if self.now(who).is_some_and(|(_, run, _)| run.brought + 1 >= of) {
            return self.done(jobs, now, tick, who);
        }
        self.change(jobs, now, who, None, |_, run| {
            run.brought += 1;
            Ok(Vec::new())
        })
    }

    // Saving

    fn change<S: Storage>(&mut self, jobs: &mut Jobs<S>, now: u64, who: AccountId, talks: Option<&str>, f: impl FnOnce(&Story, &mut StoryRun) -> Result<Vec<Notice>, Refusal>) -> Result<(), JobError> {
        self.change_with(jobs, now, who, talks, |story, tale| f(story, tale.runs.get_mut(&story.id).expect("the story they follow")))
    }

    /// Changes the story someone follows and carries out what comes of it. Nothing changes unless all of
    /// it is saved. `talks` says who is speaking, if the player is talking to them.
    fn change_with<S: Storage>(&mut self, jobs: &mut Jobs<S>, now: u64, who: AccountId, talks: Option<&str>, f: impl FnOnce(&Story, &mut Tale) -> Result<Vec<Notice>, Refusal>) -> Result<(), JobError> {
        let mut tale = self.players.get(&who).cloned().ok_or(refused(Refusal::Gone))?;
        let id = tale.following.clone().ok_or(refused(Refusal::Invalid))?;
        let story = &self.library.stories[&id];
        let (mut lines, mut news, mut money) = (Vec::new(), Vec::new(), Vec::new());
        for notice in f(story, &mut tale).map_err(refused)? {
            match notice {
                Notice::Say(line) => lines.push(said(&line)),
                // The client works these out from the journal.
                Notice::Objective { .. } | Notice::Ask { .. } => {}
                Notice::Regard { who: whom, by } => tale.memories.shift_opinion(who.0, &whom, by),
                Notice::Remember { who: whom, deed } => {
                    let source = derive_id("story", &[who.0, derive_id(&id, &[])]);
                    tale.memories.remember(who.0, &self.library.characters[&whom], deed, day(now), source);
                }
                Notice::Pay { key, money: m } => money.push((key, m)),
                Notice::Retry(text) => news.push(StoryNews::Again { text }),
                Notice::Ended { ending, .. } => {
                    tale.following = None;
                    news.push(StoryNews::Ended { story: id.clone(), ending });
                }
            }
        }
        match talks {
            Some(whom) => news.insert(0, StoryNews::Talk { who: whom.into(), lines, offer: None }),
            None if !lines.is_empty() => news.insert(0, StoryNews::Heard { lines }),
            None => {}
        }
        self.put(jobs, now, who, tale, money)?;
        self.tell(who);
        self.out.extend(news.into_iter().map(|n| (who, n)));
        Ok(())
    }

    fn put<S: Storage>(&mut self, jobs: &mut Jobs<S>, now: u64, who: AccountId, tale: Tale, money: Vec<(String, Money)>) -> Result<(), JobError> {
        let row = record(who, &tale);
        let paid = match money.last() {
            // The same moment always has the same number, so it pays once however often it is played.
            Some((key, _)) => {
                let purse = |of: &String| if of == PLAYER { Purse::Player(who) } else { Purse::Npc(of.clone()) };
                let moves: Vec<_> = money.iter().map(|(_, m)| (purse(&m.from), purse(&m.to), m.credits)).collect();
                let tx = TxId(derive_id(key, &[who.0]));
                jobs.settle(Ctx { records: vec![row.clone()], ..Ctx::new(tx, now) }, &moves)? == Outcome::Applied
            }
            None => false,
        };
        if !paid {
            jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records: vec![row] })?;
        }
        self.players.insert(who, tale);
        Ok(())
    }
}

/// A chapter that has changed under someone begins again, rather than leave them with nothing to do.
fn mend(story: &Story, stage: Option<&Stage>, run: &mut StoryRun) {
    let Some((beat, stage)) = story.beat(&run.beat).zip(stage) else { return };
    let (step, tasks) = (run.step as usize, stage.tasks.len());
    let asks = matches!(beat.next, tl_residents::story::Next::Choice(..));
    if step > tasks || (!run.asking && step == tasks && beat.goal.0 != Verb::Talk) || (run.asking && !asks) {
        (run.step, run.brought, run.asking) = (0, 0, false);
    }
}

fn record(who: AccountId, tale: &Tale) -> RecordChange {
    RecordChange::put(KIND_STORY, format!("{:032x}", who.0), serde_json::to_vec(tale).expect("plain data"))
}

fn said(line: &tl_residents::Line) -> Said {
    Said { id: line.id.clone(), who: line.who.clone(), text: line.text.clone() }
}

fn day(now: u64) -> u32 {
    (now / DAY) as u32
}

/// Whether someone looks at a spot, or stands right over it.
fn faces(world: &World, tick: Tick, eyes: &Pose, spot: &Spot) -> bool {
    let Some(at) = spot.pose(world, eyes, tick) else { return false };
    into(world, tick, eyes, at.frame).is_some_and(|e| (e.rot * DVec3::NEG_Z).dot((at.pos - e.pos).normalize_or_zero()) > 0.9)
}
