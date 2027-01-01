//! Players hired by players to look after them: bodyguards and turret gunners by the minute, and escorts
//! for a trip. Minutes count while they are where they can help. Nothing is saved but whole minutes, so a
//! restart costs half a minute at most.

use super::*;
use tl_jobs::{Goal, Job, Verb};

/// Keys in `data/jobs/contracts.ron`.
pub(crate) const GUARD: &str = "contract_guard";
pub(crate) const GUNNER: &str = "contract_gunner";
pub(crate) const ESCORT: &str = "contract_escort";
pub(crate) const BOUNTY: &str = "contract_bounty";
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
        let mut deeds = self.bounties();
        let (mut open, mut told) = (HashSet::new(), Vec::new());
        for job in self.jobs.with_contracts().filter(|j| [GUARD, GUNNER, ESCORT].contains(&j.def.as_str())) {
            let step = self.jobs.content().def(&job.def).and_then(|d| d.steps.get(usize::from(job.stage)));
            let Some(Goal::Do(_, what, _)) = step.map(|s| &s.goal) else { continue };
            open.insert(job.id);
            let ward = self.ward(job.client);
            let by = job.crew.iter().map(|c| c.who).find(|w| self.helps(job, *w));
            let trip = job.def == ESCORT;
            let arrived = trip && self.has_come_to(job.client, &job.to);
            let alone = trip && by.is_none() && job.crew.iter().all(|m| self.leaves_alone(m.who, job.client));
            let kept = self.wards.0.entry(job.id).or_default();
            if (kept.1, kept.2) != (ward, by.is_some()) {
                (kept.1, kept.2) = (ward, by.is_some());
                told.extend(job.crew.iter().map(|c| c.who));
            }
            let mut a_second = || {
                kept.0 += 1;
                let whole = kept.0 >= 60;
                kept.0 %= 60;
                whole
            };
            if job.def != GUNNER && self.fight.as_ref().and_then(|f| f.body_of(job.client)).is_some_and(|b| b.is_dead()) {
                deeds.push((job.leader, job.id, Verb::Lose, what.clone()));
            } else if trip {
                if let Some(who) = by.filter(|_| arrived) {
                    deeds.push((who, job.id, Verb::Arrive, what.clone()));
                } else if alone && a_second() {
                    deeds.push((job.leader, job.id, Verb::Stray, what.clone()));
                }
            } else if let Some(who) = by.filter(|_| a_second()) {
                deeds.push((who, job.id, Verb::Guard, what.clone()));
            }
        }
        self.wards.0.retain(|id, _| open.contains(id));
        told.into_iter().for_each(|who| self.send_screen(who));
        for (who, job, verb, what) in deeds {
            if let Err(e) = self.jobs.did(Ctx::new(TxId(rand::random()), self.now), who, Some(job), verb, &what, 1) {
                log("work for another player", e);
            }
        }
    }

    /// What has become of everyone with a price on their head: brought in by whoever signed for them, or
    /// not wanted any more.
    fn bounties(&mut self) -> Vec<(AccountId, u64, Verb, String)> {
        let brought_in = self.fight.as_mut().map(|f| f.take_brought_in()).unwrap_or_default();
        let Some(deals) = &self.deals else { return Vec::new() };
        let over = |job: &Job| {
            let (on, _) = deals.named(&job.contract.as_ref()?.about)?;
            let by = brought_in.iter().find(|(by, who)| *who == on && job.crew.iter().any(|m| m.who == *by));
            let free = self.fight.as_ref().is_some_and(|f| !f.is_wanted(on));
            let (who, verb) = by.map(|b| (b.0, Verb::Arrest)).or(free.then_some((job.leader, Verb::Lose)))?;
            Some((who, job.id, verb, "target".to_owned()))
        };
        self.jobs.with_contracts().filter(|j| j.def == BOUNTY).filter_map(over).collect()
    }

    /// Whether this one of the crew is where they are paid to be.
    fn helps(&self, job: &Job, who: AccountId) -> bool {
        match job.def.as_str() {
            GUNNER => self.mans_turret(who, job.client),
            // Pads are further apart than a bodyguard may be.
            ESCORT => self.both_up(who, job.client) && self.between(who, job.client) < NEAR.1,
            _ => self.guards(who, job.client),
        }
    }

    /// The ship this person is in, unless it stands somewhere.
    fn under_way(&self, who: AccountId) -> Option<(EntityId, &Ship)> {
        let FrameId::Interior(ship) = self.people.get(&who)?.foot.frame else { return None };
        Some((ship, self.ships.get(&ship).filter(|s| !s.state.is_down())?))
    }

    fn has_come_to(&self, who: AccountId, site: &str) -> bool {
        let to = self.jobs.content().sites.get(site).map(|s| s.station.as_str());
        to.is_some() && crate::deals::Town::port(&self.streets(), who) == to
    }

    /// At a turret of a ship under way that is the client's, or has them aboard.
    fn mans_turret(&self, who: AccountId, client: AccountId) -> bool {
        let Some((id, ship)) = self.under_way(who).filter(|_| self.both_up(who, client)) else { return false };
        let theirs = ship.owner == client || self.people[&client].foot.frame == FrameId::Interior(id);
        let Some((sys, spec)) = self.combat.as_ref().filter(|_| theirs).and_then(|c| c.systems(id)) else { return false };
        let Some(me) = sys.person(self.people[&who].id) else { return false };
        me.turret().is_some() || me.working_seat().is_some_and(|s| spec.hardpoints.iter().any(|h| h.mount == tl_systems::spec::Mount::Crewed(s)))
    }

    /// Whether it is the escort's own doing that the two are apart. Someone who flies away from their
    /// escort, or faster than it can, has nobody else to blame.
    fn leaves_alone(&self, who: AccountId, ward: AccountId) -> bool {
        let Some((_, theirs)) = self.under_way(ward) else { return false };
        let Some((_, mine)) = self.under_way(who) else { return true };
        // Away from a port each ship soon moves in a frame of its own.
        let (a, b) = (&theirs.state, &mine.state);
        let Some((b_pose, b_vel)) = self.world.change_frame(&b.pose, &b.vel, a.pose.frame, self.tick) else { return false };
        let away = (b_pose.pos - a.pose.pos).normalize_or_zero();
        // Neither drifting nor a turn to meet them is leaving.
        b_vel.linear.dot(away) > (-a.vel.linear.dot(away)).max(5.0)
    }

    fn ward(&self, who: AccountId) -> Option<EntityId> {
        self.people.get(&who).filter(|p| p.gone.is_none()).map(|p| p.id)
    }

    /// Both here and on their feet.
    fn both_up(&self, a: AccountId, b: AccountId) -> bool {
        let up = |a: AccountId| self.ward(a).is_some() && self.fight.as_ref().is_none_or(|f| f.may_act(a, self.tick));
        up(a) && up(b)
    }
    fn between(&self, a: AccountId, b: AccountId) -> f64 {
        circle::Town::apart(&self.near(), a, b)
    }

    fn guards(&self, who: AccountId, ward: AccountId) -> bool {
        let far = if [who, ward].iter().any(|w| self.under_way(*w).is_some()) { NEAR.1 } else { NEAR.0 };
        self.both_up(who, ward) && self.between(who, ward) < far
    }

    /// Who hired them and for what, on the jobs screen.
    pub(super) fn add_ward_notes(&self, screen: &mut GameEvent) {
        let GameEvent::Jobs { active, .. } = screen else { return };
        for c in active.iter_mut().filter(|c| c.key == BOUNTY) {
            let (Some(deals), Some(job)) = (&self.deals, self.jobs.job(c.id)) else { continue };
            let name = job.contract.as_ref().and_then(|t| deals.named(&t.about)).map_or("", |n| n.1);
            c.notes.push(format!("{name} is wanted. {} pays you when you bring them in alive.", deals.name(job.client)));
        }
        for c in active.iter_mut().filter(|c| [GUARD, GUNNER, ESCORT].contains(&c.key.as_str())) {
            let Some(job) = self.jobs.job(c.id) else { continue };
            let name = self.deals.as_ref().map(|d| d.name(job.client)).unwrap_or_default();
            let minutes = job.needed(0);
            let to = self.jobs.content().sites.get(&job.to).map_or("", |s| &s.name);
            // Nobody has to walk up to the one whose gun they man.
            c.guard = self.ward(job.client).filter(|_| c.key != GUNNER);
            let (gone, far, terms) = match c.key.as_str() {
                GUNNER => (
                    format!("{name} is not here now. Your minutes count again when they are back."),
                    format!("Your minutes do not count now. Sit at a turret of {name}'s ship while it flies."),
                    format!("{name} hired you for {minutes} minutes at a turret."),
                ),
                ESCORT => (
                    format!("{name} is not here now. The trip goes on when they are back."),
                    format!("You are too far from {name}."),
                    format!("{name} hired you for the trip to {to}. Stay within 3 kilometres. You are paid when they arrive with you near."),
                ),
                _ => (
                    format!("{name} is not here now. Your minutes count again when they are back."),
                    format!("You are too far from {name}, so your minutes do not count now."),
                    format!("{name} hired you for {minutes} minutes. Stay within 60 metres on foot, or 3 kilometres in flight."),
                ),
            };
            // Minutes that quietly do not count would look like a fault.
            if self.ward(job.client).is_none() {
                c.notes.push(gone);
            } else if !job.crew.iter().any(|m| self.helps(job, m.who)) {
                c.notes.push(far);
            }
            c.notes.push(terms);
        }
    }
}
