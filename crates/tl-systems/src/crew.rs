use crate::{
    parts::*,
    spec::{Mount, Preset, Role, SystemsSpec},
    state::*,
};
use glam::DVec3;
use serde::{Deserialize, Serialize};
use tl_core::EntityId;

/// Somebody aboard. Where they stand and whether they can work come from the on-foot side.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Person {
    pub id: EntityId,
    pub room: usize,
    seat: Option<usize>,
    /// Conscious and able to use their hands.
    pub able: bool,
    task: Option<(Job, f64)>,
    /// The remote turret they are aiming.
    turret: Option<usize>,
}

impl Person {
    pub fn seat(&self) -> Option<usize> {
        self.seat
    }
    /// The seat they are doing any good in.
    pub fn working_seat(&self) -> Option<usize> {
        self.seat.filter(|_| self.able)
    }
    /// The remote turret they are aiming, while they are able to.
    pub fn turret(&self) -> Option<usize> {
        self.turret.filter(|_| self.able && self.seat.is_some())
    }
    /// What they are doing and the seconds left.
    pub fn task(&self) -> Option<(Job, f64)> {
        self.task
    }
}

/// Work done by hand, standing in the right room.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Job {
    /// Pull one dead glass fuse and push in a spare.
    SwapFuse(PartKind),
    /// Partial, and leaves a scar. Uses a patch.
    PatchPart(PartKind),
    /// Works for as long as there is fire in the room.
    Extinguish,
    SealBreach,
    /// Brings a collapsed shield back early.
    RaiseShields,
    LoadTube(usize),
    /// Shuts a runaway reactor down.
    StopReactor,
    /// Props up a broken hull, a tenth at a time and never past `PATCH_LIMIT`. Slow on a dead ship.
    BraceHull,
}

impl Job {
    pub fn seconds(self) -> f64 {
        match self {
            Job::SwapFuse(_) => 3.0,
            Job::PatchPart(_) => 10.0,
            Job::Extinguish => 1.0,
            Job::SealBreach => 6.0,
            Job::RaiseShields => 5.0,
            Job::LoadTube(_) => 20.0,
            Job::StopReactor => 5.0,
            Job::BraceHull => 12.0,
        }
    }

    /// Where it has to be done. `None` is any room.
    pub fn room(self, spec: &SystemsSpec) -> Option<usize> {
        match self {
            Job::SwapFuse(k) | Job::PatchPart(k) => Some(spec.bay(k).room),
            Job::RaiseShields => Some(spec.bay(PartKind::Shield).room),
            Job::StopReactor => Some(spec.bay(PartKind::Reactor).room),
            Job::LoadTube(t) => spec.tubes.get(t).map(|t| t.room),
            Job::Extinguish | Job::SealBreach | Job::BraceHull => None,
        }
    }

    /// The part it is done at. `None` is anywhere in the room.
    pub fn part(self) -> Option<PartKind> {
        match self {
            Job::SwapFuse(k) | Job::PatchPart(k) => Some(k),
            Job::RaiseShields => Some(PartKind::Shield),
            Job::StopReactor => Some(PartKind::Reactor),
            Job::LoadTube(_) | Job::Extinguish | Job::SealBreach | Job::BraceHull => None,
        }
    }

    /// Whether somebody whose feet are at `feet`, ship axes, can lay hands on it. Which room is for
    /// [`Job::room`]. At a working seat the fuse shelf is at hand. `slack` is how much further counts.
    pub fn in_reach(self, spec: &SystemsSpec, feet: DVec3, seated: bool, slack: f64) -> bool {
        (seated && matches!(self, Job::SwapFuse(_)))
            || self.part().is_none_or(|k| {
                let bay = spec.bay(k);
                (bay.at - feet).with_y(0.0).length() <= bay.reach + slack
            })
    }

