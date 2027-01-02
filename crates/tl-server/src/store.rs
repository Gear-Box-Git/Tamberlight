//! Ships that are not out. A port has a store under it with room for any number of them, so its
//! hangars are only taken by ships that someone is using. A ship in the store is nowhere that anybody
//! could see, hit or reach. Everything in it stays as it was, and it is saved like any other.
//!
//! It goes in when others wait for a hangar and nobody is with it, and comes up when its owner calls it
//! (`calls.rs`). docs/HANGARS.md has the whole of it.

use super::*;
use tl_jobs::Need;
use tl_sim::{pad_list, ride};

/// Where ships in the store are, as far as numbers go: under the star, further than anything can fly.
const SHELF: Pose = Pose { frame: FrameId::System, pos: DVec3::new(0.0, -1e11, 0.0), rot: DQuat::IDENTITY };
/// A ship whose owner is about is left in its hangar for this long with nobody near it, seconds.
const KEPT: u64 = 180;
/// Anyone else standing about in a hangar that a ship is to come up in has this long to go, seconds.
const MOVE_ON: u64 = 20;

#[derive(Default)]
pub(super) struct Store {
    /// Ships on pads with nobody near, and since when.
    alone: BTreeMap<EntityId, Tick>,
    /// The ship each player called last, whose hangar the lifts take them to.
    called: BTreeMap<AccountId, ItemId>,
    /// Hangars that somebody is in the way in, and since when.
    blocked: BTreeMap<(usize, u16), Tick>,
}

impl Ship {
    pub(super) fn in_store(&self) -> bool {
        self.stowed.is_some()
    }
}

impl<S: Storage> Game<S> {
    /// Puts a ship of someone's into the store of a port, whether it is new or stands somewhere. False
    /// if it cannot go there: somebody is aboard, or it is not a ship.
    pub fn store_ship(&mut self, item: ItemId, station: u16) -> bool {
        let Some(i) = self.stations.iter().position(|s| s.id == station) else { return false };
        if self.ship(item).is_none() {
            if let Err(e) = self.add_ship(item, None) {
                log("a new ship for the store", e);
            }
        }
        let Some((id, _)) = self.ship(item) else { return false };
        self.put_away(id, i)
    }

    /// A ship that is about to be set down somewhere by hand, as tests do, is not in the store any more.
    pub fn take_out_of_store(&mut self, item: ItemId) {
        if let Some(s) = self.ships.values_mut().find(|s| s.item == item) {
            s.stowed = None;
        }
    }

    /// The port and pad of the hangar someone's ship stands in: of the one they called last, if they have
    /// several out. The lifts take them there.
    pub fn bay_of(&self, who: AccountId) -> Option<(u16, u16)> {
        self.bays_of(who).first().copied()
    }

    /// The same at one port.
    pub(super) fn bay_at(&self, who: AccountId, station: u16) -> Option<u16> {
        self.bays_of(who).iter().find(|b| b.0 == station).map(|b| b.1)
    }

    fn bays_of(&self, who: AccountId) -> Vec<(u16, u16)> {
        let called = self.store.called.get(&who);
        let bay = |s: &Ship| {
            let st = &self.stations[s.at.filter(|_| s.was.down)?];
            let pad = st.pad_under(&self.world, &s.state.pose, self.tick)?;
            pad_list(st.id).get(usize::from(pad))?.bay.map(|_| (st.id, pad))
        };
        let mut own: Vec<_> = self.ships.values().filter(|s| !s.lent && (s.owner == who || self.using.get(&who) == Some(&s.item))).filter_map(|s| Some((Some(&s.item) != called, s.item, bay(s)?))).collect();
        own.sort_unstable();
        own.into_iter().map(|o| o.2).collect()
    }

    pub(super) fn called_ship(&mut self, who: AccountId, item: ItemId) {
        self.store.called.insert(who, item);
    }

