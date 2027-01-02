//! Moving players to another server that runs the same system, with their ships, cargo and jobs.
//! `tl_ledger::parcel` says how nothing is lost or doubled on the way.

use super::*;
use crate::save::KIND_SYSTEMS;
use crate::work::KIND_CRATE;
use tl_jobs::{KIND_ITEM, KIND_JOB};
use tl_ledger::{parcel::{self, Parcel}, Asset};
use tl_match::Why;

/// What is saved about a player by account, and goes wherever they go. A feature that saves something
/// of its own about players, their things, jobs or loose goods has to be in one of these lists, and has to
/// forget it in [`Game::pack`] and learn it in `Game::set_out`. What cannot travel has to be looked for in
/// [`Game::may_leave`]. Friends and companies stay: see `cluster.rs`.
const OF_PEOPLE: &[&str] = &[KIND_PERSON, "fighter", crate::deals::KIND_TRADER, crate::tales::KIND_STORY, KIND_NOTES, "craft_person", crate::make::KIND_NAME];
const OF_THINGS: &[&str] = &[KIND_SHIP, rovers::KIND_ROVER, KIND_CRATE, KIND_SYSTEMS, KIND_WICK, "gear", "craft_made", "craft_crate"];
const OF_JOBS: &[&str] = &[crate::marks::KIND_CLOCK, crate::cases::KIND_CASE, crate::twists::KIND_TWIST];
/// These keys begin with whose goods they are.
const OF_GOODS: &[&str] = &["craft_heap"];
/// Ticks for which a fight between ships is remembered.
const TROUBLE: u64 = 300 * SECOND;

fn account_key(who: AccountId) -> String {
    format!("{:032x}", who.0)
}

impl<S: Storage> Game<S> {
    /// Packs up a group and takes them out of this server. They must have their hands free, and
    /// their ships must stand still with nobody else aboard: anything else is refused with `Busy`,
    /// and nothing changes. The parcel stays in [`Game::parcels`] until [`Game::delivered`].
    pub fn pack(&mut self, who: &[AccountId], id: TxId, to: &str) -> Result<Parcel, Refusal> {
        self.may_leave(who)?;
        self.leave_prizes(who);
        let mut parcel = Parcel { id, to: to.into(), holdings: Vec::new(), records: Vec::new() };
        let items = self.jobs.belongings(&mut parcel, who).map_err(|e| refusal("packing", e))?;
        // Where everything is now goes along, by the same records a restart would use.
        self.save();
        // What traders have seen of prices is written down only now and then.
        self.deals.iter_mut().try_for_each(|d| d.pack(&mut self.jobs, who)).map_err(|e| refusal("packing", e))?;
        let people: HashSet<String> = who.iter().flat_map(|a| [person_key(*a), account_key(*a)]).collect();
        let things: HashSet<String> = items.iter().map(|i| key(*i)).collect();
        let jobs: HashSet<String> = parcel.records.iter().filter(|r| r.0 == KIND_JOB).map(|r| r.1.clone()).collect();
        let going: Vec<u64> = jobs.iter().filter_map(|j| j.parse().ok()).collect();
        let heaps: Vec<String> = who.iter().map(|a| format!("{}|", account_key(*a))).collect();
        let named = |names: &HashSet<String>, k: &str| names.contains(k);
        for (kinds, goes) in [
            (OF_PEOPLE, &(|k: &str| named(&people, k)) as &dyn Fn(&str) -> bool),
            (OF_THINGS, &|k| named(&things, k)),
            (OF_JOBS, &|k| named(&jobs, k)),
            (OF_GOODS, &|k| heaps.iter().any(|h| k.starts_with(h))),
        ] {
            for kind in kinds {
                let rows = self.jobs.ledger_mut().records(kind).map_err(|e| refusal("packing", e.into()))?;
                let mut rows: Vec<_> = rows.into_iter().filter(|(k, _)| goes(k)).collect();
                rows.sort();
                parcel.records.extend(rows.into_iter().map(|(k, v)| (kind.to_string(), k, v)));
            }
        }
        let known = |i: &ItemId| parcel.records.iter().any(|(kind, k, _)| (kind == KIND_ITEM || kind == "craft_made") && *k == key(*i));
        if let Some(i) = items.iter().find(|i| !known(i)) {
            return Err(refusal("packing", JobError::BadRecord(format!("nothing known of item {:032x}", i.0))));
        }
        parcel.records.extend(self.fight.iter().flat_map(|f| who.iter().map(|a| f.papers(*a))));
        self.jobs.depart(&parcel).map_err(|e| refusal("leaving for another server", e))?;
        self.marks.iter_mut().for_each(|m| going.iter().for_each(|j| m.gone(*j)));
        self.twists.iter_mut().for_each(|t| going.iter().for_each(|j| t.gone(*j)));
        self.cases.iter_mut().for_each(|c| going.iter().for_each(|j| c.gone(*j)));
        let gone: Vec<_> = self.ships.iter().filter(|(_, s)| items.contains(&s.item) || s.lent && who.contains(&s.owner)).map(|(id, _)| *id).collect();
        for ship in gone {
            self.end_loan(ship);
            self.combat.iter_mut().for_each(|c| c.remove(ship));
        }
        self.rovers.iter_mut().for_each(|r| r.moved_away(&items));
        for a in who {
            self.people.remove(a);
            self.trouble.remove(a);
            self.fleet.iter_mut().for_each(|f| f.0.retain(|w, _| w != a));
            self.fight.iter_mut().for_each(|f| f.moved_away(*a, &items));
            self.deals.iter_mut().for_each(|d| d.moved_away(*a));
            self.tales.iter_mut().for_each(|t| t.moved_away(*a));
            self.residents.iter_mut().for_each(|r| r.left(*a));
            self.animals.iter_mut().for_each(|n| n.moved_away(*a));
            if let Some(Err(e)) = self.making.as_mut().map(|m| m.moved_away(self.jobs.ledger_mut(), *a)) {
                log("workshops, after someone left for another server", e);
            }
        }
        self.out.retain(|(a, _)| !who.contains(a));
        self.pass_on_notices();
        Ok(parcel)
    }

