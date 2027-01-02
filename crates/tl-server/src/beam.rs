//! Crates in the beam of somebody's hand tool. In the books such a crate is in its holder's hands, so
//! everything about carrying holds for it too: whose it may be, what the law sees, and that a server
//! killed meanwhile puts it down where it was. Only where it is differs, and that it is solid.

use super::*;
use tl_core::tool::ToolNo;

/// The beam lets a crate down this far without a knock, metres.
const SOFTLY: f64 = 1.0;
const G: f64 = 9.81;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Floating {
    /// The middle of its underside.
    pub pose: Pose,
    pub vel: DVec3,
}

impl Work {
    /// Why this person's beam would not take hold of a crate, apart from its weight.
    pub fn no_beam<S: Storage>(&self, jobs: &Jobs<S>, who: AccountId, id: EntityId) -> Option<ToolNo> {
        let c = self.crates.get(&id)?;
        if c.held.is_some() {
            return Some(ToolNo::InUse);
        }
        if jobs.content().goods.get(&c.good).is_some_and(|g| !g.by_hand) {
            return Some(ToolNo::TooHeavy);
        }
        if c.strapped {
            return Some(ToolNo::Strapped);
        }
        let Some(ItemKind::Crate { job, .. }) = jobs.item(c.item).map(|i| &i.kind) else { return Some(ToolNo::NotYours) };
        let listed = jobs.item(c.item).is_some_and(|i| i.listed);
        let theirs = match job {
            Some(job) => jobs.job(*job).is_some_and(|j| j.has(who)),
            None => jobs.ledger().holder(c.item).is_some_and(|h| h.owner == who),
        };
        (!theirs || listed).then_some(ToolNo::NotYours)
    }

    /// Takes a crate off the floor in a beam. The caller has made sure that the beam reaches it.
    pub fn lift<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, ctx: Ctx, who: AccountId, id: EntityId) -> Result<(), JobError> {
        let pose = self.crates.get(&id).filter(|c| !c.strapped).ok_or(Refusal::NotAllowed)?.pose;
        self.take(jobs, around, ctx, who, id)?;
        self.beams.insert(id, Floating { pose, vel: DVec3::ZERO });
        Ok(())
    }

    /// The crate in this person's beam.
    pub fn beamed_by(&self, who: AccountId) -> Option<EntityId> {
        self.beams.keys().copied().find(|id| self.crates.get(id).is_some_and(|c| c.held == Some(who)))
    }
    pub fn floating(&self, id: EntityId) -> Option<Floating> {
        self.beams.get(&id).copied()
    }
    pub fn float(&mut self, id: EntityId, to: Floating) {
        if let Some(f) = self.beams.get_mut(&id) {
            *f = to;
        }
    }
    /// Forgets beams on crates that something else has put down or taken away.
    pub fn tidy_beams(&mut self) {
        let crates = &self.crates;
        self.beams.retain(|id, _| crates.get(id).is_some_and(|c| c.held.is_some()));
    }
    /// From the beam into the arms of whoever holds it.
    pub fn into_arms(&mut self, id: EntityId) {
        self.beams.remove(&id);
    }

    /// Lets go of the crate in the beam: it drops to what is under it, or goes into a free bay close by.
    /// If it cannot rest there it stays in the beam, and this says why.
    pub fn unbeam<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, ctx: Ctx, who: AccountId, strap: bool) -> Result<(), JobError> {
        if jobs.ledger_mut().applied(ctx.tx)?.is_some() {
            return Ok(());
        }
        let id = self.beamed_by(who).ok_or(Refusal::Invalid)?;
        let from = self.beams[&id].pose;
        self.lay(jobs, around, ctx, who, id, from, strap, None)?;
        // Handed over, it is gone.
        let Some(c) = self.crates.get(&id).filter(|c| !strap && c.pose.frame == from.frame) else { return Ok(()) };
        let fell = (from.pos - c.pose.pos).dot(c.pose.up()) - SOFTLY;
        if fell > 0.0 { self.knock(jobs, id, (2.0 * G * fell).sqrt()) } else { Ok(()) }
    }
}
