//! Vantry's taxis. Whoever stands at the post of a stand calls a cab there, and whoever is in one picks
//! where it flies and pays as its doors shut. See `tl_sim::taxi` for how it gets there.
//!
//! A cab is sent off a little ahead of time, so that every player has heard of it before it moves. Each
//! bay has one cab at most, standing or on its way. One that stands empty where another is wanted
//! changes places with it.

use super::*;
use tl_core::FrameId;
use tl_sim::taxi::{air, Cabs, CABS};

/// What the points of a taxi are called: `taxi_call_2` is the post of the second stand, and `taxi_go_2`
/// the second line of the list in a cab.
pub(super) const NAMED: &str = "taxi_";
/// Ticks between asking and taking off. The doors shut in the middle of it.
const AHEAD: u64 = 5 * SECOND / 2;
/// Who sits in a cab this long without flying is put out of it, once somebody else wants it.
const SITS: u64 = 45 * SECOND;
/// A cab that nobody has used for this long flies somebody of the town somewhere, if no player is by.
const IDLE: u64 = 75 * SECOND;
const BY: f64 = 40.0;
/// Seconds before it lands in which a cab finds whoever is under it.
const LANDS: f64 = 4.0;

#[derive(Default)]
pub(super) struct Taxis {
    /// Since when somebody has been in each cab as it stood.
    sat: [Option<Tick>; CABS],
}

