//! Ships that jobs bring along. Starts each job's fight at its step, says where it is, and turns how it
//! goes into deeds of the job. Needs trade, and combat, which is always on. Nothing is saved: after a restart, the fight of a
//! step still open starts again.

use super::*;
use tl_combat::Happened;
use tl_jobs::{fights::Fight, Goal, Job, Verb};
use tl_ledger::Place;

/// Seconds before a fight that came to nothing starts again.
const AGAIN: u64 = 20;
/// Seconds the ships stay after the job is through with them, so that nobody vanishes in plain sight.
const LINGER: u64 = 120;
/// How near the freighter counts as with her, metres.
const NEAR: f64 = 1_500.0;
/// Further than this from her is astray, metres.
const ASTRAY: f64 = 5_000.0;
/// Holding alongside: metres, and metres a second.
const ALONGSIDE: (f64, f64) = (150.0, 5.0);

#[derive(Default)]
pub(super) struct Hired {
    fights: BTreeMap<u64, State>,
}

#[derive(Default)]
struct State {
    /// Not before this tick.
    again: u64,
    /// When the ships go home.
    until: Option<u64>,
    /// Has been with the freighter, and is not away from her now.
    with: bool,
}

/// A step of the job that asks for one of these on this target, whichever comes first.
fn asks(def: &tl_jobs::JobDef, target: &str, verbs: &[Verb]) -> Option<Verb> {
    def.steps.iter().find_map(|s| match &s.goal {
        Goal::Do(v, t, _) if t == target && verbs.contains(v) => Some(*v),
        _ => None,
    })
}

impl<S: Storage> Game<S> {
    fn fight_of(&self, job: &Job) -> Option<&Fight> {
        self.jobs.content().fights.get(&job.def)
    }

    /// The ship the crew flies, if one of them is at the controls.
    fn flown_by(&self, job: &Job) -> Option<(AccountId, EntityId)> {
        job.crew.iter().find_map(|c| {
            let p = self.people.get(&c.who).filter(|p| p.gone.is_none())?;
            p.seat.as_ref().filter(|s| s.name == PILOT).map(|s| (c.who, s.ship))
        })
    }

    /// The ship the crew flies, or holds the job's freighter with while they are all on their feet.
    fn ship_of(&self, job: &Job) -> Option<EntityId> {
        self.flown_by(job).map(|(_, s)| s).or_else(|| self.holder_for(job.id))
    }

    pub(super) fn deed(&mut self, job: u64, verb: Verb, target: &str) {
        let Some(who) = self.jobs.job(job).map(|j| j.leader) else { return };
        if let Err(e) = self.jobs.did(Ctx::new(TxId(rand::random()), self.now), who, Some(job), verb, target, 1) {
            log("a fight for a job", e);
        }
        if matches!(verb, Verb::Stray) {
            let crew: Vec<_> = self.jobs.job(job).into_iter().flat_map(|j| j.crew.iter().map(|c| c.who)).collect();
            crew.into_iter().for_each(|who| self.send_screen(who));
        }
    }

    /// Once a second.
    pub(super) fn step_hired(&mut self) {
        if self.combat.is_none() || self.deals.is_none() {
            return;
        }
        let there = |g: &Self, j: &Job| j.crew.iter().any(|c| g.people.contains_key(&c.who));
        let open: Vec<(Job, Fight)> = self
            .jobs
            .with_fights()
            .filter_map(|j| Some((j.clone(), self.fight_of(j)?.clone())))
            .filter(|(j, f)| (f.first..=f.last).contains(&j.stage) && there(self, j))
            .collect();

        for (id, s) in &mut self.hired.fights {
            if !open.iter().any(|(j, _)| j.id == *id) {
                s.until.get_or_insert(self.tick.0 + LINGER * SECOND);
            }
        }
        let over: Vec<u64> = self.hired.fights.iter().filter(|(_, s)| s.until.is_some_and(|t| t <= self.tick.0)).map(|(id, _)| *id).collect();
        for id in over {
            self.hired.fights.remove(&id);
            self.combat.as_mut().expect("just seen").stop(id);
        }

        for (job, fight) in open {
            self.keep_up(&job, &fight);
            self.look_after(&job, &fight);
        }
        self.bring_across();
    }

    /// Starts the fight if it is not under way, and tells the crew where it is.
    fn keep_up(&mut self, job: &Job, fight: &Fight) {
        let state = self.hired.fights.entry(job.id).or_default();
        state.until = None;
        let combat = self.combat.as_mut().expect("checked");
        if !combat.running(job.id) && state.again <= self.tick.0 {
            state.with = false;
            state.again = self.tick.0 + AGAIN * SECOND;
            let next = &mut self.next_id;
            let mut next_id = || {
                *next += 1;
                EntityId(*next - 1)
            };
            if let Some(g) = &fight.gang {
                let kinds: Vec<&str> = g.kinds.iter().map(String::as_str).collect();
                combat.gang(&self.world, job.id, &kinds, &fight.pose(g.at), g.spread, &mut next_id);
            }
            if let Some(f) = &fight.freighter {
                combat.convoy(&self.world, job.id, &f.model, &f.name, &fight.pose(f.from), &fight.pose(f.to), f.speed, f.friendly, &mut next_id);
            }
        }
        // To the freighter if there is one: whoever is after her comes to her.
        let spot = match (&fight.freighter, &fight.gang) {
            (Some(f), _) => combat.convoy_pose(job.id).map(|(_, p, _)| (f.name.clone(), p)),
            (None, _) => combat.gang_pose(job.id),
        };
        if let Some((name, pose)) = spot {
            for c in &job.crew {
                self.send(c.who, ToClient::Event(GameEvent::JobSpot { job: job.id, name: name.clone(), pose }));
            }
        }
    }

