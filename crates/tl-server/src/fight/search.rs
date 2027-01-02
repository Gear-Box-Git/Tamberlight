//! Officers of a patrol who come aboard a ship at Lockdown. They step in through an outer door that the
//! patrol has sealed with its collar, one goes through the rooms while the other keeps an eye on the
//! pilot, and they leave the way they came. `rounds.rs`, beside this folder, says when.

use super::{aboard::{next_door, room_at, spots, Next}, *};
use crate::game::PILOT;
use tl_sim::cabin::{cabin, Cabin, CabinDoor};

/// The first looks through the rooms, and the others stay with the pilot.
const TEAM: [&str; 2] = ["guard", "guard_heavy"];
/// The most rooms they look into.
const ROOMS: usize = 4;
/// Ticks for each look round, and the most to get to a room.
const LOOK: u64 = 3 * SECOND;
const WALK: u64 = 15 * SECOND;
/// Nobody is kept longer than this by a search, or by officers who cannot find the way out.
const LONGEST: u64 = 90 * SECOND;
const LEAVES: u64 = 90 * SECOND;
/// How fast they come through the door, m/s, and ticks between one and the next.
const STEPS_IN: f64 = 1.5;
const APART: u64 = 2 * SECOND;
/// They give the door this much longer to shut behind them than it needs, seconds.
const SHUTS: f64 = 3.0;
/// Near enough to where they were going, metres.
const THERE: f64 = 0.9;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Searching {
    /// Nobody of theirs is aboard.
    No,
    Looks,
    /// They have seen what they came for.
    Looked,
}

#[derive(Clone, Copy, PartialEq)]
enum Way {
    In,
    Aboard,
    /// At the door again, and through it.
    Out,
}

struct Officer {
    who: AccountId,
    way: Way,
    /// Since when they have been on their way to the next place.
    since: Tick,
    /// When they got there.
    there: Option<Tick>,
    rooms: Vec<DVec3>,
    /// Stays in the first of `rooms`, and watches the pilot.
    watches: bool,
}

pub(super) struct Search {
    door: String,
    inside: DVec3,
    outside: DVec3,
    began: Tick,
    /// The door is shut behind them. It can be a hatch in the floor, which nobody should walk over before.
    shut: bool,
    /// Ticks they wait for it.
    shuts: u64,
    /// When the last of them was in.
    in_at: Option<Tick>,
    /// Since when they have been leaving.
    leaves: Option<Tick>,
    team: Vec<Officer>,
}

/// The way in that lets the least air out: the smallest of her outer doors, and where to stand on each side.
fn way_in(c: &Cabin) -> Option<(&CabinDoor, DVec3, DVec3)> {
    let size = |d: &&CabinDoor| d.size[0] * d.size[1];
    let door = c.doors.iter().filter(|d| d.is_outer()).min_by(|a, b| size(a).total_cmp(&size(b)))?;
    let way = c.way_out(door)?;
    let on = door.pos - way.out.with_y(0.0).normalize_or_zero() * 1.0;
    let inside = DVec3 { y: c.deck_under(on + DVec3::Y * 0.5).unwrap_or(door.pos.y) + 0.02, ..on };
    Some((door, inside, door.pos + way.out * way.long.max(1.3)))
}

impl Search {
    /// To let everybody in, and out again once the last of them stands by it.
    fn wants_door(&self) -> bool {
        self.team.iter().any(|o| o.way == Way::In) || self.team.iter().all(|o| o.way == Way::Out)
    }
}

