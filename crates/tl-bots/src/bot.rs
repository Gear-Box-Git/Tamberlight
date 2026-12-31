//! Does jobs, one after another. Each tick it looks at what it knows and picks the next
//! thing to do. It keeps no place in a script, so it recovers from a cut line or a restarted
//! server in the way a person would: by looking around.

use crate::{link::{Incoming, Info, Link}, stand_in::*};
use glam::DVec3;
use std::{collections::{BTreeMap, HashMap}, sync::Arc};
use tl_core::{
    msg::*,
    person::Stance,
    ship::PilotInput,
    EntityId, FrameId, ItemId, Pose, Tick, TICK_HZ,
};
use tl_jobs::Content;

struct Seen {
    item: Option<ItemId>,
    pose: Pose,
    vel: DVec3,
    landed: bool,
    seated: bool,
    carrying: Option<EntityId>,
}

struct Pending {
    seq: u32,
    what: &'static str,
    since: u64,
}

#[derive(Default)]
struct Known {
    me: Option<EntityId>,
    ship: Option<EntityId>,
    tick: Tick,
    seen: HashMap<EntityId, Seen>,
    offers: Vec<JobCard>,
    active: Vec<JobCard>,
    balance: i64,
    cleared: bool,
    doors: [bool; 2],
}

/// Players do not always do as they are told.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Habit {
    #[default]
    DoesAsTold,
    /// Takes the seat and calls the tower before loading anything.
    SitsFirst,
    /// Walks to the hangar first, so the job starts with its first step already behind it.
    AcceptsLate,
    /// Gives up once with a crate in hand, then starts again.
    AbandonsCarrying,
    /// Gives up once on the way, with the crate aboard.
    AbandonsFlying,
}

pub struct Bot {
    slot: usize,
    content: Arc<Content>,
    habit: Habit,
    /// The habit has been acted on.
    habit_done: bool,
    /// Set by whoever runs the bot, once it has done what was asked.
    pub finished: bool,
    known: Known,
    pending: Option<Pending>,
    wait_until: u64,
    /// What it is trying to do, for reports.
    pub doing: &'static str,
    pub refusals: BTreeMap<String, u32>,
    pub faults: Vec<String>,
}

/// What matters of what it sees right now.
struct View {
    here: DVec3,
    local: Pose,
    seated: bool,
    /// Inside its own ship.
    aboard: bool,
    carrying: Option<EntityId>,
    ship_id: EntityId,
    ship: DVec3,
    ship_vel: DVec3,
    landed_at: Option<DVec3>,
}

