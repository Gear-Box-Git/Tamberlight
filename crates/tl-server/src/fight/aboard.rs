//! Fighting inside a ship: who defends her, and who holds her.

use super::*;
use tl_sim::cabin::cabin;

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

    /// Her crew, alive or not.
    pub fn crew(&self, ship: EntityId) -> impl Iterator<Item = (AccountId, &Fighter)> {
        self.fighters.iter().filter(move |(_, f)| matches!(&f.mind, Some(m) if matches!(m.of, npc::Of::Ship { ship: s, .. } if s == ship))).map(|(a, f)| (*a, f))
    }

    /// Crews of ships that are gone go with them.
    pub(super) fn lost_with_ships(&mut self, around: &Around) {
        self.fighters.retain(|_, f| match f.mind.as_ref().map(|m| &m.of) {
            Some(npc::Of::Ship { ship, .. }) => around.ships.iter().any(|s| s.id == *ship),
            _ => true,
        });
    }
}

/// Places to stand in a ship, one in each room in turn, those with the most room first.
fn spots(around: &Around, ship: EntityId) -> Vec<Pose> {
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
