//! Runs the lifts between a port's hall and its hangars. See `tl_sim::ride`.
//!
//! Every rider goes to the hangar their own ship is in, so a full car can part in several directions.
//! Whoever has none goes along with someone of their party, or with whoever set the car off.

use super::*;
use std::collections::BTreeSet;
use tl_sim::ride::{cars, cross, Car};

/// Doors that something keeps pushing open are given up on after this long.
const PATIENCE: u64 = 20 * SECOND;

/// One car under way, kept under its place in [`cars`].
#[derive(Clone, Debug, PartialEq)]
pub(super) struct Ride {
    /// Who set it off.
    by: AccountId,
    since: u64,
    /// Who goes to which other car. Empty until its own doors are shut.
    to: BTreeMap<AccountId, usize>,
    leg: Leg,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Leg {
    /// Its own doors are shutting, or it waits for another car.
    Shutting,
    /// The doors at the other end are shutting.
    Fetching,
    /// Under way, and whether the riders have changed over.
    Under(bool),
}

impl<S: Storage> Game<S> {
    /// The car a door or a set of controls belongs to.
    pub(super) fn ride_at(&self, built: usize, point: &str) -> Option<usize> {
        cars().iter().position(|c| c.built == built && (c.run == point || point.strip_suffix(['a', 'b']) == c.door.strip_suffix('a')))
    }

    /// Someone in a car sets it off, or uses its door. True if that is all there is to do.
    pub(super) fn use_ride(&mut self, who: AccountId, car: usize, point: &str, me: &Pose) -> Result<bool, Refusal> {
        if self.car_taken(car) {
            return Err(Refusal::Busy);
        }
        let c = &cars()[car];
        if point != c.run {
            return Ok(false);
        }
        if !c.holds(me) {
            return Err(Refusal::TooFar);
        }
        if c.pad.is_none() && !self.riders(c).into_iter().chain([who]).any(|a| self.goes_to(a, c.station).is_some()) {
            return Err(Refusal::NoHangar);
        }
        self.rides.insert(car, Ride { by: who, since: self.tick.0, to: BTreeMap::new(), leg: Leg::Shutting });
        self.car_doors(car, false);
        Ok(true)
    }

    fn riders(&self, car: &Car) -> Vec<AccountId> {
        self.people.iter().filter(|(_, p)| car.holds(&p.foot.pose())).map(|(a, _)| *a).collect()
    }

    /// Whether a car is under way, or on its way to fetch someone.
    fn car_taken(&self, car: usize) -> bool {
        self.rides.iter().any(|(from, r)| *from == car || r.to.values().any(|t| *t == car))
    }

    /// The car in the hangar that someone has business in at a port: their own, or that of someone in
    /// their party.
    fn goes_to(&self, who: AccountId, station: u16) -> Option<usize> {
        let crew = self.circles.as_ref().map(|c| c.crew(who)).unwrap_or_default();
        let pad = std::iter::once(who).chain(crew).find_map(|a| self.bay_at(a, station))?;
        cars().iter().position(|c| (c.station, c.pad) == (station, Some(pad)))
    }

    /// Where everyone in a car goes, or nothing if it has to wait.
    fn plan(&self, car: usize, ride: &Ride) -> Option<BTreeMap<AccountId, usize>> {
        let c = &cars()[car];
        let riders = self.riders(c);
        if c.pad.is_some() {
            // Up to the hall, in an empty car if there is one.
            let free = cars().iter().enumerate().filter(|(i, o)| o.station == c.station && o.pad.is_none() && !self.car_taken(*i));
            let to = free.min_by_key(|(_, o)| self.riders(o).len())?.0;
            return Some(riders.into_iter().map(|a| (a, to)).collect());
        }
        let lead = self.goes_to(ride.by, c.station).or_else(|| riders.iter().find_map(|a| self.goes_to(*a, c.station)));
        let to: BTreeMap<_, _> = riders.into_iter().filter_map(|a| Some((a, self.goes_to(a, c.station).or(lead)?))).collect();
        // One that somebody is about to come up in is brought up by this ride. See `step_rides`.
        let about = |t: &usize| self.rides.get(t).is_some_and(|r| r.leg == Leg::Shutting);
        to.values().all(|t| !self.car_taken(*t) || about(t) && !self.rides.values().any(|r| r.to.values().any(|o| o == t))).then_some(to)
    }

    fn car_doors(&mut self, car: usize, open: bool) {
        self.car_point(car, &cars()[car].door, open);
    }

    fn car_point(&mut self, car: usize, point: &str, open: bool) {
        let built = cars()[car].built;
        let told = self.doors.0[built].set(&scene()[built].place, point, open);
        self.tell_points(self.buildings[built], told);
    }

    pub(super) fn step_rides(&mut self) {
        for from in self.rides.keys().copied().collect::<Vec<_>>() {
            // Another ride may have taken this one over.
            let Some(mut ride) = self.rides.remove(&from) else { continue };
            let ends: BTreeSet<usize> = ride.to.values().copied().chain([from]).collect();
            let at = |g: &Self, car: usize, point: &str| {
                let d = &g.doors.0[cars()[car].built];
                (d.open(point), d.heading(point))
            };
            let doors = |g: &Self, car: usize| at(g, car, &cars()[car].door);
            let run = |g: &Self, car: usize| at(g, car, &cars()[car].run);
            let mut done = false;
            match ride.leg {
                Leg::Shutting | Leg::Fetching if self.tick.0 > ride.since + PATIENCE => done = true,
                Leg::Shutting if doors(self, from) == (0.0, 0.0) => {
                    if let Some(to) = self.plan(from, &ride) {
                        if to.is_empty() {
                            done = true;
                        } else {
                            for car in to.values().copied().collect::<BTreeSet<_>>() {
                                self.rides.remove(&car);
                                self.car_doors(car, false);
                            }
                            (ride.to, ride.leg) = (to, Leg::Fetching);
                        }
                    }
                }
                Leg::Fetching if ends.iter().all(|e| doors(self, *e) == (0.0, 0.0)) => {
                    for e in &ends {
                        let to = 1.0 - run(self, *e).1;
                        self.car_point(*e, &cars()[*e].run, to > 0.5);
                    }
                    ride.leg = Leg::Under(false);
                }
                Leg::Shutting | Leg::Fetching => {
                    // Someone stood in one of the doorways, so it opened again.
                    for e in &ends {
                        if doors(self, *e) == (1.0, 1.0) {
                            self.car_doors(*e, false);
                        }
                    }
                }
                Leg::Under(false) if { let (at, to) = run(self, from); (at - to).abs() <= 0.5 } => {
                    for (who, p) in self.people.iter_mut() {
                        let was = p.foot.pose();
                        if let Some(to) = ride.to.get(who).filter(|_| cars()[from].holds(&was)) {
                            cross(&mut p.foot, &cars()[from], &cars()[*to]);
                        } else if let Some(e) = ends.iter().find(|e| **e != from && cars()[**e].holds(&was)) {
                            cross(&mut p.foot, &cars()[*e], &cars()[from]);
                        }
                    }
                    ride.leg = Leg::Under(true);
                }
                Leg::Under(true) => done = ends.iter().all(|e| { let (at, to) = run(self, *e); at == to }),
                Leg::Under(false) => {}
            }
            if done {
                for e in ends {
                    self.car_doors(e, true);
                }
            } else {
                self.rides.insert(from, ride);
            }
        }
    }
}
