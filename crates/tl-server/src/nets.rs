//! Pirate nets (FLT-018): threads spread in empty space that stop a ship on a long burn and keep a Wick
//! from lighting. A net is a crate until somebody carries it out of an airlock and spreads it. A ship
//! with a good scanner sees one from far off, and her course goes round it. Anybody who floats up to
//! its hub can cut it. Nets never stop a ship that raiders leave alone, such as a new player's.

use super::*;
use crate::save::KIND_NET;
use serde::{Deserialize, Serialize};
use tl_combat::Tell;
use tl_flight::burn::{line_meets, Obstacle};
use tl_systems::Role;

/// The crate it comes in, a key into `data/goods`.
pub(super) const GOOD: &str = "snare_net";
/// How far its threads reach from the hub, metres. Wide, because a ship wanders a few kilometres while she
/// lines up, and her course with her.
pub const REACH: f64 = 12_000.0;
/// A course that goes round one leaves this much more room, metres.
const ROOM: f64 = 500.0;
/// No net holds this near to a station, whose guns keep the way clear, metres.
const PORT: f64 = 50_000.0;
/// Nor does one hold as near as this to another.
const APART: f64 = 2.0 * REACH;
/// How many times further than a ship a scanner sees a net: it is big. Twice that with somebody at it.
const SPOT: f64 = 8.0;
/// Somebody outside sees one from this far, metres.
const EYES: f64 = 15_000.0;
/// Seconds of the clock on the wall until the threads let go by themselves.
const LASTS: u64 = 2 * 3600;
/// The most that one person, and that everybody, can have out. The oldest goes first.
const EACH: usize = 2;
const ALL: usize = 40;
/// How near to the hub one must float to cut it, metres, and for how long, seconds.
const HAND: f64 = 5.0;
const CUT: f64 = 12.0;

pub(super) type Nets = BTreeMap<EntityId, Net>;

pub(super) struct Net {
    /// For the save.
    key: u128,
    at: Pose,
    by: AccountId,
    until: u64,
    /// Who is cutting it, and how much is done, from 0 to 1.
    cut: Option<(AccountId, f64)>,
    /// Who has been shown it, and how far it was cut then.
    shown: BTreeMap<AccountId, f32>,
}

#[derive(Serialize, Deserialize)]
struct Saved {
    at: Pose,
    by: AccountId,
    until: u64,
}

impl<S: Storage> Game<S> {
    pub(super) fn open_nets(&mut self) -> Result<(), String> {
        for (k, row) in self.jobs.ledger_mut().records(KIND_NET).map_err(|e| e.to_string())? {
            let (Ok(key), Ok(n)) = (u128::from_str_radix(&k, 16), serde_json::from_slice::<Saved>(&row)) else { continue };
            let id = self.new_id();
            self.nets.insert(id, Net { key, at: n.at, by: n.by, until: n.until, cut: None, shown: BTreeMap::new() });
        }
        Ok(())
    }

    /// Where a person floats, if they are out in open space.
    fn floating(&self, who: AccountId) -> Option<Pose> {
        let p = self.people.get(&who).filter(|p| p.seat.is_none() && p.gone.is_none())?;
        let at = crate::work::Around::outside(&self.near(), &p.pose());
        let out = matches!(p.foot.frame, FrameId::System | FrameId::Body(_) | FrameId::Beside(_));
        (out && self.world.sample(&at, self.tick).air_density <= 0.0).then_some(at)
    }

    /// Whoever floats outside with a net in their arms spreads it where they are.
    pub(super) fn lay_net(&mut self, who: AccountId, tx: TxId) -> Result<(), Refusal> {
        let at = self.floating(who).ok_or(Refusal::NotAllowed)?;
        let id = self.work.carried_by(who).ok_or(Refusal::Invalid)?;
        let (item, good) = self.work.crates().find(|(n, _)| *n == id).map(|(_, c)| (c.item, c.good.clone())).ok_or(Refusal::Gone)?;
        if good != GOOD {
            return Err(Refusal::Invalid);
        }
        let here = self.in_system(&at);
        let near_port = self.stations.iter().any(|s| self.world.body_pose(s.id, self.tick).pos.distance(here) < PORT);
        // It would fall on a moon.
        let pulled = self.world.sample(&at, self.tick).gravity.length() > 0.02;
        if near_port || pulled || self.nets.values().any(|n| self.in_system(&n.at).distance(here) < APART) {
            return Err(Refusal::NoSpace);
        }
        let net = Net { key: rand::random(), at, by: who, until: self.now + LASTS, cut: None, shown: BTreeMap::new() };
        let mut ctx = Ctx::new(tx, self.now);
        let saved = Saved { at: net.at, by: who, until: net.until };
        ctx.records.push(RecordChange::put(KIND_NET, key(ItemId(net.key)), serde_json::to_vec(&saved).expect("finite numbers")));
        self.jobs.destroy(ctx, item).map_err(|e| refusal("a net", e))?;
        self.pass_on_notices();
        let id = self.new_id();
        self.nets.insert(id, net);
        for (mine, most) in [(true, EACH), (false, ALL)] {
            let mut all: Vec<_> = self.nets.iter().filter(|(_, n)| !mine || n.by == who).map(|(id, n)| (n.until, *id)).collect();
            all.sort();
            for (_, old) in all.iter().take(all.len().saturating_sub(most)) {
                self.end_net(*old);
            }
        }
        self.show_nets();
        Ok(())
    }

