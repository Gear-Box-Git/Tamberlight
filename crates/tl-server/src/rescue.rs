//! Ways out of trouble: hangars kept by people who have gone, passengers without a pilot, wrecks
//! that will not let anyone out, and dry tanks.

use super::*;
use tl_sim::ground_under;

/// A ship hardly moving, m/s, and with its middle no more than this above what it stands on, metres,
/// can be left by its outside doors even if it is not on its legs.
const LEAVE_SPEED: f64 = 1.0;
const LEAVE_HEIGHT: f64 = 8.0;
/// What a whole tank costs. Whoever has no money still gets `TRIP_FUEL`.
pub(super) const TANK: f64 = 200.0;
/// Lower than this a ship is about to land, metres.
const LANDING: f64 = 12.0;
/// A pump reaches this far, metres.
const HOSE: f64 = 150.0;

impl<S: Storage> Game<S> {
    /// Whether people can walk out of a ship here: it is on its legs, or it lies still near a floor.
    pub(super) fn can_leave(&self, s: &Ship) -> bool {
        let st = &s.state;
        if st.on_ground() {
            return true;
        }
        let env = self.world.sample(&st.pose, self.tick);
        let still = st.vel.linear.distance(env.rest) < LEAVE_SPEED && st.burn.is_none_or(|b| b.elapsed.is_none());
        still && ground_under(&self.world, &st.pose, self.tick).is_some_and(|g| g.height < LEAVE_HEIGHT)
    }

    /// Whether someone aboard may take the controls of a ship that is not theirs: it is in flight,
    /// nobody is flying it, and nobody who may is aboard. `end_loans` has them give it back.
    pub(super) fn must_fly(&self, who: AccountId, id: EntityId) -> bool {
        let Some(s) = self.ships.get(&id) else { return false };
        let aboard = |p: &Person| p.gone.is_none() && p.foot.frame == FrameId::Interior(id);
        self.people.get(&who).is_some_and(aboard)
            && !self.can_leave(s)
            && !self.people.iter().any(|(a, p)| *a != who && aboard(p) && self.may_fly(*a, s.owner))
    }

    /// Whether nobody would miss this ship from its pad: its owner has gone and nobody is aboard.
    fn left_behind(&self, id: EntityId, s: &Ship) -> bool {
        !self.people.contains_key(&s.owner) && s.was.down && !self.people.values().any(|p| p.foot.frame == FrameId::Interior(id))
    }

    /// Frees a pad by moving one ship whose owner has gone to a berth outside. It comes back when
    /// its owner does. Whether one was found.
    pub(super) fn make_way(&mut self, station: usize) -> bool {
        let st = &self.stations[station];
        let mut found = self.ships.iter().filter(|(id, s)| st.pad_under(&self.world, &s.state.pose, self.tick).is_some() && self.left_behind(**id, s));
        let Some((id, item, model)) = found.next().map(|(id, s)| (*id, s.item, &s.model)) else { return false };
        let pose = self.berth_outside(&self.specs[model]);
        for st in &mut self.stations {
            st.tower.left(item);
        }
        let Some(s) = self.ships.get_mut(&id) else { return false };
        put(s, pose);
        (s.at, s.stowed) = (None, Some(self.stations[station].id));
        s.was.down = false;
        s.doors = CabinDoors::default();
        self.record_place(id, None);
        true
    }

    /// The first berth outside with nothing near it.
    pub(super) fn berth_outside(&self, spec: &ShipSpec) -> Pose {
        let half = |s: &ShipSpec| s.size.max_element() * 0.5;
        let near = |s: &Ship, p: &Pose| s.state.pose.frame == p.frame && s.state.pose.pos.distance(p.pos) < (half(&self.specs[&s.model]) + half(spec)).max(40.0);
        let free = |p: &Pose| !self.ships.values().any(|s| near(s, p));
        // The largest ship keeps some thirty of these from others.
        let last = (self.ships.len() + 1) * 64;
        (0..=last).map(|n| self.outside(n)).find(free).unwrap_or_else(|| self.outside(last))
    }

    /// Puts the ships of someone who comes back on pads again, where they were or else at home.
    pub(super) fn bring_back_ships(&mut self, who: AccountId) {
        let mine: Vec<_> = self.ships.iter().filter(|(_, s)| s.owner == who).filter_map(|(id, s)| Some((*id, s.item, s.model.clone(), s.stowed?))).collect();
        for (id, item, model, station) in mine {
            let there = self.stations.iter().position(|s| s.id == station).unwrap_or(0);
            let spot = [there, 0].into_iter().find_map(|i| {
                let spot = self.stand_on(i, item, &self.specs[&model]);
                let spot = spot.or_else(|| (self.stations[i].takes(&self.specs[&model]) && self.make_way(i)).then(|| self.stand_on(i, item, &self.specs[&model])).flatten());
                Some((i, spot?))
            });
            let Some((i, pose)) = spot else { continue }; // full of people who are here: still outside
            let pad = self.stations[i].pad_under(&self.world, &pose, self.tick);
            let Some(s) = self.ships.get_mut(&id) else { continue };
            put(s, pose);
            (s.at, s.stowed) = (Some(i), None);
            s.was.down = true;
            if let Some(pad) = pad {
                self.stations[i].park(item, pad);
            }
            self.record_place(id, Some(i));
        }
    }

