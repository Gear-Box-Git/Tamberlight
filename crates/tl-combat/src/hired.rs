//! Fights and freighters that jobs ask for. Each has the job's own tag, and every piece of news about
//! it carries that tag. Nothing here is saved: a job that is still open starts its fight again.

use crate::{after_flight, before_flight, raiders::{culprits, steer, Kind, Npc}, space::{apart, held, Place}, Combat, Happened, Hull};
use glam::DVec3;
use tl_core::{ship::{Assists, PilotInput}, EntityId, Pose, Velocity, TICK_DT};
use tl_sim::AllDoors;
use tl_systems::{Order, Role, Status, SystemsSpec};
use tl_world::World;

/// Seconds dead in space before a freighter counts as stopped.
const STOPPED: f64 = 3.0;
/// This near the end of the trip is there, metres.
const THERE: f64 = 400.0;
/// How far a freighter's gunners look for trouble, metres.
const WATCH: f64 = 4_000.0;

/// What a freighter is about.
#[derive(Clone, Debug)]
pub struct Trip {
    to: Pose,
    speed: f64,
    /// Never shoots at players, whatever they do.
    friendly: bool,
    arrived: bool,
    /// Stopped by a player. The crew sit on their hands until it is over.
    pub yielded: bool,
    /// Told that she is stopped.
    told: bool,
}

impl Trip {
    /// Stopped by players, who may now come aboard. Nobody robs a friend.
    pub(crate) fn may_be_robbed(&self) -> bool {
        self.yielded && !self.friendly
    }
}

impl Hull {
    /// A computer-run ship that is after players.
    pub(crate) fn raider(&self) -> bool {
        self.npc.as_ref().is_some_and(|n| n.trip.is_none() && !n.guard)
    }
    /// A ship with players to it. A wreck nobody is in is none.
    pub(crate) fn players(&self) -> bool {
        self.npc.is_none() && !(self.prize && self.sys.people.is_empty())
    }
    /// A computer-run ship that fights raiders.
    pub(crate) fn guard(&self) -> bool {
        self.npc.as_ref().is_some_and(|n| n.guard)
    }
}

impl Combat {
    /// Raiders of these kinds from `raiders.ron`, about `spread` metres round a place. They stay there
    /// until somebody comes. Gives each one's id and name. Asking again with the same tag while any are
    /// left changes nothing.
    pub fn gang(&mut self, world: &World, tag: u64, kinds: &[&str], near: &Pose, spread: f64, next_id: &mut impl FnMut() -> EntityId) -> Vec<(EntityId, String)> {
        if !self.tagged(tag, true).is_empty() {
            return self.tagged(tag, true);
        }
        let form = self.form_near(world, near).min(0.0);
        let worth = self.raider_worth(world, near, form);
        for (slot, kind) in kinds.iter().enumerate() {
            let at = Pose { pos: near.pos + self.dice.way() * spread, ..*near };
            let Some(id) = self.raider(world, kind, &at, Velocity::default(), next_id) else { continue };
            let npc = self.ships.get_mut(&id).and_then(|h| h.npc.as_mut()).expect("just made");
            (npc.tag, npc.slot) = (Some(tag), slot);
            npc.ease(form);
            self.ships.get_mut(&id).expect("just made").worth = worth;
        }
        self.tagged(tag, true)
    }

    /// A freighter with a full crew, on her way from one place to another at `speed` m/s. Raiders like
    /// her as much as they like players. She shoots back at whoever hurts her, but never at players if
    /// she is `friendly`. Asking again with the same tag while she is about changes nothing. `None` for
    /// a model that does not exist.
    #[allow(clippy::too_many_arguments)]
    pub fn convoy(&mut self, world: &World, tag: u64, model: &str, name: &str, from: &Pose, to: &Pose, speed: f64, friendly: bool, next_id: &mut impl FnMut() -> EntityId) -> Option<EntityId> {
        if let Some((id, _)) = self.tagged(tag, false).first() {
            return Some(*id);
        }
        let kind = Kind::trader(model, SystemsSpec::named(model)?.seats.len());
        let id = self.npc_ship(world, kind, name, from, Velocity::default(), next_id)?;
        let npc = self.ships.get_mut(&id).and_then(|h| h.npc.as_mut()).expect("just made");
        npc.tag = Some(tag);
        npc.trip = Some(Trip { to: *to, speed, friendly, arrived: false, yielded: false, told: false });
        Some(id)
    }

    /// The freighter with this tag: which ship, where and how fast.
    pub fn convoy_pose(&self, tag: u64) -> Option<(EntityId, Pose, Velocity)> {
        let (id, _) = *self.tagged(tag, false).first()?;
        let p = self.ships[&id].track.now()?;
        Some((id, p.pose, p.vel))
    }

    /// A raider with this tag to go after, and where she is now: one who still fights before one who
    /// runs, and either before one who is out of action.
    pub fn gang_pose(&self, tag: u64) -> Option<(String, Pose)> {
        let ours = self.ships.iter().filter_map(|(id, h)| Some((id, h, h.npc.as_ref().filter(|n| n.tag == Some(tag) && !n.beaten)?)));
        let (_, h, _) = ours.filter(|(_, h, _)| h.raider()).min_by_key(|(id, h, n)| (h.status() != Status::Working, n.running(), id.0))?;
        Some((h.name.clone(), h.track.now()?.pose))
    }