    fn possible(self, s: &Systems, spec: &SystemsSpec, room: usize) -> Result<(), No> {
        let need = |ok: bool, no: No| if ok { Ok(()) } else { Err(no) };
        match self {
            Job::SwapFuse(k) => {
                need(s.part(k).fuses != 0xFF, No::NothingToDo)?;
                need(s.stores.fuses > 0, No::NoSupplies)
            }
            Job::PatchPart(k) => {
                let p = s.part(k);
                need(!p.spent, No::NeedsDock)?;
                need(p.health < PATCH_LIMIT, No::NothingToDo)?;
                need(s.stores.patches > 0, No::NoSupplies)
            }
            Job::Extinguish => need(s.rooms[room].fire > 0.0, No::NothingToDo),
            Job::SealBreach => {
                need(s.rooms[room].breach > 0.0, No::NothingToDo)?;
                need(s.stores.patches > 0, No::NoSupplies)
            }
            Job::RaiseShields => {
                need(s.part(PartKind::Shield).health > 0.0, No::Broken)?;
                need(s.shield.down.iter().any(|&d| d > 0.0), No::NothingToDo)
            }
            Job::LoadTube(t) => {
                let t = s.tubes.get(t).ok_or(No::NoSuchThing)?;
                need(!t.loaded, No::NothingToDo)?;
                need(t.spares > 0, No::NoSupplies)
            }
            Job::StopReactor => need(s.runaway.is_some(), No::NothingToDo),
            Job::BraceHull => {
                need(s.hull < spec.hull * PATCH_LIMIT, No::NothingToDo)?;
                need(s.stores.patches > 0, No::NoSupplies)
            }
        }
    }
}

/// What people aboard can ask of the ship. The server passes these on; [`order`] checks them.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum Order {
    Sit(usize),
    Stand,
    /// Take over a remote turret from a station that is not the pilot's, or let go of it.
    Turret(Option<usize>),
    Preset(Preset),
    /// One block from one column to another. `None` is the spare pile.
    MoveBlock { from: Option<Consumer>, to: Option<Consumer> },
    ShiftShield { from: usize, to: usize, amount: f64 },
    /// Send all the recharge to one side. The engineer's to give.
    FocusShield(Option<usize>),
    Door { door: usize, open: bool },
    Vent { room: usize, open: bool },
    /// Pump fuel to move the centre of mass, metres.
    Trim(DVec3),
    Start(Job),
    Stop,
}

/// Why not.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum No {
    NotAboard,
    CannotAct,
    NoSuchThing,
    Taken,
    WrongRoom,
    /// This control belongs to another station.
    WrongStation,
    SittingDown,
    NothingToDo,
    NoSupplies,
    NeedsDock,
    Broken,
    NoPower,
}

impl Systems {
    pub fn person(&self, id: EntityId) -> Option<&Person> {
        self.people.iter().find(|p| p.id == id)
    }
    pub fn person_mut(&mut self, id: EntityId) -> Option<&mut Person> {
        self.people.iter_mut().find(|p| p.id == id)
    }

    pub fn board(&mut self, id: EntityId, room: usize) {
        if room < self.rooms.len() && self.person(id).is_none() {
            self.people.push(Person { id, room, seat: None, able: true, task: None, turret: None });
        }
    }

    pub fn leave(&mut self, id: EntityId) {
        self.people.retain(|p| p.id != id);
    }

    /// The on-foot side says somebody walked into another room. Drops what they were doing.
    pub fn moved(&mut self, id: EntityId, room: usize) {
        if room >= self.rooms.len() {
            return;
        }
        if let Some(p) = self.person_mut(id).filter(|p| p.room != room) {
            p.room = room;
            p.seat = None;
            p.task = None;
            p.turret = None;
        }
    }
}

