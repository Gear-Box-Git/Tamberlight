//! The doors of ships and the air behind them. `tl_sim::air` has the rules; this says when a door may
//! open to the outside, and tells players.
//!
//! Players hear of all this as `PointChanged` on the ship: a door by its name, `air_<room>` with the
//! pressure from 0 to 1, `wait_<door>` with 1 while a door waits for the pressure to match and 0
//! after, and `warn_<door>`, only to whoever asked: 1 for a door that would empty a big room, 2 for one
//! that opens while a long burn would leave them behind.

use super::*;
use tl_sim::{air::{air_outside, can_float, Asked}, cabin::CabinDoor};

/// Whoever is still in an open doorway after flying home this long is helped over the sill, seconds.
const SQUEEZE: u64 = 4;
/// A burn this much faster than the ship's ordinary speed leaves people outside behind, m/s.
const PULLS_AWAY: f64 = 20.0;
/// The dock crew opens a ship only where there is at least this much air, of what a port has.
const BREATHES: f64 = 0.5;
/// Players hear of the air in a room when it has changed by this much.
const STEP: f64 = 0.1;

/// The air of a ship as it was saved. `missing` lists the rooms that were not full.
pub(super) fn filled(model: &str, missing: &[(String, f64)]) -> Air {
    let Some(cabin) = cabin(model) else { return Air::default() };
    let mut air = Air::new(cabin);
    missing.iter().for_each(|(room, p)| air.set(cabin, room, *p));
    air
}

pub(super) fn missing(s: &Ship) -> Vec<(String, f64)> {
    let rooms = cabin(&s.model).into_iter().flat_map(|c| s.air.rooms(c));
    rooms.filter(|(_, p)| *p < 1.0).map(|(room, p)| (room.to_owned(), p)).collect()
}

impl Ship {
    /// How much air there is outside her. On a port, the station's own.
    pub(super) fn air_beyond(&self, world: &World, tick: Tick) -> f64 {
        if self.port().is_some() { 1.0 } else { air_outside(world, &self.state.pose, tick) }
    }
}

impl<S: Storage> Game<S> {
    /// The air behind a ship's outer doors. A patrol's collar holds it in.
    fn air_by_doors(&self, s: &Ship) -> f64 {
        if self.rounds.collars.values().any(|c| c.0 == s.item) { 1.0 } else { s.air_beyond(&self.world, self.tick) }
    }

    /// Whether an outside door may be open now: people can walk out, or float beside her.
    fn may_open_out(&self, s: &Ship, door: &str) -> bool {
        s.may_open(door)
            || self.can_leave(s)
            // At a port only its own door has air behind it.
            || !s.state.held && cabin(&s.model).is_some_and(|c| can_float(&self.world, &s.state.pose, c.reach, self.tick))
    }

    pub(super) fn ask_ship_door(&mut self, who: AccountId, id: EntityId, door: &CabinDoor) -> Result<(), Refusal> {
        if let Some(done) = self.cut_door(who, id, door) {
            return done;
        }
        let ship = &self.ships[&id];
        let cabin = cabin(&ship.model).ok_or(Refusal::Invalid)?;
        let outside = self.air_by_doors(ship);
        if ship.doors.heading(&door.name) == 0.0 && door.is_outer() && !self.may_open_out(ship, &door.name) {
            return Err(Refusal::NotAllowed);
        }
        let was = self.ship_doors(id);
        let ship = self.ships.get_mut(&id).ok_or(Refusal::Gone)?;
        let burns = ship.state.burn.is_some_and(|b| b.elapsed.is_some());
        if ship.air.ask(cabin, &mut ship.doors, door, outside, burns) == Asked::Warned {
            let (point, open) = (format!("warn_{}", door.name), if burns { 2.0 } else { 1.0 });
            self.send(who, ToClient::Event(GameEvent::PointChanged { target: id, point, open }));
        }
        self.tell_ship_doors(id, was);
        Ok(())
    }

    /// Someone of a ship's own crew, all of them in suits, wants an inside door open.
    pub(super) fn crew_opens(&mut self, id: EntityId, name: &str) {
        let Some(s) = self.ships.get(&id) else { return };
        let Some((cabin, door)) = cabin(&s.model).and_then(|c| Some((c, c.door(name)?))) else { return };
        if door.is_outer() || s.doors.heading(name) > 0.0 || s.air.waiting().any(|w| w == name) {
            return;
        }
        let (was, outside) = (self.ship_doors(id), self.air_by_doors(s));
        let burns = s.state.burn.is_some_and(|b| b.elapsed.is_some());
        let s = self.ships.get_mut(&id).expect("just seen");
        // They know what is behind it, so being warned does not stop them.
        if s.air.ask(cabin, &mut s.doors, door, outside, burns) == Asked::Warned {
            s.air.ask(cabin, &mut s.doors, door, outside, burns);
        }
        self.tell_ship_doors(id, was);
    }

