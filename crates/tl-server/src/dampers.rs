//! Dampers in the running world: who points one at whom, what it does to the other ship's Wick, and who
//! hears of it. One rule for players and raiders. What a damper reaches is in `tl_flight::damper`, and
//! the design in `docs/WICK_DRIVE.md`. Off unless the server is started with `--preview wick`.

use super::*;
use std::collections::BTreeSet;
use tl_flight::damper::{self, DamperSpec, STAGGER};
use tl_systems::Status;

/// A damper that finds nothing for this long turns itself off.
const SEARCH: u64 = 20 * SECOND;
/// How far out the law of a station or a moon looks for who damps whom, metres.
const WATCHED: f64 = 250_000.0;

#[derive(Clone, Copy, Debug)]
struct Lit {
    spec: DamperSpec,
    /// When it last had hold of something, or was turned on.
    last: Tick,
}

#[derive(Default)]
pub(super) struct Dampers {
    /// Players' dampers that are on.
    lit: BTreeMap<EntityId, Lit>,
    /// When each ship with a damper was last hit.
    struck: BTreeMap<EntityId, Tick>,
    /// Who has hold of whom.
    holds: BTreeMap<EntityId, EntityId>,
}

/// A ship that is warming, as a damper sees it.
struct Prey {
    id: EntityId,
    pose: Pose,
    grip: f64,
    raider: bool,
}

impl Dampers {
    /// Whether this ship has hold of another's flame.
    pub(super) fn is_drawing(&self, ship: EntityId) -> bool {
        self.holds.contains_key(&ship)
    }
}

impl<S: Storage> Game<S> {
    /// The pilot turns the damper of the ship they fly on or off.
    pub(super) fn set_damper(&mut self, who: AccountId, on: bool) -> Result<(), Refusal> {
        let wicks = self.wicks.as_mut().ok_or(Refusal::Invalid)?;
        let ship = self.people.get(&who).and_then(|p| p.seat.as_ref()).filter(|s| s.name == PILOT).ok_or(Refusal::NotAllowed)?.ship;
        if !on {
            self.dampers.lit.remove(&ship);
            return Ok(());
        }
        let s = self.ships.get(&ship).ok_or(Refusal::Gone)?;
        let spec = damper::fits().get(&s.model).copied().ok_or(Refusal::Invalid)?;
        if s.state.held || s.at.is_some() || s.state.burn.is_some_and(|b| b.elapsed.is_some()) {
            return Err(Refusal::Busy);
        }
        // It draws on the same power as the Wick, so it is one or the other.
        wicks.clear(ship);
        self.dampers.lit.insert(ship, Lit { spec, last: self.tick });
        Ok(())
    }

    pub(super) fn damper_off(&mut self, ship: EntityId) {
        self.dampers.lit.remove(&ship);
    }

    /// A hit knocks a ship's damper out for a while.
    pub(super) fn damper_struck(&mut self, ship: EntityId) {
        self.dampers.struck.insert(ship, self.tick);
    }

    /// Lets raiders know whose lights are going out. Call before combat.
    pub(super) fn show_lights(&mut self) {
        let (Some(c), Some(w)) = (&mut self.combat, &self.wicks) else { return };
        let warming = |id: &&EntityId| w.get(**id).is_some_and(|f| f.wick.crossing.is_some_and(|c| c.warmed > 0.0));
        let ships: Vec<_> = self.ships.keys().filter(warming).copied().collect();
        // In a test world they come when a row of the menu asks for them, so that each row is what it says.
        c.set_warming(&ships, self.test.is_none());
    }

    /// Once a tick, after everything has moved.
    pub(super) fn step_dampers(&mut self) {
        if self.wicks.is_none() {
            return;
        }
        let prey = self.prey();
        let now = self.tick;
        self.dampers.struck.retain(|_, t| now.0 < t.0 + (STAGGER * SECOND as f64) as u64);
        self.dampers.lit.retain(|id, _| self.ships.contains_key(id));
        let at = |id: &EntityId, spec: DamperSpec| {
            let s = self.ships.get(id)?;
            let w = self.wicks.as_ref().and_then(|w| w.get(*id));
            let manned = self.people.values().any(|p| p.gone.is_none() && p.seat.as_ref().is_some_and(|s| s.ship == *id && s.name == PILOT));
            let able = manned && s.state.hull > 0.0 && !s.state.held && s.at.is_none() && s.state.burn.is_none_or(|b| b.elapsed.is_none());
            let able = able && w.is_none_or(|f| f.wick.dark <= 0.0) && self.combat.as_ref().and_then(|c| c.systems(*id)).is_none_or(|(sys, spec)| sys.status(spec) == Status::Working);
            able.then(|| self.pose_in_system(&s.state.pose)).flatten().map(|p| (*id, spec, p, false))
        };
        let mut sources: Vec<_> = self.dampers.lit.iter().filter_map(|(id, l)| at(id, l.spec)).collect();
        let raiders = self.combat.iter().flat_map(|c| c.dampers());
        sources.extend(raiders.filter_map(|(id, spec, pose)| Some((id, spec, self.pose_in_system(pose)?, true))));

        let mut pulls: BTreeMap<EntityId, Vec<(f64, DVec3)>> = BTreeMap::new();
        let mut holds = BTreeMap::new();
        for (id, spec, pose, raider) in sources.iter().filter(|s| !self.dampers.struck.contains_key(&s.0)) {
            let had = self.dampers.holds.get(id);
            // What it has already, else what is nearest the nose. Raiders leave each other be.
            let reach = |p: &&Prey| p.id != *id && !(*raider && p.raider) && spec.force_on(pose, p.pose.pos - pose.pos).is_some();
            let off = |p: &&Prey| if had == Some(&p.id) { -1.0 } else { pose.forward().angle_between(p.pose.pos - pose.pos) };
            let Some(p) = prey.iter().filter(reach).min_by(|a, b| off(a).total_cmp(&off(b))) else { continue };
            let gap = p.pose.pos - pose.pos;
            pulls.entry(p.id).or_default().push((spec.force_on(pose, gap).unwrap_or(0.0), -gap));
            holds.insert(*id, p.id);
        }
        let pulls: BTreeMap<_, _> = prey.iter().filter_map(|p| Some((p.id, damper::together(&p.pose, pulls.get(&p.id)?)?))).collect();
        if let Some(w) = &mut self.wicks {
            w.damp(&pulls);
        }
        if let Some(c) = &mut self.combat {
            c.damp_raiders(&pulls);
        }
        self.tell_dampers(holds, &prey);
    }

