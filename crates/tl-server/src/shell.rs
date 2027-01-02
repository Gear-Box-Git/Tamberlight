//! Friends who burn together, inside one shell. FLT-008.
//!
//! One ship leads: her pilot plots a burn as always. A friend near by asks to go along, and their ship is
//! given the same route in the same time, a few hundred metres beside hers. It lines up by itself and
//! waits. When her drive lights, so does theirs, if it is ready and can pay for the whole way; if not, it
//! stays behind and is told why. From then on each is a burn of its own that burns its own fuel: either can
//! drop out and the other goes on. A route in two burns is followed in two, as long as both are there.
//!
//! The pair goes at the pace of the slower drive, so her burn is plotted anew when one comes along or
//! leaves before she lights. `tl_sim::place_beside` keeps them out of each other. They light after
//! `part_burns`, which looks only at drives that have just lit, so it never moves one out of the shell.
//!
//! Needs friends.

use super::*;
use tl_core::shell::{Mate, ShellEnd, ShellNews};
use tl_sim::{join_burn, no_room_to_turn, place_beside, shell_room, wait_beside, Beside};

/// How near a ship has to be to go along with another, metres.
const REACH: f64 = 2_000.0;
/// How far off it may have drifted when she lights, metres, and how fast it may move beside her, m/s.
const KEEP: f64 = 4_000.0;
const MATCHED: f64 = 100.0;
/// Two that burn side by side may end this far apart in time, seconds: one can stop short of a ship at the end.
const ABOUT_OVER: f64 = 5.0;

/// A course as it was plotted, to plot it again for another pace.
#[derive(Clone, Copy, Debug)]
pub(super) struct Plotted {
    pub to: u16,
    pub over: Option<DVec3>,
    /// All its burns together.
    pub seconds: f64,
    pub across: (DVec3, DVec3),
    /// The pace of the drive that it was plotted for.
    pub speed: f64,
}

/// What each pilot was last told.
#[derive(Default)]
pub(super) struct Shells {
    told: BTreeMap<AccountId, Told>,
}

#[derive(Clone, Default, PartialEq)]
struct Told {
    with: Vec<Mate>,
    leads: bool,
    offers: Vec<Mate>,
}

impl Shells {
    /// They have a new connection, and know nothing.
    pub(super) fn forget(&mut self, who: AccountId) {
        self.told.remove(&who);
    }
}

fn is_lit(s: &Ship) -> bool {
    s.state.burn.is_some_and(|b| b.elapsed.is_some())
}
fn is_broken(s: &Ship) -> bool {
    s.state.faults.engines_dead || s.state.faults.panels_lost || !s.state.condition.drive_ready
}
/// Lined up beside another, and not under way yet.
fn waits(s: &Ship) -> bool {
    s.state.burn.is_some_and(|b| b.waits && b.elapsed.is_none())
}
/// Has a course of its own that is not lit yet.
fn leads_off(s: &Ship) -> bool {
    s.along.is_none() && !s.in_store() && s.state.burn.is_some_and(|b| !b.waits && b.elapsed.is_none())
}