    /// A patrol's officers come and go by this outer door, sealed to their own ship. Once a second.
    pub(super) fn step_collars(&mut self) {
        let wanted = self.fight.as_ref().map(|f| f.collars()).unwrap_or_default();
        for (id, door, _) in &wanted {
            if let Some(s) = self.ships.get(id) {
                self.rounds.collars.insert(*id, (s.item, door.clone()));
            }
        }
        let all: Vec<_> = self.rounds.collars.iter().map(|(id, c)| (*id, c.1.clone())).collect();
        for (id, door) in all {
            let open = wanted.iter().any(|w| w.0 == id && w.2);
            // The seal stays until the door is shut, or her air would go.
            if self.ships.get(&id).is_none_or(|s| !open && s.doors.open(&door) <= 0.0 && s.doors.heading(&door) == 0.0) {
                self.rounds.collars.remove(&id);
                continue;
            }
            let was = self.ship_doors(id);
            self.ships.get_mut(&id).expect("just seen").doors.set(&door, open);
            self.tell_ship_doors(id, was);
        }
    }

    /// The dock crew wants a ship open to carry crates in or out, or shut again. They open no outside door where
    /// there is no air, because people may be aboard without a helmet. False if it stays as it is.
    pub(super) fn dock_door(&mut self, id: EntityId, name: &str, open: bool) -> bool {
        let Some(s) = self.ships.get(&id) else { return false };
        let Some((cabin, door)) = cabin(&s.model).and_then(|c| Some((c, c.door(name)?))) else { return false };
        let outside = s.air_beyond(&self.world, self.tick);
        if (s.doors.heading(name) > 0.0) == open || s.air.waiting().any(|w| w == name) {
            return true;
        }
        if open && door.is_outer() && (outside < BREATHES || !self.may_open_out(s, name)) {
            return false;
        }
        let was = self.ship_doors(id);
        let s = self.ships.get_mut(&id).expect("just seen");
        // The air is the same on both sides, so there is nothing to be warned of.
        s.air.ask(cabin, &mut s.doors, door, outside, false);
        self.tell_ship_doors(id, was);
        true
    }

    /// A long burn moves only the ship and what is inside. Whoever is out on the hull keeps the ordinary
    /// speed she had, so she is gone in a moment.
    pub(super) fn leave_behind(&mut self) {
        for p in self.people.values_mut() {
            let beside = if let FrameId::Beside(ship) = p.foot.frame { Some(ship) } else { None };
            // Or just out of a door, with the ship's speed.
            let left = p.fell_from.filter(|_| p.foot.frame == FrameId::System).map(|f| f.0);
            let Some(s) = beside.or(left).and_then(|ship| self.ships.get(&ship)) else { continue };
            let Some(drift) = s.state.burn.and_then(|b| b.elapsed.map(|t| b.drift(t))) else { continue };
            if s.state.vel.linear.distance(drift) < PULLS_AWAY {
                continue;
            }
            let (foot, at) = (&mut p.foot, s.state.pose);
            if beside.is_none() {
                if foot.vel.distance(drift) > foot.vel.distance(s.state.vel.linear) {
                    foot.vel = drift;
                }
                continue;
            }
            (foot.frame, foot.pos, foot.basis) = (at.frame, at.pos + at.rot * foot.pos - (s.state.vel.linear - drift) * TICK_DT, (at.rot * foot.basis).normalize());
            (foot.vel, foot.floor_vel, foot.holding, foot.carrier) = (drift, DVec3::ZERO, false, None);
        }
    }

