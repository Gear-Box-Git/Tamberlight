//! Plays deliveries, one after another. Each tick it looks at what it knows and picks the next
//! thing to do. It keeps no place in a script, so it recovers from a cut line or a restarted
//! server in the way a person would: by looking around.

use crate::{link::{Incoming, Info, Link}, stand_in::*};
use glam::DVec3;
use std::collections::{BTreeMap, HashMap};
use tl_core::{
    msg::*,
    person::Stance,
    ship::PilotInput,
    EntityId, FrameId, ItemId, Pose, Tick, TICK_HZ,
};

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
    offer: Option<u64>,
    /// Crate of the open job.
    job: Option<ItemId>,
    balance: i64,
    cleared: bool,
    doors: [bool; 2],
}

pub struct Bot {
    slot: usize,
    goal: u64,
    known: Known,
    pending: Option<Pending>,
    wait_until: u64,
    /// What it is trying to do, for reports.
    pub doing: &'static str,
    pub done: u64,
    pub refusals: BTreeMap<String, u32>,
    pub faults: Vec<String>,
}

enum Next {
    Do(&'static str, Action),
    Move(&'static str, Control),
}
use Next::{Do, Move};

impl Bot {
    pub fn new(slot: usize, goal: u64) -> Self {
        Self {
            slot,
            goal,
            known: Known::default(),
            pending: None,
            wait_until: 0,
            doing: "starting",
            done: 0,
            refusals: BTreeMap::new(),
            faults: Vec::new(),
        }
    }
    pub fn finished(&self) -> bool {
        self.done >= self.goal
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
        } else if now >= self.wait_until && !self.finished() {
            match self.decide() {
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
                    k.job = active.first().and_then(|j| j.crates.first().copied());
                    k.offer = offers.first().map(|o| o.id);
                    self.done = k.offer.unwrap_or(self.done);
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
            FrameId::Interior(ship) => Some(pose.out_of(&self.known.seen.get(&ship)?.pose).pos),
            _ => Some(pose.pos),
        }
    }

    /// None while something needed is not known yet.
    fn decide(&self) -> Option<Next> {
        let k = &self.known;
        if k.tick == Tick(0) {
            return None;
        }
        let me = k.seen.get(&k.me?)?;
        let ship_id = k.ship?;
        let ship = k.seen.get(&ship_id)?;
        let here = self.world(k.me?)?;
        let Some(item) = k.job else {
            return Some(Do("accepting a job", Action::AcceptJob { offer: k.offer? }));
        };
        let crate_id = *k.seen.iter().find(|(_, s)| s.item == Some(item))?.0;
        let drop = terminal(VANTRY); // the real one comes from the job's data
        let crate_at = self.world(crate_id)?;
        let aboard = |id: EntityId| k.seen.get(&id).is_some_and(|s| s.pose.frame == FrameId::Interior(ship_id));
        let carrying = me.carrying == Some(crate_id);
        let loaded = !carrying && aboard(crate_id);
        let drop_site = site(drop);
        let going_to = if carrying || loaded { drop_site } else { site(crate_at) };
        let landed_at = [RING, VANTRY].into_iter().find(|p| pad(*p, self.slot).distance(ship.pose.pos) < 0.5 && ship.landed);

        if landed_at == Some(going_to) {
            if me.seated {
                return Some(Do("leaving the seat", Action::LeaveSeat));
            }
            if !carrying {
                if here.distance(crate_at) < REACH * 0.8 {
                    return Some(Do("picking up the crate", Action::PickUp { item: crate_id }));
                }
                return self.walk(here, crate_at, "walking to the crate");
            }
            if here.distance(drop) < REACH * 0.4 {
                let pose = Pose { pos: here, ..k.seen[&ship_id].pose };
                return Some(Do("handing over the crate", Action::Place { pose, strap: false }));
            }
            return self.walk(here, drop, "carrying the crate to the clinic");
        }
        if carrying {
            let hold = DVec3::new(0.0, 0.0, 3.0);
            if aboard(k.me?) && me.pose.pos.distance(hold) < 1.5 {
                return Some(Do("strapping in the crate", Action::Place { pose: me.pose, strap: true }));
            }
            return self.walk(here, ship.pose.pos + hold, "loading the crate");
        }
        if !me.seated {
            let seat = ship.pose.pos + SEAT;
            if here.distance(seat) < REACH * 0.6 {
                return Some(Do("taking the seat", Action::Interact { target: ship_id, point: SEAT_POINT.into() }));
            }
            return self.walk(here, seat, "walking to the seat");
        }
        if landed_at.is_some() && !k.cleared {
            return Some(Do("calling the tower", Action::HailTower { station: 0 }));
        }
        Some(Move("flying", Control::Pilot(fly(ship.pose.pos, ship.vel, pad(going_to, self.slot)))))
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
