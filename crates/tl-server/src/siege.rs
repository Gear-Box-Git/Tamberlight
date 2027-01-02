//! Events away from the ports: what players bring there is taken in, and the raiders who come for it are flown.
//! What is on, what counts and how it ends is in `crate::events`. Nothing here is saved: after a restart the
//! raiders who are left come again, once somebody is there to meet them.

use super::*;

/// Raiders come while a player's ship is this near, metres, and go home once none is within the second.
const NEAR: (f64, f64) = (25_000.0, 50_000.0);
/// Raiders start at least this far from every player, metres.
const CLEAR: f64 = 4_000.0;
/// Whoever is this near their crates is there to hand them over, metres.
const BY: f64 = 150.0;

impl<S: Storage> Game<S> {
    /// Once a second.
    pub(super) fn step_sieges(&mut self) {
        let Some(events) = self.deals.as_ref().and_then(|d| d.events()) else { return };
        if !self.sieges && events.afield().next().is_none() {
            return;
        }
        // Where, how many are left to beat, and who they are.
        let on: Vec<_> = events.afield().map(|(g, l, ships, mark)| (g.clone(), mark, l.done() as usize, (l.goal - l.done()).max(0) as usize, ships.to_vec())).collect();
        let quiet: Vec<_> = events.grounds().filter(|(_, mark)| on.iter().all(|o| o.1 != *mark)).map(|(g, mark)| (g.clone(), mark)).collect();
        self.sieges = false;
        for (ground, mark) in quiet {
            self.send_home(&ground, mark);
        }
        for (ground, mark, done, left, ships) in on {
            if ships.is_empty() {
                self.take_in_at(&ground);
                self.send_home(&ground, mark);
            } else {
                self.besiege(&ground, mark, &ships, done, left);
            }
        }
    }

    /// Metres from a ground to each player's ship that is out in the world, and whether raiders leave her be.
    fn ships_by(&self, ground: &crate::events::Ground) -> Vec<(EntityId, f64, bool)> {
        let (Some(b), Some(c)) = (ground.here(), &self.combat) else { return Vec::new() };
        let there = self.in_system(&b.pose);
        self.ships.iter().filter(|(_, s)| !s.in_store()).map(|(id, s)| (*id, self.in_system(&s.state.pose).distance(there), c.is_spared(*id))).collect()
    }

    /// As many at a time as there are ships to meet them. Those who were beaten do not come again.
    fn besiege(&mut self, ground: &crate::events::Ground, mark: u64, ships: &[String], done: usize, left: usize) {
        let by = self.ships_by(ground);
        // Beginners are not fought over, but a fight that others have is there for them to see.
        let near = by.iter().filter(|(_, far, spared)| *far < NEAR.0 && !spared).count();
        if near == 0 {
            return self.send_home(ground, mark);
        }
        self.sieges = true;
        let (Some(b), Some(combat)) = (ground.here(), &self.combat) else { return };
        if left == 0 || combat.running(mark) {
            return;
        }
        let kinds: Vec<&str> = (done..done + near.min(left)).map(|i| ships[i % ships.len()].as_str()).collect();
        // From the first side on which nobody is in their way.
        let others: Vec<DVec3> = by.iter().map(|(id, ..)| self.in_system(&self.ships[id].state.pose)).collect();
        let sides = [DVec3::NEG_Z, DVec3::X, DVec3::NEG_X, DVec3::Y, DVec3::Z, DVec3::NEG_Y];
        let clear = |p: &Pose| others.iter().map(|o| o.distance(self.in_system(p))).fold(f64::INFINITY, f64::min);
        let from = sides.map(|s| b.out(s * ground.from, DQuat::IDENTITY));
        let Some(at) = from.iter().find(|p| clear(p) > CLEAR) else { return };
        let next = &mut self.next_id;
        let combat = self.combat.as_mut().expect("just seen");
        combat.gang(&self.world, mark, &kinds, at, 300.0, &mut || {
            *next += 1;
            EntityId(*next - 1)
        });
    }

    /// Once no player is near enough to see them go.
    fn send_home(&mut self, ground: &crate::events::Ground, mark: u64) {
        if self.ships_by(ground).iter().any(|(_, far, _)| *far < NEAR.1) {
            self.sieges = true;
        } else if let Some(c) = &mut self.combat {
            c.stop(mark);
        }
    }

    /// People come to a ship that stands there with a way in, and carry out what they need of it: one crate a
    /// second, and only from somebody who is there.
    fn take_in_at(&mut self, ground: &crate::events::Ground) {
        let Some(b) = ground.here() else { return };
        let Some(good) = self.deals.as_ref().and_then(|d| d.wanted_at(&ground.place)) else { return };
        let (middle, half) = (DVec3::from(ground.hands.0), DVec3::from(ground.hands.1));
        let inside = |p: &Pose| p.frame == b.pose.frame && (b.pose.rot.inverse() * (p.pos - b.pose.pos) - middle).abs().cmple(half).all();
        let open = |s: &&Ship| !s.in_store() && inside(&s.state.pose) && s.state.is_down() && s.way_open();
        let ships: Vec<_> = self.ships.values().filter(open).map(|s| (s.item, self.in_system(&s.state.pose))).collect();
        if ships.is_empty() {
            return;
        }
        let content = self.jobs.content();
        let theirs = |(item, at): (ItemId, DVec3)| {
            let owner = self.jobs.ledger().holder(item)?.owner;
            let here = self.people.get(&owner).is_some_and(|p| p.gone.is_none() && self.in_system(&p.pose()).distance(at) < BY);
            let info = self.jobs.item(item).filter(|i| here && !i.listed)?;
            matches!(&info.kind, ItemKind::Crate { good: g, job: None } if content.traded(g) == good).then_some((item, owner))
        };
        let aboard = ships.iter().flat_map(|(ship, at)| self.jobs.ledger().items_at(&tl_ledger::Place::Ship(*ship)).map(|i| (i, *at)).collect::<Vec<_>>());
        let Some((item, who)) = aboard.filter_map(theirs).min_by_key(|c| c.0) else { return };
        let now = self.now;
        let done = self.with_deals(|d, jobs, town| d.hand_over(jobs, &ground.place, who, item, crate::deals::Town::tax(town, who), now));
        if let Some(Err(e)) = done {
            log("taking in what was brought", e);
        }
    }
}
