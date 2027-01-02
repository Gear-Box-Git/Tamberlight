//! Fighting inside a ship: who defends her, and who holds her.

use super::*;
use tl_sim::cabin::{cabin, Cabin};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Holds {
    /// Someone of her crew is still on their feet and has not given up.
    Crew,
    /// All of her crew are out of the fight, and this boarder stands in her.
    Boarders(AccountId),
    Nobody,
}

/// Room that a person needs to be put somewhere, metres each way.
const ELBOWS: f64 = 0.45;

impl Fight {
    /// Puts these people in a ship as her crew, one for each entry, by their kinds in
    /// `data/fight/fight.ron`. Returns how many found room. Call it once for each ship.
    pub fn man(&mut self, h: &mut Here, ship: EntityId, kinds: &[&str]) -> usize {
        let spots = spots(h.around, ship);
        let mut there = 0;
        for (n, (kind, pose)) in kinds.iter().zip(spots).enumerate() {
            let Some(spec) = self.data.kinds.get(*kind) else { continue };
            let name = spec.names[(ship.0 as usize + n) % spec.names.len()].clone();
            let who = npc_account(&format!("aboard.{}.{n}", ship.0));
            self.arrive(h, who, kind, name, pose, npc::Of::Ship { ship, n });
            there += 1;
        }
        there
    }

    pub fn holds(&self, ship: EntityId) -> Holds {
        let fights = |f: &&Fighter| f.body.is_up() && !f.given_up;
        if self.crew(ship).any(|(_, f)| fights(&f)) {
            return Holds::Crew;
        }
        let in_her = |f: &Fighter| f.online && f.foot.frame == FrameId::Interior(ship);
        let boarder = self.fighters.iter().find(|(_, f)| !f.is_npc() && in_her(f) && fights(f));
        boarder.map_or(Holds::Nobody, |(a, _)| Holds::Boarders(*a))
    }

    /// How many of her crew can still fight for her.
    pub fn fighting(&self, ship: EntityId) -> usize {
        self.crew(ship).filter(|(_, f)| f.body.is_up() && !f.given_up).count()
    }

    /// Her crew, alive or not.
    pub fn crew(&self, ship: EntityId) -> impl Iterator<Item = (AccountId, &Fighter)> {
        self.fighters.iter().filter(move |(_, f)| matches!(&f.mind, Some(m) if matches!(m.of, npc::Of::Ship { ship: s, .. } if s == ship))).map(|(a, f)| (*a, f))
    }

    /// Her crew were fetched by friends.
    pub fn forget_crew(&mut self, ship: EntityId) {
        self.fighters.retain(|_, f| !matches!(&f.mind, Some(m) if matches!(m.of, npc::Of::Ship { ship: s, .. } if s == ship)));
    }

    /// Crews of ships that are gone go with them.
    pub(super) fn lost_with_ships(&mut self, around: &Around) {
        self.fighters.retain(|_, f| match f.mind.as_ref().map(|m| &m.of) {
            Some(npc::Of::Ship { ship, .. } | npc::Of::Search { ship }) => around.ships.iter().any(|s| s.id == *ship),
            _ => true,
        });
    }
}

