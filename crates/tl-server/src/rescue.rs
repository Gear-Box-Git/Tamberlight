//! Ways out of trouble: hangars kept by people who have gone, passengers without a pilot, wrecks
//! that will not let anyone out, people who are lost, and dry tanks.

use super::*;
use tl_sim::ground_under;

/// Typed in chat by someone who is lost or cannot get out.
pub(super) const STUCK_WORD: &str = "/stuck";
/// A ship hardly moving, m/s, and with its middle no more than this above what it stands on, metres,
/// can be left by its outside doors even if it is not on its legs.
const LEAVE_SPEED: f64 = 1.0;
const LEAVE_HEIGHT: f64 = 8.0;
/// What a whole tank costs. Whoever has no money still gets enough for a trip.
const TANK: f64 = 200.0;
const FREE_FUEL: f64 = 0.35;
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
        let Some((id, item)) = found.next().map(|(id, s)| (*id, s.item)) else { return false };
        let pose = self.berth_outside();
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
    pub(super) fn berth_outside(&self) -> Pose {
        let free = |p: &Pose| !self.ships.values().any(|s| s.state.pose.frame == p.frame && s.state.pose.pos.distance(p.pos) < 40.0);
        (0..=self.ships.len()).map(|n| self.outside(n)).find(free).unwrap_or_else(|| self.outside(self.ships.len()))
    }

    /// Puts the ships of someone who comes back on pads again, where they were or else at home.
    pub(super) fn bring_back_ships(&mut self, who: AccountId) {
        let mine: Vec<_> = self.ships.iter().filter(|(_, s)| s.owner == who).filter_map(|(id, s)| Some((*id, s.item, s.model.clone(), s.stowed?))).collect();
        for (id, item, model, station) in mine {
            let there = self.stations.iter().position(|s| s.id == station).unwrap_or(0);
            let spot = [there, 0].into_iter().find_map(|i| {
                let spot = self.stand_on(i, item, &self.specs[&model]);
                let spot = spot.or_else(|| self.make_way(i).then(|| self.stand_on(i, item, &self.specs[&model])).flatten());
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

    /// Someone lost or shut in goes back to the flat if their ship is in its hangar, else aboard
    /// their nearest ship. What they carry stays behind.
    pub(super) fn unstick(&mut self, who: AccountId) -> Result<(), Refusal> {
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        let here = self.in_system(&me.pose());
        let mut foot = me.foot;
        let (inside, last) = (if let FrameId::Interior(ship) = me.foot.frame { Some(ship) } else { None }, me.unstuck);
        if last.is_some_and(|t| t.0 + 30 * SECOND > self.tick.0) {
            return Err(Refusal::Busy);
        }
        let mut own: Vec<_> = self.own_ships(who).map(|id| (self.in_system(&self.ships[&id].state.pose).distance(here), id)).collect();
        own.sort_by(|a, b| a.0.total_cmp(&b.0));
        let nearest = own.first().map(|o| o.1);
        let home = nearest.filter(|_| inside.is_none()).and_then(|id| self.home(self.ships[&id].item));
        if let Some(home) = home {
            foot = home;
        } else {
            let ship = inside.or(nearest).ok_or(Refusal::Gone)?;
            if !bring_in(&mut foot, ship, &self.around()) {
                return Err(Refusal::NoSpace);
            }
        }
        let ctx = Ctx::new(TxId(rand::random()), self.now);
        self.with_crates(|w, jobs, near, _| w.let_go(jobs, near, ctx, who)).map_err(|e| refusal("let go", e))?;
        let tick = self.tick;
        let p = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        foot.carrying = None;
        (p.foot, p.fell_from, p.unstuck) = (foot, None, Some(tick));
        Ok(())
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
        let mine = self.ships.iter().filter(|(_, s)| s.state.on_ground() && self.may_fly(who, s.owner) && near(s) < HOSE);
        let (id, s) = mine.min_by(|a, b| near(a.1).total_cmp(&near(b.1))).ok_or(Refusal::TooFar)?;
        let (id, tank, had) = (*id, self.specs[&s.model].fuel_capacity, s.state.fuel);
        let empty = 1.0 - had / tank;
        if empty < 0.005 {
            return Err(Refusal::NoSpace);
        }
        let price = (empty * TANK).ceil();
        let paid = price.min(self.jobs.ledger().credits(who) as f64);
        let full = (had + tank * empty * paid / price).max(tank * FREE_FUEL).min(tank);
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
fn put(s: &mut Ship, pose: Pose) {
    s.state.pose = pose;
    s.state.vel = Velocity::default();
    (s.state.landing, s.waiting) = (None, None);
    clear_burn(&mut s.state);
    s.levers = PilotInput { mode: s.state.visible.mode, gear_down: true, ..PilotInput::default() };
}
