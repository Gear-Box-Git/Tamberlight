//! The law between ships: fire on a player's ship, a freighter or a patrol, piracy, and outlaws taken
//! in out there. `patrols.rs`, beside this folder, flies the patrols.

use super::*;
use std::collections::BTreeSet;
use tl_law::{spec::{LevelSpec, Patrol}, stop::Load, Crime, Level};

/// Whoever is hurt or dies aboard this long after a ship was wrongly fired on is that gunner's doing.
const BLAME: u64 = 5 * 60 * SECOND;

/// What one ship did to another.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Blow {
    /// Her shield took it whole.
    Shield,
    Hull,
    /// Left dead in space.
    Stopped,
    /// Blown up, with a crew the computer plays.
    Killed,
}

/// An outlaw's ship, where the law has known of it for a while.
#[derive(Clone, Copy, Debug)]
pub struct Chased {
    pub ship: EntityId,
    pub area: &'static str,
    /// Since when they have been in this area, Unix seconds.
    pub since: i64,
    /// Seconds a patrol takes to get here.
    pub arrive: i64,
    pub patrol: Patrol,
    /// The most patrol ships about in this area.
    pub most: i64,
}

impl Fight {
    /// Who is inside this ship.
    fn aboard(&self, ship: EntityId) -> impl Iterator<Item = (AccountId, &Fighter)> {
        self.fighters.iter().filter(move |(_, f)| !f.is_npc() && f.foot.frame == FrameId::Interior(ship)).map(|(w, f)| (*w, f))
    }

    /// Outlaws in this ship who are free, the dearest first.
    pub fn outlaws_aboard(&self, ship: EntityId) -> Vec<AccountId> {
        let mut all: Vec<_> = self.aboard(ship).map(|a| a.0).filter(|w| self.law.book.is_outlaw(*w) && self.law.prison.block(*w).is_none()).collect();
        all.sort_by_key(|w| (-self.law.book.bounty(*w), *w));
        all
    }

    /// Every ship with an outlaw aboard, whether or not there is law where she is.
    pub fn wanted_ships(&self) -> BTreeSet<EntityId> {
        self.police_at_large().filter_map(|(w, ..)| if let FrameId::Interior(ship) = self.fighters.get(&w)?.foot.frame { Some(ship) } else { None }).collect()
    }

    /// Those of them that patrols come for.
    pub fn chased(&self) -> Vec<Chased> {
        let mut all = BTreeMap::new();
        for (who, area, since) in self.police_at_large().filter(|a| a.1 != "open") {
            let Some(FrameId::Interior(ship)) = self.fighters.get(&who).map(|f| f.foot.frame) else { continue };
            let LevelSpec { arrive, patrol, patrols, .. } = *self.law.book.known(area);
            let new = Chased { ship, area, since, arrive, patrol, most: patrols.into() };
            let c = all.entry(ship).or_insert(new);
            c.since = c.since.min(since);
        }
        all.into_values().collect()
    }