/// Places to stand in a ship, one in each room in turn, those with the most room first.
pub(super) fn spots(around: &Around, ship: EntityId) -> Vec<Pose> {
    let Some(c) = around.ships.iter().find(|s| s.id == ship).and_then(|s| cabin(s.model)) else { return Vec::new() };
    let frame = FrameId::Interior(ship);
    let stands = |x: f64, z: f64, room: &tl_sim::cabin::Room| {
        let from = DVec3::new(x, room.max.y.min(room.min.y + 2.0), z);
        let floor = around.struck(frame, from, DVec3::NEG_Y * 2.6).filter(|s| s.part > 0.0 && s.normal.y > 0.9)?;
        let at = from - DVec3::Y * 2.6 * floor.part;
        let low = at + DVec3::Y * 0.35;
        let free = around.clear(frame, low, at + DVec3::Y * 1.8)
            && [DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z].iter().all(|d| [0.35, 1.2].iter().all(|up| around.clear(frame, at + DVec3::Y * *up, at + DVec3::Y * *up + *d * ELBOWS)));
        free.then_some(at + DVec3::Y * 0.02)
    };
    let mut rooms: Vec<Vec<DVec3>> = c.rooms.iter().map(|r| {
        let (mid, half) = ((r.min + r.max) / 2.0, (r.max - r.min) / 2.0);
        let mut out = Vec::new();
        for (x, z) in [(0.0, 0.0), (0.5, 0.5), (-0.5, -0.5), (0.5, -0.5), (-0.5, 0.5), (0.0, 0.6), (0.0, -0.6)] {
            out.extend(stands(mid.x + half.x * x, mid.z + half.z * z, r));
        }
        out
    }).collect();
    rooms.sort_by_key(|r| std::cmp::Reverse(r.len()));
    let most = rooms.first().map_or(0, Vec::len);
    let turn = |i: usize| rooms.iter().filter_map(move |r| r.get(i)).copied();
    (0..most).flat_map(turn).map(|pos| Pose { frame, pos, rot: DQuat::IDENTITY }).collect()
}

/// The way from one place in a ship to another.
#[derive(Debug, PartialEq)]
pub(super) enum Next<'a> {
    /// In the same room.
    Here,
    NoWay,
    /// Through this door. `at` is where to walk now, and `there` the middle of its sill.
    Door { name: &'a str, at: DVec3, there: DVec3, shut: bool },
}

/// How far from a door they line up with it, and how far off its middle they may be, metres.
const BEFORE: f64 = 0.75;
const LINED_UP: f64 = 0.2;

/// The room someone is in, or the nearest in a doorway.
pub(super) fn room_at(c: &Cabin, at: DVec3) -> Option<usize> {
    let at = at + DVec3::Y * 0.3;
    (0..c.rooms.len()).min_by(|a, b| {
        let far = |i: usize| at.distance(at.clamp(c.rooms[i].min, c.rooms[i].max));
        far(*a).total_cmp(&far(*b))
    })
}

pub(super) fn next_door<'a>(around: &'a Around, ship: EntityId, from: DVec3, to: DVec3) -> Next<'a> {
    let Some((s, c)) = around.ships.iter().find(|s| s.id == ship).and_then(|s| Some((s, cabin(s.model)?))) else { return Next::NoWay };
    let (Some(from_room), Some(to_room)) = (room_at(c, from), room_at(c, to)) else { return Next::NoWay };
    if from_room == to_room {
        return Next::Here;
    }
    let index = |name: &str| c.rooms.iter().position(|r| r.name == name);
    // Back from the goal, so that the first door found on this side is the next one.
    let mut seen = vec![to_room];
    let mut i = 0;
    while let Some(&here) = seen.get(i) {
        i += 1;
        for d in c.doors.iter().filter(|d| !d.is_outer()) {
            let [Some(a), Some(b)] = d.joins.each_ref().map(|r| index(r)) else { continue };
            let other = if a == here { b } else if b == here { a } else { continue };
            if other == from_room {
                // Straight through the wall, whichever way it runs.
                let (near, far) = (&c.rooms[other], &c.rooms[here]);
                let mid = |r: &tl_sim::cabin::Room| (r.min + r.max) / 2.0;
                let gap = (mid(far) - mid(near)).abs() - (far.max - far.min + near.max - near.min) / 2.0;
                let axis = if gap.z > gap.x { DVec3::Z } else { DVec3::X };
                let through = axis * (mid(far) - mid(near)).dot(axis).signum();
                let shut = s.doors.open(&d.name) < 0.8;
                let off = (from - d.pos).reject_from_normalized(DVec3::Y);
                let lined_up = off.reject_from_normalized(through).length() < LINED_UP;
                let at = d.pos + through * if lined_up && !shut { BEFORE } else { -BEFORE };
                return Next::Door { name: &d.name, at, there: d.pos, shut };
            }
            if !seen.contains(&other) {
                seen.push(other);
            }
        }
    }
    Next::NoWay
}