impl Fight {
    /// Sends officers into this ship. False if there is no way to walk about in her.
    pub fn search_ship(&mut self, h: &mut Here, ship: EntityId) -> bool {
        let Some(c) = h.around.ships.iter().find(|s| s.id == ship).and_then(|s| cabin(s.model)) else { return false };
        let Some((door, inside, outside)) = way_in(c) else { return false };
        let reached = |p: &DVec3| next_door(h.around, ship, inside, *p) != Next::NoWay;
        let all: Vec<DVec3> = spots(h.around, ship).into_iter().map(|p| p.pos).filter(reached).collect();
        let name = |p: DVec3| room_at(c, p).map_or("", |r| c.rooms[r].name.as_str());
        // One spot in each room. The hold is what they came for.
        let mut rooms: Vec<DVec3> = Vec::new();
        for p in &all {
            if !rooms.iter().any(|r| name(*r) == name(*p)) {
                rooms.push(*p);
            }
        }
        rooms.sort_by_key(|p| !name(*p).contains("hold"));
        rooms.truncate(ROOMS);
        let mut at = inside;
        for i in 0..rooms.len() {
            let next = (i..rooms.len()).min_by(|a, b| rooms[*a].distance(at).total_cmp(&rooms[*b].distance(at))).expect("not empty");
            rooms.swap(i, next);
            at = rooms[i];
        }
        if rooms.is_empty() {
            return false;
        }
        let seat = c.seat(PILOT).map(|s| s.pos);
        let by_pilot = seat.and_then(|s| all.iter().copied().filter(|p| p.distance(s) > 1.0).min_by(|a, b| a.distance(s).total_cmp(&b.distance(s))));
        let way = (inside - outside).with_y(0.0).normalize_or(DVec3::NEG_Z);
        let pose = Pose { frame: FrameId::Interior(ship), pos: outside, rot: DQuat::from_rotation_arc(DVec3::NEG_Z, way) };
        let (tick, team) = (h.tick(), TEAM.iter().enumerate().map(|(n, kind)| {
            let names = &self.data.kinds[*kind].names;
            let name = names[(ship.0 as usize + n) % names.len()].clone();
            self.police.officers += 1;
            let who = npc_account(&format!("officer.{}", self.police.officers));
            self.arrive(h, who, kind, name, pose, npc::Of::Search { ship });
            let watches = n > 0;
            let rooms = if watches { by_pilot.into_iter().collect() } else { rooms.clone() };
            Officer { who, way: Way::In, since: Tick(h.tick().0 + n as u64 * APART), there: None, rooms, watches }
        }).collect());
        self.searches.insert(ship, Search { door: door.name.clone(), inside, outside, began: tick, shut: false, shuts: ((door.seconds + SHUTS) * SECOND as f64) as u64, in_at: None, leaves: None, team });
        true
    }

    pub fn searching(&self, ship: EntityId, tick: Tick) -> Searching {
        match self.searches.get(&ship) {
            None => Searching::No,
            Some(s) if s.team.iter().any(|o| !o.watches && !o.rooms.is_empty()) && tick.0 < s.began.0 + LONGEST => Searching::Looks,
            Some(_) => Searching::Looked,
        }
    }

    /// Officers in this ship, hurt or not.
    pub fn officers(&self, ship: EntityId) -> impl Iterator<Item = (AccountId, &Fighter)> {
        self.fighters.iter().filter(move |(_, f)| f.mind.as_ref().is_some_and(|m| matches!(m.of, npc::Of::Search { ship: s } if s == ship))).map(|(a, f)| (*a, f))
    }

    /// The outer door of each ship that officers are aboard, and whether they want it open now.
    pub fn collars(&self) -> Vec<(EntityId, String, bool)> {
        self.searches.iter().map(|(ship, s)| (*ship, s.door.clone(), s.wants_door())).collect()
    }

