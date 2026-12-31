//! Runs the lifts between the hangars and the arrivals hall. See `tl_sim::ride`.

use super::*;
use tl_sim::ride::{cross, rides, End};

/// Doors that something keeps pushing open are given up on after this long.
const PATIENCE: u64 = 20 * SECOND;

#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) enum Ride {
    /// Someone wants to go: both cars are shutting, since when.
    Shutting(u64),
    /// Under way, and whether the riders have changed over.
    Under(bool),
}

impl<S: Storage> Game<S> {
    /// The ride a door or a set of controls belongs to, and which end of it.
    pub(super) fn ride_at(&self, built: usize, point: &str) -> Option<(usize, &'static End)> {
        let own = |e: &&End| e.built == built && (e.run == point || point.strip_suffix(['a', 'b']) == e.door.strip_suffix('a'));
        rides().iter().enumerate().find_map(|(i, ends)| Some((i, ends.iter().find(own)?)))
    }

    /// Someone in a car sets it off, or uses its door. True if that is all there is to do.
    pub(super) fn use_ride(&mut self, ride: usize, end: &End, point: &str, me: &Pose) -> Result<bool, Refusal> {
        if self.rides.contains_key(&ride) {
            return Err(Refusal::Busy);
        }
        if point != end.run {
            return Ok(false);
        }
        if !end.holds(me) {
            return Err(Refusal::TooFar);
        }
        self.rides.insert(ride, Ride::Shutting(self.tick.0));
        self.car_doors(ride, false);
        Ok(true)
    }

    fn car_doors(&mut self, ride: usize, open: bool) {
        for end in &rides()[ride] {
            let told = self.doors.0[end.built].set(&scene()[end.built].place, &end.door, open);
            self.tell_points(self.buildings[end.built], told);
        }
    }

    pub(super) fn step_rides(&mut self) {
        for (ride, now) in self.rides.clone() {
            let ends = &rides()[ride];
            let doors = |e: &End| (self.doors.0[e.built].open(&e.door), self.doors.0[e.built].heading(&e.door));
            let run = |e: &End| (self.doors.0[e.built].open(&e.run), self.doors.0[e.built].heading(&e.run));
            let next = match now {
                Ride::Shutting(_) if ends.iter().all(|e| doors(e) == (0.0, 0.0)) => {
                    let to = 1.0 - run(&ends[0]).1;
                    for end in ends {
                        let told = self.doors.0[end.built].set(&scene()[end.built].place, &end.run, to > 0.5);
                        self.tell_points(self.buildings[end.built], told);
                    }
                    Some(Ride::Under(false))
                }
                Ride::Shutting(since) if self.tick.0 > since + PATIENCE => None,
                Ride::Shutting(_) => {
                    // Someone stood in one of the doorways, so it opened again.
                    if ends.iter().any(|e| doors(e) == (1.0, 1.0)) {
                        self.car_doors(ride, false);
                    }
                    Some(now)
                }
                Ride::Under(false) if { let (at, to) = run(&ends[0]); (at - to).abs() <= 0.5 } => {
                    for p in self.people.values_mut() {
                        let was = p.foot.pose();
                        if let Some(from) = ends.iter().position(|e| e.holds(&was)) {
                            cross(&mut p.foot, &ends[from], &ends[1 - from]);
                        }
                    }
                    Some(Ride::Under(true))
                }
                Ride::Under(true) if ends.iter().all(|e| { let (at, to) = run(e); at == to }) => None,
                Ride::Under(_) => Some(now),
            };
            match next {
                Some(next) => {
                    self.rides.insert(ride, next);
                }
                None => {
                    self.rides.remove(&ride);
                    self.car_doors(ride, true);
                }
            }
        }
    }
}
