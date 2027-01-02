//! Real people in a ship's seats and rooms.

use crate::{Aboard, Ask, Bill, Combat, Hull, Tell, To};
use glam::DVec3;
use serde::Deserialize;
use std::{collections::{BTreeMap, HashMap}, sync::OnceLock};
use tl_core::{msg::Refusal, EntityId};
use tl_systems::{crew, missiles, Fitted, Job, No, Order, Role, Status, Systems, SystemsSpec};

/// How far someone may lean from a panel they are working standing up, metres.
const LEAN: f64 = 1.6;

#[derive(Deserialize)]
struct Panels {
    #[serde(default)]
    terms: Vec<Panel>,
}
#[derive(Deserialize)]
struct Panel {
    name: String,
    pos: DVec3,
    reach: f64,
}

/// The working panels of a ship model, from the file its builder writes.
fn panel(model: &str, name: &str) -> Option<(DVec3, f64)> {
    static ALL: OnceLock<std::sync::Mutex<HashMap<String, Panels>>> = OnceLock::new();
    let mut all = ALL.get_or_init(Default::default).lock().unwrap_or_else(|e| e.into_inner());
    if !all.contains_key(model) {
        let text = tl_sim::cabin::cabin_file(model)?;
        all.insert(model.into(), serde_json::from_str(text).ok()?);
    }
    all[model].terms.iter().find(|t| t.name == name).map(|t| (t.pos, t.reach))
}

/// The room somebody stands in: the one that holds them, else the nearest. Measured at the waist:
/// the floor they stand on is also the ceiling of the room below.
fn room_at(spec: &SystemsSpec, feet: DVec3) -> usize {
    let at = feet + DVec3::Y * 0.9;
    let off = |i: &usize| ((at - spec.rooms[*i].at).abs() - spec.rooms[*i].half).max(DVec3::ZERO).length();
    (0..spec.rooms.len()).min_by(|a, b| off(a).total_cmp(&off(b))).unwrap_or(0)
}

/// Whether somebody can lay hands on a job from where they are. `slack` is how much further counts.
fn in_reach(feet: &BTreeMap<EntityId, DVec3>, sys: &Systems, spec: &SystemsSpec, who: EntityId, job: Job, slack: f64) -> bool {
    let seated = sys.person(who).is_some_and(|p| p.seat().is_some());
    feet.get(&who).is_none_or(|at| job.in_reach(spec, *at, seated, slack))
}

pub fn set_doors(h: &mut Hull, open: &dyn Fn(&str, &str) -> bool) {
    for (i, (a, b)) in h.spec.doors.iter().enumerate() {
        h.sys.doors[i] = open(&h.spec.rooms[*a].name, &h.spec.rooms[*b].name);
    }
}

/// Everything but who is aboard, which is saved with the people.
pub fn record(s: &Systems) -> Option<Vec<u8>> {
    let mut s = s.clone();
    s.people.clear();
    s.loose.iter_mut().for_each(|u| u.held = None);
    s.docked = false;
    serde_json::to_vec(&s).ok()
}

pub fn restore(bytes: &[u8], spec: &SystemsSpec) -> Option<Systems> {
    let mut s: Systems = serde_json::from_slice(bytes).ok()?;
    // None from before guns could be changed. One that this mount cannot carry gives way to her model's own.
    s.mounts.resize(spec.hardpoints.len(), Fitted { gun: None, paid: -1 });
    for (m, h) in s.mounts.iter_mut().zip(&spec.hardpoints) {
        let fits = m.gun.as_ref().is_none_or(|g| g.size <= h.size.saturating_sub(h.mount.size_cost()) && g.price().is_some());
        if m.paid < 0 || !fits {
            *m = Fitted { gun: h.fitted.clone(), paid: 0 };
        }
    }
    let fits = s.parts.len() == spec.bays.len()
        && s.rooms.len() == spec.rooms.len()
        && s.doors.len() == spec.doors.len()
        && s.shield.sides.len() == spec.shield.sides
        && s.shield.down.len() == spec.shield.sides
        && s.plates.len() == spec.plates.len()
        && s.guns.len() == spec.hardpoints.len()
        && s.racks.len() == spec.racks.len()
        && s.tubes.len() == spec.tubes.len()
        && s.people.is_empty()
        && s.hull.is_finite()
        && s.structure.is_finite();
    fits.then_some(s)
}

/// What the crew may see: everything but the dice.
pub fn shown(s: &Systems) -> Systems {
    s.without_dice()
}

fn refusal(no: No) -> Refusal {
    match no {
        No::NotAboard | No::WrongRoom | No::TooFar => Refusal::TooFar,
        No::Taken | No::SittingDown | No::HandsFull | No::TooHot => Refusal::Busy,
        No::CannotAct | No::WrongStation | No::NoPower | No::NeedsDock | No::Shut => Refusal::NotAllowed,
        No::NoSuchThing => Refusal::Invalid,
        No::NothingToDo | No::Broken => Refusal::Gone,
        No::NoSupplies | No::TooBig => Refusal::NoSpace,
    }
}

