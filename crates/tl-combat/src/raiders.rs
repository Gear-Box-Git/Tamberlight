//! Ships run by the computer. They fly the same flight model with the same controls, sit in the same
//! seats and mend by the same rules as players. Never aboard a player's ship.

use crate::{after_flight, before_flight, hired::Trip, lanterns::{Drawn, Kit, Lanterns}, man, police::{too_low, Beat}, shots::{reach, time_to_meet, wander, Pull}, space::{apart, held}, Combat, Happened, Hull, Tell, To};
use glam::{DQuat, DVec3};
use rayon::prelude::*;
use serde::Deserialize;
use std::collections::{BTreeMap, BTreeSet, HashMap};
use tl_core::{
    ship::{Assists, FlightMode, PilotInput},
    EntityId, FrameId, Pose, Tick, Velocity, TICK_DT, TICK_HZ,
};
use tl_flight::{clear::Around, ShipSpec, ShipState};
use tl_sim::AllDoors;
use tl_systems::{bots::Crew, guns, Preset, Role, Status, Systems, SystemsSpec};
use tl_world::World;

const SECOND: u64 = TICK_HZ as u64;
/// Seconds out of action that count as beaten.
const BEATEN: f64 = 12.0;
/// Seconds out of action before a beaten raider's crew begin to get her going again.
pub(crate) const LIE_LOW: f64 = 180.0;
/// How long the crew of a beaten raider nobody is near try to get her going before they leave her, seconds.
const WRECK: f64 = 600.0;
/// A lair's raiders start at least this far from every player, metres.
const ROOM: f64 = 5_000.0;
/// Raiders further than this from every player go home, metres.
const LOST: f64 = 40_000.0;
/// Nobody comes uninvited this near to a job's raiders or freighter, metres.
const JOB: f64 = 20_000.0;
/// The part of a bounty paid for a raider who was hurt, ran and got away.
const SEEN_OFF: f64 = 0.4;
/// How much sooner a raider runs for each friend lost, in hull left.
const DISMAY: f64 = 0.2;
/// Seconds between two things one raider says.
const BREATH: f64 = 9.0;
/// The best and worst a ship's record can make of it. See [`Raiders::form`].
const FORM: (f64, f64) = (-4.0, 3.0);
/// Where a ship that has not fought yet begins: against raiders who aim worse and wait longer.
const START: f64 = -2.0;
/// How much worse raiders aim, and how much longer they wait, for each point below even.
const EASE: f64 = 0.35;
/// A ship with less hull than this is a small one, such as a new player is given.
const SMALL: f64 = 400.0;
/// How much weaker raiders are against small ships alone, for each point below even, and the weakest they get.
const WEAKER: (f64, f64) = (0.3, 0.3);

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RaiderData {
    pub(crate) kinds: HashMap<String, Kind>,
    gangs: Vec<Gang>,
    pub lairs: Vec<Lair>,
    ambush: Ambush,
    pub(crate) drawn: Drawn,
    lines: BTreeMap<Moment, Vec<String>>,
    /// The police's ships.
    pub(crate) patrols: HashMap<String, Kind>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Kind {
    pub model: String,
    pub(crate) names: Vec<String>,
    crew: usize,
    hand: f64,
    pub(crate) bounty: i64,
    style: Style,
    /// Hull left at which they run.
    nerve: f64,
    /// Seconds between bursts.
    rest: f64,
    /// Seconds between changes of direction.
    dodge: f64,
    /// Crates she may have aboard, by key into `data/goods`, and how likely each is. Never none at all.
    #[serde(default)]
    pub(crate) hold: Vec<(String, f64)>,
    /// Guns she has in place of her model's own, mount by mount and by name into `data/systems/guns.ron`.
    /// An empty name leaves what is there.
    #[serde(default)]
    guns: Vec<String>,
}

/// What a freighter carries besides what a job wants of her.
const TRADED: [(&str, f64); 4] = [("spirits", 0.9), ("salvaged_circuits", 0.7), ("suit_cloth", 0.7), ("lampglass", 0.5)];

impl Kind {
    /// Her model with the guns this kind fits. None if there is no such model, mount or gun in that size.
    fn armed(&self) -> Option<SystemsSpec> {
        let mut spec = SystemsSpec::named(&self.model)?;
        for (n, model) in self.guns.iter().enumerate().filter(|(_, m)| !m.is_empty()) {
            let gun = spec.hardpoints.get_mut(n)?.fitted.as_mut()?;
            let sizes = guns::Catalogue::builtin().gun(model)?.sizes;
            if !(sizes.0..=sizes.1).contains(&gun.size) {
                return None;
            }
            gun.model.clone_from(model);
        }
        Some(spec)
    }
    /// Somebody who knows what they are doing, for measuring ships against each other.
    pub fn trial(model: &str, crew: usize) -> Self {
        Self { model: model.into(), names: Vec::new(), crew, hand: 0.007, bounty: 0, style: Style::Stand, nerve: -9.0, rest: 0.0, dodge: 3.5, hold: Vec::new(), guns: Vec::new() }
    }
    /// A freighter's crew: they can shoot, but it is not what they are for.
    pub fn trader(model: &str, crew: usize) -> Self {
        Self { model: model.into(), names: Vec::new(), crew, hand: 0.04, bounty: 0, style: Style::Stand, nerve: 0.0, rest: 1.5, dodge: 5.0, hold: TRADED.map(|(good, chance)| (good.into(), chance)).into(), guns: Vec::new() }
    }
}

/// How a raider fights.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub(crate) enum Style {
    /// Goes round and round, guns on you.
    Circle,
    /// Comes in fast, goes past, runs out and turns for another go.
    Passes,
    /// Hangs back near the end of her reach.
    Stand,
    /// Comes in close and stays there.
    Close,
}

