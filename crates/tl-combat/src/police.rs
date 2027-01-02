//! Patrol ships. The server says whom they come for and when they may fire; here they fly and shoot by
//! the same rules as raiders. They also fight any raider they meet, and whoever shoots at them.

use crate::{raiders::Kind, space::apart, Combat, Hull, Side, Tell, To};
use glam::DVec3;
use std::collections::BTreeSet;
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_systems::Status;
use tl_world::World;

/// How far they look for raiders, metres.
const WATCH: f64 = 12_000.0;
/// Going home, they are out of sight this far from every player, metres.
const AWAY: f64 = 15_000.0;
/// A patrol that was beaten lies there this long, seconds.
const WRECK: f64 = 300.0;
/// They remember who shot at them this long, seconds.
const SORE: u64 = 60;
/// They stay this far above the ground, metres. Whoever flies lower is shot at from above.
const FLOOR: f64 = 1_500.0;

/// What a patrol is about.
#[derive(Clone, Debug)]
pub(crate) struct Beat {
    /// The ship they came for.
    after: Option<EntityId>,
    /// May not fire on her yet, or not any more.
    holds: bool,
    /// Who shot at them last, and when.
    sore: Option<(EntityId, Tick)>,
}

impl Beat {
    pub fn hit_by(&mut self, by: EntityId, now: Tick) {
        self.sore = Some((by, now));
    }
    /// Whether they may fire on this ship: the one they came for once they are told to, any raider, and
    /// whoever shot at them. Nobody else, whatever their guns still point at.
    pub fn may_fire(&self, on: EntityId, raider: bool) -> bool {
        raider || self.after == Some(on) && !self.holds || self.sore.is_some_and(|s| s.0 == on)
    }
}

/// A patrol ship, as the server sees it.
#[derive(Clone, Copy, Debug)]
pub struct Patrol<'a> {
    pub id: EntityId,
    pub tag: u64,
    pub name: &'a str,
    pub pose: Pose,
    pub vel: Velocity,
    /// Still in the fight, and not on her way home.
    pub working: bool,
}

/// How a player's ship stands with somebody who wants her to stop.
#[derive(Clone, Copy, Debug)]
pub struct Quarry {
    pub status: Status,
    /// Seconds since she fired anything.
    pub fired: f64,
    /// Too near a port for guns.
    pub held: bool,
    pub burning: bool,
}

impl Hull {
    pub(crate) fn patrol(&self) -> bool {
        self.npc.as_ref().is_some_and(|n| n.beat.is_some())
    }
}

impl Combat {
    /// Patrol ships of these kinds from `patrols` in `raiders.ron`, one beside the other, come for a
    /// ship. They follow her and hold their fire until [`Combat::free_guns`].
    #[allow(clippy::too_many_arguments)]
    pub fn send_patrol(&mut self, world: &World, tag: u64, kinds: &[&str], after: EntityId, at: &Pose, vel: Velocity, next_id: &mut impl FnMut() -> EntityId) -> Vec<EntityId> {
        let mut out = Vec::new();
        for (slot, kind) in kinds.iter().enumerate() {
            let Some(k) = self.raiders.data.patrols.get(*kind).cloned() else { continue };
            let pose = Pose { pos: at.pos + at.rot * DVec3::X * 160.0 * slot as f64, ..*at };
            let name = self.free_name(&k);
            let Some(id) = self.npc_ship(world, k, &name, &pose, vel, next_id) else { continue };
            let npc = self.ships.get_mut(&id).and_then(|h| h.npc.as_mut()).expect("just made");
            (npc.tag, npc.slot, npc.guard) = (Some(tag), slot, true);
            npc.beat = Some(Beat { after: Some(after), holds: true, sore: None });
            out.push(id);
        }
        out
    }

    /// One of these names at random, or the next that nobody about has.
    pub(crate) fn free_name(&mut self, k: &Kind) -> String {
        let (n, first) = (k.names.len(), self.dice.next() as usize);
        let taken = |name: &String| self.ships.values().any(|h| h.name == *name);
        (0..n).map(|i| &k.names[(first % n + i) % n]).find(|name| !taken(name)).unwrap_or(&k.names[first % n]).clone()
    }

    /// Whether the patrol with this tag may fire on the ship it came for.
    pub fn free_guns(&mut self, tag: u64, free: bool) {
        for b in self.ships.values_mut().filter_map(|h| h.npc.as_mut()).filter(|n| n.tag == Some(tag)).filter_map(|n| n.beat.as_mut()) {
            b.holds = !free;
        }
    }

    /// They go home.
    pub fn recall_patrol(&mut self, tag: u64) {
        for h in self.ships.values_mut() {
            let Some(n) = h.npc.as_mut().filter(|n| n.tag == Some(tag)) else { continue };
            let Some(b) = &mut n.beat else { continue };
            let done = b.after.take();
            n.leaving = true;
            if done.is_some() && h.target == done {
                (h.target, h.lock, h.tube_lock) = (None, 0.0, 0.0);
            }
        }
    }

