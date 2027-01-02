//! A flare shows on the map and compass of everyone about and of the sender's party, wherever they are,
//! so that someone who is down can be found.

use super::*;

/// Metres from which the mark of a flare is seen, and for how many seconds.
const SEEN: f64 = 2000.0;
const BURNS: f32 = 90.0;

impl<S: Storage> Game<S> {
    pub(super) fn flared(&mut self, who: AccountId) {
        let Some(me) = self.people.get(&who) else { return };
        // Never a place inside a ship: then it is the ship's own.
        let mut at = me.pose();
        if let FrameId::Interior(ship) | FrameId::Beside(ship) = at.frame {
            at = self.ships.get(&ship).map_or(at, |s| at.out_of(&s.state.pose));
        }
        let (here, by, id) = (self.in_system(&me.pose()), me.name.clone(), me.id.0);
        let party = self.crew(who);
        let to: Vec<_> = self.people.iter().filter(|(a, p)| **a != who && (party.contains(a) || self.in_system(&p.pose()).distance(here) < SEEN)).map(|(a, _)| *a).collect();
        for a in to {
            let e = tl_core::fight::FightEvent::Flare { id, by: by.clone(), at, seconds: BURNS };
            self.send(a, ToClient::Event(GameEvent::Fight(e)));
        }
    }
}