impl Combat {
    /// Puts everybody where the server says they are: room, seat or standing station.
    pub(crate) fn sync_people(&mut self, people: &[Aboard]) {
        for h in self.ships.values_mut().filter(|h| h.npc.is_none()) {
            let gone: Vec<_> = h.sys.people.iter().map(|p| p.id).collect();
            for id in gone.into_iter().filter(|id| !people.iter().any(|p| p.who == *id)) {
                h.sys.leave(id);
                h.standing.remove(&id);
                h.feet.remove(&id);
            }
        }
        for p in people {
            // Into another ship without being seen outside.
            for (id, h) in self.ships.iter_mut().filter(|(id, h)| **id != p.ship && h.npc.is_none() && h.sys.person(p.who).is_some()) {
                debug_assert_ne!(*id, p.ship);
                h.sys.leave(p.who);
                h.standing.remove(&p.who);
                h.feet.remove(&p.who);
            }
            let Some(h) = self.ships.get_mut(&p.ship) else { continue };
            let (sys, spec) = (&mut h.sys, &h.spec);
            let seat = p.seat.and_then(|n| spec.seats.iter().position(|s| s.name == n));
            if h.standing.get(&p.who).is_some_and(|(_, at)| p.seat.is_some() || at.distance(p.at) > LEAN) {
                h.standing.remove(&p.who);
            }
            let station = seat.or(h.standing.get(&p.who).map(|s| s.0));
            // A seat is in the room its ship's data says, however the person is measured.
            let room = station.map_or_else(|| room_at(spec, p.at), |s| spec.seats[s].room);
            if sys.person(p.who).is_none() {
                sys.board(p.who, room);
            }
            sys.moved(p.who, room);
            h.feet.insert(p.who, p.at);
            sys.loose.iter_mut().filter(|u| u.held == Some(p.who)).for_each(|u| u.at = p.at);
            // Walking away from a part drops the work on it.
            let away = |job: Job| !in_reach(&h.feet, sys, spec, p.who, job, 0.4);
            if sys.person(p.who).and_then(|me| me.task()).is_some_and(|(job, _)| away(job)) {
                let _ = tl_systems::order(sys, spec, p.who, Order::Stop);
            }
            let Some(me) = sys.person_mut(p.who) else { continue };
            me.able = p.able;
            if !p.able || me.seat() == station {
                continue;
            }
            match station {
                Some(s) => {
                    if tl_systems::order(sys, spec, p.who, Order::Sit(s)).is_err() {
                        h.standing.remove(&p.who);
                        continue;
                    }
                    // A gunner with no turret of their own gets the first free one. Everybody else has
                    // other work, and takes one when they ask.
                    let gunner = spec.seats[s].role == Role::Gunner;
                    for t in (0..spec.hardpoints.len()).filter(|_| gunner) {
                        if tl_systems::order(sys, spec, p.who, Order::Turret(Some(t))).is_ok() {
                            break;
                        }
                    }
                }
                None => drop(tl_systems::order(sys, spec, p.who, Order::Stand)),
            }
        }
    }

    /// Somebody standing in a ship uses one of its panels. `false` if it is not one of ours.
    pub fn use_panel(&mut self, ship: EntityId, who: EntityId, at: DVec3, name: &str) -> Result<bool, Refusal> {
        let Some(h) = self.ships.get_mut(&ship) else { return Ok(false) };
        let Some((pos, reach)) = panel(&h.model, name) else { return Ok(false) };
        let near = at.distance(pos) < reach + LEAN;
        if let Some(seat) = h.spec.seats.iter().position(|s| s.name == name) {
            if !near {
                return Err(Refusal::TooFar);
            }
            if h.standing.remove(&who).is_some() {
                return Ok(true);
            }
            if h.sys.seat_manned(seat) {
                return Err(Refusal::Busy);
            }
            h.standing.insert(who, (seat, at));
            return Ok(true);
        }
        let work = ["term_reactor", "term_drive", "term_cooler", "term_shield", "term_air", "term_extinguisher"];
        if !work.contains(&name) {
            return Ok(false);
        }
        if !near {
            return Err(Refusal::TooFar);
        }
        self.fix_here(ship, who).map(|()| true)
    }

    fn fix_here(&mut self, ship: EntityId, who: EntityId) -> Result<(), Refusal> {
        let h = self.ships.get_mut(&ship).ok_or(Refusal::Gone)?;
        let room = h.sys.person(who).ok_or(Refusal::TooFar)?.room;
        let busy = |job| h.is_docks(job) || h.sys.people.iter().any(|p| p.id != who && p.room == room && p.task().is_some_and(|t| t.0 == job));
        let mut all = crew::fix_here(&h.sys, &h.spec, room).into_iter().filter(|f| !busy(f.job)).peekable();
        all.peek().ok_or(Refusal::Gone)?;
        let job = all.find(|f| in_reach(&h.feet, &h.sys, &h.spec, who, f.job, 0.0)).ok_or(Refusal::TooFar)?.job;
        if h.sys.person(who).and_then(|p| p.task()).is_some_and(|(doing, _)| doing == job) {
            return Ok(()); // pressing again does not start it over
        }
        tl_systems::order(&mut h.sys, &h.spec, who, Order::Start(job)).map_err(refusal)
    }

