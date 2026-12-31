//! The doors of ships and the air behind them. `tl_sim::air` has the rules; this says when a door may
//! open to the outside, and tells players.
//!
//! Players hear of all this as `PointChanged` on the ship: a door by its name, `air_<room>` with the
//! pressure from 0 to 1, `wait_<door>` with 1 while a door waits for the pressure to match and 0
//! after, and `warn_<door>`, only to whoever asked, for a door that would empty a big room.

use super::*;
use tl_sim::{air::{air_outside, Asked}, cabin::CabinDoor, ground_under};

/// Below this there is as good as no air outside.
const SPACE: f64 = 0.1;
/// This near the ground a ship in flight keeps its outside doors shut, metres.
const LOW: f64 = 200.0;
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

impl<S: Storage> Game<S> {
    /// How much air there is outside a ship. On a port, the station's own.
    fn air_beyond(&self, s: &Ship) -> f64 {
        if s.port().is_some() { 1.0 } else { air_outside(&self.world, &s.state.pose, self.tick) }
    }

    /// Whether an outside door may be open now: people can walk out, or the ship drifts in space.
    fn may_open_out(&self, s: &Ship, door: &str, outside: f64) -> bool {
        s.may_open(door)
            || self.can_leave(s)
            || outside < SPACE
                && s.state.burn.is_none_or(|b| b.elapsed.is_none())
                && ground_under(&self.world, &s.state.pose, self.tick).is_none_or(|g| g.height > LOW)
    }

    pub(super) fn ask_ship_door(&mut self, who: AccountId, id: EntityId, door: &CabinDoor) -> Result<(), Refusal> {
        let ship = &self.ships[&id];
        let cabin = cabin(&ship.model).ok_or(Refusal::Invalid)?;
        let outside = self.air_beyond(ship);
        if ship.doors.heading(&door.name) == 0.0 && door.is_outer() && !self.may_open_out(ship, &door.name, outside) {
            return Err(Refusal::NotAllowed);
        }
        let was = self.ship_doors(id);
        let ship = self.ships.get_mut(&id).ok_or(Refusal::Gone)?;
        if ship.air.ask(cabin, &mut ship.doors, door, outside) == Asked::Warned {
            let point = format!("warn_{}", door.name);
            self.send(who, ToClient::Event(GameEvent::PointChanged { target: id, point, open: 1.0 }));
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
        let (was, outside) = (self.ship_doors(id), self.air_beyond(s));
        let s = self.ships.get_mut(&id).expect("just seen");
        // They know what is behind it, so being warned does not stop them.
        if s.air.ask(cabin, &mut s.doors, door, outside) == Asked::Warned {
            s.air.ask(cabin, &mut s.doors, door, outside);
        }
        self.tell_ship_doors(id, was);
    }

    /// What players know of a ship's doors and air.
    fn ship_doors(&self, id: EntityId) -> BTreeMap<String, f32> {
        let s = &self.ships[&id];
        let Some(cabin) = cabin(&s.model) else { return BTreeMap::new() };
        let doors = cabin.doors.iter().map(|d| (d.name.clone(), s.doors.heading(&d.name) as f32));
        let waits = cabin.doors.iter().map(|d| (format!("wait_{}", d.name), f32::from(u8::from(s.air.waiting().any(|w| w == d.name)))));
        // In steps, so that a change is told now and then; full and empty are told as they are.
        let air = s.air.rooms(cabin).map(|(r, p)| (format!("air_{r}"), if p >= 1.0 { 1.0 } else if p < 0.02 { 0.0 } else { ((p / STEP).ceil() * STEP).min(1.0 - STEP / 2.0) as f32 }));
        doors.chain(waits).chain(air).collect()
    }

    fn tell_ship_doors(&mut self, id: EntityId, was: BTreeMap<String, f32>) {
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
            let outside = self.air_beyond(s);
            let (mut doors, mut air) = (s.doors.clone(), s.air.clone());
            // Taking off shuts whatever leads outside, and so does leaving a port.
            let left = s.was.docked && s.port().is_none();
            for d in cabin.doors.iter().filter(|d| d.is_outer() && (left || !self.may_open_out(s, &d.name, outside))) {
                air.forget(&d.name);
                if s.doors.heading(&d.name) > 0.0 {
                    doors.set(&d.name, false);
                }
            }
            let people: Vec<DVec3> = self.people.values().filter_map(|p| self.aboard(&p.pose(), id, s)).chain(self.fight.iter().flat_map(|f| f.crew(id)).map(|(_, f)| f.foot.pos)).collect();
            doors.step(cabin, TICK_DT, |b| people.iter().any(|p| person_in_way(b, *p)) || self.crate_in_way(FrameId::Interior(id), |c| c, b));
            air.step(cabin, &mut doors, outside, TICK_DT);
            let s = self.ships.get_mut(&id).expect("just seen");
            (s.doors, s.air) = (doors, air);
            self.tell_ship_doors(id, was);
        }
        self.ships.values_mut().for_each(|s| s.was.docked = s.port().is_some());
    }
}