/// When a raider has something to say.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Deserialize)]
enum Moment {
    Found,
    Hurt,
    Friend,
    Run,
    Stopped,
    /// Starts to damp somebody's Wick.
    Damp,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Gang {
    from: usize,
    kinds: Vec<String>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Lair {
    pub name: String,
    pub body: u16,
    pub at: DVec3,
    /// How near a player has to come.
    pub wakes: f64,
    /// Seconds before it fills up again.
    pub again: f64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Ambush {
    /// Seconds loitering before anybody takes an interest.
    after: f64,
    /// Seconds between, about.
    every: f64,
    /// Metres away they turn up.
    from: f64,
}

impl RaiderData {
    pub fn from_ron(text: &str) -> Result<Self, String> {
        let d: Self = ron::from_str(text).map_err(|e| e.to_string())?;
        for (name, k) in d.kinds.iter().chain(&d.patrols) {
            let spec = SystemsSpec::named(&k.model).ok_or(format!("{name}: no ship called {}", k.model))?;
            if k.crew == 0 || k.crew > spec.seats.len() || k.names.is_empty() {
                return Err(format!("{name}: {} seats and {} names", spec.seats.len(), k.names.len()));
            }
        }
        if [Moment::Found, Moment::Hurt, Moment::Friend, Moment::Run, Moment::Stopped, Moment::Damp].iter().any(|m| d.lines.get(m).is_none_or(Vec::is_empty)) {
            return Err("every moment needs a line".into());
        }
        if !d.gangs.iter().any(|g| g.from <= 1) || d.gangs.iter().any(|g| g.kinds.iter().any(|k| !d.kinds.contains_key(k))) {
            return Err("every gang needs known kinds, and one must suit a lone player".into());
        }
        if let Some((name, _)) = d.kinds.iter().chain(&d.patrols).find(|(_, k)| k.armed().is_none()) {
            return Err(format!("{name} has a model, mount or gun that does not exist"));
        }
        Ok(d)
    }
    pub fn builtin() -> Self {
        Self::from_ron(include_str!("../../../data/combat/raiders.ron")).expect("raiders.ron")
    }
}

/// One raider: the ship and the people in it.
pub struct Npc {
    pub state: ShipState,
    pub crew: Crew,
    pub(crate) flight: ShipSpec,
    pub(crate) kind: Kind,
    /// The job she is part of.
    pub(crate) tag: Option<u64>,
    /// Where she is bound, for a freighter. Raiders have none.
    pub(crate) trip: Option<Trip>,
    /// On the other side: fights raiders the way they fight.
    pub(crate) guard: bool,
    /// For the police, who are guards too.
    pub(crate) beat: Option<Beat>,
    /// Has had somebody to fight.
    met: bool,
    /// Her place in the gang, so that they come from different sides.
    pub(crate) slot: usize,
    /// Going past or running out, for those who fight in passes.
    past: bool,
    /// Friends lost since it began.
    lost: usize,
    said: Vec<Moment>,
    /// Seconds before she can say anything more.
    breath: f64,
    /// Aim error of the moment.
    drift: DVec3,
    pub(crate) weave: f64,
    /// Seconds out of action.
    pub(crate) out_for: f64,
    pub(crate) beaten: bool,
    /// The news is out that she is there for the taking. See [`Happened::Adrift`].
    pub(crate) adrift: bool,
    /// Had enough, or done what they came for.
    pub(crate) leaving: bool,
    /// Leaving because it hurt.
    cowed: bool,
    /// Seconds with nobody to fight.
    idle: f64,
    pub(crate) grudge: Option<EntityId>,
    /// Her Wick and her damper, if she has them.
    pub(crate) kit: Kit,
}

impl Npc {
    pub fn provoked_by(&mut self, by: EntityId) {
        self.grudge = Some(by);
    }
    pub fn running(&self) -> bool {
        self.leaving && !self.beaten
    }
    /// Aims worse and waits longer against a ship that has lost lately or never fought, and the other
    /// way round. `form` is as in [`Raiders::form`].
    pub(crate) fn ease(&mut self, form: f64) {
        let much = if form < 0.0 { 1.0 - EASE * form } else { 1.0 - 0.1 * form };
        self.kind.hand *= much;
        self.kind.rest *= much;
    }
    /// How well she tends a flame, 0..=1: about as well as she shoots.
    pub(crate) fn tending(&self) -> f64 {
        (0.65 - self.kind.hand * 8.0).clamp(0.1, 1.0)
    }
    pub(crate) fn give_up(&mut self) {
        (self.leaving, self.cowed) = (true, true);
    }
    /// Seconds between bursts.
    pub(crate) fn rest(&self) -> f64 {
        self.kind.rest
    }
}

pub struct Raiders {
    pub(crate) data: RaiderData,
    pub(crate) lanterns: Lanterns,
    /// Tick at which each lair fills up again.
    asleep: Vec<Tick>,
    /// Seconds each ship has been loitering.
    loitering: BTreeMap<EntityId, f64>,
    /// How each ship has done lately. A raider beaten is worth half a point and being stopped costs
    /// one. Those who keep winning meet harder gangs with steadier hands, and those who keep losing
    /// get an easier time.
    form: BTreeMap<EntityId, f64>,
    /// Ships nobody ambushes. See [`Combat::spare`].
    spared: BTreeSet<EntityId>,
}

impl Raiders {
    pub fn new(data: RaiderData) -> Self {
        Self { asleep: vec![Tick(0); data.lairs.len()], data, lanterns: Lanterns::default(), loitering: BTreeMap::new(), form: BTreeMap::new(), spared: BTreeSet::new() }
    }
}

/// The ships that did a raider harm, most first.
pub(crate) fn culprits(h: &Hull) -> Vec<EntityId> {
    let mut by: Vec<_> = h.hurt_by.iter().map(|(i, d)| (*i, *d)).collect();
    by.sort_by(|a, b| b.1.total_cmp(&a.1));
    by.into_iter().map(|b| b.0).collect()
}

/// Notices a raider being out of the fight, once.
pub fn judge(id: EntityId, h: &mut Hull, happened: &mut Vec<Happened>) {
    let by = culprits(h);
    let status = h.status();
    let npc = h.npc.as_mut().expect("only raiders are judged");
    if status == Status::Working && npc.crew.alive() {
        npc.out_for = 0.0;
        return;
    }
    npc.out_for += TICK_DT;
    if npc.beaten || (npc.out_for < BEATEN && status != Status::Destroyed) {
        return;
    }
    npc.beaten = true;
    happened.push(Happened::Beaten { ship: id, model: h.model.clone(), bounty: npc.kind.bounty, by, tag: npc.tag });
}

impl Combat {
    pub(crate) fn run_raiders(&mut self, world: &World, doors: &AllDoors, next_id: &mut impl FnMut() -> EntityId) {
        let ids: Vec<_> = self.ships.iter().filter(|(_, h)| h.npc.is_some()).map(|(id, _)| *id).collect();
        if self.tick.0.is_multiple_of(SECOND) {
            for id in &ids {
                if self.ships[id].patrol() { self.walk_beat(world, *id) } else if self.ships[id].guard() { self.guard_target(world, *id) } else if self.ships[id].raider() { self.reconsider(world, *id) } else { self.trader_target(world, *id) }
            }
            self.wake_lairs(world, next_id);
            self.plan_ambush(world, next_id);
            self.draw_raiders(world, next_id);
        }
        // What each has round it does not change while they fly, and is most of the work: shared between
        // processors once there are many.
        let flying: Vec<_> = ids.iter().filter_map(|id| Some((*id, self.ships.get(id).filter(|h| h.raider() || h.guard())?.npc.as_deref()?))).collect();
        let hazards = |(id, n): &(EntityId, &Npc)| (*id, tl_sim::round_about(world, doors, &n.state, &n.flight, self.tick));
        let mut hazards: HashMap<EntityId, Around> = flying.par_iter().with_min_len(8).map(hazards).collect();
        for id in ids {
            match self.ships.get(&id).map(|h| h.raider() || h.guard()) {
                Some(true) => self.fly_raider(world, doors, id, hazards.remove(&id).unwrap_or_default()),
                Some(false) => self.fly_trader(world, doors, id),
                None => {}
            }
        }
    }

    /// From now on nobody comes uninvited for these ships, and for no others but these. They still meet
    /// raiders where those live, on a job, or beside somebody who is not spared.
    pub fn spare(&mut self, ships: impl IntoIterator<Item = EntityId>) {
        self.raiders.spared = ships.into_iter().collect();
    }

    pub fn is_spared(&self, ship: EntityId) -> bool {
        self.raiders.spared.contains(&ship)
    }

    /// Ships that are worth a raider's while.
    fn prey(&self) -> impl Iterator<Item = (&EntityId, &Hull)> {
        self.ships.iter().filter(|(_, h)| !h.raider() && !h.track.held && !h.track.burning && !h.docked && h.status() == Status::Working)
    }

    /// The nearest raider still in the fight, sticking with the present one unless another is much closer.
    fn guard_target(&mut self, world: &World, id: EntityId) {
        let Some(me) = self.ships.get(&id).and_then(|h| h.track.now()).copied() else { return };
        let now = self.ships[&id].target;
        let far = |(i, o): &(&EntityId, &Hull)| {
            o.track.now().map_or(f64::INFINITY, |p| apart(world, &me.pose, &p.pose, self.tick)) * if now == Some(**i) { 0.6 } else { 1.0 }
        };
        let foes = self.ships.iter().filter(|(_, o)| o.raider() && o.status() == Status::Working);
        let best = foes.min_by(|a, b| far(a).total_cmp(&far(b))).map(|(i, _)| *i);
        let h = self.ships.get_mut(&id).expect("just read");
        if h.target != best {
            (h.target, h.lock, h.tube_lock) = (best, 0.0, 0.0);
        }
    }

    fn reconsider(&mut self, world: &World, id: EntityId) {
        let Some(h) = self.ships.get(&id) else { return };
        let Some(me) = h.track.now().copied() else { return };
        let far = |o: &Hull| o.track.now().map_or(f64::INFINITY, |p| apart(world, &me.pose, &p.pose, self.tick));
        let mut after: BTreeMap<EntityId, usize> = BTreeMap::new();
        for x in self.ships.iter().filter(|(n, _)| **n != id).filter_map(|(_, x)| x.target.filter(|_| x.npc.as_ref().is_some_and(|x| !x.leaving))) {
            *after.entry(x).or_default() += 1;
        }
        let nearest = self.ships.values().filter(|o| o.players() || o.guard()).map(far).fold(f64::INFINITY, f64::min);
        let npc = h.npc.as_ref().expect("a raider");
        let score = |i: &EntityId, far: f64| {
            let liked = if h.target == Some(*i) { 0.6 } else { 1.0 };
            let owed = if npc.grudge == Some(*i) { 0.5 } else { 1.0 };
            // They spread out over the ships there are, rather than all jump on the nearest.
            let others = after.get(i).copied().unwrap_or(0);
            far * liked * owed * (1.0 + 0.7 * others as f64)
        };
        let best = self.prey().map(|(i, o)| (i, far(o))).filter(|(_, far)| *far < h.spec.scan_range.max(12_000.0)).map(|(i, far)| (*i, score(i, far))).min_by(|a, b| a.1.total_cmp(&b.1)).map(|(i, _)| i);
        // The worst of the hull: a raider with no friends left thinks again.
        let hurt = h.sys.hull < h.spec.hull * (npc.kind.nerve + DISMAY * npc.lost as f64).min(0.7);
        let close = best.and_then(|t| self.ships.get(&t)).is_some_and(|o| far(o) < 5_000.0);
        let stopped = self.ships.values().any(|o| !o.raider() && o.status() == Status::Disabled && o.hurt_by.contains_key(&id) && far(o) < 8_000.0);
        let port = held(world, &me.pose, self.tick);
        let damps = self.holds_off(h);
        let now = self.tick;
        let h = self.ships.get_mut(&id).expect("just read");
        if h.target != best {
            (h.target, h.lock, h.tube_lock) = (best, 0.0, 0.0);
        }
        let npc = h.npc.as_mut().expect("a raider");
        npc.met |= best.is_some();
        // One who is part of a job waits for as long as it takes.
        let waiting = npc.tag.is_some() && !npc.met;
        npc.idle = if best.is_some() || waiting { 0.0 } else { npc.idle + 1.0 };
        // Once they have stopped you there is nothing more to gain from killing you.
        npc.cowed |= hurt && !npc.leaving;
        let was = npc.leaving;
        npc.leaving |= hurt || port || npc.idle > 20.0;
        let turned = npc.running() && !was;
        let moment = match () {
            _ if npc.beaten => None,
            _ if npc.cowed => Some(Moment::Run),
            _ if stopped => Some(Moment::Stopped),
            _ if npc.leaving => None,
            _ if damps => Some(Moment::Damp),
            _ if npc.lost > 0 => Some(Moment::Friend),
            _ if h.sys.hull < h.spec.hull * 0.75 => Some(Moment::Hurt),
            _ if close => Some(Moment::Found),
            _ => None,
        };
        npc.breath -= 1.0;
        let say = moment.filter(|m| !npc.said.contains(m) && npc.breath <= 0.0 && npc.crew.alive());
        if let Some(m) = say {
            npc.said.push(m);
            npc.breath = BREATH;
        }
        if npc.running() && npc.cowed && npc.think_of_crossing(h.quiet, nearest) {
            h.sys.use_preset(&h.spec, Preset::Work); // the long drive wants its share of the power
        }
        let crossing = npc.running() && npc.cowed && npc.kit.busy(now);
        let away = crossing && (npc.kit.lighting() || npc.kit.crossed());
        let done = if npc.beaten { npc.out_for > WRECK && nearest > 3_000.0 } else { npc.leaving && nearest > 15_000.0 && !crossing };
        let (ran, by) = (npc.running() && npc.cowed, culprits(h));
        if turned {
            self.out.push((To::Seers(id), Tell::Runs { ship: id }));
        }
        if let Some(m) = say {
            let lines = &self.raiders.data.lines[&m];
            let text = lines[(self.dice.next() % lines.len() as u64) as usize].clone();
            self.out.push((To::Seers(id), Tell::Says { ship: id, text }));
        }
        // A beaten one stays where she is, as a wreck. The server takes her over, or she is gone a second later.
        let npc = self.ships[&id].npc.as_ref().expect("a raider");
        let empty = npc.beaten && !npc.crew.alive() && nearest > 3_000.0;
        let go = done || (nearest > LOST && !waiting && !away);
        if (go || empty) && npc.beaten && !npc.adrift && self.may_board(id).is_ok() {
            self.ships.get_mut(&id).and_then(|h| h.npc.as_mut()).expect("just read").adrift = true;
            self.happened.push(Happened::Adrift { ship: id });
            return;
        }
        if go {
            let h = self.ships.remove(&id).expect("just read");
            let npc = h.npc.expect("a raider");
            if !npc.beaten {
                let seen_off = ran && !by.is_empty();
                let bounty = if seen_off { (npc.kind.bounty as f64 * SEEN_OFF) as i64 } else { 0 };
                for ship in by.iter().filter(|_| seen_off) {
                    self.out.push((To::Crew(*ship), Tell::Away { name: h.name.clone(), share: bounty / by.len() as i64 }));
                }
                self.happened.push(Happened::Away { ship: id, model: h.model, bounty, by, tag: npc.tag });
            }
        }
    }

    /// Keeps the score from the news since `from`, and lets a gang know when one of theirs is out of it.
    pub(crate) fn keep_score(&mut self, world: &World, from: usize) {
        for i in from..self.happened.len() {
            let Happened::Beaten { ship, by, .. } = &self.happened[i] else { continue };
            for b in by {
                let f = self.raiders.form.entry(*b).or_insert(START);
                *f = (*f + 0.5).min(FORM.1);
            }
            let Some(at) = self.ships.get(ship).and_then(|h| Some(h.track.now()?.pose)) else { continue };
            let ship = *ship;
            for (id, h) in &mut self.ships {
                let near = h.track.now().is_some_and(|p| apart(world, &at, &p.pose, self.tick) < LOST);
                if let Some(n) = h.npc.as_mut().filter(|n| n.trip.is_none() && *id != ship && near) {
                    n.lost += 1;
                }
            }
        }
        self.raiders.form.retain(|id, _| self.ships.contains_key(id));
    }

    /// A player's ship has been stopped by somebody.
    pub(crate) fn stopped(&mut self, id: EntityId) {
        let f = self.raiders.form.entry(id).or_insert(START);
        *f = (*f - 1.0).max(FORM.0);
    }

    fn fly_raider(&mut self, world: &World, doors: &AllDoors, id: EntityId, hazards: Around) {
        let Some(h) = self.ships.get(&id) else { return };
        let seen = |t: EntityId| {
            let o = self.ships.get(&t)?;
            Some((o.track.before(self.tick)?.seen_from(world, h.npc.as_ref()?.state.pose.frame, self.tick)?, o.spec.half.z))
        };
        let goal = h.target.and_then(seen);
        let damps = self.holds_off(h);
        let h = self.ships.get_mut(&id).expect("just read");
        let range = reach(h);
        let flown = h.sys.manned(&h.spec, Role::Pilot);
        let npc = h.npc.as_mut().expect("a raider");
        let s = &mut npc.state;
        let assists = Assists { hold_velocity: false, landing: false, limit_g: true, ..Assists::default() };
        let idle = PilotInput { panels_open: true, assists, ..PilotInput::default() };
        npc.weave += TICK_DT;
        // The pull of a moon is met by asking for a little more speed upwards.
        let weight = npc.beat.as_ref().map_or(DVec3::ZERO, |_| tl_world::Environment::sample(world, &s.pose, self.tick).gravity * 0.5);
        let up = npc.beat.as_ref().and_then(|_| too_low(world, &s.pose, self.tick));
        let input = match goal {
            _ if !flown => idle,
            Some((them, _)) if damps && npc.kit.stand_off(them.pose.pos - s.pose.pos).is_some() => {
                let gap = them.pose.pos - s.pose.pos;
                let way = npc.kit.stand_off(gap).unwrap_or_default();
                PilotInput { panels_open: true, ..steer(s, &npc.flight, gap, way, them.vel.linear, 2.0, assists, way * 2_000.0, &hazards) }
            }
            Some((them, length)) => {
                let gap = them.pose.pos - s.pose.pos;
                let ahead = gap.normalize_or(DVec3::NEG_Z);
                let drift = them.vel.linear - s.vel.linear;
                let phase = (npc.weave / npc.kind.dodge).floor();
                let around = DQuat::from_axis_angle(ahead, phase * 2.4 + npc.slot as f64 * 2.1) * ahead.any_orthonormal_vector();
                let sizes = length + h.spec.half.z;
                let near = sizes + match npc.kind.style {
                    Style::Circle => (range * 0.2).clamp(140.0, 320.0),
                    Style::Passes => 90.0,
                    Style::Stand => (range * 0.6).min(1_200.0),
                    Style::Close => 110.0,
                };
                if npc.kind.style == Style::Passes {
                    npc.past = if npc.past { gap.length() < near + 500.0 } else { gap.length() < near + 60.0 };
                }
                let away = npc.leaving || npc.past;
                let closing = ((gap.length() - near) / 300.0).clamp(-1.0, 1.0);
                let want = match () {
                    _ if npc.leaving => -ahead,
                    _ if npc.past => (around * 0.8 - ahead).normalize_or(-ahead),
                    // Straight in, but never in a line that is easy to hit.
                    _ if npc.kind.style == Style::Passes => (ahead + around * 0.45).normalize_or(ahead),
                    _ => (ahead * closing + around * (1.0 - 0.7 * closing.abs())).normalize_or(ahead),
                };
                let nose = if away { want } else { gap + drift * time_to_meet(gap, drift, 1300.0) };
                let want = up.map_or(want, |up| (want + up * 3.0).normalize_or(up));
                // Coming in from far off they hurry.
                let hurry = if npc.leaving { 4.0 } else if npc.kind.style == Style::Passes { 1.4 } else { 1.0 + (gap.length() / 3_000.0).min(3.0) };
                PilotInput { panels_open: true, ..steer(s, &npc.flight, nose, want, them.vel.linear - weight, hurry, assists, if away { want * 2_000.0 } else { gap }, &hazards) }
            }
            // Nobody about: away along the nose.
            None if npc.beat.is_some() => {
                // Home is up and away.
                let home = if npc.leaving { (s.pose.forward() - weight).normalize_or(DVec3::NEG_Z) } else { up.unwrap_or(DVec3::ZERO) };
                PilotInput { panels_open: true, ..steer(s, &npc.flight, if npc.leaving { home } else { s.pose.forward() }, home, -weight, 3.0, assists, home * 2_000.0, &hazards) }
            }
            None if npc.leaving && !npc.kit.crossed() => PilotInput { throttle: 0.6, ..idle },
            None => idle,
        };
        let input = if flown { npc.cross(world, self.tick, id).unwrap_or(input) } else { input };
        let s = &mut npc.state;
        before_flight(&h.sys, &h.spec, s);
        // Raiders refuel where nobody looks.
        s.fuel = s.fuel.max(npc.flight.fuel_capacity * 0.3);
        let event = match &mut npc.kit.drive {
            Some(f) => {
                f.hold = tl_flight::wick::fight_hold(Some(h.quiet));
                let event = tl_sim::wick::step_fitted(s, f, &input, &npc.flight, world, doors, self.tick);
                s.visible.dimmed = f.dimmed();
                h.track.dark = f.wick.dark;
                event
            }
            None => {
                tl_sim::step_ship(s, &input, &npc.flight, world, doors, self.tick);
                None
            }
        };
        after_flight(&mut h.sys, &h.spec, s);
        let port = held(world, &s.pose, self.tick);
        h.track.push(self.tick, s, port);
        if let Some(what) = event {
            npc.after_wick(&what, self.tick);
            self.happened.push(Happened::Wick { ship: id, what });
        }
    }

    /// What each of a raider's gunners does this tick.
    pub(crate) fn raider_pulls(&self, world: &World, id: EntityId) -> Vec<Pull> {
        let h = &self.ships[&id];
        let npc = h.npc.as_ref().expect("a raider");
        let (Some(me), false) = (h.track.now(), npc.leaving && h.quiet > 5.0) else { return Vec::new() };
        let them = h.target.and_then(|t| self.ships.get(&t)).and_then(|o| Some((o.track.now()?.seen_from(world, me.pose.frame, self.tick)?, o.status())));
        let Some((them, Status::Working)) = them else { return Vec::new() };
        if npc.beat.as_ref().is_some_and(|b| h.target.is_some_and(|t| !b.may_fire(t, self.ships.get(&t).is_some_and(Hull::raider)))) {
            return Vec::new();
        }
        let gap = them.pose.pos - me.pose.pos;
        let drift = them.vel.linear - me.vel.linear;
        let inv = me.pose.rot.inverse();
        let mut out = Vec::new();
        for (i, point) in h.spec.hardpoints.iter().enumerate() {
            let Some(gun) = guns::stats(point) else { continue };
            let Some(who) = npc.crew.ids().find(|w| guns::may_use(&h.sys, &h.spec, *w, i).is_ok()) else { continue };
            let lead = inv * (gap + drift * time_to_meet(gap, drift, gun.speed)) - point.at;
            let aim = lead.normalize_or(point.facing);
            let aim = aim + npc.drift * guns::wander(&h.sys, &h.spec);
            // Bursts, with a breath between, so that there is a moment to answer in.
            let burst = (npc.weave + i as f64 * 0.7) % (1.5 + npc.rest()) < 1.5;
            let on = h.sys.guns[i].aim.angle_between(aim) < 0.03;
            out.push(Pull { hardpoint: i, who: Some(who), aim, fire: burst && on && gap.length() < gun.range * 0.9, lag: 0 });
        }
        out
    }

    pub(crate) fn shake_hands(&mut self) {
        for h in self.ships.values_mut() {
            if let Some(npc) = &mut h.npc {
                let size = npc.kind.hand * 3.0;
                wander(&mut self.dice, &mut npc.drift, size);
            }
        }
    }

    pub(crate) fn crowd(&self, world: &World, at: &Pose, within: f64) -> usize {
        let near = |h: &&Hull| h.players() && h.track.now().is_some_and(|p| apart(world, at, &p.pose, self.tick) < within);
        self.ships.values().filter(near).map(|h| h.sys.people.len()).sum()
    }

    /// Near the raiders or the freighter of a job, wrecks aside. A job's fight is made to suit whoever
    /// takes it, so nobody else joins in.
    pub(crate) fn spoken_for(&self, world: &World, at: &Pose) -> bool {
        let hired = |h: &Hull| h.npc.as_ref().is_some_and(|n| n.tag.is_some() && !n.beaten);
        self.ships.values().any(|h| hired(h) && h.track.now().is_some_and(|p| apart(world, at, &p.pose, self.tick) < JOB))
    }

    fn wake_lairs(&mut self, world: &World, next_id: &mut impl FnMut() -> EntityId) {
        for i in 0..self.raiders.data.lairs.len() {
            let lair = self.raiders.data.lairs[i].clone();
            if self.raiders.asleep[i] > self.tick {
                continue;
            }
            let at = Pose { frame: FrameId::Body(lair.body), pos: lair.at, rot: DQuat::IDENTITY };
            let near = |h: &Hull| h.track.now().is_some_and(|p| apart(world, &at, &p.pose, self.tick) < lair.wakes);
            if !self.prey().any(|(_, h)| near(h) && h.track.now().is_some_and(|p| !self.spoken_for(world, &p.pose))) {
                continue;
            }
            // The last lot are still about.
            if self.ships.values().any(|h| h.raider() && near(h)) {
                continue;
            }
            let crowd = self.crowd(world, &at, lair.wakes);
            // They come from a way off, never out of nowhere beside somebody who is already here.
            let clear = |at: &Pose, s: &Self| s.prey().all(|(_, h)| h.track.now().is_none_or(|p| apart(world, at, &p.pose, s.tick) > ROOM));
            let mut from = at;
            for far in 1..=16 {
                if clear(&from, self) {
                    break;
                }
                from.pos = lair.at + self.dice.way() * ROOM * (1.0 + 0.2 * far as f64);
            }
            if !clear(&from, self) {
                continue;
            }
            self.raiders.asleep[i] = Tick(self.tick.0 + (lair.again * SECOND as f64) as u64);
            self.fit_gang(world, &from, Velocity::default(), crowd, next_id);
        }
    }

    /// Away from every moon and station, where raiders dare to come.
    pub(crate) fn in_the_open(&self, world: &World, pose: &Pose) -> bool {
        pose.frame == FrameId::System && world.nearest_body(pose.pos, self.tick).is_none()
    }

    fn plan_ambush(&mut self, world: &World, next_id: &mut impl FnMut() -> EntityId) {
        let Ambush { after, every, from } = self.raiders.data.ambush.clone();
        let out_there: Vec<_> = self.prey().filter(|(id, h)| !h.sys.people.is_empty() && !self.raiders.spared.contains(id)).filter_map(|(id, h)| Some((*id, *h.track.now()?))).collect();
        self.raiders.loitering.retain(|id, _| out_there.iter().any(|(o, _)| o == id));
        for (id, p) in out_there {
            // Only in open space, and one gang at a time.
            let open = self.in_the_open(world, &p.pose);
            let busy = self.ships.values().any(|h| h.raider() && h.track.now().is_some_and(|n| apart(world, &p.pose, &n.pose, self.tick) < LOST));
            let busy = busy || self.spoken_for(world, &p.pose);
            if self.raiders.lanterns.is_warming(id) {
                continue; // `drawn` says how often they come to that
            }
            let waited = self.raiders.loitering.entry(id).or_default();
            if !open || busy {
                *waited = 0.0;
                continue;
            }
            *waited += 1.0;
            if *waited < after || !self.dice.chance(1.0 / every) {
                continue;
            }
            *waited = 0.0;
            let at = Pose { pos: p.pose.pos + self.dice.way() * from, ..p.pose };
            let crowd = self.crowd(world, &p.pose, 5_000.0);
            self.fit_gang(world, &at, p.vel, crowd, next_id);
        }
    }

    pub(crate) fn fit_gang(&mut self, world: &World, at: &Pose, vel: Velocity, crowd: usize, next_id: &mut impl FnMut() -> EntityId) {
        // Whoever keeps winning gets more of a fight, and whoever keeps losing less of one.
        let form = self.form_near(world, at);
        let worth = self.raider_worth(world, at, form);
        let crowd = (crowd.max(1) as i64 + form.trunc().clamp(-1.0, 2.0) as i64).max(1) as usize;
        let gangs = &self.raiders.data.gangs;
        // The hardest that suits them, or the one below.
        let top = gangs.iter().map(|g| g.from).filter(|f| *f <= crowd).max().unwrap_or(1);
        let fit: Vec<_> = gangs.iter().filter(|g| g.from <= crowd && g.from + 1 >= top).cloned().collect();
        let pick = fit[(self.dice.next() % fit.len() as u64) as usize].clone();
        for (n, kind) in pick.kinds.iter().enumerate() {
            let pose = Pose { pos: at.pos + DVec3::X * 180.0 * n as f64, ..*at };
            let Some(id) = self.raider(world, kind, &pose, vel, next_id) else { continue };
            let npc = self.ships.get_mut(&id).and_then(|h| h.npc.as_mut()).expect("just made");
            npc.slot = n;
            npc.ease(form);
            self.ships.get_mut(&id).expect("just made").worth = worth;
        }
    }

    /// How the best of the players' ships about here has done lately.
    pub(crate) fn form_near(&self, world: &World, at: &Pose) -> f64 {
        let near = |(id, f): (&EntityId, &f64)| self.ships.get(id)?.track.now().filter(|p| apart(world, at, &p.pose, self.tick) < LOST).map(|_| *f);
        self.raiders.form.iter().filter_map(near).reduce(f64::max).unwrap_or(START)
    }

    /// How much a player's ship needs a hand against raiders, from 0 for one that wins as often as not.
    /// What raiders who come here are worth, 1 being all they have. However badly they shoot, a beginner in
    /// a tiny ship would still lose to them.
    pub(crate) fn raider_worth(&self, world: &World, at: &Pose, form: f64) -> f64 {
        let near = |h: &&Hull| h.players() && h.track.now().is_some_and(|p| apart(world, at, &p.pose, self.tick) < LOST);
        let most = self.ships.values().filter(near).map(|h| h.spec.hull).reduce(f64::max);
        if most.is_none_or(|hull| hull >= SMALL) {
            return 1.0;
        }
        (1.0 + WEAKER.0 * form.min(0.0)).max(WEAKER.1)
    }

    pub(crate) fn need(&self, id: EntityId) -> f64 {
        (-self.raiders.form.get(&id).unwrap_or(&START)).max(0.0)
    }

    /// Puts one raider in the world. `kind` is a name in `data/combat/raiders.ron`.
    pub fn raider(&mut self, world: &World, kind: &str, at: &Pose, vel: Velocity, next_id: &mut impl FnMut() -> EntityId) -> Option<EntityId> {
        let k = self.raiders.data.kinds.get(kind)?.clone();
        // So that two in one fight can be told apart.
        let name = self.free_name(&k);
        self.npc_ship(world, k, &name, at, vel, next_id)
    }

    pub(crate) fn npc_ship(&mut self, world: &World, k: Kind, name: &str, at: &Pose, vel: Velocity, next_id: &mut impl FnMut() -> EntityId) -> Option<EntityId> {
        let (spec, flight) = (k.armed()?, self.flight.get(&k.model)?.clone());
        let mut state = ShipState::new(*at, &flight);
        state.vel.linear = vel.linear;
        state.visible.mode = FlightMode::Work;
        (state.visible.gear, state.visible.panels) = (0.0, 1.0);
        let mut sys = Systems::new(&spec, self.dice.next());
        sys.use_preset(&spec, Preset::Fight);
        let crew = man(&mut sys, &spec, next_id, k.crew);
        let id = next_id();
        let mut h = Hull::new(name, &k.model, spec, sys);
        h.track.push(self.tick, &state, held(world, at, self.tick));
        let kit = Kit::of(&k.model);
        h.npc = Some(Box::new(Npc {
            state,
            crew,
            flight,
            tag: None,
            trip: None,
            guard: false,
            beat: None,
            met: false,
            slot: 0,
            past: false,
            lost: 0,
            said: Vec::new(),
            breath: 0.0,
            kind: k,
            drift: DVec3::ZERO,
            weave: self.dice.unit() * 100.0,
            out_for: 0.0,
            beaten: false,
            adrift: false,
            leaving: false,
            cowed: false,
            idle: 0.0,
            grudge: None,
            kit,
        }));
        self.ships.insert(id, h);
        Some(id)
    }
}

/// Keeps the nose where it is wanted and moves with main engines and thrusters, using only the
/// controls a player has. `want` is a direction to go, `with` the velocity to go relative to.
/// `to` is where it is going, seen from the ship, and `around` what it must not hit on the way.
#[allow(clippy::too_many_arguments)]
pub(crate) fn steer(s: &ShipState, spec: &ShipSpec, nose: DVec3, want: DVec3, with: DVec3, hurry: f64, assists: Assists, to: DVec3, around: &Around) -> PilotInput {
    let (inv, mass) = (s.pose.rot.inverse(), s.mass(spec));
    let side = spec.thrusters.push / mass;
    // What six seconds of thrusters can build up, so that every ship can change its mind.
    let fast = (side.x * 6.0).clamp(15.0, 190.0) * hurry;
    let want = around.keep_clear(want * fast + with, to, s.pose.up(), side.min_element());
    let push = inv * (want - s.vel.linear) * 2.0;
    let main = spec.main.thrust / mass;
    let ahead = -push.z - side.z;

    let nose = (inv * nose).normalize_or(DVec3::NEG_Z);
    let (axis, angle) = DQuat::from_rotation_arc(DVec3::NEG_Z, nose).to_axis_angle();
    let off = axis * angle;
    // As fast as the ship can still stop in time.
    let brake = spec.thrusters.torque / (spec.gyration * spec.gyration * mass);
    let rate = off.signum() * (off.abs() * brake * 1.4).map(f64::sqrt).min(off.abs() * 4.0);
    PilotInput {
        translate: (push / side).clamp(DVec3::NEG_ONE, DVec3::ONE),
        rotate: (rate / spec.limits.turn_rate).clamp(DVec3::NEG_ONE, DVec3::ONE),
        throttle: (ahead / main).clamp(0.0, 1.0),
        boost: ahead > main * 1.5,
        assists,
        ..Default::default()
    }
}