    /// Whether these people are standing somewhere they can be moved from. Deals they have open are
    /// only looked at by [`Game::pack`].
    pub fn may_leave(&self, who: &[AccountId]) -> Result<(), Refusal> {
        let theirs = |ship: EntityId| self.ships.get(&ship).is_some_and(|s| who.contains(&s.owner));
        for a in who {
            let p = self.people.get(a).ok_or(Refusal::Gone)?;
            let elsewhere = matches!(p.foot.frame, FrameId::Interior(ship) if !theirs(ship) || self.ships[&ship].lent);
            if elsewhere || matches!(p.foot.frame, FrameId::Beside(_)) || self.work.carried_by(*a).is_some() {
                return Err(Refusal::Busy);
            }
            // What lies, stands or is being made here cannot come along.
            let rooted = self.fight.as_ref().is_some_and(|f| f.left_a_pack(*a))
                || self.deals.as_ref().is_some_and(|d| d.is_melting(*a))
                || self.making.as_ref().is_some_and(|m| m.keeps(*a));
            if rooted || self.held(*a).is_some() {
                return Err(Refusal::Busy);
            }
        }
        let guest = self.people.iter().any(|(a, p)| !who.contains(a) && matches!(p.foot.frame, FrameId::Interior(ship) if theirs(ship)));
        // Moons are elsewhere on another server's clock, so nobody goes in mid-flight.
        let flying = self.ships.values().any(|s| who.contains(&s.owner) && !s.in_store() && !(s.state.is_down() && matches!(s.state.pose.frame, FrameId::Body(_))));
        let riding = self.people.iter().any(|(a, p)| !who.contains(a) && p.seat.as_ref().is_some_and(|s| self.rovers.as_ref().and_then(|r| r.owner(s.ship)).is_some_and(|o| who.contains(&o))));
        if guest || riding || flying || self.crates_lost {
            return Err(Refusal::Busy);
        }
        Ok(())
    }

    /// Why someone may not leave for another copy of this world, also by logging off: they are in a
    /// fight, or were a moment ago, or the law here still wants something of them.
    pub fn held(&self, who: AccountId) -> Option<Why> {
        let hunted = self.fight.as_ref().is_some_and(|f| f.law_holds(who, self.now));
        let fought = self.trouble.get(&who).is_some_and(|t| self.tick.0 < t.0 + TROUBLE);
        let fighting = fought || self.fight.as_ref().is_some_and(|f| !f.at_peace(who, self.now, self.tick));
        if hunted { Some(Why::Bounty) } else { fighting.then_some(Why::Fighting) }
    }

    /// Ships shot at each other: nobody aboard either gets away to another copy of this world for a while,
    /// nor do their owners.
    pub(super) fn in_trouble(&mut self, ships: [EntityId; 2]) {
        for ship in ships {
            let aboard = self.people.iter().filter(|(_, p)| p.foot.frame == FrameId::Interior(ship)).map(|(a, _)| *a);
            let all: Vec<_> = aboard.chain(self.ships.get(&ship).map(|s| s.owner)).collect();
            self.trouble.extend(all.into_iter().map(|a| (a, self.tick)));
        }
    }

