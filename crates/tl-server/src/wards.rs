//! Bodyguards hired by the minute. Minutes count while they are close enough to whoever hired them to help.
//! Nothing is saved but whole minutes served, so a restart costs half a minute at most.

use super::*;
use tl_jobs::{Goal, Verb};

/// Its key in `data/jobs/contracts.ron`.
pub(crate) const GUARD: &str = "contract_guard";
/// Close enough on foot, and when either is in a ship under way, metres.
const NEAR: (f64, f64) = (60.0, 3_000.0);

/// By job: seconds of the minute in hand, and what the crew was last told: whom to look after, and whether
/// someone is close enough.
#[derive(Default)]
pub(super) struct Wards(HashMap<u64, (u32, Option<EntityId>, bool)>);

impl<S: Storage> Game<S> {
    /// Once a second.
    pub(super) fn step_wards(&mut self) {
        if self.deals.is_none() {
            return;
        }
        let mut deeds = Vec::new();
        let (mut open, mut told) = (HashSet::new(), Vec::new());
        for job in self.jobs.with_contracts() {
            let step = self.jobs.content().def(&job.def).and_then(|d| d.steps.get(usize::from(job.stage)));
            if !step.is_some_and(|s| matches!(&s.goal, Goal::Do(Verb::Guard, what, _) if what == "ward")) {
                continue;
            }
            open.insert(job.id);
            let ward = self.ward(job.client);
            let by = job.crew.iter().map(|c| c.who).find(|w| self.guards(*w, job.client));
            let kept = self.wards.0.entry(job.id).or_default();
            if (kept.1, kept.2) != (ward, by.is_some()) {
                (kept.1, kept.2) = (ward, by.is_some());
                told.extend(job.crew.iter().map(|c| c.who));
            }
            if self.fight.as_ref().and_then(|f| f.body_of(job.client)).is_some_and(|b| b.is_dead()) {
                deeds.push((job.leader, job.id, Verb::Lose));
            } else if let Some(who) = by {
                let served = &mut kept.0;
                *served += 1;
                if *served >= 60 {
                    *served = 0;
                    deeds.push((who, job.id, Verb::Guard));
                }
            }
        }
        self.wards.0.retain(|id, _| open.contains(id));
        told.into_iter().for_each(|who| self.send_screen(who));
        for (who, job, verb) in deeds {
            if let Err(e) = self.jobs.did(Ctx::new(TxId(rand::random()), self.now), who, Some(job), verb, "ward", 1) {
                log("a bodyguard's minute", e);
            }
        }
    }

    fn ward(&self, who: AccountId) -> Option<EntityId> {
        self.people.get(&who).filter(|p| p.gone.is_none()).map(|p| p.id)
    }

    fn guards(&self, who: AccountId, ward: AccountId) -> bool {
        let up = |a: AccountId| self.people.get(&a).is_some_and(|p| p.gone.is_none()) && self.fight.as_ref().is_none_or(|f| f.may_act(a, self.tick));
        let under_way = |a: AccountId| match self.people[&a].foot.frame {
            FrameId::Interior(ship) => self.ships.get(&ship).is_some_and(|s| !s.state.on_ground()),
            _ => false,
        };
        up(who) && up(ward) && circle::Town::apart(&self.near(), who, ward) < if under_way(who) || under_way(ward) { NEAR.1 } else { NEAR.0 }
    }

    /// Who hired them and for how long, on the jobs screen.
    pub(super) fn add_ward_notes(&self, screen: &mut GameEvent) {
        let GameEvent::Jobs { active, .. } = screen else { return };
        for c in active.iter_mut().filter(|c| c.key == GUARD) {
            let Some(job) = self.jobs.job(c.id) else { continue };
            let name = self.deals.as_ref().map(|d| d.name(job.client)).unwrap_or_default();
            c.guard = self.ward(job.client);
            // Minutes that quietly do not count would look like a fault.
            if c.guard.is_none() {
                c.notes.push(format!("{name} is not here now. Your minutes count again when they are back."));
            } else if !job.crew.iter().any(|m| self.guards(m.who, job.client)) {
                c.notes.push(format!("You are too far from {name}, so your minutes do not count now."));
            }
            c.notes.push(format!("{name} hired you for {} minutes. Stay within 60 metres on foot, or 3 kilometres in flight.", job.needed(0)));
        }
    }
}
