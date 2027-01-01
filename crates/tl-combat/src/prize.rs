//! Raiders that players take hold of. From then on she is flown, walked about in and mended like a
//! player's ship, by whoever has her.

use crate::{raiders::culprits, Combat, Happened, To};
use tl_core::{msg::Refusal, EntityId};
use tl_flight::ShipState;
use tl_systems::Status;

/// A beaten raider, as she was handed over.
#[derive(Clone, Debug)]
pub struct Prize {
    pub name: String,
    pub model: String,
    pub state: ShipState,
    /// How many of her crew are still on their feet.
    pub crew: usize,
    /// What was paid for beating her, credits.
    pub bounty: i64,
}

impl Combat {
    /// Whether this is a raider that lies dead in space, or has nobody left to fly her, so that she can be
    /// clamped on to.
    pub fn may_board(&self, id: EntityId) -> Result<&ShipState, Refusal> {
        let h = self.ships.get(&id).ok_or(Refusal::Gone)?;
        let npc = h.npc.as_ref().filter(|_| h.raider()).ok_or(Refusal::Invalid)?;
        if h.status() == Status::Disabled || !npc.crew.alive() && h.status() == Status::Working { Ok(&npc.state) } else { Err(Refusal::NotAllowed) }
    }

    /// Hands a beaten raider over. Her damage stays. The server has to have a ship with her id by the
    /// next [`Combat::step`], or she is gone.
    pub fn hand_over(&mut self, id: EntityId) -> Result<Prize, Refusal> {
        self.may_board(id)?;
        let h = self.ships.get_mut(&id).ok_or(Refusal::Gone)?;
        let npc = h.npc.take().ok_or(Refusal::Invalid)?;
        let crew = h.sys.people.iter().filter(|p| p.able).count();
        (h.prize, h.target, h.down) = (true, None, true);
        // From here she is a player's ship, where no computer-run person has a seat.
        h.sys.people.clear();
        // Whoever stopped her is paid now if nobody has been yet.
        if !npc.beaten {
            self.happened.push(Happened::Beaten { ship: id, model: h.model.clone(), bounty: npc.kind.bounty, by: culprits(h), tag: npc.tag });
        }
        h.hurt_by.clear();
        let prize = Prize { name: h.name.clone(), model: h.model.clone(), state: npc.state, crew, bounty: npc.kind.bounty };
        self.out.extend(self.introduce(id).map(|t| (To::Seers(id), t)));
        Ok(prize)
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