    /// Does what somebody aboard asks. A bill has to be paid by the server, which then calls
    /// [`Combat::paid`].
    pub fn ask(&mut self, ship: EntityId, who: EntityId, ask: Ask) -> Result<Option<Bill>, Refusal> {
        if let Ask::FixHere = ask {
            return self.fix_here(ship, who).map(|()| None);
        }
        let goal = match ask {
            Ask::Target(Some(t)) => Some(self.ships.get(&t).filter(|_| t != ship).ok_or(Refusal::Gone)?.status()),
            _ => None,
        };
        let h = self.ships.get_mut(&ship).ok_or(Refusal::Gone)?;
        let me = h.sys.person(who).ok_or(Refusal::TooFar)?;
        let role = me.working_seat().map(|s| h.spec.seats[s].role);
        let need = |ok: bool| if ok { Ok(()) } else { Err(Refusal::NotAllowed) };
        match ask {
            // The server decides who sits where, and which doors are open.
            Ask::Order(Order::Sit(_) | Order::Stand | Order::Door { .. }) => return Err(Refusal::Invalid),
            Ask::Order(Order::Start(job)) if matches!(role, None | Some(Role::Engineer)) && !in_reach(&h.feet, &h.sys, &h.spec, who, job, 0.0) => return Err(Refusal::TooFar),
            Ask::Order(Order::Start(job)) if h.is_docks(job) => return Err(Refusal::Busy),
            Ask::Order(Order::Take(id)) if h.sys.unit(id).is_some_and(|u| h.feet.get(&who).is_none_or(|f| f.distance(u.at) > tl_systems::refit::GRAB)) => return Err(Refusal::TooFar),
            Ask::Refit(what) => {
                let at = h.feet.get(&who).copied().ok_or(Refusal::TooFar)?;
                return crate::dock::refit(ship, h, what, at).map(Some);
            }
            Ask::Order(o) => tl_systems::order(&mut h.sys, &h.spec, who, o).map_err(refusal)?,
            Ask::FixHere => {}
            Ask::Target(t) => {
                // An engineer has other work, until they take a turret.
                need(role.is_some_and(|r| r != Role::Engineer) || me.turret().is_some())?;
                if goal == Some(Status::Destroyed) {
                    return Err(Refusal::Gone);
                }
                if h.target != t {
                    (h.target, h.lock, h.tube_lock) = (t, 0.0, 0.0);
                }
            }
            Ask::Missile => {
                need(role == Some(Role::Pilot) && !h.track.held)?;
                if h.lock < 1.0 || h.sys.racks.iter().all(|n| *n == 0) {
                    return Err(Refusal::Busy);
                }
                h.launch = true;
            }
            Ask::Torpedo => {
                need(matches!(role, Some(Role::Pilot | Role::Loader)) && !h.track.held)?;
                if h.tube_lock < 1.0 || !h.sys.tubes.iter().any(|t| t.loaded) {
                    return Err(Refusal::Busy);
                }
                h.launch_tube = true;
            }
            Ask::Decoy(d) => {
                need(matches!(role, Some(Role::Pilot | Role::Scanner)))?;
                self.throw_decoy(ship, d)?;
            }
            Ask::Repair => return crate::dock::bill(ship, h).map(Some),
            Ask::Tow => return crate::dock::tow(ship, h).map(Some),
            // The server moves ships about, and only lets a pilot ask.
            Ask::Clamp | Ask::LetGo => need(role == Some(Role::Pilot))?,
            // For people outside, whom only the server knows.
            Ask::LayNet | Ask::CutNet => return Err(Refusal::Invalid),
        }
        Ok(None)
    }

    fn throw_decoy(&mut self, ship: EntityId, d: missiles::Decoy) -> Result<(), Refusal> {
        /// Seconds out at which a decoy can still fool a missile.
        const REACT: f64 = 3.0;
        let h = self.ships.get_mut(&ship).ok_or(Refusal::Gone)?;
        if h.sys.decoys[d as usize] == 0 {
            return Err(Refusal::NoSpace);
        }
        let near = self.missiles.values_mut().filter(|m| m.fly.target == Some(ship) && m.eta < REACT);
        match near.min_by(|a, b| a.eta.total_cmp(&b.eta)) {
            Some(m) => {
                let model = missiles_model(&m.fly.model);
                if missiles::decoy(&mut h.sys, &h.spec, d, model) {
                    m.fly.target = None;
                }
            }
            None => h.sys.decoys[d as usize] -= 1,
        }
        self.out.push((To::Seers(ship), Tell::Decoy { ship, kind: d }));
        Ok(())
    }
}

pub fn missiles_model(name: &str) -> &'static missiles::Missile {
    tl_systems::guns::Catalogue::builtin().missile(name).expect("only names from the list are launched")
}