enum Next {
    Do(&'static str, Action),
    Move(&'static str, Control),
}
use Next::{Do, Move};

impl Bot {
    pub fn new(slot: usize, content: Arc<Content>, habit: Habit) -> Self {
        Self {
            slot,
            content,
            habit,
            habit_done: false,
            finished: false,
            known: Known::default(),
            pending: None,
            wait_until: 0,
            doing: "starting",
            refusals: BTreeMap::new(),
            faults: Vec::new(),
        }
    }
    pub fn balance(&self) -> i64 {
        self.known.balance
    }
    pub fn position(&self) -> Option<DVec3> {
        self.world(self.known.me?)
    }

    pub fn step(&mut self, now: u64, link: &mut impl Link) {
        if !link.connected() {
            self.known = Known::default();
            self.pending = None;
            self.doing = "reconnecting";
            link.connect();
            return;
        }
        for m in link.poll() {
            self.learn(now, m);
        }
        let mut control = Control::None;
        if let Some(p) = &self.pending {
            if now > p.since + 20 * TICK_HZ as u64 {
                self.faults.push(format!("no answer to \"{}\" in 20 s", p.what));
                self.pending = None;
            }
        } else if now >= self.wait_until && !self.finished {
            match self.act_on_habit().or_else(|| self.decide()) {
                Some(Do(what, action)) => {
                    self.doing = what;
                    self.pending = Some(Pending { seq: link.request(action), what, since: now });
                }
                Some(Move(what, c)) => {
                    self.doing = what;
                    control = c;
                }
                None => {}
            }
        }
        link.send_input(InputFrame { tick: Tick(now), control });
    }

    fn learn(&mut self, now: u64, m: Incoming) {
        let k = &mut self.known;
        match m {
            Incoming::Msg(ToClient::Welcome { you, .. }) => k.me = Some(you),
            Incoming::Msg(ToClient::Reply { seq, result }) => {
                let Some(p) = self.pending.take_if(|p| p.seq == seq) else {
                    return self.faults.push(format!("answer to request {seq}, which is not open"));
                };
                if let Err(why) = result {
                    *self.refusals.entry(format!("{}: {why:?}", p.what)).or_default() += 1;
                }
                self.wait_until = now + 10; // let snapshots catch up with the answer
            }
            Incoming::Msg(ToClient::Spawn { id, item, pose, .. }) => {
                if let Some(i) = item.filter(|_| k.seen.iter().any(|(other, s)| *other != id && s.item == item)) {
                    self.faults.push(format!("sees item {} twice", i.0));
                }
                k.seen.insert(id, Seen { item, pose, vel: DVec3::ZERO, landed: false, seated: false, carrying: None });
            }
            Incoming::Msg(ToClient::Despawn { id }) => {
                k.seen.remove(&id);
            }
            Incoming::Msg(ToClient::Combat(_)) => {} // these bots do not fight
            Incoming::Msg(ToClient::Event(e)) => match e {
                GameEvent::PointChanged { target, point, open } if point == DOOR => {
                    if let Some(d) = k.doors.get_mut((target.0 as usize).wrapping_sub(1)) {
                        *d = open > 0.5;
                    }
                }
                GameEvent::Tower { line: TowerLine::Cleared { .. }, .. } => k.cleared = true,
                GameEvent::Tower { line: TowerLine::Landed, .. } => k.cleared = false,
                GameEvent::Paid { amount, balance } => {
                    if balance != k.balance + amount {
                        self.faults.push(format!("paid {amount} but balance went from {} to {balance}", k.balance));
                    }
                    k.balance = balance;
                }
                GameEvent::Jobs { offers, active, balance } => {
                    k.balance = balance;
                    (k.offers, k.active) = (offers, active);
                }
                GameEvent::CrateDamaged { .. } => self.faults.push("a crate was damaged".into()),
                _ => {}
            },
            Incoming::Snapshot(s) => {
                if s.tick <= k.tick {
                    return;
                }
                k.tick = s.tick;
                for e in s.entities {
                    if let Some(seen) = k.seen.get_mut(&e.id) {
                        seen.pose = e.pose;
                        seen.vel = e.vel.linear;
                        // The stand-in shows gear out only on the ground; no message says "landed" yet (issue #2).
                        seen.landed = e.ship.is_some_and(|s| s.gear == 1.0);
                        seen.seated = e.person.is_some_and(|p| p.stance == Stance::Seated);
                        seen.carrying = e.person.and_then(|p| p.carrying);
                    }
                }
            }
            Incoming::Info(i) => match i {
                Info::YourShip(id) => k.ship = Some(id),
            },
        }
    }

    fn world(&self, id: EntityId) -> Option<DVec3> {
        let pose = self.known.seen.get(&id)?.pose;
        match pose.frame {
            FrameId::Interior(ship) | FrameId::Beside(ship) => Some(pose.out_of(&self.known.seen.get(&ship)?.pose).pos),
            _ => Some(pose.pos),
        }
    }

    /// None while something needed is not known yet.
    fn look(&self) -> Option<View> {
        let k = &self.known;
        if k.tick == Tick(0) {
            return None;
        }
        let me = k.seen.get(&k.me?)?;
        let ship_id = k.ship?;
        let ship = k.seen.get(&ship_id)?;
        let landed_at = [RING, VANTRY].into_iter().find(|p| pad(*p, self.slot).distance(ship.pose.pos) < 0.5 && ship.landed);
        Some(View {
            here: self.world(k.me?)?,
            local: me.pose,
            seated: me.seated,
            aboard: me.pose.frame == FrameId::Interior(ship_id),
            carrying: me.carrying,
            ship_id,
            ship: ship.pose.pos,
            ship_vel: ship.vel,
            landed_at,
        })
    }

    fn act_on_habit(&mut self) -> Option<Next> {
        if self.habit_done || self.habit == Habit::DoesAsTold {
            return None;
        }
        let v = self.look()?;
        let job = self.known.active.first().map(|j| j.id);
        match self.habit {
            Habit::AcceptsLate => {
                let hangar = site_at("corrin.hangar");
                if v.here.distance(hangar) < REACH {
                    self.habit_done = true;
                    return None;
                }
                self.walk(v.here, hangar, "walking to the hangar without a job")
            }
            Habit::SitsFirst => {
                job?;
                if self.known.cleared {
                    self.habit_done = true;
                    return None;
                }
                if v.seated { Some(call_tower(&v)) } else { self.take_seat(&v) }
            }
            _ => {
                let now = if self.habit == Habit::AbandonsCarrying { v.carrying.is_some() } else { v.seated && v.landed_at.is_none() };
                let job = job.filter(|_| now)?;
                self.habit_done = true;
                Some(Do("giving up the job", Action::AbandonJob { job }))
            }
        }
    }

    fn decide(&self) -> Option<Next> {
        let k = &self.known;
        let v = self.look()?;
        let Some(job) = k.active.first() else {
            let starts_here = |o: &&JobCard| site(site_at(&self.content.jobs[&o.key].from)) == site(v.ship);
            let offer = k.offers.iter().find(starts_here).or(k.offers.first())?.id;
            return Some(Do("accepting a job", Action::AcceptJob { offer }));
        };
        let def = &self.content.jobs[&job.key];
        let to = site_at(&def.to);
        let crates: Vec<(EntityId, DVec3, bool)> = k
            .seen
            .iter()
            .filter(|(_, s)| s.item.is_some_and(|i| job.crates.contains(&i)))
            .filter_map(|(id, s)| Some((*id, self.world(*id)?, s.pose.frame == FrameId::Interior(v.ship_id))))
            .collect();
        if crates.len() < job.crates.len() {
            return None; // not all seen yet
        }
        if v.carrying.is_some() {
            if v.landed_at == Some(site(to)) {
                if v.here.distance(to) < REACH * 0.4 {
                    let pose = Pose { pos: v.here, ..k.seen[&v.ship_id].pose };
                    return Some(Do("handing over a crate", Action::Place { pose, strap: false }));
                }
                return self.walk(v.here, to, "carrying a crate to its buyer");
            }
            let hold = DVec3::new(0.0, 0.0, 3.0);
            if v.aboard && v.local.pos.distance(hold) < 1.5 {
                return Some(Do("strapping in a crate", Action::Place { pose: v.local, strap: true }));
            }
            return self.walk(v.here, v.ship + hold, "loading a crate");
        }
        // Whatever is not aboard comes first, then the trip, then unloading.
        let next = crates.iter().filter(|c| !c.2).min_by_key(|c| c.0).or(crates.iter().min_by_key(|c| c.0))?;
        let (crate_id, crate_at, loaded) = *next;
        let going_to = if loaded { site(to) } else { site(crate_at) };
        if v.landed_at == Some(going_to) {
            if v.seated {
                return Some(Do("leaving the seat", Action::LeaveSeat));
            }
            if v.here.distance(crate_at) < REACH * 0.8 {
                return Some(Do("picking up a crate", Action::PickUp { item: crate_id }));
            }
            return self.walk(v.here, crate_at, "walking to a crate");
        }
        if !v.seated {
            return self.take_seat(&v);
        }
        if v.landed_at.is_some() && !k.cleared {
            return Some(call_tower(&v));
        }
        Some(Move("flying", Control::Pilot(fly(v.ship, v.ship_vel, pad(going_to, self.slot)))))
    }

    fn take_seat(&self, v: &View) -> Option<Next> {
        let seat = v.ship + SEAT;
        if v.here.distance(seat) < REACH * 0.6 {
            return Some(Do("taking the seat", Action::Interact { target: v.ship_id, point: SEAT_POINT.into() }));
        }
        self.walk(v.here, seat, "walking to the seat")
    }

    /// One leg at a time: out of the ship, through the hall door, into the ship.
    fn walk(&self, here: DVec3, to: DVec3, what: &'static str) -> Option<Next> {
        let ship = self.known.seen.get(&self.known.ship?)?.pose.pos;
        let in_ship = |p: DVec3| (p.x - ship.x).abs() < SHIP_HALF.x && (p.z - ship.z).abs() < SHIP_HALF.z;
        let place = site(here);
        let wall = place.z + WALL_Z;
        let ramp = ship + DVec3::Z * SHIP_HALF.z;
        // Go through a gap at `at`, towards +z or -z.
        let through = |at: DVec3, way: f64| {
            let aim = if (here.x - at.x).abs() > 0.5 { -2.0 * way } else { 2.0 * way };
            at + DVec3::Z * aim
        };
        let aim = if in_ship(here) && !in_ship(to) {
            through(ramp, 1.0)
        } else if (here.z > wall) != (to.z > wall) {
            let at = place + DVec3::Z * WALL_Z;
            let door = (place != RING) as usize;
            if here.distance(at) < REACH + 0.5 && !self.known.doors[door] {
                return Some(Do("opening the door", Action::Interact { target: EntityId(door as u64 + 1), point: DOOR.into() }));
            }
            through(at, if to.z > wall { 1.0 } else { -1.0 })
        } else if in_ship(to) && !in_ship(here) {
            through(ramp, -1.0)
        } else {
            to
        };
        let gap = DVec3::new(aim.x - here.x, 0.0, aim.z - here.z);
        let far = gap.length();
        let pace = DVec3::NEG_Z * (far / 1.5).min(1.0);
        let input = FootInput { move_dir: pace, yaw: (-gap.x).atan2(-gap.z), run: far > 6.0, ..Default::default() };
        Some(Move(what, Control::Foot(input)))
    }
}

fn call_tower(v: &View) -> Next {
    Do("calling the tower", Action::HailTower { station: (site(v.ship) != RING) as u16 })
}

/// The Ring or Vantry, whichever is nearer.
fn site(p: DVec3) -> DVec3 {
    if p.distance(RING) < p.distance(VANTRY) { RING } else { VANTRY }
}

/// Flies the stand-in's thruster box. The real ship will use the autopilot in `tl-flight`.
fn fly(pos: DVec3, vel: DVec3, pad: DVec3) -> PilotInput {
    let left = pad - pos;
    let across = DVec3::new(left.x, 0.0, left.z);
    let leaving = [RING, VANTRY].iter().any(|p| across.length() > 500.0 && pos.distance(*p) < 500.0 && pos.y < p.y + 80.0);
    let want = if leaving {
        DVec3::Y * 20.0
    } else if across.length() < 2.0 {
        across * 0.4 - DVec3::Y * (-left.y * 0.25).clamp(1.0, 20.0)
    } else {
        let go = left + DVec3::Y * 150.0;
        let d = go.length();
        go.normalize_or_zero() * (20.0 * d).sqrt().min(d * 0.4).min(800.0)
    };
    PilotInput { translate: ((want - vel) / (1.5 * 30.0)).clamp(DVec3::NEG_ONE, DVec3::ONE), gear_down: left.length() < 400.0, ..Default::default() }
}