    /// Waits until everything done here would survive a power cut. Another server must not act on it before.
    pub fn flush(&mut self) -> Result<(), String> {
        self.jobs.ledger_mut().flush().map_err(|e| e.to_string())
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

    /// Moves ships whose pad is taken here to another pad of the same port. Or into
    /// its store; `None` if it is full and has none.
    fn make_room(&self, parcel: &Parcel) -> Option<Parcel> {
        let mut parcel = parcel.clone();
        let mut taken: HashSet<(usize, u16)> = HashSet::new();
        for (i, s) in self.stations.iter().enumerate() {
            let under = self.ships.values().filter_map(|x| s.pad_under(&self.world, &x.state.pose, self.tick));
            // Pads promised to somebody on their way in count as well.
            let promised = self.ships.values().filter_map(|x| s.tower.pad(x.item));
            taken.extend(under.chain(promised).map(|p| (i, p)));
        }
        let models: HashMap<String, String> = parcel.records.iter().filter(|r| r.0 == KIND_ITEM).filter_map(|(_, k, v)| {
            let info: tl_jobs::ItemInfo = serde_json::from_slice(v).ok()?;
            if let tl_jobs::ItemKind::Ship { model } = info.kind { Some((k.clone(), model)) } else { None }
        }).collect();
        // Ships in the seller's store stand nowhere, whatever was last saved of them.
        let stored = tl_ledger::Place::Store(tl_jobs::SHIP_STORE.into());
        let stored: HashSet<String> = parcel.holdings.iter().filter(|h| h.0.place == stored).filter_map(|h| if let Asset::Item(i) = h.1 { Some(key(i)) } else { None }).collect();
        for (_, key, bytes) in parcel.records.iter_mut().filter(|r| r.0 == KIND_SHIP && !stored.contains(&r.1)) {
            let Ok(mut saved) = serde_json::from_slice::<SavedShip>(bytes) else { continue };
            if saved.stowed.is_some() {
                continue; // a store has room for everyone
            }
            let pose = saved.pose();
            let Some((i, pad)) = self.stations.iter().enumerate().find_map(|(i, s)| Some((i, s.pad_under(&self.world, &pose, self.tick)?))) else { continue };
            if !taken.insert((i, pad)) {
                let pads = &self.stations[i].pads;
                let spec = models.get(key).and_then(|m| self.specs.get(m));
                let free = spec.and_then(|s| self.stations[i].free_pad(s, |p| taken.contains(&(i, p))));
                let to = match free {
                    Some(free) => {
                        taken.insert((i, free));
                        pose.into_frame(&pads[usize::from(pad)], pose.frame).out_of(&pads[usize::from(free)])
                    }
                    None if tl_sim::ride::hall(self.stations[i].id).is_some() => {
                        saved.stowed = Some(self.stations[i].id);
                        pose
                    }
                    None => return None, // nobody could call it from a store there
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
        let rows = |kind: &str| -> Vec<(String, Vec<u8>)> { parcel.records.iter().filter(|r| r.0 == kind).map(|(_, k, v)| (k.clone(), v.clone())).collect() };
        self.wicks.iter_mut().for_each(|w| w.moved_in(rows(KIND_WICK)));
        self.marks.iter_mut().for_each(|m| m.moved_in(rows(crate::marks::KIND_CLOCK)));
        self.cases.iter_mut().for_each(|c| c.moved_in(rows(crate::cases::KIND_CASE)));
        self.twists.iter_mut().for_each(|t| t.moved_in(rows(crate::twists::KIND_TWIST)));
        self.animals.iter_mut().for_each(|a| a.moved_in(rows(KIND_NOTES)));
        if let Some(Err(e)) = self.fight(|f, h| f.moved_in(h)) {
            log("the law and gear from another server", e);
        }
        if let Some(t) = &mut self.tales {
            for (k, v) in rows(crate::tales::KIND_STORY) {
                t.moved_in(&k, &v).unwrap_or_else(|e| log("from another server", e));
            }
        }
        let of = |k: &str| u128::from_str_radix(k, 16).ok().map(AccountId);
        for (k, v) in rows(crate::deals::KIND_TRADER) {
            self.deals.iter_mut().zip(of(&k)).for_each(|(d, who)| d.moved_in(who, &v));
        }
        let names: HashMap<_, _> = rows(crate::make::KIND_NAME).into_iter().collect();
        for who in parcel.records.iter().filter(|r| r.0 == tl_jobs::KIND_PLAYER).filter_map(|r| of(&r.1)) {
            if let Some(Err(e)) = self.making.as_mut().map(|m| m.moved_in(self.jobs.ledger_mut(), who, names.get(&account_key(who)).map(Vec::as_slice))) {
                log("workshops, after someone came from another server", e);
            }
        }
        let mut items: Vec<_> = parcel.holdings.iter().filter_map(|(_, a, _)| if let Asset::Item(i) = a { Some(*i) } else { None }).collect();
        items.sort_unstable();
        for item in &items {
            if let Err(e) = self.add_ship(*item, saved.get(key(*item).as_str()).copied()) {
                log("a ship from another server", e);
            }
        }
        self.take_in_damage(parcel);
        let known = self.jobs.rovers();
        self.rovers.iter_mut().for_each(|r| r.moved_in(rows(rovers::KIND_ROVER), &known));
        self.with_crates(|w, jobs, near, next_id| w.take_in(jobs, near, next_id, &items)).map_err(|e| refusal("crates from another server", e))
    }
}