    /// Once a second: a pad for whoever waits, and a place to land for whoever was cleared too far
    /// away to use it.
    pub(super) fn help_arrivals(&mut self) {
        for i in 0..self.stations.len() {
            let waits = self.ships.values().any(|s| s.queued == Some(i));
            if waits {
                self.make_way(i); // the tower tells the first in the queue when it next looks
            }
            let frame = self.stations[i].target_frame();
            for s in self.ships.values_mut() {
                if s.state.landing.is_none() && s.at != Some(i) && s.state.pose.frame == frame && s.state.burn.is_none_or(|b| b.elapsed.is_none()) {
                    if let Some(pad) = self.stations[i].tower.pad(s.item) {
                        s.state.landing = self.stations[i].target(pad);
                    }
                }
            }
        }
    }

    /// Crates do not stay under the feet of a ship that lands. Whoever left them there finds them beside.
    pub(super) fn clear_landings(&mut self) {
        let low = |s: &&Ship| !s.was.down && s.state.visible.gear > 0.5 && ground_under(&self.world, &s.state.pose, self.tick).is_some_and(|g| g.height < LANDING);
        let feet = |s: &Ship| {
            let p = s.state.pose;
            (p.frame, p.up(), self.specs[&s.model].gear.feet.iter().map(|f| p.pos + p.rot * *f).collect::<Vec<_>>())
        };
        let coming: Vec<_> = self.ships.values().filter(low).map(feet).collect();
        for (frame, up, feet) in coming {
            self.with_crates(|w, _, near, _| w.make_way(near, frame, up, &feet));
        }
    }

    /// Whether a ship lies still at an outpost, as close as the moon it is on turns. Most have no tower, and
    /// not all have a pump, so one that is stuck there or short of fuel has only the tow.
    pub(super) fn by_an_outpost(&self, s: &ShipState) -> bool {
        s.burn.is_none() && tl_sim::scene().iter().filter(|b| b.is_outpost()).any(|b| {
            let there = self.world.change_frame(&s.pose, &s.vel, b.pose.frame, self.tick);
            there.is_some_and(|(p, v)| p.pos.length() < TOW_STUCK && v.linear.length() < STILL)
        })
    }

    /// Fills the tank of the nearest ship of theirs that stands within reach of a pump.
    pub(super) fn fill_up(&mut self, who: AccountId, target: EntityId, name: &str) -> Result<(), Refusal> {
        let i = self.building(target).ok_or(Refusal::Invalid)?;
        let (built, me) = (self.doors.get(i).ok_or(Refusal::Invalid)?.0, self.people.get(&who).ok_or(Refusal::Gone)?);
        let point = built.place.point(name).ok_or(Refusal::Invalid)?;
        let here = self.inside(built, &me.pose()).ok_or(Refusal::TooFar)?;
        if here.distance(point.at) > point.radius + SLACK {
            return Err(Refusal::TooFar);
        }
        let at = self.in_system(&me.pose());
        let near = |s: &Ship| self.in_system(&s.state.pose).distance(at);
        let mine = self.ships.iter().filter(|(_, s)| s.state.on_ground() && self.may_fly(who, s.owner) && self.may_take(s.owner, who) && near(s) < HOSE);
        let (id, s) = mine.min_by(|a, b| near(a.1).total_cmp(&near(b.1))).ok_or(Refusal::TooFar)?;
        let (id, tank, had) = (*id, self.specs[&s.model].fuel_capacity, s.state.fuel);
        let empty = 1.0 - had / tank;
        if empty < 0.005 {
            return Err(Refusal::NoSpace);
        }
        let price = (empty * TANK).ceil();
        let paid = price.min(self.jobs.ledger().credits(who) as f64);
        let full = (had + tank * empty * paid / price).max(tank * TRIP_FUEL).min(tank);
        self.ships.get_mut(&id).ok_or(Refusal::Gone)?.state.fuel = full;
        // Paid and filled in one save.
        let mut ctx = Ctx::new(TxId(rand::random()), self.now);
        ctx.records.push(self.ship_record(&self.ships[&id]));
        if let Err(e) = self.jobs.fine(ctx, who, paid as i64) {
            if let Some(s) = self.ships.get_mut(&id) {
                s.state.fuel = had;
            }
            return Err(refusal("fuel", e));
        }
        Ok(())
    }
}

/// Whether a terminal is a fuel pump. The hangar's own desk for the ship is one too.
pub(super) fn is_pump(name: &str) -> bool {
    name.starts_with("term_fuel") || name == "term_ship"
}

/// Sets a ship down somewhere as it is, at rest.
pub(super) fn put(s: &mut Ship, pose: Pose) {
    s.state.pose = pose;
    s.state.vel = Velocity::default();
    (s.state.landing, s.waiting) = (None, None);
    clear_burn(&mut s.state);
    s.levers = PilotInput { mode: s.state.visible.mode, gear_down: true, ..PilotInput::default() };
}