    pub(super) fn with_people(&self, id: EntityId) -> bool {
        self.people.values().any(|p| p.foot.frame == FrameId::Interior(id) || p.foot.frame == FrameId::Beside(id))
    }

    /// Takes a ship that nobody is in below.
    pub(super) fn put_away(&mut self, id: EntityId, station: usize) -> bool {
        if self.with_people(id) || self.ships.get(&id).is_none_or(|s| s.lent || s.in_store()) {
            return false;
        }
        let Some(s) = self.ships.get_mut(&id) else { return false };
        let item = s.item;
        put(s, SHELF);
        (s.at, s.stowed, s.queued) = (None, Some(self.stations[station].id), None);
        s.was = Was { down: true, ..Was::default() };
        s.doors = CabinDoors::default();
        for st in &mut self.stations {
            st.tower.left(item);
        }
        self.store.alone.remove(&id);
        // In the books it is still at the port.
        self.record_place(id, Some(station));
        true
    }

    /// Where a ship stands on a pad.
    pub(super) fn on_pad(&self, station: usize, pad: u16, spec: &ShipSpec) -> Option<Pose> {
        let p = self.stations[station].pads.get(usize::from(pad))?;
        // Resting a little on her legs already, or a light ship holds herself up on her thrusters.
        Some(Pose { pos: p.pos + p.up() * (spec.standing_height() - 0.05), ..*p })
    }

    /// Whether a ship can come up in a hangar: it is shut, with nothing and nobody in it. Whoever has no
    /// business there is shown out after a while, or one person could keep a hangar from everybody.
    pub(super) fn may_come_up(&mut self, station: usize, pad: u16, owner: AccountId) -> bool {
        let st = &self.stations[station];
        let Some(p) = pad_list(st.id).get(usize::from(pad)) else { return false };
        if self.ships.values().any(|s| st.pad_under(&self.world, &s.state.pose, self.tick) == Some(pad)) {
            return false;
        }
        let Some(built) = p.bay else { return true }; // under the open sky nobody can be asked to look away
        if self.doors.0[built].not_shut().any(|(n, _)| n.starts_with("door_main")) {
            return false;
        }
        let inside: Vec<_> = self.people.iter().filter(|(_, q)| self.pose_at(&q.pose(), p.pose.frame).is_some_and(|at| p.has_in_it(&at))).map(|(a, _)| *a).collect();
        if inside.is_empty() {
            self.store.blocked.remove(&(station, pad));
            return true;
        }
        let since = *self.store.blocked.entry((station, pad)).or_insert(self.tick);
        if self.tick.0 > since.0 + MOVE_ON * SECOND {
            for who in inside {
                log("showing someone out of a hangar for the ship of", owner.0);
                self.show_out(who, station);
            }
        }
        false
    }

    fn pose_at(&self, pose: &Pose, frame: FrameId) -> Option<Pose> {
        if matches!(pose.frame, FrameId::Interior(_) | FrameId::Beside(_)) {
            return None;
        }
        self.world.change_frame(pose, &Velocity::default(), frame, self.tick).map(|p| p.0)
    }

    /// Back to the hall of a port, with empty hands.
    fn show_out(&mut self, who: AccountId, station: usize) {
        let Some(foot) = self.arrival(who, self.stations[station].id) else { return };
        self.drop_crate(who);
        self.move_person(who, foot.pose());
    }

    /// A free spot among those where people arrive in the hall of a port.
    pub(super) fn arrival(&self, who: AccountId, station: u16) -> Option<FootState> {
        self.arrivals_in(who, ride::hall(station)?)
    }