pub fn order(s: &mut Systems, spec: &SystemsSpec, who: EntityId, order: Order) -> Result<(), No> {
    let i = s.people.iter().position(|p| p.id == who).ok_or(No::NotAboard)?;
    if !s.people[i].able {
        return Err(No::CannotAct);
    }
    let role = s.people[i].seat.map(|x| spec.seats[x].role);
    let room = s.people[i].room;
    // The engineer has the fine controls. Without that seat aboard they fall to the pilot.
    let engineer = role == Some(Role::Engineer) || (role == Some(Role::Pilot) && !spec.has_role(Role::Engineer));
    let power = || if s.supply(spec) > 0.0 { Ok(()) } else { Err(No::NoPower) };
    match order {
        Order::Sit(seat) => {
            let at = spec.seats.get(seat).ok_or(No::NoSuchThing)?;
            if at.room != room {
                return Err(No::WrongRoom);
            }
            if s.people.iter().any(|p| p.seat == Some(seat) && p.id != who) {
                return Err(No::Taken);
            }
            s.people[i].seat = Some(seat);
            s.people[i].task = None;
            s.people[i].turret = None;
        }
        Order::Stand => {
            s.people[i].seat = None;
            s.people[i].turret = None;
        }
        Order::Turret(None) => s.people[i].turret = None,
        Order::Turret(Some(h)) => {
            if spec.hardpoints.get(h).map(|h| h.mount) != Some(Mount::Remote) {
                return Err(No::NoSuchThing);
            }
            let seat = s.people[i].seat.ok_or(No::WrongStation)?;
            let busy = spec.hardpoints.iter().any(|h| h.mount == Mount::Crewed(seat));
            if role == Some(Role::Pilot) || busy {
                return Err(No::WrongStation);
            }
            if s.people.iter().any(|p| p.id != who && p.turret() == Some(h)) {
                return Err(No::Taken);
            }
            s.people[i].turret = Some(h);
        }
        Order::Preset(p) => {
            if !engineer && role != Some(Role::Pilot) {
                return Err(No::WrongStation);
            }
            s.use_preset(spec, p);
        }
        Order::MoveBlock { from, to } => {
            if !engineer {
                return Err(No::WrongStation);
            }
            let used: u32 = s.blocks.iter().map(|&b| b as u32).sum();
            match from {
                Some(c) if s.blocks[c as usize] == 0 => return Err(No::NothingToDo),
                None if used >= s.limit(spec) => return Err(No::NothingToDo),
                _ => {}
            }
            if to.is_some_and(|c| s.blocks[c as usize] >= spec.power.most[c as usize]) || from == to {
                return Err(No::NothingToDo);
            }
            if let Some(c) = from {
                s.blocks[c as usize] -= 1;
            }
            if let Some(c) = to {
                s.blocks[c as usize] += 1;
            }
        }
        Order::ShiftShield { from, to, amount } => {
            if !engineer && role != Some(Role::Pilot) {
                return Err(No::WrongStation);
            }
            power()?;
            if s.shift_shield(spec, from, to, amount) <= 0.0 {
                return Err(No::NothingToDo);
            }
        }
        Order::FocusShield(side) => {
            if !engineer {
                return Err(No::WrongStation);
            }
            if side.is_some_and(|x| x >= s.shield.sides.len()) {
                return Err(No::NoSuchThing);
            }
            s.shield.focus = side;
        }
        Order::Door { door, open } => {
            let &(a, b) = spec.doors.get(door).ok_or(No::NoSuchThing)?;
            if room != a && room != b && !engineer {
                return Err(No::WrongRoom);
            }
            s.doors[door] = open;
        }
        Order::Vent { room: at, open } => {
            if at >= s.rooms.len() {
                return Err(No::NoSuchThing);
            }
            if at != room && !engineer && role != Some(Role::Pilot) {
                return Err(No::WrongStation);
            }
            s.rooms[at].venting = open;
        }
        Order::Trim(by) => {
            if !engineer {
                return Err(No::WrongStation);
            }
            power()?;
            if !by.is_finite() {
                return Err(No::NoSuchThing);
            }
            let most = spec.half * DVec3::new(0.02, 0.0, 0.03);
            s.trim = by.clamp(-most, most);
        }
        Order::Start(job) => {
            // An engineer reaches the fuse shelf from the seat, and a loader works the tubes from
            // theirs, with the hoist. Everybody else has to get up.
            let hoist = role == Some(Role::Loader) && matches!(job, Job::LoadTube(_));
            if s.people[i].seat.is_some() && role != Some(Role::Engineer) && !hoist {
                return Err(No::SittingDown);
            }
            if job.room(spec).is_some_and(|r| r != room) {
                return Err(No::WrongRoom);
            }
            job.possible(s, spec, room)?;
            let slow = if hoist { 0.6 } else if job == Job::BraceHull && s.hull <= 0.0 { 4.0 } else { 1.0 };
            s.people[i].task = Some((job, job.seconds() * slow));
        }
        Order::Stop => s.people[i].task = None,
    }
    Ok(())
}

/// Moves everybody's work on.
pub(crate) fn work(s: &mut Systems, spec: &SystemsSpec, dt: f64, events: &mut Vec<Event>) {
    for i in 0..s.people.len() {
        let Person { id, room, able, task: Some((job, left)), .. } = s.people[i] else { continue };
        // Somebody else may have finished it, or it may have got worse.
        if !able || job.possible(s, spec, room).is_err() {
            s.people[i].task = None;
            continue;
        }
        if job == Job::Extinguish {
            let r = &mut s.rooms[room];
            r.fire = (r.fire - 0.16 * dt).max(1.0e-6);
            continue;
        }
        let left = left - dt;
        if left > 0.0 {
            s.people[i].task = Some((job, left));
            continue;
        }
        s.people[i].task = None;
        finish(s, spec, job, room);
        events.push(Event::Done { who: id, job });
    }
}