    /// What the worst of those aboard is wanted for, in words for the radio.
    pub fn wanted_for(&self, ship: EntityId) -> Option<&'static str> {
        let who = *self.outlaws_aboard(ship).first()?;
        Some(match self.law.book.outlaws().into_iter().find(|o| o.who == who)?.crime {
            Crime::Murder => "murder",
            Crime::Piracy => "piracy",
            Crime::ShipTheft => "stealing a ship",
            Crime::PrisonBreak => "breaking out of Hale",
            _ => "a crime",
        })
    }

    /// One ship did something to another. `by` flies the first and `on` answers for the second, who may
    /// be the computer's. The ship that was hit reports it herself unless she is `jammed`.
    #[allow(clippy::too_many_arguments)]
    pub fn ship_hit(&mut self, h: &mut Here, by: AccountId, ship: EntityId, on: AccountId, at: &Pose, blow: Blow, jammed: bool) {
        let area = self.area_at(h, at);
        let on_duty = self.law.office.on_shift(by) && self.law.book.sentence(on) > 0;
        let harm = law::Harm {
            by,
            on,
            died: blow == Blow::Killed,
            lasting: blow != Blow::Shield,
            stopped: blow == Blow::Stopped,
            outlaw: false,
            on_duty,
            ties: (h.ties)(by, on),
        };
        let (warn, crime) = self.law.harmed(&harm, area, || vec![(Witness::DistressCall, jammed)], h.now);
        if blow != Blow::Shield && self.law.charged(by, on, h.now) {
            self.police_blame(ship, by, h.tick());
        }
        self.accuse(h, &harm, area, outside(h.around, at), warn, crime);
    }

    /// A damper held somebody back, `lost` if it cost them their crossing. It reaches so far that its caller
    /// says whose law it falls under.
    pub fn ship_stopped(&mut self, h: &mut Here, by: AccountId, on: AccountId, at: &Pose, place: FrameId, lost: bool) {
        let area = law::area(place);
        let on_duty = self.law.office.on_shift(by) && self.law.book.sentence(on) > 0;
        let harm = law::Harm { by, on, died: false, lasting: lost, stopped: false, outlaw: false, on_duty, ties: (h.ties)(by, on) };
        let (warn, crime) = self.law.harmed(&harm, area, || vec![(Witness::Person, false)], h.now);
        self.accuse(h, &harm, area, outside(h.around, at), warn, crime);
    }

    /// Whoever is to blame for what happens to people in this ship now.
    pub(super) fn to_blame(&self, who: AccountId, tick: Tick) -> Option<AccountId> {
        let FrameId::Interior(ship) = self.fighters.get(&who)?.foot.frame else { return None };
        self.police_blamed(ship).filter(|(by, at)| *by != who && tick.0 < at.0 + BLAME).map(|b| b.0)
    }

    /// Fire, blast or a hard knock hurt someone inside their ship. If that is some gunner's doing, they
    /// answer for it.
    pub fn hurt_aboard(&mut self, h: &mut Here, on: EntityId, damage: f64, burnt: bool) {
        let Some(who) = self.fighters.iter().find(|(_, f)| f.id == on).map(|(a, _)| *a) else { return };
        const LIMBS: [Limb; 6] = [Limb::Head, Limb::Chest, Limb::LeftArm, Limb::RightArm, Limb::LeftLeg, Limb::RightLeg];
        let (by, tick) = (self.to_blame(who, h.tick()), h.tick());
        if let (Some(by), Some(f)) = (by, self.fighters.get_mut(&who)) {
            f.hurt_by = Some((by, tick)); // for whoever bleeds to death later
        }
        if !burnt {
            let limb = LIMBS[self.rng.random_range(0..LIMBS.len())];
            return self.hurt(h, who, None, limb, damage, 0.0, Cause::Blast, false, true);
        }
        // Fire comes a little every second and all over, so nobody is told of each lick of it.
        let Some(f) = self.fighters.get_mut(&who).filter(|f| !f.body.is_dead()) else { return };
        for limb in LIMBS {
            match f.body.harm_by(&self.body, limb, damage / 6.0, 0.0, Cause::Burn) {
                Hurt::WentDown => return self.falls(who),
                Hurt::Died => {
                    self.killed_aboard(h, who);
                    return self.dies(h, who);
                }
                _ => {}
            }
        }
    }

    /// Somebody has died in their ship by no hand anyone saw.
    pub(super) fn killed_aboard(&mut self, h: &mut Here, who: AccountId) {
        if let Some(by) = self.to_blame(who, h.tick()) {
            self.judge(h, by, who, true, true);
        }
    }

    /// A patrol has this ship. The outlaws in her go to Hale. Gives how many there were.
    pub fn patrol_takes(&mut self, h: &mut Here, ship: EntityId) -> usize {
        let all = self.outlaws_aboard(ship);
        all.iter().for_each(|w| self.take_in(h, *w));
        all.len()
    }

    // Patrols on their rounds

    /// The law over a ship at this place, if there is any.
    pub fn round(&self, h: &Here, ship: EntityId, at: &Pose) -> Option<(Chased, i64, Level)> {
        let area = self.area_at(h, at);
        let l = self.law.book.known(area);
        let c = Chased { ship, area, since: h.now, arrive: l.arrive, patrol: l.patrol, most: l.patrols.into() };
        (area != "open").then_some((c, l.rounds, l.level))
    }

    /// Whether a patrol has any business with them now: not if they were searched a moment ago, or are
    /// being spoken to.
    pub fn may_look(&self, who: AccountId) -> bool {
        self.fighters.get(&who).is_some_and(|f| f.online && f.body.is_up()) && !self.police_busy(who) && self.law.prison.block(who).is_none()
    }

    /// What the scanner of a patrol ship makes of what somebody has aboard.
    pub fn look_through(&mut self, load: &Load, level: Level) -> bool {
        self.scan_shows(load, level)
    }

    /// A player has an outlaw's ship: for holding her, or for blowing her up.
    pub fn hunter_takes(&mut self, h: &mut Here, by: AccountId, ship: EntityId, alive: bool) -> Result<(), Refusal> {
        if self.law.book.is_outlaw(by) {
            return Err(Refusal::NotAllowed);
        }
        let all: Vec<_> = self.outlaws_aboard(ship).into_iter().filter(|w| *w != by).collect();
        if all.is_empty() {
            return Err(Refusal::NotAllowed);
        }
        all.into_iter().try_for_each(|on| self.bring_in(h, by, TxId(rand::random()), on, alive))
    }
}