    /// Everything that is warming now.
    fn prey(&self) -> Vec<Prey> {
        let warm = |f: &tl_sim::wick::Fitted| f.wick.crossing.filter(|c| c.warmed > 0.0).map(|c| c.flame.map_or(1.0, |l| l.grip));
        let ours = self.ships.iter().filter_map(|(id, s)| {
            let grip = warm(self.wicks.as_ref()?.get(*id)?)?;
            Some(Prey { id: *id, pose: self.pose_in_system(&s.state.pose)?, grip, raider: false })
        });
        let theirs = self.combat.iter().flat_map(|c| c.warming_raiders());
        let theirs = theirs.filter_map(|(id, pose, f)| Some(Prey { id, pose: self.pose_in_system(pose)?, grip: warm(f)?, raider: true }));
        ours.chain(theirs).collect()
    }

    fn pose_in_system(&self, pose: &Pose) -> Option<Pose> {
        self.world.change_frame(pose, &Velocity::default(), FrameId::System, self.tick).map(|(p, _)| p)
    }

    fn tell_dampers(&mut self, holds: BTreeMap<EntityId, EntityId>, prey: &[Prey]) {
        let was = std::mem::replace(&mut self.dampers.holds, holds.clone());
        let now = self.tick;
        for (by, on) in &holds {
            if let Some(l) = self.dampers.lit.get_mut(by) {
                l.last = now;
            }
            if was.get(by) != Some(on) {
                if let Some(w) = &mut self.wicks {
                    w.hit(*by, now); // stopping somebody is a fight for whoever does it, and nobody crosses out of one
                }
                self.damped(*by, *on, false);
            }
        }
        let changed: BTreeSet<_> = was.keys().chain(holds.keys()).filter(|by| was.get(by) != holds.get(by)).copied().collect();
        for by in changed {
            let on = holds.get(&by).copied();
            let event = ToClient::Event(GameEvent::Damper { by, on });
            // Those aboard the other ship feel it whether or not they can see who does it.
            let them = on.or(was.get(&by).copied());
            let hears = |p: &Person| p.known.binary_search(&by).is_ok() || them.is_some_and(|t| p.foot.frame == FrameId::Interior(t));
            let to: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none() && hears(p)).map(|(a, _)| *a).collect();
            for who in to {
                self.send(who, event.clone());
            }
        }
        self.dampers.lit.retain(|_, l| now.0 - l.last.0 < SEARCH);
        if !now.0.is_multiple_of(SECOND / 2) {
            return;
        }
        let news: Vec<_> = self.dampers.lit.keys().filter_map(|by| {
            let pilot = self.people.iter().find(|(_, p)| p.seat.as_ref().is_some_and(|s| s.ship == *by && s.name == PILOT))?.0;
            let on = holds.get(by).and_then(|on| prey.iter().find(|p| p.id == *on));
            let here = self.pose_in_system(&self.ships.get(by)?.state.pose)?;
            let far = on.map_or(0.0, |p| p.pose.pos.distance(here.pos));
            Some((*pilot, GameEvent::Damping { on: on.map(|p| p.id), far: far as f32, grip: on.map_or(0.0, |p| p.grip.max(0.0)) as f32 }))
        }).collect();
        for (who, event) in news {
            self.send(who, ToClient::Event(event));
        }
    }

    /// For the law: one player's damper on another's ship. Trying is like a stray shot on the shields, and
    /// costing them the crossing is like one through the hull. Stopping the wanted is nobody's crime.
    fn damped(&mut self, by: EntityId, on: EntityId, lost: bool) {
        let (Some(from), Some(to)) = (self.ships.get(&by), self.ships.get(&on)) else { return };
        let (who, owner, at) = (from.pilot.unwrap_or(from.owner), to.pilot.unwrap_or(to.owner), to.state.pose);
        if who != owner {
            // The busy space round a station or a moon is that place's business. Further out there is no law.
            let here = self.in_system(&at);
            let near = self.world.bodies().iter().filter(|b| b.kind == tl_world::data::Kind::Station || b.gravity.is_some());
            let near = near.map(|b| (self.world.body_pose(b.id, self.tick).pos.distance(here) - b.radius, b.id)).filter(|(far, _)| *far < WATCHED);
            let area = near.min_by(|a, b| a.0.total_cmp(&b.0)).map_or(at.frame, |(_, id)| FrameId::Body(id));
            self.fight(|f, h| f.ship_stopped(h, who, owner, &at, area, lost));
        }
    }

    /// A crossing was lost or cut short by dampers: whoever had hold of her answers for it.
    pub(super) fn blame_dampers(&mut self, on: EntityId) {
        let by: Vec<_> = self.dampers.holds.iter().filter(|(_, o)| **o == on).map(|(b, _)| *b).collect();
        for b in by {
            self.damped(b, on, true);
        }
    }
}