    /// Doors open by themselves for whoever has flown home to them.
    pub(super) fn let_home(&mut self) {
        let waits = |(who, p): (&AccountId, &Person)| {
            let FrameId::Beside(ship) = p.foot.frame else { return None };
            let s = self.ships.get(&ship).filter(|_| p.homing.is_some())?;
            let door = cabin(&s.model)?.waits_at(&s.doors, p.foot.centre())?;
            let asked = s.air.waiting().any(|w| w == door.name);
            (!asked).then_some((*who, ship, door))
        };
        let all: Vec<_> = self.people.iter().filter_map(waits).collect();
        // A steep ramp with a low roof over it is a tight fit, and a ship that turns makes it tighter.
        let within = |p: &Person| {
            let FrameId::Beside(ship) = p.foot.frame else { return None };
            let s = self.ships.get(&ship).filter(|_| p.homing.is_some())?;
            cabin(&s.model)?.in_doorway(&s.doors, p.foot.centre()).then_some(ship)
        };
        let doorway: Vec<_> = self.people.iter().map(|(who, p)| (*who, within(p), p.at_door)).filter(|(_, now, was)| now.is_some() || was.is_some()).collect();
        for (who, now, was) in doorway {
            let since = now.map(|_| was.unwrap_or(self.tick));
            let mut foot = self.people[&who].foot;
            let stuck = now.filter(|_| since.is_some_and(|t| t.0 + SQUEEZE * SECOND <= self.tick.0));
            let helped = stuck.is_some_and(|ship| tl_sim::step_in(&mut foot, ship, &self.around()));
            if let Some(p) = self.people.get_mut(&who) {
                (p.foot, p.at_door) = (foot, since.filter(|_| !helped));
            }
        }
        for (who, ship, door) in all {
            // Asked for twice where that takes a warning first.
            let waiting = |g: &Self| g.ships[&ship].air.waiting().any(|w| w == door.name) || g.ships[&ship].doors.heading(&door.name) > 0.0;
            for _ in 0..2 {
                if !waiting(self) && self.ask_ship_door(who, ship, door).is_err() {
                    break;
                }
            }
        }
    }

    /// What players know of a ship's doors and air.
    pub(super) fn ship_doors(&self, id: EntityId) -> BTreeMap<String, f32> {
        let s = &self.ships[&id];
        let Some(cabin) = cabin(&s.model) else { return BTreeMap::new() };
        let doors = cabin.doors.iter().map(|d| (d.name.clone(), s.doors.heading(&d.name) as f32));
        let waits = cabin.doors.iter().map(|d| (format!("wait_{}", d.name), f32::from(u8::from(s.air.waiting().any(|w| w == d.name)))));
        // In steps, so that a change is told now and then; full and empty are told as they are.
        let air = s.air.rooms(cabin).map(|(r, p)| (format!("air_{r}"), if p >= 1.0 { 1.0 } else if p < 0.02 { 0.0 } else { ((p / STEP).ceil() * STEP).min(1.0 - STEP / 2.0) as f32 }));
        doors.chain(waits).chain(air).collect()
    }

    pub(super) fn tell_ship_doors(&mut self, id: EntityId, was: BTreeMap<String, f32>) {
        for (point, open) in self.ship_doors(id) {
            if was.get(&point) != Some(&open) {
                self.send_seen(id, GameEvent::PointChanged { target: id, point, open });
            }
        }
    }

    pub(super) fn move_ship_doors(&mut self) {
        let busy = self.ships.iter().filter(|(_, s)| s.doors.not_shut().next().is_some() || !s.air.at_rest());
        let ids: Vec<_> = busy.map(|(id, _)| *id).collect();
        for id in ids {
            let s = &self.ships[&id];
            let Some(cabin) = cabin(&s.model) else {
                continue;
            };
            let was = self.ship_doors(id);
            let outside = self.air_by_doors(s);
            let (mut doors, mut air) = (s.doors.clone(), s.air.clone());
            // Taking off shuts whatever leads outside, and so does leaving a port.
            let left = s.was.docked && s.port().is_none();
            for d in cabin.doors.iter().filter(|d| d.is_outer() && (left || !self.may_open_out(s, &d.name))) {
                air.forget(&d.name);
                if s.doors.heading(&d.name) > 0.0 {
                    doors.set(&d.name, false);
                }
            }
            let people: Vec<DVec3> = self.people.values().filter_map(|p| self.aboard(&p.pose(), id, s)).chain(self.fight.iter().flat_map(|f| f.crew(id).chain(f.officers(id))).map(|(_, f)| f.foot.pos)).collect();
            doors.step(cabin, TICK_DT, |b| people.iter().any(|p| person_in_way(b, *p)) || self.crate_in_way(FrameId::Interior(id), |c| c, b));
            air.step(cabin, &mut doors, outside, TICK_DT);
            let s = self.ships.get_mut(&id).expect("just seen");
            (s.doors, s.air) = (doors, air);
            self.tell_ship_doors(id, was);
        }
        self.ships.values_mut().for_each(|s| s.was.docked = s.port().is_some());
    }
}