    /// Someone who comes back to a ship that is in the store, or to a hangar that is no longer theirs,
    /// comes back in the hall of that port.
    pub(super) fn not_in_the_way(&self, who: AccountId, foot: &FootState) -> Option<FootState> {
        if let FrameId::Interior(id) = foot.frame {
            let station = self.ships.get(&id)?.stowed?;
            return self.arrival(who, station).or_else(|| self.arrival(who, body::CORRIN));
        }
        let at = foot.pose();
        for st in &self.stations {
            let all = pad_list(st.id);
            let Some(pad) = all.iter().position(|p| p.pose.frame == at.frame && p.has_in_it(&at)) else { continue };
            if self.ships.values().any(|s| (s.owner == who || s.pilot == Some(who) && self.may_fly_her(who, s)) && st.pad_under(&self.world, &s.state.pose, self.tick) == Some(pad as u16)) {
                return None;
            }
            return self.arrival(who, st.id);
        }
        None
    }

    /// Once a second: who is with their ship, and hangars for those who wait for one.
    pub(super) fn tend_store(&mut self) {
        let down: Vec<_> = self.ships.iter().filter(|(_, s)| s.at.is_some() && s.was.down && !s.lent).map(|(id, _)| *id).collect();
        let mut alone = BTreeMap::new();
        for id in down {
            let near = self.with_people(id) || self.place_of(id).is_some_and(|(_, pad)| self.people.values().any(|p| self.pose_at(&p.pose(), pad.pose.frame).is_some_and(|at| match pad.bay {
                Some(_) => pad.has_in_it(&at),
                None => at.pos.distance(pad.pose.pos) < 40.0,
            })));
            if !near {
                alone.insert(id, self.store.alone.get(&id).copied().unwrap_or(self.tick));
            }
        }
        self.store.alone = alone;
        for i in 0..self.stations.len() {
            let wanted: Vec<_> = self.stations[i].tower.wanted().collect();
            for need in wanted {
                self.make_way(i, need); // the tower tells the first in the queue when it next looks
            }
        }
    }

    fn place_of(&self, id: EntityId) -> Option<(u16, &'static tl_sim::Pad)> {
        let s = self.ships.get(&id)?;
        let st = &self.stations[s.at?];
        let pad = st.pad_under(&self.world, &s.state.pose, self.tick)?;
        Some((pad, pad_list(st.id).get(usize::from(pad))?))
    }

    /// Frees a pad of the kind that is needed, by taking a ship below that nobody is using: one whose
    /// owner has gone, or the one that has been alone in its hangar longest. Whether one was found.
    pub(super) fn make_way(&mut self, station: usize, need: Need) -> bool {
        let st = &self.stations[station];
        let alone = |id: &EntityId, s: &Ship| {
            if s.at != Some(station) || !s.was.down || s.lent || s.waiting.is_some() || self.calls.coming(s.item) || self.with_people(*id) {
                return None;
            }
            let (pad, place) = self.place_of(*id)?;
            if !st.tower.does(pad, need) {
                return None;
            }
            if !self.people.contains_key(&s.owner) && self.used_by(s.item, None).is_none() {
                return Some((0, Tick(0), *id));
            }
            let since = *self.store.alone.get(id)?;
            ((place.bay.is_some() || need.open) && self.tick.0 >= since.0 + KEPT * SECOND).then_some((1, since, *id))
        };
        let Some((_, _, id)) = self.ships.iter().filter_map(|(id, s)| alone(id, s)).min() else { return false };
        let owner = self.used_by(self.ships[&id].item, None).unwrap_or(self.ships[&id].owner);
        let (model, port) = (self.ships[&id].model.clone(), st.id);
        if !self.put_away(id, station) {
            return false;
        }
        if self.people.contains_key(&owner) {
            self.send(owner, ToClient::Event(GameEvent::Ships(tl_core::calls::ShipNews::Stored { model, station: port })));
        }
        true
    }
}

/// Sets a ship down somewhere as it is, at rest.
fn put(s: &mut Ship, pose: Pose) {
    s.state.pose = pose;
    s.state.vel = Velocity::default();
    (s.state.landing, s.waiting) = (None, None);
    clear_burn(&mut s.state);
    s.levers = PilotInput { mode: s.state.visible.mode, gear_down: true, ..PilotInput::default() };
}
