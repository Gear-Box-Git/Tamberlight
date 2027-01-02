//! Goods that are not their carrier's to have: what guards and marshals find, and what happens to it.

use super::*;
use tl_jobs::{Goal, ItemKind, Verb};
use tl_law::stop::Load;
use tl_ledger::Place;

/// A ship this near its owner is looked through with them, metres.
const SCAN: f64 = 150.0;
/// What the papers that come with a smuggler's load are worth, of 1000.
const PAPERS: i64 = 400;

/// Why goods are not somebody's to have.
#[derive(Clone, Copy, PartialEq)]
pub(super) enum Hot {
    /// The load of a job outside the law.
    Smuggled,
    /// A crate of someone who is neither a friend nor in their crew.
    Strangers,
}

impl<S: Storage> Game<S> {
    /// Where this person's goods can be: in their hands, and in ships of theirs that are here.
    fn goods_at(&self, who: AccountId) -> Vec<Place> {
        let Some(person) = self.people.get(&who) else { return Vec::new() };
        let at = person.pose();
        let near = |id: &EntityId, s: &Ship| at.frame == FrameId::Interior(*id) || (at.frame == s.state.pose.frame && at.pos.distance(s.state.pose.pos) < SCAN);
        let ships = self.ships.iter().filter(|(id, s)| (s.owner == who || s.pilot == Some(who)) && near(id, s)).map(|(_, s)| Place::Ship(s.item));
        [Place::Hands(who)].into_iter().chain(ships).collect()
    }

    pub(super) fn hot(&self, who: AccountId, item: ItemId) -> Option<Hot> {
        let friends = |owner| self.circles.as_ref().is_some_and(|c| c.ties(who, owner, self.now).linked);
        let ItemKind::Crate { job, .. } = &self.jobs.item(item)?.kind else { return None };
        match job {
            Some(job) => self.jobs.content().def(&self.jobs.job(*job)?.def)?.illegal.then_some(Hot::Smuggled),
            None => self.jobs.ledger().holder(item).is_some_and(|h| h.owner != who && h.owner != tl_jobs::finders_keepers() && !friends(h.owner)).then_some(Hot::Strangers),
        }
    }

    /// What someone has on them, or only in their hands, that is not theirs to have.
    pub(super) fn hot_goods(&self, who: AccountId, by_hand: bool) -> Load {
        let mut load = Load::default();
        for place in self.goods_at(who).iter().take(if by_hand { 1 } else { usize::MAX }) {
            for item in self.jobs.ledger().items_at(place) {
                let Some(hot) = self.hot(who, item) else { continue };
                let Some(ItemKind::Crate { good, job, .. }) = self.jobs.item(item).map(|i| &i.kind) else { continue };
                let kg = crate::deals::crate_kg(&self.jobs, good).unwrap_or(1).max(1);
                load.kg += kg;
                if hot == Hot::Smuggled {
                    load.papers = PAPERS;
                    if job.is_some_and(|j| self.well_hidden(j)) {
                        load.hidden_kg += kg;
                    }
                }
            }
        }
        load
    }

    /// Whether the crew did what the job says to make its load look like something else.
    fn well_hidden(&self, job: u64) -> bool {
        let Some(job) = self.jobs.job(job) else { return false };
        let Some(def) = self.jobs.content().def(&job.def) else { return false };
        def.steps.iter().enumerate().any(|(i, s)| matches!(&s.goal, Goal::Do(Verb::Hide | Verb::Stow, _, n) if job.progress.get(&(i as u8)).is_some_and(|d| d >= n)))
    }

    /// Once a second: shows the law what people near it carry, and takes what it has seized.
    pub(super) fn show_goods(&mut self) {
        let near = self.with_fight(|f, h| f.to_scan(h)).unwrap_or_default();
        for who in near {
            let hands = self.hot_goods(who, true);
            let all = if hands.kg > 0 { hands } else { self.hot_goods(who, false) };
            if all.kg > 0 {
                self.fight(|f, h| f.scanned(h, who, all, hands.kg > 0));
            }
        }
        for who in self.fight.as_mut().map(|f| f.take_seized()).unwrap_or_default() {
            self.seize(who);
        }
    }

    /// Smuggled goods are gone for good. A stranger's crate is put down, for them to fetch.
    fn seize(&mut self, who: AccountId) {
        for place in self.goods_at(who) {
            let items: Vec<_> = self.jobs.ledger().items_at(&place).collect();
            for item in items {
                match self.hot(who, item) {
                    Some(Hot::Smuggled) => {
                        if let Err(e) = self.jobs.destroy(Ctx::new(TxId(rand::random()), self.now), item) {
                            log("seizing a crate", e);
                        }
                    }
                    Some(Hot::Strangers) if place == Place::Hands(who) => self.drop_crate(who),
                    _ => {}
                }
            }
        }
        self.pass_on_notices();
    }
}
