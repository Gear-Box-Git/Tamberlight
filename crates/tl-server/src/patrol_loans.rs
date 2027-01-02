//! Patrol ships for player marshals. On shift and at a port, a marshal can borrow a one-seat Stoat, and from
//! the rank of officer a crewed gunship. They cost nothing, carry no cargo, are in nobody's books and are
//! gone after a restart. One each: it goes back when its marshal goes off shift, or leaves it standing.

use super::*;

/// A marshal has to be this near a port, metres.
const AT_PORT: f64 = 1_500.0;
/// An empty one is taken back after this long, seconds, or at once if its marshal is off shift.
const LEFT: u32 = 900;

#[derive(Default)]
pub(super) struct Loans {
    out: BTreeMap<AccountId, Loan>,
}

#[derive(Clone, Copy)]
struct Loan {
    ship: EntityId,
    /// Seconds it has stood empty.
    empty: u32,
}

impl<S: Storage> Game<S> {
    pub(super) fn borrow_patrol(&mut self, who: AccountId, model: &str) -> Result<(), Refusal> {
        let may = self.fight.as_ref().is_some_and(|f| f.may_borrow(who, model));
        if !may {
            return Err(Refusal::NotAllowed);
        }
        let spec = self.specs.get(model).cloned().ok_or(Refusal::Invalid)?;
        let at = self.people.get(&who).ok_or(Refusal::Gone)?.pose();
        if matches!(at.frame, FrameId::Interior(_)) {
            return Err(Refusal::NotAllowed);
        }
        let station = self.nearest_port(&at).filter(|n| n.1 < AT_PORT).ok_or(Refusal::TooFar)?.0;
        let old = self.patrol_loans.out.get(&who).map(|l| l.ship).filter(|s| self.ships.contains_key(s));
        if old.is_some_and(|o| self.manned(o)) {
            return Err(Refusal::Busy);
        }
        let id = self.new_id();
        let item = fleet::item(who, id);
        let mut pose = self.stand_on(station, item, &spec).ok_or(Refusal::NoSpace)?;
        let pad = self.stations[station].pad_under(&self.world, &pose, self.tick).ok_or(Refusal::NoSpace)?;
        // Nothing is taken from them until the new one is sure.
        if let Some(old) = old {
            self.end_loan(old);
        }
        self.with_crates(|w, _, near, _| w.make_way(near, pose.frame, pose.up(), &spec.gear.feet.iter().map(|f| pose.pos + pose.rot * *f).collect::<Vec<_>>()));
        pose.pos -= pose.up() * 0.05;
        let state = ShipState::new(pose, &spec);
        let levers = PilotInput { mode: state.visible.mode, gear_down: true, ..PilotInput::default() };
        let ship = Ship {
            item,
            owner: who,
            model: model.into(),
            state,
            levers,
            at: Some(station),
            was: Was { down: true, ..Was::default() },
            doors: CabinDoors::default(),
            air: airlock::filled(model, &[]),
            lane: None,
            bound: None,
            onward: None, course: None, along: None,
            excused: false,
            lent: true,
            prize: false,
            pilot: None,
            waiting: None,
            queued: None,
            stowed: None,
        };
        self.ships.insert(id, ship);
        self.stations[station].park(item, pad);
        self.main_door(station, pad, false);
        self.patrol_loans.out.insert(who, Loan { ship: id, empty: 0 });
        self.send(who, ToClient::Event(GameEvent::Fight(tl_core::fight::FightEvent::Lent { model: spec.name.clone(), pad })));
        Ok(())
    }

    /// The marshal who has this ship on loan.
    pub(super) fn lent_to(&self, ship: EntityId) -> Option<AccountId> {
        self.patrol_loans.out.iter().find(|(_, l)| l.ship == ship).map(|(w, _)| *w)
    }

    fn manned(&self, ship: EntityId) -> bool {
        self.people.values().any(|p| p.foot.frame == FrameId::Interior(ship))
    }

    /// Once a second.
    pub(super) fn step_patrol_loans(&mut self) {
        let all: Vec<_> = self.patrol_loans.out.iter().map(|(w, l)| (*w, *l)).collect();
        for (who, mut l) in all {
            if !self.ships.contains_key(&l.ship) {
                self.patrol_loans.out.remove(&who);
                continue;
            }
            l.empty = if self.manned(l.ship) { 0 } else { l.empty + 1 };
            let on_shift = self.people.contains_key(&who) && self.fight.as_ref().is_some_and(|f| f.on_shift(who));
            if l.empty > if on_shift { LEFT } else { 0 } {
                self.end_loan(l.ship);
                self.patrol_loans.out.remove(&who);
            } else {
                self.patrol_loans.out.insert(who, l);
            }
        }
    }
}