fn finish(s: &mut Systems, spec: &SystemsSpec, job: Job, room: usize) {
    match job {
        Job::SwapFuse(k) => {
            s.stores.fuses -= 1;
            let f = &mut s.part_mut(k).fuses;
            *f |= *f + 1;
        }
        Job::PatchPart(k) => {
            s.stores.patches -= 1;
            let p = s.part_mut(k);
            p.health = PATCH_LIMIT;
            p.patched = true;
        }
        Job::Extinguish => {}
        Job::SealBreach => {
            s.stores.patches -= 1;
            s.rooms[room].breach = 0.0;
        }
        Job::RaiseShields => {
            for (side, down) in s.shield.sides.iter_mut().zip(&mut s.shield.down) {
                if *down > 0.0 {
                    *down = 0.0;
                    *side = side.max(spec.shield.strength * 0.2);
                }
            }
        }
        Job::LoadTube(t) => {
            s.tubes[t].loaded = true;
            s.tubes[t].spares -= 1;
        }
        Job::StopReactor => s.runaway = None,
        Job::BraceHull => {
            s.stores.patches -= 1;
            s.hull = (s.hull + spec.hull * 0.1).min(spec.hull * PATCH_LIMIT);
        }
    }
}

/// One line of the engineer's "fix first" list.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Fix {
    pub job: Job,
    pub room: usize,
    /// Metres on foot from where you are.
    pub distance: f64,
    /// Higher is worse.
    pub urgency: f64,
}

/// What to fix first, worst at the top, as seen from `from`. Lists only jobs that can be done now.
pub fn fix_first(s: &Systems, spec: &SystemsSpec, from: usize) -> Vec<Fix> {
    let mut jobs: Vec<(Job, usize, f64)> = Vec::new();
    let mut add = |job: Job, room: usize, urgency: f64| {
        if job.possible(s, spec, room).is_ok() {
            jobs.push((job, room, urgency));
        }
    };
    let reactor = spec.bay(PartKind::Reactor).room;
    add(Job::StopReactor, reactor, 100.0);
    add(Job::BraceHull, from, if s.hull <= 0.0 { 80.0 } else { 50.0 * (1.0 - s.hull / spec.hull) });
    for k in PartKind::ALL {
        let p = s.part(k);
        let worth = match k {
            PartKind::Reactor | PartKind::Engines => 1.0,
            PartKind::Cooler | PartKind::Shield => 0.8,
            PartKind::Scanner => 0.7,
            PartKind::AirPlant | PartKind::Tanks => 0.4,
            PartKind::LongDrive => 0.3,
        };
        let room = spec.bay(k).room;
        let missing = 1.0 - p.fuse_share();
        add(Job::SwapFuse(k), room, worth * if missing >= 1.0 { 75.0 } else { 25.0 + 30.0 * missing });
        add(Job::PatchPart(k), room, worth * if p.health <= 0.0 { 70.0 } else { 40.0 * (1.0 - p.health) });
    }
    for (i, r) in s.rooms.iter().enumerate() {
        add(Job::Extinguish, i, 50.0 + 40.0 * r.fire);
        add(Job::SealBreach, i, 20.0 + 7.0 * (1.0 - r.air));
    }
    add(Job::RaiseShields, spec.bay(PartKind::Shield).room, 60.0);
    for (t, tube) in spec.tubes.iter().enumerate() {
        add(Job::LoadTube(t), tube.room, 10.0);
    }
    let mut out: Vec<Fix> = jobs
        .into_iter()
        .filter_map(|(job, room, urgency)| Some(Fix { job, room, urgency, distance: spec.walk(from, room)? }))
        .collect();
    out.sort_by(|a, b| b.urgency.total_cmp(&a.urgency));
    out
}

/// What the one button of somebody in a room does, first choice at the top: whatever is killing the
/// people here comes before what is wrong with the ship.
pub fn fix_here(s: &Systems, spec: &SystemsSpec, room: usize) -> Vec<Fix> {
    let mut out: Vec<Fix> = fix_first(s, spec, room).into_iter().filter(|f| f.room == room).collect();
    out.sort_by_key(|f| match f.job {
        Job::StopReactor => 0,
        Job::Extinguish => 1,
        Job::SealBreach => 2,
        _ => 3,
    });
    out
}

/// Who may take a seat. Player ships never have computer-run crew, so the server asks this before
/// it puts anybody aboard.
pub fn may_crew(ship_belongs_to_player: bool, person_is_computer_run: bool) -> bool {
    !(ship_belongs_to_player && person_is_computer_run)
}