impl<S: Storage> Game<S> {
    /// A pilot asks to go along with the burn that a ship near by has plotted.
    pub(super) fn fly_along(&mut self, who: AccountId, with: EntityId) -> Result<(), Refusal> {
        let ship = self.flying(who).ok_or(Refusal::NotAllowed)?;
        // One they cannot see is as good as not there.
        let sees = self.people.get(&who).is_some_and(|p| p.known.binary_search(&with).is_ok());
        let lead = self.ships.get(&with).filter(|l| sees && !l.in_store()).ok_or(Refusal::Gone)?;
        if with == ship {
            return Err(Refusal::Invalid);
        }
        self.friend_at(who, with).ok_or(Refusal::NotAllowed)?;
        let s = self.ships.get(&ship).ok_or(Refusal::Gone)?;
        if is_lit(s) || is_lit(lead) || s.state.held {
            return Err(Refusal::Busy);
        }
        if !leads_off(lead) {
            return Err(Refusal::Invalid);
        }
        if self.gap(ship, with).is_none_or(|(far, _)| far.length() > REACH) {
            return Err(Refusal::TooFar);
        }
        let item = lead.item;
        if s.along == Some(item) && waits(s) {
            return Ok(());
        }
        let (course, speed) = (lead.course, lead.course.map_or(self.specs[&lead.model].drive.speed, |c| c.speed));
        self.part_from(ship);
        self.ships.get_mut(&ship).ok_or(Refusal::Gone)?.along = Some(item);
        let paced = if self.pace(with) < speed {
            course.ok_or(Refusal::Invalid).and_then(|c| self.plot_ship(with, c.to, c.over)).map_err(|e| if e == Refusal::NotAllowed { Refusal::NoFuel } else { e })
        } else {
            Ok(())
        };
        let placed = paced.and_then(|()| {
            self.plan_beside(ship, with).map_err(|why| if why == ShellEnd::Fuel { Refusal::NoFuel } else { Refusal::NoSpace })
        });
        if placed.is_err() {
            self.part_from(ship);
            return placed;
        }
        if let Some(w) = &mut self.wicks {
            w.clear(ship); // one course at a time
        }
        if let Some(s) = self.ships.get_mut(&ship) {
            s.bound = None;
        }
        Ok(())
    }

    /// The name of whoever makes a ship one of a friend: its pilot or its owner. Friends, the party, the
    /// company and a mentor count, and nobody who is blocked.
    fn friend_at(&self, who: AccountId, ship: EntityId) -> Option<String> {
        let c = self.circles.as_ref()?;
        let people = [self.pilot_of(ship), self.ships.get(&ship).map(|s| s.owner)];
        let others = || people.iter().flatten().copied().filter(|a| *a != who);
        if others().any(|a| c.blocked(a, who)) {
            return None;
        }
        others().find(|a| c.ties(who, *a, self.now).linked).and_then(|a| self.called(a))
    }

    fn called(&self, who: AccountId) -> Option<String> {
        let known = || Some(self.circles.as_ref()?.social().person(who)?.name.clone());
        self.people.get(&who).map(|p| p.name.clone()).or_else(known)
    }

    fn pilot_of(&self, ship: EntityId) -> Option<AccountId> {
        self.people.iter().find(|(_, p)| p.seat.as_ref().is_some_and(|s| s.ship == ship && s.name == PILOT)).map(|(a, _)| *a)
    }

    fn mate(&self, ship: EntityId) -> Option<Mate> {
        let s = self.ships.get(&ship)?;
        Some(Mate { ship, name: self.called(self.pilot_of(ship).unwrap_or(s.owner)).unwrap_or_default(), to: s.lane.map(|l| l.0) })
    }

    /// Where a ship is and how it moves, as seen from another.
    fn gap(&self, ship: EntityId, from: EntityId) -> Option<(DVec3, DVec3)> {
        let at = |id| {
            let s = &self.ships.get(&id)?.state;
            self.world.change_frame(&s.pose, &s.vel, FrameId::System, self.tick)
        };
        let ((a, va), (b, vb)) = (at(ship)?, at(from)?);
        Some((a.pos - b.pos, va.linear - vb.linear))
    }

    /// Every ship that goes along with this one, or wants to.
    fn followers(&self, lead: EntityId) -> Vec<EntityId> {
        let Some(item) = self.ships.get(&lead).map(|s| s.item) else { return Vec::new() };
        self.ships.iter().filter(|(id, s)| s.along == Some(item) && **id != lead).map(|(id, _)| *id).collect()
    }

    /// How far those that go along may be from a ship, metres. Nothing for one that burns alone.
    pub(super) fn shell_width(&self, lead: EntityId) -> f64 {
        if self.followers(lead).is_empty() { 0.0 } else { KEEP }
    }