    /// Whether anything with this tag is still about, wrecks aside.
    pub fn running(&self, tag: u64) -> bool {
        self.ships.values().any(|h| h.robbed == Some(tag) || h.npc.as_ref().is_some_and(|n| n.tag == Some(tag) && !n.beaten))
    }

    /// Takes everything with this tag away, without a word to anybody. One that players hold is theirs to let go.
    pub fn stop(&mut self, tag: u64) {
        self.ships.values_mut().filter(|h| h.robbed == Some(tag)).for_each(|h| h.robbed = None);
        self.ships.retain(|_, h| h.npc.as_ref().is_none_or(|n| n.tag != Some(tag)));
    }

    fn tagged(&self, tag: u64, raiders: bool) -> Vec<(EntityId, String)> {
        let ours = |(_, h): &(&EntityId, &Hull)| !raiders && h.robbed == Some(tag) || h.raider() == raiders && h.npc.as_ref().is_some_and(|n| n.tag == Some(tag) && !n.beaten);
        self.ships.iter().filter(ours).map(|(id, h)| (*id, h.name.clone())).collect()
    }

    /// A freighter's gunners shoot at whoever shot her, then at the nearest raider.
    pub(crate) fn trader_target(&mut self, world: &World, id: EntityId) {
        let h = &self.ships[&id];
        let Some(me) = h.track.now() else { return };
        let npc = h.npc.as_ref().expect("a freighter");
        let trip = npc.trip.as_ref().expect("a freighter");
        let far = |o: &Hull| o.track.now().map_or(f64::INFINITY, |p| apart(world, &me.pose, &p.pose, self.tick));
        let fair = |o: &Hull| o.status() == Status::Working && far(o) < WATCH && !o.track.held;
        let owed = npc.grudge.filter(|g| self.ships.get(g).is_some_and(|o| fair(o) && (o.raider() || !trip.friendly)));
        let raiders = self.ships.iter().filter(|(_, o)| o.raider() && fair(o));
        let target = owed.or_else(|| raiders.min_by(|a, b| far(a.1).total_cmp(&far(b.1))).map(|(i, _)| *i)).filter(|_| !trip.yielded);
        self.ships.get_mut(&id).expect("just read").target = target;
    }

    pub(crate) fn fly_trader(&mut self, world: &World, doors: &AllDoors, id: EntityId) {
        let tick = self.tick;
        let Some(h) = self.ships.get_mut(&id) else { return };
        let flown = h.sys.manned(&h.spec, Role::Pilot);
        let npc = h.npc.as_mut().expect("a freighter");
        let trip = npc.trip.as_mut().expect("a freighter");
        let s = &mut npc.state;
        npc.weave += TICK_DT;
        let assists = Assists { hold_velocity: false, landing: false, limit_g: true, ..Assists::default() };
        let mut input = PilotInput { panels_open: true, assists, ..PilotInput::default() };
        let around = tl_sim::round_about(world, doors, s, &npc.flight, tick);
        let end = Place { pose: trip.to, vel: Velocity::default() }.seen_from(world, s.pose.frame, tick);
        if let (Some(end), true) = (end, flown) {
            let gap = end.pose.pos - s.pose.pos;
            // Slowing down in good time, for ships that turn like houses.
            let pace = if trip.arrived { 0.0 } else { trip.speed.min(gap.length() * 0.05) };
            let ahead = gap.normalize_or(DVec3::NEG_Z);
            let nose = if gap.length() > THERE { ahead } else { s.pose.forward() };
            input = PilotInput { panels_open: true, ..steer(s, &npc.flight, nose, DVec3::ZERO, end.vel.linear + ahead * pace, 1.0, assists, gap, &around) };
            if gap.length() < THERE && !trip.arrived {
                trip.arrived = true;
                self.happened.push(Happened::Arrived { ship: id, tag: npc.tag });
            }
        }
        before_flight(&h.sys, &h.spec, s);
        s.fuel = s.fuel.max(npc.flight.fuel_capacity * 0.3);
        tl_sim::step_ship(s, &input, &npc.flight, world, doors, tick);
        after_flight(&mut h.sys, &h.spec, s);
        let port = held(world, &s.pose, tick);
        h.track.push(tick, s, port);
    }
}

/// Notices a freighter being stopped, once each time, and being lost.
pub(crate) fn judge(id: EntityId, h: &mut Hull, players: &dyn Fn(EntityId) -> bool, happened: &mut Vec<Happened>) {
    let status = h.status();
    let by = culprits(h);
    let npc: &mut Npc = h.npc.as_mut().expect("a freighter");
    let trip = npc.trip.as_mut().expect("a freighter");
    match status {
        Status::Destroyed => {
            if !npc.beaten {
                npc.beaten = true;
                happened.push(Happened::ConvoyLost { ship: id, tag: npc.tag, by });
            }
        }
        Status::Working => (npc.out_for, trip.told) = (0.0, false),
        Status::Disabled => {
            npc.out_for += TICK_DT;
            if npc.out_for >= STOPPED && !trip.told {
                trip.told = true;
                // Whoever did the most of it has the ship, and players mean to come aboard.
                trip.yielded |= by.first().is_some_and(|b| players(*b));
                if trip.yielded {
                    let crew: Vec<_> = h.sys.people.iter().map(|p| p.id).collect();
                    for p in crew {
                        let _ = tl_systems::order(&mut h.sys, &h.spec, p, Order::Stop);
                    }
                }
                happened.push(Happened::Stopped { ship: id, tag: npc.tag, by });
            }
        }
    }
}