impl<S: Storage> Game<S> {
    fn town_seconds(&self) -> f64 {
        self.tick.0 as f64 * TICK_DT
    }
    fn cabs(&self) -> &Cabs {
        &self.doors.3
    }
    fn vantry(&self) -> Option<EntityId> {
        let i = scene().iter().position(|b| b.place.name == "vantry")?;
        self.buildings.get(i).copied()
    }
    /// Everybody on foot in the town, and where.
    fn in_town(&self) -> impl Iterator<Item = (AccountId, DVec3)> + '_ {
        self.people.iter().filter(|(_, p)| p.foot.frame == FrameId::Body(body::VANTRY)).map(|(who, p)| (*who, p.foot.pos))
    }

    /// For someone who has just come near enough to see the town.
    pub(super) fn tell_taxis(&mut self, who: AccountId, town: EntityId) {
        if self.vantry() == Some(town) {
            for (i, t) in self.cabs().0.into_iter().enumerate() {
                self.send(who, ToClient::Event(GameEvent::Taxi { cab: i as u8, from: t.from as u8, to: t.to as u8, at: t.at }));
            }
        }
    }

    pub(super) fn use_taxi(&mut self, who: AccountId, tx: TxId, target: EntityId, point: &str) -> Result<(), Refusal> {
        if self.vantry() != Some(target) {
            return Err(Refusal::Invalid);
        }
        let me = &self.people[&who];
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        let (foot, now) = (me.foot, self.town_seconds());
        let bay = |s: &str| s.parse::<usize>().ok().and_then(|n| n.checked_sub(1)).filter(|n| *n < air().bays.len()).ok_or(Refusal::Invalid);
        if let Some(to) = point.strip_prefix("taxi_call_") {
            let to = bay(to)?;
            let town = self.building(target).and_then(|i| self.doors.get(i)).ok_or(Refusal::Invalid)?.0;
            let post = town.place.point(point).ok_or(Refusal::Invalid)?;
            let here = self.inside(town, &foot.pose()).ok_or(Refusal::TooFar)?;
            if here.distance(post.at) > post.radius + SLACK {
                return Err(Refusal::TooFar);
            }
            return self.call_taxi(to);
        }
        let to = bay(point.strip_prefix("taxi_go_").ok_or(Refusal::Invalid)?)?;
        if foot.frame != FrameId::Body(body::VANTRY) {
            return Err(Refusal::TooFar);
        }
        let cab = self.cabs().riding(foot.pos, now).ok_or(Refusal::TooFar)?;
        let from = self.cabs().0[cab].waits(now).ok_or(Refusal::Busy)?;
        let fare = air().fare(from, to).ok_or(Refusal::Invalid)?;
        let there = self.cabs().0.iter().position(|t| t.to == to);
        if let Some(other) = there {
            if self.cabs().0[other].waits(now) != Some(to) || !self.empty(other) {
                return Err(Refusal::Busy);
            }
        }
        if self.jobs.ledger().credits(who) < fare {
            return Err(Refusal::NotEnoughMoney);
        }
        self.charge(who, tx, fare, Vec::new())?;
        if let Some(other) = there {
            self.send_cab(other, from);
        }
        self.send_cab(cab, to);
        Ok(())
    }

    fn call_taxi(&mut self, to: usize) -> Result<(), Refusal> {
        let now = self.town_seconds();
        // Here already, or on its way.
        if self.cabs().0.iter().any(|t| t.to == to) {
            return Ok(());
        }
        let stands: Vec<_> = (0..CABS).filter_map(|n| Some((n, self.cabs().0[n].waits(now)?))).collect();
        let near = |c: &&(usize, usize)| (air().seconds(c.1, to) * 10.0) as u64;
        // One that is free first, then one that somebody only sits in.
        let empty: Vec<_> = stands.iter().filter(|c| self.sitting(c.0).is_empty()).collect();
        let sat: Vec<_> = stands.iter().filter(|c| self.long_sat(c.0)).collect();
        let (cab, _) = **empty.iter().min_by_key(|c| near(c)).or_else(|| sat.iter().min_by_key(|c| near(c))).ok_or(Refusal::Busy)?;
        self.empty(cab);
        self.send_cab(cab, to);
        Ok(())
    }

    fn sitting(&self, cab: usize) -> Vec<AccountId> {
        let at = self.cabs().0[cab].place(self.town_seconds());
        self.in_town().filter(|(_, p)| at.holds(*p)).map(|(who, _)| who).collect()
    }
    fn long_sat(&self, cab: usize) -> bool {
        self.taxis.sat[cab].is_some_and(|since| since.0 + SITS < self.tick.0)
    }

    /// Makes sure that nobody is in a cab that stands. Whoever has only sat in it for long is put out.
    fn empty(&mut self, cab: usize) -> bool {
        let inside = self.sitting(cab);
        if !inside.is_empty() && !self.long_sat(cab) {
            return false;
        }
        let bay = self.cabs().0[cab].to;
        inside.into_iter().for_each(|who| self.put_out(who, bay));
        true
    }

    fn put_out(&mut self, who: AccountId, bay: usize) {
        if let Some(p) = self.people.get_mut(&who) {
            (p.foot.pos, p.foot.vel, p.foot.floor_vel) = (air().stand(bay).pos, DVec3::ZERO, DVec3::ZERO);
        }
    }

    fn send_cab(&mut self, cab: usize, to: usize) {
        let (from, at) = (self.cabs().0[cab].to, Tick(self.tick.0 + AHEAD));
        let (n, from, to) = (cab as u8, from as u8, to as u8);
        self.doors.3.set(n, from, to, at);
        self.taxis.sat[cab] = None;
        if let Some(town) = self.vantry() {
            self.send_seen(town, GameEvent::Taxi { cab: n, from, to, at });
        }
    }

    pub(super) fn step_taxis(&mut self) {
        let now = self.town_seconds();
        let people: Vec<_> = self.in_town().collect();
        for cab in 0..CABS {
            let trip = self.cabs().0[cab];
            let place = trip.place(now);
            // The bay is fenced in, so only somebody who jumped in from above is ever under it.
            if (0.0..LANDS).contains(&trip.left(now)) && trip.from != trip.to {
                for (who, _) in people.iter().filter(|(_, p)| air().under_a_cab(trip.to, *p) && !place.holds(*p)) {
                    self.put_out(*who, trip.to);
                }
            }
            let Some(bay) = trip.waits(now) else { continue };
            let inside = people.iter().any(|(_, p)| place.holds(*p));
            self.taxis.sat[cab] = if inside { self.taxis.sat[cab].or(Some(self.tick)) } else { None };
            // Its turn to fly somebody of the town: each waits a little longer than the one before.
            let waits = IDLE + cab as u64 * 20 * SECOND;
            let free = (0..air().bays.len()).find(|b| self.cabs().0.iter().all(|t| t.to != *b));
            let Some(free) = free.filter(|_| !inside && -trip.left(now) > waits as f64 * TICK_DT) else { continue };
            let by = |bay: usize| people.iter().any(|(_, p)| p.distance(air().stand(bay).pos) < BY);
            if !by(bay) && !by(free) {
                self.send_cab(cab, free);
            }
        }
    }
}