    /// The speed of the slowest drive among a ship and those that go along.
    pub(super) fn pace(&self, lead: EntityId) -> f64 {
        let all = self.followers(lead).into_iter().chain([lead]);
        all.filter_map(|id| Some(self.specs[&self.ships.get(&id)?.model].drive.speed)).fold(f64::INFINITY, f64::min)
    }

    /// The leader has a new plot: everyone who waits beside it gets theirs.
    pub(super) fn regroup(&mut self, lead: EntityId) {
        for id in self.followers(lead) {
            // Unless one before it left, and all were given a place again.
            if self.ships.get(&id).is_some_and(|s| s.along.is_some() && waits(s)) {
                if let Err(why) = self.plan_beside(id, lead) {
                    self.left_out(id, why);
                }
            }
        }
    }

    /// Lines a ship up beside one that has a course, to wait for her.
    fn plan_beside(&mut self, ship: EntityId, lead: EntityId) -> Result<(), ShellEnd> {
        let (n, off) = self.place_in_shell(ship, lead)?;
        let l = &self.ships[&lead];
        let (burn, onward, lane, tick) = (l.state.burn.ok_or(ShellEnd::CalledOff)?, l.onward, l.lane, self.tick);
        let s = self.ships.get_mut(&ship).ok_or(ShellEnd::Apart)?;
        wait_beside(&self.world, &mut s.state, &burn, off, tick);
        (s.onward, s.course, s.lane) = (onward, None, lane.map(|l| (l.0, n, l.2)));
        Ok(())
    }

    /// The lane for a ship beside the one that leads, and where that ends as seen from her. Or why it cannot
    /// have one.
    fn place_in_shell(&self, ship: EntityId, lead: EntityId) -> Result<(u64, DVec3), ShellEnd> {
        let (s, l) = (&self.ships[&ship], &self.ships[&lead]);
        let burn = l.state.burn.ok_or(ShellEnd::CalledOff)?;
        let (spec, hers) = (&self.specs[&s.model], &self.specs[&l.model]);
        let seconds = l.course.map_or(burn.duration, |c| c.seconds);
        if s.state.fuel < seconds * spec.drive.fuel_rate {
            return Err(ShellEnd::Fuel);
        }
        let to = l.lane.map_or(0, |n| n.0);
        let taken = self.lanes_taken(ship, to);
        let across = l.course.map_or_else(|| burn.direction().any_orthonormal_pair(), |c| c.across);
        let mut others = vec![Beside { from: DVec3::ZERO, to: DVec3::ZERO, room: shell_room(spec, hers) }];
        for id in self.followers(lead).into_iter().filter(|id| *id != ship) {
            let o = &self.ships[&id];
            if let (Some(b), Some((from, _))) = (o.state.burn, self.gap(id, lead)) {
                others.push(Beside { from, to: b.to - burn.to, room: shell_room(spec, &self.specs[&o.model]) });
            }
        }
        let (from, _) = self.gap(ship, lead).ok_or(ShellEnd::Apart)?;
        place_beside(from, across, l.lane.map_or(0, |n| n.1), &taken, &others).ok_or(ShellEnd::Blocked)
    }

    /// The leader's drive has just lit. Lights that of a ship beside her, or says why not.
    fn light_beside(&mut self, ship: EntityId, lead: EntityId) -> Result<(), ShellEnd> {
        let (far, drift) = self.gap(ship, lead).ok_or(ShellEnd::Apart)?;
        if far.length() > KEEP || drift.length() > MATCHED {
            return Err(ShellEnd::Apart);
        }
        let s = &self.ships[&ship];
        let t = &s.state;
        if is_broken(s) {
            return Err(ShellEnd::Broken);
        }
        if t.visible.mode != FlightMode::Travel || s.levers.mode != FlightMode::Travel || t.visible.panels < 1.0 {
            return Err(ShellEnd::NotReady);
        }
        let (lane, off) = self.place_in_shell(ship, lead)?;
        let air = self.world.sample(&t.pose, self.tick).air_density > 0.0;
        if air || t.is_down() || no_room_to_turn(&self.world, t, &self.specs[&s.model], self.tick) {
            return Err(ShellEnd::Blocked);
        }
        let l = &self.ships[&lead];
        let (burn, onward, hers) = (l.state.burn.ok_or(ShellEnd::CalledOff)?, l.onward, l.lane);
        let s = self.ships.get_mut(&ship).ok_or(ShellEnd::Apart)?;
        if !join_burn(&self.world, &mut s.state, &burn, off, self.tick) {
            return Err(ShellEnd::Blocked);
        }
        (s.onward, s.lane) = (onward, hers.map(|l| (l.0, lane, l.2)));
        Ok(())
    }

