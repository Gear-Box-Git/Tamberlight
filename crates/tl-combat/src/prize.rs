//! Raiders, and freighters that gave up, that players take hold of. From then on she is flown, walked about in and mended like a
//! player's ship, by whoever has her.

use crate::{raiders::{culprits, Kind}, Combat, RaiderData, Happened, To};
use std::collections::BTreeSet;
use tl_core::{msg::Refusal, EntityId};
use tl_flight::ShipState;
use tl_systems::Status;

/// A beaten ship, as she was handed over.
#[derive(Clone, Debug)]
pub struct Prize {
    pub name: String,
    pub model: String,
    pub state: ShipState,
    /// How many of her crew are still on their feet.
    pub crew: usize,
    /// What was paid for beating her, credits.
    pub bounty: i64,
    /// The crates in her hold, by key into `data/goods`.
    pub hold: Vec<String>,
    /// A freighter, and the job that sent for her. Her crew let boarders in, and keep the ship.
    pub freighter: bool,
    pub tag: Option<u64>,
}

/// Every kind of crate there can be in a raider's or a freighter's hold.
pub fn goods_carried() -> BTreeSet<String> {
    let trader = Kind::trader("wren", 1);
    let all = RaiderData::builtin();
    all.kinds.values().chain([&trader]).flat_map(|k| &k.hold).map(|(good, _)| good.clone()).collect()
}

/// Every ship that raiders fly, by key in `data/ships`.
pub fn raider_models() -> BTreeSet<String> {
    RaiderData::builtin().kinds.values().map(|k| k.model.clone()).collect()
}

impl Combat {
    /// Whether this is a raider that lies dead in space, or has nobody left to fly her, or a freighter
    /// that stopped for players, so that she can be clamped on to.
    pub fn may_board(&self, id: EntityId) -> Result<&ShipState, Refusal> {
        let h = self.ships.get(&id).ok_or(Refusal::Gone)?;
        let npc = h.npc.as_ref().filter(|n| h.raider() || n.trip.is_some()).ok_or(Refusal::Invalid)?;
        if npc.trip.as_ref().is_some_and(|t| !t.may_be_robbed()) {
            return Err(Refusal::NotAllowed);
        }
        if h.status() == Status::Disabled || !npc.crew.alive() && h.status() == Status::Working { Ok(&npc.state) } else { Err(Refusal::NotAllowed) }
    }

    /// Hands a beaten ship over. Her damage stays. The server has to have a ship with her id by the
    /// next [`Combat::step`], or she is gone.
    pub fn hand_over(&mut self, id: EntityId) -> Result<Prize, Refusal> {
        self.may_board(id)?;
        let h = self.ships.get_mut(&id).ok_or(Refusal::Gone)?;
        let npc = h.npc.take().ok_or(Refusal::Invalid)?;
        let freighter = npc.trip.is_some();
        let crew = if freighter { 0 } else { h.sys.people.iter().filter(|p| p.able).count() };
        let mut hold: Vec<String> = npc.kind.hold.iter().filter(|(_, chance)| self.dice.chance(*chance)).map(|(good, _)| good.clone()).collect();
        if hold.is_empty() {
            hold.extend(npc.kind.hold.first().map(|(good, _)| good.clone()));
        }
        h.robbed = npc.tag.filter(|_| freighter);
        (h.prize, h.target, h.down) = (true, None, true);
        // From here she is a player's ship, where no computer-run person has a seat.
        h.sys.people.clear();
        // Whoever stopped her is paid now if nobody has been yet.
        if !npc.beaten && !freighter {
            self.happened.push(Happened::Beaten { ship: id, model: h.model.clone(), bounty: npc.kind.bounty, by: culprits(h), tag: npc.tag });
        }
        h.hurt_by.clear();
        let prize = Prize { name: h.name.clone(), model: h.model.clone(), state: npc.state, crew, bounty: npc.kind.bounty, hold, freighter, tag: npc.tag };
        self.out.extend(self.introduce(id).map(|t| (To::Seers(id), t)));
        Ok(prize)
    }

    /// Says that a ship which was saved as a prize still is one. `robbed` is the job of a freighter.
    pub fn prize_again(&mut self, id: EntityId, name: &str, robbed: Option<u64>) {
        if let Some(h) = self.ships.get_mut(&id) {
            (h.prize, h.down, h.robbed, h.name) = (true, true, robbed, name.into());
        }
    }

    /// Near enough to a port that its guns keep the peace and its tugs come out.
    pub fn near_port(&self, id: EntityId) -> bool {
        self.ships.get(&id).is_some_and(|h| h.track.held)
    }

    /// The part of her hull that is left.
    pub fn hull_left(&self, id: EntityId) -> f64 {
        self.ships.get(&id).map_or(0.0, |h| (h.sys.hull / h.spec.hull).clamp(0.0, 1.0))
    }
}
