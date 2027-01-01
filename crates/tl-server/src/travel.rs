//! Moving players to another server that runs the same system, with their ships, cargo and jobs.
//! `tl_ledger::parcel` says how nothing is lost or doubled on the way.

use super::*;
use crate::save::KIND_SYSTEMS;
use crate::{cases::KIND_CASE, deals::KIND_TRADER, marks::KIND_CLOCK, work::KIND_CRATE};
use tl_jobs::KIND_JOB;
use tl_ledger::{parcel::{self, Parcel}, Asset};

impl<S: Storage> Game<S> {
    /// Packs up a group and takes them out of this server. They must have their hands free, and
    /// their ships must stand still with nobody else aboard: anything else is refused with `Busy`,
    /// and nothing changes. The parcel stays in [`Game::parcels`] until [`Game::delivered`].
    pub fn pack(&mut self, who: &[AccountId], id: TxId, to: &str) -> Result<Parcel, Refusal> {
        self.may_leave(who)?;
        let mut parcel = Parcel { id, to: to.into(), holdings: Vec::new(), records: Vec::new() };
        let items = self.jobs.belongings(&mut parcel, who).map_err(|e| refusal("packing", e))?;
        // Where everything is now goes along, by the same records a restart would use.
        self.save();
        let mut keys: HashSet<String> = items.iter().map(|i| key(*i)).collect();
        keys.extend(who.iter().map(|a| person_key(*a)));
        if let Some(deals) = &mut self.deals {
            keys.extend(deals.pack(&mut self.jobs, who).map_err(|e| refusal("packing", e))?);
        }
        let going: Vec<u64> = parcel.records.iter().filter(|r| r.0 == KIND_JOB).filter_map(|r| r.1.parse().ok()).collect();
        keys.extend(going.iter().map(u64::to_string));
        for kind in [KIND_SHIP, KIND_PERSON, KIND_CRATE, KIND_SYSTEMS, KIND_TRADER, KIND_CLOCK, KIND_CASE] {
            let rows = self.jobs.ledger_mut().records(kind).map_err(|e| refusal("packing", e.into()))?;
            let mut rows: Vec<_> = rows.into_iter().filter(|(k, _)| keys.contains(k)).collect();
            rows.sort();
            parcel.records.extend(rows.into_iter().map(|(k, v)| (kind.to_owned(), k, v)));
        }
        self.jobs.depart(&parcel).map_err(|e| refusal("leaving for another server", e))?;
        self.deals.iter_mut().for_each(|d| who.iter().for_each(|a| d.gone(*a)));
        self.marks.iter_mut().for_each(|m| going.iter().for_each(|j| m.gone(*j)));
        self.cases.iter_mut().for_each(|c| going.iter().for_each(|j| c.gone(*j)));
        self.people.retain(|a, _| !who.contains(a));
        self.out.retain(|(a, _)| !who.contains(a));
        let gone: Vec<_> = self.ships.iter().filter(|(_, s)| items.contains(&s.item)).map(|(id, s)| (*id, s.item)).collect();
        for (ship, item) in gone {
            self.ships.remove(&ship);
            self.stations.iter_mut().for_each(|s| s.tower.left(item));
        }
        self.pass_on_notices();
        Ok(parcel)
    }

    /// Whether these people are standing somewhere they can be moved from. Deals they have open are
    /// only looked at by [`Game::pack`].
    pub fn may_leave(&self, who: &[AccountId]) -> Result<(), Refusal> {
        // Each of the others saves something about a player by itself, which would stay behind.
        let packed = [Preview::Combat, Preview::Outposts, Preview::Trade, Preview::Bases].map(Preview::name);
        if self.previews.iter().any(|p| !packed.contains(&p.as_str())) {
            return Err(Refusal::NotAllowed);
        }
        // Land does not move, and neither does what lies in a workshop.
        if self.making.as_ref().is_some_and(|m| who.iter().any(|a| m.ties(&self.jobs, *a))) {
            return Err(Refusal::NotAllowed);
        }
        let theirs = |ship: EntityId| self.ships.get(&ship).is_some_and(|s| who.contains(&s.owner));
        for a in who {
            let p = self.people.get(a).ok_or(Refusal::Gone)?;
            let elsewhere = matches!(p.foot.frame, FrameId::Interior(ship) if !theirs(ship));
            if elsewhere || self.work.carried_by(*a).is_some() {
                return Err(Refusal::Busy);
            }
        }
        let guest = self.people.iter().any(|(a, p)| !who.contains(a) && matches!(p.foot.frame, FrameId::Interior(ship) if theirs(ship)));
        // Moons are elsewhere on another server's clock, so nobody goes in mid-flight.
        let flying = self.ships.values().any(|s| who.contains(&s.owner) && !(s.state.is_down() && matches!(s.state.pose.frame, FrameId::Body(_))));
        if guest || flying || self.crates_lost {
            return Err(Refusal::Busy);
        }
        Ok(())
    }

    /// For servers that run side by side. Call before anyone joins.
    pub fn catch_up(&mut self, to: Tick) {
        self.tick = self.tick.max(to);
    }