    /// Somebody at the hub begins to cut. It goes on while they stay.
    pub(super) fn cut_net(&mut self, who: AccountId) -> Result<(), Refusal> {
        let me = self.floating(who).map(|p| self.in_system(&p)).ok_or(Refusal::NotAllowed)?;
        let id = self.nets.iter().find(|(_, n)| self.in_system(&n.at).distance(me) < HAND).map(|(id, _)| *id).ok_or(Refusal::TooFar)?;
        let net = self.nets.get_mut(&id).ok_or(Refusal::Gone)?;
        match net.cut {
            Some((other, _)) if other != who => return Err(Refusal::Busy),
            Some(_) => {}
            None => net.cut = Some((who, 0.0)),
        }
        Ok(())
    }

    fn end_net(&mut self, id: EntityId) {
        let Some(net) = self.nets.remove(&id) else { return };
        let records = vec![RecordChange::delete(KIND_NET, key(ItemId(net.key)))];
        if let Err(e) = self.jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records }) {
            log("forgetting a net", e);
        }
        let gone = tl_combat::encode(&Tell::NetGone { id });
        for who in net.shown.into_keys() {
            self.send(who, ToClient::Combat(gone.clone()));
        }
    }

    /// Once a tick, after the ships have moved.
    pub(super) fn step_nets(&mut self) {
        if self.nets.is_empty() {
            return;
        }
        let nets: Vec<_> = self.nets.iter().map(|(id, n)| (*id, self.in_system(&n.at))).collect();
        let mut caught = Vec::new();
        let mut lit = Vec::new();
        for (id, s) in &self.ships {
            let Some((burn, t)) = s.state.burn.and_then(|b| Some((b, b.elapsed?))) else { continue };
            if self.combat.as_ref().is_none_or(|c| c.is_spared(*id)) {
                continue;
            }
            // Who goes along takes the course of the one who leads, bends and all.
            if t <= TICK_DT * 1.5 && s.along.is_none() {
                lit.push(*id);
            }
            let (from, to) = (burn.at((t - TICK_DT).max(0.0)).0, burn.at(t).0);
            if let Some((net, hub)) = nets.iter().find(|(_, pos)| line_meets(from, to, &Obstacle { pos: *pos, radius: REACH })) {
                // Where she came nearest to the hub, and never on top of it.
                let along = (to - from).normalize_or(DVec3::Z);
                let beside = from + along * (*hub - from).dot(along).clamp(0.0, from.distance(to)) - *hub;
                let out = if beside.length() < 400.0 { beside.normalize_or(along.any_orthonormal_vector()) * 400.0 } else { beside };
                caught.push((*id, *net, *hub + out));
            }
        }
        for (ship, net, at) in caught {
            if let Some(s) = self.ships.get_mut(&ship) {
                clear_burn(&mut s.state);
                (s.state.pose.pos, s.onward) = (at, None);
            }
            self.tells.push((tl_combat::To::Crew(ship), Tell::Netted { ship, net }));
            if let Some(by) = self.nets.get(&net).map(|n| n.by) {
                let inside = self.people.get(&by).is_some_and(|p| p.foot.frame == FrameId::Interior(ship));
                if !inside {
                    self.send(by, ToClient::Combat(tl_combat::encode(&Tell::Netted { ship, net })));
                }
            }
        }
        // The course was laid anew as the drive lit, which knows nothing of nets.
        for id in lit {
            self.keep_clear_of_nets(id);
        }
        for id in nets.iter().map(|n| n.0) {
            let Some((who, _)) = self.nets.get(&id).and_then(|n| n.cut) else { continue };
            let near = self.floating(who).is_some_and(|p| self.nets.get(&id).is_some_and(|n| self.in_system(&p).distance(self.in_system(&n.at)) < HAND));
            let Some(n) = self.nets.get_mut(&id) else { continue };
            n.cut = n.cut.filter(|_| near).map(|(who, done)| (who, done + TICK_DT / CUT));
            if n.cut.is_some_and(|c| c.1 >= 1.0) {
                self.end_net(id);
            }
        }
        if self.tick.0.is_multiple_of(SECOND / 2) {
            let now = self.now;
            let over: Vec<_> = self.nets.iter().filter(|(_, n)| n.until <= now).map(|(id, _)| *id).collect();
            over.into_iter().for_each(|id| self.end_net(id));
            self.show_nets();
        }
    }

    /// Keeps the Wick of every ship inside a net from lighting. Once a second.
    pub(super) fn net_wicks(&mut self) {
        let Some(wicks) = &self.wicks else { return };
        let inside: Vec<_> = wicks.fitted().filter_map(|id| {
            let at = self.in_system(&self.ships.get(&id)?.state.pose);
            let spared = self.combat.as_ref().is_none_or(|c| c.is_spared(id));
            Some((id, !spared && self.nets.values().any(|n| self.in_system(&n.at).distance(at) < REACH)))
        }).collect();
        if let Some(w) = &mut self.wicks {
            inside.into_iter().for_each(|(id, held)| w.catch(id, held.then_some(wick::Hold::Net)));
        }
    }

    /// Whether the crew of a ship can see a net from her.
    fn sees_net(&self, ship: EntityId, hub: DVec3) -> bool {
        let Some(s) = self.ships.get(&ship) else { return false };
        let Some((sys, spec)) = self.combat.as_ref().and_then(|c| c.systems(ship)) else { return false };
        let manned = sys.people.iter().any(|p| p.working_seat().is_some_and(|i| spec.seats[i].role == Role::Scanner));
        self.in_system(&s.state.pose).distance(hub) < (spec.scan_range * SPOT * if manned { 2.0 } else { 1.0 }).max(EYES)
    }

    /// Bends a ship's course round every net that her crew can see. Says whether one was in the way.
    pub(super) fn keep_clear_of_nets(&mut self, ship: EntityId) -> bool {
        let seen: Vec<_> = self.nets.values().map(|n| self.in_system(&n.at)).filter(|at| self.sees_net(ship, *at)).collect();
        let seen: Vec<_> = seen.into_iter().map(|pos| Obstacle { pos, radius: REACH + ROOM + self.shell_width(ship) }).collect();
        let Some(s) = self.ships.get_mut(&ship).filter(|_| !seen.is_empty()) else { return false };
        bend_past(&self.world, &mut s.state, &seen, self.tick)
    }

    /// Tells people of the nets they can see, and of those they no longer do.
    fn show_nets(&mut self) {
        let mut out = Vec::new();
        for (id, net) in &self.nets {
            let hub = self.in_system(&net.at);
            let cut = net.cut.map_or(0.0, |c| c.1 as f32);
            for (who, p) in self.people.iter().filter(|(_, p)| p.gone.is_none()) {
                let sees = match p.foot.frame {
                    FrameId::Interior(ship) => self.sees_net(ship, hub),
                    _ => self.in_system(&p.pose()).distance(hub) < EYES,
                };
                match (sees, net.shown.get(who)) {
                    (true, Some(was)) if *was == cut => {}
                    (true, _) => out.push((*who, *id, Some(cut), Tell::Net { id: *id, at: net.at, mine: net.by == *who, cut })),
                    (false, Some(_)) => out.push((*who, *id, None, Tell::NetGone { id: *id })),
                    (false, None) => {}
                }
            }
        }
        for net in self.nets.values_mut() {
            net.shown.retain(|who, _| self.people.contains_key(who));
        }
        for (who, id, cut, tell) in out {
            if let Some(n) = self.nets.get_mut(&id) {
                match cut {
                    Some(c) => drop(n.shown.insert(who, c)),
                    None => drop(n.shown.remove(&who)),
                }
            }
            self.send(who, ToClient::Combat(tl_combat::encode(&tell)));
        }
    }

    /// For tests and moderators' tools: puts a crate that belongs to nobody in a ship.
    pub fn put_crate_in(&mut self, ship: ItemId, good: &str) {
        let prize = self.prizes.iter().any(|(id, _)| self.ships.get(id).is_some_and(|s| s.item == ship));
        self.jobs.know_prize(ship, true);
        if let Err(e) = self.jobs.stock_prize(Ctx::new(TxId(rand::random()), self.now), ship, &[good.to_string()]) {
            log("a crate", e);
        }
        self.jobs.know_prize(ship, prize);
        self.pass_on_notices();
    }

    /// For tests and moderators' tools.
    pub fn nets(&self) -> impl Iterator<Item = (EntityId, Pose)> + '_ {
        self.nets.iter().map(|(id, n)| (*id, n.at))
    }
}