    pub fn patrols(&self) -> impl Iterator<Item = Patrol<'_>> {
        self.ships.iter().filter_map(|(id, h)| {
            let n = h.npc.as_ref().filter(|n| n.beat.is_some())?;
            let p = h.track.now()?;
            Some(Patrol { id: *id, tag: n.tag?, name: &h.name, pose: p.pose, vel: p.vel, working: !n.beaten && !n.leaving && h.status() == Status::Working })
        })
    }

    /// Whether this patrol ship would fire on that ship now.
    pub fn hunts(&self, patrol: EntityId, ship: EntityId) -> bool {
        let Some(h) = self.ships.get(&patrol) else { return false };
        h.target == Some(ship) && h.npc.as_ref().and_then(|n| n.beat.as_ref()).is_some_and(|b| b.may_fire(ship, self.ships.get(&ship).is_some_and(Hull::raider)))
    }

    pub fn quarry(&self, ship: EntityId) -> Option<Quarry> {
        let h = self.ships.get(&ship).filter(|h| h.npc.is_none())?;
        Some(Quarry { status: h.status(), fired: h.fired, held: h.track.held, burning: h.track.burning })
    }

    /// Marks the players' ships that have an outlaw aboard, and no others.
    pub fn mark_wanted(&mut self, ships: &BTreeSet<EntityId>) {
        let mut new = Vec::new();
        for (id, h) in self.ships.iter_mut().filter(|(_, h)| h.npc.is_none()) {
            if h.wanted != ships.contains(id) {
                h.wanted = !h.wanted;
                new.push(*id);
            }
        }
        for id in new {
            self.out.extend(self.introduce(id).map(|t| (To::Seers(id), t)));
        }
    }

    /// Something said on the open radio by a ship that has somebody aboard.
    pub fn say(&mut self, ship: EntityId, text: &str) {
        if self.ships.contains_key(&ship) {
            self.out.push((To::Seers(ship), Tell::Says { ship, text: text.into() }));
        }
    }

    /// The job or the patrol a computer-run ship is part of.
    pub fn tag_of(&self, ship: EntityId) -> Option<u64> {
        self.ships.get(&ship)?.npc.as_ref()?.tag
    }

    pub fn side_of(&self, ship: EntityId) -> Option<Side> {
        self.ships.get(&ship).map(Hull::side)
    }

    /// Whether this is somebody's freighter, also one that has given up or that players hold.
    pub fn is_freighter(&self, ship: EntityId) -> bool {
        self.ships.get(&ship).is_some_and(|h| h.robbed.is_some() || h.npc.as_ref().is_some_and(|n| n.trip.is_some()))
    }

    /// Once a second: whom a patrol goes for, and whether she is done here.
    pub(crate) fn walk_beat(&mut self, world: &World, id: EntityId) {
        let Some(h) = self.ships.get(&id) else { return };
        let Some(me) = h.track.now().copied() else { return };
        let far = |o: &Hull| o.track.now().map_or(f64::INFINITY, |p| apart(world, &me.pose, &p.pose, self.tick));
        let npc = h.npc.as_ref().expect("a patrol");
        let beat = npc.beat.as_ref().expect("a patrol");
        let near = self.ships.values().filter(|o| o.npc.is_none()).map(far).fold(f64::INFINITY, f64::min);
        if if npc.beaten { npc.out_for > WRECK && near > 3_000.0 } else { npc.leaving && near > AWAY } {
            self.ships.remove(&id);
            return;
        }
        let fit = |i: &EntityId| self.ships.get(i).is_some_and(|o| o.status() == Status::Working && !o.docked);
        let sore = beat.sore.filter(|(by, at)| self.tick.0 < at.0 + SORE * crate::SECOND && fit(by)).map(|s| s.0);
        let raiders = || self.ships.iter().filter(|(_, o)| o.raider() && o.status() == Status::Working && far(o) < WATCH);
        // She stays beside a ship that is dead in space, and is still after her.
        let prey = beat.after.filter(|a| self.ships.get(a).is_some_and(|o| !o.track.burning));
        let best = sore.or_else(|| raiders().min_by(|a, b| far(a.1).total_cmp(&far(b.1))).map(|(i, _)| *i).filter(|_| prey.is_none())).or(prey);
        let h = self.ships.get_mut(&id).expect("just read");
        if h.target != best {
            (h.target, h.lock, h.tube_lock) = (best, 0.0, 0.0);
        }
    }

    pub(crate) fn count_fire(&mut self) {
        self.ships.values_mut().for_each(|h| h.fired += TICK_DT);
    }
}

/// Which way is up, if the ground is nearer than patrols like it.
pub(crate) fn too_low(world: &World, pose: &Pose, tick: Tick) -> Option<DVec3> {
    let still = Velocity::default();
    let (sys, _) = world.change_frame(pose, &still, FrameId::System, tick)?;
    let body = world.nearest_body(sys.pos, tick)?;
    world.body(body)?.ground.as_ref()?;
    let (here, _) = world.change_frame(pose, &still, FrameId::Body(body), tick)?;
    let high = here.pos.length() - world.body(body)?.radius;
    let low = high < 25_000.0 && high - world.surface_over_caves(body, here.pos)?.0 < FLOOR;
    low.then(|| pose.rot * here.rot.inverse() * here.pos.normalize_or(DVec3::Y))
}