    /// Takes in a group from another server. They can then join as if they had always been here.
    /// Doing it again does nothing. `Busy` means that there is nowhere for their ships now.
    pub fn unpack(&mut self, parcel: &Parcel) -> Result<(), Refusal> {
        let here = self.make_room(parcel).ok_or(Refusal::Busy)?;
        if self.jobs.arrive(&here).map_err(|e| refusal("arriving from another server", e))? == Outcome::Applied {
            self.set_out(&here)?;
        }
        Ok(())
    }

    /// Makes sure this server never takes a parcel in. Fails if it already has.
    pub fn turn_away(&mut self, parcel: &Parcel) -> Result<(), Refusal> {
        parcel.refuse(self.jobs.ledger_mut()).map(drop).map_err(|e| refusal("turning players away", e.into()))
    }

    /// Puts a group back that the other server has turned away.
    pub fn take_back(&mut self, parcel: &Parcel) -> Result<(), Refusal> {
        // Someone may have parked there since. They still have to come back somewhere.
        let here = self.make_room(parcel).unwrap_or_else(|| parcel.clone());
        if self.jobs.take_back(&here).map_err(|e| refusal("coming back", e))? == Outcome::Applied {
            self.set_out(&here)?;
        }
        Ok(())
    }

    /// Everything sent and not known to have arrived. Send these again after a restart.
    pub fn parcels(&mut self) -> Result<Vec<Parcel>, String> {
        parcel::waiting(self.jobs.ledger_mut()).map_err(|e| e.to_string())
    }

    pub fn delivered(&mut self, id: TxId) -> Result<(), String> {
        parcel::delivered(self.jobs.ledger_mut(), id).map(drop).map_err(|e| e.to_string())
    }

    /// Moves ships whose pad is taken here to another pad of the same port. At home there is
    /// always room outside; `None` if another port is full.
    fn make_room(&self, parcel: &Parcel) -> Option<Parcel> {
        let mut parcel = parcel.clone();
        let mut taken: HashSet<(usize, u16)> = HashSet::new();
        for (i, s) in self.stations.iter().enumerate() {
            let under = self.ships.values().filter_map(|x| s.pad_under(&self.world, &x.state.pose, self.tick));
            // Pads promised to somebody on their way in count as well.
            let promised = self.ships.values().filter_map(|x| s.tower.pad(x.item));
            taken.extend(under.chain(promised).map(|p| (i, p)));
        }
        let mut waiting = 0;
        // Ships in store stand nowhere, whatever was last saved of them.
        let stored = tl_ledger::Place::Store(tl_jobs::SHIP_STORE.into());
        let stored: HashSet<String> = parcel.holdings.iter().filter(|h| h.0.place == stored).filter_map(|h| if let Asset::Item(i) = h.1 { Some(key(i)) } else { None }).collect();
        for (_, _, bytes) in parcel.records.iter_mut().filter(|r| r.0 == KIND_SHIP && !stored.contains(&r.1)) {
            let Ok(mut saved) = serde_json::from_slice::<SavedShip>(bytes) else { continue };
            let pose = saved.pose();
            let Some((i, pad)) = self.stations.iter().enumerate().find_map(|(i, s)| Some((i, s.pad_under(&self.world, &pose, self.tick)?))) else { continue };
            if !taken.insert((i, pad)) {
                let pads = &self.stations[i].pads;
                let free = (0..pads.len() as u16).find(|p| !taken.contains(&(i, *p)));
                let to = match free {
                    Some(free) => {
                        taken.insert((i, free));
                        pose.into_frame(&pads[usize::from(pad)], pose.frame).out_of(&pads[usize::from(free)])
                    }
                    // As for a new player when the hangars are full.
                    None if i == 0 => {
                        waiting += 1;
                        self.outside(self.ships.len() + waiting - 1)
                    }
                    None => return None,
                };
                saved.set_pose(to);
                *bytes = serde_json::to_vec(&saved).expect("finite numbers");
            }
        }
        Some(parcel)
    }

    /// Puts what is now in the books into the world.
    fn set_out(&mut self, parcel: &Parcel) -> Result<(), Refusal> {
        let saved: HashMap<_, _> = parcel.records.iter().filter(|r| r.0 == KIND_SHIP).map(|(_, k, v)| (k.as_str(), v.as_slice())).collect();
        let mut items: Vec<_> = parcel.holdings.iter().filter_map(|(_, a, _)| if let Asset::Item(i) = a { Some(*i) } else { None }).collect();
        items.sort_unstable();
        for item in &items {
            if let Err(e) = self.add_ship(*item, saved.get(key(*item).as_str()).copied()) {
                log("a ship from another server", e);
            }
        }
        self.take_in_damage(parcel);
        for (kind, k, bytes) in &parcel.records {
            match (kind.as_str(), k.parse()) {
                (KIND_TRADER, _) => self.deals.iter_mut().for_each(|d| d.take_in(k, bytes)),
                (KIND_CLOCK, Ok(job)) => self.marks.iter_mut().for_each(|m| m.take_in(job, bytes)),
                (KIND_CASE, Ok(job)) => self.cases.iter_mut().for_each(|c| c.take_in(job, bytes)),
                _ => {}
            }
        }
        self.with_crates(|w, jobs, near, next_id| w.take_in(jobs, near, next_id, &items)).map_err(|e| refusal("crates from another server", e))
    }
}
