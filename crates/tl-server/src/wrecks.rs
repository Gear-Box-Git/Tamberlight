//! Work that grows out of wrecks: for as long as a beaten ship lies in space near a port, its board has the
//! job of bringing her in, once for each player. The jobs are made from `data/events/jobs.ron`, see
//! `tl_jobs::rush`. Nobody has to report anything: what has become of her is looked at once a second.

use super::*;
use tl_jobs::{rush, Goal, Verb};

/// A wreck this near a port is its business, metres.
const NEAR_PORT: f64 = 400_000.0;
/// Whoever is this near has found her, metres.
const FOUND: f64 = 1_500.0;
/// What the job asks for, in order.
const DEEDS: [Verb; 4] = [Verb::Reach, Verb::Clamp, Verb::Take, Verb::Arrive];

/// Her number on the boards. It stays the same when the server starts again.
fn number(ship: ItemId) -> u64 {
    ship.0 as u64
}

impl<S: Storage> Game<S> {
    /// Once a second, before the prizes are tended.
    pub(super) fn step_wrecks(&mut self) {
        if self.combat.is_none() {
            return;
        }
        let now = self.wrecks_near_ports();
        if self.jobs.set_wrecks(now) {
            let all: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(who, _)| *who).collect();
            all.into_iter().for_each(|who| self.send_screen(who));
        }
        let under_way: Vec<_> = self.jobs.with_wrecks().filter_map(|j| Some((j.id, j.about?))).collect();
        for (job, about) in under_way {
            match self.prizes.keys().copied().find(|id| self.ships.get(id).is_some_and(|s| number(s.item) == about)) {
                Some(id) => self.look_at_wreck(job, id),
                None => self.wreck_is_gone(job),
            }
        }
    }

    /// The job for each wreck nobody has taken yet, and her number. Of two alike near one port, the older one.
    fn wrecks_near_ports(&self) -> BTreeMap<String, u64> {
        let mut out: BTreeMap<String, (u64, u64)> = BTreeMap::new();
        for (id, until) in self.untaken_wrecks() {
            let Some(s) = self.ships.get(&id) else { continue };
            let Some((port, _)) = self.events_port(&s.state.pose).filter(|p| p.1 < NEAR_PORT) else { continue };
            let key = rush::key(rush::WRECK, &port.place, &s.model);
            if self.jobs.content().rush.contains_key(&key) {
                let her = (until, number(s.item));
                out.entry(key).and_modify(|old| *old = her.min(*old)).or_insert(her);
            }
        }
        out.into_iter().map(|(key, (_, n))| (key, n)).collect()
    }

    /// The nearest port with a board for such work, and how far off it is.
    fn events_port(&self, pose: &Pose) -> Option<(&rush::Port, f64)> {
        let far = |p: &rush::Port| Some(self.station_of(p)?.nearest(&self.world, pose, self.tick)?.1);
        self.jobs.content().ports.iter().filter_map(|p| Some((p, far(p)?))).min_by(|a, b| a.1.total_cmp(&b.1))
    }

    fn station_of(&self, p: &rush::Port) -> Option<&Station> {
        let site = self.jobs.content().sites.get(&p.site)?;
        self.stations.iter().find(|s| s.key == site.station)
    }

    /// The latest wrecks that there is work for, in words.
    pub(super) fn wreck_news(&self, most: usize) -> String {
        let mut all: Vec<_> = self.untaken_wrecks().collect();
        all.sort_by_key(|(id, until)| (std::cmp::Reverse(*until), *id));
        let say = |(id, _): (EntityId, u64)| {
            let (port, far) = self.events_port(&self.ships.get(&id)?.state.pose).filter(|p| p.1 < NEAR_PORT)?;
            Some(format!("The {} lies wrecked {:.0} km from {}.", self.prize_name(id)?, (far / 1_000.0).max(1.0), port.name))
        };
        all.into_iter().filter_map(say).take(most).collect::<Vec<_>>().join(" ")
    }

    fn wreck_is_gone(&mut self, job: u64) {
        if let Err(e) = self.jobs.call_off(Ctx::new(TxId(rand::random()), self.now), job) {
            log("the job of a wreck", e);
        }
    }

    /// How far the crew have come with her, and where they go next.
    fn look_at_wreck(&mut self, job: u64, id: EntityId) {
        let Some(crew) = self.jobs.job(job).map(|j| j.crew.iter().map(|c| c.who).collect::<Vec<_>>()) else { return };
        let Some(her) = self.ships.get(&id) else { return };
        let (at, pose, owner) = (self.in_system(&her.state.pose), her.state.pose, her.owner);
        let there = |who: &AccountId| self.people.get(who).filter(|p| p.gone.is_none());
        let holder = self.holder_of(id);
        let sold = self.is_sold(id);
        let mut come = 0;
        if crew.iter().filter_map(there).any(|p| self.in_system(&p.pose()).distance(at) < FOUND) {
            come = 1;
        }
        if crew.iter().filter_map(there).any(|p| matches!(p.foot.frame, FrameId::Interior(s) if Some(s) == holder)) {
            come = 2;
        }
        if crew.contains(&owner) {
            come = 3;
        }
        let taken = come == 3 || self.wreck_deed_done(job, Verb::Take);
        if sold {
            // By them, but the server stopped before they were paid. Or by somebody else.
            if taken { self.wreck_deeds(job, 4) } else { self.wreck_is_gone(job) }
            return;
        }
        self.wreck_deeds(job, come);
        // To her, and once she is theirs to the nearest port.
        let spot = match self.events_port(&pose).filter(|_| taken) {
            Some((port, _)) => self.station_of(port).and_then(|s| Some((port.name.clone(), *s.pads.first()?))),
            None => self.prize_name(id).map(|n| (n, pose)),
        };
        if let Some((name, pose)) = spot {
            for who in crew {
                self.send(who, ToClient::Event(GameEvent::JobSpot { job, name: name.clone(), pose }));
            }
        }
    }

    /// She was sold at a port. Whoever took her is paid for the job as well.
    pub(super) fn wreck_sold(&mut self, id: EntityId) {
        let Some(about) = self.ships.get(&id).map(|s| number(s.item)) else { return };
        let on: Vec<_> = self.jobs.with_wrecks().filter(|j| j.about == Some(about)).map(|j| j.id).collect();
        for job in on {
            if self.wreck_deed_done(job, Verb::Take) {
                self.wreck_deeds(job, 4);
            }
        }
    }

    fn wreck_deed_done(&self, job: u64, verb: Verb) -> bool {
        let Some(j) = self.jobs.job(job) else { return false };
        let steps = self.jobs.content().def(&j.def).map_or(&[][..], |d| &d.steps);
        steps.iter().position(|s| matches!(s.goal, Goal::Do(v, ..) if v == verb)).is_some_and(|i| j.progress.get(&(i as u8)).is_some_and(|n| *n > 0))
    }

    /// Everything up to there, as some float across without clamping on first.
    fn wreck_deeds(&mut self, job: u64, come: usize) {
        for verb in DEEDS.into_iter().take(come) {
            if !self.wreck_deed_done(job, verb) {
                self.deed(job, verb, rush::WRECK);
            }
        }
    }
}