    /// Takes officers through the door and from room to room. Returns those who are in the doorway, who
    /// go by this and not on their own feet.
    pub(super) fn move_officers(&mut self, h: &Here) -> Vec<AccountId> {
        let tick = h.tick();
        let mut all = std::mem::take(&mut self.searches);
        let (mut between, mut gone) = (Vec::new(), Vec::new());
        for (ship, s) in &mut all {
            let Some(hull) = h.around.ships.iter().find(|a| a.id == *ship) else {
                s.team.clear();
                continue;
            };
            // Whatever ended the stop, they have no more business here.
            if s.leaves.is_none() && !self.ship_is_stopped(*ship) {
                s.leaves = Some(tick);
            }
            let late = s.leaves.is_some_and(|t| tick.0 > t.0 + LEAVES);
            let open = hull.doors.open(&s.door) > 0.9;
            // One of them can be in the way of it.
            let all_in = s.team.iter().filter(|o| o.way != Way::In).map(|o| o.since).max().filter(|_| s.team.iter().all(|o| o.way != Way::In));
            let waited = tick.0 > s.in_at.or(all_in).map_or(u64::MAX, |t| t.0 + s.shuts);
            s.in_at = s.in_at.or(all_in);
            s.shut |= all_in.is_some() && (hull.doors.open(&s.door) <= 0.0 || waited);
            let all_out = s.team.iter().all(|o| o.way == Way::Out);
            s.team.retain_mut(|o| {
                let Some(f) = self.fighters.get_mut(&o.who).filter(|f| f.body.is_up()) else { return false };
                let fights = f.mind.as_ref().is_some_and(|m| m.foe.is_some());
                if fights && o.way != Way::In {
                    (o.way, o.since, o.there) = (Way::Aboard, tick, None);
                    return true;
                }
                if late {
                    gone.push(o.who);
                    return false;
                }
                if o.way == Way::Aboard && !s.shut {
                    o.since = tick;
                    return true;
                }
                let to = match o.way {
                    Way::In => s.inside,
                    Way::Out => s.outside,
                    Way::Aboard if s.leaves.is_some() => {
                        if f.foot.pos.distance(s.inside) < THERE {
                            o.way = Way::Out;
                        }
                        return true;
                    }
                    Way::Aboard => {
                        let Some(room) = o.rooms.first() else { return true };
                        if o.there.is_none() && (f.foot.pos.distance(*room) < THERE || tick.0 > o.since.0 + WALK) {
                            o.there = Some(tick);
                        }
                        if !o.watches && o.there.is_some_and(|t| tick.0 > t.0 + LOOK) {
                            o.rooms.remove(0);
                            (o.since, o.there) = (tick, None);
                        }
                        return true;
                    }
                };
                between.push(o.who);
                let left = to - f.foot.pos;
                let step = STEPS_IN * TICK_DT;
                f.input = npc::still(&f.foot);
                if !open || !all_out && o.way == Way::Out || tick < o.since {
                    f.foot.vel = DVec3::ZERO;
                } else if left.length() > step {
                    f.foot.vel = left.normalize() * STEPS_IN;
                    f.foot.pos += left.normalize() * step;
                    npc::face(&mut f.input, &f.foot, left.with_y(0.0));
                    (f.foot.look_yaw, f.foot.last_input_yaw) = (f.input.yaw, f.input.yaw);
                } else if o.way == Way::In {
                    (f.foot.pos, f.foot.vel) = (to, DVec3::ZERO);
                    (o.way, o.since) = (Way::Aboard, tick);
                } else {
                    gone.push(o.who);
                    return false;
                }
                true
            });
        }
        all.retain(|_, s| !s.team.is_empty());
        self.searches = all;
        for who in gone {
            self.fighters.remove(&who);
        }
        between
    }

    /// Whether they are between the two ships, where nobody goes without a helmet.
    pub(super) fn comes_aboard(&self, who: AccountId) -> bool {
        self.searches.values().any(|s| s.team.iter().any(|o| o.who == who && o.way != Way::Aboard))
    }

    /// Where an officer with nothing else to do goes next.
    pub(super) fn errand(&self, who: AccountId) -> Option<Pose> {
        let (ship, s, o) = self.searches.iter().find_map(|(ship, s)| Some((ship, s, s.team.iter().find(|o| o.who == who)?)))?;
        if !s.shut {
            return None;
        }
        let to = if s.leaves.is_some() { s.inside } else { *o.rooms.first()? };
        Some(Pose { frame: FrameId::Interior(*ship), pos: to, rot: DQuat::IDENTITY })
    }

    /// The pilot this officer keeps an eye on.
    pub(super) fn watched_by(&self, who: AccountId) -> Option<AccountId> {
        let (ship, _) = self.searches.iter().find(|(_, s)| s.leaves.is_none() && s.team.iter().any(|o| o.who == who && o.watches))?;
        self.stopped_pilot(*ship)
    }
}