    /// Once a tick, when every ship has moved and those that lit have been parted.
    pub(super) fn step_shells(&mut self) {
        let all: Vec<EntityId> = self.ships.iter().filter(|(_, s)| s.along.is_some() || waits(s)).map(|(id, _)| *id).collect();
        for id in &all {
            self.step_along(*id);
        }
        if !all.is_empty() || !self.shells.told.is_empty() || (self.circles.is_some() && self.tick.0.is_multiple_of(SECOND)) {
            self.tell_shells();
        }
    }

    fn step_along(&mut self, id: EntityId) {
        let Some(s) = self.ships.get(&id) else { return };
        let Some(burn) = s.state.burn else {
            if !s.was.burning && s.along.is_some() {
                // Its own flight computer gave it up while it waited.
                let why = if s.state.fuel <= 0.0 {
                    ShellEnd::Fuel
                } else if is_broken(s) {
                    ShellEnd::Broken
                } else {
                    ShellEnd::Apart
                };
                self.left_out(id, why);
            } else if s.onward.is_none() {
                // Arrived or dropped out. Otherwise `go_round` has the next burn for it this very tick.
                self.part_from(id);
            }
            return;
        };
        let lead = s.along.and_then(|item| self.ship(item)).map(|l| l.0).filter(|l| *l != id && !self.ships[l].in_store());
        let hers = lead.and_then(|l| self.ships[&l].state.burn).filter(|b| !b.waits);
        match (burn.elapsed, hers) {
            (Some(t), _) => {
                // She is under way for as long as we are, or she has dropped out.
                if burn.duration - t > ABOUT_OVER && hers.is_none_or(|b| b.elapsed.is_none()) {
                    self.go_on_alone(id);
                }
            }
            (None, None) => self.left_out(id, ShellEnd::CalledOff),
            (None, Some(b)) => {
                if let (Some(_), Some(lead)) = (b.elapsed, lead) {
                    self.keep_clear_of_nets(lead); // first, so that all take the same way round
                    if let Err(why) = self.light_beside(id, lead) {
                        self.left_out(id, why);
                    }
                }
            }
        }
    }

    /// The next burn of a ship that goes along, once the last has taken it round a moon. True when the leader's
    /// course is still what it goes by.
    pub(super) fn goes_round_beside(&mut self, id: EntityId) -> bool {
        let Some((item, round)) = self.ships.get(&id).filter(|s| s.state.burn.is_none()).and_then(|s| Some((s.along?, s.onward?.2))) else { return false };
        if !is_round(&self.world, &self.ships[&id].state, round, self.tick) {
            return false;
        }
        let lead = self.ship(item).map(|l| l.0).filter(|l| *l != id);
        if let Some(lead) = lead {
            if is_lit(&self.ships[&lead]) && self.ships[&lead].onward.is_some() {
                return true; // she is not quite there
            }
            self.go_round(lead);
            if leads_off(&self.ships[&lead]) && self.gap(id, lead).is_some_and(|(far, _)| far.length() < KEEP) {
                if let Err(why) = self.plan_beside(id, lead) {
                    self.left_out(id, why);
                }
                return true;
            }
        }
        self.go_on_alone(id);
        false
    }

    /// Without the leader, on a course that is its own from now on.
    fn go_on_alone(&mut self, id: EntityId) {
        if let Some(s) = self.ships.get_mut(&id) {
            s.along = None;
        }
        self.tell_pilot(id, ShellNews::Left { who: None, why: ShellEnd::OnAlone });
    }