    /// Being with the freighter, leaving her, and lying alongside once she has stopped.
    fn look_after(&mut self, job: &Job, fight: &Fight) {
        let Some(f) = &fight.freighter else { return };
        let Some(ship) = self.ship_of(job) else { return };
        let Some((_, at, vel)) = self.combat.as_ref().and_then(|c| c.convoy_pose(job.id)) else { return };
        let Some((mine, my_vel)) = self.ships.get(&ship).and_then(|s| self.world.change_frame(&s.state.pose, &s.state.vel, at.frame, self.tick)) else { return };
        let far = mine.pos.distance(at.pos);
        let state = self.hired.fights.get_mut(&job.id).expect("kept up");
        let was = state.with;
        state.with = far < NEAR || was && far < ASTRAY;
        let Goal::Do(verb, target, _) = &self.jobs.content().jobs[&job.def].steps[usize::from(job.stage)].goal else { return };
        let wants = (target == &f.target).then_some(*verb);
        if wants == Some(Verb::Reach) && far < NEAR {
            self.deed(job.id, Verb::Reach, &f.target);
        } else if wants == Some(Verb::Take) && far < ALONGSIDE.0 && (my_vel.linear - vel.linear).length() < ALONGSIDE.1 {
            self.deed(job.id, Verb::Take, &f.target);
        } else if f.friendly && was && far >= ASTRAY {
            self.deed(job.id, Verb::Stray, &f.target);
        }
    }

    /// What was taken from a freighter goes straight into the hold.
    fn bring_across(&mut self) {
        let robbed: Vec<_> = self.jobs.with_fights().filter(|j| self.fight_of(j).is_some_and(|f| f.freighter.as_ref().is_some_and(|f| !f.friendly))).cloned().collect();
        for job in robbed {
            let free = |who: &AccountId| self.people.get(who).is_some_and(|p| p.gone.is_none()) && self.work.carried_by(*who).is_none();
            let who = self.flown_by(&job).map(|(w, _)| w).or_else(|| job.crew.iter().map(|c| c.who).find(free));
            let ship = self.ship_of(&job).and_then(|s| self.ships.get(&s)).filter(|s| !s.lent).map(|s| s.item);
            let Some((who, ship)) = who.zip(ship) else { continue };
            for item in job.waiting() {
                let place = self.jobs.ledger().holder(item).map(|h| h.place.clone());
                if place == Some(Place::Site(job.from.clone())) && self.jobs.content().jobs[&job.def].steps[usize::from(job.stage)].goal == Goal::Load {
                    if let Err(e) = self.jobs.shift(Ctx::new(TxId(rand::random()), self.now), who, item, Some((ship, usize::MAX)), &job.from) {
                        log("cargo from a freighter", e);
                    }
                }
            }
        }
    }

    /// News of a fight that may belong to a job.
    pub(super) fn hired_news(&mut self, what: &Happened) {
        let (tag, by) = match what {
            Happened::Beaten { tag, by, .. } | Happened::Away { tag, by, .. } | Happened::Stopped { tag, by, .. } | Happened::ConvoyLost { tag, by, .. } => (*tag, by.as_slice()),
            Happened::Arrived { tag, .. } => (*tag, &[][..]),
            _ => return,
        };
        let Some(job) = tag.and_then(|t| self.jobs.job(t)).cloned() else { return };
        let Some(fight) = self.fight_of(&job).cloned() else { return };
        if let Happened::ConvoyLost { .. } = what {
            let to = self.jobs.content().sites.get(&job.to).map(|s| s.station.clone());
            self.ship_lost(to.as_deref());
        }
        let theirs = job.crew.iter().any(|c| self.people.get(&c.who).is_some_and(|p| matches!(p.foot.frame, FrameId::Interior(s) if by.contains(&s))));
        let def = self.jobs.content().jobs[&job.def].clone();
        let gang = |verbs: &[Verb]| fight.gang.as_ref().and_then(|g| Some((asks(&def, &g.target, verbs)?, g.target.clone())));
        let her = |verb: Verb| fight.freighter.as_ref().map(|f| (verb, f.target.clone()));
        let deed = match what {
            Happened::Beaten { .. } if theirs => gang(&[Verb::Disable, Verb::Repel]),
            Happened::Beaten { .. } | Happened::Away { .. } => gang(&[Verb::Repel]),
            Happened::Stopped { .. } if theirs => her(Verb::Disable).filter(|d| asks(&def, &d.1, &[d.0]).is_some()),
            Happened::ConvoyLost { .. } => her(Verb::Lose),
            Happened::Arrived { .. } => {
                let arrives = her(Verb::Arrive).filter(|d| asks(&def, &d.1, &[d.0]).is_some());
                if arrives.is_none() {
                    // She got away. Another sails soon.
                    if let Some(c) = &mut self.combat {
                        c.stop(job.id);
                    }
                }
                arrives
            }
            _ => None,
        };
        if let Some((verb, target)) = deed {
            self.deed(job.id, verb, &target);
        }
    }
}