    /// A ship does not go along after all. It and the leader are told.
    fn left_out(&mut self, id: EntityId, why: ShellEnd) {
        let lead = self.ships.get(&id).and_then(|s| s.along).and_then(|item| self.ship(item)).map(|l| l.0);
        self.tell_pilot(id, ShellNews::Left { who: None, why });
        if let (Some(lead), Some(me)) = (lead.filter(|_| why != ShellEnd::CalledOff), self.mate(id)) {
            self.tell_pilot(lead, ShellNews::Left { who: Some(me.name), why });
        }
        self.part_from(id);
    }

    /// Ends what a ship has with a leader, and a course that was hers. The leader goes at her own pace again.
    pub(super) fn part_from(&mut self, id: EntityId) {
        let Some(s) = self.ships.get_mut(&id) else { return };
        let along = s.along.take();
        if waits(s) {
            (s.state.burn, s.onward) = (None, None);
        }
        let Some((lead, _)) = along.and_then(|item| self.ship(item)) else { return };
        let l = &self.ships[&lead];
        if let Some(c) = l.course.filter(|c| leads_off(l) && self.pace(lead) != c.speed) {
            _ = self.plot_ship(lead, c.to, c.over); // or it stays as it was, which works too
        }
    }

    fn tell_pilot(&mut self, ship: EntityId, news: ShellNews) {
        if let Some(who) = self.pilot_of(ship) {
            self.send(who, ToClient::Event(GameEvent::Shell(news)));
        }
    }

    /// Tells every pilot who burns with them and with whom they could, when that changes.
    fn tell_shells(&mut self) {
        let mut groups: BTreeMap<EntityId, (bool, Vec<Mate>)> = BTreeMap::new();
        for (id, s) in self.ships.iter().filter(|(_, s)| s.along.is_some()) {
            let Some(lead) = s.along.and_then(|item| self.ship(item)).map(|l| l.0) else { continue };
            groups.entry(*id).or_default().1.extend(self.mate(lead));
            let hers = groups.entry(lead).or_default();
            hers.0 = true;
            hers.1.extend(self.mate(*id));
        }
        let look = self.tick.0.is_multiple_of(SECOND);
        let mut news = Vec::new();
        for who in self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| *a) {
            let was = self.shells.told.get(&who);
            let now = self.flying(who).map_or_else(Told::default, |ship| {
                let (leads, with) = groups.get(&ship).cloned().unwrap_or_default();
                let goes = !leads && !with.is_empty();
                let offers = if goes { Vec::new() } else if look { self.offers(who, ship) } else { was.map_or_else(Vec::new, |w| w.offers.clone()) };
                Told { with, leads, offers }
            });
            if was.map_or(now != Told::default(), |w| *w != now) {
                news.push((who, now));
            }
        }
        for (who, now) in news {
            let Told { with, leads, offers } = now.clone();
            self.send(who, ToClient::Event(GameEvent::Shell(ShellNews::Now { with, leads, offers })));
            if now == Told::default() {
                self.shells.told.remove(&who);
            } else {
                self.shells.told.insert(who, now);
            }
        }
        self.shells.told.retain(|who, _| self.people.contains_key(who));
    }

    /// The ships of friends in sight and in reach that have a course and have not left yet.
    fn offers(&self, who: AccountId, ship: EntityId) -> Vec<Mate> {
        let (Some(me), Some(p)) = (self.ships.get(&ship), self.people.get(&who)) else { return Vec::new() };
        if is_lit(me) || me.state.held {
            return Vec::new();
        }
        let near = |id: EntityId| p.known.binary_search(&id).is_ok() && self.gap(id, ship).is_some_and(|(far, _)| far.length() <= REACH);
        self.ships.iter().filter(|(id, s)| **id != ship && leads_off(s) && near(**id)).filter_map(|(id, _)| {
            Some(Mate { name: self.friend_at(who, *id)?, ..self.mate(*id)? })
        }).collect()
    }
}
